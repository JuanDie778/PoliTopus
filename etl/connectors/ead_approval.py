"""Conector Executive Approval Database v3.0 (`EAD 3.0 Quarterly_11282023.csv`, `Gate 1 v2.0`).

Cumple estrictamente:
  1. Clasificación `Tipo B` (Codebook p. 18: salidas Stimson WCALC *dyad-ratios*,
     `smoothing_causality = "BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD"`, `q6_eligible = False`).
  2. Filtro ESTRICTO anti-interpolación: `(app_marginals_obs > 0) & (neg_marginals_obs > 0)`
     (prohíbe el 100 % de trimestres imputados sin encuestas observadas).
  3. Desambiguación determinista semipresidencial:
     `FRA -> France_Pres`, `POL -> Poland_Exec`, `PRT -> Portugal_Exec`,
     `CZE -> Czech Republic_Exec`, `FIN -> Finland_Exec`.
  4. Emite `EAD_DYAD_APPROVAL_QUARTERLY` con los 5 canales contractuales:
       - `signed_ead_unsmoothed_qtr` = `I_bloc(t) * (Approval_Not_Smoothed - Disapproval_Not_Smoothed)`
       - `raw_net_ead_unsmoothed_qtr` = `Approval_Not_Smoothed - Disapproval_Not_Smoothed`
       - `exec_exp_stock_qtr_d8yr` (integral ZOH causal de `I_bloc(t)`, `tau_1/2 = 8.0 yr`)
       - `exec_unsigned_tenure_qtr_sawtooth` (`>= 0`, `deterministic_counter=True`, `wsindy_derivative_allowed=False`)
       - `signed_ead_smoothed_qtr` = `I_bloc(t) * (Approval_Smoothed - Disapproval_Smoothed)`
"""

from __future__ import annotations

import datetime as dt_mod
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.exec_calendar import (
    integrate_wh_exp_stock_zoh,
    wh_status_at_date,
)
from etl.core.bloc_sign import (
    compute_unsigned_tenure_sawtooth,
    integrate_piecewise_zoh_stock,
    is_col_frente_nacional,
    is_gbr_pre_1945,
    is_usa_pre_1933,
)
from etl.core.io import compute_sha256, find_manual_files
from etl.core.timeaxis import quarter_midpoint_timeaxis

SEMI_PRES_COUNTRY_SERIES: Dict[str, str] = {
    "FRA": "France_Pres",
    "POL": "Poland_Exec",
    "PRT": "Portugal_Exec",
    "CZE": "Czech Republic_Exec",
    "FIN": "Finland_Exec",
}

_QTR_RE = re.compile(r"^(\d{4})[qQ]([1-4])$")


def discover_ead_quarterly_csv(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    candidates = [
        p
        for p in find_manual_files(manual_dir, "*EAD*Quarterly*.csv")
        if p.suffix.lower() == ".csv"
    ]
    if not candidates:
        candidates = [
            p
            for p in find_manual_files(manual_dir, "*ead*quarterly*.csv")
            if p.suffix.lower() == ".csv"
        ]
    return sorted(candidates)[-1] if candidates else None


def probe_ead_v3(project_root: Path) -> List[Dict[str, Any]]:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ead_path = discover_ead_quarterly_csv(project_root)
    if ead_path is None or not ead_path.exists():
        return [
            {
                "source_id": "ead_v3_approval",
                "group_id": "ead",
                "title": "Executive Approval Database v3.0 Quarterly (WCALC Dyad-Ratios)",
                "access_mode": "manual",
                "status": "deferred_manual",
                "http_status": None,
                "url": "https://www.executiveapproval.org/download/",
                "local_relpath": None,
                "bytes": 0,
                "sha256": None,
                "checked_at_utc": now_iso,
                "cache_reused": False,
                "note": "No se detectó EAD 3.0 Quarterly*.csv en data/raw/manual/.",
            }
        ]
    return [
        {
            "source_id": "ead_v3_approval",
            "group_id": "ead",
            "title": "Executive Approval Database v3.0 Quarterly (WCALC Dyad-Ratios)",
            "access_mode": "manual",
            "status": "ingested_manual",
            "http_status": None,
            "url": "https://www.executiveapproval.org/download/",
            "local_relpath": ead_path.relative_to(project_root).as_posix(),
            "bytes": ead_path.stat().st_size,
            "sha256": compute_sha256(ead_path),
            "checked_at_utc": now_iso,
            "cache_reused": True,
            "note": f"Archivo manual EAD v3.0 verificado ({ead_path.name}); 100% Tipo B bloqueado en Q6.",
        }
    ]


def _parse_qtr(qtr_str: Any) -> Optional[Tuple[int, int]]:
    m = _QTR_RE.match(str(qtr_str).strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def _merge_incumbent_spells(episodes: Sequence[Mapping[str, Any]]) -> List[Tuple[float, float]]:
    """Une episodios consecutivos con la misma clave incumbente (`incumbent_key`) para sawtooth."""
    merged: List[Tuple[float, float]] = []
    prev_key: Optional[str] = None
    for ep in episodes:
        if bool(ep.get("caretaker_flag", False)):
            continue
        sa = float(ep["start_t_years"])
        sb = float(ep["end_t_years"])
        key = str(ep.get("incumbent_key", ep.get("episode_id", "")))
        if merged and prev_key == key and abs(sa - merged[-1][1]) <= 0.25:
            merged[-1] = (merged[-1][0], max(merged[-1][1], sb))
        else:
            merged.append((sa, sb))
            prev_key = key
    return merged


def _resolve_episode_at_t(
    t_val: float,
    episodes: Sequence[Mapping[str, Any]],
) -> Optional[Mapping[str, Any]]:
    """Devuelve el episodio ejecutivo activo en `t_val` (o el último previo si brecha <= 1.5 yr)."""
    if not episodes:
        return None
    # Preferir episodios no-caretaker que contengan t_val
    best_fallback: Optional[Mapping[str, Any]] = None
    for ep in episodes:
        sa = float(ep["start_t_years"])
        sb = float(ep["end_t_years"])
        if sa - 1e-6 <= t_val <= sb + 1e-6:
            return ep
        if sa <= t_val and (t_val - sb) <= 1.5:
            best_fallback = ep
    return best_fallback


def extract_ead_dyad_approval_long(
    project_root: Path,
    countries: Sequence[str],
    exec_timelines_by_iso: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    explicit_file: Optional[Path] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrae `EAD_DYAD_APPROVAL_QUARTERLY` (`D = 5`, `Tipo B`, `q6_eligible = False`) con filtro
    estricto `(app_marginals_obs > 0) & (neg_marginals_obs > 0)` y desambiguación semipresidencial.
    """
    ead_path = explicit_file if explicit_file is not None else discover_ead_quarterly_csv(project_root)
    if ead_path is None or not ead_path.exists():
        return pd.DataFrame(), {"present": False}

    df = pd.read_csv(ead_path, low_memory=False)
    req_cols = {
        "qtr",
        "Country",
        "wb_code",
        "Approval_Not_Smoothed",
        "Disapproval_Not_Smoothed",
        "Approval_Smoothed",
        "Disapproval_Smoothed",
        "app_marginals_obs",
        "neg_marginals_obs",
    }
    missing = req_cols - set(df.columns)
    if missing:
        raise ValueError(f"Columnas faltantes en EAD 3.0 Quarterly CSV: {sorted(missing)}")

    target_set = set(str(c).strip().upper() for c in countries)
    df["iso3"] = df["wb_code"].astype(str).str.strip().str.upper()
    sub = df[df["iso3"].isin(target_set)].copy()

    # Desambiguación determinista semipresidencial (1 serie exacta por país)
    selected_chunks: List[pd.DataFrame] = []
    disambig_used: Dict[str, str] = {}
    for iso, g_iso in sub.groupby("iso3", sort=True):
        iso_s = str(iso)
        if iso_s in SEMI_PRES_COUNTRY_SERIES:
            target_series = SEMI_PRES_COUNTRY_SERIES[iso_s]
            g_sel = g_iso[g_iso["Country"].astype(str).str.strip() == target_series].copy()
            disambig_used[iso_s] = target_series
        else:
            # Países sin sufijo semipresidencial: excluir cualquier subserie con '_'
            g_sel = g_iso[~g_iso["Country"].astype(str).str.contains("_", na=False)].copy()
            if not g_sel.empty:
                disambig_used[iso_s] = str(g_sel["Country"].iloc[0])
        if not g_sel.empty:
            selected_chunks.append(g_sel)

    if not selected_chunks:
        return pd.DataFrame(), {"present": True, "countries_selected": 0}

    sel_df = pd.concat(selected_chunks, ignore_index=True)
    total_rows_pre_filter = int(len(sel_df))

    # Filtro ESTRICTO anti-interpolación: prohibir trimestres imputados (app_marginals_obs <= 0 o neg_marginals_obs <= 0)
    app_obs = pd.to_numeric(sel_df["app_marginals_obs"], errors="coerce")
    neg_obs = pd.to_numeric(sel_df["neg_marginals_obs"], errors="coerce")
    app_un = pd.to_numeric(sel_df["Approval_Not_Smoothed"], errors="coerce")
    dis_un = pd.to_numeric(sel_df["Disapproval_Not_Smoothed"], errors="coerce")
    app_sm = pd.to_numeric(sel_df["Approval_Smoothed"], errors="coerce")
    dis_sm = pd.to_numeric(sel_df["Disapproval_Smoothed"], errors="coerce")

    valid_mask = (
        (app_obs > 0.0)
        & (neg_obs > 0.0)
        & app_un.notna()
        & dis_un.notna()
        & app_sm.notna()
        & dis_sm.notna()
    )
    dropped_imputed = int((~valid_mask).sum())
    clean = sel_df[valid_mask].copy()
    clean["raw_net_unsmoothed"] = np.clip(app_un[valid_mask] - dis_un[valid_mask], -100.0, 100.0)
    clean["raw_net_smoothed"] = np.clip(app_sm[valid_mask] - dis_sm[valid_mask], -100.0, 100.0)

    parsed_q = [_parse_qtr(q) for q in clean["qtr"]]
    clean["yr_int"] = [p[0] if p else -1 for p in parsed_q]
    clean["q_int"] = [p[1] if p else -1 for p in parsed_q]
    clean = clean[clean["yr_int"] >= 1900].copy()
    clean["t_years"] = [quarter_midpoint_timeaxis(int(y), int(q))[0] for y, q in zip(clean["yr_int"], clean["q_int"])]
    clean = clean.sort_values(["iso3", "yr_int", "q_int"]).drop_duplicates(["iso3", "yr_int", "q_int"], keep="last").reset_index(drop=True)

    rows: List[Dict[str, Any]] = []
    sign_sources_by_iso: Dict[str, List[str]] = {}
    stock_causal_by_iso: Dict[str, str] = {}

    for iso, g_iso in clean.groupby("iso3", sort=True):
        iso_s = str(iso)
        t_vec = g_iso["t_years"].to_numpy(dtype=np.float64)
        yr_vec = g_iso["yr_int"].to_numpy(dtype=np.int32)
        q_vec = g_iso["q_int"].to_numpy(dtype=np.int32)
        net_un = g_iso["raw_net_unsmoothed"].to_numpy(dtype=np.float64)
        net_sm = g_iso["raw_net_smoothed"].to_numpy(dtype=np.float64)

        if iso_s == "USA":
            # Calendario ejecutivo exacto post-1933 (determinista, Tipo A)
            stock_d8 = integrate_wh_exp_stock_zoh(t_vec, seed_date=dt_mod.date(1933, 3, 4), half_life_yr=8.0)
            signs = np.full(t_vec.size, np.nan, dtype=np.float64)
            tenures = np.full(t_vec.size, np.nan, dtype=np.float64)
            sources_used: set[str] = set()
            causal_used: set[str] = set()
            for i in range(t_vec.size):
                if is_usa_pre_1933(float(t_vec[i]), year_ref=int(yr_vec[i])):
                    continue
                q_mid_month = (int(q_vec[i]) - 1) * 3 + 2
                st = wh_status_at_date(dt_mod.date(int(yr_vec[i]), q_mid_month, 15))
                pcode = int(st["party_code"])
                if pcode in (100, 200):
                    signs[i] = 1.0 if pcode == 200 else -1.0
                    tenures[i] = max(0.0, float(st["tenure_yr"]))
                    sources_used.add("usa_exec_calendar_post1933")
                    causal_used.add("A")
        else:
            episodes = list(exec_timelines_by_iso.get(iso_s, []))
            if not episodes:
                continue
            # Construir spells con signo dinámico para stock ZOH d8yr y spells incumbentes para sawtooth
            zoh_spells: List[Tuple[float, float, float]] = []
            for ep in episodes:
                sg = ep.get("cabinet_ideology_bloc_sign", math.nan)
                sg_f = float(sg) if (sg is not None and pd.notna(sg) and math.isfinite(float(sg))) else math.nan
                zoh_spells.append((float(ep["start_t_years"]), float(ep["end_t_years"]), sg_f))
            # Semilla en el inicio del primer episodio con signo finito
            valid_sign_eps = [sp for sp in zoh_spells if math.isfinite(sp[2])]
            if not valid_sign_eps:
                continue
            seed_t = float(valid_sign_eps[0][0])
            stock_d8 = integrate_piecewise_zoh_stock(t_vec, zoh_spells, half_life_yr=8.0, seed_t=seed_t)
            inc_spells = _merge_incumbent_spells(episodes)
            tenures = compute_unsigned_tenure_sawtooth(t_vec, inc_spells)

            signs = np.full(t_vec.size, np.nan, dtype=np.float64)
            sources_used = set()
            causal_used = set()
            for i in range(t_vec.size):
                tv = float(t_vec[i])
                yr = int(yr_vec[i])
                # Guardas duras Anti-Tony-Blair
                if iso_s == "COL" and is_col_frente_nacional(tv, year_ref=yr):
                    continue
                if iso_s == "GBR" and is_gbr_pre_1945(tv, year_ref=yr):
                    continue
                ep = _resolve_episode_at_t(tv, episodes)
                if ep is None:
                    continue
                sg = ep.get("cabinet_ideology_bloc_sign", math.nan)
                if sg is None or pd.isna(sg) or not math.isfinite(float(sg)):
                    continue
                signs[i] = float(sg)
                sources_used.add(str(ep.get("bloc_sign_source", "unknown")))
                causal_used.add(str(ep.get("bloc_sign_causal_class", "B")))

        sign_sources_by_iso[iso_s] = sorted(sources_used)
        stock_causal_by_iso[iso_s] = "B" if ("B" in causal_used or not causal_used) else "A"

        for i in range(t_vec.size):
            if not (
                math.isfinite(signs[i])
                and math.isfinite(stock_d8[i])
                and math.isfinite(tenures[i])
            ):
                continue
            ten_nonneg = max(0.0, float(tenures[i]))
            signed_un = float(np.clip(signs[i] * net_un[i], -100.0, 100.0))
            signed_sm = float(np.clip(signs[i] * net_sm[i], -100.0, 100.0))
            yr = int(yr_vec[i])
            tv = float(t_vec[i])
            for v_name, v_val in (
                ("signed_ead_unsmoothed_qtr", signed_un),
                ("raw_net_ead_unsmoothed_qtr", float(net_un[i])),
                ("exec_exp_stock_qtr_d8yr", float(np.clip(stock_d8[i], -1.0, 1.0))),
                ("exec_unsigned_tenure_qtr_sawtooth", ten_nonneg),
                ("signed_ead_smoothed_qtr", signed_sm),
            ):
                rows.append(
                    {
                        "country_iso3": iso_s,
                        "tensor_family": "EAD_DYAD_APPROVAL_QUARTERLY",
                        "source_id": "ead_v3_approval",
                        "clock": "quarterly",
                        "variable": v_name,
                        "year_ref": yr,
                        "t_years": tv,
                        "value": v_val,
                        "se": math.nan,
                        "n_parties": 2,
                        "date_imputed": False,
                        "se_kind": "none",
                    }
                )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["country_iso3", "t_years", "variable"]).reset_index(drop=True)

    meta = {
        "present": True,
        "filename": ead_path.name,
        "total_rows_selected_universe": total_rows_pre_filter,
        "dropped_imputed_rows_count": dropped_imputed,
        "non_imputed_rows_retained": int(len(clean)),
        "emitted_countries_count": int(df_out["country_iso3"].nunique()) if not df_out.empty else 0,
        "semi_pres_disambiguation": {k: v for k, v in disambig_used.items() if k in SEMI_PRES_COUNTRY_SERIES},
        "bloc_sign_sources_by_iso": sign_sources_by_iso,
        "stock_causal_class_by_iso": stock_causal_by_iso,
    }
    return df_out, meta
