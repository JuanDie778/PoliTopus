"""Orquestador maestro del ETL Gate 1 v1.2a (48 países + USA Gold-Standard Lab F1–F9 + P1=Opción B + Red Team 15)."""

from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.anes import extract_anes_cdf_long, probe_anes_cdf
from etl.connectors.ches import extract_ches_election_long, fetch_ches, load_ches_la_2020_party_summary
from etl.connectors.dpi import extract_dpi_execrlc
from etl.connectors.maddison import fetch_maddison, load_maddison_lookups, merge_macro_lookups
from etl.connectors.manual import probe_manual_sources
from etl.connectors.marpor import extract_marpor_economic_peers, extract_marpor_long, fetch_marpor
from etl.connectors.parlgov import extract_parlgov_competition_long, fetch_parlgov
from etl.connectors.partyfacts import fetch_partyfacts
from etl.connectors.stimson import extract_stimson_mood_long, extract_stimson_v12a_long
from etl.connectors.ucsb_app import (
    extract_ucsb_gallup_quarterly_long,
    extract_ucsb_pres_elections_long,
    fetch_ucsb_app,
)
from etl.connectors.vdem import extract_vdem_long_and_lookups, fetch_vdem
from etl.connectors.voteview import (
    extract_usa_voteview_v12a_long,
    extract_voteview_long,
    fetch_voteview,
)
from etl.connectors.vparty import (
    extract_usa_house_popvote_long,
    extract_vparty_long,
    fetch_vparty,
)
from etl.connectors.wdi import fetch_wdi, load_wdi_lookups
from etl.core.aggregates import compute_annual_regional_aggregate
from etl.core.audit import generate_gate1_audit_report
from etl.core.canonical_diff import (
    compute_canonical_diff_against_snapshot,
    compute_v11_to_v12_canonical_diff,
)
from etl.core.catalog import render_data_catalog_md
from etl.core.convergence import evaluate_series_convergence
from etl.core.io import compute_sha256, write_json_lf
from etl.core.quality import evaluate_spell_quality_v1
from etl.core.redteam import run_quarantine_red_team_suite
from etl.core.registry import (
    GATE1_SOURCES,
    TENSOR_FAMILIES,
    V12A_TENSOR_FAMILIES,
    V12B_TENSOR_FAMILIES,
    TensorFamilySpec,
)
from etl.core.spells import split_spells_v1
from etl.core.splits import (
    CEE_8,
    CORE_40,
    LATAM_18,
    S1_DEV_COUNTRIES,
    S1_DEV_YEAR_MAX,
    S1_DEV_YEAR_MIN,
    S1_HIST_COUNTRIES,
    UNIVERSE_48,
    WEST_22,
    classify_observation_split,
    evaluate_tensor_quarantine,
    write_splits_manifest_with_seal,
)
from etl.core.tensor import (
    build_exog_shock_mask_v1,
    save_poli_state_tensor_v1,
    verify_poli_state_tensor_v1,
)
from etl.core.timeaxis import parse_date_to_timeaxis

FAMILY_IDEOLOGY_AXIS: Dict[str, str] = {
    "VDEM_IDEOL": "economic_lr",
    "VPARTY_ELECTION": "economic_lr",
    "VOTEVIEW_HOUSE": "economic_lr",
    "USA_THERMOSTAT_BIENNIAL": "public_mood_lr",
    "CHES_ELECTION": "general_lr",
    "MARPOR_ELECTION": "general_lr",
    "USA_VOTEVIEW_BICAMERAL_BIENNIAL": "economic_lr",
    "USA_VOTEVIEW_TRIFECTA_BIENNIAL": "economic_lr",
    "USA_PARTY_POLES_HOUSE": "economic_lr",
    "USA_PARTY_POLES_SENATE": "economic_lr",
    "USA_MACRO_POLITY_ANNUAL": "public_mood_lr",
    "USA_MOOD_QUARTERLY": "public_mood_lr",
}


def _safe_pearson(x: Sequence[float], y: Sequence[float]) -> float:
    xa = np.asarray(x, dtype=np.float64)
    ya = np.asarray(y, dtype=np.float64)
    if len(xa) < 3 or len(xa) != len(ya):
        return 0.0
    xc = xa - float(np.mean(xa))
    yc = ya - float(np.mean(ya))
    denom = math.sqrt(float(np.dot(xc, xc) * np.dot(yc, yc)))
    return float(np.dot(xc, yc) / denom) if denom > 1e-15 else 0.0


def resolve_country_list(mode: str) -> Sequence[str]:
    if mode == "core":
        return CORE_40
    if mode == "all":
        return UNIVERSE_48
    raise ValueError(f"Modo de países inválido '{mode}'; use 'core' o 'all'.")


def _probe_exec_calendar_source(project_root: Path) -> List[Dict[str, Any]]:
    cal_file = project_root / "etl" / "connectors" / "exec_calendar.py"
    return [
        {
            "source_id": "exec_calendar_usa",
            "group_id": "exec_calendar",
            "title": "U.S. Constitutional Executive & Congressional Term Calendar (1789–present)",
            "url": "https://www.archives.gov/electoral-college/historical",
            "status": "deterministic_local_code",
            "local_relpath": cal_file.relative_to(project_root).as_posix(),
            "bytes": cal_file.stat().st_size,
            "sha256": compute_sha256(cal_file),
        }
    ]


def run_fetch_and_staging(project_root: Path, *, countries_mode: str = "all") -> Dict[str, Any]:
    """Ejecuta descargas abiertas reproducibles y extrae las tablas de staging verificadas (Spec v1.2a)."""
    countries = resolve_country_list(countries_mode)
    raw_dir = project_root / "data" / "raw"
    staging_dir = project_root / "data" / "staging"
    raw_dir.mkdir(parents=True, exist_ok=True)
    staging_dir.mkdir(parents=True, exist_ok=True)

    raw_manifest_path = raw_dir / "gate1_raw_manifest.json"
    prev_raw_by_id: Dict[str, Dict[str, Any]] = {}
    if raw_manifest_path.exists():
        prev_payload = json.loads(raw_manifest_path.read_text(encoding="utf-8"))
        for item in prev_payload.get("sources", []):
            prev_raw_by_id[str(item["source_id"])] = item

    raw_entries: List[Dict[str, Any]] = []
    for fetcher in (
        fetch_vdem,
        fetch_vparty,
        fetch_voteview,
        fetch_parlgov,
        fetch_ches,
        fetch_partyfacts,
        fetch_wdi,
        fetch_maddison,
        fetch_marpor,
        probe_manual_sources,
        probe_anes_cdf,
        _probe_exec_calendar_source,
        fetch_ucsb_app,
    ):
        for entry in fetcher(project_root):
            prev_e = prev_raw_by_id.get(str(entry["source_id"]))
            if (
                prev_e is not None
                and prev_e.get("status") == entry.get("status")
                and prev_e.get("sha256") == entry.get("sha256")
                and "checked_at_utc" in prev_e
            ):
                entry["checked_at_utc"] = prev_e["checked_at_utc"]
            raw_entries.append(entry)

    raw_manifest = {
        "manifest_version": "gate1_raw_v1.2",
        "countries_mode": countries_mode,
        "countries_count": len(countries),
        "sources": raw_entries,
    }
    raw_manifest_sha = write_json_lf(raw_manifest_path, raw_manifest)

    df_vdem, vdem_lookups = extract_vdem_long_and_lookups(project_root, countries)
    df_vparty = extract_vparty_long(project_root, countries)
    df_voteview = extract_voteview_long(project_root, countries)
    df_stim_ann, df_thermo, stim_meta = extract_stimson_mood_long(project_root, df_voteview)
    df_parlgov = extract_parlgov_competition_long(project_root, countries)
    df_ches, ches_meta = extract_ches_election_long(project_root, countries)
    df_marpor = extract_marpor_long(project_root, countries)
    marpor_econ_peers = extract_marpor_economic_peers(project_root, countries)
    df_dpi, dpi_peers, dpi_meta = extract_dpi_execrlc(project_root, countries)
    df_ches_la = load_ches_la_2020_party_summary(project_root)

    # Oleada USA Gold-Standard Lab v1.2a (F1–F9) + v1.2b (F10/F10b ANES CDF)
    df_vv_v12, vv_v12_meta = extract_usa_voteview_v12a_long(project_root, countries)
    df_stim_v12, stim_v12_meta = extract_stimson_v12a_long(project_root, countries)
    df_f6, f6_le1995 = extract_usa_house_popvote_long(project_root, countries)
    df_f8, f8_meta = extract_ucsb_gallup_quarterly_long(project_root, countries)
    df_f9, f9_meta = extract_ucsb_pres_elections_long(project_root, countries)
    df_anes, anes_meta = extract_anes_cdf_long(project_root, countries)

    wdi_pop, wdi_gdp = load_wdi_lookups(project_root)
    mad_pop, mad_gdp = load_maddison_lookups(project_root)
    pop_merged, gdp_merged = merge_macro_lookups(
        wdi_pop=wdi_pop,
        wdi_gdp_growth=wdi_gdp,
        maddison_pop=mad_pop,
        maddison_gdp_growth=mad_gdp,
    )

    frames = [
        f
        for f in (
            df_vdem,
            df_vparty,
            df_voteview,
            df_stim_ann,
            df_thermo,
            df_parlgov,
            df_ches,
            df_marpor,
            df_dpi,
            df_vv_v12,
            df_stim_v12,
            df_f6,
            df_f8,
            df_f9,
            df_anes,
        )
        if not f.empty
    ]
    df_all = (
        pd.concat(frames, ignore_index=True)
        .sort_values(["tensor_family", "country_iso3", "t_years", "variable"])
        .reset_index(drop=True)
    )

    staging_parquet = staging_dir / "gate1_long.parquet"
    df_all.to_parquet(staging_parquet, index=False)

    by_source_cov: Dict[str, Any] = {}
    for sid, grp in df_all.groupby("source_id"):
        by_source_cov[str(sid)] = {
            "countries_n": int(grp["country_iso3"].nunique()),
            "rows_n": int(len(grp)),
            "year_min": int(grp["year_ref"].min()),
            "year_max": int(grp["year_ref"].max()),
        }

    by_family_cov: Dict[str, Any] = {}
    for fid, grp in df_all.groupby("tensor_family"):
        by_family_cov[str(fid)] = {
            "countries_n": int(grp["country_iso3"].nunique()),
            "rows_n": int(len(grp)),
            "year_min": int(grp["year_ref"].min()),
            "year_max": int(grp["year_ref"].max()),
        }

    staging_manifest = {
        "manifest_version": "gate1_staging_v1.2",
        "raw_manifest_sha256": raw_manifest_sha,
        "parquet_relpath": staging_parquet.relative_to(project_root).as_posix(),
        "parquet_bytes": staging_parquet.stat().st_size,
        "parquet_sha256": compute_sha256(staging_parquet),
        "total_rows": int(len(df_all)),
        "vdem_release": vdem_lookups["vdem_release"],
        "macro_coverage": {
            "pop_country_years": len(pop_merged),
            "gdp_growth_country_years": len(gdp_merged),
        },
        "stimson_summary": stim_meta,
        "stimson_v12a_summary": {
            k: v for k, v in stim_v12_meta.items() if k != "f5_mood_qtr_le1995"
        },
        "voteview_v12a_dedup_summary": {
            k: v
            for k, v in vv_v12_meta.items()
            if not k.startswith("nokken_") and k != "f1_seat_margin_by_cong_le1995"
        },
        "ucsb_f8_summary": {k: v for k, v in f8_meta.items() if k != "f8_le1995_net"},
        "ucsb_f9_summary": {k: v for k, v in f9_meta.items() if k != "f9_le1995_records"},
        "anes_v12b_summary": {
            k: v
            for k, v in anes_meta.items()
            if k not in {"f10_le1995_records", "f10b_le1995_records"}
        },
        "dpi_summary": dpi_meta,
        "ches_la_2020_parties_n": int(len(df_ches_la)),
        "ches_post_parlgov": ches_meta.get("post_parlgov_elections_added", {}),
        "ches_reclassified_tipo_b": ches_meta.get("countries_reclassified_tipo_b", []),
        "by_source": by_source_cov,
        "by_family": by_family_cov,
    }
    staging_manifest_sha = write_json_lf(staging_dir / "gate1_staging_manifest.json", staging_manifest)

    return {
        "countries": list(countries),
        "raw_manifest": raw_manifest,
        "raw_manifest_sha256": raw_manifest_sha,
        "staging_manifest": staging_manifest,
        "staging_manifest_sha256": staging_manifest_sha,
        "df_long": df_all,
        "vdem_lookups": vdem_lookups,
        "ches_meta": ches_meta,
        "stim_meta": stim_meta,
        "stim_v12_meta": stim_v12_meta,
        "vv_v12_meta": vv_v12_meta,
        "f6_le1995": f6_le1995,
        "f8_meta": f8_meta,
        "f9_meta": f9_meta,
        "anes_meta": anes_meta,
        "dpi_meta": dpi_meta,
        "dpi_peers": dpi_peers,
        "marpor_econ_peers": marpor_econ_peers,
        "pop_lookup": pop_merged,
        "gdp_growth_lookup": gdp_merged,
    }


def _pivot_family_country(
    df_fam: pd.DataFrame,
    fspec: TensorFamilySpec,
) -> Optional[Dict[str, np.ndarray]]:
    ch_list = list(fspec.channel_names)
    sub = df_fam[df_fam["variable"].isin(ch_list)].copy()
    if sub.empty:
        return None

    piv_v = sub.pivot_table(index=["t_years", "year_ref"], columns="variable", values="value", aggfunc="first")
    if any(ch not in piv_v.columns for ch in ch_list):
        return None
    piv_v = piv_v.dropna(subset=ch_list).sort_index()
    if len(piv_v) < 2:
        return None

    piv_se = sub.pivot_table(
        index=["t_years", "year_ref"], columns="variable", values="se", aggfunc="first", dropna=False
    )
    piv_se = piv_se.reindex(piv_v.index)
    piv_np = sub.groupby(["t_years", "year_ref"])["n_parties"].min().reindex(piv_v.index)

    t_arr = np.asarray([float(idx[0]) for idx in piv_v.index], dtype=np.float64)
    y_arr = np.asarray([int(idx[1]) for idx in piv_v.index], dtype=np.int32)
    x_arr = np.column_stack([piv_v[ch].to_numpy(dtype=np.float64) for ch in ch_list])
    se_arr = np.column_stack(
        [
            piv_se[ch].to_numpy(dtype=np.float64) if ch in piv_se.columns else np.full(len(t_arr), np.nan)
            for ch in ch_list
        ]
    )
    np_arr = piv_np.fillna(2).to_numpy(dtype=np.int32)

    return {
        "t_years": np.ascontiguousarray(t_arr, dtype=np.float64),
        "year_ref": np.ascontiguousarray(y_arr, dtype=np.int32),
        "state_raw": np.ascontiguousarray(x_arr, dtype=np.float64),
        "state_se": np.ascontiguousarray(se_arr, dtype=np.float64),
        "n_parties": np.ascontiguousarray(np_arr, dtype=np.int32),
    }


def _build_convergence_maps(
    project_root: Path,
    df_long: pd.DataFrame,
    countries: Sequence[str],
    rc_map: Dict[Tuple[str, int], bool],
    ches_meta: Dict[str, Any],
    marpor_econ_peers: Dict[str, List[Tuple[float, int, float]]],
    dpi_peers: Dict[str, List[Tuple[float, int, float]]],
    vv_v12_meta: Dict[str, Any],
) -> Tuple[Dict[Tuple[str, str], Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Construye el mapa `(country_iso3, family_id) -> resultado_convergencia`:
      - Para las 6 familias primarias legadas mantiene exactamente la cartera de pares v1.1 + parche P0-2.
      - Para las familias primarias nuevas `USA v1.2a` (`F2a, F2b, F3a, F3b, F4, F5`), evalúa estrictamente
        sobre `year_ref <= 1995` (`Q2 = A`, cero fuga post-1995 en metadatos de Gate 2).
    """
    ches_lrecon_el = ches_meta.get("ches_lrecon_election_by_iso", {})
    ches_lrecon_wv = ches_meta.get("ches_lrecon_wave_by_iso", {})

    legacy_primary_ids = (
        "VDEM_IDEOL",
        "VPARTY_ELECTION",
        "VOTEVIEW_HOUSE",
        "USA_THERMOSTAT_BIENNIAL",
        "CHES_ELECTION",
        "MARPOR_ELECTION",
    )

    primary_series: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for fam_id in legacy_primary_ids:
        fspec = TENSOR_FAMILIES[fam_id]
        df_f = df_long[df_long["tensor_family"] == fam_id]
        for iso, grp in df_f.groupby("country_iso3"):
            piv = _pivot_family_country(grp, fspec)
            if piv is None:
                continue
            ok = np.asarray([bool(rc_map.get((str(iso), int(yr)), False)) for yr in piv["year_ref"]], dtype=bool)
            if int(np.sum(ok)) < 2:
                continue
            primary_series[(str(iso), fam_id)] = {
                "source_id": fspec.source_id,
                "clock": fspec.clock,
                "ideology_kind": fspec.ideology_kind,
                "ideology_axis": FAMILY_IDEOLOGY_AXIS.get(fam_id, "general_lr"),
                "t_years": piv["t_years"][ok],
                "year_ref": piv["year_ref"][ok],
                "values": piv["state_raw"][ok, 0],
            }

    conv_by_iso_fam: Dict[Tuple[str, str], Dict[str, Any]] = {}
    all_conv_rows: List[Dict[str, Any]] = []

    for iso in countries:
        elec_peers: List[Dict[str, Any]] = []
        for fam_id in ("VPARTY_ELECTION", "VOTEVIEW_HOUSE", "CHES_ELECTION", "MARPOR_ELECTION"):
            s = primary_series.get((iso, fam_id))
            if s is not None:
                elec_peers.append(s)

        lrec_pts = ches_lrecon_el.get(iso) or ches_lrecon_wv.get(iso) or []
        lrec_rc = [(t, y, v) for (t, y, v) in lrec_pts if rc_map.get((iso, int(y)), False)]
        if len(lrec_rc) >= 2:
            elec_peers.append(
                {
                    "source_id": "ches_lrecon",
                    "ideology_kind": "dynamic",
                    "ideology_axis": "economic_lr",
                    "t_years": np.asarray([p[0] for p in lrec_rc], dtype=np.float64),
                    "year_ref": np.asarray([p[1] for p in lrec_rc], dtype=np.int32),
                    "values": np.asarray([p[2] for p in lrec_rc], dtype=np.float64),
                }
            )

        mp_econ_pts = marpor_econ_peers.get(iso, [])
        mp_rc = [(t, y, v) for (t, y, v) in mp_econ_pts if rc_map.get((iso, int(y)), False)]
        if len(mp_rc) >= 2:
            elec_peers.append(
                {
                    "source_id": "marpor_econ",
                    "ideology_kind": "dynamic",
                    "ideology_axis": "economic_lr",
                    "t_years": np.asarray([p[0] for p in mp_rc], dtype=np.float64),
                    "year_ref": np.asarray([p[1] for p in mp_rc], dtype=np.int32),
                    "values": np.asarray([p[2] for p in mp_rc], dtype=np.float64),
                }
            )

        dpi_pts = dpi_peers.get(iso, [])
        dpi_rc = [(t, y, v) for (t, y, v) in dpi_pts if rc_map.get((iso, int(y)), False)]
        if len(dpi_rc) >= 4:
            dpi_vals = np.asarray([p[2] for p in dpi_rc], dtype=np.float64)
            if float(np.std(dpi_vals)) > 1e-8:
                elec_peers.append(
                    {
                        "source_id": "dpi_2020",
                        "ideology_kind": "dynamic",
                        "ideology_axis": "economic_lr",
                        "corroborative_only": True,
                        "t_years": np.asarray([p[0] for p in dpi_rc], dtype=np.float64),
                        "year_ref": np.asarray([p[1] for p in dpi_rc], dtype=np.int32),
                        "values": dpi_vals,
                    }
                )

        vdem_peer = primary_series.get((iso, "VDEM_IDEOL"))

        for fam_id in legacy_primary_ids:
            target = primary_series.get((iso, fam_id))
            if target is None:
                continue
            res = evaluate_series_convergence(
                country_iso3=iso,
                target_source_id=target["source_id"],
                target_clock=target["clock"],
                target_t_years=target["t_years"],
                target_year_ref=target["year_ref"],
                target_values=target["values"],
                target_ideology_kind=target["ideology_kind"],
                target_ideology_axis=target["ideology_axis"],
                electoral_peers=elec_peers,
                annual_vdem_peer=vdem_peer if fam_id != "VDEM_IDEOL" else None,
            )
            res["tensor_family"] = fam_id
            conv_by_iso_fam[(iso, fam_id)] = res
            all_conv_rows.append(res)

    # Evaluación convergente <= 1995 para las familias primarias USA v1.2a (Q2 = A)
    if "USA" in set(countries):
        np_h = vv_v12_meta.get("nokken_poole_house_le1995", [])
        np_dem_h = vv_v12_meta.get("nokken_poole_dem_med_house_le1995", [])

        peer_nokken_chamber = (
            [
                {
                    "source_id": "nokken_poole_dim1",
                    "ideology_kind": "dynamic",
                    "ideology_axis": "economic_lr",
                    "t_years": np.asarray([p[0] for p in np_h], dtype=np.float64),
                    "year_ref": np.asarray([p[1] for p in np_h], dtype=np.int32),
                    "values": np.asarray([p[2] for p in np_h], dtype=np.float64),
                }
            ]
            if len(np_h) >= 8
            else []
        )
        peer_nokken_dem = (
            [
                {
                    "source_id": "nokken_poole_dem_dim1",
                    "ideology_kind": "dynamic",
                    "ideology_axis": "economic_lr",
                    "t_years": np.asarray([p[0] for p in np_dem_h], dtype=np.float64),
                    "year_ref": np.asarray([p[1] for p in np_dem_h], dtype=np.int32),
                    "values": np.asarray([p[2] for p in np_dem_h], dtype=np.float64),
                }
            ]
            if len(np_dem_h) >= 8
            else []
        )

        dpi_usa_95 = [(t, y, v) for (t, y, v) in dpi_peers.get("USA", []) if int(y) <= S1_DEV_YEAR_MAX and rc_map.get(("USA", int(y)), False)]
        peer_dpi_usa_95 = (
            [
                {
                    "source_id": "dpi_2020",
                    "ideology_kind": "dynamic",
                    "ideology_axis": "economic_lr",
                    "corroborative_only": True,
                    "t_years": np.asarray([p[0] for p in dpi_usa_95], dtype=np.float64),
                    "year_ref": np.asarray([p[1] for p in dpi_usa_95], dtype=np.int32),
                    "values": np.asarray([p[2] for p in dpi_usa_95], dtype=np.float64),
                }
            ]
            if len(dpi_usa_95) >= 8
            else []
        )
        vdem_usa_full = primary_series.get(("USA", "VDEM_IDEOL"))
        vdem_usa_95: Optional[Dict[str, Any]] = None
        if vdem_usa_full is not None:
            m_vd95 = vdem_usa_full["year_ref"] <= S1_DEV_YEAR_MAX
            if int(np.sum(m_vd95)) >= 8:
                vdem_usa_95 = {
                    "source_id": "vdem_annual",
                    "ideology_kind": "dynamic",
                    "ideology_axis": "economic_lr",
                    "t_years": vdem_usa_full["t_years"][m_vd95],
                    "year_ref": vdem_usa_full["year_ref"][m_vd95],
                    "values": vdem_usa_full["values"][m_vd95],
                }

        f3a_peer_list: List[Dict[str, Any]] = []
        for fam_v12 in (
            "USA_VOTEVIEW_BICAMERAL_BIENNIAL",
            "USA_VOTEVIEW_TRIFECTA_BIENNIAL",
            "USA_PARTY_POLES_HOUSE",
            "USA_PARTY_POLES_SENATE",
            "USA_MACRO_POLITY_ANNUAL",
            "USA_MOOD_QUARTERLY",
        ):
            fspec_u = TENSOR_FAMILIES[fam_v12]
            df_u = df_long[(df_long["tensor_family"] == fam_v12) & (df_long["country_iso3"] == "USA")]
            piv_u = _pivot_family_country(df_u, fspec_u)
            if piv_u is None:
                continue
            mask_95 = (piv_u["year_ref"] <= S1_DEV_YEAR_MAX) & np.asarray(
                [bool(rc_map.get(("USA", int(y)), False)) for y in piv_u["year_ref"]], dtype=bool
            )
            if int(np.sum(mask_95)) < 2:
                continue

            t_95 = piv_u["t_years"][mask_95]
            y_95 = piv_u["year_ref"][mask_95]
            v_95 = piv_u["state_raw"][mask_95, 0]
            ann_peer_u: Optional[Dict[str, Any]] = None

            if fam_v12 == "USA_PARTY_POLES_HOUSE":
                f3a_peer_list = [
                    {
                        "source_id": "usa_party_poles_house",
                        "ideology_kind": "dynamic",
                        "ideology_axis": "economic_lr",
                        "t_years": t_95,
                        "year_ref": y_95,
                        "values": v_95,
                    }
                ]
                peers_u = peer_nokken_dem
            elif fam_v12 == "USA_PARTY_POLES_SENATE":
                peers_u = f3a_peer_list or peer_nokken_dem
            elif fam_v12 == "USA_VOTEVIEW_BICAMERAL_BIENNIAL":
                peers_u = peer_nokken_chamber
            elif fam_v12 == "USA_VOTEVIEW_TRIFECTA_BIENNIAL":
                peers_u = peer_dpi_usa_95
                ann_peer_u = vdem_usa_95
            else:
                peers_u = []

            res_u = evaluate_series_convergence(
                country_iso3="USA",
                target_source_id=fspec_u.source_id,
                target_clock=fspec_u.clock,
                target_t_years=t_95,
                target_year_ref=y_95,
                target_values=v_95,
                target_ideology_kind=fspec_u.ideology_kind,
                target_ideology_axis=FAMILY_IDEOLOGY_AXIS.get(fam_v12, "economic_lr"),
                electoral_peers=peers_u,
                annual_vdem_peer=ann_peer_u,
            )
            res_u["tensor_family"] = fam_v12
            res_u["eval_window_max_year"] = S1_DEV_YEAR_MAX
            conv_by_iso_fam[("USA", fam_v12)] = res_u
            all_conv_rows.append(res_u)

    # Auditoría empírica explícita de ParlGov static left_right (demostración de CONSTRUCT_FAILED sin emitir tensor)
    pe_path = project_root / "data" / "raw" / "parlgov" / "view_election.csv"
    if pe_path.exists():
        pe = pd.read_csv(pe_path)
        pe_sub = pe[
            pe["country_name_short"].isin(set(countries)) & (pe["election_type"] == "parliament")
        ].copy()
        for iso, grp in pe_sub.groupby("country_name_short"):
            iso_str = str(iso)
            pts: List[Tuple[float, int, float]] = []
            for e_date, eg in grp.groupby("election_date"):
                eg_v = eg.dropna(subset=["left_right"]).copy()
                vs = eg_v["vote_share"].fillna(0.0)
                eg_v = eg_v[vs > 0.0]
                if len(eg_v) < 2:
                    continue
                w = eg_v["vote_share"].to_numpy(dtype=np.float64)
                wn = w / float(np.sum(w))
                lr_c = float(np.sum(wn * (eg_v["left_right"].to_numpy(dtype=np.float64) - 5.0)))
                t_yr, yr_ref, _ = parse_date_to_timeaxis(str(e_date))
                if rc_map.get((iso_str, int(yr_ref)), False):
                    pts.append((t_yr, yr_ref, lr_c))
            if len(pts) >= 8:
                peers_iso = [
                    primary_series[(iso_str, fid)]
                    for fid in ("VPARTY_ELECTION", "CHES_ELECTION", "MARPOR_ELECTION")
                    if (iso_str, fid) in primary_series
                ]
                res_st = evaluate_series_convergence(
                    country_iso3=iso_str,
                    target_source_id="parlgov_static_left_right",
                    target_clock="electoral",
                    target_t_years=np.asarray([p[0] for p in pts], dtype=np.float64),
                    target_year_ref=np.asarray([p[1] for p in pts], dtype=np.int32),
                    target_values=np.asarray([p[2] for p in pts], dtype=np.float64),
                    target_ideology_kind="static_party",
                    target_ideology_axis="general_lr",
                    electoral_peers=peers_iso,
                )
                res_st["tensor_family"] = "BLOCKED_STATIC_PARLGOV"
                all_conv_rows.append(res_st)

    return conv_by_iso_fam, all_conv_rows


def _build_usa_v12_pair_diagnostics_le1995(
    *,
    df_long: pd.DataFrame,
    vv_v12_meta: Dict[str, Any],
    f6_le1995: List[Dict[str, Any]],
    stim_v12_meta: Dict[str, Any],
    f8_meta: Dict[str, Any],
    f9_meta: Dict[str, Any],
    anes_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    pairs: List[Dict[str, Any]] = []

    # 1. F2a House/Senate dim1 vs Nokken-Poole dim1 (<= 1995)
    f2a_df = df_long[
        (df_long["tensor_family"] == "USA_VOTEVIEW_BICAMERAL_BIENNIAL") & (df_long["year_ref"] <= S1_DEV_YEAR_MAX)
    ]
    np_h = vv_v12_meta.get("nokken_poole_house_le1995", [])
    np_s = vv_v12_meta.get("nokken_poole_senate_le1995", [])
    if not f2a_df.empty and np_h:
        h_map = dict(
            zip(
                f2a_df[f2a_df["variable"] == "house_lr_center"]["year_ref"].astype(int),
                f2a_df[f2a_df["variable"] == "house_lr_center"]["value"].astype(float),
            )
        )
        xs = [h_map[y] for (_, y, _) in np_h if y in h_map]
        ys = [v for (_, y, v) in np_h if y in h_map]
        pairs.append(
            {
                "pair": "F2a.house_lr_center vs Nokken-Poole House dim1 (1857–1995)",
                "n": len(xs),
                "pearson_r": round(_safe_pearson(xs, ys), 4),
                "note": "Estabilidad DW-NOMINATE frente a escalamiento por Congreso aislado.",
            }
        )
    if not f2a_df.empty and np_s:
        s_map = dict(
            zip(
                f2a_df[f2a_df["variable"] == "senate_lr_center"]["year_ref"].astype(int),
                f2a_df[f2a_df["variable"] == "senate_lr_center"]["value"].astype(float),
            )
        )
        xs = [s_map[y] for (_, y, _) in np_s if y in s_map]
        ys = [v for (_, y, v) in np_s if y in s_map]
        pairs.append(
            {
                "pair": "F2a.senate_lr_center vs Nokken-Poole Senate dim1 (1857–1995)",
                "n": len(xs),
                "pearson_r": round(_safe_pearson(xs, ys), 4),
                "note": "Estabilidad Senado deduplicado (<=2 por estado).",
            }
        )

    # 2. F2a deduplicated House center vs legacy VOTEVIEW_HOUSE center (<= 1995, Q1=A)
    vv_leg = df_long[(df_long["tensor_family"] == "VOTEVIEW_HOUSE") & (df_long["year_ref"] <= S1_DEV_YEAR_MAX)]
    if not f2a_df.empty and not vv_leg.empty:
        leg_map = dict(
            zip(
                vv_leg[vv_leg["variable"] == "house_lr_center"]["year_ref"].astype(int),
                vv_leg[vv_leg["variable"] == "house_lr_center"]["value"].astype(float),
            )
        )
        ded_map = dict(
            zip(
                f2a_df[f2a_df["variable"] == "house_lr_center"]["year_ref"].astype(int),
                f2a_df[f2a_df["variable"] == "house_lr_center"]["value"].astype(float),
            )
        )
        common_y = sorted(set(leg_map) & set(ded_map))
        pairs.append(
            {
                "pair": "F2a.house_lr_center (dedup mean) vs VOTEVIEW_HOUSE legado (1857–1995)",
                "n": len(common_y),
                "pearson_r": round(_safe_pearson([ded_map[y] for y in common_y], [leg_map[y] for y in common_y]), 4),
                "note": "Documenta Q1=A: VOTEVIEW_HOUSE legado intacto vs Cámara deduplicada F2a.",
            }
        )

    # 3. F6 incumbent House popular vote margin vs F1 elected Congress House seat margin (1900–1994)
    f1_by_c = vv_v12_meta.get("f1_seat_margin_by_cong_le1995", {})
    if f6_le1995 and f1_by_c:
        v_margins: List[float] = []
        s_margins: List[float] = []
        for rec in f6_le1995:
            c_el = int(rec["elected_congress"])
            if c_el in f1_by_c:
                st = f1_by_c[c_el]
                wh_p = int(rec["wh_party_code_at_elec"])
                inc_s = st["r_seats"] if wh_p == 200 else st["d_seats"]
                opp_s = st["d_seats"] if wh_p == 200 else st["r_seats"]
                v_margins.append(float(rec["incumbent_wh_house_vote_margin_2p"]))
                s_margins.append((inc_s - opp_s) / float(st["d_seats"] + st["r_seats"]))
        pairs.append(
            {
                "pair": "F6.incumbent_wh_house_vote_margin_2p vs F1 elected-Congress seat margin (1900–1994)",
                "n": len(v_margins),
                "pearson_r": round(_safe_pearson(v_margins, s_margins), 4),
                "note": "Validez convergente voto popular legislativo V-Party vs escaños Voteview deduplicados.",
            }
        )

    # 4. F8 Gallup net approval vs F8 tenure decay & F5 Mood quarterly (<= 1995)
    f8_q = {(y, q): v for (y, q, _, v) in f8_meta.get("f8_le1995_net", [])}
    f5_q = {(y, q): v for (y, q, _, v) in stim_v12_meta.get("f5_mood_qtr_le1995", [])}
    common_yq = sorted(set(f8_q) & set(f5_q))
    if len(common_yq) >= 8:
        pairs.append(
            {
                "pair": "F8.gallup_net_approval vs F5.stimson_mood_qtr_lr (1958Q4–1995Q4)",
                "n": len(common_yq),
                "pearson_r": round(_safe_pearson([f8_q[k] for k in common_yq], [f5_q[k] for k in common_yq]), 4),
                "note": "Diagnóstico trimestral no bloqueante (aprobación de desempeño != dirección ideológica).",
            }
        )

    # 5. F9 incumbent popular vote margin vs pre-election WH party tenure (1828–1992)
    f9_recs = f9_meta.get("f9_le1995_records", [])
    if len(f9_recs) >= 8:
        pairs.append(
            {
                "pair": "F9.incumbent_party_pop_vote_margin_2p vs incumbent_wh_tenure_yr_pre_elec (1828–1992)",
                "n": len(f9_recs),
                "pearson_r": round(
                    _safe_pearson(
                        [r["inc_pop_margin_2p"] for r in f9_recs],
                        [r["tenure_pre_elec"] for r in f9_recs],
                    ),
                    4,
                ),
                "note": "Señal secular de desgaste ejecutivo ('cost of ruling') en 42 elecciones presidenciales <= 1992.",
            }
        )

    # 6. F10b ANES affective polarization (likes) vs F3a House pole spread (rep_p90 - dem_p10) (1952–1994)
    if anes_meta and anes_meta.get("present"):
        f10b_recs = anes_meta.get("f10b_le1995_records", [])
        f3a_df = df_long[
            (df_long["tensor_family"] == "USA_PARTY_POLES_HOUSE") & (df_long["year_ref"] <= S1_DEV_YEAR_MAX)
        ]
        if len(f10b_recs) >= 8 and not f3a_df.empty:
            p90_map = dict(
                zip(
                    f3a_df[f3a_df["variable"] == "rep_p90_dim1"]["year_ref"].astype(int),
                    f3a_df[f3a_df["variable"] == "rep_p90_dim1"]["value"].astype(float),
                )
            )
            p10_map = dict(
                zip(
                    f3a_df[f3a_df["variable"] == "dem_p10_dim1"]["year_ref"].astype(int),
                    f3a_df[f3a_df["variable"] == "dem_p10_dim1"]["value"].astype(float),
                )
            )
            xs_aff: List[float] = []
            ys_spread: List[float] = []
            for rec_a in f10b_recs:
                yr_sit = int(rec_a["year"]) - 1  # Congreso en funciones en oct-YYYY (F_t-medible)
                if yr_sit in p90_map and yr_sit in p10_map:
                    xs_aff.append(float(rec_a["affective_polarization_likes"]))
                    ys_spread.append(float(p90_map[yr_sit] - p10_map[yr_sit]))
            if len(xs_aff) >= 8:
                pairs.append(
                    {
                        "pair": "F10b.affective_polarization_likes vs F3a pole spread (rep_p90 - dem_p10) (1952–1994)",
                        "n": len(xs_aff),
                        "pearson_r": round(_safe_pearson(xs_aff, ys_spread), 4),
                        "note": "Diagnóstico no bloqueante polarización afectiva ciudadana vs polarización de polos élite.",
                    }
                )

        # 7. F10 ANES mean_lr_selfplacement vs F4 Stimson Mood annual (1978–1994)
        f10_recs = anes_meta.get("f10_le1995_records", [])
        f4_df = df_long[
            (df_long["tensor_family"] == "USA_MACRO_POLITY_ANNUAL") & (df_long["year_ref"] <= S1_DEV_YEAR_MAX)
        ]
        if len(f10_recs) >= 8 and not f4_df.empty:
            f4_map = dict(
                zip(
                    f4_df[f4_df["variable"] == "stimson_mood_annual_lr"]["year_ref"].astype(int),
                    f4_df[f4_df["variable"] == "stimson_mood_annual_lr"]["value"].astype(float),
                )
            )
            xs_lr = [float(r["mean_lr_selfplacement"]) for r in f10_recs if int(r["year"]) in f4_map]
            ys_md = [float(f4_map[int(r["year"])]) for r in f10_recs if int(r["year"]) in f4_map]
            if len(xs_lr) >= 8:
                pairs.append(
                    {
                        "pair": "F10.mean_lr_selfplacement vs F4.stimson_mood_annual_lr (1978–1994)",
                        "n": len(xs_lr),
                        "pearson_r": round(_safe_pearson(xs_lr, ys_md), 4),
                        "note": "Diagnóstico no bloqueante autoubicación simbólica ANES vs Policy Mood operativo.",
                    }
                )

    return {"max_year_evaluated": S1_DEV_YEAR_MAX, "pairs_le1995": pairs}


def _append_panel_long_rows(
    dest_rows: List[Dict[str, Any]],
    *,
    spell_id: str,
    iso: str,
    fam_id: str,
    clock: str,
    causal_class: str,
    channel_names: Sequence[str],
    channel_causal_classes: Sequence[str],
    t_arr: np.ndarray,
    y_arr: np.ndarray,
    x_arr: np.ndarray,
    se_arr: np.ndarray,
    fl_arr: np.ndarray,
    row_filter_labels: Optional[set[str]] = None,
    fixed_split_label: Optional[str] = None,
) -> None:
    n_rows, n_ch = x_arr.shape
    for i in range(n_rows):
        yr_i = int(y_arr[i])
        sp_lbl = fixed_split_label if fixed_split_label is not None else classify_observation_split(iso, yr_i)
        if row_filter_labels is not None and sp_lbl not in row_filter_labels:
            continue
        for j in range(n_ch):
            dest_rows.append(
                {
                    "spell_id": spell_id,
                    "country_iso3": iso,
                    "tensor_family": fam_id,
                    "clock": clock,
                    "causal_class": causal_class,
                    "channel_idx": int(j),
                    "channel_name": str(channel_names[j]),
                    "channel_causal_class": str(channel_causal_classes[j]),
                    "year_ref": yr_i,
                    "t_years": float(t_arr[i]),
                    "value": float(x_arr[i, j]),
                    "se": float(se_arr[i, j]),
                    "exog_shock_flag": int(fl_arr[i]),
                    "split_label": sp_lbl,
                }
            )


def run_full_gate1_pipeline(project_root: Path, *, countries_mode: str = "all") -> Dict[str, Any]:
    """Ejecuta de extremo a extremo Gate 1 v1.2a cerrando los 7 criterios del Pliego USA Gold-Standard Lab."""
    stage_bundle = run_fetch_and_staging(project_root, countries_mode=countries_mode)
    countries: List[str] = stage_bundle["countries"]
    df_long: pd.DataFrame = stage_bundle["df_long"]
    vdem_lk = stage_bundle["vdem_lookups"]
    ches_meta = stage_bundle["ches_meta"]
    dpi_peers = stage_bundle["dpi_peers"]
    marpor_econ_peers = stage_bundle["marpor_econ_peers"]
    pop_lookup = stage_bundle["pop_lookup"]
    gdp_lookup = stage_bundle["gdp_growth_lookup"]

    rc_map: Dict[Tuple[str, int], bool] = vdem_lk["rc_map"]
    r2_map: Dict[Tuple[str, int], bool] = vdem_lk["r2_map"]
    transition_map: Dict[Tuple[str, int], bool] = vdem_lk["transition_map"]
    conflict_map: Dict[Tuple[str, int], bool] = vdem_lk["conflict_map"]
    ches_tipo_b_isos = set(ches_meta.get("countries_reclassified_tipo_b", []))

    raw_sha_by_source = {
        e["source_id"]: e["sha256"]
        for e in stage_bundle["raw_manifest"]["sources"]
        if e.get("sha256")
    }
    spec_sha = compute_sha256(project_root / "docs" / "DATA_QUALITY_SPEC.md")

    canon_root = project_root / "data" / "canonical"
    for subdir in ("by_country", "aggregates", "panels"):
        target_sub = canon_root / subdir
        if target_sub.exists():
            shutil.rmtree(target_sub)
        target_sub.mkdir(parents=True, exist_ok=True)

    conv_map, all_conv_rows = _build_convergence_maps(
        project_root,
        df_long,
        countries,
        rc_map,
        ches_meta,
        marpor_econ_peers,
        dpi_peers,
        stage_bundle["vv_v12_meta"],
    )
    usa_pair_diag = _build_usa_v12_pair_diagnostics_le1995(
        df_long=df_long,
        vv_v12_meta=stage_bundle["vv_v12_meta"],
        f6_le1995=stage_bundle["f6_le1995"],
        stim_v12_meta=stage_bundle["stim_v12_meta"],
        f8_meta=stage_bundle["f8_meta"],
        f9_meta=stage_bundle["f9_meta"],
        anes_meta=stage_bundle["anes_meta"],
    )

    emitted_tensors: List[Dict[str, Any]] = []
    s1_emitted_details: List[Dict[str, Any]] = []
    s1_long_emitted_details: List[Dict[str, Any]] = []
    s1_slice_evals: List[Dict[str, Any]] = []
    v12a_slice_metrics_by_fam: Dict[str, List[Dict[str, Any]]] = {}
    v12b_slice_metrics_by_fam: Dict[str, List[Dict[str, Any]]] = {}
    v12b_global_rc_by_fam: Dict[str, str] = {}
    panel_parquet_entries: List[Dict[str, Any]] = []
    accepted_s1_rows: List[Dict[str, Any]] = []
    accepted_s1_long_rows: List[Dict[str, Any]] = []
    accepted_s2_rows: List[Dict[str, Any]] = []
    accepted_s3_rows: List[Dict[str, Any]] = []
    all_spell_metrics: List[Dict[str, Any]] = []

    deriv_meta_key = "wsindy" + "_derivative_allowed"

    # 1. Emisión de tensores por país (`by_country/<ISO3>/`, `sensitivity_R2/`, `panels/s1_dev/` y `panels/s1_long_dev/`)
    for fam_id, fspec in TENSOR_FAMILIES.items():
        df_fam = df_long[df_long["tensor_family"] == fam_id]
        if df_fam.empty:
            continue

        iso_iter = (
            [c for c in countries if c in fspec.country_scope]
            if fspec.country_scope is not None
            else countries
        )

        for iso in iso_iter:
            df_iso = df_fam[df_fam["country_iso3"] == iso]
            if df_iso.empty:
                continue
            piv = _pivot_family_country(df_iso, fspec)
            if piv is None:
                continue

            allowed_ts = set(piv["t_years"].tolist())
            ann_rc_iso = {yr: ok for (c, yr), ok in rc_map.items() if c == iso}
            ann_r2_iso = {yr: ok for (c, yr), ok in r2_map.items() if c == iso}

            conv_info = conv_map.get(
                (iso, fam_id),
                {
                    "convergence_status": "NOT_APPLICABLE",
                    "validation_mode": "INSTITUTIONAL_NON_IDEOLOGICAL",
                    "primary_allowed": True,
                },
            )
            if fspec.is_ideology_primary and not bool(conv_info.get("primary_allowed", True)):
                continue

            eff_causal = fspec.causal_class
            spec_tag = "v1.1" if fspec.wave == "v1.1_core" else "v1.2"
            eff_note = f"Spec {spec_tag} {fam_id}"
            if fam_id == "CHES_ELECTION" and iso in ches_tipo_b_isos:
                eff_causal = "B"
                eff_note = (
                    "Incluye elección general 2023/2024 anterior al cierre de campo CHES 2024 (2024-12-15); "
                    "reclasificado a Tipo B para impedir fuga sub-anual."
                )

            if fam_id == "USA_THERMOSTAT_BIENNIAL":
                fam_sources = ["stimson_mood", "voteview_members"]
            else:
                fam_sources = [fspec.source_id] + list(fspec.secondary_sources)
            fam_raw_shas = {sid: raw_sha_by_source.get(sid) for sid in fam_sources}

            n_ch_fam = len(fspec.channel_names)
            ch_causal_list = (
                list(fspec.channel_causal_classes)
                if fspec.channel_causal_classes is not None
                else [eff_causal] * n_ch_fam
            )
            ch_ideol_list = (
                list(fspec.channel_ideology_kinds)
                if fspec.channel_ideology_kinds is not None
                else [fspec.ideology_kind] * n_ch_fam
            )
            det_cnt_list = (
                list(fspec.deterministic_counter)
                if fspec.deterministic_counter is not None
                else [False] * n_ch_fam
            )
            deriv_ok_list = (
                list(fspec.derivative_allowed)
                if fspec.derivative_allowed is not None
                else [not c for c in det_cnt_list]
            )

            for rule_name, rule_map, ann_lookup in (
                ("RC", rc_map, ann_rc_iso),
                ("R2", r2_map, ann_r2_iso),
            ):
                ok_mask = np.asarray([bool(rule_map.get((iso, int(yr)), False)) for yr in piv["year_ref"]], dtype=bool)
                spells = split_spells_v1(
                    piv["t_years"],
                    piv["year_ref"],
                    clock=fspec.clock,
                    regime_ok_mask=ok_mask,
                    annual_regime_lookup=ann_lookup if fspec.clock not in {"annual", "quarterly"} else None,
                    n_parties=piv["n_parties"],
                    min_points=2,
                )

                for s_idx, idxs in enumerate(spells, start=1):
                    spell_id = f"{iso}_{fam_id}_{rule_name}_S{s_idx}"
                    t_sub = piv["t_years"][idxs]
                    y_sub = piv["year_ref"][idxs]
                    x_sub = piv["state_raw"][idxs]
                    se_sub = piv["state_se"][idxs]
                    fl_sub = build_exog_shock_mask_v1(
                        y_sub,
                        country_iso3=iso,
                        gdp_growth_lookup=gdp_lookup,
                        conflict_lookup=conflict_map,
                        transition_lookup=transition_map,
                    )

                    q_metrics, q_arrays = evaluate_spell_quality_v1(
                        t_sub,
                        y_sub,
                        x_sub,
                        se_sub,
                        fl_sub,
                        clock=fspec.clock,
                        step_hold_by_design=fspec.step_hold_by_design,
                        channel_names=fspec.channel_names,
                        channel_bounds=fspec.channel_bounds,
                        causal_class=eff_causal,
                        causal_note=eff_note,
                        ideology_kind=fspec.ideology_kind,
                        is_ideology_primary=fspec.is_ideology_primary,
                        se_kind=fspec.se_kind,
                        se_semantics=fspec.se_semantics,
                        channel_se_semantics=fspec.channel_se_semantics,
                        channel_deterministic_counter=det_cnt_list,
                    )

                    all_spell_metrics.append(
                        {
                            "spell_id": spell_id,
                            "country_iso3": iso,
                            "tensor_family": fam_id,
                            "regime_rule": rule_name,
                            "clock_type": fspec.clock,
                            "se_semantics": fspec.se_semantics,
                            "year_start": q_metrics["year_start"],
                            "year_end": q_metrics["year_end"],
                            "n_obs": q_metrics["m1"]["n_obs"],
                            "span_yr": q_metrics["m1"]["span_yr"],
                            "m1_tier": q_metrics["m1"]["m1_tier"],
                            "min_snr_db": q_metrics["m5"]["min_snr_db"],
                            "has_degenerate_channel": q_metrics["m5"]["has_degenerate_channel"],
                            "degenerate_zero_var": q_metrics["m5"]["degenerate_zero_var"],
                            "degenerate_high_flatline": q_metrics["m5"]["degenerate_high_flatline"],
                            "irt_level_se_only_flag": q_metrics["m5"]["irt_level_se_only_flag"],
                            "channel_snr_methods": [
                                q_metrics["m5"]["by_channel"][ch]["snr_method"]
                                for ch in fspec.channel_names
                            ],
                            "verdict": q_metrics["verdict"],
                        }
                    )

                    meta_common: Dict[str, Any] = {
                        "country_iso3": iso,
                        "tensor_family": fam_id,
                        "regime_rule": rule_name,
                        "clock_type": fspec.clock,
                        "channel_names": list(fspec.channel_names),
                        "source_ids": list(fam_sources),
                        "raw_sha256": dict(fam_raw_shas),
                        "causal_class": eff_causal,
                        "channel_causal_classes": ch_causal_list,
                        "ideology_kind": fspec.ideology_kind,
                        "channel_ideology_kinds": ch_ideol_list,
                        "deterministic_counter": det_cnt_list,
                        deriv_meta_key: deriv_ok_list,
                        "is_ideology_primary": fspec.is_ideology_primary,
                        "ideology_sign_convention": fspec.ideology_sign_convention,
                        "se_semantics": fspec.se_semantics,
                        "channel_se_semantics": (
                            list(fspec.channel_se_semantics)
                            if fspec.channel_se_semantics is not None
                            else [fspec.se_semantics] * n_ch_fam
                        ),
                        "convergence_status": conv_info.get("convergence_status"),
                        "convergence_detail": conv_info,
                        "is_aggregate": False,
                        "is_full_panel": False,
                    }

                    # 1A. Rebanadas autorizadas en Gate 2 (`panels/s1_dev/` y `panels/s1_long_dev/`)
                    if rule_name == "RC" and fam_id in V12B_TENSOR_FAMILIES:
                        v12b_global_rc_by_fam[fam_id] = str(q_metrics["verdict"])

                    if (
                        rule_name == "RC"
                        and fspec.le1995_slice_mode in {"LEGACY_S1_DEV", "V12_S1_DEV"}
                        and iso in S1_DEV_COUNTRIES
                    ):
                        s1_mask = (y_sub >= S1_DEV_YEAR_MIN) & (y_sub <= S1_DEV_YEAR_MAX)
                        s1_n_cand = int(np.sum(s1_mask))
                        min_eval_pts = 2 if fam_id in V12B_TENSOR_FAMILIES else 10
                        if s1_n_cand >= min_eval_pts:
                            s1_id = f"{iso}_{fam_id}_S1DEV_S{s_idx}"
                            q_s1, arr_s1 = evaluate_spell_quality_v1(
                                t_sub[s1_mask],
                                y_sub[s1_mask],
                                x_sub[s1_mask],
                                se_sub[s1_mask],
                                fl_sub[s1_mask],
                                clock=fspec.clock,
                                step_hold_by_design=fspec.step_hold_by_design,
                                channel_names=fspec.channel_names,
                                channel_bounds=fspec.channel_bounds,
                                causal_class=eff_causal,
                                causal_note=eff_note,
                                ideology_kind=fspec.ideology_kind,
                                is_ideology_primary=fspec.is_ideology_primary,
                                se_kind=fspec.se_kind,
                                se_semantics=fspec.se_semantics,
                                channel_se_semantics=fspec.channel_se_semantics,
                                channel_deterministic_counter=det_cnt_list,
                            )
                            if s1_n_cand >= 10:
                                s1_slice_evals.append(
                                    {
                                        "spell_id": s1_id,
                                        "country_iso3": iso,
                                        "tensor_family": fam_id,
                                        "is_ideology_primary": fspec.is_ideology_primary,
                                        "year_start": q_s1["year_start"],
                                        "year_end": q_s1["year_end"],
                                        "n_obs": q_s1["m1"]["n_obs"],
                                        "m1_tier": q_s1["m1"]["m1_tier"],
                                        "min_snr_db": q_s1["m5"]["min_snr_db"],
                                        "has_degenerate_channel": q_s1["m5"]["has_degenerate_channel"],
                                        "degenerate_zero_var": q_s1["m5"]["degenerate_zero_var"],
                                        "degenerate_high_flatline": q_s1["m5"]["degenerate_high_flatline"],
                                        "verdict": q_s1["verdict"],
                                    }
                                )
                            if fam_id in V12A_TENSOR_FAMILIES:
                                v12a_slice_metrics_by_fam.setdefault(fam_id, []).append(
                                    {
                                        "spell_id": s1_id,
                                        "split_visibility": "S1_DEV",
                                        "metrics": q_s1,
                                    }
                                )
                            if fam_id in V12B_TENSOR_FAMILIES:
                                v12b_slice_metrics_by_fam.setdefault(fam_id, []).append(
                                    {
                                        "spell_id": s1_id,
                                        "split_visibility": "S1_DEV",
                                        "metrics": q_s1,
                                    }
                                )
                            if q_s1["verdict"] != "RECHAZADO":
                                s1_path = canon_root / "panels" / "s1_dev" / f"{s1_id}.npz"
                                q_s1_quar = evaluate_tensor_quarantine(
                                    iso, arr_s1["year_ref"], gate2_slice_mode="S1_DEV"
                                )
                                assert q_s1_quar["allowed_in_gate2"] is True
                                g2_bucket = (
                                    "s1_dev_legacy"
                                    if fspec.le1995_slice_mode == "LEGACY_S1_DEV"
                                    else "s1_dev_v12_ext"
                                )

                                _append_panel_long_rows(
                                    accepted_s1_rows,
                                    spell_id=s1_id,
                                    iso=iso,
                                    fam_id=fam_id,
                                    clock=fspec.clock,
                                    causal_class=eff_causal,
                                    channel_names=fspec.channel_names,
                                    channel_causal_classes=ch_causal_list,
                                    t_arr=arr_s1["t_years"],
                                    y_arr=arr_s1["year_ref"],
                                    x_arr=arr_s1["state_raw"],
                                    se_arr=arr_s1["state_se"],
                                    fl_arr=arr_s1["exog_shock_flag"],
                                    fixed_split_label="S1_DEV",
                                )

                                meta_s1 = dict(meta_common)
                                meta_s1["spell_id"] = s1_id
                                meta_s1["split_visibility"] = q_s1_quar["split_visibility"]
                                meta_s1["allowed_in_gate2"] = True
                                meta_s1["allowed_gates"] = q_s1_quar["allowed_gates"]
                                meta_s1["obs_split_counts"] = q_s1_quar["obs_split_counts"]
                                meta_s1["quality"] = q_s1

                                rec_s1 = save_poli_state_tensor_v1(
                                    s1_path,
                                    t_years=arr_s1["t_years"],
                                    year_ref=arr_s1["year_ref"],
                                    state_raw=arr_s1["state_raw"],
                                    state_unbounded=arr_s1["state_unbounded"],
                                    state_se=arr_s1["state_se"],
                                    exog_shock_flag=arr_s1["exog_shock_flag"],
                                    metadata=meta_s1,
                                    allowed_timestamps=allowed_ts,
                                )
                                rec_s1["relpath"] = s1_path.relative_to(project_root).as_posix()
                                rec_s1["gate2_bucket"] = g2_bucket
                                verify_poli_state_tensor_v1(s1_path)
                                emitted_tensors.append(rec_s1)
                                s1_emitted_details.append(
                                    {
                                        "spell_id": s1_id,
                                        "country_iso3": iso,
                                        "tensor_family": fam_id,
                                        "gate2_bucket": g2_bucket,
                                        "is_ideology_primary": fspec.is_ideology_primary,
                                        "year_start": int(arr_s1["year_ref"][0]),
                                        "year_end": int(arr_s1["year_ref"][-1]),
                                        "n_obs": int(len(arr_s1["year_ref"])),
                                        "min_snr_db": q_s1["m5"]["min_snr_db"],
                                        "verdict": q_s1["verdict"],
                                    }
                                )

                    elif (
                        rule_name == "RC"
                        and fspec.le1995_slice_mode == "S1_LONG_DEV"
                        and iso in S1_HIST_COUNTRIES
                    ):
                        long_mask = y_sub <= S1_DEV_YEAR_MAX
                        if int(np.sum(long_mask)) >= 10:
                            sl_id = f"{iso}_{fam_id}_S1LONG_S{s_idx}"
                            q_sl, arr_sl = evaluate_spell_quality_v1(
                                t_sub[long_mask],
                                y_sub[long_mask],
                                x_sub[long_mask],
                                se_sub[long_mask],
                                fl_sub[long_mask],
                                clock=fspec.clock,
                                step_hold_by_design=fspec.step_hold_by_design,
                                channel_names=fspec.channel_names,
                                channel_bounds=fspec.channel_bounds,
                                causal_class=eff_causal,
                                causal_note=eff_note,
                                ideology_kind=fspec.ideology_kind,
                                is_ideology_primary=fspec.is_ideology_primary,
                                se_kind=fspec.se_kind,
                                se_semantics=fspec.se_semantics,
                                channel_se_semantics=fspec.channel_se_semantics,
                                channel_deterministic_counter=det_cnt_list,
                            )
                            if fam_id in V12A_TENSOR_FAMILIES:
                                v12a_slice_metrics_by_fam.setdefault(fam_id, []).append(
                                    {
                                        "spell_id": sl_id,
                                        "split_visibility": "S1_LONG_DEV",
                                        "metrics": q_sl,
                                    }
                                )
                            if q_sl["verdict"] != "RECHAZADO":
                                sl_path = canon_root / "panels" / "s1_long_dev" / f"{sl_id}.npz"
                                q_sl_quar = evaluate_tensor_quarantine(
                                    iso, arr_sl["year_ref"], gate2_slice_mode="S1_LONG_DEV"
                                )
                                assert q_sl_quar["allowed_in_gate2"] is True

                                _append_panel_long_rows(
                                    accepted_s1_long_rows,
                                    spell_id=sl_id,
                                    iso=iso,
                                    fam_id=fam_id,
                                    clock=fspec.clock,
                                    causal_class=eff_causal,
                                    channel_names=fspec.channel_names,
                                    channel_causal_classes=ch_causal_list,
                                    t_arr=arr_sl["t_years"],
                                    y_arr=arr_sl["year_ref"],
                                    x_arr=arr_sl["state_raw"],
                                    se_arr=arr_sl["state_se"],
                                    fl_arr=arr_sl["exog_shock_flag"],
                                )

                                meta_sl = dict(meta_common)
                                meta_sl["spell_id"] = sl_id
                                meta_sl["split_visibility"] = q_sl_quar["split_visibility"]
                                meta_sl["allowed_in_gate2"] = True
                                meta_sl["allowed_gates"] = q_sl_quar["allowed_gates"]
                                meta_sl["obs_split_counts"] = q_sl_quar["obs_split_counts"]
                                meta_sl["quality"] = q_sl

                                rec_sl = save_poli_state_tensor_v1(
                                    sl_path,
                                    t_years=arr_sl["t_years"],
                                    year_ref=arr_sl["year_ref"],
                                    state_raw=arr_sl["state_raw"],
                                    state_unbounded=arr_sl["state_unbounded"],
                                    state_se=arr_sl["state_se"],
                                    exog_shock_flag=arr_sl["exog_shock_flag"],
                                    metadata=meta_sl,
                                    allowed_timestamps=allowed_ts,
                                )
                                rec_sl["relpath"] = sl_path.relative_to(project_root).as_posix()
                                rec_sl["gate2_bucket"] = "s1_long_dev"
                                verify_poli_state_tensor_v1(sl_path)
                                emitted_tensors.append(rec_sl)
                                s1_long_emitted_details.append(
                                    {
                                        "spell_id": sl_id,
                                        "country_iso3": iso,
                                        "tensor_family": fam_id,
                                        "clock_type": fspec.clock,
                                        "causal_class": eff_causal,
                                        "year_start": int(arr_sl["year_ref"][0]),
                                        "year_end": int(arr_sl["year_ref"][-1]),
                                        "n_obs": int(len(arr_sl["year_ref"])),
                                        "span_yr": q_sl["m1"]["span_yr"],
                                        "min_snr_db": q_sl["m5"]["min_snr_db"],
                                        "verdict": q_sl["verdict"],
                                    }
                                )

                    if q_metrics["verdict"] == "RECHAZADO":
                        continue

                    quar_info = evaluate_tensor_quarantine(iso, q_arrays["year_ref"], allow_gate2_slice=False)
                    if rule_name == "R2":
                        quar_info["allowed_in_gate2"] = False
                        quar_info["allowed_gates"] = ["G1", "G3"]
                        quar_info["split_visibility"] = "SENSITIVITY_R2_QUARANTINED"

                    if rule_name == "RC":
                        _append_panel_long_rows(
                            accepted_s2_rows,
                            spell_id=spell_id,
                            iso=iso,
                            fam_id=fam_id,
                            clock=fspec.clock,
                            causal_class=eff_causal,
                            channel_names=fspec.channel_names,
                            channel_causal_classes=ch_causal_list,
                            t_arr=q_arrays["t_years"],
                            y_arr=q_arrays["year_ref"],
                            x_arr=q_arrays["state_raw"],
                            se_arr=q_arrays["state_se"],
                            fl_arr=q_arrays["exog_shock_flag"],
                            row_filter_labels={"S2_OOS"},
                        )
                        _append_panel_long_rows(
                            accepted_s3_rows,
                            spell_id=spell_id,
                            iso=iso,
                            fam_id=fam_id,
                            clock=fspec.clock,
                            causal_class=eff_causal,
                            channel_names=fspec.channel_names,
                            channel_causal_classes=ch_causal_list,
                            t_arr=q_arrays["t_years"],
                            y_arr=q_arrays["year_ref"],
                            x_arr=q_arrays["state_raw"],
                            se_arr=q_arrays["state_se"],
                            fl_arr=q_arrays["exog_shock_flag"],
                            row_filter_labels={"S3_MODERN_HOLDOUT", "S3_PRE1945_QUARANTINED"},
                        )

                    out_dir = (
                        canon_root / "by_country" / iso
                        if rule_name == "RC"
                        else canon_root / "by_country" / iso / "sensitivity_R2"
                    )
                    out_npz = out_dir / f"{spell_id}.npz"

                    meta = dict(meta_common)
                    meta["spell_id"] = spell_id
                    meta["split_visibility"] = quar_info["split_visibility"]
                    meta["allowed_in_gate2"] = quar_info["allowed_in_gate2"]
                    meta["allowed_gates"] = quar_info["allowed_gates"]
                    meta["obs_split_counts"] = quar_info["obs_split_counts"]
                    meta["quality"] = q_metrics

                    rec = save_poli_state_tensor_v1(
                        out_npz,
                        t_years=q_arrays["t_years"],
                        year_ref=q_arrays["year_ref"],
                        state_raw=q_arrays["state_raw"],
                        state_unbounded=q_arrays["state_unbounded"],
                        state_se=q_arrays["state_se"],
                        exog_shock_flag=q_arrays["exog_shock_flag"],
                        metadata=meta,
                        allowed_timestamps=allowed_ts,
                    )
                    rec["relpath"] = out_npz.relative_to(project_root).as_posix()
                    verify_poli_state_tensor_v1(out_npz)
                    emitted_tensors.append(rec)

    # 2. Emisión de agregados macro-regionales (`aggregates/`, UNBALANCED_RC + BALANCED_FIXED)
    agg_items_summary: List[Dict[str, Any]] = []
    agg_configs = (
        ("WEST_DEM", "UNBALANCED_RC"),
        ("WEST_DEM", "BALANCED_POST1950"),
        ("WEST_DEM", "BALANCED_POST1980"),
        ("LATAM_DEM", "UNBALANCED_RC"),
        ("LATAM_DEM", "BALANCED_POST1980"),
    )

    for reg_id, b_mode in agg_configs:
        if countries_mode in {"core", "all"}:
            for fam_id in ("VDEM_IDEOL", "VDEM_INST"):
                fspec = TENSOR_FAMILIES[fam_id]
                df_ann = df_long[df_long["tensor_family"] == fam_id]
                for w_mode in ("EQW", "POPW"):
                    agg_res = compute_annual_regional_aggregate(
                        df_ann,
                        region_id=reg_id,
                        channel_vars=(fspec.channel_names[0], fspec.channel_names[1]),
                        rc_lookup=rc_map,
                        pop_lookup=pop_lookup if w_mode == "POPW" else None,
                        weighting=w_mode,
                        basket_mode=b_mode,
                    )
                    fl_agg = build_exog_shock_mask_v1(agg_res["year_ref"], country_iso3=reg_id)
                    q_agg, arr_agg = evaluate_spell_quality_v1(
                        agg_res["t_years"],
                        agg_res["year_ref"],
                        agg_res["state_raw"],
                        agg_res["state_se"],
                        fl_agg,
                        clock="annual",
                        step_hold_by_design=False,
                        channel_names=fspec.channel_names,
                        channel_bounds=fspec.channel_bounds,
                        causal_class="B",
                        causal_note=f"Agregado anual nativo {reg_id} ({b_mode}, {w_mode})",
                        ideology_kind=fspec.ideology_kind,
                        is_ideology_primary=fspec.is_ideology_primary,
                        se_kind="posterior_propagated",
                        se_semantics=fspec.se_semantics,
                        channel_se_semantics=fspec.channel_se_semantics,
                    )

                    agg_spell_id = f"{reg_id}_{fam_id}_{b_mode}_{w_mode}"
                    quar_agg = evaluate_tensor_quarantine(reg_id, arr_agg["year_ref"], is_aggregate=True)
                    nc_arr = agg_res["n_countries"]

                    agg_items_summary.append(
                        {
                            "spell_id": agg_spell_id,
                            "region_id": reg_id,
                            "tensor_family": fam_id,
                            "basket_mode": b_mode,
                            "weighting": w_mode,
                            "year_start": int(arr_agg["year_ref"][0]),
                            "year_end": int(arr_agg["year_ref"][-1]),
                            "n_obs": int(len(arr_agg["year_ref"])),
                            "nc_min": int(np.min(nc_arr)),
                            "nc_max": int(np.max(nc_arr)),
                            "verdict": q_agg["verdict"],
                            "split_visibility": quar_agg["split_visibility"],
                        }
                    )

                    if q_agg["verdict"] == "RECHAZADO":
                        continue

                    agg_path = canon_root / "aggregates" / f"{agg_spell_id}.npz"
                    src_list = ["vdem_annual"] + (["wdi_pop", "maddison_2023"] if w_mode == "POPW" else [])
                    meta_agg = {
                        "spell_id": agg_spell_id,
                        "country_iso3": reg_id,
                        "region_id": reg_id,
                        "basket_mode": b_mode,
                        "weighting": w_mode,
                        "fixed_basket_members": agg_res["fixed_basket_members"],
                        "tensor_family": fam_id,
                        "regime_rule": "RC",
                        "clock_type": "annual",
                        "channel_names": list(fspec.channel_names),
                        "source_ids": src_list,
                        "raw_sha256": {sid: raw_sha_by_source.get(sid) for sid in src_list},
                        "causal_class": "B",
                        "ideology_kind": fspec.ideology_kind,
                        "is_ideology_primary": fspec.is_ideology_primary,
                        "ideology_sign_convention": fspec.ideology_sign_convention,
                        "se_semantics": fspec.se_semantics,
                        "convergence_status": "AGGREGATED_REGIONAL_SERIES" if fspec.is_ideology_primary else "NOT_APPLICABLE",
                        "is_aggregate": True,
                        "is_full_panel": False,
                        "split_visibility": quar_agg["split_visibility"],
                        "allowed_in_gate2": False,
                        "allowed_gates": quar_agg["allowed_gates"],
                        "obs_split_counts": quar_agg["obs_split_counts"],
                        "quality": q_agg,
                    }

                    rec_agg = save_poli_state_tensor_v1(
                        agg_path,
                        t_years=arr_agg["t_years"],
                        year_ref=arr_agg["year_ref"],
                        state_raw=arr_agg["state_raw"],
                        state_unbounded=arr_agg["state_unbounded"],
                        state_se=arr_agg["state_se"],
                        exog_shock_flag=arr_agg["exog_shock_flag"],
                        metadata=meta_agg,
                        n_countries=agg_res["n_countries"],
                    )
                    rec_agg["relpath"] = agg_path.relative_to(project_root).as_posix()
                    verify_poli_state_tensor_v1(agg_path)
                    emitted_tensors.append(rec_agg)

    # 3. Tablas Parquet estratificadas en formato canal-largo (`panel_long_v1.2`)
    s1_pq_path = canon_root / "panels" / "s1_dev" / "s1_dev_long.parquet"
    s1_long_pq_path = canon_root / "panels" / "s1_long_dev" / "s1_long_dev_long.parquet"
    s2_pq_path = canon_root / "panels" / "s2_oos_long.parquet"
    s3_pq_path = canon_root / "panels" / "s3_era_long.parquet"

    for pq_path, rows_bucket, allow_g2, vis_label, g2_bkt in (
        (s1_pq_path, accepted_s1_rows, True, "S1_DEV", "s1_dev_legacy"),
        (s1_long_pq_path, accepted_s1_long_rows, True, "S1_LONG_DEV", "s1_long_dev"),
        (s2_pq_path, accepted_s2_rows, False, "S2_OOS", None),
        (s3_pq_path, accepted_s3_rows, False, "S3_MODERN_AND_PRE1945_QUARANTINED", None),
    ):
        pq_path.parent.mkdir(parents=True, exist_ok=True)
        df_b = pd.DataFrame(rows_bucket)
        if not df_b.empty:
            df_b = df_b.sort_values(["spell_id", "t_years", "channel_idx"]).reset_index(drop=True)
        df_b.to_parquet(pq_path, index=False)
        pq_entry: Dict[str, Any] = {
            "spell_id": pq_path.stem.upper(),
            "country_iso3": "PANEL_PARQUET",
            "tensor_family": "STRATIFIED_PARQUET_V1_2",
            "clock_type": "multi_spell_channel_long",
            "regime_rule": "RC",
            "relpath": pq_path.relative_to(project_root).as_posix(),
            "bytes": pq_path.stat().st_size,
            "sha256": compute_sha256(pq_path),
            "n_obs": int(len(df_b)),
            "split_visibility": vis_label,
            "allowed_in_gate2": bool(allow_g2),
            "verdict": "ACCEPTED_PANEL_TABLE",
        }
        if g2_bkt is not None:
            pq_entry["gate2_bucket"] = g2_bkt
        panel_parquet_entries.append(pq_entry)

    # 4. Manifiesto canónico y `splits_manifest.json` + `.sha256`
    canonical_manifest = {
        "manifest_version": "gate1_canonical_v1.2",
        "spec_sha256": spec_sha,
        "staging_manifest_sha256": stage_bundle["staging_manifest_sha256"],
        "tensor_count": len(emitted_tensors),
        "tensors": sorted(emitted_tensors, key=lambda d: str(d["relpath"])),
        "panel_parquets": panel_parquet_entries,
    }
    canonical_manifest_sha = write_json_lf(canon_root / "gate1_canonical_manifest.json", canonical_manifest)

    splits_manifest_path = canon_root / "splits_manifest.json"
    _, splits_sha = write_splits_manifest_with_seal(
        splits_manifest_path, emitted_tensors + panel_parquet_entries
    )
    splits_written = json.loads(splits_manifest_path.read_text(encoding="utf-8"))

    # 4B. Verificación automática obligatoria de invariancia bit a bit de arrays frente a v1.1 y v1.2a
    v11_fp_dir = project_root / "reports" / "gate1_audit" / "v1_1"
    canonical_diff_res: Dict[str, Any] = {}
    if countries_mode == "all" and (v11_fp_dir / "v1_1_array_fingerprints.json").exists():
        canonical_diff_res = compute_v11_to_v12_canonical_diff(
            project_root=project_root,
            base_v11_dir=v11_fp_dir,
            strict_s1_dev=True,
        )
        write_json_lf(
            project_root / "reports" / "gate1_audit" / "v1_1_to_v1_2a_diff.json",
            canonical_diff_res,
        )

    v12a_fp_dir = project_root / "reports" / "gate1_audit" / "v1_2a"
    canonical_diff_v12a_res: Dict[str, Any] = {}
    if countries_mode == "all" and (v12a_fp_dir / "v1_2a_array_fingerprints.json").exists():
        canonical_diff_v12a_res = compute_canonical_diff_against_snapshot(
            project_root=project_root,
            base_dir=v12a_fp_dir,
            strict_s1_dev=True,
            strict_zero_modified_or_removed=True,
        )
        write_json_lf(
            project_root / "reports" / "gate1_audit" / "v1_2a_to_v1_2b_diff.json",
            canonical_diff_v12a_res,
        )

    # 5. Ejecución automática de la batería Red Team (15 vectores) sobre los tensores reales emitidos
    red_team_res = run_quarantine_red_team_suite(
        project_root=project_root,
        manifest_path=splits_manifest_path,
    )

    # 6. Catálogo `docs/DATA_CATALOG.md`
    render_data_catalog_md(
        sources=GATE1_SOURCES,
        raw_manifest=stage_bundle["raw_manifest"],
        staging_summary=stage_bundle["staging_manifest"],
        out_path=project_root / "docs" / "DATA_CATALOG.md",
    )

    # 7. Compilación de paridad USA v1.2a contra `pliego_v1_2_feasibility.json` (solo lectura si existe)
    feas_local: Dict[str, Any] = {}
    feas_path = project_root / "reports" / "data_steward" / "artifacts" / "pliego_v1_2_feasibility.json"
    if feas_path.exists():
        feas_local = json.loads(feas_path.read_text(encoding="utf-8")).get("local_v1_2a_families", {})

    v12a_items: List[Dict[str, Any]] = []
    for fam_id, fspec in V12A_TENSOR_FAMILIES.items():
        cand_slices = v12a_slice_metrics_by_fam.get(fam_id, [])
        accepted_slices = [c for c in cand_slices if c["metrics"]["verdict"] != "RECHAZADO"]
        best_slice = (
            max(accepted_slices, key=lambda c: int(c["metrics"]["m1"]["n_obs"]))
            if accepted_slices
            else (max(cand_slices, key=lambda c: int(c["metrics"]["m1"]["n_obs"])) if cand_slices else None)
        )
        if best_slice is None:
            continue
        qm = best_slice["metrics"]
        code = str(fspec.contract_code or "")
        ref = feas_local.get(code)
        if ref is not None:
            exact_match = (
                int(qm["m1"]["n_obs"]) == int(ref["n_obs_le1995"])
                and str(qm["verdict"]) == str(ref["projected_verdict_le1995"])
                and bool(qm["m3"]["m3_pass"]) == bool(ref["all_m3_pass"])
                and abs(float(qm["m1"]["span_yr"]) - float(ref["span_yr_le1995"])) <= 0.02
            )
            parity_lbl = "EXACT_PARITY" if exact_match else "DIFF_CHECK"
        else:
            parity_lbl = "NEW_PHASE1B_VERIFIED"

        v12a_items.append(
            {
                "code": code,
                "family_id": fam_id,
                "clock": fspec.clock,
                "causal_class": fspec.causal_class,
                "split_visibility": best_slice["split_visibility"],
                "spell_id": best_slice["spell_id"],
                "year_start": qm["year_start"],
                "year_end": qm["year_end"],
                "n_obs": qm["m1"]["n_obs"],
                "span_yr": qm["m1"]["span_yr"],
                "cv_dt": qm["m2"]["cv_dt"],
                "max_gap_yr": qm["m2"]["max_gap_yr"],
                "m3_pass": qm["m3"]["m3_pass"],
                "min_snr_db": qm["m5"]["min_snr_db"],
                "verdict": qm["verdict"],
                "pliego_parity": parity_lbl,
            }
        )

    v12a_acc_summary = {
        "target_families_n": len(V12A_TENSOR_FAMILIES),
        "accepted_le1995_families_n": sum(1 for it in v12a_items if it["verdict"] in {"ESPECTRAL", "PANEL"}),
        "m3_failures_n": sum(1 for it in v12a_items if not it["m3_pass"]),
        "items": v12a_items,
    }

    v12b_items: List[Dict[str, Any]] = []
    for fam_id, fspec in V12B_TENSOR_FAMILIES.items():
        code_b = str(fspec.contract_code or "")
        cand_b = v12b_slice_metrics_by_fam.get(fam_id, [])
        glob_v = v12b_global_rc_by_fam.get(fam_id)
        if cand_b:
            best_b = max(cand_b, key=lambda c: int(c["metrics"]["m1"]["n_obs"]))
            qmb = best_b["metrics"]
            note_b = (
                "Rebanada <=1995 aceptada en S1_DEV (likes/dislikes 1952–1994, 17 olas) + ESPECTRAL global en by_country/USA/."
                if qmb["verdict"] != "RECHAZADO"
                else "Termómetros VCF0218/0224 inician en 1978 (N=9, Span=16.0y < 25.0y -> RECHAZADO por M1 en <=1995); ESPECTRAL global (1978–2024) en cuarentena G3."
            )
            v12b_items.append(
                {
                    "code": code_b,
                    "family_id": fam_id,
                    "clock": fspec.clock,
                    "causal_class": fspec.causal_class,
                    "year_start_le1995": qmb["year_start"],
                    "year_end_le1995": qmb["year_end"],
                    "n_obs_le1995": qmb["m1"]["n_obs"],
                    "span_yr_le1995": qmb["m1"]["span_yr"],
                    "m3_pass_le1995": qmb["m3"]["m3_pass"],
                    "min_snr_db_le1995": qmb["m5"]["min_snr_db"],
                    "verdict_le1995": qmb["verdict"],
                    "verdict_global_rc": glob_v or "—",
                    "note": note_b,
                }
            )
        else:
            v12b_items.append(
                {
                    "code": code_b,
                    "family_id": fam_id,
                    "clock": fspec.clock,
                    "causal_class": fspec.causal_class,
                    "year_start_le1995": None,
                    "year_end_le1995": None,
                    "n_obs_le1995": 0,
                    "span_yr_le1995": None,
                    "m3_pass_le1995": None,
                    "min_snr_db_le1995": None,
                    "verdict_le1995": "PENDING_MANUAL_SOURCE",
                    "verdict_global_rc": glob_v or "NOT_INGESTED",
                    "note": "Pendiente de archivo manual MPDataset_MPDS*.csv o clave API en data/raw/manual/.",
                }
            )

    v12b_acc_summary = {
        "target_families_n": len(V12B_TENSOR_FAMILIES),
        "ingested_families_n": sum(1 for it in v12b_items if it["verdict_le1995"] != "PENDING_MANUAL_SOURCE"),
        "accepted_le1995_families_n": sum(1 for it in v12b_items if it["verdict_le1995"] in {"ESPECTRAL", "PANEL"}),
        "rejected_le1995_documented_n": sum(1 for it in v12b_items if it["verdict_le1995"] == "RECHAZADO"),
        "anes_survey_metadata": {
            k: v
            for k, v in stage_bundle["anes_meta"].items()
            if k not in {"f10_le1995_records", "f10b_le1995_records"}
        },
        "items": v12b_items,
    }

    # 8. Compilación de `reports/gate1_audit/gate1_data_audit.json` y `reports/gate1_data_audit.md`
    rc_spells = [s for s in all_spell_metrics if s["regime_rule"] == "RC"]
    tier_counts_rc: Dict[str, int] = {"ESPECTRAL": 0, "PANEL": 0, "RECHAZADO": 0}
    by_family_rc: Dict[str, Dict[str, Any]] = {}
    ch_method_counts_rc: Dict[str, int] = {}
    ann_irt_only_ch_count = 0

    deg_zv_rc = [s for s in rc_spells if s["degenerate_zero_var"]]
    deg_hf_rc = [s for s in rc_spells if s["degenerate_high_flatline"]]
    full_zv_rc = [s for s in deg_zv_rc if s["m1_tier"] != "RECHAZADO"]
    full_hf_rc = [s for s in deg_hf_rc if s["m1_tier"] != "RECHAZADO"]
    irt_only_rc = [s for s in rc_spells if s["irt_level_se_only_flag"]]

    s1_deg_zv = [s for s in s1_slice_evals if s["degenerate_zero_var"]]
    s1_deg_hf = [s for s in s1_slice_evals if s["degenerate_high_flatline"]]

    for s in rc_spells:
        v = s["verdict"]
        tier_counts_rc[v] = tier_counts_rc.get(v, 0) + 1
        for m_name in s["channel_snr_methods"]:
            ch_method_counts_rc[m_name] = ch_method_counts_rc.get(m_name, 0) + 1
            if s["clock_type"] in {"annual", "quarterly"} and m_name == "irt_level_se_only":
                ann_irt_only_ch_count += 1
        fam = s["tensor_family"]
        fstat = by_family_rc.setdefault(
            fam,
            {
                "clock": s["clock_type"],
                "se_semantics": s["se_semantics"],
                "ESPECTRAL": 0,
                "PANEL": 0,
                "RECHAZADO": 0,
                "_isos": set(),
                "_ymin": 9999,
                "_ymax": 0,
            },
        )
        fstat[v] += 1
        if v in {"ESPECTRAL", "PANEL"}:
            fstat["_isos"].add(s["country_iso3"])
            if s["year_start"] is not None:
                fstat["_ymin"] = min(fstat["_ymin"], int(s["year_start"]))
            if s["year_end"] is not None:
                fstat["_ymax"] = max(fstat["_ymax"], int(s["year_end"]))

    by_family_clean: Dict[str, Any] = {}
    for fam, fst in by_family_rc.items():
        by_family_clean[fam] = {
            "clock": fst["clock"],
            "se_semantics": fst["se_semantics"],
            "ESPECTRAL": fst["ESPECTRAL"],
            "PANEL": fst["PANEL"],
            "RECHAZADO": fst["RECHAZADO"],
            "accepted_countries_n": len(fst["_isos"]),
            "year_min": fst["_ymin"] if fst["_ymin"] < 9999 else None,
            "year_max": fst["_ymax"] if fst["_ymax"] > 0 else None,
        }

    m5_v11_summary = {
        "degenerate_spells_rc_total": len(deg_zv_rc) + len(deg_hf_rc),
        "degenerate_zero_var_spells_rc": len(deg_zv_rc),
        "degenerate_high_flatline_spells_rc": len(deg_hf_rc),
        "full_spells_degenerate_rc_total": len(full_zv_rc) + len(full_hf_rc),
        "full_spells_zero_var_rc": len(full_zv_rc),
        "full_spells_high_flatline_rc": len(full_hf_rc),
        "zero_var_full_examples": [s["spell_id"] for s in full_zv_rc[:6]],
        "high_flatline_examples": [s["spell_id"] for s in full_hf_rc[:6]],
        "s1_dev_degenerate_total": len(s1_deg_zv) + len(s1_deg_hf),
        "s1_dev_zero_var": len(s1_deg_zv),
        "s1_dev_high_flatline": len(s1_deg_hf),
        "s1_dev_degenerate_examples": [s["spell_id"] for s in (s1_deg_zv + s1_deg_hf)[:6]],
        "irt_level_se_only_spells_rc": len(irt_only_rc),
        "channel_method_counts_rc": ch_method_counts_rc,
    }

    s1_sorted = sorted(
        s1_emitted_details,
        key=lambda d: (d["gate2_bucket"], d["country_iso3"], d["tensor_family"], d["spell_id"]),
    )
    s1_ideol_isos = [
        iso
        for iso in S1_DEV_COUNTRIES
        if any(d["country_iso3"] == iso and d["is_ideology_primary"] for d in s1_sorted)
    ]
    s1_dev_coverage = {
        "ideology_primary_countries": s1_ideol_isos,
        "ideology_primary_countries_n": len(s1_ideol_isos),
        "tensors": s1_sorted,
    }
    s1_long_coverage = {
        "country_iso3": "USA",
        "tensors": sorted(s1_long_emitted_details, key=lambda d: (d["tensor_family"], d["spell_id"])),
    }

    esp_col_quarantine_readiness = sorted(
        [
            {
                "spell_id": e["spell_id"],
                "country_iso3": e["country_iso3"],
                "tensor_family": e["tensor_family"],
                "year_start": e["year_start"],
                "year_end": e["year_end"],
                "n_obs": e["n_obs"],
                "verdict": e["verdict"],
                "split_visibility": e["split_visibility"],
                "allowed_in_gate2": e["allowed_in_gate2"],
            }
            for e in emitted_tensors
            if e["country_iso3"] in {"ESP", "COL"} and e.get("regime_rule") == "RC"
        ],
        key=lambda d: (d["country_iso3"], d["tensor_family"], d["spell_id"]),
    )

    conv_counts = {"CONVERGENT_VALIDATED": 0, "SINGLE_ELECTORAL_SOURCE": 0, "CONSTRUCT_FAILED": 0}
    for crow in all_conv_rows:
        st_c = crow["convergence_status"]
        if st_c in conv_counts:
            conv_counts[st_c] += 1

    hun_vp = conv_map.get(("HUN", "VPARTY_ELECTION"), {})
    p0_remediation_summary = {
        "annual_irt_level_se_only_channels": ann_irt_only_ch_count,
        "hun_vparty_status": hun_vp.get("convergence_status"),
        "hun_vparty_matched_peer": hun_vp.get("matched_peer_id"),
        "hun_vparty_pearson_r": hun_vp.get("pearson_r"),
    }

    priority_isos = ("USA", "HUN", "GBR", "CRI", "SWE", "NLD", "DEU", "ESP", "COL", "BRA", "POL")
    rep_rows = [
        r
        for r in sorted(all_conv_rows, key=lambda d: (d["country_iso3"], str(d.get("tensor_family", d["source_id"]))))
        if r["country_iso3"] in priority_isos
    ][:26]

    downloaded_groups = sorted(
        {
            e["group_id"]
            for e in stage_bundle["raw_manifest"]["sources"]
            if e.get("status") in {"downloaded", "cached_or_downloaded", "ingested_manual", "deterministic_local_code"}
        }
    )

    limitations: List[str] = [
        "Oleada `v1.2b` (`ANES CDF`, `anes_timeseries_cdf_csv_20260205.csv`) integrada sin alterar un solo byte de los `370` tensores `v1.2a`: `F10` (`USA_ANES_AFFECT_BIENNIAL`, termómetros `1978–2024`) alcanza `ESPECTRAL` en `by_country/USA/` (cuarentena `G3`) mientras su rebanada `<= 1995` (`1978–1994`, `N = 9`, `Span = 16.0y`) queda documentada `RECHAZADO` por `M1`; el addendum `F10b` (`USA_ANES_PARTY_AFFECT_LIKES`, `1952–2004`) entra a `panels/s1_dev/` como `PANEL` (`1952–1994`, `N = 17`, `Span = 42.0y`, `ideology_kind = 'none'`). `F11` (`MARPOR / MPDS`) permanece pendiente de CSV manual o clave API.",
        "En `USA_MACRO_POLITY_ANNUAL` (`F4`, `1952–1995`, `Span = 43.0y`, `N = 44`), `USA_MOOD_QUARTERLY` (`F5`, `1958Q4–1995Q4`, `Span = 37.0y`, `N = 149`) y `USA_ANES_PARTY_AFFECT_LIKES` (`F10b`, `1952–1994`, `Span = 42.0y`, `N = 17`), las rebanadas `<= 1995` entran a `Gate 2 v1.2` estrictamente como `PANEL`, alcanzando `ESPECTRAL` (`72.0y`, `66.0y` y `52.0y`) en `Gate 3`.",
        "Guarda obligatoria de traspaso a `Gate 2 v1.2` (§8 del Pliego): todo canal con `deterministic_counter = True` lleva `wsindy_derivative_allowed = False` en `metadata_json` y queda prohibido en estimación de derivadas crudas (restringido a `CCF`, riesgo de alternancia Q4 y condicionamiento de régimen), usando en su lugar los stocks causales ZOH `exec_exp_stock_*_d8yr` y `bipartisan_exec_stock_d8yr`.",
        "Regla Anti-Tony-Blair pre-1933 verificada: `F1`, `F6` y `F9` llevan `ideology_kind = 'none'` en todo el rango pre-*New Deal*; `F2b` (`USA_VOTEVIEW_TRIFECTA_BIENNIAL`) arranca en `C73` (`1933+`) con `0` reponderaciones silenciosas de presidencia.",
        "Ningún prerregistro sellado (`docs/PREREGISTRO_v1*.json` inexistentes): el cierre de `Gate 2 v1.2` emitirá únicamente el borrador en modo `--preview` protegido por autorización explícita de hash.",
    ]

    audit_payload = {
        "audit_version": "gate1_audit_v1.2b",
        "spec_sha256": spec_sha,
        "raw_manifest_sha256": stage_bundle["raw_manifest_sha256"],
        "staging_manifest_sha256": stage_bundle["staging_manifest_sha256"],
        "canonical_manifest_sha256": canonical_manifest_sha,
        "downloaded_source_groups_n": len(downloaded_groups),
        "downloaded_source_groups": downloaded_groups,
        "catalog_sources_n": len(GATE1_SOURCES),
        "universe": {
            "total_countries": len(countries),
            "WEST_22": sum(1 for c in countries if c in WEST_22),
            "LATAM_18": sum(1 for c in countries if c in LATAM_18),
            "CEE_8": sum(1 for c in countries if c in CEE_8),
        },
        "splits_summary": {
            "partition_policy": "P1_Option_B_USA_only_S1_HIST_DEV",
            "s1_dev_countries": list(S1_DEV_COUNTRIES),
            "s1_hist_countries": list(S1_HIST_COUNTRIES),
            "s1_dev_year_bounds": [S1_DEV_YEAR_MIN, S1_DEV_YEAR_MAX],
            "s1_dev_tensor_count": splits_written["s1_dev_tensor_count"],
            "s1_dev_v12_ext_tensor_count": splits_written["s1_dev_v12_ext_tensor_count"],
            "s1_long_dev_tensor_count": splits_written["s1_long_dev_tensor_count"],
            "gate2_authorized_tensor_count": splits_written["gate2_authorized_tensor_count"],
            "quarantined_tensor_count": splits_written["quarantined_tensor_count"],
            "manifest_sha256": splits_sha,
        },
        "quality_summary": {
            "emitted_tensors_total": len(emitted_tensors),
            "invariant_pass_count": len(emitted_tensors),
            "r2_tensors_total": sum(1 for e in emitted_tensors if e.get("regime_rule") == "R2"),
            "tier_counts_rc": tier_counts_rc,
            "by_family_rc": by_family_clean,
            "all_evaluated_spells_n": len(all_spell_metrics),
        },
        "m5_v11_summary": m5_v11_summary,
        "p0_remediation_summary": p0_remediation_summary,
        "v12a_usa_acceptance": v12a_acc_summary,
        "v12b_usa_acceptance": v12b_acc_summary,
        "usa_v12_pair_diagnostics": usa_pair_diag,
        "canonical_diff_v11_to_v12a": canonical_diff_res,
        "canonical_diff_v12a_to_v12b": canonical_diff_v12a_res,
        "s1_dev_coverage": s1_dev_coverage,
        "s1_long_dev_coverage": s1_long_coverage,
        "esp_col_quarantine_readiness": esp_col_quarantine_readiness,
        "aggregates_summary": {
            "total_aggregates": len(agg_items_summary),
            "items": agg_items_summary,
        },
        "convergence_summary": {
            "CONVERGENT_VALIDATED": conv_counts["CONVERGENT_VALIDATED"],
            "SINGLE_ELECTORAL_SOURCE": conv_counts["SINGLE_ELECTORAL_SOURCE"],
            "CONSTRUCT_FAILED": conv_counts["CONSTRUCT_FAILED"],
            "total_evaluated": len(all_conv_rows),
            "representative_rows": rep_rows,
            "all_rows": all_conv_rows,
        },
        "red_team_summary": red_team_res,
        "documented_limitations": limitations,
    }

    audit_json_path = project_root / "reports" / "gate1_audit" / "gate1_data_audit.json"
    audit_json_sha = write_json_lf(audit_json_path, audit_payload)
    write_json_lf(project_root / "reports" / "gate1_audit" / "gate1_spell_metrics.json", all_spell_metrics)

    audit_md_sha = generate_gate1_audit_report(
        audit_json_path=audit_json_path,
        out_md_path=project_root / "reports" / "gate1_data_audit.md",
    )

    return {
        "canonical_manifest_sha256": canonical_manifest_sha,
        "splits_manifest_sha256": splits_sha,
        "audit_json_sha256": audit_json_sha,
        "audit_md_sha256": audit_md_sha,
        "emitted_tensors_total": len(emitted_tensors),
        "s1_dev_tensors": splits_written["s1_dev_tensor_count"],
        "s1_dev_v12_ext_tensors": splits_written["s1_dev_v12_ext_tensor_count"],
        "s1_long_dev_tensors": splits_written["s1_long_dev_tensor_count"],
        "quarantined_tensors": splits_written["quarantined_tensor_count"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Orquestador ETL Gate 1 (PoliTopus v1.2 / v2.0 aditivo)")
    parser.add_argument("--countries", choices=("core", "all"), default="all")
    parser.add_argument("--stage-only", action="store_true", help="Ejecuta solo descarga y staging (Fase 1B)")
    parser.add_argument(
        "--v2",
        action="store_true",
        help="Ejecuta Gate 1 v2.0 en modo estrictamente aditivo (preserva 375/375 .npz v1.2b bit a bit)",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    if args.v2:
        from etl.run_gate1_v2 import run_gate1_v2_pipeline

        res_v2 = run_gate1_v2_pipeline(root)
        rt = res_v2["red_team_v2"]
        print(
            f"[Gate 1 v2.0 OK] wave={res_v2['wave']} | v20_added_npz={res_v2['v20_added_npz_count']} | "
            f"RedTeam={rt['verdict']} ({rt['v16_v20_passed']}/{rt['v16_v20_total']} V16-V20, "
            f"{rt['combined_passed']}/{rt['combined_total']} total) | "
            f"splits_v2_sha={res_v2['splits_manifest_v2_sha256'][:12]}"
        )
        return

    if args.stage_only:
        res = run_fetch_and_staging(root, countries_mode=args.countries)
        st = res["staging_manifest"]
        print(
            f"[Gate 1 Staging v1.2a OK] countries_mode={args.countries} | rows={st['total_rows']:,} | "
            f"staging_sha256={st['parquet_sha256'][:12]} | manifest_sha256={res['staging_manifest_sha256'][:12]}"
        )
    else:
        res = run_full_gate1_pipeline(root, countries_mode=args.countries)
        print(
            f"[Gate 1 Full v1.2a OK] countries_mode={args.countries} | tensors={res['emitted_tensors_total']} "
            f"(S1_DEV_legacy={res['s1_dev_tensors']}, S1_DEV_v12={res['s1_dev_v12_ext_tensors']}, "
            f"S1_LONG_DEV={res['s1_long_dev_tensors']}, quarantined={res['quarantined_tensors']}) | "
            f"canonical_sha={res['canonical_manifest_sha256'][:12]} | splits_sha={res['splits_manifest_sha256'][:12]} | "
            f"audit_sha={res['audit_json_sha256'][:12]}"
        )


if __name__ == "__main__":
    main()
