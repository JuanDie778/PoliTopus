"""Regla compuesta RC, sensibilidad R2 y corte determinista de spells sin puentes (Spec v1.0 §4.1)."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

GAP_LIMIT_BY_CLOCK: Dict[str, float] = {
    "annual": 3.0,
    "biennial": 6.0,
    "electoral": 8.0,
    "quarterly": 1.0,
}


def is_year_eligible_rc(
    year_ref: int,
    v2x_regime: float,
    v2x_polyarchy: float,
    e_lexical_index: float = math.nan,
    *,
    polyarchy_min: float = 0.25,
) -> bool:
    """
    Regla compuesta primaria `RC` (DATA_QUALITY_SPEC v1.0 §4.1):
      - `year_ref >= 1900`: `v2x_regime >= 1` AND `v2x_polyarchy >= 0.25`.
      - `year_ref <  1900`: `e_lexical_index >= 3` AND `v2x_polyarchy >= 0.25`.
    """
    if not math.isfinite(v2x_polyarchy) or float(v2x_polyarchy) < float(polyarchy_min):
        return False
    yr = int(year_ref)
    if yr >= 1900:
        return math.isfinite(v2x_regime) and float(v2x_regime) >= 1.0
    return math.isfinite(e_lexical_index) and float(e_lexical_index) >= 3.0


def is_year_eligible_r2(
    year_ref: int,
    v2x_regime: float,
    e_lexical_index: float = math.nan,
) -> bool:
    """
    Regla de sensibilidad documentada `R2` (democracia electoral plena):
      - `year_ref >= 1900`: `v2x_regime >= 2`.
      - `year_ref <  1900`: `e_lexical_index >= 6`.
    """
    yr = int(year_ref)
    if yr >= 1900:
        return math.isfinite(v2x_regime) and float(v2x_regime) >= 2.0
    return math.isfinite(e_lexical_index) and float(e_lexical_index) >= 6.0


def build_country_year_regime_masks(
    vdem_rows: List[Tuple[str, int, float, float, float]],
) -> Tuple[Dict[Tuple[str, int], bool], Dict[Tuple[str, int], bool], Dict[Tuple[str, int], bool]]:
    """
    A partir de tuplas `(iso3, year, v2x_regime, v2x_polyarchy, e_lexical_index)` construye:
      - `rc_map[(iso3, year)] -> bool`
      - `r2_map[(iso3, year)] -> bool`
      - `transition_map[(iso3, year)] -> bool` (cambio de estado `RC` en `t ± 1`, para bit3 de `exog_shock_flag`).
    """
    rc_map: Dict[Tuple[str, int], bool] = {}
    r2_map: Dict[Tuple[str, int], bool] = {}
    years_by_iso: Dict[str, List[int]] = {}

    for iso, yr, reg, pol, lex in vdem_rows:
        key = (str(iso), int(yr))
        rc_map[key] = is_year_eligible_rc(int(yr), float(reg), float(pol), float(lex))
        r2_map[key] = is_year_eligible_r2(int(yr), float(reg), float(lex))
        years_by_iso.setdefault(str(iso), []).append(int(yr))

    transition_map: Dict[Tuple[str, int], bool] = {}
    for iso, yrs in years_by_iso.items():
        yrs_sorted = sorted(set(yrs))
        for yr in yrs_sorted:
            cur = rc_map[(iso, yr)]
            prev_diff = ((iso, yr - 1) in rc_map) and (rc_map[(iso, yr - 1)] != cur)
            next_diff = ((iso, yr + 1) in rc_map) and (rc_map[(iso, yr + 1)] != cur)
            transition_map[(iso, yr)] = bool(prev_diff or next_diff)

    return rc_map, r2_map, transition_map


def split_spells_v1(
    t_years: np.ndarray,
    year_ref: np.ndarray,
    *,
    clock: str,
    regime_ok_mask: np.ndarray,
    annual_regime_lookup: Optional[Dict[int, bool]] = None,
    n_parties: Optional[np.ndarray] = None,
    gap_limit_override: Optional[float] = None,
    min_points: int = 2,
) -> List[np.ndarray]:
    """
    Divide una serie estrictamente creciente `t_years` en tramos institucionales continuos (`spells`).

    Corta obligatoriamente cuando:
      1. `regime_ok_mask[i]` es False (o `n_parties[i] < 2` en canales electorales).
      2. En series no anuales (`biennial` / `electoral`), si `annual_regime_lookup` reporta
         algún año calendario intermedio `y ∈ (year_ref[prev], year_ref[cur])` con régimen caído (`False`),
         impidiendo puentear cierres breves del Congreso entre dos elecciones consecutivas.
      3. `t_years[cur] - t_years[prev] > gap_limit_yr` (`3.0 / 6.0 / 8.0` según reloj).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    y = np.ascontiguousarray(year_ref, dtype=np.int32)
    n = len(t)
    if n == 0:
        return []
    if len(y) != n:
        raise ValueError("Longitud incompatible entre t_years y year_ref.")
    if n > 1 and not np.all(np.diff(t) > 0.0):
        raise ValueError("t_years debe ser estrictamente creciente antes de cortar spells.")

    ok = np.asarray(regime_ok_mask, dtype=bool).copy()
    if len(ok) != n:
        raise ValueError("regime_ok_mask debe tener longitud N.")

    if n_parties is not None:
        np_arr = np.asarray(n_parties, dtype=np.int32)
        if len(np_arr) != n:
            raise ValueError("n_parties debe tener longitud N.")
        ok &= np_arr >= 2

    gap_limit = float(gap_limit_override) if gap_limit_override is not None else GAP_LIMIT_BY_CLOCK[clock]
    eligible = np.flatnonzero(ok)
    if len(eligible) == 0:
        return []

    spells: List[np.ndarray] = []
    cur_buf: List[int] = [int(eligible[0])]

    for k in range(1, len(eligible)):
        prev_idx = int(eligible[k - 1])
        cur_idx = int(eligible[k])

        interrupted_obs = (cur_idx - prev_idx) > 1
        gap_exceeded = float(t[cur_idx] - t[prev_idx]) > gap_limit + 1e-9

        interrupted_annual = False
        if annual_regime_lookup is not None and int(y[cur_idx]) > int(y[prev_idx]) + 1:
            for mid_yr in range(int(y[prev_idx]) + 1, int(y[cur_idx])):
                if annual_regime_lookup.get(mid_yr, True) is False:
                    interrupted_annual = True
                    break

        if interrupted_obs or gap_exceeded or interrupted_annual:
            if len(cur_buf) >= min_points:
                spells.append(np.asarray(cur_buf, dtype=np.int64))
            cur_buf = [cur_idx]
        else:
            cur_buf.append(cur_idx)

    if len(cur_buf) >= min_points:
        spells.append(np.asarray(cur_buf, dtype=np.int64))

    return spells
