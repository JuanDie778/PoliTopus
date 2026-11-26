"""Catálogo de solo lectura para PoliTopus Diagnostic Studio (`app/catalog.py`).

Carga en memoria (sin modificar jamás archivos de `data/`, `reports/` o `politopus/`):
  - Manifiesto `data/canonical/splits_manifest_v2_0.json` (los `585` tensores `.npz`).
  - Panel de episodios de gabinete `data/canonical/panels/cabinet_episodes_v2_0.parquet`.
  - Referencias selladas de `Stage 2 Global` (`3A`, `USA benchmark`, `FDR ledger`, `3B`) y
    `Stage 1 USA` (`3A`).
  - Presets curados de «Series Óptimas» (`15` spells insignia) y generadores de
    «Oráculos Sintéticos» conectados directamente a `oracles/positives.py` y `oracles/nulls.py`.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import threading
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from oracles.noise import apply_dual_noise
from oracles.nulls import (
    BIVARIATE_NULL_GENERATORS,
    simulate_ou_1d_exact,
)
from oracles.positives import (
    BIVARIATE_POSITIVE_GENERATORS,
    generate_p1_damped,
    generate_p2_thermostat,
    generate_p3_hopf,
)
from oracles.truth import AnalyticalTruth, GridDesign, OracleSample, ensure_f64_c
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliTensorND
from politopus.planes import PlaneSpec
from politopus.planes_v2 import PlaneSpecV2, get_plane_spec_v2


def sanitize_json(obj: Any) -> Any:
    """Convierte recursivamente NaN/Inf -> None y tipos NumPy -> nativos Python (RFC 8259)."""
    if obj is None or isinstance(obj, bool):
        return obj
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        fv = float(obj)
        return fv if math.isfinite(fv) else None
    if isinstance(obj, str):
        return obj
    if isinstance(obj, Mapping):
        return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return sanitize_json(obj.tolist())
    return obj


def dumps_strict_json(obj: Any) -> str:
    """Serializa JSON estricto RFC 8259 (`allow_nan=False`)."""
    return json.dumps(sanitize_json(obj), ensure_ascii=False, allow_nan=False)


def _safe_float(val: Any, ndigits: Optional[int] = None) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(fv):
        return None
    return round(fv, ndigits) if ndigits is not None else fv


def _safe_bool(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, float, np.integer, np.floating)):
        fv = float(val)
        return math.isfinite(fv) and fv != 0.0
    if isinstance(val, str):
        return val.strip().lower() in {"1", "true", "t", "yes"}
    return bool(val)


def _array_to_strict_list(arr: np.ndarray, ndigits: Optional[int] = None) -> List[Optional[float]]:
    out: List[Optional[float]] = []
    for raw in np.asarray(arr, dtype=np.float64).tolist():
        if math.isfinite(raw):
            out.append(round(raw, ndigits) if ndigits is not None else raw)
        else:
            out.append(None)
    return out


# Definición curada de los 15 spells insignia ("Series Óptimas")
FLAGSHIP_PRESET_SPECS: Tuple[Dict[str, Any], ...] = (
    # --- Grupo 1: USA_OPTIMAS ---
    {
        "tensor_id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
        "group": "USA_OPTIMAS",
        "title": "USA · Aprobación Ejecutiva Gallup (Trimestral, N=313)",
        "why": (
            "Serie trimestral continua más larga de EE. UU. (1945–2025, Tipo A); ideal para "
            "validar intuición de ciclos presidenciales, desgaste de mandato y par conjugado 2D."
        ),
    },
    {
        "tensor_id": "USA_USA_MOOD_QUARTERLY_RC_S1",
        "group": "USA_OPTIMAS",
        "title": "USA · Policy Mood de Stimson (Trimestral, N=265)",
        "why": (
            "Termostato público trimestral de Stimson (1958–2024, Tipo B dyad-ratios) acoplado "
            "al stock ejecutivo; clave para contrastar p_GLS bajo vs selección parsimoniosa L0."
        ),
    },
    {
        "tensor_id": "USA_USA_EXEC_COMPETITION_BIENNIAL_RC_S1",
        "group": "USA_OPTIMAS",
        "title": "USA · Stock Ejecutivo vs Margen Cámara (Bienal, N=85)",
        "why": (
            "168 años de competencia bipartidista bienal (1857–2025, Tipo A); referencia histórica "
            "para comprobar la alternancia midterm frente al ruido rojo."
        ),
    },
    {
        "tensor_id": "USA_USA_VOTEVIEW_BICAMERAL_BIENNIAL_RC_S1",
        "group": "USA_OPTIMAS",
        "title": "USA · Ideología Bicameral Voteview DW-NOMINATE (Bienal, N=85)",
        "why": (
            "Trayectoria ideológica del Congreso de EE. UU. (1857–2025, Tipo A cinemático) sin "
            "suavizado dyad; muestra deriva secular y dinámica parlamentaria."
        ),
    },
    {
        "tensor_id": "USA_USA_THERMOSTAT_BIENNIAL_RC_S1",
        "group": "USA_OPTIMAS",
        "title": "USA · Termostato Bienal Mood vs Cámara (Bienal, N=36)",
        "why": (
            "Par clásico de Wlezien/Stimson en cadencia congresual bienal (1953–2023); útil "
            "para comparar la resolución bienal (N=36) frente a la trimestral (N=265)."
        ),
    },
    {
        "tensor_id": "USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1",
        "group": "USA_OPTIMAS",
        "title": "USA · Afecto Partidista ANES Likes/Dislikes (Bienal, N=20)",
        "why": (
            "Único spell en EE. UU. donde WSINDy selecciona el oscilador amortiguado de Hooke "
            "(L1_DAMPED_2ND) sobre afecto partidista neto (1952–2004, Tipo A)."
        ),
    },
    # --- Grupo 2: GLOBAL_TRIMESTRALES_OPTIMAS ---
    {
        "tensor_id": "GBR_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
        "group": "GLOBAL_TRIMESTRALES_OPTIMAS",
        "title": "GBR · Aprobación Ejecutiva EAD 3.0 (Trimestral, N=295)",
        "why": (
            "Serie trimestral más extensa fuera de EE. UU. (1946–2021, 295 obs); seleccionada "
            "como ley lineal acoplada de Hooke (L1_LINEAR) en Cámara 3B.6."
        ),
    },
    {
        "tensor_id": "ESP_ESP_CIS_SYMPATHY_QUARTERLY_RC_S1",
        "group": "GLOBAL_TRIMESTRALES_OPTIMAS",
        "title": "ESP · Simpatía de Bloques CIS España (Trimestral, N=131)",
        "why": (
            "Microdatos directos Tipo A del CIS (1989–2023, cero dyad-ratios); serie estrella "
            "para inspeccionar ideología vs polarización afectiva y curvatura herradura H1c."
        ),
    },
    {
        "tensor_id": "ESP_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
        "group": "GLOBAL_TRIMESTRALES_OPTIMAS",
        "title": "ESP · Aprobación Ejecutiva EAD 3.0 (Trimestral, N=142)",
        "why": (
            "Aprobación trimestral española (1984–2021) emparejada con stock de gabinete; "
            "recupera acoplamiento lineal Hooke (L1_LINEAR) con quiralidad negativa en 3B.6."
        ),
    },
    {
        "tensor_id": "CAN_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
        "group": "GLOBAL_TRIMESTRALES_OPTIMAS",
        "title": "CAN · Aprobación Ejecutiva EAD 3.0 (Trimestral, N=166)",
        "why": (
            "Serie trimestral limpia y continua de Canadá (1977–2021, 166 obs); ejemplo claro "
            "de régimen sobreamortiguado L0_OU_DIAG para contrastar con GBR y ESP."
        ),
    },
    {
        "tensor_id": "CRI_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
        "group": "GLOBAL_TRIMESTRALES_OPTIMAS",
        "title": "CRI · Aprobación Ejecutiva EAD 3.0 (Trimestral, N=161)",
        "why": (
            "Democracia latinoamericana continua de alta densidad trimestral (1978–2021, 161 obs) "
            "en el bloque de referencia S1/Stage 2; dinámica sobreamortiguada L0."
        ),
    },
    # --- Grupo 3: HALLAZGOS_CLAVE_STAGE2 ---
    {
        "tensor_id": "NOR_MARPOR_CABINET_SUPPLY_RC_S1",
        "group": "HALLAZGOS_CLAVE_STAGE2",
        "title": "NOR · Oferta Ideológica MARPOR (Electoral, N=20 · Único Ciclo F1)",
        "why": (
            "Único ciclo político confirmado con robustez dual en Cámara 3A de Stage 2 Global "
            "(47 países, p_GLS=0.003, L1_DAMPED_2ND, 1945–2021)."
        ),
    },
    {
        "tensor_id": "CHE_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
        "group": "HALLAZGOS_CLAVE_STAGE2",
        "title": "CHE · Aprobación Ejecutiva EAD 3.0 (Trimestral, N=103 · Único L2_QUAD)",
        "why": (
            "Único spell no lineal cuadrático (L2_QUAD) seleccionado por WSINDy en Cámara 3B.6 "
            "(1981–2019, L_z=+0.612, p_chir=0.02)."
        ),
    },
    {
        "tensor_id": "DEU_EAD_DYAD_APPROVAL_QUARTERLY_RC_S5",
        "group": "HALLAZGOS_CLAVE_STAGE2",
        "title": "DEU · Aprobación Ejecutiva EAD 3.0 Post-Reunificación (Trimestral, N=130)",
        "why": (
            "Serie alemana unificada (1989–2021, 130 obs); acoplamiento lineal Hooke (L1_LINEAR) "
            "con rotación progradante L_z=+0.359 en 3B.6."
        ),
    },
    {
        "tensor_id": "PRT_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
        "group": "HALLAZGOS_CLAVE_STAGE2",
        "title": "PRT · Aprobación Ejecutiva EAD 3.0 (Trimestral, N=137)",
        "why": (
            "Trayectoria trimestral portuguesa (1986–2021, 137 obs); ley lineal acoplada Hooke "
            "(L1_LINEAR) con quiralidad fuerte L_z=+0.429 en 3B.6."
        ),
    },
)


ORACLE_PRESETS: Tuple[Dict[str, Any], ...] = (
    {
        "oracle_id": "P1_DAMPED",
        "title": "Oráculo P1 · Oscilador Armónico Amortiguado 2D (Verdad Conocida)",
        "description": (
            "Ciclo real con amortiguamiento conocido (T = span/r_cycles, L_z > 0). Sirve como "
            "calibrador visual para comprobar cómo responde PoliTopus cuando SÍ hay ciclo."
        ),
        "default_params": {
            "n_obs": 120,
            "span_yr": 60.0,
            "r_cycles": 3.2,
            "zeta": 0.08,
            "regime": "GSJS_OPT",
            "seed": 20261120,
        },
    },
    {
        "oracle_id": "P2_THERMOSTAT",
        "title": "Oráculo P2 · Termostato Wlezien Acoplado (Mood -> Policy)",
        "description": (
            "Retroalimentación termostática ciudadana-élite con liderazgo causal (L_z > 0)."
        ),
        "default_params": {
            "n_obs": 120,
            "span_yr": 60.0,
            "r_cycles": 3.2,
            "zeta": 0.08,
            "regime": "GSJS_OPT",
            "seed": 20261120,
        },
    },
    {
        "oracle_id": "P3_HOPF",
        "title": "Oráculo P3 · Ciclo Límite No Lineal Hopf / Stuart-Landau",
        "description": (
            "Órbita límite autosostenida no lineal (L3_HOPF) para verificar detección de no linealidad."
        ),
        "default_params": {
            "n_obs": 120,
            "span_yr": 60.0,
            "r_cycles": 3.2,
            "zeta": 0.0,
            "regime": "GSJS_OPT",
            "seed": 20261120,
        },
    },
    {
        "oracle_id": "N2_OU1D",
        "title": "Oráculo Nulo N2 · Ruido Rojo Ornstein-Uhlenbeck (Sin Ciclo)",
        "description": (
            "Deriva markoviana pura L0 sin oscilador. Muestra cómo se ve una serie sin ciclo real."
        ),
        "default_params": {
            "n_obs": 120,
            "span_yr": 60.0,
            "r_cycles": 3.2,
            "zeta": 0.5,
            "regime": "GSJS_OPT",
            "seed": 20261120,
        },
    },
)


def _normalize_oracle_regime(regime: Any) -> str:
    reg = str(regime or "GSJS_OPT").strip().upper()
    mapping = {
        "CLEAN": "CLEAN",
        "GSJS": "GSJS",
        "GSJS_OPT": "GSJS",
        "MEAN_SE2": "MEAN_SE2",
        "MEAN_SE2_PES": "MEAN_SE2",
        "MEAN_SE2_IRT_STRESS": "MEAN_SE2_IRT_STRESS",
    }
    if reg not in mapping:
        raise ValueError(
            f"Régimen de ruido de oráculo inválido '{regime}'. "
            "Use CLEAN, GSJS_OPT, GSJS, MEAN_SE2 o MEAN_SE2_IRT_STRESS."
        )
    return mapping[reg]


def _infer_clock_type(mean_dt: float) -> str:
    if mean_dt <= 0.45:
        return "quarterly"
    if mean_dt <= 1.50:
        return "annual"
    if mean_dt <= 2.60:
        return "biennial"
    return "electoral"


class StudioCatalog:
    """Índice read-only en memoria de los 585 tensores canónicos, contextos y oráculos."""

    def __init__(self, project_root: Optional[Path] = None) -> None:
        self.project_root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
        self._tensor_cache: Dict[str, Tuple[PoliTensorND, np.ndarray]] = {}
        self._lock = threading.RLock()

        # Índices cargados una sola vez al iniciar
        self._manifest_entries: Dict[str, Dict[str, Any]] = {}
        self._cabinet_by_country: Dict[str, List[Dict[str, Any]]] = {}
        self._pelt_by_tensor: Dict[str, Dict[str, Any]] = {}
        self._stage2_3a_by_tensor: Dict[str, Dict[str, Any]] = {}
        self._stage2_fdr_by_tensor: Dict[str, List[Dict[str, Any]]] = {}
        self._stage2_3b6_by_tensor: Dict[str, Dict[str, Any]] = {}
        self._stage2_usa_by_tensor: Dict[str, Dict[str, Any]] = {}
        self._stage1_usa_by_tensor: Dict[str, Dict[str, Any]] = {}

        self._load_manifest()
        self._load_cabinet_episodes()
        self._load_sealed_references()
        self._catalog_payload: Dict[str, Any] = self._build_catalog_payload()

    def _read_json_if_exists(self, relpath: str) -> Optional[Any]:
        fpath = self.project_root / relpath
        if not fpath.is_file():
            return None
        return json.loads(fpath.read_text(encoding="utf-8"))

    def _load_manifest(self) -> None:
        m_path = self.project_root / "data" / "canonical" / "splits_manifest_v2_0.json"
        if not m_path.is_file():
            raise FileNotFoundError(f"Manifiesto v2.0 ausente: {m_path}")
        raw = json.loads(m_path.read_text(encoding="utf-8"))
        for entry in raw.get("tensors", []):
            rel = str(entry.get("relpath", "")).replace("\\", "/")
            if not rel.lower().endswith(".npz"):
                continue
            tid = str(entry.get("spell_id") or Path(rel).stem)
            rec = dict(entry)
            rec["relpath"] = rel
            rec["tensor_id"] = tid
            self._manifest_entries[tid] = rec

    def _load_cabinet_episodes(self) -> None:
        cab_path = self.project_root / "data" / "canonical" / "panels" / "cabinet_episodes_v2_0.parquet"
        if not cab_path.is_file():
            return
        df = pd.read_parquet(cab_path)
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for row in df.to_dict(orient="records"):
            iso = str(row.get("country_iso3", "")).strip().upper()
            if not iso:
                continue
            start_t = _safe_float(row.get("start_t_years"))
            if start_t is None:
                start_t = _safe_float(row.get("start_year"))
            end_t = _safe_float(row.get("end_t_years"))
            if end_t is None:
                end_t = _safe_float(row.get("end_year"))
            if start_t is None:
                continue
            if end_t is None:
                end_t = start_t
            grouped.setdefault(iso, []).append(
                {
                    "episode_id": str(row.get("episode_id", "")),
                    "start_t": round(start_t, 4),
                    "end_t": round(end_t, 4),
                    "bloc_sign": _safe_float(row.get("cabinet_ideology_bloc_sign"), 4),
                    "turnover": _safe_bool(row.get("turnover_or_termination_event")),
                    "divided_gov": _safe_bool(row.get("divided_gov_flag")),
                    "coalition": _safe_bool(row.get("coalition_cabinet_flag")),
                    "minority": _safe_bool(row.get("minority_cabinet_flag")),
                    "source_kind": str(row.get("source_kind", "")),
                }
            )
        for iso, eps in grouped.items():
            eps.sort(key=lambda e: (e["start_t"], e["end_t"], e["episode_id"]))
        self._cabinet_by_country = grouped

    def _load_sealed_references(self) -> None:
        # 1. Stage 2 Chamber 3A spells (virgin 47 countries primary F1)
        s2_3a = self._read_json_if_exists("reports/gate3_stage2_global/chamber_3a/3a_spell_results.json")
        if isinstance(s2_3a, dict):
            for rec in s2_3a.get("spells", []):
                tid = str(rec.get("tensor_id", ""))
                if tid:
                    self._stage2_3a_by_tensor[tid] = rec

        # 2. Stage 2 Chamber 3A FDR ledger (covers F1, F3, F4 spells like ESP_CIS)
        s2_fdr = self._read_json_if_exists("reports/gate3_stage2_global/chamber_3a/3a_fdr_ledger.json")
        if isinstance(s2_fdr, dict):
            for uid, rec in (s2_fdr.get("by_uid") or {}).items():
                if not isinstance(rec, dict):
                    continue
                sid = str(rec.get("spell_id", ""))
                if sid:
                    entry = dict(rec)
                    entry.setdefault("hypothesis_uid", str(uid))
                    self._stage2_fdr_by_tensor.setdefault(sid, []).append(entry)

        # 3. Stage 2 USA post-Stage1 benchmark
        s2_usa = self._read_json_if_exists(
            "reports/gate3_stage2_global/chamber_3a/3a_usa_post_stage1_benchmark.json"
        )
        if isinstance(s2_usa, dict):
            for rec in s2_usa.get("records", []):
                tid = str(rec.get("tensor_id", ""))
                if tid:
                    self._stage2_usa_by_tensor[tid] = rec
            pf1 = s2_usa.get("primary_f1_mirror")
            if isinstance(pf1, dict) and pf1.get("tensor_id"):
                tid = str(pf1["tensor_id"])
                if tid in self._stage2_usa_by_tensor:
                    merged = dict(self._stage2_usa_by_tensor[tid])
                    merged["primary_f1_mirror"] = pf1
                    self._stage2_usa_by_tensor[tid] = merged
                else:
                    self._stage2_usa_by_tensor[tid] = pf1

        # 4. Stage 2 Chamber 3B (PELT-BIC breaks + 3B.6 approval pairs, both virgin 47 and USA mirror)
        s2_3b = self._read_json_if_exists("reports/gate3_stage2_global/chamber_3b/3b_emergence_scan.json")
        if isinstance(s2_3b, dict):
            pelt_lists = [s2_3b.get("module_3b4_pelt_bic_breaks") or []]
            usa_mirror = s2_3b.get("usa_benchmark_3b_mirror") or {}
            if isinstance(usa_mirror, dict):
                pelt_lists.append(usa_mirror.get("module_3b4_pelt_bic_breaks") or [])
            for plist in pelt_lists:
                for rec in plist:
                    tid = str(rec.get("tensor_id", ""))
                    if not tid:
                        continue
                    self._pelt_by_tensor[tid] = {
                        "primary_break_year": _safe_float(rec.get("break_year"), 4),
                        "delta_bic": _safe_float(rec.get("delta_bic"), 4),
                        "multi_break_years": [
                            int(y) for y in (rec.get("pelt_multi_break_years") or [])
                        ],
                    }

            for container in (
                s2_3b.get("module_3b6_downgraded_approval_pairs") or {},
                usa_mirror.get("module_3b6_downgraded_approval_pairs") or {}
                if isinstance(usa_mirror, dict)
                else {},
            ):
                if not isinstance(container, dict):
                    continue
                for rec in (container.get("ead_dyad_records") or []) + (
                    container.get("exec_approval_records") or []
                ):
                    tid = str(rec.get("tensor_id", ""))
                    if tid:
                        self._stage2_3b6_by_tensor[tid] = rec

        # 5. Stage 1 USA sealed Chamber 3A spells
        s1_3a = self._read_json_if_exists("reports/gate3_stage1_usa/chamber_3a/3a_spell_results.json")
        if isinstance(s1_3a, dict):
            for rec in s1_3a.get("spells", []):
                tid = str(rec.get("tensor_id", ""))
                if tid:
                    self._stage1_usa_by_tensor[tid] = rec

    def _compute_stage2_tag(self, tensor_id: str) -> Optional[str]:
        if tensor_id in self._stage2_3a_by_tensor:
            rec = self._stage2_3a_by_tensor[tensor_id]
            ws = rec.get("wsindy_physics") or {}
            lib = str(ws.get("selected_library", "NONE"))
            st = str(rec.get("f1_epistemic_status", ""))
            if st.startswith("CONFIRMADO"):
                return f"STAGE2_3A | {lib} | F1 CONFIRMADO"
            return f"STAGE2_3A | {lib}"

        if tensor_id in self._stage2_usa_by_tensor:
            rec = self._stage2_usa_by_tensor[tensor_id]
            ws = rec.get("wsindy_physics") or {}
            lib = str(ws.get("selected_library", "NONE"))
            return f"USA_BENCHMARK | {lib}"

        if tensor_id in self._stage2_3b6_by_tensor:
            rec = self._stage2_3b6_by_tensor[tensor_id]
            ws = rec.get("wsindy_physics") or {}
            lib = str(ws.get("selected_library", "NONE"))
            return f"STAGE2_3B6 | {lib}"

        if tensor_id in self._stage1_usa_by_tensor:
            rec = self._stage1_usa_by_tensor[tensor_id]
            ws = (rec.get("gsjs") or {}).get("wsindy") or {}
            lib = str(ws.get("selected_library", "NONE"))
            return f"STAGE1_USA | {lib}"

        if tensor_id in self._stage2_fdr_by_tensor:
            fdr_list = self._stage2_fdr_by_tensor[tensor_id]
            first = fdr_list[0]
            return f"STAGE2_3A | {first.get('fdr_family', 'FDR')} ({first.get('epistemic_status', '')})"

        return None

    def get_sealed_reference(self, tensor_id: str) -> Dict[str, Any]:
        """Devuelve `{source, summary}` con la referencia sellada más relevante de Stage 1/2."""
        if tensor_id in self._stage2_3a_by_tensor:
            rec = self._stage2_3a_by_tensor[tensor_id]
            ws = rec.get("wsindy_physics") or {}
            pg = rec.get("phase_geometry") or {}
            summary: Dict[str, Any] = {
                "f1_uid": rec.get("f1_uid"),
                "pool": rec.get("pool"),
                "f1_epistemic_status": rec.get("f1_epistemic_status"),
                "f1_q_value_bh": _safe_float(rec.get("f1_q_value_bh"), 6),
                "p_gls_bc": _safe_float(rec.get("p_gls_bc"), 6),
                "estimated_period_yr": _safe_float(rec.get("estimated_period_yr"), 4),
                "selected_library": ws.get("selected_library"),
                "selected_bic": _safe_float(ws.get("selected_bic"), 4),
                "physical_law_regime": ws.get("physical_law_regime"),
                "linear_period_yr": _safe_float(ws.get("linear_period_yr"), 4),
                "bag_prob_complex": _safe_float(ws.get("bag_prob_complex"), 4),
                "neff_residual_shared": _safe_float(ws.get("neff_residual_shared"), 4),
                "lz_trap_observed_xy": _safe_float(pg.get("lz_trap_observed_xy"), 5),
                "chirality_2d_p_value": _safe_float(pg.get("chirality_2d_p_value"), 6),
                "winding_turns": _safe_float(pg.get("winding_turns"), 4),
                "n_obs": rec.get("n_obs"),
                "span_yr": _safe_float(rec.get("span_yr"), 4),
            }
            if tensor_id in self._stage2_fdr_by_tensor:
                summary["fdr_entries"] = self._stage2_fdr_by_tensor[tensor_id]
            return {"source": "STAGE2_3A", "summary": sanitize_json(summary)}

        if tensor_id in self._stage2_usa_by_tensor:
            rec = self._stage2_usa_by_tensor[tensor_id]
            ws = rec.get("wsindy_physics") or {}
            pg = rec.get("phase_geometry") or {}
            summary = {
                "epistemic_role": "BENCHMARK_CALIBRADO_POST_STAGE1",
                "plane_id": rec.get("plane_id"),
                "cycle_detected_benchmark": bool(rec.get("cycle_detected_benchmark", False)),
                "gls_p_benchmark": _safe_float(rec.get("gls_p_benchmark"), 6),
                "estimated_period_yr": _safe_float(rec.get("estimated_period_yr"), 4),
                "selected_library": ws.get("selected_library"),
                "selected_bic": _safe_float(ws.get("selected_bic"), 4),
                "physical_law_regime": ws.get("physical_law_regime"),
                "linear_period_yr": _safe_float(ws.get("linear_period_yr"), 4),
                "bag_prob_complex": _safe_float(ws.get("bag_prob_complex"), 4),
                "neff_residual_shared": _safe_float(ws.get("neff_residual_shared"), 4),
                "lz_trap_observed_xy": _safe_float(pg.get("lz_trap_observed_xy"), 5),
                "chirality_2d_p_value": _safe_float(pg.get("chirality_2d_p_value"), 6),
                "winding_turns": _safe_float(pg.get("winding_turns"), 4),
                "n_obs": rec.get("n_obs"),
            }
            if tensor_id in self._stage1_usa_by_tensor:
                s1 = self._stage1_usa_by_tensor[tensor_id]
                s1_ws = (s1.get("gsjs") or {}).get("wsindy") or {}
                summary["stage1_usa_sealed"] = {
                    "f1_epistemic_status": s1.get("f1_epistemic_status"),
                    "f1_confirmed_g3": bool(s1.get("f1_confirmed_g3", False)),
                    "f1_q_value_bh": _safe_float(s1.get("f1_q_value_bh"), 6),
                    "p_gls_bc": _safe_float(s1.get("p_gls_bc"), 6),
                    "p_chirality_bc": _safe_float(s1.get("p_chirality_bc"), 6),
                    "selected_library": s1_ws.get("selected_library"),
                    "selected_bic": _safe_float(s1_ws.get("selected_bic"), 4),
                }
            return {"source": "STAGE2_USA_BENCHMARK", "summary": sanitize_json(summary)}

        if tensor_id in self._stage2_3b6_by_tensor:
            rec = self._stage2_3b6_by_tensor[tensor_id]
            ws = rec.get("wsindy_physics") or {}
            summary = {
                "epistemic_label": rec.get("epistemic_label"),
                "primary_plane_id": rec.get("primary_plane_id") or rec.get("plane_id"),
                "lz_unsmoothed": _safe_float(
                    rec.get("lz_unsmoothed", rec.get("lz_signed_approval")), 5
                ),
                "p_chirality_unsmoothed": _safe_float(
                    rec.get("p_chirality_unsmoothed", rec.get("p_chirality_exploratory")), 6
                ),
                "lz_smoothed_sensitivity": _safe_float(rec.get("lz_smoothed_sensitivity"), 5),
                "p_chirality_smoothed_sensitivity": _safe_float(
                    rec.get("p_chirality_smoothed_sensitivity"), 6
                ),
                "selected_library": ws.get("selected_library"),
                "selected_bic": _safe_float(ws.get("selected_bic"), 4),
                "physical_law_regime": ws.get("physical_law_regime"),
                "linear_period_yr": _safe_float(ws.get("linear_period_yr"), 4),
                "bag_prob_complex": _safe_float(ws.get("bag_prob_complex"), 4),
                "neff_residual_shared": _safe_float(ws.get("neff_residual_shared"), 4),
            }
            return {"source": "STAGE2_3B6", "summary": sanitize_json(summary)}

        if tensor_id in self._stage1_usa_by_tensor:
            s1 = self._stage1_usa_by_tensor[tensor_id]
            gsjs = s1.get("gsjs") or {}
            ws = gsjs.get("wsindy") or {}
            geom = gsjs.get("geometry") or {}
            summary = {
                "f1_uid": s1.get("f1_uid"),
                "f1_epistemic_status": s1.get("f1_epistemic_status"),
                "f1_confirmed_g3": bool(s1.get("f1_confirmed_g3", False)),
                "f1_q_value_bh": _safe_float(s1.get("f1_q_value_bh"), 6),
                "p_gls_bc": _safe_float(s1.get("p_gls_bc"), 6),
                "p_chirality_bc": _safe_float(s1.get("p_chirality_bc"), 6),
                "estimated_period_yr": _safe_float(gsjs.get("estimated_period_yr"), 4),
                "selected_library": ws.get("selected_library"),
                "selected_bic": _safe_float(ws.get("selected_bic"), 4),
                "linear_period_yr": _safe_float(ws.get("linear_period_yr"), 4),
                "bag_prob_complex": _safe_float(ws.get("bag_prob_complex"), 4),
                "lz_trap_observed_xy": _safe_float(geom.get("lz_trap_observed_xy"), 5),
                "winding_turns": _safe_float(geom.get("winding_turns_conjugate"), 4),
            }
            return {"source": "STAGE1_USA", "summary": sanitize_json(summary)}

        if tensor_id in self._stage2_fdr_by_tensor:
            entries = self._stage2_fdr_by_tensor[tensor_id]
            first = entries[0]
            summary = {
                "hypothesis_uid": first.get("hypothesis_uid"),
                "fdr_family": first.get("fdr_family"),
                "test_label": first.get("test_label"),
                "epistemic_status": first.get("epistemic_status"),
                "confirmed_g3": bool(first.get("confirmed_g3", False)),
                "p_value_gsjs": _safe_float(first.get("p_value_gsjs"), 6),
                "q_value_bh": _safe_float(first.get("q_value_bh"), 6),
                "extra": first.get("extra"),
                "all_fdr_entries": entries,
            }
            return {"source": "STAGE2_3A", "summary": sanitize_json(summary)}

        return {"source": "NONE", "summary": {}}

    def get_context_overlays(self, tensor_id: str, country_iso3: str) -> Dict[str, Any]:
        """Adjunta episodios de gabinete, quiebres PELT-BIC y referencia sellada."""
        iso = str(country_iso3 or "").strip().upper()
        return {
            "cabinet_episodes": list(self._cabinet_by_country.get(iso, [])),
            "pelt_breaks": self._pelt_by_tensor.get(tensor_id),
            "sealed_reference": self.get_sealed_reference(tensor_id),
        }

    def has_tensor(self, tensor_id: str) -> bool:
        return str(tensor_id) in self._manifest_entries

    def _load_tensor_and_dt(self, tensor_id: str) -> Tuple[PoliTensorND, np.ndarray]:
        tid = str(tensor_id)
        with self._lock:
            cached = self._tensor_cache.get(tid)
            if cached is not None:
                return cached

        entry = self._manifest_entries.get(tid)
        if entry is None:
            raise KeyError(f"Tensor '{tid}' no encontrado en splits_manifest_v2_0.json.")

        rel = entry["relpath"]
        npz_path = self.project_root / rel
        if not npz_path.is_file():
            raise FileNotFoundError(f"Archivo .npz ausente en disco: '{rel}'.")

        with np.load(npz_path, allow_pickle=False) as data:
            meta = json.loads(str(data["metadata_json"]))
            t_years = np.ascontiguousarray(data["t_years"], dtype=np.float64)
            year_ref = np.ascontiguousarray(data["year_ref"], dtype=np.int32)
            X = np.ascontiguousarray(data["state_unbounded"], dtype=np.float64)
            X_raw = np.ascontiguousarray(data["state_raw"], dtype=np.float64)
            se = np.ascontiguousarray(data["state_se"], dtype=np.float64)
            shocks = np.ascontiguousarray(data["exog_shock_flag"], dtype=np.uint8)
            if "dt_prev" in data:
                dt_prev = np.ascontiguousarray(data["dt_prev"], dtype=np.float64)
            else:
                dt_prev = np.zeros_like(t_years)
                if t_years.size > 1:
                    dt_prev[1:] = np.diff(t_years)

        d_ch = int(X.shape[1])
        ch_names = tuple(str(c) for c in meta.get("channel_names", [f"ch{j}" for j in range(d_ch)]))
        fam_causal = str(meta.get("causal_class", "B"))
        fam_se_sem = str(meta.get("se_semantics", "none"))
        ch_causal = tuple(str(c) for c in meta.get("channel_causal_classes", [fam_causal] * d_ch))
        ch_se_sem = tuple(str(c) for c in meta.get("channel_se_semantics", [fam_se_sem] * d_ch))
        det_cnt = tuple(bool(b) for b in meta.get("deterministic_counter", [False] * d_ch))
        deriv_ok = tuple(
            bool(b) for b in meta.get("wsindy_derivative_allowed", [not dc for dc in det_cnt])
        )

        ts = PoliTensorND(
            tensor_id=str(meta.get("spell_id", tid)),
            relpath=rel,
            country_iso3=str(meta.get("country_iso3", entry.get("country_iso3", ""))),
            family=str(meta.get("tensor_family", entry.get("tensor_family", ""))),
            clock_type=str(meta.get("clock_type", entry.get("clock_type", ""))),
            causal_class=fam_causal,
            se_semantics=fam_se_sem,
            split_visibility=str(meta.get("split_visibility", entry.get("split_visibility", ""))),
            gate2_bucket="studio_readonly",
            channel_names=ch_names,
            channel_causal_classes=ch_causal,
            channel_se_semantics=ch_se_sem,
            deterministic_counter=det_cnt,
            wsindy_derivative_allowed=deriv_ok,
            t_years=t_years,
            year_ref=year_ref,
            X=X,
            X_raw=X_raw,
            se=se,
            exog_shock_flag=shocks,
            meta=meta,
        )
        with self._lock:
            self._tensor_cache[tid] = (ts, dt_prev)
        return ts, dt_prev

    def load_tensor_nd(self, tensor_id: str) -> PoliTensorND:
        """Devuelve un `PoliTensorND` inmutable en memoria (cacheado, solo lectura)."""
        ts, _ = self._load_tensor_and_dt(tensor_id)
        return ts

    def _build_catalog_payload(self) -> Dict[str, Any]:
        tensors_out: List[Dict[str, Any]] = []
        countries_set: set[str] = set()
        families_set: set[str] = set()
        clocks_set: set[str] = set()

        for tid in sorted(self._manifest_entries.keys()):
            e = self._manifest_entries[tid]
            iso = str(e.get("country_iso3", ""))
            fam = str(e.get("tensor_family", ""))
            clk = str(e.get("clock_type", ""))
            rel = str(e.get("relpath", ""))
            reg = str(e.get("regime_rule", ""))
            vis = str(e.get("split_visibility", ""))
            if iso:
                countries_set.add(iso)
            if fam:
                families_set.add(fam)
            if clk:
                clocks_set.add(clk)

            is_rc_full = (
                reg.upper() == "RC"
                and not bool(e.get("allowed_in_gate2", False))
                and "/panels/s1_dev/" not in f"/{rel}"
                and "/panels/s1_long_dev/" not in f"/{rel}"
                and "/sensitivity_r2/" not in f"/{rel.lower()}"
                and vis != "QUARANTINED_AGGREGATE_OR_PANEL"
            )
            tensors_out.append(
                {
                    "tensor_id": tid,
                    "relpath": rel,
                    "country_iso3": iso,
                    "family": fam,
                    "clock_type": clk,
                    "regime_rule": reg,
                    "verdict": str(e.get("verdict", "")),
                    "split_visibility": vis,
                    "n_obs": int(e.get("n_obs", 0)),
                    "n_channels": int(e.get("n_channels", 0)),
                    "year_start": int(e.get("year_start", 0)),
                    "year_end": int(e.get("year_end", 0)),
                    "t_start": _safe_float(e.get("t_start"), 4),
                    "t_end": _safe_float(e.get("t_end"), 4),
                    "is_rc_full": bool(is_rc_full),
                    "stage2_tag": self._compute_stage2_tag(tid),
                }
            )

        # Presets curados ("Series Óptimas")
        presets_out: List[Dict[str, Any]] = []
        for spec in FLAGSHIP_PRESET_SPECS:
            tid = spec["tensor_id"]
            if tid not in self._manifest_entries:
                continue
            e = self._manifest_entries[tid]
            ts = self.load_tensor_nd(tid)
            verdict = str(e.get("verdict", ""))
            n_obs = int(e.get("n_obs", ts.t_years.size))
            s2_tag = self._compute_stage2_tag(tid)
            badge_parts = [f"Tipo {ts.causal_class}", verdict, f"N={n_obs}"]
            if s2_tag:
                short_tag = s2_tag.split("|")[-1].strip()
                if short_tag and short_tag not in badge_parts:
                    badge_parts.append(short_tag)
            presets_out.append(
                {
                    "id": tid,
                    "kind": "canonical",
                    "title": spec["title"],
                    "badge": " · ".join(badge_parts),
                    "group": spec["group"],
                    "why": spec["why"],
                    "recommended_window": [
                        round(float(ts.t_years[0]), 4),
                        round(float(ts.t_years[-1]), 4),
                    ],
                    "tensor_id": tid,
                    "country_iso3": ts.country_iso3,
                    "family": ts.family,
                    "clock_type": ts.clock_type,
                    "causal_class": ts.causal_class,
                    "n_obs": n_obs,
                    "year_start": int(e.get("year_start", int(np.min(ts.year_ref)))),
                    "year_end": int(e.get("year_end", int(np.max(ts.year_ref)))),
                }
            )

        clock_order = {"quarterly": 0, "biennial": 1, "annual": 2, "electoral": 3}
        sorted_clocks = sorted(clocks_set, key=lambda c: (clock_order.get(c, 99), c))

        return sanitize_json(
            {
                "total_tensors": len(tensors_out),
                "countries": sorted(countries_set),
                "families": sorted(families_set),
                "clocks": sorted_clocks,
                "presets": presets_out,
                "oracle_presets": list(ORACLE_PRESETS),
                "tensors": tensors_out,
            }
        )

    def get_catalog_payload(self) -> Dict[str, Any]:
        """Devuelve el payload exacto de `GET /api/catalog`."""
        return self._catalog_payload

    def _plane_summary_dict(self, family: str) -> Dict[str, Any]:
        try:
            sp: PlaneSpecV2 | PlaneSpec = get_plane_spec_v2(family)
        except KeyError:
            return {
                "plane_id": "unknown",
                "pair_mode": "ideology_polarization",
                "channel_names": [],
                "is_derived": False,
                "hypotheses": [],
            }
        is_derived = sp.channels is None and sp.derived is not None
        ch_names = list(sp.channels) if sp.channels is not None else list(sp.derived_names or [])
        return {
            "plane_id": sp.plane_id,
            "pair_mode": sp.pair_mode,
            "channel_names": ch_names,
            "is_derived": bool(is_derived),
            "hypotheses": list(sp.hypotheses),
        }

    def get_series_payload(self, tensor_id: str) -> Dict[str, Any]:
        """Devuelve el payload exacto de `GET /api/series?tensor_id=...`."""
        ts, dt_prev = self._load_tensor_and_dt(tensor_id)
        entry = self._manifest_entries[str(tensor_id)]
        meta = ts.meta
        qual = meta.get("quality") or {}
        m1 = qual.get("m1") or {}
        m2 = qual.get("m2") or {}
        m5 = qual.get("m5") or {}
        m6 = qual.get("m6") or {}
        m5_by_ch = m5.get("by_channel") or {}
        m6_by_ch = m6.get("by_channel") or {}

        channels_out: List[Dict[str, Any]] = []
        for j, cname in enumerate(ts.channel_names):
            ch_m5 = m5_by_ch.get(cname) or {}
            ch_m6 = m6_by_ch.get(cname) or {}
            channels_out.append(
                {
                    "index": j,
                    "name": cname,
                    "causal_class": ts.channel_causal_classes[j],
                    "se_semantics": ts.channel_se_semantics[j],
                    "deterministic_counter": bool(ts.deterministic_counter[j]),
                    "wsindy_derivative_allowed": bool(ts.wsindy_derivative_allowed[j]),
                    "logit_applied": bool(ch_m6.get("logit_applied", False)),
                    "snr_db": _safe_float(ch_m5.get("snr_db"), 3),
                    "n_eff_raw": _safe_float(ch_m5.get("n_eff_raw"), 3),
                    "values_raw": _array_to_strict_list(ts.X_raw[:, j], 6),
                    "values_unbounded": _array_to_strict_list(ts.X[:, j], 6),
                    "se": _array_to_strict_list(ts.se[:, j], 6),
                }
            )

        t_min = float(ts.t_years[0])
        t_max = float(ts.t_years[-1])
        span_yr = float(t_max - t_min)

        dt_arr = np.diff(ts.t_years) if ts.t_years.size > 1 else np.array([0.0], dtype=np.float64)
        mean_dt_fallback = float(np.mean(dt_arr))
        max_gap_fallback = float(np.max(dt_arr))
        cv_dt_fallback = (
            float(np.std(dt_arr) / mean_dt_fallback) if mean_dt_fallback > 1e-12 else 0.0
        )

        quality_summary = {
            "m1_tier": str(m1.get("m1_tier", entry.get("verdict", ""))),
            "m2_grid_class": str(
                m2.get("grid_class", "uniform" if cv_dt_fallback < 0.05 else "irregular")
            ),
            "m2_mean_dt_yr": _safe_float(m2.get("mean_dt_yr", mean_dt_fallback), 4),
            "m2_max_gap_yr": _safe_float(m2.get("max_gap_yr", max_gap_fallback), 4),
            "m2_cv_dt": _safe_float(m2.get("cv_dt", cv_dt_fallback), 4),
            "m5_min_snr_db": _safe_float(m5.get("min_snr_db"), 3),
            "m5_min_n_eff_raw": _safe_float(m5.get("min_n_eff_raw"), 3),
        }

        return sanitize_json(
            {
                "kind": "canonical",
                "tensor_id": ts.tensor_id,
                "country_iso3": ts.country_iso3,
                "family": ts.family,
                "clock_type": ts.clock_type,
                "causal_class": ts.causal_class,
                "verdict": str(entry.get("verdict", m1.get("m1_tier", ""))),
                "se_semantics": ts.se_semantics,
                "n_obs": int(ts.t_years.size),
                "t_min": round(t_min, 4),
                "t_max": round(t_max, 4),
                "span_yr": round(span_yr, 4),
                "t_years": _array_to_strict_list(ts.t_years, 4),
                "year_ref": [int(y) for y in ts.year_ref.tolist()],
                "dt_prev": _array_to_strict_list(dt_prev, 4),
                "exog_shock_flag": [int(f) for f in ts.exog_shock_flag.tolist()],
                "channels": channels_out,
                "canonical_plane": self._plane_summary_dict(ts.family),
                "quality_summary": quality_summary,
                "context_overlays": self.get_context_overlays(ts.tensor_id, ts.country_iso3),
                "oracle_truth": None,
            }
        )

    def build_oracle_sample(
        self,
        oracle_id: str,
        params: Optional[Mapping[str, Any]] = None,
    ) -> Tuple[OracleSample, Tuple[str, str], Dict[str, Any]]:
        """Genera una muestra sintética real usando los módulos congelados de `oracles/`."""
        oid = str(oracle_id or "P1_DAMPED").strip().upper()
        p_in = dict(params or {})

        # Buscar defaults del preset si existen
        defaults: Dict[str, Any] = {
            "n_obs": 120,
            "span_yr": 60.0,
            "r_cycles": 3.2,
            "zeta": 0.08 if oid != "P3_HOPF" else 0.0,
            "regime": "GSJS_OPT",
            "seed": 20261120,
        }
        for preset in ORACLE_PRESETS:
            if preset["oracle_id"] == oid:
                defaults.update(preset["default_params"])
                break

        n_obs = max(12, min(1000, int(float(p_in.get("n_obs", defaults["n_obs"])))))
        span_yr = max(10.0, min(300.0, float(p_in.get("span_yr", defaults["span_yr"]))))
        r_cycles = max(0.5, min(15.0, float(p_in.get("r_cycles", defaults["r_cycles"]))))
        zeta = max(0.0, min(2.0, float(p_in.get("zeta", defaults["zeta"]))))
        seed = int(float(p_in.get("seed", defaults["seed"])))
        regime_raw = str(p_in.get("regime", defaults["regime"])).strip().upper()
        regime = _normalize_oracle_regime(regime_raw)

        t_years = np.linspace(1960.0, 1960.0 + span_yr, n_obs, dtype=np.float64)
        mean_dt = span_yr / max(float(n_obs - 1), 1.0)
        clock_type = _infer_clock_type(mean_dt)

        pair_mode_design = (
            "ideology_polarization"
            if oid in {"P8_HORSESHOE", "N8_MONOTONE_COUPLED"}
            else "conjugate_2d"
        )
        design = GridDesign(
            design_id=f"STUDIO_{oid}_{n_obs}",
            family_archetype="STUDIO_SYNTHETIC",
            clock_type=clock_type,
            t_years=t_years,
            eta_opt_by_ch=(0.04, 0.04),
            eta_pes_by_ch=(0.25, 0.25),
            pair_mode=pair_mode_design,
            source_note=f"Malla sintética uniforme Studio (N={n_obs}, Span={span_yr:.1f} yr).",
        )
        rng = np.random.default_rng(seed)

        if oid == "P1_DAMPED":
            sample = generate_p1_damped(design, regime, rng, r_cycles=r_cycles, zeta=max(zeta, 0.01))
            ch_names = ("osc_x_position", "osc_y_conjugate")
        elif oid == "P2_THERMOSTAT":
            sample = generate_p2_thermostat(design, regime, rng, r_cycles=r_cycles)
            ch_names = ("citizen_mood_M", "elite_policy_P")
        elif oid == "P3_HOPF":
            sample = generate_p3_hopf(design, regime, rng, r_cycles=r_cycles)
            ch_names = ("hopf_x_state", "hopf_y_state")
        elif oid == "N2_OU1D":
            scale = max(zeta, 0.10) / 0.50
            theta0 = max(0.06, 0.32 * scale)
            theta1 = max(0.08, 0.48 * scale)
            x0 = simulate_ou_1d_exact(design.t_years, theta0, 1.0, rng)
            x1 = simulate_ou_1d_exact(design.t_years, theta1, 1.0, rng)
            X_clean = ensure_f64_c(np.column_stack((x0, x1)))
            X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)
            truth = AnalyticalTruth(
                oracle_id="N2_OU1D",
                is_null=True,
                has_true_cycle=False,
                has_true_chirality=False,
                true_eigenvalues_real=(-theta0, -theta1),
                true_eigenvalues_imag=(0.0, 0.0),
                true_lz_sign=0,
                pair_mode="conjugate_2d",
                notes=(
                    f"Ruido rojo Ornstein-Uhlenbeck 1D independiente por canal "
                    f"(theta0={theta0:.2f}, theta1={theta1:.2f}, sin ciclo)."
                ),
            )
            sample = OracleSample("N2_OU1D", design.design_id, regime, design.t_years, X_clean, X_obs, se_obs, truth)
            ch_names = ("ou_red_noise_x", "ou_red_noise_y")
        elif oid in BIVARIATE_POSITIVE_GENERATORS:
            gen_fn = BIVARIATE_POSITIVE_GENERATORS[oid]
            sample = gen_fn(design, regime, rng)
            ch_names = ("ideology_I", "polarization_P") if oid == "P8_HORSESHOE" else ("oracle_x", "oracle_y")
        elif oid in BIVARIATE_NULL_GENERATORS:
            gen_fn = BIVARIATE_NULL_GENERATORS[oid]
            sample = gen_fn(design, regime, rng)
            ch_names = ("null_x", "null_y")
        else:
            raise KeyError(
                f"Oráculo desconocido '{oid}'. Disponibles: P1_DAMPED, P2_THERMOSTAT, P3_HOPF, N2_OU1D."
            )

        used_params = {
            "oracle_id": oid,
            "n_obs": n_obs,
            "span_yr": round(span_yr, 4),
            "r_cycles": round(r_cycles, 4),
            "zeta": round(zeta, 4),
            "regime": regime_raw,
            "engine_noise_regime": regime,
            "seed": seed,
        }
        return sample, ch_names, used_params

    def oracle_sample_to_truth_dict(
        self,
        sample: OracleSample,
        used_params: Mapping[str, Any],
    ) -> Dict[str, Any]:
        tr = sample.truth
        return sanitize_json(
            {
                "oracle_id": tr.oracle_id,
                "is_null": bool(tr.is_null),
                "has_true_cycle": bool(tr.has_true_cycle),
                "has_true_chirality": bool(tr.has_true_chirality),
                "has_true_horseshoe": bool(tr.has_true_horseshoe),
                "has_period_drift": bool(tr.has_period_drift),
                "true_period_yr": _safe_float(tr.true_period_yr, 4),
                "true_damping_ratio": _safe_float(tr.true_damping_ratio, 4),
                "true_eigenvalues_real": [_safe_float(v, 5) for v in tr.true_eigenvalues_real],
                "true_eigenvalues_imag": [_safe_float(v, 5) for v in tr.true_eigenvalues_imag],
                "true_lz_sign": int(tr.true_lz_sign),
                "pair_mode": tr.pair_mode,
                "notes": tr.notes,
                "params": dict(used_params),
            }
        )

    def get_oracle_payload(
        self,
        oracle_id: str,
        params: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Devuelve el payload exacto de `GET /api/series?oracle_id=...`."""
        sample, ch_names, used_params = self.build_oracle_sample(oracle_id, params)
        t = sample.t_years
        n = int(t.size)
        dt_prev = np.zeros(n, dtype=np.float64)
        if n > 1:
            dt_prev[1:] = np.diff(t)
        year_ref = np.floor(t).astype(np.int32)
        mean_dt = float(np.mean(dt_prev[1:])) if n > 1 else 0.0
        max_gap = float(np.max(dt_prev[1:])) if n > 1 else 0.0
        cv_dt = float(np.std(dt_prev[1:]) / mean_dt) if (n > 1 and mean_dt > 1e-12) else 0.0
        clock_type = _infer_clock_type(mean_dt)

        channels_out: List[Dict[str, Any]] = []
        snr_vals: List[float] = []
        for j in range(2):
            v_tot = float(np.var(sample.X_obs[:, j], ddof=1)) if n > 1 else 1.0
            se_col = sample.se_obs[:, j]
            fin = se_col[np.isfinite(se_col)]
            if fin.size > 0 and v_tot > 1e-12:
                v_noise = float(np.mean(fin * fin))
                v_sig = max(v_tot - v_noise, 1e-12)
                snr_db: Optional[float] = round(10.0 * math.log10(v_sig / max(v_noise, 1e-12)), 3)
                snr_vals.append(snr_db)
            else:
                snr_db = None

            channels_out.append(
                {
                    "index": j,
                    "name": ch_names[j],
                    "causal_class": "A",
                    "se_semantics": "sampling_error" if fin.size > 0 else "none",
                    "deterministic_counter": False,
                    "wsindy_derivative_allowed": True,
                    "logit_applied": False,
                    "snr_db": snr_db,
                    "n_eff_raw": round(float(n), 3),
                    "values_raw": _array_to_strict_list(sample.X_obs[:, j], 6),
                    "values_unbounded": _array_to_strict_list(sample.X_obs[:, j], 6),
                    "se": _array_to_strict_list(sample.se_obs[:, j], 6),
                }
            )

        truth_dict = self.oracle_sample_to_truth_dict(sample, used_params)
        oid = sample.truth.oracle_id
        return sanitize_json(
            {
                "kind": "oracle",
                "tensor_id": f"ORACLE_{oid}",
                "country_iso3": "SYN",
                "family": f"ORACLE_{oid}",
                "clock_type": clock_type,
                "causal_class": "A",
                "verdict": "ORACULO_SINTETICO",
                "se_semantics": "sampling_error" if sample.noise_regime != "CLEAN" else "none",
                "n_obs": n,
                "t_min": round(float(t[0]), 4),
                "t_max": round(float(t[-1]), 4),
                "span_yr": round(float(t[-1] - t[0]), 4),
                "t_years": _array_to_strict_list(t, 4),
                "year_ref": [int(y) for y in year_ref.tolist()],
                "dt_prev": _array_to_strict_list(dt_prev, 4),
                "exog_shock_flag": [0] * n,
                "channels": channels_out,
                "canonical_plane": {
                    "plane_id": f"oracle_{oid.lower()}_2d",
                    "pair_mode": sample.truth.pair_mode,
                    "channel_names": list(ch_names),
                    "is_derived": False,
                    "hypotheses": ["ORACLE_GROUND_TRUTH"],
                },
                "quality_summary": {
                    "m1_tier": "ORACULO_SINTETICO",
                    "m2_grid_class": "uniform" if cv_dt < 0.05 else "irregular",
                    "m2_mean_dt_yr": round(mean_dt, 4),
                    "m2_max_gap_yr": round(max_gap, 4),
                    "m2_cv_dt": round(cv_dt, 4),
                    "m5_min_snr_db": min(snr_vals) if snr_vals else None,
                    "m5_min_n_eff_raw": round(float(n), 3),
                },
                "context_overlays": {
                    "cabinet_episodes": [],
                    "pelt_breaks": None,
                    "sealed_reference": {"source": "NONE", "summary": {}},
                },
                "oracle_truth": truth_dict,
            }
        )
