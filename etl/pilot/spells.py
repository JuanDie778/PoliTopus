"""Corte determinista de tramos institucionales continuos (spells) sin puentes."""

from __future__ import annotations

from typing import List, Optional

import numpy as np


def split_spells(
    t_years: np.ndarray,
    *,
    gap_limit_yr: float,
    regime_ok: Optional[np.ndarray] = None,
    min_points: int = 2,
) -> List[np.ndarray]:
    """
    Divide una serie ordenada `t_years` en tramos continuos (spells) devolviendo
    arreglos de índices `int64` sobre el vector original.

    Un tramo se corta obligatoriamente cuando:
      1. `regime_ok[i]` es False (interrupción competitiva/institucional en el medio).
      2. `t_years[i] - t_years[i_prev] > gap_limit_yr` (brecha temporal M2).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n = len(t)
    if n == 0:
        return []
    if n > 1 and not np.all(np.diff(t) > 0.0):
        raise ValueError("t_years debe ser estrictamente creciente antes de cortar spells.")

    if regime_ok is None:
        ok_mask = np.ones(n, dtype=bool)
    else:
        ok_mask = np.asarray(regime_ok, dtype=bool)
        if len(ok_mask) != n:
            raise ValueError("regime_ok debe tener la misma longitud que t_years.")

    eligible = np.flatnonzero(ok_mask)
    if len(eligible) == 0:
        return []

    spells: List[np.ndarray] = []
    cur_buf: List[int] = [int(eligible[0])]

    for k in range(1, len(eligible)):
        prev_idx = int(eligible[k - 1])
        cur_idx = int(eligible[k])
        interrupted_between = (cur_idx - prev_idx) > 1
        gap_exceeded = float(t[cur_idx] - t[prev_idx]) > float(gap_limit_yr) + 1e-9

        if interrupted_between or gap_exceeded:
            if len(cur_buf) >= min_points:
                spells.append(np.asarray(cur_buf, dtype=np.int64))
            cur_buf = [cur_idx]
        else:
            cur_buf.append(cur_idx)

    if len(cur_buf) >= min_points:
        spells.append(np.asarray(cur_buf, dtype=np.int64))

    return spells
