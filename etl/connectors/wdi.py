"""Conector World Bank WDI API v2 (sin API key, CC BY 4.0): población SP.POP.TOTL y crecimiento PIB NY.GDP.MKTP.KD.ZG."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

from etl.core.io import fetch_open_url_cached
from etl.core.splits import UNIVERSE_48

_ISO_JOINED = ";".join(UNIVERSE_48)
WDI_POP_URL = (
    f"https://api.worldbank.org/v2/country/{_ISO_JOINED}/indicator/SP.POP.TOTL"
    "?format=json&date=1960:2025&per_page=20000"
)
WDI_GDP_GROWTH_URL = (
    f"https://api.worldbank.org/v2/country/{_ISO_JOINED}/indicator/NY.GDP.MKTP.KD.ZG"
    "?format=json&date=1960:2025&per_page=20000"
)


def fetch_wdi(project_root: Path) -> List[Dict[str, Any]]:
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


def load_wdi_lookups(
    project_root: Path,
) -> Tuple[Dict[Tuple[str, int], float], Dict[Tuple[str, int], float]]:
    """Devuelve `(wdi_pop_persons, wdi_gdp_growth_pct)` indexados por `(ISO3, year)`."""
    raw_dir = project_root / "data" / "raw" / "wdi"
    pop_map = _parse_wdi_json(raw_dir / "wdi_sp_pop_totl_48.json")
    gdp_map = _parse_wdi_json(raw_dir / "wdi_ny_gdp_mktp_kd_zg_48.json")
    return pop_map, gdp_map
