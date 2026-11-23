"""Conector World Bank WDI API v2 (sin API key, CC BY 4.0): ZIP CSV CDN rápido + fallback JSON.

Mantiene 100 % compatibilidad `v1.2` (`fetch_wdi`, `load_wdi_lookups`) y añade el panel `v2.0`
`wdi_macro_controls_v2_0.parquet` (+ espejo `s1_dev/wdi_macro_s1_dev.parquet`) con:
  - `wdi_gdp_growth_pct` (`NY.GDP.MKTP.KD.ZG`)
  - `wdi_cpi_inflation_pct` (`FP.CPI.TOTL.ZG`)
  - `wdi_cpi_asinh = asinh(wdi_cpi_inflation_pct / 10.0)` (anti-hiperinflación)
  - `wdi_unemp_ilo_pct` (`SL.UEM.TOTL.ZS`, `1991+`, jamás concatenada con serie nacional)
  - `wdi_unemp_nat_pct` (`SL.UEM.TOTL.NE.ZS`, columna separada)
  - `global_mean_cpi_asinh`, `global_mean_gdp_growth_pct`.
"""

from __future__ import annotations

import csv
import io
import json
import math
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.core.io import fetch_open_url_cached
from etl.core.splits import S1_DEV_COUNTRIES, S1_DEV_YEAR_MAX, S1_DEV_YEAR_MIN, UNIVERSE_48

_ISO_JOINED = ";".join(UNIVERSE_48)
WDI_POP_URL = (
    f"https://api.worldbank.org/v2/country/{_ISO_JOINED}/indicator/SP.POP.TOTL"
    "?format=json&date=1960:2025&per_page=20000"
)
WDI_GDP_GROWTH_URL = (
    f"https://api.worldbank.org/v2/country/{_ISO_JOINED}/indicator/NY.GDP.MKTP.KD.ZG"
    "?format=json&date=1960:2025&per_page=20000"
)

WDI_CSV_ZIP_TEMPLATE = "https://api.worldbank.org/v2/en/indicator/{indicator}?downloadformat=csv"
WDI_JSON_TEMPLATE = (
    f"https://api.worldbank.org/v2/country/{_ISO_JOINED}/indicator/{{indicator}}"
    "?format=json&date=1960:2025&per_page=20000"
)

WDI_V2_INDICATORS: Tuple[Tuple[str, str, str, str], ...] = (
    ("wdi_pop", "SP.POP.TOTL", "wdi_sp_pop_totl_csv.zip", "World Bank WDI Total Population (SP.POP.TOTL, CSV-ZIP CDN)"),
    ("wdi_gdp_growth", "NY.GDP.MKTP.KD.ZG", "wdi_ny_gdp_mktp_kd_zg_csv.zip", "World Bank WDI Annual Real GDP Growth % (NY.GDP.MKTP.KD.ZG, CSV-ZIP CDN)"),
    ("wdi_cpi_inflation", "FP.CPI.TOTL.ZG", "wdi_fp_cpi_totl_zg_csv.zip", "World Bank WDI Annual CPI Inflation % (FP.CPI.TOTL.ZG, CSV-ZIP CDN)"),
    ("wdi_unemp_ilo", "SL.UEM.TOTL.ZS", "wdi_sl_uem_totl_zs_csv.zip", "World Bank WDI Unemployment % ILO Modeled 1991+ (SL.UEM.TOTL.ZS, CSV-ZIP CDN)"),
    ("wdi_unemp_nat", "SL.UEM.TOTL.NE.ZS", "wdi_sl_uem_totl_ne_zs_csv.zip", "World Bank WDI Unemployment % National Estimate (SL.UEM.TOTL.NE.ZS, CSV-ZIP CDN)"),
)


def fetch_wdi(project_root: Path) -> List[Dict[str, Any]]:
    """Conector heredado `v1.2` (preserva rutas JSON existentes en `data/raw/wdi/`)."""
    raw_dir = project_root / "data" / "raw" / "wdi"
    return [
        fetch_open_url_cached(
            source_id="wdi_pop",
            group_id="wdi",
            title="World Bank WDI Total Population (SP.POP.TOTL, 1960–2025, 48 ISO3)",
            url=WDI_POP_URL,
            dest_file=raw_dir / "wdi_sp_pop_totl_48.json",
            project_root=project_root,
        ),
        fetch_open_url_cached(
            source_id="wdi_gdp_growth",
            group_id="wdi",
            title="World Bank WDI Annual Real GDP Growth % (NY.GDP.MKTP.KD.ZG, 1960–2025, 48 ISO3)",
            url=WDI_GDP_GROWTH_URL,
            dest_file=raw_dir / "wdi_ny_gdp_mktp_kd_zg_48.json",
            project_root=project_root,
        ),
    ]


def fetch_wdi_v2(project_root: Path, *, timeout_sec: int = 45) -> List[Dict[str, Any]]:
    """Descarga los 5 indicadores WDI `v2.0` mediante el endpoint ZIP CSV CDN rápido (con fallback JSON)."""
    raw_dir = project_root / "data" / "raw" / "wdi"
    entries: List[Dict[str, Any]] = []
    for src_id, ind_code, zip_name, title in WDI_V2_INDICATORS:
        zip_path = raw_dir / zip_name
        e_zip = fetch_open_url_cached(
            source_id=src_id,
            group_id="wdi",
            title=title,
            url=WDI_CSV_ZIP_TEMPLATE.format(indicator=ind_code),
            dest_file=zip_path,
            project_root=project_root,
            timeout_sec=timeout_sec,
        )
        if e_zip.get("status") == "downloaded" and zip_path.exists() and zipfile.is_zipfile(zip_path):
            entries.append(e_zip)
            continue
        # Fallback JSON si el CDN ZIP fallara
        json_name = f"wdi_{ind_code.lower().replace('.', '_')}_48.json"
        e_json = fetch_open_url_cached(
            source_id=src_id,
            group_id="wdi",
            title=f"{title} [JSON fallback]",
            url=WDI_JSON_TEMPLATE.format(indicator=ind_code),
            dest_file=raw_dir / json_name,
            project_root=project_root,
            timeout_sec=timeout_sec,
        )
        entries.append(e_json)
    return entries


def _parse_wdi_json(json_path: Path) -> Dict[Tuple[str, int], float]:
    if not json_path.exists():
        return {}
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        return {}
    out: Dict[Tuple[str, int], float] = {}
    for rec in payload[1]:
        iso = str(rec.get("countryiso3code") or "").strip()
        yr_str = str(rec.get("date") or "").strip()
        val = rec.get("value")
        if not iso or not yr_str.isdigit() or val is None:
            continue
        fval = float(val)
        if math.isfinite(fval):
            out[(iso, int(yr_str))] = fval
    return out


def _parse_wdi_csv_zip(
    zip_path: Path,
    *,
    countries: Optional[Sequence[str]] = None,
    year_min: int = 1960,
    year_max: int = 2025,
) -> Dict[Tuple[str, int], float]:
    if not zip_path.exists() or not zipfile.is_zipfile(zip_path):
        return {}
    allowed = set(countries) if countries is not None else None
    out: Dict[Tuple[str, int], float] = {}
    with zipfile.ZipFile(zip_path, "r") as zf:
        data_members = [
            name
            for name in zf.namelist()
            if name.lower().endswith(".csv") and not name.lower().startswith("metadata_")
        ]
        if not data_members:
            return {}
        raw_text = zf.read(sorted(data_members)[0]).decode("utf-8-sig", errors="replace")

    # Localizar fila de cabecera `"Country Name","Country Code",...`
    lines = raw_text.splitlines()
    header_idx: Optional[int] = None
    for idx, line in enumerate(lines[:15]):
        if "Country Code" in line and "Indicator Code" in line:
            header_idx = idx
            break
    if header_idx is None:
        return {}

    reader = csv.DictReader(io.StringIO("\n".join(lines[header_idx:])))
    if reader.fieldnames is None:
        return {}
    year_cols = [c for c in reader.fieldnames if c is not None and c.strip().isdigit()]

    for row in reader:
        iso = str(row.get("Country Code") or "").strip().upper()
        if not iso or (allowed is not None and iso not in allowed):
            continue
        for ycol in year_cols:
            yr = int(ycol.strip())
            if yr < year_min or yr > year_max:
                continue
            raw_v = row.get(ycol)
            if raw_v is None or str(raw_v).strip() == "":
                continue
            try:
                fval = float(str(raw_v).strip())
            except ValueError:
                continue
            if math.isfinite(fval):
                out[(iso, yr)] = fval
    return out


def _load_indicator_map(
    raw_dir: Path,
    *,
    zip_name: str,
    json_name: str,
    countries: Sequence[str],
) -> Dict[Tuple[str, int], float]:
    zpath = raw_dir / zip_name
    if zpath.exists() and zipfile.is_zipfile(zpath):
        res = _parse_wdi_csv_zip(zpath, countries=countries)
        if res:
            return res
    return {
        k: v
        for k, v in _parse_wdi_json(raw_dir / json_name).items()
        if k[0] in set(countries)
    }


def load_wdi_lookups(
    project_root: Path,
) -> Tuple[Dict[Tuple[str, int], float], Dict[Tuple[str, int], float]]:
    """Devuelve `(wdi_pop_persons, wdi_gdp_growth_pct)` indexados por `(ISO3, year)`."""
    raw_dir = project_root / "data" / "raw" / "wdi"
    pop_map = _parse_wdi_json(raw_dir / "wdi_sp_pop_totl_48.json")
    gdp_map = _parse_wdi_json(raw_dir / "wdi_ny_gdp_mktp_kd_zg_48.json")
    if not pop_map:
        pop_map = _parse_wdi_csv_zip(raw_dir / "wdi_sp_pop_totl_csv.zip", countries=UNIVERSE_48)
    if not gdp_map:
        gdp_map = _parse_wdi_csv_zip(raw_dir / "wdi_ny_gdp_mktp_kd_zg_csv.zip", countries=UNIVERSE_48)
    return pop_map, gdp_map


def build_wdi_macro_controls_panel_v2(
    project_root: Path,
    countries: Sequence[str] = UNIVERSE_48,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Construye:
      1. `df_full` -> `data/canonical/panels/wdi_macro_controls_v2_0.parquet` (`48` países, `1960–2025`).
      2. `df_s1`   -> `data/canonical/panels/s1_dev/wdi_macro_s1_dev.parquet` (`6` países `S1_DEV`, `1960–1995`,
         con `global_mean_*` recalculados estrictamente dentro de `S1_DEV <= 1995` para 0 fuga `S2_OOS`).
    Invariante anti-concatenación: `wdi_unemp_ilo_pct` (`1991+`) y `wdi_unemp_nat_pct` jamás se mezclan.
    """
    raw_dir = project_root / "data" / "raw" / "wdi"
    iso_list = sorted(set(str(c).strip().upper() for c in countries))

    gdp_map = _load_indicator_map(
        raw_dir,
        zip_name="wdi_ny_gdp_mktp_kd_zg_csv.zip",
        json_name="wdi_ny_gdp_mktp_kd_zg_48.json",
        countries=iso_list,
    )
    cpi_map = _load_indicator_map(
        raw_dir,
        zip_name="wdi_fp_cpi_totl_zg_csv.zip",
        json_name="wdi_fp_cpi_totl_zg_48.json",
        countries=iso_list,
    )
    unemp_ilo_map = _load_indicator_map(
        raw_dir,
        zip_name="wdi_sl_uem_totl_zs_csv.zip",
        json_name="wdi_sl_uem_totl_zs_48.json",
        countries=iso_list,
    )
    unemp_nat_map = _load_indicator_map(
        raw_dir,
        zip_name="wdi_sl_uem_totl_ne_zs_csv.zip",
        json_name="wdi_sl_uem_totl_ne_zs_48.json",
        countries=iso_list,
    )

    all_keys = sorted(set(gdp_map) | set(cpi_map) | set(unemp_ilo_map) | set(unemp_nat_map))
    rows: List[Dict[str, Any]] = []
    for iso, yr in all_keys:
        if iso not in iso_list or yr < 1960 or yr > 2025:
            continue
        gdp = gdp_map.get((iso, yr), math.nan)
        cpi = cpi_map.get((iso, yr), math.nan)
        cpi_asinh = float(math.asinh(cpi / 10.0)) if math.isfinite(cpi) else math.nan
        # Guardia estricta de régimen estadístico OIT: SL.UEM.TOTL.ZS solo válido >= 1991
        u_ilo = unemp_ilo_map.get((iso, yr), math.nan) if yr >= 1991 else math.nan
        u_nat = unemp_nat_map.get((iso, yr), math.nan)
        rows.append(
            {
                "country_iso3": str(iso),
                "year_ref": int(yr),
                "wdi_gdp_growth_pct": float(gdp) if math.isfinite(gdp) else math.nan,
                "wdi_cpi_inflation_pct": float(cpi) if math.isfinite(cpi) else math.nan,
                "wdi_cpi_asinh": cpi_asinh,
                "wdi_unemp_ilo_pct": float(u_ilo) if math.isfinite(u_ilo) else math.nan,
                "wdi_unemp_nat_pct": float(u_nat) if math.isfinite(u_nat) else math.nan,
            }
        )

    req_cols = [
        "country_iso3",
        "year_ref",
        "wdi_gdp_growth_pct",
        "wdi_cpi_inflation_pct",
        "wdi_cpi_asinh",
        "wdi_unemp_ilo_pct",
        "wdi_unemp_nat_pct",
        "global_mean_cpi_asinh",
        "global_mean_gdp_growth_pct",
    ]
    if not rows:
        empty = pd.DataFrame(columns=req_cols)
        return empty, empty.copy()

    df_base = pd.DataFrame(rows).sort_values(["country_iso3", "year_ref"]).reset_index(drop=True)

    def _attach_global_means(df_in: pd.DataFrame) -> pd.DataFrame:
        out = df_in.copy()
        gm = (
            out.groupby("year_ref", as_index=False)
            .agg(
                global_mean_cpi_asinh=("wdi_cpi_asinh", "mean"),
                global_mean_gdp_growth_pct=("wdi_gdp_growth_pct", "mean"),
            )
        )
        out = out.merge(gm, on="year_ref", how="left")
        out["year_ref"] = out["year_ref"].astype(np.int32)
        return out[req_cols].sort_values(["country_iso3", "year_ref"]).reset_index(drop=True)

    df_full = _attach_global_means(df_base)

    # Espejo S1_DEV estrictamente filtrado ANTES de calcular medias globales (cero fuga S2_OOS)
    s1_mask = (
        df_base["country_iso3"].isin(S1_DEV_COUNTRIES)
        & (df_base["year_ref"] >= S1_DEV_YEAR_MIN)
        & (df_base["year_ref"] <= S1_DEV_YEAR_MAX)
    )
    df_s1 = _attach_global_means(df_base[s1_mask])
    return df_full, df_s1
