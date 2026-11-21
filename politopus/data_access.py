"""Único punto autorizado de E/S empírica en `politopus/` (Gate 2 -> `S1_DEV` + `S1_LONG_DEV`).

Todo acceso a `data/canonical/` pasa obligatoriamente por `etl.core.splits.load_for_gate("G2", ...)`.
Un guardarraíl AST estático (`tests/test_gate2_ast_quarantine.py`) y un tripwire en tiempo de
ejecución (`tests/test_gate2_runtime_tripwire.py`) prohíben cualquier lectura directa fuera de aquí.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np

from etl.core.splits import (
    QuarantineViolationError,
    load_for_gate,
    verify_splits_manifest_seal,
)

DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[1]


def classify_pair_mode(family: str) -> str:
    """
    Clasifica la geometría natural por defecto de una familia:
      - `conjugate_2d`: par conjugado verdadero donde un canal impulsa/amortigua al otro con
        desfase de cuadratura (`USA_THERMOSTAT_BIENNIAL`, `F1`, `F4`, `F5`, `F8`).
      - `ideology_kinematic`: dos centros ideológicos sin eje de polarización cuadrático (`F2a`, `F2b`);
        evalúa `(Ĩ, -dĨ/dt)` sin prueba `H1c`.
      - `ideology_polarization`: eje ideológico/afectivo `I(t)` + polarización `P(t)` (`VDEM_IDEOL`,
        `VPARTY_ELECTION`, `VOTEVIEW_HOUSE`, `F3a`, `F3b`, `F10`, `F10b`).
      - `institutional_polarization`: democracia/poliarquía + polarización/accountability (`VDEM_INST`, `F7`).
      - `competition_2d`: competencia electoral `Tipo A` (`PARLGOV_COMPETITION`, `F6`, `F9`).
    """
    fam = str(family).strip().upper()
    if fam in {
        "USA_THERMOSTAT_BIENNIAL",
        "USA_EXEC_COMPETITION_BIENNIAL",
        "USA_MACRO_POLITY_ANNUAL",
        "USA_MOOD_QUARTERLY",
        "USA_EXEC_APPROVAL_QUARTERLY",
    }:
        return "conjugate_2d"
    if fam in {"USA_VOTEVIEW_BICAMERAL_BIENNIAL", "USA_VOTEVIEW_TRIFECTA_BIENNIAL"}:
        return "ideology_kinematic"
    if fam in {
        "VDEM_IDEOL",
        "VPARTY_ELECTION",
        "VOTEVIEW_HOUSE",
        "USA_PARTY_POLES_HOUSE",
        "USA_PARTY_POLES_SENATE",
        "USA_ANES_AFFECT_BIENNIAL",
        "USA_ANES_PARTY_AFFECT_LIKES",
    }:
        return "ideology_polarization"
    if fam in {"VDEM_INST", "USA_INST_EROSION_ANNUAL"}:
        return "institutional_polarization"
    if fam in {"PARLGOV_COMPETITION", "USA_HOUSE_POPVOTE_BIENNIAL", "USA_PRES_ELECTION_INCUMBENCY"}:
        return "competition_2d"
    return "ideology_polarization"


@dataclass(frozen=True)
class PoliSeries:
    """Contenedor 2D en memoria `float64 C_CONTIGUOUS` proyectado y validado contra derivadas ilegales."""

    tensor_id: str
    relpath: str
    country_iso3: str
    family: str
    clock_type: str
    causal_class: str
    se_semantics: str
    pair_mode: str
    channel_names: Tuple[str, str]
    t_years: np.ndarray
    year_ref: np.ndarray
    X: np.ndarray  # state_unbounded (N, 2) float64 C_CONTIGUOUS
    X_raw: np.ndarray  # state_raw (N, 2) float64 C_CONTIGUOUS
    se: np.ndarray  # state_se (N, 2) float64 C_CONTIGUOUS (NaN si ausente)
    exog_shock_flag: np.ndarray  # (N,) uint8
    meta: Mapping[str, Any]
    derivative_guard_passed: bool = True
    plane_id: str = "legacy_2d"


@dataclass(frozen=True)
class PoliTensorND:
    """Contenedor multicanal `D >= 2` (`float64 C_CONTIGUOUS`) para `Gate 2 v1.2`."""

    tensor_id: str
    relpath: str
    country_iso3: str
    family: str
    clock_type: str
    causal_class: str
    se_semantics: str
    split_visibility: str
    gate2_bucket: str
    channel_names: Tuple[str, ...]
    channel_causal_classes: Tuple[str, ...]
    channel_se_semantics: Tuple[str, ...]
    deterministic_counter: Tuple[bool, ...]
    wsindy_derivative_allowed: Tuple[bool, ...]
    t_years: np.ndarray
    year_ref: np.ndarray
    X: np.ndarray  # state_unbounded (N, D)
    X_raw: np.ndarray  # state_raw (N, D)
    se: np.ndarray  # state_se (N, D)
    exog_shock_flag: np.ndarray  # (N,) uint8
    meta: Mapping[str, Any]


def load_s1_dev_tensor(
    artifact_path: Path,
    *,
    manifest_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
) -> PoliSeries:
    """Carga un único tensor `.npz` 2D autorizado en Gate 2 vía `load_for_gate('G2', ...)`."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    m_path = (manifest_path or (root / "data" / "canonical" / "splits_manifest.json")).resolve()
    payload = load_for_gate("G2", artifact_path, manifest_path=m_path, project_root=root)

    meta = payload["metadata"]
    arrays = payload["arrays"]

    t_years = np.ascontiguousarray(arrays["t_years"], dtype=np.float64)
    year_ref = np.ascontiguousarray(arrays["year_ref"], dtype=np.int32)
    X = np.ascontiguousarray(arrays["state_unbounded"], dtype=np.float64)
    X_raw = np.ascontiguousarray(arrays["state_raw"], dtype=np.float64)
    se = np.ascontiguousarray(arrays["state_se"], dtype=np.float64)
    shocks = np.ascontiguousarray(arrays["exog_shock_flag"], dtype=np.uint8)

    fam = str(meta.get("tensor_family", ""))
    ch_list = list(meta.get("channel_names", ["ch0", "ch1"]))
    ch_tuple = (str(ch_list[0]), str(ch_list[1]))
    deriv_list = list(meta.get("wsindy_derivative_allowed", [True, True]))
    det_list = list(meta.get("deterministic_counter", [False, False]))
    guard_ok = bool(all(deriv_list[:2]) and not any(det_list[:2]))
    rel = artifact_path.resolve().relative_to(root).as_posix()

    return PoliSeries(
        tensor_id=str(meta.get("spell_id", artifact_path.stem)),
        relpath=rel,
        country_iso3=str(meta.get("country_iso3", "")),
        family=fam,
        clock_type=str(meta.get("clock_type", "")),
        causal_class=str(meta.get("causal_class", "B")),
        se_semantics=str(meta.get("se_semantics", "none")),
        pair_mode=classify_pair_mode(fam),
        channel_names=ch_tuple,
        t_years=t_years,
        year_ref=year_ref,
        X=X,
        X_raw=X_raw,
        se=se,
        exog_shock_flag=shocks,
        meta=meta,
        derivative_guard_passed=guard_ok,
        plane_id="legacy_2d",
    )


def load_gate2_v12_tensor(
    artifact_path: Path,
    *,
    manifest_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
    gate2_bucket: str = "s1_dev_legacy",
) -> PoliTensorND:
    """Carga un tensor `.npz` multicanal (`D >= 2`) autorizado en Gate 2 v1.2 vía `load_for_gate('G2', ...)`."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    m_path = (manifest_path or (root / "data" / "canonical" / "splits_manifest.json")).resolve()
    payload = load_for_gate("G2", artifact_path, manifest_path=m_path, project_root=root)

    meta = payload["metadata"]
    arrays = payload["arrays"]

    t_years = np.ascontiguousarray(arrays["t_years"], dtype=np.float64)
    year_ref = np.ascontiguousarray(arrays["year_ref"], dtype=np.int32)
    X = np.ascontiguousarray(arrays["state_unbounded"], dtype=np.float64)
    X_raw = np.ascontiguousarray(arrays["state_raw"], dtype=np.float64)
    se = np.ascontiguousarray(arrays["state_se"], dtype=np.float64)
    shocks = np.ascontiguousarray(arrays["exog_shock_flag"], dtype=np.uint8)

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
    rel = artifact_path.resolve().relative_to(root).as_posix()

    return PoliTensorND(
        tensor_id=str(meta.get("spell_id", artifact_path.stem)),
        relpath=rel,
        country_iso3=str(meta.get("country_iso3", "")),
        family=str(meta.get("tensor_family", "")),
        clock_type=str(meta.get("clock_type", "")),
        causal_class=fam_causal,
        se_semantics=fam_se_sem,
        split_visibility=str(meta.get("split_visibility", "")),
        gate2_bucket=str(gate2_bucket),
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


def iter_s1_dev_tensors(project_root: Optional[Path] = None) -> List[PoliSeries]:
    """
    Enumera y carga de forma determinista los 16 tensores `.npz` legados en `S1_DEV`.
    Falla inmediatamente (`QuarantineViolationError`) si el sello SHA-256 o el conteo difieren.
    """
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    manifest_path = root / "data" / "canonical" / "splits_manifest.json"
    manifest_data = verify_splits_manifest_seal(manifest_path)

    npz_relpaths = sorted(
        rel for rel in manifest_data.get("s1_dev_relpaths", []) if str(rel).lower().endswith(".npz")
    )
    if len(npz_relpaths) != 16:
        raise QuarantineViolationError(
            f"Se esperaban exactamente 16 tensores .npz en S1_DEV; hallados {len(npz_relpaths)}."
        )

    series_list: List[PoliSeries] = []
    for rel in npz_relpaths:
        series_list.append(
            load_s1_dev_tensor(root / rel, manifest_path=manifest_path, project_root=root)
        )
    return series_list


def iter_gate2_v12_tensors(project_root: Optional[Path] = None) -> List[PoliTensorND]:
    """
    Enumera y carga de forma determinista todos los tensores `.npz` autorizados en `Gate 2 v1.2`
    (`s1_dev_relpaths` = 16 legados + `s1_dev_v12_ext_relpaths` >= 2 + `s1_long_dev_relpaths` >= 9),
    verificando el sello `splits_manifest.sha256` y que `S1_LONG_DEV` contenga exclusivamente `USA <= 1995`.
    """
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    manifest_path = root / "data" / "canonical" / "splits_manifest.json"
    manifest_data = verify_splits_manifest_seal(manifest_path)

    s1_leg = sorted(
        rel for rel in manifest_data.get("s1_dev_relpaths", []) if str(rel).lower().endswith(".npz")
    )
    s1_ext = sorted(
        rel for rel in manifest_data.get("s1_dev_v12_ext_relpaths", []) if str(rel).lower().endswith(".npz")
    )
    s1_long = sorted(
        rel for rel in manifest_data.get("s1_long_dev_relpaths", []) if str(rel).lower().endswith(".npz")
    )
    auth_all = sorted(
        rel for rel in manifest_data.get("gate2_authorized_relpaths", []) if str(rel).lower().endswith(".npz")
    )

    if len(s1_leg) != 16:
        raise QuarantineViolationError(
            f"Se esperaban exactamente 16 tensores .npz legados en s1_dev_relpaths; hallados {len(s1_leg)}."
        )
    if len(s1_ext) < 2:
        raise QuarantineViolationError(
            f"Se esperaban >= 2 tensores .npz en s1_dev_v12_ext_relpaths; hallados {len(s1_ext)}."
        )
    if len(s1_long) < 9:
        raise QuarantineViolationError(
            f"Se esperaban >= 9 tensores .npz en s1_long_dev_relpaths; hallados {len(s1_long)}."
        )
    expected_union = sorted(set(s1_leg) | set(s1_ext) | set(s1_long))
    if auth_all != expected_union:
        raise QuarantineViolationError(
            "Descalce entre gate2_authorized_relpaths y la unión (s1_dev_legacy | s1_dev_v12_ext | s1_long_dev)."
        )

    bucket_by_rel: Dict[str, str] = {}
    for r in s1_leg:
        bucket_by_rel[r] = "s1_dev_legacy"
    for r in s1_ext:
        bucket_by_rel[r] = "s1_dev_v12_ext"
    for r in s1_long:
        bucket_by_rel[r] = "s1_long_dev"

    out: List[PoliTensorND] = []
    for rel in auth_all:
        bkt = bucket_by_rel[rel]
        ts = load_gate2_v12_tensor(
            root / rel,
            manifest_path=manifest_path,
            project_root=root,
            gate2_bucket=bkt,
        )
        if bkt == "s1_long_dev" and (ts.country_iso3 != "USA" or int(np.max(ts.year_ref)) > 1995):
            raise QuarantineViolationError(
                f"Violación P1=Opción B en s1_long_dev: {ts.tensor_id} ({ts.country_iso3}, max_yr={int(np.max(ts.year_ref))})."
            )
        out.append(ts)
    return out


def extract_s1_dev_oracle_profiles(project_root: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    Extrae únicamente mallas `t_years` y cocientes adimensionales de ruido `(eta_opt, eta_pes)`
    de los 16 tensores `S1_DEV` para dimensionar los 6 arquetipos de `oracles/` sin pasar
    valores de estado ni abrir datos en cuarentena.
    """
    tensors = iter_s1_dev_tensors(project_root=project_root)
    profiles: List[Dict[str, Any]] = []
    for ts in tensors:
        by_ch = ts.meta.get("quality", {}).get("m5", {}).get("by_channel", {})
        eta_opt = []
        eta_pes = []
        for j, cname in enumerate(ts.channel_names):
            ch_m5 = by_ch.get(cname, {})
            snr_db = ch_m5.get("snr_db")
            eta_o = (10.0 ** (-float(snr_db) / 10.0)) if snr_db is not None else None

            v_raw = float(np.var(ts.X_raw[:, j], ddof=1)) if ts.X_raw.shape[0] > 1 else 0.0
            se_col = ts.se[:, j]
            fin = se_col[np.isfinite(se_col)]
            if fin.size > 0 and v_raw > 1e-12:
                eta_p: Optional[float] = float(np.mean(fin * fin)) / v_raw
            else:
                eta_p = None

            eta_opt.append(eta_o)
            eta_pes.append(eta_p)

        profiles.append(
            {
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "clock_type": ts.clock_type,
                "t_years": ts.t_years.copy(),
                "eta_opt_by_ch": tuple(eta_opt),
                "eta_pes_by_ch": tuple(eta_pes),
            }
        )
    return profiles


def extract_gate2_v12_oracle_profiles(project_root: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    Extrae únicamente mallas `t_years` y cocientes adimensionales de ruido `(eta_opt, eta_pes)`
    por canal de los tensores autorizados en `Gate 2 v1.2` (`S1_DEV + S1_LONG_DEV`) sin exponer
    valores de estado `X` a `oracles/`.
    """
    tensors = iter_gate2_v12_tensors(project_root=project_root)
    profiles: List[Dict[str, Any]] = []
    for ts in tensors:
        by_ch = ts.meta.get("quality", {}).get("m5", {}).get("by_channel", {})
        eta_opt = []
        eta_pes = []
        for j, cname in enumerate(ts.channel_names):
            ch_m5 = by_ch.get(cname, {})
            snr_db = ch_m5.get("snr_db")
            eta_o = (10.0 ** (-float(snr_db) / 10.0)) if snr_db is not None else None

            v_raw = float(np.var(ts.X_raw[:, j], ddof=1)) if ts.X_raw.shape[0] > 1 else 0.0
            se_col = ts.se[:, j]
            fin = se_col[np.isfinite(se_col)]
            if fin.size > 0 and v_raw > 1e-12:
                eta_p: Optional[float] = float(np.mean(fin * fin)) / v_raw
            else:
                eta_p = None

            eta_opt.append(eta_o)
            eta_pes.append(eta_p)

        profiles.append(
            {
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "clock_type": ts.clock_type,
                "gate2_bucket": ts.gate2_bucket,
                "channel_names": ts.channel_names,
                "t_years": ts.t_years.copy(),
                "eta_opt_by_ch": tuple(eta_opt),
                "eta_pes_by_ch": tuple(eta_pes),
            }
        )
    return profiles


__all__ = [
    "PoliSeries",
    "PoliTensorND",
    "QuarantineViolationError",
    "classify_pair_mode",
    "extract_gate2_v12_oracle_profiles",
    "extract_s1_dev_oracle_profiles",
    "iter_gate2_v12_tensors",
    "iter_s1_dev_tensors",
    "load_gate2_v12_tensor",
    "load_s1_dev_tensor",
]
