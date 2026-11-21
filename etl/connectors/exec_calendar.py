"""Calendario constitucional determinista del Ejecutivo de EE. UU. (1789–2025) e integrador causal ZOH (Spec v1.2 §2.2)."""

from __future__ import annotations

import datetime as dt_mod
import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from etl.core.timeaxis import date_to_fractional_year

# Cada tupla: (fecha_inicio_iso, presidente, coalicion_key, party_code_modern, inicio_racha_coalicion_iso)
# party_code_modern: 100 = Dem (-1.0), 200 = Rep (+1.0), 0 = pre-1853 no Dem/Rep (Federalist / NatRep / Whig)
WH_CONSTITUTIONAL_REGIMES: Tuple[Tuple[str, str, str, int, str], ...] = (
    ("1789-04-30", "George Washington", "FED", 0, "1789-04-30"),
    ("1797-03-04", "John Adams", "FED", 0, "1789-04-30"),
    ("1801-03-04", "Thomas Jefferson", "DEM_REP", 0, "1801-03-04"),
    ("1809-03-04", "James Madison", "DEM_REP", 0, "1801-03-04"),
    ("1817-03-04", "James Monroe", "DEM_REP", 0, "1801-03-04"),
    ("1825-03-04", "John Quincy Adams", "NAT_REP", 0, "1825-03-04"),
    ("1829-03-04", "Andrew Jackson", "DEM", 100, "1829-03-04"),
    ("1837-03-04", "Martin Van Buren", "DEM", 100, "1829-03-04"),
    ("1841-03-04", "William Henry Harrison", "WHIG", 0, "1841-03-04"),
    ("1841-04-04", "John Tyler", "WHIG", 0, "1841-03-04"),
    ("1845-03-04", "James K. Polk", "DEM", 100, "1845-03-04"),
    ("1849-03-04", "Zachary Taylor", "WHIG", 0, "1849-03-04"),
    ("1850-07-09", "Millard Fillmore", "WHIG", 0, "1849-03-04"),
    ("1853-03-04", "Franklin Pierce", "DEM", 100, "1853-03-04"),
    ("1857-03-04", "James Buchanan", "DEM", 100, "1853-03-04"),
    ("1861-03-04", "Abraham Lincoln", "REP", 200, "1861-03-04"),
    ("1865-04-15", "Andrew Johnson", "REP", 200, "1861-03-04"),
    ("1869-03-04", "Ulysses S. Grant", "REP", 200, "1861-03-04"),
    ("1877-03-04", "Rutherford B. Hayes", "REP", 200, "1861-03-04"),
    ("1881-03-04", "James A. Garfield", "REP", 200, "1861-03-04"),
    ("1881-09-19", "Chester A. Arthur", "REP", 200, "1861-03-04"),
    ("1885-03-04", "Grover Cleveland", "DEM", 100, "1885-03-04"),
    ("1889-03-04", "Benjamin Harrison", "REP", 200, "1889-03-04"),
    ("1893-03-04", "Grover Cleveland", "DEM", 100, "1893-03-04"),
    ("1897-03-04", "William McKinley", "REP", 200, "1897-03-04"),
    ("1901-09-14", "Theodore Roosevelt", "REP", 200, "1897-03-04"),
    ("1909-03-04", "William H. Taft", "REP", 200, "1897-03-04"),
    ("1913-03-04", "Woodrow Wilson", "DEM", 100, "1913-03-04"),
    ("1921-03-04", "Warren G. Harding", "REP", 200, "1921-03-04"),
    ("1923-08-02", "Calvin Coolidge", "REP", 200, "1921-03-04"),
    ("1929-03-04", "Herbert Hoover", "REP", 200, "1921-03-04"),
    ("1933-03-04", "Franklin D. Roosevelt", "DEM", 100, "1933-03-04"),
    ("1945-04-12", "Harry S. Truman", "DEM", 100, "1933-03-04"),
    ("1953-01-20", "Dwight D. Eisenhower", "REP", 200, "1953-01-20"),
    ("1961-01-20", "John F. Kennedy", "DEM", 100, "1961-01-20"),
    ("1963-11-22", "Lyndon B. Johnson", "DEM", 100, "1961-01-20"),
    ("1969-01-20", "Richard M. Nixon", "REP", 200, "1969-01-20"),
    ("1974-08-09", "Gerald R. Ford", "REP", 200, "1969-01-20"),
    ("1977-01-20", "Jimmy Carter", "DEM", 100, "1977-01-20"),
    ("1981-01-20", "Ronald Reagan", "REP", 200, "1981-01-20"),
    ("1989-01-20", "George H. W. Bush", "REP", 200, "1981-01-20"),
    ("1993-01-20", "Bill Clinton", "DEM", 100, "1993-01-20"),
    ("2001-01-20", "George W. Bush", "REP", 200, "2001-01-20"),
    ("2009-01-20", "Barack Obama", "DEM", 100, "2009-01-20"),
    ("2017-01-20", "Donald J. Trump", "REP", 200, "2017-01-20"),
    ("2021-01-20", "Joseph R. Biden", "DEM", 100, "2021-01-20"),
    ("2025-01-20", "Donald J. Trump", "REP", 200, "2025-01-20"),
)


def congress_opening_date(congress_num: int) -> dt_mod.date:
    c_int = int(congress_num)
    start_yr = 1789 + 2 * (c_int - 1)
    return dt_mod.date(start_yr, 3, 4) if c_int <= 73 else dt_mod.date(start_yr, 1, 3)


def wh_status_at_date(d_obj: dt_mod.date) -> Dict[str, object]:
    """
    Devuelve el estado ejecutivo exacto y estrictamente causal (`F_t`-medible) en `d_obj`:
      - `coalition_key`: `'DEM'`, `'REP'`, `'WHIG'`, `'NAT_REP'`, `'DEM_REP'`, `'FED'`
      - `party_code`: `100` (Dem), `200` (Rep), `0` (pre-1853 no Dem/Rep)
      - `tenure_yr`: años continuos acumulados por la coalición actual en la Casa Blanca (`>= 0.0`)
      - `president`: nombre del titular en esa fecha
    """
    chosen: Optional[Tuple[str, str, str, int, str]] = None
    for row in WH_CONSTITUTIONAL_REGIMES:
        if dt_mod.date.fromisoformat(row[0]) <= d_obj:
            chosen = row
        else:
            break
    if chosen is None:
        raise ValueError(f"Fecha anterior al inicio constitucional 1789-04-30: {d_obj}")

    _, pres_name, coal_key, p_code, streak_iso = chosen
    streak_d = dt_mod.date.fromisoformat(streak_iso)
    tenure_yr = max(0.0, date_to_fractional_year(d_obj) - date_to_fractional_year(streak_d))
    return {
        "president": pres_name,
        "coalition_key": coal_key,
        "party_code": int(p_code),
        "tenure_yr": float(tenure_yr),
        "streak_start": streak_iso,
    }


def wh_party_for_congress_opening(congress_num: int) -> Tuple[int, float]:
    """
    Regla causal de apertura de Congreso para `F1` (`USA_EXEC_COMPETITION_BIENNIAL`):
      Para `C >= 75` en años inaugurales presidenciales, el presidente electo en noviembre `t-1`
      asume el 20 de enero (17 días tras abrir el Congreso el 3 de enero). Devuelve `(party_code, tenure_yr)`.
    """
    c_int = int(congress_num)
    d_open = congress_opening_date(c_int)
    d_exec = d_open
    if c_int >= 75 and (d_open.year - 1789) % 4 == 0:
        d_exec = dt_mod.date(d_open.year, 1, 20)
    st = wh_status_at_date(d_exec)
    p_code = int(st["party_code"])
    if p_code not in (100, 200):
        raise ValueError(f"Congreso C{c_int} anterior al sistema bipartidista Dem/Rep (party_code={p_code}).")
    return p_code, float(st["tenure_yr"])


def integrate_wh_exp_stock_zoh(
    t_eval: np.ndarray,
    *,
    seed_date: dt_mod.date,
    half_life_yr: float = 8.0,
) -> np.ndarray:
    """
    Solución analítica exacta por retención de orden cero (ZOH, cero discretización aproximada) de:
        dD/dt = -gamma * (D(t) - I_exec(t)),   gamma = ln(2) / half_life_yr
    con `I_exec in {-1.0 (Dem=100), +1.0 (Rep=200)}` y condición inicial causal `D(t_seed) = 0.0`.
    """
    if seed_date < dt_mod.date(1853, 3, 4):
        raise ValueError("El integrador bipartidista Dem/Rep requiere seed_date >= 1853-03-04.")

    gamma = math.log(2.0) / float(half_life_yr)
    t_seed = date_to_fractional_year(seed_date)

    knots: List[Tuple[float, float]] = []
    for s_iso, _, _, p_code, _ in WH_CONSTITUTIONAL_REGIMES:
        if p_code not in (100, 200):
            continue
        dt_s = dt_mod.date.fromisoformat(s_iso)
        t_k = date_to_fractional_year(dt_s)
        u_val = -1.0 if p_code == 100 else 1.0
        if dt_s <= seed_date:
            knots = [(t_seed, u_val)]
        else:
            knots.append((t_k, u_val))

    t_arr = np.asarray(t_eval, dtype=np.float64)
    out = np.empty(len(t_arr), dtype=np.float64)
    for i, t_target in enumerate(t_arr):
        t_tgt = float(t_target)
        if t_tgt < t_seed - 1e-9:
            raise ValueError(f"Instante t={t_tgt} anterior a la semilla causal {seed_date} ({t_seed}).")
        d_val = 0.0
        for idx, (t_start, u_val) in enumerate(knots):
            if t_start >= t_tgt:
                break
            t_next = knots[idx + 1][0] if idx + 1 < len(knots) else t_tgt
            t_end = min(t_tgt, t_next)
            dt_seg = max(0.0, t_end - max(t_start, t_seed))
            e_fac = math.exp(-gamma * dt_seg)
            d_val = e_fac * d_val + (1.0 - e_fac) * u_val
            if t_end >= t_tgt:
                break
        out[i] = d_val
    return np.ascontiguousarray(out, dtype=np.float64)
