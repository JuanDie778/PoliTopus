"""Serialización validada del contrato PoliStateTensor (.npz float64 C_CONTIGUOUS)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Sequence, Set

import numpy as np

from etl.pilot.download import compute_sha256

# Ventanas históricas predefinidas de choques exógenos globales (WWI, Gran Depresión, WWII, GFC, COVID)
GLOBAL_EXOG_WINDOWS = (
    (1914.5, 1919.0),
    (1929.8, 1933.5),
    (1939.6, 1945.8),
    (2008.6, 2010.0),
    (2020.1, 2021.9),
)


def build_exog_shock_flags(t_years: np.ndarray) -> np.ndarray:
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    flags = np.zeros(len(t), dtype=np.uint8)
    for lo, hi in GLOBAL_EXOG_WINDOWS:
        flags[(t >= lo) & (t <= hi)] = np.uint8(1)
    return np.ascontiguousarray(flags, dtype=np.uint8)


def save_poli_state_tensor(
    out_path: Path,
    *,
    t_years: np.ndarray,
    state_raw: np.ndarray,
    state_unbounded: np.ndarray,
    state_se: np.ndarray,
    exog_shock_flag: np.ndarray,
    metadata: Dict[str, Any],
    staging_timestamps: Set[float],
) -> Dict[str, Any]:
    """
    Valida invariantes físicas/memoria y persiste un PoliStateTensor `.npz`.
    Verifica explícitamente que todo `t_years` provenga del conjunto de observaciones
    reales en staging (cero interpolación).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(state_raw, dtype=np.float64)
    u = np.ascontiguousarray(state_unbounded, dtype=np.float64)
    se = np.ascontiguousarray(state_se, dtype=np.float64)
    fl = np.ascontiguousarray(exog_shock_flag, dtype=np.uint8)

    n = len(t)
    if n < 2:
        raise ValueError("PoliStateTensor requiere al menos 2 observaciones genuinas.")
    if not np.all(np.isfinite(t)) or not np.all(np.diff(t) > 0.0):
        raise ValueError("t_years debe ser finito y estrictamente creciente.")
    if x.ndim != 2 or x.shape[0] != n or x.shape[1] < 2:
        raise ValueError(f"state_raw debe tener forma (N, D>=2); recibido {x.shape}.")
    if u.shape != x.shape or se.shape != x.shape or len(fl) != n:
        raise ValueError("Incongruencia de dimensiones entre canales del tensor.")
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(u)):
        raise ValueError("state_raw y state_unbounded no admiten NaN ni Inf.")

    # Verificación estricta de cero interpolación: cada t debe existir en staging (redondeado a 1e-6)
    rounded_staging = {round(float(val), 6) for val in staging_timestamps}
    for tv in t:
        if round(float(tv), 6) not in rounded_staging:
            raise ValueError(f"Violación de cero interpolación: instante {tv} ausente en staging.")

    dt_prev = np.empty(n, dtype=np.float64)
    dt_prev[0] = 0.0
    dt_prev[1:] = np.diff(t)
    dt_prev = np.ascontiguousarray(dt_prev, dtype=np.float64)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    meta_str = json.dumps(metadata, ensure_ascii=False, sort_keys=True)

    np.savez(
        out_path,
        t_years=t,
        dt_prev=dt_prev,
        state_raw=x,
        state_unbounded=u,
        state_se=se,
        exog_shock_flag=fl,
        metadata_json=np.array(meta_str),
    )

    return {
        "spell_id": metadata["spell_id"],
        "country_iso3": metadata["country_iso3"],
        "tensor_family": metadata["tensor_family"],
        "regime_rule": metadata["regime_rule"],
        "relpath": out_path.as_posix(),
        "bytes": out_path.stat().st_size,
        "sha256": compute_sha256(out_path),
        "n_obs": int(n),
        "n_channels": int(x.shape[1]),
        "t_start": round(float(t[0]), 4),
        "t_end": round(float(t[-1]), 4),
        "verdict": metadata["quality"]["verdict"],
    }


def write_canonical_manifest(
    manifest_path: Path,
    tensor_records: Sequence[Dict[str, Any]],
) -> None:
    payload = {
        "manifest_version": "pilot_canonical_v0.1",
        "tensor_count": len(tensor_records),
        "tensors": list(tensor_records),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
