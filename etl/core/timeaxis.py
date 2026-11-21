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


def quarter_midpoint_timeaxis(year: int, q: int) -> Tuple[float, int]:
    """Ancla exacta del punto medio trimestral `year + (q - 0.5) / 4.0` (Spec v1.2 §3.1)."""
    yr = int(year)
    q_int = int(q)
    if q_int < 1 or q_int > 4:
        raise ValueError(f"Trimestre inválido q={q}; debe pertenecer a {{1, 2, 3, 4}}.")
    return float(yr) + (float(q_int) - 0.5) / 4.0, yr


def presidential_term_inaug_date(congress_or_year: int) -> dt_mod.date:
    """
    Fecha constitucional de investidura presidencial (o apertura efectiva de mandato en Congreso):
      - Si recibe número de Congreso (`1 <= c <= 400`): devuelve la fecha efectiva de investidura
        presidencial si ese Congreso inaugura mandato (`03-04` para `C <= 73`, `01-20` para `C >= 75`),
        o la apertura del Congreso midterm (`03-04` / `01-03`).
      - Si recibe año calendario (`>= 1789`): `1789-04-30`, `YYYY-03-04` hasta `1933`, `YYYY-01-20` desde `1937`.
    """
    val = int(congress_or_year)
    if 1 <= val <= 400:
        start_yr = 1789 + 2 * (val - 1)
        if val == 1:
            return dt_mod.date(1789, 4, 30)
        if val <= 73:
            return dt_mod.date(start_yr, 3, 4)
        if (start_yr - 1789) % 4 == 0 and val >= 75:
            return dt_mod.date(start_yr, 1, 20)
        return dt_mod.date(start_yr, 1, 3)
    if val == 1789:
        return dt_mod.date(1789, 4, 30)
    if val <= 1933:
        return dt_mod.date(val, 3, 4)
    return dt_mod.date(val, 1, 20)


def _coerce_us_or_iso_date(raw_val: Any) -> dt_mod.date:
    if isinstance(raw_val, dt_mod.datetime):
        return raw_val.date()
    if isinstance(raw_val, dt_mod.date):
        return raw_val
    txt = str(raw_val).strip()
    if "-" in txt and len(txt) >= 10 and txt[4] == "-":
        return dt_mod.date.fromisoformat(txt[:10])
    if "/" in txt:
        parts = txt.split("/")
        if len(parts) == 3:
            mm, dd, yyyy = int(parts[0]), int(parts[1]), int(parts[2])
            if yyyy < 100:
                yyyy += 1900 if yyyy >= 30 else 2000
            return dt_mod.date(yyyy, mm, dd)
    raise ValueError(f"Formato de fecha de encuesta no reconocido: '{raw_val}'.")


def survey_midpoint_timeaxis(start_date: Any, end_date: Any) -> Tuple[float, int, int]:
    """
    Calcula el punto medio exacto de trabajo de campo `(start_date + end_date) / 2` y devuelve
    `(t_mid_years, year_mid, quarter_mid)` para agregación trimestral causal (Spec v1.2 §6.1).
    """
    d_start = _coerce_us_or_iso_date(start_date)
    d_end = _coerce_us_or_iso_date(end_date)
    if d_end < d_start:
        d_start, d_end = d_end, d_start
    dt_start = dt_mod.datetime(d_start.year, d_start.month, d_start.day)
    dt_end = dt_mod.datetime(d_end.year, d_end.month, d_end.day)
    dt_mid = dt_start + (dt_end - dt_start) / 2
    d_mid = dt_mid.date()
    q_mid = (int(d_mid.month) - 1) // 3 + 1
    return date_to_fractional_year(d_mid), int(d_mid.year), int(q_mid)


def presidential_election_date(election_year: int) -> dt_mod.date:
    """Primer martes después del primer lunes de noviembre en `election_year`."""
    yr = int(election_year)
    nov1 = dt_mod.date(yr, 11, 1)
    days_to_monday = (0 - nov1.weekday()) % 7
    first_monday = 1 + days_to_monday
    return dt_mod.date(yr, 11, first_monday + 1)
