"""Conector Kit Nacional Colombia (`COL_ELECTORAL_COMPETITION`, `Tipo A`, Anti-Tony-Blair seguro).

Construye `COL_ELECTORAL_COMPETITION` (`enp_votes`, `top2_concentration`, `Tipo A` puro,
`ideology_kind = "none"` durante el Frente Nacional `1958–1974` y todo el tramo) directamente
desde los escrutinios electorales crudos `v2pavote` en `data/raw/vparty/vparty.RData`,
con *hook* automático de prioridad si se deposita `col_cede_*.*` en `data/raw/manual/`.
"""

from __future__ import annotations

import datetime as dt_mod
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import pyreadr

from etl.core.io import find_manual_files
from etl.core.timeaxis import parse_date_to_timeaxis


def discover_col_cede_manual_file(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    matches = [
        p
        for p in find_manual_files(manual_dir, "col_cede*.*")
        if p.suffix.lower() in {".csv", ".dta", ".xlsx"}
    ]
    return sorted(matches)[-1] if matches else None


def _compute_enp_and_top2(shares_pos: np.ndarray) -> Tuple[float, float]:
    p = np.sort(shares_pos / float(np.sum(shares_pos)))[::-1]
    enp = float(1.0 / max(float(np.sum(p * p)), 1e-12))
    top2 = float(np.sum(p[:2]))
    return enp, top2


def extract_col_electoral_competition_long(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_cede_file: Optional[Path] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrae `COL_ELECTORAL_COMPETITION` (`enp_votes`, `top2_concentration`, `Tipo A`, `ideology_kind='none'`).
    Prioridad:
      1. Archivo manual opcional `data/raw/manual/col_cede*.*` (con columnas `year`, `vote_share` o `votes`).
      2. Escrutinios electorales crudos `v2pavote` en `data/raw/vparty/vparty.RData` (ya en disco).
    """
    if "COL" not in set(str(c).strip().upper() for c in countries):
        return pd.DataFrame(), {"present": False, "skipped_country_scope": True}

    cede_path = explicit_cede_file if explicit_cede_file is not None else discover_col_cede_manual_file(project_root)
    rows: List[Dict[str, Any]] = []
    source_used = "vparty_v2pavote_raw_returns"

    if cede_path is not None and cede_path.exists():
        suf = cede_path.suffix.lower()
        df_c = (
            pd.read_csv(cede_path, low_memory=False)
            if suf == ".csv"
            else (pd.read_stata(cede_path) if suf == ".dta" else pd.read_excel(cede_path))
        )
        col_map = {c.lower(): c for c in df_c.columns}
        yr_col = col_map.get("year") or col_map.get("ano") or col_map.get("year_ref")
        v_col = col_map.get("vote_share") or col_map.get("votes") or col_map.get("votos")
        if yr_col and v_col:
            source_used = f"cede_manual:{cede_path.name}"
            for yr_val, grp in df_c.groupby(yr_col):
                yr = int(float(yr_val))
                vals = pd.to_numeric(grp[v_col], errors="coerce").dropna().to_numpy(dtype=np.float64)
                vals = vals[vals > 0.0]
                if vals.size < 2:
                    continue
                enp, top2 = _compute_enp_and_top2(vals)
                t_yr, yr_ref, imp = parse_date_to_timeaxis(None, fallback_year=yr)
                for v_name, v_val in (("enp_votes", enp), ("top2_concentration", top2)):
                    rows.append(
                        {
                            "country_iso3": "COL",
                            "tensor_family": "COL_ELECTORAL_COMPETITION",
                            "source_id": "col_cede_and_vparty",
                            "clock": "electoral",
                            "variable": v_name,
                            "year_ref": int(yr_ref),
                            "t_years": float(t_yr),
                            "value": float(v_val),
                            "se": math.nan,
                            "n_parties": int(vals.size),
                            "date_imputed": bool(imp),
                            "se_kind": "none",
                        }
                    )

    if not rows:
        vp_path = project_root / "data" / "raw" / "vparty" / "vparty.RData"
        if not vp_path.exists():
            return pd.DataFrame(), {"present": False, "error": "missing_vparty_rdata"}
        vp = list(pyreadr.read_r(str(vp_path)).values())[0]
        sub = vp[(vp["country_text_id"] == "COL") & vp["v2pavote"].notna()].copy()
        for (_, h_date), grp in sub.groupby(["year", "historical_date"], dropna=False):
            yr = int(grp["year"].iloc[0])
            vals = pd.to_numeric(grp["v2pavote"], errors="coerce").dropna().to_numpy(dtype=np.float64)
            vals = vals[vals > 0.0]
            if vals.size < 2:
                continue
            enp, top2 = _compute_enp_and_top2(vals)
            t_yr, yr_ref, imp = parse_date_to_timeaxis(h_date, fallback_year=yr)
            if isinstance(h_date, (dt_mod.date, dt_mod.datetime)) and h_date.month == 12 and h_date.day == 31:
                imp = True
            elif isinstance(h_date, str) and h_date.strip().endswith("-12-31"):
                imp = True
            for v_name, v_val in (("enp_votes", enp), ("top2_concentration", top2)):
                rows.append(
                    {
                        "country_iso3": "COL",
                        "tensor_family": "COL_ELECTORAL_COMPETITION",
                        "source_id": "col_cede_and_vparty",
                        "clock": "electoral",
                        "variable": v_name,
                        "year_ref": int(yr_ref),
                        "t_years": float(t_yr),
                        "value": float(v_val),
                        "se": math.nan,
                        "n_parties": int(vals.size),
                        "date_imputed": bool(imp),
                        "se_kind": "none",
                    }
                )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = (
            df_out.groupby(
                ["country_iso3", "tensor_family", "source_id", "clock", "variable", "year_ref", "t_years", "se_kind"],
                as_index=False,
            )
            .agg({"value": "mean", "se": "mean", "n_parties": "max", "date_imputed": "any"})
            .sort_values(["t_years", "variable"])
            .reset_index(drop=True)
        )

    yrs_unique = sorted(df_out["year_ref"].unique().tolist()) if not df_out.empty else []
    meta = {
        "present": not df_out.empty,
        "source_used": source_used,
        "cede_manual_detected": bool(cede_path is not None and cede_path.exists()),
        "elections_count": len(yrs_unique),
        "year_min": int(yrs_unique[0]) if yrs_unique else None,
        "year_max": int(yrs_unique[-1]) if yrs_unique else None,
        "ideology_kind": "none",
        "frente_nacional_anti_blair_safe": True,
    }
    return df_out, meta
