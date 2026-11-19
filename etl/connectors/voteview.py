"""Conector Voteview v1.0 (USA House): centro ideológico de cámara y polarización bipartidista."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Sequence

import numpy as np
import pandas as pd

from etl.core.io import fetch_open_url_cached
from etl.core.timeaxis import congress_start_timeaxis

VOTEVIEW_MEMBERS_URL = "https://voteview.com/static/data/out/members/HSall_members.csv"
VOTEVIEW_PARTIES_URL = "https://voteview.com/static/data/out/parties/HSall_parties.csv"


def fetch_voteview(project_root: Path) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "voteview"
    e1 = fetch_open_url_cached(
        source_id="voteview_members",
        group_id="voteview",
        title="Voteview HSall Members (DW-NOMINATE Congress 1–present)",
        url=VOTEVIEW_MEMBERS_URL,
        dest_file=raw_dir / "HSall_members.csv",
        project_root=project_root,
    )
    e2 = fetch_open_url_cached(
        source_id="voteview_parties",
        group_id="voteview",
        title="Voteview HSall Parties Summary",
        url=VOTEVIEW_PARTIES_URL,
        dest_file=raw_dir / "HSall_parties.csv",
        project_root=project_root,
    )
    return [e1, e2]


def extract_voteview_long(
    project_root: Path,
    countries: Sequence[str],
) -> pd.DataFrame:
    """
    Extrae `VOTEVIEW_HOUSE` (solo si `"USA"` pertenece a `countries`):
      - `house_lr_center`: centro ideológico ponderado por escaños Dem/Rep en la Cámara (`[-1, +1]`,
        `< 0` liberal/izquierda, `> 0` conservador/derecha).
      - `house_polarization`: distancia entre medianas partidistas `rep_median - dem_median` (`[0, 2]`).
    """
    if "USA" not in set(countries):
        return pd.DataFrame()

    vv_path = project_root / "data" / "raw" / "voteview" / "HSall_members.csv"
    if not vv_path.exists():
        return pd.DataFrame()

    vv = pd.read_csv(vv_path)
    modern = vv[
        (vv["chamber"] == "House")
        & (vv["congress"] >= 35)
        & (vv["party_code"].isin([100, 200]))
        & vv["nominate_dim1"].notna()
    ].copy()

    rows: List[Dict[str, Any]] = []
    for c_num, grp in modern.groupby("congress"):
        dem = grp[grp["party_code"] == 100]["nominate_dim1"].to_numpy(dtype=np.float64)
        rep = grp[grp["party_code"] == 200]["nominate_dim1"].to_numpy(dtype=np.float64)
        if len(dem) < 5 or len(rep) < 5:
            continue

        dem_med = float(np.median(dem))
        rep_med = float(np.median(rep))
        dem_se = float(1.4826 * np.median(np.abs(dem - dem_med)) / math.sqrt(len(dem)))
        rep_se = float(1.4826 * np.median(np.abs(rep - rep_med)) / math.sqrt(len(rep)))

        tot = float(len(dem) + len(rep))
        w_dem = float(len(dem)) / tot
        w_rep = float(len(rep)) / tot

        center = w_dem * dem_med + w_rep * rep_med
        se_center = math.sqrt((w_dem * w_dem) * (dem_se * dem_se) + (w_rep * w_rep) * (rep_se * rep_se))

        pol_gap = rep_med - dem_med
        se_pol = math.sqrt(dem_se * dem_se + rep_se * rep_se)

        t_yr, yr_ref = congress_start_timeaxis(int(c_num))

        for var_name, val_out, se_out in (
            ("house_lr_center", center, se_center),
            ("house_polarization", pol_gap, se_pol),
        ):
            rows.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "VOTEVIEW_HOUSE",
                    "source_id": "voteview_members",
                    "clock": "biennial",
                    "variable": var_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": float(val_out),
                    "se": float(se_out),
                    "n_parties": 2,
                    "date_imputed": False,
                    "se_kind": "derived_mad_se",
                }
            )

    return pd.DataFrame(rows)
