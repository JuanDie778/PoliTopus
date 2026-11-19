"""Conector CHES v1.0 (1999–2024 Europa + 2020 América Latina): cruce electoral ParlGov + Party Facts + elecciones 2023–2024."""

from __future__ import annotations

import datetime as dt_mod
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.parlgov import load_parlgov_election_shares
from etl.connectors.partyfacts import load_partyfacts_crosswalk
from etl.core.io import fetch_open_url_cached
from etl.core.timeaxis import date_to_fractional_year

CHES_TREND_URL = "https://github.com/chesdata/chesdata.github.io/releases/download/ches-trend/1999-2024_CHES_dataset_meansV2.csv"
CHES_2024_URL = "https://github.com/chesdata/chesdata.github.io/releases/download/ches-europe/CHES_2024_final_v2.csv"
CHES_2024_EXPERT_URL = "https://github.com/chesdata/chesdata.github.io/releases/download/ches-europe/CHES_2024_ALL_Stacked_Expert.csv"
CHES_LA_AGG_URL = "https://github.com/chesdata/chesdata.github.io/releases/download/ches-la/ches_la_2020_aggregate_level_v01.csv"
CHES_LA_EXP_URL = "https://github.com/chesdata/chesdata.github.io/releases/download/ches-la/ches_la_2020_expert_level_v01.csv"

CHES_EU_COUNTRY_TO_ISO3: Dict[int, str] = {
    1: "BEL", 2: "DNK", 3: "DEU", 4: "GRC", 5: "ESP", 6: "FRA", 7: "IRL",
    8: "ITA", 10: "NLD", 11: "GBR", 12: "PRT", 13: "AUT", 14: "FIN", 16: "SWE",
    21: "CZE", 22: "EST", 23: "HUN", 24: "LVA", 25: "LTU", 26: "POL", 28: "SVK",
    29: "SVN", 35: "NOR", 36: "CHE", 38: "LUX", 45: "ISL",
}

CHES_LA_ABB_TO_ISO3: Dict[str, str] = {
    "AR": "ARG", "BO": "BOL", "BR": "BRA", "CL": "CHL", "CO": "COL", "CR": "CRI",
    "EC": "ECU", "MX": "MEX", "PY": "PRY", "PE": "PER", "UY": "URY", "VE": "VEN",
}

# Fechas oficiales exactas de elecciones generales europeas celebradas tras el corte de ParlGov (jun-2023)
POST_PARLGOV_GENERAL_ELECTION_DATES: Dict[Tuple[str, int], dt_mod.date] = {
    ("ESP", 2023): dt_mod.date(2023, 7, 23),
    ("SVK", 2023): dt_mod.date(2023, 9, 30),
    ("POL", 2023): dt_mod.date(2023, 10, 15),
    ("CHE", 2023): dt_mod.date(2023, 10, 22),
    ("NLD", 2023): dt_mod.date(2023, 11, 22),
    ("PRT", 2024): dt_mod.date(2024, 3, 10),
    ("BEL", 2024): dt_mod.date(2024, 6, 9),
    ("FRA", 2024): dt_mod.date(2024, 6, 30),
    ("GBR", 2024): dt_mod.date(2024, 7, 4),
    ("AUT", 2024): dt_mod.date(2024, 9, 29),
    ("LTU", 2024): dt_mod.date(2024, 10, 13),
    ("IRL", 2024): dt_mod.date(2024, 11, 29),
}


def fetch_ches(project_root: Path) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "ches"
    return [
        fetch_open_url_cached(
            source_id="ches_eu_trend",
            group_id="ches",
            title="CHES-Europe Trend File 1999–2024 (v2025.2, 7 olas)",
            url=CHES_TREND_URL,
            dest_file=raw_dir / "1999-2024_CHES_dataset_meansV2.csv",
            project_root=project_root,
        ),
        fetch_open_url_cached(
            source_id="ches_eu_2024",
            group_id="ches",
            title="CHES-Europe 2024 Wave Aggregate (incluye NOR, CHE, ISL + ESP 2023 y GBR 2024)",
            url=CHES_2024_URL,
            dest_file=raw_dir / "CHES_2024_final_v2.csv",
            project_root=project_root,
        ),
        fetch_open_url_cached(
            source_id="ches_eu_2024_expert",
            group_id="ches",
            title="CHES-Europe 2024 Expert-Level Evaluations (SE por partido)",
            url=CHES_2024_EXPERT_URL,
            dest_file=raw_dir / "CHES_2024_ALL_Stacked_Expert.csv",
            project_root=project_root,
        ),
        fetch_open_url_cached(
            source_id="ches_la_2020",
            group_id="ches",
            title="CHES Latin America 2020 Aggregate Wave (12 países)",
            url=CHES_LA_AGG_URL,
            dest_file=raw_dir / "ches_la_2020_aggregate_level_v01.csv",
            project_root=project_root,
        ),
        fetch_open_url_cached(
            source_id="ches_la_2020_expert",
            group_id="ches",
            title="CHES Latin America 2020 Expert-Level Evaluations",
            url=CHES_LA_EXP_URL,
            dest_file=raw_dir / "ches_la_2020_expert_level_v01.csv",
            project_root=project_root,
        ),
    ]


def _compute_2024_expert_se(raw_dir: Path) -> Dict[int, float]:
    exp_path = raw_dir / "CHES_2024_ALL_Stacked_Expert.csv"
    if not exp_path.exists():
        return {}
    exp = pd.read_csv(exp_path, low_memory=False)
    if "party_id" not in exp.columns or "lrgen" not in exp.columns:
        return {}
    se_map: Dict[int, float] = {}
    for pid, grp in exp.dropna(subset=["party_id", "lrgen"]).groupby("party_id"):
        vals = grp["lrgen"].to_numpy(dtype=np.float64)
        if len(vals) >= 2:
            se_map[int(pid)] = float(np.std(vals, ddof=1) / math.sqrt(len(vals)))
    return se_map


def _load_unified_ches_europe_waves(raw_dir: Path) -> pd.DataFrame:
    trend_path = raw_dir / "1999-2024_CHES_dataset_meansV2.csv"
    w24_path = raw_dir / "CHES_2024_final_v2.csv"
    if not trend_path.exists():
        return pd.DataFrame()

    trend = pd.read_csv(trend_path, low_memory=False)
    if w24_path.exists():
        w24 = pd.read_csv(w24_path, low_memory=False)
        w24["year"] = 2024
        extra_codes = set(w24["country"].unique()) - set(trend[trend["year"] == 2024]["country"].unique())
        if extra_codes:
            common_cols = [c for c in trend.columns if c in w24.columns and c != "seat"]
            trend = pd.concat([trend, w24[w24["country"].isin(extra_codes)][common_cols].copy()], ignore_index=True)

    trend["iso3"] = trend["country"].map(CHES_EU_COUNTRY_TO_ISO3)
    # Corrección documentada de errata en CHES 2024 (Polonia 2023, coalición Trzecia Droga = 14.40% total):
    # Polska 2050 (2623) ya viene prorrateado a 7.20%, pero PSL (2606) conservó el 14.40% completo (sumando 102.55%).
    pol_psl_mask = (trend["year"] == 2024) & (trend["party_id"] == 2606) & (trend["vote"] > 14.0)
    trend.loc[pol_psl_mask, "vote"] = 7.20
    return trend.dropna(subset=["iso3", "party_id", "lrgen"]).copy()


def extract_ches_election_long(
    project_root: Path,
    countries: Sequence[str],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Construye `CHES_ELECTION` cruzando posicionamiento dinámico CHES (`1999–2024`) con cuotas
    reales de voto parlamentario nacional (`Tipo A`):
      1. Para elecciones `1997–2023` presentes en `ParlGov`: enlaza cada partido vía `chess` nativo
         o `Party Facts` (`parlgov <-> ches`) hacia la ola CHES contemporánea más cercana (`|Δaño| <= 3`),
         ponderando `(lrgen - 5.0)` por `eff_vote_share` en la fecha exacta de la elección.
      2. Para elecciones generales celebradas tras el retiro de ParlGov (jun-2023), como **`ESP 2023-07-23`**
         y **`GBR 2024-07-04`**, incorpora directamente las cuotas oficiales `vote` de la ola `CHES 2024`
         (donde coaliciones como Sumar+IU+Podemos ya vienen prorrateadas sin doble conteo).
    """
    raw_dir = project_root / "data" / "raw" / "ches"
    ches_df = _load_unified_ches_europe_waves(raw_dir)
    if ches_df.empty:
        return pd.DataFrame(), {}

    target_set = set(countries)
    ches_sub = ches_df[ches_df["iso3"].isin(target_set)].copy()
    if ches_sub.empty:
        return pd.DataFrame(), {}

    se_2024 = _compute_2024_expert_se(raw_dir)
    pf_map = load_partyfacts_crosswalk(project_root)
    pg_to_pf = pf_map.get("parlgov", {})
    ches_to_pf = pf_map.get("ches", {})

    # Índices rápidos: (iso3, wave_year, ches_party_id) -> lrgen centrado y (iso3, wave_year, pf_id) -> lrgen centrado
    by_ches_id: Dict[Tuple[str, int, int], Tuple[float, float]] = {}
    by_pf_id: Dict[Tuple[str, int, int], Tuple[float, float]] = {}
    waves_by_iso: Dict[str, List[int]] = {}

    for r in ches_sub.itertuples(index=False):
        iso = str(r.iso3)
        w_yr = int(r.year)
        cpid = int(r.party_id)
        lr_c = float(r.lrgen) - 5.0
        se_v = se_2024.get(cpid, math.nan) if w_yr == 2024 else math.nan
        by_ches_id[(iso, w_yr, cpid)] = (lr_c, se_v)
        pf_id = ches_to_pf.get(str(cpid))
        if pf_id is not None:
            by_pf_id[(iso, w_yr, int(pf_id))] = (lr_c, se_v)
        waves_by_iso.setdefault(iso, []).append(w_yr)

    for iso in list(waves_by_iso.keys()):
        waves_by_iso[iso] = sorted(set(waves_by_iso[iso]))

    pg_shares = load_parlgov_election_shares(project_root, list(target_set))
    rows: List[Dict[str, Any]] = []
    post2019_summary: Dict[str, Any] = {}
    max_pg_year_by_iso: Dict[str, int] = {}

    # Tramo 1: Elecciones parlamentarias exactas de ParlGov en ventana CHES (year_ref >= 1997)
    if not pg_shares.empty:
        for (iso, e_id), grp in pg_shares.groupby(["country_iso3", "election_id"]):
            iso_str = str(iso)
            yr_ref = int(grp["year_ref"].iloc[0])
            max_pg_year_by_iso[iso_str] = max(max_pg_year_by_iso.get(iso_str, 0), yr_ref)
            if iso_str not in waves_by_iso or yr_ref < 1997:
                continue

            avail_waves = waves_by_iso[iso_str]
            nearest_wave = min(avail_waves, key=lambda wy: abs(wy - yr_ref))
            if abs(nearest_wave - yr_ref) > 4:
                continue

            weights: List[float] = []
            lrs: List[float] = []
            ses: List[float] = []

            for pr in grp.itertuples(index=False):
                matched: Optional[Tuple[float, float]] = None
                if pr.ches_party_id is not None and pd.notna(pr.ches_party_id):
                    matched = by_ches_id.get((iso_str, nearest_wave, int(pr.ches_party_id)))
                if matched is None:
                    pf_id = pg_to_pf.get(str(int(pr.parlgov_party_id)))
                    if pf_id is not None:
                        matched = by_pf_id.get((iso_str, nearest_wave, int(pf_id)))
                if matched is None:
                    continue
                weights.append(float(pr.eff_vote_share))
                lrs.append(matched[0])
                ses.append(matched[1])

            if len(lrs) < 2 or float(np.sum(weights)) < 40.0:
                continue

            w_arr = np.asarray(weights, dtype=np.float64)
            w_norm = w_arr / float(np.sum(w_arr))
            x_arr = np.asarray(lrs, dtype=np.float64)
            se_arr = np.asarray(ses, dtype=np.float64)

            center = float(np.sum(w_norm * x_arr))
            disp = math.sqrt(max(float(np.sum(w_norm * ((x_arr - center) ** 2))), 0.0))
            se_center = (
                math.sqrt(float(np.sum((w_norm * w_norm) * (se_arr * se_arr))))
                if np.all(np.isfinite(se_arr))
                else math.nan
            )
            se_disp = math.nan
            if np.all(np.isfinite(se_arr)):
                if disp > 1e-8:
                    d_dx = w_norm * (x_arr - center) / disp
                    se_disp = math.sqrt(float(np.sum((d_dx * d_dx) * (se_arr * se_arr))))
                else:
                    se_disp = float(np.mean(se_arr))

            t_yr = float(grp["t_years"].iloc[0])
            imp = bool(grp["date_imputed"].iloc[0])

            for var_name, val_out, se_out in (
                ("ches_lr_center", center, se_center),
                ("ches_lr_dispersion", disp, se_disp),
            ):
                rows.append(
                    {
                        "country_iso3": iso_str,
                        "tensor_family": "CHES_ELECTION",
                        "source_id": "ches_eu_trend",
                        "clock": "electoral",
                        "variable": var_name,
                        "year_ref": yr_ref,
                        "t_years": t_yr,
                        "value": float(val_out),
                        "se": float(se_out),
                        "n_parties": len(lrs),
                        "date_imputed": imp,
                        "se_kind": "expert_se_2024_propagated",
                    }
                )

    # Tramo 2: Elecciones generales post-ParlGov directamente desde CHES 2024 (ej. ESP 2023, GBR 2024)
    ches_2024 = ches_sub[ches_sub["year"] == 2024].copy()
    for iso_str, grp in ches_2024.groupby("iso3"):
        ey_vals = grp["electionyear"].dropna().astype(int)
        if ey_vals.empty:
            continue
        ey = int(ey_vals.mode().iloc[0])
        if (iso_str, ey) not in POST_PARLGOV_GENERAL_ELECTION_DATES:
            continue
        if ey <= max_pg_year_by_iso.get(iso_str, 0):
            continue

        edate = POST_PARLGOV_GENERAL_ELECTION_DATES[(iso_str, ey)]
        t_yr = date_to_fractional_year(edate)

        weights = []
        lrs = []
        ses = []
        for r in grp.itertuples(index=False):
            vt = getattr(r, "vote", math.nan)
            if pd.isna(vt) or float(vt) <= 0.0:
                continue
            cpid = int(r.party_id)
            weights.append(float(vt))
            lrs.append(float(r.lrgen) - 5.0)
            ses.append(se_2024.get(cpid, math.nan))

        if len(lrs) < 2:
            continue

        w_arr = np.asarray(weights, dtype=np.float64)
        w_norm = w_arr / float(np.sum(w_arr))
        x_arr = np.asarray(lrs, dtype=np.float64)
        se_arr = np.asarray(ses, dtype=np.float64)

        center = float(np.sum(w_norm * x_arr))
        disp = math.sqrt(max(float(np.sum(w_norm * ((x_arr - center) ** 2))), 0.0))
        se_center = (
            math.sqrt(float(np.sum((w_norm * w_norm) * (se_arr * se_arr))))
            if np.all(np.isfinite(se_arr))
            else math.nan
        )
        se_disp = math.nan
        if np.all(np.isfinite(se_arr)):
            if disp > 1e-8:
                d_dx = w_norm * (x_arr - center) / disp
                se_disp = math.sqrt(float(np.sum((d_dx * d_dx) * (se_arr * se_arr))))
            else:
                se_disp = float(np.mean(se_arr))

        post2019_summary[iso_str] = {
            "election_date": edate.isoformat(),
            "year_ref": ey,
            "n_parties": len(lrs),
            "vote_covered_pct": round(float(np.sum(w_arr)), 2),
        }

        for var_name, val_out, se_out in (
            ("ches_lr_center", center, se_center),
            ("ches_lr_dispersion", disp, se_disp),
        ):
            rows.append(
                {
                    "country_iso3": iso_str,
                    "tensor_family": "CHES_ELECTION",
                    "source_id": "ches_eu_trend",
                    "clock": "electoral",
                    "variable": var_name,
                    "year_ref": ey,
                    "t_years": float(t_yr),
                    "value": float(val_out),
                    "se": float(se_out),
                    "n_parties": len(lrs),
                    "date_imputed": False,
                    "se_kind": "expert_se_2024_propagated",
                }
            )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["country_iso3", "t_years", "variable"]).reset_index(drop=True)
    return df_out, {"post_parlgov_elections_added": post2019_summary}


def load_ches_la_2020_party_summary(project_root: Path) -> pd.DataFrame:
    """Carga CHES-LA 2020 (`latin1`, filtrando `president == 0`) para referencia documental en América Latina."""
    la_path = project_root / "data" / "raw" / "ches" / "ches_la_2020_aggregate_level_v01.csv"
    if not la_path.exists():
        return pd.DataFrame()
    la = pd.read_csv(la_path, encoding="latin1")
    if "president" in la.columns:
        la = la[la["president"] == 0].copy()
    la["country_iso3"] = la["country_abb"].map(CHES_LA_ABB_TO_ISO3)
    la["lrgen_centered"] = la["lrgen"] - 5.0
    la["lrecon_centered"] = la["lrecon"] - 5.0
    return la.dropna(subset=["country_iso3", "lrgen_centered"]).reset_index(drop=True)
