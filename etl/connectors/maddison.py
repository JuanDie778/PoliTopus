"""Conector Maddison Project Database 2023 (GGDC / DataverseNL, CC BY 4.0) y empalme macro con WDI."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple

import pandas as pd

from etl.core.io import fetch_open_url_cached
from etl.core.splits import UNIVERSE_48

# DataverseNL oficial (doi:10.34894/INZBF2): requiere GET directo (HEAD devuelve 403 en S3 redirect)
MADDISON_2023_XLSX_URL = "https://dataverse.nl/api/access/datafile/421302"


def fetch_maddison(project_root: Path) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "maddison"
    return [
        fetch_open_url_cached(
            source_id="maddison_2023",
            group_id="maddison",
            title="Maddison Project Database 2023 (Bolt & van Zanden 2024, 1789–2022)",
            url=MADDISON_2023_XLSX_URL,
            dest_file=raw_dir / "mpd2023_web.xlsx",
            project_root=project_root,
        )
    ]


def load_maddison_lookups(
    project_root: Path,
    *,
    min_year: int = 1788,
) -> Tuple[Dict[Tuple[str, int], float], Dict[Tuple[str, int], float]]:
    """
    Carga Maddison 2023 (`Full data`) aplicando dos reglas físicas críticas:
      1. `pop` en Maddison viene en MILES de habitantes -> multiplicar por `1000.0` para personas exactas.
      2. Crecimiento real `% PIB` calculado estrictamente dentro de Maddison sobre años consecutivos
         (`year[t] - year[t-1] == 1`): usa `gdppc * pop` cuando ambos existen y `gdppc` cuando falta `pop`
         en el siglo XIX temprano (`1789–1819`). Jamás cruza niveles entre Maddison y WDI.
    """
    xlsx_path = project_root / "data" / "raw" / "maddison" / "mpd2023_web.xlsx"
    if not xlsx_path.exists():
        return {}, {}

    df = pd.read_excel(xlsx_path, sheet_name="Full data")
    sub = df[
        df["countrycode"].isin(set(UNIVERSE_48))
        & (df["year"] >= int(min_year))
    ].dropna(how="all", subset=["gdppc", "pop"]).copy()
    sub["year_int"] = sub["year"].astype(int)
    sub = sub.sort_values(["countrycode", "year_int"]).reset_index(drop=True)

    pop_persons: Dict[Tuple[str, int], float] = {}
    gdp_growth_pct: Dict[Tuple[str, int], float] = {}

    for iso, grp in sub.groupby("countrycode"):
        prev_yr: int | None = None
        prev_gdppc: float | None = None
        prev_pop: float | None = None

        for r in grp.itertuples(index=False):
            yr = int(r.year_int)
            p_raw = float(r.pop) if pd.notna(r.pop) and float(r.pop) > 0.0 else math.nan
            g_raw = float(r.gdppc) if pd.notna(r.gdppc) and float(r.gdppc) > 0.0 else math.nan

            if math.isfinite(p_raw):
                pop_persons[(str(iso), yr)] = p_raw * 1000.0

            if prev_yr is not None and (yr - prev_yr) == 1 and math.isfinite(g_raw) and prev_gdppc is not None:
                if math.isfinite(p_raw) and prev_pop is not None and math.isfinite(prev_pop):
                    prev_tot = prev_gdppc * prev_pop
                    cur_tot = g_raw * p_raw
                    gdp_growth_pct[(str(iso), yr)] = 100.0 * (cur_tot / prev_tot - 1.0)
                else:
                    gdp_growth_pct[(str(iso), yr)] = 100.0 * (g_raw / prev_gdppc - 1.0)

            prev_yr = yr
            prev_gdppc = g_raw if math.isfinite(g_raw) else None
            prev_pop = p_raw if math.isfinite(p_raw) else None

    return pop_persons, gdp_growth_pct


def merge_macro_lookups(
    *,
    wdi_pop: Mapping[Tuple[str, int], float],
    wdi_gdp_growth: Mapping[Tuple[str, int], float],
    maddison_pop: Mapping[Tuple[str, int], float],
    maddison_gdp_growth: Mapping[Tuple[str, int], float],
) -> Tuple[Dict[Tuple[str, int], float], Dict[Tuple[str, int], float]]:
    """
    Regla determinista de prioridad por `(ISO3, year)`:
      - Población (`POPW`): `WDI SP.POP.TOTL` para `year >= 1960` (primario); `Maddison pop * 1000` de respaldo (`<= 1959`).
      - Crecimiento `% PIB` (`bit 1`): `WDI NY.GDP.MKTP.KD.ZG` cuando existe (`>= 1961`); `Maddison` en años previos.
    """
    pop_merged = dict(maddison_pop)
    pop_merged.update(wdi_pop)

    gdp_merged = dict(maddison_gdp_growth)
    gdp_merged.update(wdi_gdp_growth)
    return pop_merged, gdp_merged
