"""Auditoría Independiente Nivel 1 de Gate 1 v2.0a (`143d02b`) y Gate 2 v2.0 (`44ee564`).

Reglas estrictas de aislamiento (CERO lectura de valores de estado en cuarentena):
- CERO lectura de arrays `state_raw` / `state_unbounded` / `state_se` en `S2_OOS`,
  `S3_PRE1945_QUARANTINED`, `S3_MODERN_HOLDOUT` no-USA o `aggregates/`.
- En `.npz` nuevos de `v2.0a`, lee ÚNICAMENTE `metadata_json` y `t_years` (Nivel 1).
- En los `375` `.npz` de `v1.2b`, calcula ÚNICAMENTE SHA-256 de bytes de fichero (`V20`).
- En los parquets auxiliares `cabinet_episodes_v2_0.parquet` y `wdi_macro_controls_v2_0.parquet`,
  verifica ÚNICAMENTE columnas, conteos estructurales, flags constitucionales/de origen y
  ausencias/finitud (`ilo_pre1991_non_null == 0`, `COL 1962/66/70`), SIN imprimir ni analizar
  valores de estado de países `S2_OOS`.
- Escribe únicamente `reports/data_steward/artifacts/audit_gate1_v2_0a_certification.json`.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from etl.connectors.ead_approval import SEMI_PRES_COUNTRY_SERIES
from etl.core.redteam_v2 import run_redteam_v2_suite
from etl.core.registry_v2 import V20_FAMILY_CONTRACT_META
from etl.core.splits import S1_DEV_COUNTRIES, S1_DEV_YEAR_MAX, S1_DEV_YEAR_MIN, UNIVERSE_48, verify_splits_manifest_seal

REPO_ROOT = Path(__file__).resolve().parents[3]


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _assert_finite(obj: Any, path: str = "root") -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite float at {path}: {obj}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_finite(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _assert_finite(v, f"{path}[{i}]")


def main() -> None:
    # 1. Verify sealed manifests and audit JSON
    m_v12_path = REPO_ROOT / "data/canonical/splits_manifest.json"
    m_v2_path = REPO_ROOT / "data/canonical/splits_manifest_v2_0.json"
    raw_v2_path = REPO_ROOT / "data/raw/gate1_raw_manifest_v2_0.json"
    can_v2_path = REPO_ROOT / "data/canonical/gate1_canonical_manifest_v2_0.json"
    g1_audit_path = REPO_ROOT / "reports/gate1_audit/v2_0/gate1_v2_0_audit.json"
    g2_cal_path = REPO_ROOT / "reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json"

    man_v12 = verify_splits_manifest_seal(m_v12_path)
    man_v2 = verify_splits_manifest_seal(m_v2_path)
    g1_audit = json.loads(g1_audit_path.read_text(encoding="utf-8"))
    g2_cal = json.loads(g2_cal_path.read_text(encoding="utf-8"))

    manifest_seals = {
        "splits_manifest_v12b_sha256": _sha256(m_v12_path),
        "splits_manifest_v20_sha256": _sha256(m_v2_path),
        "splits_manifest_v20_matches_audit": _sha256(m_v2_path) == g1_audit["splits_manifest_v2_sha256"],
        "raw_manifest_v20_sha256": _sha256(raw_v2_path),
        "raw_manifest_v20_matches_audit": _sha256(raw_v2_path) == g1_audit["raw_manifest_v2_sha256"],
        "canonical_manifest_v20_sha256": _sha256(can_v2_path),
        "canonical_manifest_v20_matches_audit": _sha256(can_v2_path) == g1_audit["canonical_manifest_v2_sha256"],
        "gate1_v20_audit_sha256": _sha256(g1_audit_path),
        "gate2_v20_calibrated_sha256": _sha256(g2_cal_path),
    }

    # 2. Independent V20 bit-for-bit verification of 375/375 v1.2b .npz files (bytes only!)
    v12_npz_entries = [e for e in man_v12["tensors"] if str(e["relpath"]).endswith(".npz")]
    v12_checked = 0
    v12_mismatches: list[str] = []
    for ent in v12_npz_entries:
        fp = REPO_ROOT / ent["relpath"]
        if not fp.exists():
            v12_mismatches.append(f"MISSING:{ent['relpath']}")
        elif _sha256(fp) != ent["sha256"]:
            v12_mismatches.append(f"SHA_DIFF:{ent['relpath']}")
        v12_checked += 1
    assert v12_checked == 375 and not v12_mismatches, f"V20 failed: {v12_checked}, {v12_mismatches}"

    # 3. Independent live execution of Red Team V1-V15 + V16-V20
    rt_result = run_redteam_v2_suite(
        project_root=REPO_ROOT,
        manifest_v2_path=m_v2_path,
        manifest_v12_path=m_v12_path,
    )
    assert rt_result["combined_passed"] == 20 and rt_result["combined_total"] == 20
    assert rt_result["verdict"] == "PASS_ZERO_LEAKS"

    # 4. Independent Level-1 EAD v3.0 audit (columns, counts, imputed drop, semi-pres disambig, metadata_json)
    ead_csv = REPO_ROOT / "data/raw/manual/EAD 3.0 Quarterly_11282023.csv"
    raw_ead = pd.read_csv(
        ead_csv,
        usecols=[
            "qtr",
            "Country",
            "wb_code",
            "Approval_Not_Smoothed",
            "Disapproval_Not_Smoothed",
            "Approval_Smoothed",
            "Disapproval_Smoothed",
            "app_marginals_obs",
            "neg_marginals_obs",
        ],
        low_memory=False,
    )
    raw_ead["iso3"] = raw_ead["wb_code"].astype(str).str.strip().str.upper()
    ead_u48 = raw_ead[raw_ead["iso3"].isin(set(UNIVERSE_48))].copy()
    sel_chunks = []
    semi_pres_verified: dict[str, str] = {}
    for iso, g in ead_u48.groupby("iso3", sort=True):
        if iso in SEMI_PRES_COUNTRY_SERIES:
            target = SEMI_PRES_COUNTRY_SERIES[iso]
            gs = g[g["Country"].astype(str).str.strip() == target]
            if not gs.empty:
                semi_pres_verified[iso] = target
                sel_chunks.append(gs)
        else:
            gs = g[~g["Country"].astype(str).str.contains("_", na=False)]
            if not gs.empty:
                sel_chunks.append(gs)
    sel_ead = pd.concat(sel_chunks, ignore_index=True)
    app_obs = pd.to_numeric(sel_ead["app_marginals_obs"], errors="coerce")
    neg_obs = pd.to_numeric(sel_ead["neg_marginals_obs"], errors="coerce")
    valid_ead_mask = (
        (app_obs > 0.0)
        & (neg_obs > 0.0)
        & pd.to_numeric(sel_ead["Approval_Not_Smoothed"], errors="coerce").notna()
        & pd.to_numeric(sel_ead["Disapproval_Not_Smoothed"], errors="coerce").notna()
        & pd.to_numeric(sel_ead["Approval_Smoothed"], errors="coerce").notna()
        & pd.to_numeric(sel_ead["Disapproval_Smoothed"], errors="coerce").notna()
    )
    ead_dropped_imputed = int((~valid_ead_mask).sum())
    ead_retained = int(valid_ead_mask.sum())

    # Inspect ONLY metadata_json (Level-1, zero state arrays!) of all emitted EAD .npz files
    ead_v2_entries = [
        e
        for e in man_v2["tensors"]
        if e.get("tensor_family") == "EAD_DYAD_APPROVAL_QUARTERLY"
        and str(e["relpath"]).endswith(".npz")
    ]
    ead_meta_checks: dict[str, Any] = {
        "total_ead_npz": len(ead_v2_entries),
        "rc_ead_npz": sum(1 for e in ead_v2_entries if not bool(e.get("allowed_in_gate2", False))),
        "s1_dev_ead_npz": sum(1 for e in ead_v2_entries if bool(e.get("allowed_in_gate2", False))),
        "s1_dev_ead_countries": sorted(
            str(e["country_iso3"]) for e in ead_v2_entries if bool(e.get("allowed_in_gate2", False))
        ),
        "all_causal_class_B": True,
        "all_q6_eligible_False": True,
        "all_smoothing_causality_bilateral": True,
        "all_5_channels_exact": True,
        "all_deterministic_counter_guarded": True,
        "all_parities_exact": True,
        "ead_bloc_sign_source_counts_across_rc": Counter(),
        "ead_stock_causal_class_counts_across_rc": Counter(),
    }
    expected_ead_channels = [
        "signed_ead_unsmoothed_qtr",
        "raw_net_ead_unsmoothed_qtr",
        "exec_exp_stock_qtr_d8yr",
        "exec_unsigned_tenure_qtr_sawtooth",
        "signed_ead_smoothed_qtr",
    ]
    for ent in ead_v2_entries:
        with np.load(REPO_ROOT / ent["relpath"], allow_pickle=False) as npz:
            meta = json.loads(str(npz["metadata_json"].item()))
        if meta.get("causal_class") != "B":
            ead_meta_checks["all_causal_class_B"] = False
        if meta.get("q6_eligible") is not False:
            ead_meta_checks["all_q6_eligible_False"] = False
        if meta.get("smoothing_causality") != "BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD":
            ead_meta_checks["all_smoothing_causality_bilateral"] = False
        if meta.get("channel_names") != expected_ead_channels:
            ead_meta_checks["all_5_channels_exact"] = False
        if meta.get("deterministic_counter") != [False, False, False, True, False] or meta.get(
            "wsindy_derivative_allowed"
        ) != [True, True, True, False, True]:
            ead_meta_checks["all_deterministic_counter_guarded"] = False
        if meta.get("channel_parities") != ["ODD", "EVEN", "ODD", "UNSIGNED_INDEX", "ODD"]:
            ead_meta_checks["all_parities_exact"] = False
        if not bool(ent.get("allowed_in_gate2", False)):
            cc = meta.get("channel_causal_classes", [])
            if len(cc) >= 3:
                ead_meta_checks["ead_stock_causal_class_counts_across_rc"][str(cc[2])] += 1
            for src in meta.get("bloc_sign_sources", []):
                ead_meta_checks["ead_bloc_sign_source_counts_across_rc"][str(src)] += 1
    ead_meta_checks["ead_bloc_sign_source_counts_across_rc"] = dict(
        sorted(ead_meta_checks["ead_bloc_sign_source_counts_across_rc"].items())
    )
    ead_meta_checks["ead_stock_causal_class_counts_across_rc"] = dict(
        sorted(ead_meta_checks["ead_stock_causal_class_counts_across_rc"].items())
    )

    # 5. Independent Level-1 audit of cabinet_episodes_v2_0.parquet & s1_dev mirror (schema + flags only!)
    cab_full_p = REPO_ROOT / "data/canonical/panels/cabinet_episodes_v2_0.parquet"
    cab_s1_p = REPO_ROOT / "data/canonical/panels/s1_dev/cabinet_episodes_s1_dev.parquet"
    req_cab_cols = [
        "country_iso3",
        "start_year",
        "end_year",
        "episode_duration_yr",
        "turnover_or_termination_event",
        "era_post1996_flag",
        "enp_parliament_seats",
        "minority_cabinet_flag",
        "coalition_cabinet_flag",
        "cabinet_ideology_bloc_sign",
        "caretaker_flag",
        "constitutional_pact_turnover",
        "source_kind",
    ]
    cab_schema_cols = pq.read_schema(cab_full_p).names
    wdi_schema_cols = pq.read_schema(REPO_ROOT / "data/canonical/panels/wdi_macro_controls_v2_0.parquet").names

    df_cab = pd.read_parquet(
        cab_full_p,
        columns=[
            "country_iso3",
            "start_year",
            "end_year",
            "caretaker_flag",
            "constitutional_pact_turnover",
            "cabinet_ideology_bloc_sign",
            "source_kind",
            "bloc_sign_source",
            "bloc_sign_causal_class",
        ],
    )
    col_fn_rows = df_cab[(df_cab["country_iso3"] == "COL") & (df_cab["start_year"].isin([1962, 1966, 1970]))]
    pre75_fb = df_cab[df_cab["bloc_sign_source"] == "parlgov_family_pre1975_offline_fallback"]
    pre75_outside_window = int(
        ((pre75_fb["start_year"] < 1945) | (pre75_fb["start_year"] > 1974)).sum()
    )
    pre75_all_tipo_b = bool((pre75_fb["bloc_sign_causal_class"] == "B").all())

    df_cab_s1 = pd.read_parquet(cab_s1_p, columns=["country_iso3", "start_year", "end_year"])
    cab_s1_bad_countries = sorted(set(df_cab_s1["country_iso3"].unique()) - set(S1_DEV_COUNTRIES))
    cab_s1_bounds_ok = (
        int(df_cab_s1["start_year"].min()) >= S1_DEV_YEAR_MIN
        and int(df_cab_s1["end_year"].max()) <= S1_DEV_YEAR_MAX
    )

    cabinet_audit = {
        "required_13_columns_present": set(req_cab_cols).issubset(set(cab_schema_cols)),
        "total_columns_count": len(cab_schema_cols),
        "rows_total": int(len(df_cab)),
        "countries_n": int(df_cab["country_iso3"].nunique()),
        "source_kind_counts": {str(k): int(v) for k, v in df_cab["source_kind"].value_counts().items()},
        "caretaker_rows": int(df_cab["caretaker_flag"].sum()),
        "col_1962_66_70_rows": int(len(col_fn_rows)),
        "col_1962_66_70_all_pact_true": bool(col_fn_rows["constitutional_pact_turnover"].all()),
        "col_1962_66_70_all_sign_null": bool(col_fn_rows["cabinet_ideology_bloc_sign"].isna().all()),
        "col_1962_66_70_sources": sorted(col_fn_rows["bloc_sign_source"].astype(str).unique().tolist()),
        "bloc_sign_source_distribution": {
            str(k): int(v) for k, v in df_cab["bloc_sign_source"].value_counts().items()
        },
        "pre1975_fallback_rows": int(len(pre75_fb)),
        "pre1975_fallback_year_bounds": [
            int(pre75_fb["start_year"].min()),
            int(pre75_fb["start_year"].max()),
        ]
        if len(pre75_fb)
        else [],
        "pre1975_fallback_rows_outside_1945_1974": pre75_outside_window,
        "pre1975_fallback_all_tipo_b": pre75_all_tipo_b,
        "s1_dev_rows": int(len(df_cab_s1)),
        "s1_dev_bad_countries": cab_s1_bad_countries,
        "s1_dev_year_bounds_1945_1995_ok": cab_s1_bounds_ok,
    }

    # 6. Independent Level-1 audit of wdi_macro_controls_v2_0.parquet (+ s1_dev mirror) — ONLY missingness & finiteness!
    wdi_full_p = REPO_ROOT / "data/canonical/panels/wdi_macro_controls_v2_0.parquet"
    wdi_s1_p = REPO_ROOT / "data/canonical/panels/s1_dev/wdi_macro_s1_dev.parquet"
    req_wdi_cols = [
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
    df_wdi = pd.read_parquet(wdi_full_p, columns=req_wdi_cols)
    df_wdi_s1 = pd.read_parquet(wdi_s1_p, columns=["country_iso3", "year_ref"])
    cpi_nn = df_wdi["wdi_cpi_inflation_pct"].notna()
    asinh_nn = df_wdi["wdi_cpi_asinh"].notna()
    wdi_audit = {
        "required_9_columns_present": set(req_wdi_cols).issubset(set(wdi_schema_cols)),
        "total_columns_count": len(wdi_schema_cols),
        "rows_total": int(len(df_wdi)),
        "countries_n": int(df_wdi["country_iso3"].nunique()),
        "year_bounds": [int(df_wdi["year_ref"].min()), int(df_wdi["year_ref"].max())],
        "ilo_pre1991_non_null": int(df_wdi.loc[df_wdi["year_ref"] < 1991, "wdi_unemp_ilo_pct"].notna().sum()),
        "ilo_post1991_non_null": int(df_wdi.loc[df_wdi["year_ref"] >= 1991, "wdi_unemp_ilo_pct"].notna().sum()),
        "nat_pre1991_non_null": int(df_wdi.loc[df_wdi["year_ref"] < 1991, "wdi_unemp_nat_pct"].notna().sum()),
        "cpi_and_asinh_non_null_parity_exact": bool((cpi_nn == asinh_nn).all()),
        "cpi_asinh_all_finite_where_present": bool(np.isfinite(df_wdi.loc[asinh_nn, "wdi_cpi_asinh"]).all()),
        "s1_dev_rows": int(len(df_wdi_s1)),
        "s1_dev_bad_countries": sorted(set(df_wdi_s1["country_iso3"].unique()) - set(S1_DEV_COUNTRIES)),
        "s1_dev_year_bounds": [int(df_wdi_s1["year_ref"].min()), int(df_wdi_s1["year_ref"].max())],
    }

    # 7. Independent Level-1 audit of Garzia AP staging (ZERO polarization values read!)
    garzia_stage_p = REPO_ROOT / "data/staging/garzia_ap_staging_v2_0.parquet"
    df_gz = pd.read_parquet(garzia_stage_p, columns=["country_iso3", "year_ref", "causal_class", "source_id"])
    garzia_npz_in_v2 = [
        e for e in man_v2["tensors"] if e.get("tensor_family") == "GARZIA_AFFECT_ELECTION"
    ]
    garzia_audit = {
        "staging_exists": garzia_stage_p.exists(),
        "staging_rows": int(len(df_gz)),
        "staging_countries_n": int(df_gz["country_iso3"].nunique()),
        "staging_all_causal_class_A": bool((df_gz["causal_class"] == "A").all()),
        "emitted_npz_without_marpor": len(garzia_npz_in_v2),
        "vparty_contamination": len(garzia_npz_in_v2) > 0,
    }

    # 8. Exact census of v2.0a_open added tensors & contract alignment discrepancies
    v12_rels = {str(e["relpath"]) for e in man_v12["tensors"]}
    v2_added_npz = [
        e
        for e in man_v2["tensors"]
        if str(e["relpath"]).endswith(".npz") and str(e["relpath"]) not in v12_rels
    ]
    added_by_family_bucket = Counter(
        (str(e.get("tensor_family")), "s1_dev_v20_ext" if bool(e.get("allowed_in_gate2", False)) else "quarantined_rc")
        for e in v2_added_npz
    )
    g2_auth_npz = [
        e for e in man_v2["tensors"] if str(e["relpath"]).endswith(".npz") and bool(e.get("allowed_in_gate2", False))
    ]

    registry_discrepancies = [
        {
            "id": "HYG-V2A-1",
            "severity": "MINOR_HYGIENE_FOR_V20B",
            "location": "etl/core/registry_v2.py:539 & politopus/planes_v2.py:209",
            "finding": (
                f"COL_ELECTORAL_COMPETITION declares f1_prohibited={V20_FAMILY_CONTRACT_META['COL_ELECTORAL_COMPETITION'].f1_prohibited} "
                "(and hypotheses=('H1a_FALLBACK', 'H1d') in planes_v2.py:209), whereas contract v2.0.1/v2.0.2 (G3-V2-RT16) requires f1_prohibited=True "
                "(non-ideological fragmentation/ENP clock)."
            ),
        },
        {
            "id": "HYG-V2A-2",
            "severity": "MINOR_HYGIENE_FOR_V20B",
            "location": "politopus/planes_v2.py:176-186 vs 227-238",
            "finding": (
                "In PLANE_REGISTRY_V20, EAD_DYAD_APPROVAL_QUARTERLY primary entry currently maps signed_ead_smoothed_qtr while "
                "signed_ead_unsmoothed_qtr sits in SECONDARY_AND_FALLBACK_PLANES_V20. Under contract v2.0.2, swap primary corroboration "
                "to signed_ead_unsmoothed_qtr and keep signed_ead_smoothed_qtr as sensitivity before sealing PREREGISTRO_v2.0_GLOBAL.json."
            ),
        },
        {
            "id": "HYG-V2A-3",
            "severity": "INFO_VERIFIED_SAFE",
            "location": "etl/core/registry_v2.py:546 & politopus/seismograph_v2.py:74",
            "finding": (
                f"GBR_POLICY_MOOD_ANNUAL uses smoothing_causality='{V20_FAMILY_CONTRACT_META['GBR_POLICY_MOOD_ANNUAL'].smoothing_causality}' "
                "(stricter sub-tag of BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD); verified physically blocked by CausalClassViolationError "
                "in seismograph_v2.py (allowlist == 'PURE_FORWARD_OR_CONTEMPORANEOUS')."
            ),
        },
    ]

    # 9. Gate 2 v2.0 official calibration digest (from reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json)
    g2_summary = {
        "preregistro_v2_0_sealed": g2_cal["preregistro_v2_0_sealed"],
        "s2_oos_blindness_verified": g2_cal["summary"]["s2_oos_blindness_verified"],
        "authorized_tensors_loaded_count": g2_cal["empirical_s1dev_usa_calibration"]["authorized_tensors_loaded_count"],
        "max_year_ref_loaded": g2_cal["empirical_s1dev_usa_calibration"]["max_year_ref_loaded"],
        "r_g2_v2_1_signed_approval_promoted_to_3a": g2_cal["summary"]["n10_v2_signed_approval_promoted_to_3a"],
        "r_g2_v2_1_auto_downgrade_to_3b_triggered": g2_cal["summary"]["n10_v2_auto_downgrade_to_3b_triggered"],
        "r_g2_v2_2_n11_q6_pass": g2_cal["summary"]["n11_q6_fpr_le_005_pass"],
        "r_g2_v2_4_p2_scale_invariance_pass": g2_cal["summary"]["p2_scale_invariance_pass"],
        "r_g2_v2_7_panel_nulls_pass": g2_cal["summary"]["panel_nulls_q2_q4_q5_fpr_le_005_pass"],
        "plane_registry_v20_sha256": g2_cal["plane_registry_v20_sha256"],
    }

    payload = {
        "schema_version": "data_steward_gate1_v2_0a_certification_1.0",
        "commits_audited": {
            "block_a_gate1_v2_0a": "143d02b",
            "block_b_gate2_v2_0_unsealed": "44ee564",
        },
        "blindness_attestation": {
            "s2_oos_state_values_read": 0,
            "s3_pre1945_quarantined_state_values_read": 0,
            "s3_modern_holdout_non_usa_state_values_read": 0,
            "aggregates_state_values_read": 0,
            "etl_or_politopus_files_modified": 0,
        },
        "manifest_seals": manifest_seals,
        "v20_v12b_immutability_independent": {
            "checked_v12b_npz_count": v12_checked,
            "expected_v12b_npz_count": 375,
            "mismatches_count": len(v12_mismatches),
            "mismatches": v12_mismatches,
            "bit_for_bit_intact": (v12_checked == 375 and len(v12_mismatches) == 0),
        },
        "red_team_v2_live_execution": rt_result,
        "ead_v3_independent_audit": {
            "raw_selected_universe_rows": int(len(sel_ead)),
            "dropped_imputed_rows_count": ead_dropped_imputed,
            "non_imputed_rows_retained": ead_retained,
            "matches_gate1_audit_counts": (
                int(len(sel_ead)) == g1_audit["connectors_level1"]["ead_v3"]["total_rows_selected_universe"]
                and ead_dropped_imputed == g1_audit["connectors_level1"]["ead_v3"]["dropped_imputed_rows_count"]
                and ead_retained == g1_audit["connectors_level1"]["ead_v3"]["non_imputed_rows_retained"]
            ),
            "semi_pres_disambiguation_verified": semi_pres_verified,
            "emitted_npz_metadata_checks": ead_meta_checks,
        },
        "cabinet_episodes_panel_audit": cabinet_audit,
        "wdi_macro_controls_panel_audit": wdi_audit,
        "garzia_ap_staging_audit": garzia_audit,
        "v2_0a_added_npz_census": {
            "total_v20_added_npz": len(v2_added_npz),
            "total_npz_in_splits_manifest_v2_0": v12_checked + len(v2_added_npz),
            "gate2_authorized_npz_total": len(g2_auth_npz),
            "by_family_and_bucket": {
                f"{fam}|{bkt}": cnt for (fam, bkt), cnt in sorted(added_by_family_bucket.items())
            },
        },
        "gate2_v2_0_official_summary": g2_summary,
        "contract_hygiene_findings_for_v2_0b": registry_discrepancies,
    }

    _assert_finite(payload)
    out_p = REPO_ROOT / "reports/data_steward/artifacts/audit_gate1_v2_0a_certification.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    print(f"OK: wrote {out_p.relative_to(REPO_ROOT)} (sha256={_sha256(out_p)})")
    print(f"V20 375/375 bit-for-bit intact: {payload['v20_v12b_immutability_independent']['bit_for_bit_intact']}")
    print(f"Red Team v2 live: {rt_result['combined_passed']}/{rt_result['combined_total']} ({rt_result['verdict']})")
    print(f"EAD dropped imputed: {ead_dropped_imputed} | retained: {ead_retained} | all 5ch meta OK: {ead_meta_checks['all_5_channels_exact'] and ead_meta_checks['all_q6_eligible_False']}")
    print(f"EAD RC stock causal classes: {ead_meta_checks['ead_stock_causal_class_counts_across_rc']} | sources: {ead_meta_checks['ead_bloc_sign_source_counts_across_rc']}")
    print(f"Cabinet rows: {cabinet_audit['rows_total']} | pre1975_fallback={cabinet_audit['pre1975_fallback_rows']} (outside 1945-74: {cabinet_audit['pre1975_fallback_rows_outside_1945_1974']}, all_B={cabinet_audit['pre1975_fallback_all_tipo_b']}) | COL pact={cabinet_audit['col_1962_66_70_all_pact_true']}")
    print(f"WDI rows: {wdi_audit['rows_total']} | ilo_pre1991={wdi_audit['ilo_pre1991_non_null']} | cpi_asinh parity={wdi_audit['cpi_and_asinh_non_null_parity_exact']}")
    print(f"Garzia staged: {garzia_audit['staging_countries_n']} countries / {garzia_audit['staging_rows']} rows | vparty_contamination={garzia_audit['vparty_contamination']}")
    print(f"v2.0a added NPZ: {len(v2_added_npz)} | Gate 2 authorized NPZ: {len(g2_auth_npz)}")


if __name__ == "__main__":
    main()
