"""Constructor unificado de `cabinet_episodes_v2_0.parquet` (+ espejo `s1_dev/`) y líneas ejecutivas causales.

Une:
  - `ParlGov` (`29` países: `21` `WEST_22` no-USA + `8` `CEE_8`, con `caretaker_flag` explícito).
  - `DPI2023.csv` (`18` `LATAM_18` + `USA`, `1975–2023`), incluyendo las rotaciones constitucionales
    del Frente Nacional de Colombia (`1962, 1966, 1970`) con `constitutional_pact_turnover = True`
    y `ideology_kind = "none"`.
Aplica la cascada causal unificada `resolve_dynamic_bloc_sign()` (MARPOR -> DPI -> V-Party ->
respaldo pre-1975 degradado a `Tipo B` cuando MARPOR está offline).
"""

from __future__ import annotations

import datetime as dt_mod
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.dpi import extract_dpi_executive_episodes_v2, load_dpi_execrlc_annual_lookup
from etl.connectors.exec_calendar import wh_status_at_date
from etl.connectors.marpor import (
    build_marpor_party_election_lookup,
    build_parlgov_to_cmp_via_partyfacts,
    resolve_parlgov_cabinet_marpor_rile,
)
from etl.connectors.parlgov import extract_parlgov_cabinet_episodes_v2
from etl.connectors.vparty import extract_vparty_cabinet_lookup
from etl.core.bloc_sign import resolve_dynamic_bloc_sign
from etl.core.splits import S1_DEV_COUNTRIES, S1_DEV_YEAR_MAX, S1_DEV_YEAR_MIN, UNIVERSE_48

CABINET_PANEL_REQUIRED_COLUMNS: Tuple[str, ...] = (
    "country_iso3",
    "episode_id",
    "source_kind",
    "year_ref",
    "start_year",
    "end_year",
    "start_t_years",
    "end_t_years",
    "episode_duration_yr",
    "turnover_or_termination_event",
    "era_post1996_flag",
    "enp_parliament_seats",
    "minority_cabinet_flag",
    "coalition_cabinet_flag",
    "divided_gov_flag",
    "cabinet_ideology_bloc_sign",
    "bloc_sign_source",
    "bloc_sign_causal_class",
    "caretaker_flag",
    "constitutional_pact_turnover",
)


def _lookup_latest_vparty_cab_lr(
    iso: str,
    t_eval: float,
    vparty_lookup: Dict[str, List[Tuple[float, int, float]]],
    *,
    max_staleness_yr: float = 6.0,
) -> Tuple[Optional[float], Optional[float]]:
    pts = vparty_lookup.get(iso)
    if not pts:
        return None, None
    best_t: Optional[float] = None
    best_v: Optional[float] = None
    for t_el, _, lr_val in pts:
        if t_el <= float(t_eval) + 1e-6:
            if (float(t_eval) - t_el) <= float(max_staleness_yr) + 1e-6:
                best_t = float(t_el)
                best_v = float(lr_val)
        else:
            break
    return best_v, best_t


def _usa_sign_from_year(t_years: float) -> Optional[float]:
    yr = int(math.floor(t_years))
    if yr < 1933:
        return None
    d = dt_mod.date(max(1933, min(yr, 2026)), 7, 1)
    st = wh_status_at_date(d)
    pcode = int(st["party_code"])
    if pcode == 200:
        return 1.0
    if pcode == 100:
        return -1.0
    return None


def build_cabinet_episodes_panel_v2(
    project_root: Path,
    countries: Sequence[str] = UNIVERSE_48,
    *,
    explicit_mpds_file: Optional[Path] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, List[Dict[str, Any]]]]:
    """
    Construye:
      1. `df_full`: `data/canonical/panels/cabinet_episodes_v2_0.parquet` (`48/48` países).
      2. `df_s1`: `data/canonical/panels/s1_dev/cabinet_episodes_s1_dev.parquet`
         (`S1_DEV_COUNTRIES`, `start_year >= 1945` y `end_year <= 1995`, 0 fuga S2_OOS/S3).
      3. `exec_timelines_by_iso`: diccionario `{ISO3: [episode_dicts...]}` para integración causal
         de stocks ZOH (`d3yr`, `d8yr`) y `exec_unsigned_tenure_qtr_sawtooth` en `ead_approval.py`
         y `gbr_mood.py`.
    """
    iso_list = sorted(set(str(c).strip().upper() for c in countries))
    pg_df = extract_parlgov_cabinet_episodes_v2(project_root, iso_list)
    pg_isos = set(pg_df["country_iso3"].unique()) if not pg_df.empty else set()
    dpi_isos = [c for c in iso_list if c not in pg_isos]
    dpi_df = extract_dpi_executive_episodes_v2(project_root, dpi_isos)

    dpi_rlc_lookup = load_dpi_execrlc_annual_lookup(project_root, iso_list)
    vp_cab_lookup = extract_vparty_cabinet_lookup(project_root, iso_list)
    marpor_party_lookup = build_marpor_party_election_lookup(
        project_root, iso_list, explicit_file=explicit_mpds_file
    )
    pf_bridge = build_parlgov_to_cmp_via_partyfacts(project_root) if marpor_party_lookup else {}

    out_rows: List[Dict[str, Any]] = []
    timelines: Dict[str, List[Dict[str, Any]]] = {}

    # 1. ParlGov (29 países)
    if not pg_df.empty:
        for r in pg_df.itertuples(index=False):
            iso = str(r.country_iso3)
            t_start = float(r.start_t_years)
            yr_start = int(r.start_year)

            mp_rile: Optional[float] = None
            mp_t: Optional[float] = None
            if marpor_party_lookup:
                cab_r, _, latest_t, _ = resolve_parlgov_cabinet_marpor_rile(
                    r.cabinet_party_specs,
                    t_start,
                    marpor_party_lookup,
                    partyfacts_parlgov_to_cmp=pf_bridge,
                )
                mp_rile = cab_r
                mp_t = latest_t

            # DPI execrlc al año de inicio (o año+1 si investido en diciembre)
            dpi_val = dpi_rlc_lookup.get((iso, yr_start))
            if dpi_val is None and (t_start - float(yr_start)) > 0.75:
                dpi_val = dpi_rlc_lookup.get((iso, yr_start + 1))

            vp_lr, vp_t = _lookup_latest_vparty_cab_lr(iso, t_start, vp_cab_lookup)
            pre75_sign = (
                float(r.pre1975_family_fallback_sign)
                if pd.notna(r.pre1975_family_fallback_sign)
                else None
            )

            res = resolve_dynamic_bloc_sign(
                iso,
                t_start,
                year_ref=yr_start,
                marpor_cab_rile=mp_rile,
                marpor_manifesto_t=mp_t,
                dpi_execrlc=dpi_val,
                vparty_cab_lr=vp_lr,
                vparty_election_t=vp_t,
                pre1975_parlgov_family_sign=pre75_sign,
            )

            rec = {
                "country_iso3": iso,
                "episode_id": str(r.episode_id),
                "source_kind": "PARLGOV",
                "year_ref": int(r.year_ref),
                "start_year": int(r.start_year),
                "end_year": int(r.end_year),
                "start_t_years": float(r.start_t_years),
                "end_t_years": float(r.end_t_years),
                "episode_duration_yr": float(r.episode_duration_yr),
                "turnover_or_termination_event": bool(r.turnover_or_termination_event),
                "era_post1996_flag": bool(r.era_post1996_flag),
                "enp_parliament_seats": float(r.enp_parliament_seats) if pd.notna(r.enp_parliament_seats) else math.nan,
                "minority_cabinet_flag": bool(r.minority_cabinet_flag),
                "coalition_cabinet_flag": bool(r.coalition_cabinet_flag),
                "divided_gov_flag": bool(r.divided_gov_flag),
                "cabinet_ideology_bloc_sign": float(res.bloc_sign) if res.bloc_sign is not None else math.nan,
                "bloc_sign_source": str(res.bloc_sign_source),
                "bloc_sign_causal_class": str(res.channel_causal_class),
                "caretaker_flag": bool(r.caretaker_flag),
                "constitutional_pact_turnover": bool(r.constitutional_pact_turnover),
            }
            out_rows.append(rec)
            timelines.setdefault(iso, []).append(
                {
                    **rec,
                    "incumbent_key": f"PM_{int(r.pm_party_id)}",
                }
            )

    # 2. DPI (18 LATAM + USA)
    if not dpi_df.empty:
        for r in dpi_df.itertuples(index=False):
            iso = str(r.country_iso3)
            t_start = float(r.start_t_years)
            yr_start = int(r.start_year)
            dpi_val = float(r.dpi_execrlc_raw) if pd.notna(r.dpi_execrlc_raw) else dpi_rlc_lookup.get((iso, yr_start))
            vp_lr, vp_t = _lookup_latest_vparty_cab_lr(iso, t_start, vp_cab_lookup)
            usa_s = _usa_sign_from_year(t_start) if iso == "USA" else None

            res = resolve_dynamic_bloc_sign(
                iso,
                t_start,
                year_ref=yr_start,
                dpi_execrlc=dpi_val,
                vparty_cab_lr=vp_lr,
                vparty_election_t=vp_t,
                usa_post1933_sign=usa_s,
            )

            rec = {
                "country_iso3": iso,
                "episode_id": str(r.episode_id),
                "source_kind": "DPI",
                "year_ref": int(r.year_ref),
                "start_year": int(r.start_year),
                "end_year": int(r.end_year),
                "start_t_years": float(r.start_t_years),
                "end_t_years": float(r.end_t_years),
                "episode_duration_yr": float(r.episode_duration_yr),
                "turnover_or_termination_event": bool(r.turnover_or_termination_event),
                "era_post1996_flag": bool(r.era_post1996_flag),
                "enp_parliament_seats": float(r.enp_parliament_seats) if pd.notna(r.enp_parliament_seats) else math.nan,
                "minority_cabinet_flag": bool(r.minority_cabinet_flag),
                "coalition_cabinet_flag": bool(r.coalition_cabinet_flag),
                "divided_gov_flag": bool(r.divided_gov_flag),
                "cabinet_ideology_bloc_sign": float(res.bloc_sign) if res.bloc_sign is not None else math.nan,
                "bloc_sign_source": str(res.bloc_sign_source),
                "bloc_sign_causal_class": str(res.channel_causal_class),
                "caretaker_flag": bool(r.caretaker_flag),
                "constitutional_pact_turnover": bool(r.constitutional_pact_turnover),
            }
            out_rows.append(rec)
            timelines.setdefault(iso, []).append(
                {
                    **rec,
                    "incumbent_key": str(r.exec_party_label),
                }
            )

    if not out_rows:
        empty = pd.DataFrame(columns=list(CABINET_PANEL_REQUIRED_COLUMNS))
        return empty, empty.copy(), {}

    df_full = (
        pd.DataFrame(out_rows)[list(CABINET_PANEL_REQUIRED_COLUMNS)]
        .sort_values(["country_iso3", "start_t_years", "episode_id"])
        .reset_index(drop=True)
    )
    df_full["year_ref"] = df_full["year_ref"].astype(np.int32)
    df_full["start_year"] = df_full["start_year"].astype(np.int32)
    df_full["end_year"] = df_full["end_year"].astype(np.int32)

    # Espejo S1_DEV: estrictamente países S1_DEV y episodios 100 % contenidos en 1945..1995
    s1_mask = (
        df_full["country_iso3"].isin(S1_DEV_COUNTRIES)
        & (df_full["start_year"] >= S1_DEV_YEAR_MIN)
        & (df_full["end_year"] <= S1_DEV_YEAR_MAX)
    )
    df_s1 = df_full[s1_mask].reset_index(drop=True)

    for iso in timelines:
        timelines[iso].sort(key=lambda d: float(d["start_t_years"]))

    return df_full, df_s1, timelines
