"""Conector Database of Political Institutions (DPI2023.csv): orientación económica ejecutiva Tipo A."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.core.io import find_manual_files

EXECRLC_MAP: Dict[str, float] = {
    "left": -1.0,
    "center": 0.0,
    "right": 1.0,
    "3": -1.0,  # codificación numérica clásica DPI si apareciera: 1=Right, 2=Center, 3=Left
    "2": 0.0,
    "1": 1.0,
}


def _discover_dpi_file(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    matches = [p for p in find_manual_files(manual_dir, "*DPI*.*") if p.suffix.lower() in {".csv", ".dta", ".xlsx"}]
    return sorted(matches)[-1] if matches else None


def _parse_dpi_year(raw_yr: Any) -> Optional[int]:
    """Parsea `year` desde strings `'YYYY-01-01'` o enteros `YYYY`."""
    if raw_yr is None or (isinstance(raw_yr, float) and math.isnan(raw_yr)):
        return None
    if isinstance(raw_yr, (int, float)) and not isinstance(raw_yr, bool):
        yr = int(raw_yr)
        return yr if 1900 <= yr <= 2100 else None
    txt = str(raw_yr).strip()
    if len(txt) >= 4 and txt[:4].isdigit():
        yr = int(txt[:4])
        return yr if 1900 <= yr <= 2100 else None
    return None


def _map_execrlc(raw_val: Any) -> float:
    """Mapea `execrlc` a `{-1.0, 0.0, +1.0}`, convirtiendo `'0'`, `'-999'` e indefinidos en `NaN`."""
    if raw_val is None or (isinstance(raw_val, float) and math.isnan(raw_val)):
        return math.nan
    txt = str(raw_val).strip().lower()
    if txt in {"", "0", "0.0", "-999", "-999.0", "na", "nan", "none"}:
        return math.nan
    if txt in EXECRLC_MAP:
        return EXECRLC_MAP[txt]
    return math.nan


def extract_dpi_execrlc(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
) -> Tuple[pd.DataFrame, Dict[str, List[Tuple[float, int, float]]], Dict[str, Any]]:
    """
    Extrae `execrlc` desde `DPI2023.csv` (`1975–2023`, `Tipo A`, `step_hold_by_design=True`):
      1. `df_staging_collapsed`: puntos genuinos de cambio tras colapsar escalones `LOCF` consecutivos
         (preservando `M3` en `gate1_long.parquet` y cobertura en `DATA_CATALOG.md`).
      2. `annual_corroboration_peers`: serie anual observada `(t_years, year_ref, val)` por `ISO3`
         para usarse en `convergence.py` exclusivamente como par diagnóstico `corroborative_only=True`
         (puede elevar a `CONVERGENT_VALIDATED` si `n >= 8` y `r >= 0.50`, sin disparar `CONSTRUCT_FAILED`).
    """
    dpi_path = explicit_file if explicit_file is not None else _discover_dpi_file(project_root)
    if dpi_path is None or not dpi_path.exists():
        return pd.DataFrame(), {}, {"present": False}

    suf = dpi_path.suffix.lower()
    if suf == ".csv":
        df = pd.read_csv(dpi_path, low_memory=False)
    elif suf == ".dta":
        df = pd.read_stata(dpi_path, convert_categoricals=True)
    else:
        df = pd.read_excel(dpi_path)

    if "ifs" not in df.columns or "year" not in df.columns or "execrlc" not in df.columns:
        return pd.DataFrame(), {}, {"present": False, "error": "missing_columns"}

    target_set = set(countries)
    df["iso3"] = df["ifs"].astype(str).str.strip()
    sub = df[df["iso3"].isin(target_set)].copy()
    sub["year_int"] = [(_parse_dpi_year(v) or -1) for v in sub["year"]]
    sub["exec_lr"] = [_map_execrlc(v) for v in sub["execrlc"]]
    sub = sub[(sub["year_int"] >= 1900) & sub["exec_lr"].notna()].sort_values(["iso3", "year_int"]).reset_index(drop=True)

    staging_rows: List[Dict[str, Any]] = []
    peers_by_iso: Dict[str, List[Tuple[float, int, float]]] = {}
    raw_valid_rows = int(len(sub))

    for iso, grp in sub.groupby("iso3"):
        iso_str = str(iso)
        prev_val: Optional[float] = None
        prev_yr: Optional[int] = None

        for r in grp.itertuples(index=False):
            yr = int(r.year_int)
            val = float(r.exec_lr)
            t_yr = float(yr) + 0.5
            peers_by_iso.setdefault(iso_str, []).append((t_yr, yr, val))

            # Colapso M3 de escalones consecutivos idénticos (step_hold_by_design=True)
            is_step_repeat = (prev_val is not None) and (prev_yr is not None) and ((yr - prev_yr) == 1) and (abs(val - prev_val) <= 1e-12)
            if not is_step_repeat:
                staging_rows.append(
                    {
                        "country_iso3": iso_str,
                        "tensor_family": "DPI_EXEC_1D",
                        "source_id": "dpi_2020",
                        "clock": "annual",
                        "variable": "dpi_execrlc_lr",
                        "year_ref": yr,
                        "t_years": t_yr,
                        "value": val,
                        "se": math.nan,
                        "n_parties": 2,
                        "date_imputed": True,
                        "se_kind": "none",
                    }
                )
            prev_val = val
            prev_yr = yr

    df_out = pd.DataFrame(staging_rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["country_iso3", "t_years"]).reset_index(drop=True)

    # Filtrar pares de corroboración donde exista variabilidad real (std > 0)
    clean_peers: Dict[str, List[Tuple[float, int, float]]] = {}
    for iso_str, pts in peers_by_iso.items():
        vals = np.asarray([p[2] for p in pts], dtype=np.float64)
        if len(vals) >= 4 and float(np.std(vals)) > 1e-8:
            clean_peers[iso_str] = pts

    meta = {
        "present": True,
        "filename": dpi_path.name,
        "raw_valid_country_years": raw_valid_rows,
        "collapsed_step_events": int(len(df_out)),
        "countries_covered": int(df_out["country_iso3"].nunique()) if not df_out.empty else 0,
    }
    return df_out, clean_peers, meta
