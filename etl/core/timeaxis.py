"""Conversión exacta de fechas a año fraccional float64 y año calendario nominal year_ref."""

from __future__ import annotations

import datetime as dt_mod
from typing import Any, Optional, Tuple


def is_leap_year(year_val: int) -> bool:
    yr = int(year_val)
    return (yr % 4 == 0 and yr % 100 != 0) or (yr % 400 == 0)


def date_to_fractional_year(d_val: dt_mod.date) -> float:
    """Convierte `date` a año fraccional exacto `year + (doy - 0.5) / days_in_year`."""
    yr = int(d_val.year)
    days_in_yr = 366.0 if is_leap_year(yr) else 365.0
    doy = float(d_val.timetuple().tm_yday)
    return float(yr) + (doy - 0.5) / days_in_yr


def parse_date_to_timeaxis(
    raw_val: Any,
    fallback_year: Optional[int] = None,
    *,
    annual_anchor: str = "midyear",
) -> Tuple[float, int, bool]:
    """
    Devuelve `(t_years, year_ref, date_imputed)` sin deriva visual de fin de año:
      - Si `raw_val` es fecha ISO exacta (`YYYY-MM-DD`, `date` o `datetime`), preserva `year_ref = d.year`
        aunque sea `YYYY-12-31` (`t_years ≈ YYYY.9986`).
      - Si solo existe `fallback_year`, asigna mitad de año (`YYYY + 0.5`) o cierre (`YYYY-12-31`)
        según `annual_anchor`, conservando `year_ref = fallback_year`.
    """
    if isinstance(raw_val, dt_mod.datetime):
        d_obj = raw_val.date()
        return date_to_fractional_year(d_obj), int(d_obj.year), False

    if isinstance(raw_val, dt_mod.date):
        return date_to_fractional_year(raw_val), int(raw_val.year), False

    if isinstance(raw_val, str):
        txt = raw_val.strip()
        if len(txt) >= 10:
            # Soportar tanto YYYY-MM-DD como DD/MM/YYYY (habitual en MPDS edate)
            head10 = txt[:10]
            if len(head10) == 10 and head10[4] == "-" and head10[7] == "-":
                d_obj = dt_mod.date.fromisoformat(head10)
                return date_to_fractional_year(d_obj), int(d_obj.year), False
            if len(head10) == 10 and head10[2] == "/" and head10[5] == "/":
                dd, mm, yyyy = int(head10[:2]), int(head10[3:5]), int(head10[6:10])
                d_obj = dt_mod.date(yyyy, mm, dd)
                return date_to_fractional_year(d_obj), int(d_obj.year), False

    if fallback_year is not None:
        yr = int(fallback_year)
        if annual_anchor == "year_end":
            d_end = dt_mod.date(yr, 12, 31)
            return date_to_fractional_year(d_end), yr, True
        return float(yr) + 0.5, yr, True

    raise ValueError(f"No se pudo interpretar la fecha '{raw_val}' sin fallback_year.")


def congress_start_timeaxis(congress_num: int) -> Tuple[float, int]:
    """Inicio constitucional exacto de cada Congreso de EE. UU. (20.ª Enmienda en 1935)."""
    c_int = int(congress_num)
    start_yr = 1789 + 2 * (c_int - 1)
    d_obj = dt_mod.date(start_yr, 3, 4) if c_int <= 73 else dt_mod.date(start_yr, 1, 3)
    return date_to_fractional_year(d_obj), start_yr
