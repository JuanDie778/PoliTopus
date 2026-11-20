"""Orquestador maestro del ETL Gate 1 v1.1 (Fases 1B + 1C completas: canonical, splits, agregados, catálogo y auditoría)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.ches import extract_ches_election_long, fetch_ches, load_ches_la_2020_party_summary
from etl.connectors.dpi import extract_dpi_execrlc
from etl.connectors.maddison import fetch_maddison, load_maddison_lookups, merge_macro_lookups
from etl.connectors.manual import probe_manual_sources
from etl.connectors.marpor import extract_marpor_economic_peers, extract_marpor_long, fetch_marpor
from etl.connectors.parlgov import extract_parlgov_competition_long, fetch_parlgov
from etl.connectors.partyfacts import fetch_partyfacts
from etl.connectors.stimson import extract_stimson_mood_long
from etl.connectors.vdem import extract_vdem_long_and_lookups, fetch_vdem
from etl.connectors.voteview import extract_voteview_long, fetch_voteview
from etl.connectors.vparty import extract_vparty_long, fetch_vparty
from etl.connectors.wdi import fetch_wdi, load_wdi_lookups
from etl.core.aggregates import compute_annual_regional_aggregate
from etl.core.audit import generate_gate1_audit_report
from etl.core.catalog import render_data_catalog_md
from etl.core.convergence import evaluate_series_convergence
from etl.core.io import compute_sha256, write_json_lf
from etl.core.quality import evaluate_spell_quality_v1
from etl.core.redteam import run_quarantine_red_team_suite
from etl.core.registry import GATE1_SOURCES, TENSOR_FAMILIES, TensorFamilySpec
from etl.core.spells import split_spells_v1
from etl.core.splits import (
    CEE_8,
    CORE_40,
    LATAM_18,
    S1_DEV_COUNTRIES,
    S1_DEV_YEAR_MAX,
    S1_DEV_YEAR_MIN,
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
}


def resolve_country_list(mode: str) -> Sequence[str]:
    if mode == "core":
        return CORE_40
    if mode == "all":
        return UNIVERSE_48
    raise ValueError(f"Modo de países inválido '{mode}'; use 'core' o 'all'.")


def run_fetch_and_staging(project_root: Path, *, countries_mode: str = "all") -> Dict[str, Any]:
    """Ejecuta descargas abiertas reproducibles y extrae las tablas de staging verificadas."""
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
    ):
        for entry in fetcher(project_root):
            prev_e = prev_raw_by_id.get(str(entry["source_id"]))
            if (
                prev_e is not None
                and prev_e.get("status") == entry.get("status")
                and prev_e.get("sha256") == entry.get("sha256")
            ):
                entry["checked_at_utc"] = prev_e.get("checked_at_utc", entry["checked_at_utc"])
            raw_entries.append(entry)

    raw_manifest = {
        "manifest_version": "gate1_raw_v1.1",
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
        "manifest_version": "gate1_staging_v1.1",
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
    ch0, ch1 = fspec.channel_names
    sub = df_fam[df_fam["variable"].isin([ch0, ch1])].copy()
    if sub.empty:
        return None

    piv_v = sub.pivot_table(index=["t_years", "year_ref"], columns="variable", values="value", aggfunc="first")
    if ch0 not in piv_v.columns or ch1 not in piv_v.columns:
        return None
    piv_v = piv_v.dropna(subset=[ch0, ch1]).sort_index()
    if len(piv_v) < 2:
        return None

    piv_se = sub.pivot_table(index=["t_years", "year_ref"], columns="variable", values="se", aggfunc="first")
    piv_se = piv_se.reindex(piv_v.index)
    piv_np = sub.groupby(["t_years", "year_ref"])["n_parties"].min().reindex(piv_v.index)

    t_arr = np.asarray([float(idx[0]) for idx in piv_v.index], dtype=np.float64)
    y_arr = np.asarray([int(idx[1]) for idx in piv_v.index], dtype=np.int32)
    x_arr = np.column_stack(
        [
            piv_v[ch0].to_numpy(dtype=np.float64),
            piv_v[ch1].to_numpy(dtype=np.float64),
        ]
    )
    se0 = piv_se[ch0].to_numpy(dtype=np.float64) if ch0 in piv_se.columns else np.full(len(t_arr), np.nan)
    se1 = piv_se[ch1].to_numpy(dtype=np.float64) if ch1 in piv_se.columns else np.full(len(t_arr), np.nan)
    se_arr = np.column_stack([se0, se1])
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
) -> Tuple[Dict[Tuple[str, str], Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Construye el mapa `(country_iso3, family_id) -> resultado_convergencia` y el listado completo
    (incluyendo el contraste explícito de `ParlGov left_right` estático para demostrar `CONSTRUCT_FAILED`).
    """
    ches_lrecon_el = ches_meta.get("ches_lrecon_election_by_iso", {})
    ches_lrecon_wv = ches_meta.get("ches_lrecon_wave_by_iso", {})

    # Extraer series primarias elegibles bajo RC por país y familia
    primary_series: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for fam_id, fspec in TENSOR_FAMILIES.items():
        if not fspec.is_ideology_primary:
            continue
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

        # Añadir pares económicos puros CHES lrecon y MARPOR económico para validación prioritaria de VDEM_IDEOL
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

        # Añadir DPI execrlc exclusivamente como par ordinal diagnóstico corroborativo (corroborative_only=True)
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

        for fam_id in (
            "VDEM_IDEOL",
            "VPARTY_ELECTION",
            "VOTEVIEW_HOUSE",
            "USA_THERMOSTAT_BIENNIAL",
            "CHES_ELECTION",
            "MARPOR_ELECTION",
        ):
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


def run_full_gate1_pipeline(project_root: Path, *, countries_mode: str = "all") -> Dict[str, Any]:
    """Ejecuta de extremo a extremo Fase 1B + Fase 1C cerrando los 6 criterios de Gate 1 (Spec v1.1)."""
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

    # Limpiar subdirectorios generados en data/canonical/ (sin tocar data/canonical/pilot/)
    canon_root = project_root / "data" / "canonical"
    for subdir in ("by_country", "aggregates", "panels"):
        target_sub = canon_root / subdir
        if target_sub.exists():
            shutil.rmtree(target_sub)
        target_sub.mkdir(parents=True, exist_ok=True)

    conv_map, all_conv_rows = _build_convergence_maps(
        project_root, df_long, countries, rc_map, ches_meta, marpor_econ_peers, dpi_peers
    )

    emitted_tensors: List[Dict[str, Any]] = []
    s1_emitted_details: List[Dict[str, Any]] = []
    s1_slice_evals: List[Dict[str, Any]] = []
    panel_parquet_entries: List[Dict[str, Any]] = []
    accepted_s1_rows: List[Dict[str, Any]] = []
    accepted_s2_rows: List[Dict[str, Any]] = []
    accepted_s3_rows: List[Dict[str, Any]] = []
    all_spell_metrics: List[Dict[str, Any]] = []

    # 1. Emisión de tensores por país (`by_country/<ISO3>/` para RC y `sensitivity_R2/` para R2)
    #    y rebanadas puras `1945–1995` en `panels/s1_dev/` para los 6 países S1_DEV
    for fam_id, fspec in TENSOR_FAMILIES.items():
        df_fam = df_long[df_long["tensor_family"] == fam_id]
        if df_fam.empty:
            continue

        for iso in countries:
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
            eff_note = f"Spec v1.1 {fam_id}"
            if fam_id == "CHES_ELECTION" and iso in ches_tipo_b_isos:
                eff_causal = "B"
                eff_note = (
                    "Incluye elección general 2023/2024 anterior al cierre de campo CHES 2024 (2024-12-15); "
                    "reclasificado a Tipo B para impedir fuga sub-anual."
                )

            fam_sources = (
                ["stimson_mood", "voteview_members"]
                if fam_id == "USA_THERMOSTAT_BIENNIAL"
                else [fspec.source_id]
            )
            fam_raw_shas = {sid: raw_sha_by_source.get(sid) for sid in fam_sources}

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
                    annual_regime_lookup=ann_lookup if fspec.clock != "annual" else None,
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

                    meta_common = {
                        "country_iso3": iso,
                        "tensor_family": fam_id,
                        "regime_rule": rule_name,
                        "clock_type": fspec.clock,
                        "channel_names": list(fspec.channel_names),
                        "source_ids": list(fam_sources),
                        "raw_sha256": dict(fam_raw_shas),
                        "causal_class": eff_causal,
                        "ideology_kind": fspec.ideology_kind,
                        "is_ideology_primary": fspec.is_ideology_primary,
                        "ideology_sign_convention": fspec.ideology_sign_convention,
                        "se_semantics": fspec.se_semantics,
                        "channel_se_semantics": (
                            list(fspec.channel_se_semantics)
                            if fspec.channel_se_semantics is not None
                            else [fspec.se_semantics] * len(fspec.channel_names)
                        ),
                        "convergence_status": conv_info.get("convergence_status"),
                        "convergence_detail": conv_info,
                        "is_aggregate": False,
                        "is_full_panel": False,
                    }

                    # Evaluar rebanada pura S1_DEV [1945, 1995] exclusivamente sobre observaciones 1945..1995
                    # (cero dependencia de S3_ERA >= 1996 y telemetría explícita cuando GBR cae por Var=0)
                    if rule_name == "RC" and iso in S1_DEV_COUNTRIES:
                        s1_mask = (y_sub >= S1_DEV_YEAR_MIN) & (y_sub <= S1_DEV_YEAR_MAX)
                        if int(np.sum(s1_mask)) >= 10:
                            s1_id = f"{iso}_{fam_id}_S1DEV_S{s_idx}"
                            t_s1 = t_sub[s1_mask]
                            y_s1 = y_sub[s1_mask]
                            x_s1 = x_sub[s1_mask]
                            se_s1 = se_sub[s1_mask]
                            fl_s1 = fl_sub[s1_mask]

                            q_s1, arr_s1 = evaluate_spell_quality_v1(
                                t_s1,
                                y_s1,
                                x_s1,
                                se_s1,
                                fl_s1,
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
                            )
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
                            if q_s1["verdict"] != "RECHAZADO":
                                s1_path = canon_root / "panels" / "s1_dev" / f"{s1_id}.npz"
                                q_s1_quar = evaluate_tensor_quarantine(
                                    iso, arr_s1["year_ref"], allow_gate2_slice=True
                                )
                                assert q_s1_quar["allowed_in_gate2"] is True

                                for idx_s1 in range(len(arr_s1["t_years"])):
                                    accepted_s1_rows.append(
                                        {
                                            "spell_id": s1_id,
                                            "country_iso3": iso,
                                            "tensor_family": fam_id,
                                            "clock": fspec.clock,
                                            "causal_class": eff_causal,
                                            "year_ref": int(arr_s1["year_ref"][idx_s1]),
                                            "t_years": float(arr_s1["t_years"][idx_s1]),
                                            "ch0_name": fspec.channel_names[0],
                                            "ch0_value": float(arr_s1["state_raw"][idx_s1, 0]),
                                            "ch0_se": float(arr_s1["state_se"][idx_s1, 0]),
                                            "ch1_name": fspec.channel_names[1],
                                            "ch1_value": float(arr_s1["state_raw"][idx_s1, 1]),
                                            "ch1_se": float(arr_s1["state_se"][idx_s1, 1]),
                                            "exog_shock_flag": int(arr_s1["exog_shock_flag"][idx_s1]),
                                        }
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
                                verify_poli_state_tensor_v1(s1_path)
                                emitted_tensors.append(rec_s1)
                                s1_emitted_details.append(
                                    {
                                        "spell_id": s1_id,
                                        "country_iso3": iso,
                                        "tensor_family": fam_id,
                                        "is_ideology_primary": fspec.is_ideology_primary,
                                        "year_start": int(arr_s1["year_ref"][0]),
                                        "year_end": int(arr_s1["year_ref"][-1]),
                                        "n_obs": int(len(arr_s1["year_ref"])),
                                        "min_snr_db": q_s1["m5"]["min_snr_db"],
                                        "verdict": q_s1["verdict"],
                                    }
                                )

                    if q_metrics["verdict"] == "RECHAZADO":
                        continue

                    quar_info = evaluate_tensor_quarantine(iso, q_arrays["year_ref"], allow_gate2_slice=False)
                    # Sensibilidad R2 y todo archivo en by_country/ quedan reservados fuera de Gate 2
                    if rule_name == "R2":
                        quar_info["allowed_in_gate2"] = False
                        quar_info["allowed_gates"] = ["G1", "G3"]
                        quar_info["split_visibility"] = "SENSITIVITY_R2_QUARANTINED"

                    if rule_name == "RC":
                        for idx_row in range(len(q_arrays["t_years"])):
                            yr_i = int(q_arrays["year_ref"][idx_row])
                            sp_b = classify_observation_split(iso, yr_i)
                            row_obs = {
                                "spell_id": spell_id,
                                "country_iso3": iso,
                                "tensor_family": fam_id,
                                "clock": fspec.clock,
                                "causal_class": eff_causal,
                                "year_ref": yr_i,
                                "t_years": float(q_arrays["t_years"][idx_row]),
                                "ch0_name": fspec.channel_names[0],
                                "ch0_value": float(q_arrays["state_raw"][idx_row, 0]),
                                "ch0_se": float(q_arrays["state_se"][idx_row, 0]),
                                "ch1_name": fspec.channel_names[1],
                                "ch1_value": float(q_arrays["state_raw"][idx_row, 1]),
                                "ch1_se": float(q_arrays["state_se"][idx_row, 1]),
                                "exog_shock_flag": int(q_arrays["exog_shock_flag"][idx_row]),
                            }
                            if sp_b == "S2_OOS":
                                accepted_s2_rows.append(row_obs)
                            elif sp_b == "S3_ERA":
                                accepted_s3_rows.append(row_obs)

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

    # 2. Emisión de agregados macro-regionales (`aggregates/`, Ajustes A y B: UNBALANCED_RC + BALANCED_FIXED)
    agg_items_summary: List[Dict[str, Any]] = []
    agg_configs = (
        ("WEST_DEM", "UNBALANCED_RC"),
        ("WEST_DEM", "BALANCED_POST1950"),
        ("WEST_DEM", "BALANCED_POST1980"),
        ("LATAM_DEM", "UNBALANCED_RC"),
        ("LATAM_DEM", "BALANCED_POST1980"),
    )

    for reg_id, b_mode in agg_configs:
        if countries_mode == "core" or countries_mode == "all":
            for fam_id in ("VDEM_IDEOL", "VDEM_INST"):
                fspec = TENSOR_FAMILIES[fam_id]
                df_ann = df_long[df_long["tensor_family"] == fam_id]
                for w_mode in ("EQW", "POPW"):
                    agg_res = compute_annual_regional_aggregate(
                        df_ann,
                        region_id=reg_id,
                        channel_vars=fspec.channel_names,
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

    # 3. Tablas Parquet estratificadas en `data/canonical/panels/` construidas SOLO desde spells aceptados
    #    y registradas con SHA-256 en splits_manifest.json (s1_dev dentro de panels/s1_dev/)
    s1_pq_path = canon_root / "panels" / "s1_dev" / "s1_dev_long.parquet"
    s2_pq_path = canon_root / "panels" / "s2_oos_long.parquet"
    s3_pq_path = canon_root / "panels" / "s3_era_long.parquet"

    for pq_path, rows_bucket, allow_g2, vis_label in (
        (s1_pq_path, accepted_s1_rows, True, "S1_DEV"),
        (s2_pq_path, accepted_s2_rows, False, "S2_OOS"),
        (s3_pq_path, accepted_s3_rows, False, "S3_ERA"),
    ):
        pq_path.parent.mkdir(parents=True, exist_ok=True)
        df_b = pd.DataFrame(rows_bucket)
        if not df_b.empty:
            df_b = df_b.sort_values(["spell_id", "t_years"]).reset_index(drop=True)
        df_b.to_parquet(pq_path, index=False)
        panel_parquet_entries.append(
            {
                "spell_id": pq_path.stem.upper(),
                "country_iso3": "PANEL_PARQUET",
                "tensor_family": "STRATIFIED_PARQUET",
                "clock_type": "multi_spell_table",
                "regime_rule": "RC",
                "relpath": pq_path.relative_to(project_root).as_posix(),
                "bytes": pq_path.stat().st_size,
                "sha256": compute_sha256(pq_path),
                "n_obs": int(len(df_b)),
                "split_visibility": vis_label,
                "allowed_in_gate2": bool(allow_g2),
                "verdict": "ACCEPTED_PANEL_TABLE",
            }
        )

    # 4. Manifiesto canónico y `splits_manifest.json` + `.sha256`
    canonical_manifest = {
        "manifest_version": "gate1_canonical_v1.1",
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

    # 5. Ejecución automática de la batería Red Team sobre los tensores reales emitidos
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

    # 7. Compilación de `reports/gate1_audit/gate1_data_audit.json` y `reports/gate1_data_audit.md`
    rc_spells = [s for s in all_spell_metrics if s["regime_rule"] == "RC"]
    tier_counts_rc: Dict[str, int] = {"ESPECTRAL": 0, "PANEL": 0, "RECHAZADO": 0}
    by_family_rc: Dict[str, Dict[str, Any]] = {}
    ch_method_counts_rc: Dict[str, int] = {}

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
        key=lambda d: (d["country_iso3"], d["tensor_family"], d["spell_id"]),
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

    # Muestra representativa determinista para la tabla de auditoría
    priority_isos = ("USA", "GBR", "CRI", "SWE", "NLD", "DEU", "ESP", "COL", "BRA", "CHL", "POL")
    rep_rows = [
        r for r in sorted(all_conv_rows, key=lambda d: (d["country_iso3"], d["source_id"]))
        if r["country_iso3"] in priority_isos
    ][:20]

    downloaded_groups = sorted(
        {
            e["group_id"]
            for e in stage_bundle["raw_manifest"]["sources"]
            if e.get("status") in {"downloaded", "ingested_manual"}
        }
    )

    limitations: List[str] = []
    marpor_entries = [e for e in stage_bundle["raw_manifest"]["sources"] if e["source_id"] == "marpor_mpds"]
    if marpor_entries and marpor_entries[0]["status"] not in {"downloaded", "ingested_manual"}:
        limitations.append(
            "MARPOR / MPDS (`marpor_mpds`) permanece en estado `deferred_api_key` (servidor WZB con timeout en red y sin CSV manual en `data/raw/manual/`). "
            "En América Latina, la ideología dinámica queda cubierta por `VDEM_IDEOL` (`1900–2025`), `VPARTY_ELECTION` (`1970–2019`) y corroboración `DPI2023`, mientras `marpor.py` queda listo para ingesta inmediata si se deposita `MPDataset_MPDS2025a/2026a.csv`."
        )
    limitations.append(
        "Ingesta manual verificada con SHA-256 (`data/raw/manual/`): `Mood5224.xlsx` (`stimson_mood`, serie `Annual` en staging + familia acoplada `USA_THERMOSTAT_BIENNIAL` en reloj bienal `1953–2024` sin interpolar) y `DPI2023.csv` (`dpi_2020`, `1975–2023`, usado exclusivamente como par ordinal corroborativo `corroborative_only=True`)."
    )
    limitations.append(
        "Regla obligatoria para `Gate 2` (`DATA_QUALITY_SPEC.md v1.1` §2 M5): sobre series `irt_level_se` (`VDEM_IDEOL`, `VPARTY_ELECTION`), `state_se` preserva intacta la `_sd` posterior nativa para ponderación GLS/WLS y se exigirá calibración dual del piso de ruido (`GSJS` optimista vs `mean(se_t^2)` pesimista)."
    )
    limitations.append(
        "En `CHES_ELECTION`, las elecciones generales celebradas antes del cierre de campo de la ola `CHES 2024` (`2024-12-15`, incluyendo `ESP 2023-07-23` y `GBR 2024-07-04`) se reclasifican automáticamente a `Tipo B`, mientras el Tramo 1 exige `t_fieldwork_close <= t_election` para impedir cualquier fuga sub-anual."
    )

    audit_payload = {
        "audit_version": "gate1_audit_v1.1",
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
            "s1_dev_countries": list(S1_DEV_COUNTRIES),
            "s1_dev_year_bounds": [S1_DEV_YEAR_MIN, S1_DEV_YEAR_MAX],
            "s1_dev_tensor_count": sum(1 for e in emitted_tensors if e["allowed_in_gate2"]),
            "quarantined_tensor_count": sum(1 for e in emitted_tensors if not e["allowed_in_gate2"]),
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
        "s1_dev_coverage": s1_dev_coverage,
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
        "s1_dev_tensors": audit_payload["splits_summary"]["s1_dev_tensor_count"],
        "quarantined_tensors": audit_payload["splits_summary"]["quarantined_tensor_count"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Orquestador ETL Gate 1 (PoliTopus v1.1)")
    parser.add_argument("--countries", choices=("core", "all"), default="all")
    parser.add_argument("--stage-only", action="store_true", help="Ejecuta solo descarga y staging (Fase 1B)")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    if args.stage_only:
        res = run_fetch_and_staging(root, countries_mode=args.countries)
        st = res["staging_manifest"]
        print(
            f"[Gate 1 Staging OK] countries_mode={args.countries} | rows={st['total_rows']:,} | "
            f"staging_sha256={st['parquet_sha256'][:12]} | manifest_sha256={res['staging_manifest_sha256'][:12]}"
        )
    else:
        res = run_full_gate1_pipeline(root, countries_mode=args.countries)
        print(
            f"[Gate 1 Full OK] countries_mode={args.countries} | tensors={res['emitted_tensors_total']} "
            f"(S1_DEV={res['s1_dev_tensors']}, quarantined={res['quarantined_tensors']}) | "
            f"canonical_sha={res['canonical_manifest_sha256'][:12]} | splits_sha={res['splits_manifest_sha256'][:12]} | "
            f"audit_sha={res['audit_json_sha256'][:12]}"
        )


if __name__ == "__main__":
    main()
