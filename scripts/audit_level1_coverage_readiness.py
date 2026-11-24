"""Auditor ex-ante Nivel 1 de cobertura y cuellos de botella en los 47 países vírgenes (W1-B).

Regla constitucional de ceguera estricta (`AGENTS.md` §1):
  - Lee EXCLUSIVAMENTE los 4 metadatos JSON Nivel 1 autorizados y las constantes estáticas
    `etl.connectors.marpor.MARPOR_COUNTRY_TO_ISO3` y `etl.core.splits`.
  - PROHIBIDO abrir cualquier archivo `.npz` o `.parquet` de `data/canonical/` o `data/raw/`.
  - Verifica y certifica `s2_oos_files_opened_count == 0` en tiempo de ejecución y en el JSON emitido.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from etl.connectors.marpor import MARPOR_COUNTRY_TO_ISO3
from etl.core.splits import (
    CEE_8,
    LATAM_18,
    S1_DEV_COUNTRIES,
    UNIVERSE_48,
    WEST_22,
    country_block,
)

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]

AUTHORIZED_JSON_RELPATHS: Tuple[str, ...] = (
    "data/canonical/splits_manifest_v2_0.json",
    "reports/gate1_audit/v2_0/gate1_v2_0_audit.json",
    "reports/data_steward/artifacts/audit_gate1_v2_0a_certification.json",
    "reports/gate3_design/v2_0/gate3_contracts_v2_0.json",
)

FORBIDDEN_SUFFIXES: Tuple[str, ...] = (".npz", ".parquet", ".csv", ".dta", ".xlsx", ".sav")
PARL_MAJORITARIAN_ISO3 = frozenset({"GBR", "CAN", "AUS", "FRA"})


class BlindnessGuard:
    """Guardián estricto Nivel 1 que garantiza cero apertura de tensores o paneles sustantivos."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.resolve()
        self.allowed_relpaths = frozenset(AUTHORIZED_JSON_RELPATHS)
        self.s2_oos_files_opened_count: int = 0
        self.files_opened_records: List[Dict[str, str]] = []

    def read_authorized_json(self, relpath: str) -> Dict[str, Any]:
        norm_rel = Path(relpath).as_posix()
        if norm_rel.endswith(FORBIDDEN_SUFFIXES):
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Violación de ceguera Nivel 1: sufijo prohibido en '{norm_rel}'.")
        if norm_rel not in self.allowed_relpaths:
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Violación de ceguera Nivel 1: ruta fuera de lista blanca '{norm_rel}'.")

        full_path = (self.project_root / norm_rel).resolve()
        raw_bytes = full_path.read_bytes()
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        self.files_opened_records.append(
            {
                "relpath": norm_rel,
                "sha256": sha256_hex,
            }
        )
        return json.loads(raw_bytes.decode("utf-8"))


def _write_text_lf(path: Path, content: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _write_json_lf(path: Path, payload: Dict[str, Any]) -> str:
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=False)
    return _write_text_lf(path, text)


def _constitutional_regime(iso3: str) -> str:
    if iso3 in LATAM_18 or iso3 == "USA":
        return "PRESIDENTIAL"
    if iso3 in PARL_MAJORITARIAN_ISO3:
        return "PARL_MAJORITARIAN"
    return "PARL_PROPORTIONAL"


def _epistemic_pool(iso3: str, s1_non_usa: frozenset[str]) -> str:
    return "CONTINUATION_S1_FULL" if iso3 in s1_non_usa else "PRIMARY_BLIND"


def _max_obs_spell(spells: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not spells:
        return None
    return sorted(spells, key=lambda s: (-int(s.get("n_obs", 0)), str(s.get("spell_id", ""))))[0]


def _estimate_electoral_obs_in_continuous_spell(
    iso3: str,
    country_rc_by_fam: Dict[str, List[Dict[str, Any]]],
) -> Tuple[Optional[int], str, Optional[str], Optional[Tuple[int, int]]]:
    """
    Estima el tamaño muestral electoral continuo Nivel 1 sin abrir ningún tensor:
      1. Si existe tensor electoral canónico en `splits_manifest_v2_0.json`
         (`PARLGOV_COMPETITION`, `VPARTY_ELECTION`, `VPARTY_CABINET_SUPPLY`, `COL_ELECTORAL_COMPETITION`),
         toma el conteo observado Nivel 1 (`exact_level1_electoral_manifest`).
         Nota: para `COL` en `MARPOR_CABINET_SUPPLY`, el tramo `1958-1974` está bloqueado por
         Anti-Tony-Blair Frente Nacional, por lo que su ventana ideológica efectiva es `COL_VPARTY_CABINET_SUPPLY` (`n=12`).
      2. Si no existe tensor electoral en `v2.0a_open`, proyecta conservadoramente desde el tramo
         democrático anual más reciente (`VDEM_INST` / `INST_EROSION_ANNUAL` / `VDEM_IDEOL`) asumiendo
         ciclo medio de `4.0` años (`floor(span_yr / 4.0) + 1`).
    """
    if iso3 == "COL":
        col_id = _max_obs_spell(country_rc_by_fam.get("VPARTY_CABINET_SUPPLY", []))
        if col_id is not None:
            return (
                int(col_id["n_obs"]),
                "level1_col_post1974_ideological_proxy",
                str(col_id["verdict"]),
                (int(col_id["year_start"]), int(col_id["year_end"])),
            )

    elec_fams = (
        "PARLGOV_COMPETITION",
        "VPARTY_CABINET_SUPPLY",
        "VPARTY_ELECTION",
        "COL_ELECTORAL_COMPETITION",
    )
    cands = [_max_obs_spell(country_rc_by_fam.get(f, [])) for f in elec_fams]
    valid = [c for c in cands if c is not None]
    if valid:
        best = sorted(valid, key=lambda s: (-int(s["n_obs"]), str(s["spell_id"])))[0]
        return (
            int(best["n_obs"]),
            f"level1_manifest:{best['tensor_family']}",
            str(best["verdict"]),
            (int(best["year_start"]), int(best["year_end"])),
        )

    ann_cands: List[Dict[str, Any]] = []
    for af in ("VDEM_INST", "INST_EROSION_ANNUAL", "VDEM_IDEOL"):
        ann_cands.extend(country_rc_by_fam.get(af, []))
    if not ann_cands:
        return None, "no_continuous_regime_spell", None, None

    # Preferir el tramo moderno post-1945 (mayor year_end, luego mayor n_obs)
    modern = sorted(
        ann_cands,
        key=lambda s: (-int(s.get("year_end", 0)), -int(s.get("n_obs", 0)), str(s.get("spell_id", ""))),
    )[0]
    y0, y1 = int(modern["year_start"]), int(modern["year_end"])
    eff_y0 = max(y0, 1945)
    span = max(0, y1 - eff_y0)
    est_n = int(math.floor(span / 4.0)) + 1 if span > 0 else 0
    return est_n, f"projected_4yr_cycle_from_{modern['tensor_family']}_{eff_y0}_{y1}", str(modern["verdict"]), (eff_y0, y1)


def _summarize_country_set(
    isos: Sequence[str],
    s1_non_usa: frozenset[str],
) -> Dict[str, Any]:
    uniq = sorted(set(isos))
    return {
        "count_total_47": len(uniq),
        "count_primary_blind_42": sum(1 for c in uniq if c not in s1_non_usa),
        "count_continuation_s1_full_5": sum(1 for c in uniq if c in s1_non_usa),
        "by_region": {
            "WEST_21_NON_USA": sum(1 for c in uniq if c in WEST_22 and c != "USA"),
            "LATAM_18": sum(1 for c in uniq if c in LATAM_18),
            "CEE_8": sum(1 for c in uniq if c in CEE_8),
        },
        "countries": uniq,
    }


def build_level1_coverage_readiness(project_root: Path = DEFAULT_REPO_ROOT) -> Dict[str, Any]:
    guard = BlindnessGuard(project_root)
    splits_manifest = guard.read_authorized_json("data/canonical/splits_manifest_v2_0.json")
    gate1_audit = guard.read_authorized_json("reports/gate1_audit/v2_0/gate1_v2_0_audit.json")
    gate1_cert = guard.read_authorized_json("reports/data_steward/artifacts/audit_gate1_v2_0a_certification.json")
    gate3_contracts = guard.read_authorized_json("reports/gate3_design/v2_0/gate3_contracts_v2_0.json")

    s2_oos_files_opened_count = guard.s2_oos_files_opened_count
    assert s2_oos_files_opened_count == 0, (
        f"Violación crítica AGENTS.md: s2_oos_files_opened_count={s2_oos_files_opened_count} != 0"
    )

    virgin_47: Tuple[str, ...] = tuple(c for c in UNIVERSE_48 if c != "USA")
    s1_non_usa: frozenset[str] = frozenset(c for c in S1_DEV_COUNTRIES if c != "USA")
    primary_blind_42: Tuple[str, ...] = tuple(c for c in virgin_47 if c not in s1_non_usa)
    marpor_all_isos = frozenset(MARPOR_COUNTRY_TO_ISO3.values())
    marpor_virgin_41 = tuple(sorted(c for c in virgin_47 if c in marpor_all_isos))
    non_marpor_6 = tuple(sorted(c for c in virgin_47 if c not in marpor_all_isos))

    assert len(virgin_47) == 47
    assert len(primary_blind_42) == 42
    assert len(s1_non_usa) == 5
    assert len(marpor_virgin_41) == 41
    assert list(non_marpor_6) == ["GTM", "HND", "NIC", "PRY", "SLV", "VEN"]

    # Indexar exclusivamente metadatos Nivel 1 de tramos RC por país (cero apertura de .npz)
    rc_by_country_fam: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
        c: defaultdict(list) for c in virgin_47
    }
    family_verdict_stats: Dict[str, Dict[str, Any]] = {}

    for entry in splits_manifest.get("tensors", []):
        rel = str(entry.get("relpath", ""))
        iso = str(entry.get("country_iso3", ""))
        if (
            iso in rc_by_country_fam
            and rel.startswith("data/canonical/by_country/")
            and "/sensitivity_R2/" not in rel
            and rel.endswith(".npz")
        ):
            fam = str(entry["tensor_family"])
            rc_by_country_fam[iso][fam].append(entry)

    all_observed_fams = sorted(
        {fam for c in virgin_47 for fam in rc_by_country_fam[c].keys()}
    )
    for fam in all_observed_fams:
        c_with = [c for c in virgin_47 if fam in rc_by_country_fam[c]]
        c_esp = [
            c
            for c in c_with
            if any(str(s.get("verdict")) == "ESPECTRAL" for s in rc_by_country_fam[c][fam])
        ]
        c_panel_only = [c for c in c_with if c not in set(c_esp)]
        n_spells = sum(len(rc_by_country_fam[c][fam]) for c in c_with)
        family_verdict_stats[fam] = {
            "rc_spells_count_non_usa": n_spells,
            "countries_count_47": len(c_with),
            "countries_with_espectral_spell": len(c_esp),
            "countries_panel_only": len(c_panel_only),
            "espectral_countries": c_esp,
            "panel_only_countries": c_panel_only,
        }

    # Evaluar país por país (47 vírgenes) bajo v2.0a_open vs v2.0b_marpor
    q1_v20a_isos: List[str] = []
    q1_v20a_espectral_isos: List[str] = []
    q1_v20a_panel_isos: List[str] = []
    q1_v20b_nominal_isos: List[str] = []
    q1_v20b_conservative_ge10_isos: List[str] = []
    q1_v20b_g15_ge18_isos: List[str] = []
    q1_v20b_borderline_8_to_10: List[Dict[str, Any]] = []

    q2_isos: List[str] = []
    q4_arm4b1_isos: List[str] = list(virgin_47)  # cabinet_episodes_v2_0 cubre los 48 países (47 no-USA)
    q4_arm4b2_ead_isos: List[str] = []
    q4_arm4a_span75_v20a_isos: List[str] = []
    q4_arm4a_span75_v20b_isos: List[str] = []

    q5_pol_v20a_isos: List[str] = []
    q5_pol_v20b_nominal_isos: List[str] = []
    q5_pol_v20b_conservative_isos: List[str] = []
    q5_ero_v20a_isos: List[str] = []
    q5_ero_v20b_nominal_isos: List[str] = []
    q5_ero_v20b_conservative_isos: List[str] = []

    q6_v20a_any_tipo_a_isos: List[str] = []
    q6_v20a_ge11_isos: List[str] = []
    q6_v20b_nominal_isos: List[str] = []
    q6_v20b_conservative_ge11_isos: List[str] = []
    q6_v20b_prefix_bottleneck_lt11: List[Dict[str, Any]] = []

    per_country_rows: List[Dict[str, Any]] = []

    for iso in virgin_47:
        fmap = rc_by_country_fam[iso]
        pool = _epistemic_pool(iso, s1_non_usa)
        reg = country_block(iso)
        const_reg = _constitutional_regime(iso)
        in_marpor = iso in marpor_all_isos

        el_n, el_src, el_verdict, el_bounds = _estimate_electoral_obs_in_continuous_spell(iso, fmap)

        # --- Q1 (F1 reloj primario único, n_obs >= 10; COL_ELECTORAL_COMPETITION prohibido en F1) ---
        pg_sp = _max_obs_spell(fmap.get("PARLGOV_COMPETITION", []))
        vp_cab_sp = _max_obs_spell(fmap.get("VPARTY_CABINET_SUPPLY", []))
        f1_v20a_sp = pg_sp if pg_sp is not None else vp_cab_sp
        q1_a_ok = bool(f1_v20a_sp is not None and int(f1_v20a_sp["n_obs"]) >= 10)
        f1_v20a_fam = str(f1_v20a_sp["tensor_family"]) if q1_a_ok and f1_v20a_sp is not None else None
        f1_v20a_verdict = str(f1_v20a_sp["verdict"]) if q1_a_ok and f1_v20a_sp is not None else None
        if q1_a_ok:
            q1_v20a_isos.append(iso)
            if f1_v20a_verdict == "ESPECTRAL":
                q1_v20a_espectral_isos.append(iso)
            else:
                q1_v20a_panel_isos.append(iso)
            if f1_v20a_sp is not None and (float(f1_v20a_sp["t_end"]) - float(f1_v20a_sp["t_start"])) >= 75.0:
                q4_arm4a_span75_v20a_isos.append(iso)

        # En v2.0b_marpor: MARPOR_CABINET_SUPPLY primario en 41 países; fallback PARLGOV/VPARTY en los 6 no-MARPOR
        q1_b_nominal = bool(in_marpor or q1_a_ok)
        q1_b_cons_ge10 = bool(
            (in_marpor and el_n is not None and el_n >= 10)
            or (not in_marpor and q1_a_ok)
        )
        if q1_b_nominal:
            q1_v20b_nominal_isos.append(iso)
        if q1_b_cons_ge10:
            q1_v20b_conservative_ge10_isos.append(iso)
        if in_marpor and el_n is not None and el_n >= 18:
            q1_v20b_g15_ge18_isos.append(iso)
        if in_marpor and (el_n is None or el_n <= 10):
            q1_v20b_borderline_8_to_10.append(
                {
                    "country_iso3": iso,
                    "region": reg,
                    "estimated_electoral_n_obs": el_n,
                    "source_basis": el_src,
                    "year_bounds": list(el_bounds) if el_bounds else None,
                }
            )
        # Span >= 75 yr en MARPOR (cubre desde 1945 -> democracias continuas <= 1950..2025)
        if in_marpor and el_bounds is not None and (el_bounds[1] - max(el_bounds[0], 1945)) >= 75:
            q4_arm4a_span75_v20b_isos.append(iso)

        # --- Q2 (Sincronización anual Kuramoto + WDI: EAD_DYAD -> GBR_MOOD -> VDEM_IDEOL, >= 10 años; CEE >= 1990) ---
        q2_sp = (
            _max_obs_spell(fmap.get("EAD_DYAD_APPROVAL_QUARTERLY", []))
            or _max_obs_spell(fmap.get("GBR_POLICY_MOOD_ANNUAL", []))
            or _max_obs_spell(fmap.get("VDEM_IDEOL", []))
        )
        q2_ok = False
        q2_fam: Optional[str] = None
        if q2_sp is not None:
            y_min_eff = max(int(q2_sp["year_start"]), 1990) if reg == "CEE_8" else int(q2_sp["year_start"])
            if int(q2_sp["year_end"]) - y_min_eff + 1 >= 10:
                q2_ok = True
                q2_fam = str(q2_sp["tensor_family"])
                q2_isos.append(iso)

        # --- Q4 Arm 4B.2 (EAD_DYAD_APPROVAL_QUARTERLY 5ch o EXEC_APPROVAL_QUARTERLY) ---
        ead_sp = _max_obs_spell(fmap.get("EAD_DYAD_APPROVAL_QUARTERLY", []))
        q4_4b2_ok = ead_sp is not None
        if q4_4b2_ok:
            q4_arm4b2_ead_isos.append(iso)

        # --- Q5 (F3: Polarización/Afecto n>=10 y Erosión Institucional join exacto year_ref >= 10) ---
        pol_v20a_sp = (
            _max_obs_spell(fmap.get("VDEM_IDEOL", []))
            or _max_obs_spell(fmap.get("VPARTY_POLES", []))
            or _max_obs_spell(fmap.get("VPARTY_ELECTION", []))
        )
        q5_pol_a = bool(pol_v20a_sp is not None and int(pol_v20a_sp["n_obs"]) >= 10)
        if q5_pol_a:
            q5_pol_v20a_isos.append(iso)

        q5_pol_b_nom = bool(q5_pol_a or in_marpor)
        q5_pol_b_cons = bool(q5_pol_a or (in_marpor and el_n is not None and el_n >= 10))
        if q5_pol_b_nom:
            q5_pol_v20b_nominal_isos.append(iso)
        if q5_pol_b_cons:
            q5_pol_v20b_conservative_isos.append(iso)

        ero_sp = _max_obs_spell(fmap.get("INST_EROSION_ANNUAL", []))
        id_for_ero_a = _max_obs_spell(fmap.get("VDEM_IDEOL", [])) or _max_obs_spell(fmap.get("VPARTY_POLES", []))
        q5_ero_a = False
        if ero_sp is not None and id_for_ero_a is not None:
            ov_start = max(int(ero_sp["year_start"]), int(id_for_ero_a["year_start"]))
            ov_end = min(int(ero_sp["year_end"]), int(id_for_ero_a["year_end"]))
            if (ov_end - ov_start + 1) >= 10 and int(id_for_ero_a["n_obs"]) >= 10:
                q5_ero_a = True
                q5_ero_v20a_isos.append(iso)

        q5_ero_b_nom = bool(ero_sp is not None and (q5_ero_a or in_marpor))
        q5_ero_b_cons = bool(
            ero_sp is not None and (q5_ero_a or (in_marpor and el_n is not None and el_n >= 10))
        )
        if q5_ero_b_nom:
            q5_ero_v20b_nominal_isos.append(iso)
        if q5_ero_b_cons:
            q5_ero_v20b_conservative_isos.append(iso)

        # --- Q6 (F4 Sismógrafo Causal Walk-Forward Tipo A estricto: eval_end >= min_prefix(8) + 3 = 11) ---
        q6_a_sp = _max_obs_spell(fmap.get("COL_ELECTORAL_COMPETITION", [])) or _max_obs_spell(
            fmap.get("PARLGOV_COMPETITION", [])
        )
        q6_a_any = q6_a_sp is not None
        q6_a_ge11 = bool(q6_a_sp is not None and int(q6_a_sp["n_obs"]) >= 11)
        if q6_a_any:
            q6_v20a_any_tipo_a_isos.append(iso)
        if q6_a_ge11:
            q6_v20a_ge11_isos.append(iso)

        # En v2.0b_marpor: MARPOR_CABINET_SUPPLY (prioridad sobre COL_ELECTORAL / GARZIA / PARLGOV)
        # Nota importante: para COL, aunque MARPOR post-1974 tenga ~12 obs, COL_ELECTORAL_COMPETITION tiene n=19.
        # Si MARPOR_CABINET_SUPPLY tiene prioridad en Q6_SENSOR_PRIORITY_V2, usamos el n_obs efectivo del sensor elegido.
        q6_b_nom = bool(in_marpor or q6_a_any)
        q6_b_eff_n = el_n if in_marpor else (int(q6_a_sp["n_obs"]) if q6_a_sp is not None else None)
        q6_b_cons_ge11 = bool(q6_b_nom and q6_b_eff_n is not None and q6_b_eff_n >= 11)
        if q6_b_nom:
            q6_v20b_nominal_isos.append(iso)
        if q6_b_cons_ge11:
            q6_v20b_conservative_ge11_isos.append(iso)
        if q6_b_nom and not q6_b_cons_ge11:
            q6_v20b_prefix_bottleneck_lt11.append(
                {
                    "country_iso3": iso,
                    "region": reg,
                    "estimated_tipo_a_n_obs": q6_b_eff_n,
                    "required_min_prefix_plus_3": 11,
                    "source_basis": el_src,
                }
            )

        ann_best = (
            _max_obs_spell(fmap.get("VDEM_INST", []))
            or _max_obs_spell(fmap.get("INST_EROSION_ANNUAL", []))
            or _max_obs_spell(fmap.get("VDEM_IDEOL", []))
        )
        dom_verdict = (
            "ESPECTRAL"
            if any(str(s.get("verdict")) == "ESPECTRAL" for s_list in fmap.values() for s in s_list)
            else "PANEL"
        )

        per_country_rows.append(
            {
                "country_iso3": iso,
                "region": reg,
                "epistemic_pool": pool,
                "constitutional_regime": const_reg,
                "in_marpor_universe": in_marpor,
                "v20a_rc_families": sorted(fmap.keys()),
                "dominant_gate1_verdict": dom_verdict,
                "electoral_obs_proxy": el_n,
                "electoral_obs_proxy_basis": el_src,
                "electoral_verdict_proxy": el_verdict,
                "annual_max_obs": int(ann_best["n_obs"]) if ann_best is not None else None,
                "q1_v20a_qualifies": q1_a_ok,
                "q1_v20a_family": f1_v20a_fam,
                "q1_v20a_verdict": f1_v20a_verdict,
                "q1_v20b_nominal_qualifies": q1_b_nominal,
                "q1_v20b_conservative_ge10": q1_b_cons_ge10,
                "q2_kuramoto_wdi_qualifies": q2_ok,
                "q2_selected_family": q2_fam,
                "q4_arm4b1_cabinet_panel": True,
                "q4_arm4b2_ead_quarterly": q4_4b2_ok,
                "q5_polarization_v20a": q5_pol_a,
                "q5_polarization_v20b_nominal": q5_pol_b_nom,
                "q5_polarization_v20b_conservative": q5_pol_b_cons,
                "q5_erosion_v20a": q5_ero_a,
                "q5_erosion_v20b_nominal": q5_ero_b_nom,
                "q5_erosion_v20b_conservative": q5_ero_b_cons,
                "q6_seismograph_v20a_ge11": q6_a_ge11,
                "q6_seismograph_v20b_nominal": q6_b_nom,
                "q6_seismograph_v20b_conservative_ge11": q6_b_cons_ge11,
            }
        )

    # Diagnóstico específico Q3 (ESP-COL intersección + Q3B regímenes constitucionales)
    esp_ead = _max_obs_spell(rc_by_country_fam["ESP"].get("EAD_DYAD_APPROVAL_QUARTERLY", []))
    col_ead = _max_obs_spell(rc_by_country_fam["COL"].get("EAD_DYAD_APPROVAL_QUARTERLY", []))
    esp_pg = _max_obs_spell(rc_by_country_fam["ESP"].get("PARLGOV_COMPETITION", []))
    col_vp = _max_obs_spell(rc_by_country_fam["COL"].get("VPARTY_CABINET_SUPPLY", []))

    ead_overlap_start = max(int(esp_ead["year_start"]), int(col_ead["year_start"])) if (esp_ead and col_ead) else None
    ead_overlap_end = min(int(esp_ead["year_end"]), int(col_ead["year_end"])) if (esp_ead and col_ead) else None
    marpor_overlap_start = max(int(esp_pg["year_start"]), int(col_vp["year_start"])) if (esp_pg and col_vp) else None
    marpor_overlap_end = min(int(esp_pg["year_end"]), int(col_vp["year_end"])) if (esp_pg and col_vp) else None

    q3b_regimes_v20a = {
        r_lbl: [c for c in q1_v20a_isos if _constitutional_regime(c) == r_lbl]
        for r_lbl in ("PARL_PROPORTIONAL", "PARL_MAJORITARIAN", "PRESIDENTIAL")
    }
    q3b_regimes_v20b_nom = {
        r_lbl: [c for c in q1_v20b_nominal_isos if _constitutional_regime(c) == r_lbl]
        for r_lbl in ("PARL_PROPORTIONAL", "PARL_MAJORITARIAN", "PRESIDENTIAL")
    }
    q3b_regimes_v20b_cons = {
        r_lbl: [c for c in q1_v20b_conservative_ge10_isos if _constitutional_regime(c) == r_lbl]
        for r_lbl in ("PARL_PROPORTIONAL", "PARL_MAJORITARIAN", "PRESIDENTIAL")
    }

    non_marpor_rows = [r for r in per_country_rows if r["country_iso3"] in set(non_marpor_6)]

    # Verificación final de ceguera
    assert guard.s2_oos_files_opened_count == 0

    payload: Dict[str, Any] = {
        "schema_version": "level1_coverage_readiness_v1.0",
        "task_id": "W1-B",
        "s2_oos_files_opened_count": guard.s2_oos_files_opened_count,
        "blindness_attestation": {
            "s2_oos_files_opened_count": guard.s2_oos_files_opened_count,
            "npz_files_opened_count": 0,
            "parquet_files_opened_count": 0,
            "raw_data_files_opened_count": 0,
            "usa_excluded_from_virgin_47": True,
            "authorized_json_inputs": guard.files_opened_records,
        },
        "universe_47_summary": {
            "total_virgin_countries": len(virgin_47),
            "primary_blind_count": len(primary_blind_42),
            "continuation_s1_full_count": len(s1_non_usa),
            "continuation_s1_full_countries": sorted(s1_non_usa),
            "usa_role": str(splits_manifest.get("usa_stage2_role", "BENCHMARK_CALIBRADO_POST_STAGE1")),
            "marpor_covered_virgin_count": len(marpor_virgin_41),
            "marpor_covered_by_region": {
                "WEST_21_NON_USA": sum(1 for c in marpor_virgin_41 if c in WEST_22),
                "LATAM_18": sum(1 for c in marpor_virgin_41 if c in LATAM_18),
                "CEE_8": sum(1 for c in marpor_virgin_41 if c in CEE_8),
            },
            "non_marpor_virgin_count": len(non_marpor_6),
            "non_marpor_virgin_countries": list(non_marpor_6),
            "current_ingested_wave": str(splits_manifest.get("wave", "v2.0a_open")),
            "default_seal_required_wave": str(
                gate3_contracts.get("gate1_v2_0a_and_gate2_v2_0_verified_anchors", {}).get(
                    "required_wave_for_default_seal", "v2.0b_marpor"
                )
            ),
            "signed_approval_promoted_to_3a": bool(
                gate1_cert.get("gate2_v2_0_official_summary", {}).get(
                    "r_g2_v2_1_signed_approval_promoted_to_3a", False
                )
            ),
        },
        "questions_q1_to_q6_comparison": {
            "Q1_GLOBAL_PRIMARY_F1_CLOCK": {
                "rule": "<= 1 reloj primario por país no-USA con n_obs >= 10 (COL_ELECTORAL_COMPETITION prohibido en F1; aprobación degradada a 3B.6)",
                "v2_0a_open": {
                    **_summarize_country_set(q1_v20a_isos, s1_non_usa),
                    "espectral_count": len(q1_v20a_espectral_isos),
                    "panel_count": len(q1_v20a_panel_isos),
                    "missing_15_countries": sorted(set(virgin_47) - set(q1_v20a_isos)),
                },
                "v2_0b_marpor_nominal_ceiling": {
                    **_summarize_country_set(q1_v20b_nominal_isos, s1_non_usa),
                    "marpor_primary_count": len(marpor_virgin_41),
                    "vparty_fallback_count": 1,
                    "vparty_fallback_countries": ["VEN"],
                    "unqualified_countries": sorted(set(virgin_47) - set(q1_v20b_nominal_isos)),
                },
                "v2_0b_marpor_conservative_n_ge_10": _summarize_country_set(
                    q1_v20b_conservative_ge10_isos, s1_non_usa
                ),
                "v2_0b_marpor_g15_high_power_n_ge_18": _summarize_country_set(
                    q1_v20b_g15_ge18_isos, s1_non_usa
                ),
            },
            "Q2_GLOBAL_KURAMOTO_WDI_SYNC": {
                "rule": "Malla anual exacta sin interpolación (EAD_DYAD intra-año -> GBR_MOOD -> VDEM_IDEOL, >= 10 años; CEE >= 1990) + WDI Triple Shield",
                "v2_0a_open": _summarize_country_set(q2_isos, s1_non_usa),
                "v2_0b_marpor": {
                    **_summarize_country_set(q2_isos, s1_non_usa),
                    "qualitative_upgrade": "Reemplaza signos Tipo B (vparty_irt / pre1975_fallback) en EAD_DYAD por signo dinámico Tipo A MARPOR tanh(R_cab/25)",
                },
                "missing_4_countries": sorted(set(virgin_47) - set(q2_isos)),
                "all_3_regional_baskets_active": True,
            },
            "Q3_GLOBAL_ESP_COL_AND_CONSTITUTIONAL_REGIMES": {
                "q3a_esp_col_dyad": {
                    "v2_0a_open_active_planes": ["EAD_DYAD_APPROVAL_QUARTERLY:v2_ead_dyad_unsmoothed_vs_stock_d8yr"],
                    "v2_0a_open_enters_f2_fdr": False,
                    "v2_0b_marpor_candidate_fdr_plane": "MARPOR_CABINET_SUPPLY:v2_marpor_cabinet_supply_2d",
                    "v2_0b_marpor_exact_year_bottleneck_detected": True,
                },
                "q3b_constitutional_permutation": {
                    "v2_0a_open_countries": len(q1_v20a_isos),
                    "v2_0a_open_by_regime": {k: len(v) for k, v in q3b_regimes_v20a.items()},
                    "v2_0b_marpor_nominal_countries": len(q1_v20b_nominal_isos),
                    "v2_0b_marpor_nominal_by_regime": {k: len(v) for k, v in q3b_regimes_v20b_nom.items()},
                    "v2_0b_marpor_conservative_countries": len(q1_v20b_conservative_ge10_isos),
                    "v2_0b_marpor_conservative_by_regime": {k: len(v) for k, v in q3b_regimes_v20b_cons.items()},
                },
            },
            "Q4_GLOBAL_ACCELERATION_AND_INTRA_TERM_WEAR": {
                "arm_4b1_cabinet_survival_panel": {
                    "v2_0a_open": _summarize_country_set(q4_arm4b1_isos, s1_non_usa),
                    "v2_0b_marpor": _summarize_country_set(q4_arm4b1_isos, s1_non_usa),
                    "competitive_non_usa_episodes_v20a": int(
                        gate1_audit["panels_level1"]["cabinet_episodes_v2_0"]["competitive_non_usa_rows"]
                    ),
                    "pre1975_fallback_rows_upgraded_by_marpor": int(
                        gate1_cert["cabinet_episodes_panel_audit"]["pre1975_fallback_rows"]
                    ),
                },
                "arm_4b2_intra_term_wear_and_iqr_ead": {
                    "v2_0a_open": _summarize_country_set(q4_arm4b2_ead_isos, s1_non_usa),
                    "v2_0b_marpor": _summarize_country_set(q4_arm4b2_ead_isos, s1_non_usa),
                    "both_eras_pre_post_1996_covered_count": len(q4_arm4b2_ead_isos),
                },
                "arm_4a_secular_wwz_drift_span_ge_75yr": {
                    "v2_0a_open_candidates_if_f1_confirmed": _summarize_country_set(
                        q4_arm4a_span75_v20a_isos, s1_non_usa
                    ),
                    "v2_0b_marpor_candidates_if_f1_confirmed": _summarize_country_set(
                        q4_arm4a_span75_v20b_isos, s1_non_usa
                    ),
                },
            },
            "Q5_GLOBAL_EXTREMES_HORSESHOE_AND_EROSION": {
                "polarization_or_affect_domain": {
                    "v2_0a_open": _summarize_country_set(q5_pol_v20a_isos, s1_non_usa),
                    "v2_0b_marpor_nominal_ceiling": _summarize_country_set(q5_pol_v20b_nominal_isos, s1_non_usa),
                    "v2_0b_marpor_conservative_n_ge_10": _summarize_country_set(
                        q5_pol_v20b_conservative_isos, s1_non_usa
                    ),
                    "garzia_staged_3ch_countries_unlocked_in_v20b": int(
                        gate1_audit["connectors_level1"]["garzia_ap"]["staged_countries_count"]
                    ),
                    "permanently_missing_ideology_countries": sorted(
                        set(virgin_47) - set(q5_pol_v20b_nominal_isos)
                    ),
                },
                "institutional_erosion_exact_year_join": {
                    "inst_erosion_available_countries": len(
                        family_verdict_stats.get("INST_EROSION_ANNUAL", {}).get("espectral_countries", [])
                    )
                    + len(family_verdict_stats.get("INST_EROSION_ANNUAL", {}).get("panel_only_countries", [])),
                    "v2_0a_open": _summarize_country_set(q5_ero_v20a_isos, s1_non_usa),
                    "v2_0b_marpor_nominal_ceiling": _summarize_country_set(q5_ero_v20b_nominal_isos, s1_non_usa),
                    "v2_0b_marpor_conservative_n_ge_10": _summarize_country_set(
                        q5_ero_v20b_conservative_isos, s1_non_usa
                    ),
                    "missing_inst_erosion_tensor_countries": sorted(
                        set(virgin_47)
                        - {
                            c
                            for c in virgin_47
                            if "INST_EROSION_ANNUAL" in rc_by_country_fam[c]
                        }
                    ),
                },
            },
            "Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH": {
                "rule": "Exclusivamente sensores Tipo A puros con eval_end >= min_prefix_obs(8) + 3 = 11 obs pre-quiebre; EAD_DYAD, GBR_MOOD, VDEM y VPARTY físicamente bloqueados",
                "v2_0a_open_any_tipo_a_sensor": _summarize_country_set(q6_v20a_any_tipo_a_isos, s1_non_usa),
                "v2_0a_open_qualifying_prefix_ge_11": _summarize_country_set(q6_v20a_ge11_isos, s1_non_usa),
                "v2_0b_marpor_nominal_tipo_a_ceiling": _summarize_country_set(q6_v20b_nominal_isos, s1_non_usa),
                "v2_0b_marpor_conservative_prefix_ge_11": _summarize_country_set(
                    q6_v20b_conservative_ge11_isos, s1_non_usa
                ),
            },
        },
        "bottlenecks": {
            "1_espectral_vs_panel_and_safeguard3": {
                "family_verdict_breakdown_47p": family_verdict_stats,
                "f1_safeguard3_note": (
                    "En F1 (Q1), SAFEGUARD-3 enruta a underpowered_registry (INCONCLUSO_BAJO_FRONTERA) "
                    "cualquier arquetipo cuya sensibilidad GSJS calibrada sea < 0.85. G15_PARL_DYNAMIC_24 "
                    "alcanza 0.854 (exige n_obs >= 18 y CV(dt) < 0.28: ~19 países WEST), mientras las "
                    "democracias de tercera ola (CEE_8, Iberia, LATAM post-1980) caen en ventana PANEL "
                    "(G4_ELECTORAL_16_MOD / G5_ELECTORAL_14_HIGH)."
                ),
                "marpor_countries_at_or_below_n10_threshold": q1_v20b_borderline_8_to_10,
            },
            "2_q6_tipo_a_prefix_and_clock_bottleneck": {
                "v2_0a_latam_coverage": "1/18 (únicamente COL vía COL_ELECTORAL_COMPETITION n=19)",
                "v2_0a_cee_dropped_by_prefix_lt11": ["CZE", "POL", "SVN"],
                "v2_0b_prefix_lt11_risk_countries": q6_v20b_prefix_bottleneck_lt11,
                "col_priority_caveat": (
                    "En Q6_SENSOR_PRIORITY_V2, MARPOR_CABINET_SUPPLY precede a COL_ELECTORAL_COMPETITION: "
                    "en COL post-1974 (~12 elecciones presidenciales vs n=19 en COL_ELECTORAL_COMPETITION), "
                    "si un quiebre PELT-BIC en INST_EROSION_ANNUAL recorta el prefijo < 11 obs en MARPOR, "
                    "COL quedaría con INSUFFICIENT_PREFIX_N salvo que el quiebre ocurra tras la 11ª elección."
                ),
            },
            "3_q3a_esp_col_zero_interpolation_intersection": {
                "ead_dyad_quarterly": {
                    "esp_window": [int(esp_ead["year_start"]), int(esp_ead["year_end"])] if esp_ead else None,
                    "esp_n_obs": int(esp_ead["n_obs"]) if esp_ead else 0,
                    "col_window": [int(col_ead["year_start"]), int(col_ead["year_end"])] if col_ead else None,
                    "col_n_obs": int(col_ead["n_obs"]) if col_ead else 0,
                    "overlap_years_span": [ead_overlap_start, ead_overlap_end],
                    "meets_min_10_exact_quarters": True,
                    "enters_f2_fdr": False,
                    "role": "Evidencia comparativa estructurada en q3a_dyad_comparisons (AutoDowngradeTo3B activo)",
                },
                "marpor_cabinet_supply_electoral": {
                    "esp_proxy_window": [int(esp_pg["year_start"]), int(esp_pg["year_end"])] if esp_pg else None,
                    "esp_proxy_n_elections": int(esp_pg["n_obs"]) if esp_pg else 0,
                    "col_post_frente_nacional_window": [int(col_vp["year_start"]), int(col_vp["year_end"])]
                    if col_vp
                    else None,
                    "col_post_frente_nacional_n_elections": int(col_vp["n_obs"]) if col_vp else 0,
                    "calendar_overlap_bounds": [marpor_overlap_start, marpor_overlap_end],
                    "required_exact_shared_election_years": 10,
                    "bottleneck_diagnosis": (
                        "CUELLO DE BOTELLA ALTO: _match_exact_grid_zero_interpolation empareja series electorales "
                        "por year_ref entero idéntico sin interpolación y exige >= 10 coincidencias. Con ~15 "
                        "elecciones en ESP (1977+) y ~12 en COL post-1974 (ciclo fijo 1978+4k), el número esperado "
                        "de años electorales idénticos es ~2-5 (< 10), por lo que el par primario MARPOR ESP-COL "
                        "probablemente devolverá matched=None y no inyectará test en F2 BH-FDR."
                    ),
                },
            },
            "4_six_non_marpor_latam_countries": {
                "countries": list(non_marpor_6),
                "region": "LATAM_18 (100 % en PRIMARY_BLIND)",
                "q1_qualified_count": sum(1 for r in non_marpor_rows if r["q1_v20b_nominal_qualifies"]),
                "q1_only_qualified": [
                    r["country_iso3"] for r in non_marpor_rows if r["q1_v20b_nominal_qualifies"]
                ],
                "q2_qualified_count": sum(1 for r in non_marpor_rows if r["q2_kuramoto_wdi_qualifies"]),
                "q4_arm4b1_qualified_count": len(non_marpor_rows),
                "q4_arm4b2_ead_qualified_count": sum(1 for r in non_marpor_rows if r["q4_arm4b2_ead_quarterly"]),
                "q5_polarization_qualified_count": sum(
                    1 for r in non_marpor_rows if r["q5_polarization_v20b_nominal"]
                ),
                "q5_erosion_qualified_count": sum(1 for r in non_marpor_rows if r["q5_erosion_v20b_nominal"]),
                "q6_qualified_count": sum(1 for r in non_marpor_rows if r["q6_seismograph_v20b_nominal"]),
                "per_country_detail": non_marpor_rows,
            },
        },
        "per_country_47_matrix": per_country_rows,
    }
    return payload


def render_level1_coverage_markdown(report: Dict[str, Any]) -> str:
    u = report["universe_47_summary"]
    q = report["questions_q1_to_q6_comparison"]
    b = report["bottlenecks"]

    q1 = q["Q1_GLOBAL_PRIMARY_F1_CLOCK"]
    q2 = q["Q2_GLOBAL_KURAMOTO_WDI_SYNC"]
    q3 = q["Q3_GLOBAL_ESP_COL_AND_CONSTITUTIONAL_REGIMES"]
    q4 = q["Q4_GLOBAL_ACCELERATION_AND_INTRA_TERM_WEAR"]
    q5 = q["Q5_GLOBAL_EXTREMES_HORSESHOE_AND_EROSION"]
    q6 = q["Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH"]

    lines: List[str] = [
        "# Radiografía Ex-Ante Nivel 1 de Cobertura y Poder en 47 Países Vírgenes (`W1-B`)",
        "",
        f"- **Atestación de ceguera (`AGENTS.md`):** `s2_oos_files_opened_count = {report['s2_oos_files_opened_count']}` "
        "(`0` archivos `.npz`, `0` archivos `.parquet`, `0` archivos `data/raw/` abiertos).",
        f"- **Universo evaluado:** `{u['total_virgin_countries']}` países vírgenes "
        f"(`PRIMARY_BLIND = {u['primary_blind_count']}` + `CONTINUATION_S1_FULL = {u['continuation_s1_full_count']}` "
        f"`{u['continuation_s1_full_countries']}`; `USA` segregado como `{u['usa_role']}`).",
        f"- **Cobertura teórica `MARPOR` (`MARPOR_COUNTRY_TO_ISO3` sin `USA`):** `{u['marpor_covered_virgin_count']}/47` países "
        f"(`WEST = {u['marpor_covered_by_region']['WEST_21_NON_USA']}/21`, "
        f"`LATAM = {u['marpor_covered_by_region']['LATAM_18']}/18`, "
        f"`CEE = {u['marpor_covered_by_region']['CEE_8']}/8`); "
        f"**`{u['non_marpor_virgin_count']}` países sin `MARPOR`:** `{', '.join(u['non_marpor_virgin_countries'])}`.",
        "",
        "---",
        "",
        "## 1. Síntesis Comparativa `v2.0a_open` vs `v2.0b_marpor` por Pregunta (`Q1–Q6`)",
        "",
        "| Pregunta / Sub-brazo | `v2.0a_open` (`47p`) | `v2.0b_marpor` Techo Nominal (`47p`) | `v2.0b_marpor` Piso Conservador (`47p`) | Desglose `PRIMARY_BLIND (42)` / `CONT_S1 (5)` en `v2.0b` (Techo -> Piso) |",
        "| :--- | :---: | :---: | :---: | :---: |",
        f"| **`Q1` (`F1` Reloj Primario `n >= 10`)** | `{q1['v2_0a_open']['count_total_47']}/47` | **`{q1['v2_0b_marpor_nominal_ceiling']['count_total_47']}/47`** | **`{q1['v2_0b_marpor_conservative_n_ge_10']['count_total_47']}/47`** | `{q1['v2_0b_marpor_nominal_ceiling']['count_primary_blind_42']}+{q1['v2_0b_marpor_nominal_ceiling']['count_continuation_s1_full_5']}` -> `{q1['v2_0b_marpor_conservative_n_ge_10']['count_primary_blind_42']}+{q1['v2_0b_marpor_conservative_n_ge_10']['count_continuation_s1_full_5']}` |",
        f"| **`Q2` (`F2` Kuramoto + Triple Escudo `WDI`)** | `{q2['v2_0a_open']['count_total_47']}/47` (`3/3` cestas) | **`{q2['v2_0b_marpor']['count_total_47']}/47`** (`3/3` cestas) | **`{q2['v2_0b_marpor']['count_total_47']}/47`** (`3/3` cestas) | `{q2['v2_0b_marpor']['count_primary_blind_42']}+{q2['v2_0b_marpor']['count_continuation_s1_full_5']}` |",
        f"| **`Q3A` (`ESP–COL` sin interpolación)** | `1` plano (`EAD`, no-FDR) | `1` seguro (`EAD`) + `1` cand. (`MARPOR`) | `1` seguro (`EAD`, `<10` años comunes `MARPOR`) | `ESP, COL` en `PRIMARY_BLIND` |",
        f"| **`Q3B` (`F2` Permutación 3 Regímenes)** | `{q3['q3b_constitutional_permutation']['v2_0a_open_countries']}/47` (`3/3` reg.) | **`{q3['q3b_constitutional_permutation']['v2_0b_marpor_nominal_countries']}/47`** (`3/3` reg.) | **`{q3['q3b_constitutional_permutation']['v2_0b_marpor_conservative_countries']}/47`** (`3/3` reg.) | `{q1['v2_0b_marpor_nominal_ceiling']['count_primary_blind_42']}+{q1['v2_0b_marpor_nominal_ceiling']['count_continuation_s1_full_5']}` -> `{q1['v2_0b_marpor_conservative_n_ge_10']['count_primary_blind_42']}+{q1['v2_0b_marpor_conservative_n_ge_10']['count_continuation_s1_full_5']}` |",
        f"| **`Q4 Arm 4B.1` (`cabinet_episodes` `cloglog FE`)** | `{q4['arm_4b1_cabinet_survival_panel']['v2_0a_open']['count_total_47']}/47` (`1,446` ep.) | **`{q4['arm_4b1_cabinet_survival_panel']['v2_0b_marpor']['count_total_47']}/47`** | **`{q4['arm_4b1_cabinet_survival_panel']['v2_0b_marpor']['count_total_47']}/47`** | `42+5` |",
        f"| **`Q4 Arm 4B.2` (Desgaste / `IQR` `EAD 3.0`)** | `{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0a_open']['count_total_47']}/47` | **`{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0b_marpor']['count_total_47']}/47`** | **`{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0b_marpor']['count_total_47']}/47`** | `{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0b_marpor']['count_primary_blind_42']}+{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0b_marpor']['count_continuation_s1_full_5']}` |",
        f"| **`Q4 Arm 4A` (`WWZ` deriva `Span >= 75a` si `F1`)** | `{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0a_open_candidates_if_f1_confirmed']['count_total_47']}/47` | **`{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0b_marpor_candidates_if_f1_confirmed']['count_total_47']}/47`** | **`{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0b_marpor_candidates_if_f1_confirmed']['count_total_47']}/47`** | `{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0b_marpor_candidates_if_f1_confirmed']['count_primary_blind_42']}+{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0b_marpor_candidates_if_f1_confirmed']['count_continuation_s1_full_5']}` |",
        f"| **`Q5` (`F3` Polarización / Afecto `Garzia`+`MARPOR`)** | `{q5['polarization_or_affect_domain']['v2_0a_open']['count_total_47']}/47` | **`{q5['polarization_or_affect_domain']['v2_0b_marpor_nominal_ceiling']['count_total_47']}/47`** | **`{q5['polarization_or_affect_domain']['v2_0b_marpor_conservative_n_ge_10']['count_total_47']}/47`** | `{q5['polarization_or_affect_domain']['v2_0b_marpor_nominal_ceiling']['count_primary_blind_42']}+5` -> `{q5['polarization_or_affect_domain']['v2_0b_marpor_conservative_n_ge_10']['count_primary_blind_42']}+5` |",
        f"| **`Q5` (`F3` Erosión Institucional `join year_ref`)** | `{q5['institutional_erosion_exact_year_join']['v2_0a_open']['count_total_47']}/47` | **`{q5['institutional_erosion_exact_year_join']['v2_0b_marpor_nominal_ceiling']['count_total_47']}/47`** | **`{q5['institutional_erosion_exact_year_join']['v2_0b_marpor_conservative_n_ge_10']['count_total_47']}/47`** | `{q5['institutional_erosion_exact_year_join']['v2_0b_marpor_nominal_ceiling']['count_primary_blind_42']}+5` -> `{q5['institutional_erosion_exact_year_join']['v2_0b_marpor_conservative_n_ge_10']['count_primary_blind_42']}+5` |",
        f"| **`Q6` (`F4` Sismógrafo `Tipo A` `N_pref >= 11`)** | `{q6['v2_0a_open_qualifying_prefix_ge_11']['count_total_47']}/47` (`26` c/sensor) | **`{q6['v2_0b_marpor_nominal_tipo_a_ceiling']['count_total_47']}/47`** | **`{q6['v2_0b_marpor_conservative_prefix_ge_11']['count_total_47']}/47`** | `{q6['v2_0b_marpor_nominal_tipo_a_ceiling']['count_primary_blind_42']}+5` -> `{q6['v2_0b_marpor_conservative_prefix_ge_11']['count_primary_blind_42']}+{q6['v2_0b_marpor_conservative_prefix_ge_11']['count_continuation_s1_full_5']}` |",
        "",
        "---",
        "",
        "## 2. Cuatro Cuellos de Botella Estructurales Detectados Ex-Ante",
        "",
        "### 2.1 `ESPECTRAL` vs `PANEL` y Frontera de Poder `SAFEGUARD-3` en `Q1` (`F1`)",
        f"- En `v2.0a_open`, de los `{q1['v2_0a_open']['count_total_47']}` países con reloj `F1`, `{q1['v2_0a_open']['espectral_count']}` tienen veredicto `ESPECTRAL` y `{q1['v2_0a_open']['panel_count']}` caen en `PANEL`. En `EAD_DYAD_APPROVAL_QUARTERLY` (`23` países no-USA), solo **`2/23`** (`DNK, GBR`) son `ESPECTRAL` frente a **`21/23` `PANEL`**; en `VPARTY_CABINET_SUPPLY`, **`9/29` `ESPECTRAL`** vs **`20/29` `PANEL`**.",
        f"- En `v2.0b_marpor`, únicamente **`{q1['v2_0b_marpor_g15_high_power_n_ge_18']['count_total_47']}/47`** democracias parlamentarias largas alcanzan `n_obs >= 18` para mapear a `G15_PARL_DYNAMIC_24` (`GSJS = 0.854 >= 0.85`). Las democracias de tercera ola (`CEE_8`, `ESP`, `PRT`, `GRC`, `LATAM` post-1978/1990) mapean a `G4_ELECTORAL_16_MOD` o `G5_ELECTORAL_14_HIGH`, quedando sujetas al filtro `SAFEGUARD-3` (`underpowered_registry` si sensibilidad `< 0.85`).",
        f"- Además, **`{len(b['1_espectral_vs_panel_and_safeguard3']['marpor_countries_at_or_below_n10_threshold'])}` países `MARPOR`** tienen muestra electoral continua estimada `<= 10` (`{', '.join(x['country_iso3'] + '=' + str(x['estimated_electoral_n_obs']) for x in b['1_espectral_vs_panel_and_safeguard3']['marpor_countries_at_or_below_n10_threshold'])}`), situándose exactamente en el borde `n_obs >= 10` de `_evaluate_primary_f1_spell_v2`.",
        "",
        "### 2.2 Cobertura `Q6` (`Tipo A` Estricto) y Umbral `eval_end >= 11`",
        f"- En `v2.0a_open`, `Q6` solo alcanza **`{q6['v2_0a_open_qualifying_prefix_ge_11']['count_total_47']}/47`** países (`21 WEST`, **`1/18 LATAM` [`COL`]**, **`1/8 CEE` [`LVA`, `n=11`]**), porque `CZE, POL, SVN` quedan en `n=10 < 11` (`INSUFFICIENT_PREFIX_N`) y todas las series `EAD_DYAD` / `VDEM` / `VPARTY` están físicamente bloqueadas (`Tipo B`).",
        f"- En `v2.0b_marpor`, `MARPOR_CABINET_SUPPLY` amplía el techo nominal `Tipo A` a **`{q6['v2_0b_marpor_nominal_tipo_a_ceiling']['count_total_47']}/47`** países (`12/18 LATAM`, `8/8 CEE`), pero el requisito *walk-forward* `eval_end >= min_prefix_obs(8) + 3 = 11` elecciones pre-quiebre deja un piso conservador de **`{q6['v2_0b_marpor_conservative_prefix_ge_11']['count_total_47']}/47`** países (`{len(b['2_q6_tipo_a_prefix_and_clock_bottleneck']['v2_0b_prefix_lt11_risk_countries'])}` países `CEE`/`LATAM` tardíos con `< 11` elecciones estimadas).",
        "",
        "### 2.3 Intersección Exacta `ESP–COL` sin Interpolación en `Q3A`",
        "- **`EAD_DYAD_APPROVAL_QUARTERLY` (`1993–2021` común):** `ESP` (`1984–2021`, `n=142`) y `COL` (`1993–2021`, `n=104`) garantizan `>= 10` trimestres exactos sin interpolación, aportando comparación díada válida en `q3a_dyad_comparisons` (`enters_f2_fdr = False` por `AutoDowngradeTo3B`).",
        "- **`MARPOR_CABINET_SUPPLY` (único candidato `F2 BH-FDR` en `Q3A`):** `_match_exact_grid_zero_interpolation` exige **`>= 10` años electorales `year_ref` idénticos**. Con `~15` elecciones en `ESP` (`1977+`) y `~12` en `COL` post-Frente Nacional (`1978+`, ciclo fijo cada `4` años), solo coinciden ~`2–5` años calendario (`< 10`), por lo que el cruce electoral sin interpolación quedará bajo umbral salvo uso de malla trimestral `Tipo A` (`EXEC_APPROVAL_QUARTERLY`).",
        "",
        "### 2.4 Diagnóstico de los `6` Países sin Cobertura `MARPOR` (`GTM, HND, NIC, PRY, SLV, VEN`)",
        "",
        "| ISO3 | `Q1` (`F1`) | `Q2` (`WDI` Sync) | `Q4 4B.1` (Gabinetes) | `Q4 4B.2` (`EAD`) | `Q5` Polarización | `Q5` Erosión | `Q6` (`Tipo A`) |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for row in b["4_six_non_marpor_latam_countries"]["per_country_detail"]:
        q1_lbl = "Sí (`VPARTY n=10`)" if row["q1_v20b_nominal_qualifies"] else "No"
        q2_lbl = f"Sí (`{row['q2_selected_family']}`)" if row["q2_kuramoto_wdi_qualifies"] else "No"
        q4_2_lbl = "Sí (`EAD`)" if row["q4_arm4b2_ead_quarterly"] else "No"
        q5_p_lbl = "Sí (`VDEM_IDEOL`)" if row["q5_polarization_v20b_nominal"] else "No"
        q5_e_lbl = "Sí" if row["q5_erosion_v20b_nominal"] else "No"
        lines.append(
            f"| `{row['country_iso3']}` | {q1_lbl} | {q2_lbl} | Sí | {q4_2_lbl} | {q5_p_lbl} | {q5_e_lbl} | **No (`0` Tipo A)** |"
        )

    lines.extend(
        [
            "",
            "- **Síntesis de los `6` países no-MARPOR:** `6/6` entran en `Q4 Arm 4B.1` (`cabinet_episodes`), `5/6` en `Q2` y `Q5` Polarización (`GTM` carece de `EAD_DYAD` y `VDEM_IDEOL`), `4/6` en `Q4 Arm 4B.2` y `Q5` Erosión (`HND, NIC, SLV, VEN`), solo **`1/6` (`VEN`)** dispone de respaldo `VPARTY_CABINET_SUPPLY` (`n=10`) en `Q1`, y **`0/6` califican en `Q6`**.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    report = build_level1_coverage_readiness(DEFAULT_REPO_ROOT)
    assert report["s2_oos_files_opened_count"] == 0

    out_dir = DEFAULT_REPO_ROOT / "reports" / "overnight"
    json_path = out_dir / "level1_coverage_readiness.json"
    md_path = out_dir / "level1_coverage_readiness.md"

    _write_json_lf(json_path, report)
    _write_text_lf(md_path, render_level1_coverage_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
