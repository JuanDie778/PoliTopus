"""Único punto autorizado de E/S empírica en `politopus/` (Gate 2 -> exclusivo `S1_DEV`).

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
    Clasifica la geometría natural de los dos canales observados:
      - `conjugate_2d`: par conjugado verdadero donde un canal impulsa/amortigua al otro con
        desfase de cuadratura (ej. `USA_THERMOSTAT_BIENNIAL`: Mood ciudadano vs Élite House).
      - `ideology_polarization`: eje ideológico `I(t)` + polarización `P(t)` donde una herradura
        simétrica `P ~ I^2` cancela `L_z(I, P)` (`VDEM_IDEOL`, `VPARTY_ELECTION`, `VOTEVIEW_HOUSE`).
      - `institutional_polarization`: poliarquía + polarización (`VDEM_INST`).
      - `competition_2d`: fragmentación + concentración partidista observacional `Tipo A`
        (`PARLGOV_COMPETITION`).
    """
    fam = str(family).strip().upper()
    if fam in {"USA_THERMOSTAT_BIENNIAL"}:
        return "conjugate_2d"
    if fam in {"VDEM_IDEOL", "VPARTY_ELECTION", "VOTEVIEW_HOUSE"}:
        return "ideology_polarization"
    if fam in {"VDEM_INST"}:
        return "institutional_polarization"
    if fam in {"PARLGOV_COMPETITION"}:
        return "competition_2d"
    return "ideology_polarization"


@dataclass(frozen=True)
class PoliSeries:
    """Contenedor en memoria `float64 C_CONTIGUOUS` de un tramo `S1_DEV` verificado."""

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


def load_s1_dev_tensor(
    artifact_path: Path,
    *,
    manifest_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
) -> PoliSeries:
    """Carga un único tensor `.npz` autorizado en Gate 2 vía `load_for_gate('G2', ...)`."""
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
    )


def iter_s1_dev_tensors(project_root: Optional[Path] = None) -> List[PoliSeries]:
    """
    Enumera y carga de forma determinista los 16 tensores `.npz` autorizados en `S1_DEV`.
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


__all__ = [
    "PoliSeries",
    "QuarantineViolationError",
    "classify_pair_mode",
    "extract_s1_dev_oracle_profiles",
    "iter_s1_dev_tensors",
    "load_s1_dev_tensor",
]
