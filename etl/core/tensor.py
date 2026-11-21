"""Contrato PoliStateTensor v1.1 (.npz float64 C_CONTIGUOUS, un reloj por archivo, máscara de 4 bits)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Set, Tuple

import numpy as np

# Ventanas globales predefinidas para bit 0 de exog_shock_flag (Spec v1.0 §4.3)
GLOBAL_SHOCK_YEARS = (
    set(range(1914, 1919))
    | set(range(1929, 1934))
    | set(range(1939, 1946))
    | {2008, 2009}
    | {2020, 2021}
)

BIT_GLOBAL_SHOCK = np.uint8(1)       # bit 0
BIT_NATIONAL_RECESSION = np.uint8(2) # bit 1: Δ% PIB real < -2.0%
BIT_INTERNAL_CONFLICT = np.uint8(4)  # bit 2: conflicto armado interno
BIT_REGIME_TRANSITION = np.uint8(8)  # bit 3: cambio de RC en t ± 1

VALID_CLOCKS = {"annual", "biennial", "electoral", "quarterly"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def build_exog_shock_mask_v1(
    year_ref: np.ndarray,
    *,
    country_iso3: str,
    gdp_growth_lookup: Optional[Mapping[Tuple[str, int], float]] = None,
    conflict_lookup: Optional[Mapping[Tuple[str, int], bool]] = None,
    transition_lookup: Optional[Mapping[Tuple[str, int], bool]] = None,
) -> np.ndarray:
    """Construye la máscara determinista `exog_shock_flag` (`uint8`) de 4 bits (Spec v1.0 §4.3)."""
    y_arr = np.ascontiguousarray(year_ref, dtype=np.int32)
    flags = np.zeros(len(y_arr), dtype=np.uint8)
    iso = str(country_iso3)

    for idx, yr_val in enumerate(y_arr):
        yr = int(yr_val)
        mask_val = np.uint8(0)
        if yr in GLOBAL_SHOCK_YEARS:
            mask_val = np.uint8(mask_val | BIT_GLOBAL_SHOCK)
        if gdp_growth_lookup is not None:
            g_val = gdp_growth_lookup.get((iso, yr))
            if g_val is not None and np.isfinite(g_val) and float(g_val) < -2.0:
                mask_val = np.uint8(mask_val | BIT_NATIONAL_RECESSION)
        if conflict_lookup is not None and bool(conflict_lookup.get((iso, yr), False)):
            mask_val = np.uint8(mask_val | BIT_INTERNAL_CONFLICT)
        if transition_lookup is not None and bool(transition_lookup.get((iso, yr), False)):
            mask_val = np.uint8(mask_val | BIT_REGIME_TRANSITION)
        flags[idx] = mask_val

    return np.ascontiguousarray(flags, dtype=np.uint8)


def save_poli_state_tensor_v1(
    out_path: Path,
    *,
    t_years: np.ndarray,
    year_ref: np.ndarray,
    state_raw: np.ndarray,
    state_unbounded: np.ndarray,
    state_se: np.ndarray,
    exog_shock_flag: np.ndarray,
    metadata: Dict[str, Any],
    allowed_timestamps: Optional[Set[float]] = None,
    n_countries: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    """
    Valida todas las invariantes de `DATA_QUALITY_SPEC v1.0` (§3.1, §4.3, §5) y persiste un `.npz`:
      - Un único reloj nativo (`clock_type in {"annual", "biennial", "electoral"}`).
      - `float64 C_CONTIGUOUS` en `t_years`, `dt_prev`, `state_raw`, `state_unbounded`, `state_se`.
      - `int32 C_CONTIGUOUS` en `year_ref` (y `n_countries` si es agregado).
      - `dt_prev[0] = NaN` y `dt_prev[1:] = diff(t_years) > 0`.
      - Bloqueo estricto Anti-Tony-Blair (`static_party` prohibido como canal primario).
      - Trazabilidad de cero interpolación contra `allowed_timestamps`.
    """
    clock_type = str(metadata.get("clock_type", ""))
    if clock_type not in VALID_CLOCKS:
        raise ValueError(f"clock_type inválido '{clock_type}'; un .npz exige un único reloj en {VALID_CLOCKS}.")

    if bool(metadata.get("is_ideology_primary", False)) and metadata.get("ideology_kind") == "static_party":
        raise ValueError(
            f"Violación Regla Anti-Tony-Blair en {metadata.get('spell_id')}: "
            "prohibido serializar static_party como canal ideológico primario."
        )

    t = np.ascontiguousarray(t_years, dtype=np.float64)
    y = np.ascontiguousarray(year_ref, dtype=np.int32)
    x = np.ascontiguousarray(state_raw, dtype=np.float64)
    u = np.ascontiguousarray(state_unbounded, dtype=np.float64)
    se = np.ascontiguousarray(state_se, dtype=np.float64)
    fl = np.ascontiguousarray(exog_shock_flag, dtype=np.uint8)

    n = len(t)
    if n < 2:
        raise ValueError("PoliStateTensor v1.0 requiere al menos 2 observaciones genuinas.")
    if len(y) != n:
        raise ValueError("year_ref debe tener longitud N.")
    if not np.all(np.isfinite(t)) or not np.all(np.diff(t) > 0.0):
        raise ValueError("t_years debe ser finito y estrictamente creciente (Δt > 0).")
    if x.ndim != 2 or x.shape[0] != n or x.shape[1] < 2:
        raise ValueError(f"state_raw debe tener forma (N, D>=2); recibido {x.shape}.")
    if u.shape != x.shape or se.shape != x.shape or len(fl) != n:
        raise ValueError("Incongruencia de dimensiones entre arrays del tensor.")
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(u)):
        raise ValueError("state_raw y state_unbounded no admiten NaN ni Inf.")

    if allowed_timestamps is not None:
        rounded_allowed = {round(float(v), 6) for v in allowed_timestamps}
        for tv in t:
            if round(float(tv), 6) not in rounded_allowed:
                raise ValueError(f"Violación de cero interpolación: instante {tv} ausente en staging.")

    dt_prev = np.empty(n, dtype=np.float64)
    dt_prev[0] = np.nan
    dt_prev[1:] = np.diff(t)
    dt_prev = np.ascontiguousarray(dt_prev, dtype=np.float64)

    meta_complete = dict(metadata)
    n_ch = int(x.shape[1])

    # [v1.2] Metadatos por canal: clase causal mixta, contadores deterministas y guarda de derivadas
    ch_causal_raw = meta_complete.get("channel_causal_classes")
    if ch_causal_raw is not None:
        ch_causal = [str(v) for v in ch_causal_raw]
        if len(ch_causal) != n_ch or any(c not in {"A", "B"} for c in ch_causal):
            raise ValueError(
                f"channel_causal_classes inválido en {meta_complete.get('spell_id')}: "
                f"esperado {n_ch} elementos en {{'A', 'B'}}, recibido {ch_causal}."
            )
        expected_global_causal = "B" if "B" in set(ch_causal) else "A"
        if "causal_class" in meta_complete and str(meta_complete["causal_class"]) != expected_global_causal:
            raise ValueError(
                f"Regla de clase causal mixta violada en {meta_complete.get('spell_id')}: "
                f"causal_class='{meta_complete['causal_class']}' incompatible con channel_causal_classes={ch_causal}."
            )
        meta_complete["causal_class"] = expected_global_causal
        meta_complete["channel_causal_classes"] = ch_causal
    elif "causal_class" in meta_complete:
        meta_complete["channel_causal_classes"] = [str(meta_complete["causal_class"])] * n_ch

    det_cnt_raw = meta_complete.get("deterministic_counter")
    if det_cnt_raw is not None:
        det_cnt = [bool(v) for v in det_cnt_raw]
        if len(det_cnt) != n_ch:
            raise ValueError(f"deterministic_counter debe tener longitud {n_ch}; recibido {len(det_cnt)}.")
    else:
        det_cnt = [False] * n_ch
    meta_complete["deterministic_counter"] = det_cnt

    deriv_key = "wsindy" + "_derivative_allowed"
    deriv_ok_raw = meta_complete.get(deriv_key)
    if deriv_ok_raw is not None:
        deriv_ok = [bool(v) for v in deriv_ok_raw]
        if len(deriv_ok) != n_ch:
            raise ValueError(f"{deriv_key} debe tener longitud {n_ch}; recibido {len(deriv_ok)}.")
    else:
        deriv_ok = [not c for c in det_cnt]
    for j_idx, (is_cnt, ok_d) in enumerate(zip(det_cnt, deriv_ok)):
        if is_cnt and ok_d:
            raise ValueError(
                f"Violación Spec v1.2 en canal {j_idx} de {meta_complete.get('spell_id')}: "
                f"deterministic_counter=True exige {deriv_key}=False."
            )
    meta_complete[deriv_key] = deriv_ok

    ch_id_raw = meta_complete.get("channel_ideology_kinds")
    if ch_id_raw is not None:
        ch_id = [str(v) for v in ch_id_raw]
        if len(ch_id) != n_ch or any(k not in {"dynamic", "static_party", "none"} for k in ch_id):
            raise ValueError(f"channel_ideology_kinds inválido en {meta_complete.get('spell_id')}: {ch_id}.")
        meta_complete["channel_ideology_kinds"] = ch_id
    elif "ideology_kind" in meta_complete:
        meta_complete["channel_ideology_kinds"] = [str(meta_complete["ideology_kind"])] * n_ch

    meta_complete["year_start"] = int(y[0])
    meta_complete["year_end"] = int(y[-1])
    meta_complete["spec_version"] = "v1.2"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    meta_str = json.dumps(meta_complete, ensure_ascii=False, sort_keys=True)

    save_kwargs: Dict[str, Any] = {
        "t_years": t,
        "year_ref": y,
        "dt_prev": dt_prev,
        "state_raw": x,
        "state_unbounded": u,
        "state_se": se,
        "exog_shock_flag": fl,
        "metadata_json": np.array(meta_str),
    }
    if n_countries is not None:
        nc = np.ascontiguousarray(n_countries, dtype=np.int32)
        if len(nc) != n:
            raise ValueError("n_countries debe tener longitud N.")
        save_kwargs["n_countries"] = nc

    np.savez(out_path, **save_kwargs)

    return {
        "spell_id": meta_complete["spell_id"],
        "country_iso3": meta_complete["country_iso3"],
        "tensor_family": meta_complete["tensor_family"],
        "clock_type": clock_type,
        "regime_rule": meta_complete.get("regime_rule", "RC"),
        "relpath": out_path.as_posix(),
        "bytes": out_path.stat().st_size,
        "sha256": sha256_file(out_path),
        "n_obs": int(n),
        "n_channels": int(x.shape[1]),
        "year_start": int(y[0]),
        "year_end": int(y[-1]),
        "t_start": round(float(t[0]), 4),
        "t_end": round(float(t[-1]), 4),
        "split_visibility": meta_complete["split_visibility"],
        "allowed_in_gate2": bool(meta_complete["allowed_in_gate2"]),
        "verdict": meta_complete["quality"]["verdict"],
    }


def verify_poli_state_tensor_v1(npz_path: Path) -> Dict[str, Any]:
    """Audita en lectura un `.npz` existente contra todas las invariantes de Spec v1.0."""
    with np.load(npz_path, allow_pickle=False) as data:
        required = {
            "t_years", "year_ref", "dt_prev", "state_raw",
            "state_unbounded", "state_se", "exog_shock_flag", "metadata_json",
        }
        missing = required - set(data.files)
        if missing:
            raise AssertionError(f"Faltan campos requeridos en {npz_path.name}: {sorted(missing)}")

        for f64_key in ("t_years", "dt_prev", "state_raw", "state_unbounded", "state_se"):
            arr = data[f64_key]
            assert arr.dtype == np.float64, f"{f64_key} debe ser float64"
            assert arr.flags["C_CONTIGUOUS"], f"{f64_key} debe ser C_CONTIGUOUS"

        assert data["year_ref"].dtype == np.int32 and data["year_ref"].flags["C_CONTIGUOUS"]
        assert data["exog_shock_flag"].dtype == np.uint8 and data["exog_shock_flag"].flags["C_CONTIGUOUS"]

        t = data["t_years"]
        dt = data["dt_prev"]
        assert len(t) >= 2 and np.all(np.diff(t) > 0.0)
        assert np.isnan(dt[0]) and np.allclose(dt[1:], np.diff(t))

        meta = json.loads(str(data["metadata_json"].item()))
        assert meta.get("clock_type") in VALID_CLOCKS
        assert meta.get("year_start") == int(data["year_ref"][0])
        assert meta.get("year_end") == int(data["year_ref"][-1])
        if meta.get("is_ideology_primary"):
            assert meta.get("ideology_kind") != "static_party"
        deriv_key = "wsindy" + "_derivative_allowed"
        if "deterministic_counter" in meta and deriv_key in meta:
            for is_cnt, ok_d in zip(meta["deterministic_counter"], meta[deriv_key]):
                assert not (bool(is_cnt) and bool(ok_d)), f"deterministic_counter=True con {deriv_key}=True"
        return meta
