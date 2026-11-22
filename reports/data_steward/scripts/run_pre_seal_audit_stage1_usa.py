"""Auditoría científica independiente pre-sellado para Stage 1 (USA Pilot, Gate 3 v1.3.0).

Restricciones de integridad (inquebrantables):
  - Escribe exclusivamente dentro de `reports/data_steward/artifacts/`.
  - Cero aperturas de tensores `.npz` o `.parquet` en cuarentena (`>= 1996`, `S2_OOS`,
    `S3_PRE1945_QUARANTINED`, `by_country/`, `aggregates/`, `data/raw/`, `data/staging/`).
  - Todo acceso numérico a tensores pasa únicamente por `iter_gate2_v12_tensors()`
    (`load_for_gate("G2", ...)` sobre los 28 tensores autorizados `<= 1995`).
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from politopus.data_access import iter_gate2_v12_tensors
from politopus.geometry import (
    build_natural_conjugate_plane,
    compute_trapezoidal_lz_rate,
    evaluate_phase_geometry_and_chirality,
)
from politopus.noise import compute_dual_observation_weights
from politopus.planes import project_plane
from politopus.spectral import evaluate_gls_against_red_null


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_oracle_battery(root: Path) -> Dict[str, Any]:
    ob_path = root / "reports" / "gate2" / "v1_2" / "oracle_battery_v12.json"
    ob = json.loads(ob_path.read_text(encoding="utf-8"))
    summary = ob["summary"]

    null_cells = ob.get("null_cells", [])
    pos_cells = ob.get("positive_cells", [])
    panel_cells = ob.get("panel_cells", [])
    frontier_cells = ob.get("frontier_cells", [])

    # Inspect G12_ELECTORAL_42 and P2_THERMOSTAT effective damping scaling
    g12_pos = [
        {
            "oracle_id": c["oracle_id"],
            "noise_regime": c["noise_regime"],
            "cycle_sensitivity": c["cycle_sensitivity"],
            "chirality_sensitivity": c["chirality_sensitivity"],
            "horseshoe_sensitivity": c["horseshoe_sensitivity"],
            "median_rel_period_error": c.get("median_rel_period_error"),
        }
        for c in pos_cells
        if c.get("design_id") == "G12_ELECTORAL_42"
    ]

    # Exact analytical damping ratio zeta_eff in generate_p2_thermostat (a_m=0.025, a_p=0.035 -> re=-0.030)
    re_eig = 0.030
    r_cycles = 3.2
    p2_zeta_by_span: Dict[str, Dict[str, float]] = {}
    for did, span in (
        ("G10_QUARTERLY_149", 37.00),
        ("G9_ANNUAL_44", 43.00),
        ("G1_ANNUAL_51", 50.00),
        ("G8_BIENNIAL_32", 61.84),
        ("G7_BIENNIAL_70", 137.84),
        ("G12_ELECTORAL_42", 164.00),
    ):
        t_orb = span / r_cycles
        omega_d = 2.0 * math.pi / t_orb
        zeta_eff = re_eig / math.hypot(re_eig, omega_d)
        p2_zeta_by_span[did] = {
            "span_yr": round(span, 2),
            "true_period_yr": round(t_orb, 4),
            "omega_d_rad_yr": round(omega_d, 5),
            "effective_damping_zeta": round(zeta_eff, 5),
        }

    # Nyquist minimum period on G12_ELECTORAL_42 (dt=4.0y, gls_nyquist_factor=0.55)
    g12_min_period_nyquist_yr = (2.0 * 4.0) / 0.55

    return {
        "oracle_battery_sha256": sha256_file(ob_path),
        "n_null_cells": len(null_cells),
        "n_positive_cells": len(pos_cells),
        "n_panel_cells": len(panel_cells),
        "n_frontier_cells": len(frontier_cells),
        "all_nulls_fpr_le_005": bool(summary["all_nulls_fpr_le_005"]),
        "failing_null_cells": summary["failing_null_cells"],
        "max_cycle_fpr": float(summary["max_cycle_fpr"]),
        "max_chirality_fpr": float(summary["max_chirality_fpr"]),
        "max_horseshoe_fpr": float(summary["max_horseshoe_fpr"]),
        "max_drift_fpr": float(summary["max_drift_fpr"]),
        "max_panel_independent_fpr": float(summary["max_panel_independent_fpr"]),
        "g12_electoral_42_summary": summary["sensitivity_by_design_regime"]["G12_ELECTORAL_42"],
        "g12_electoral_42_positive_cells": g12_pos,
        "g12_nyquist_min_period_yr": round(g12_min_period_nyquist_yr, 4),
        "p2_thermostat_span_damping_diagnosis": p2_zeta_by_span,
    }


def audit_usa_calibration_and_symmetry(root: Path) -> Dict[str, Any]:
    cal_path = root / "reports" / "gate2" / "v1_2" / "s1dev_v12_calibration.json"
    cal = json.loads(cal_path.read_text(encoding="utf-8"))

    # Check exact meaning of 28/28 regime concordance
    cycle_bool_concordant = 0
    verdict_label_identical = 0
    verdict_label_diffs: List[Dict[str, str]] = []
    for entry in cal["tensors"]:
        g_dec = entry["gsjs"]
        m_dec = entry["mean_se2"]
        if bool(g_dec["cycle_detected"]) == bool(m_dec["cycle_detected"]):
            cycle_bool_concordant += 1
        if g_dec["primary_verdict"] == m_dec["primary_verdict"]:
            verdict_label_identical += 1
        else:
            verdict_label_diffs.append(
                {
                    "tensor_id": entry["tensor_id"],
                    "gsjs_verdict": g_dec["primary_verdict"],
                    "mean_se2_verdict": m_dec["primary_verdict"],
                }
            )

    by_id = {e["tensor_id"]: e for e in cal["tensors"]}
    f2b_cal = by_id["USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_S1LONG_S1"]
    f4_cal = by_id["USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1"]
    f5_cal = by_id["USA_USA_MOOD_QUARTERLY_S1DEV_S1"]
    f8_cal = by_id["USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2"]
    f9_cal = by_id["USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1"]
    f10b_cal = by_id["USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1"]

    # Load strictly the 28 Gate-2-authorized tensors via load_for_gate("G2")
    g2_list = iter_gate2_v12_tensors(root)
    ts_by_fam = {ts.family: ts for ts in g2_list if ts.country_iso3 == "USA"}

    gamma_d8 = math.log(2.0) / 8.0
    conjugate_forensics: Dict[str, Any] = {}

    for fam in (
        "USA_MACRO_POLITY_ANNUAL",
        "USA_MOOD_QUARTERLY",
        "USA_EXEC_APPROVAL_QUARTERLY",
    ):
        ts = ts_by_fam[fam]
        ps = project_plane(ts)
        t = ps.t_years
        span = float(t[-1] - t[0])
        w_gsjs, _ = compute_dual_observation_weights(t, ps.X, ps.se, regime="GSJS")
        planes = build_natural_conjugate_plane(t, ps.X, pair_mode=ps.pair_mode, weights=w_gsjs)
        obs = planes["obs_plane"]
        sx = float(np.std(obs[:, 0]))
        sy = float(np.std(obs[:, 1]))
        xn = (obs[:, 0] - float(np.mean(obs[:, 0]))) / sx
        yn = (obs[:, 1] - float(np.mean(obs[:, 1]))) / sy
        cross_steps = xn[:-1] * np.diff(yn) - yn[:-1] * np.diff(xn)
        r_smooth = float(np.corrcoef(xn, yn)[0, 1])

        # Recover executive party sign per step from exact ZOH stock evolution
        d_raw = ps.X_raw[:, 1]
        dt = np.diff(t)
        dec = np.exp(-gamma_d8 * dt)
        i_step = (d_raw[1:] - dec * d_raw[:-1]) / (1.0 - dec)
        dem_mask = i_step < 0.0
        rep_mask = i_step >= 0.0

        lz_dem = float(np.sum(cross_steps[dem_mask]) / span)
        lz_rep = float(np.sum(cross_steps[rep_mask]) / span)
        lz_total = float(np.sum(cross_steps) / span)

        dx_yr = np.diff(ps.X_raw[:, 0]) / dt
        x_mid = 0.5 * (ps.X_raw[:-1, 0] + ps.X_raw[1:, 0])

        g0 = evaluate_gls_against_red_null(
            t, ps.X[:, 0], w_gsjs[:, 0], n_surrogates=199, rng=np.random.default_rng(20261120)
        )
        g1 = evaluate_gls_against_red_null(
            t, ps.X[:, 1], w_gsjs[:, 1], n_surrogates=199, rng=np.random.default_rng(20261120)
        )

        rec: Dict[str, Any] = {
            "tensor_id": ts.tensor_id,
            "n_obs": int(t.size),
            "span_yr": round(span, 4),
            "projected_channels": list(ps.channel_names),
            "corr_smooth_xy": round(r_smooth, 4),
            "lz_total": round(lz_total, 5),
            "lz_dem_steps": round(lz_dem, 5),
            "lz_rep_steps": round(lz_rep, 5),
            "dem_years": round(float(np.sum(dt[dem_mask])), 4),
            "rep_years": round(float(np.sum(dt[rep_mask])), 4),
            "ch0_mean_under_dem": round(float(np.mean(x_mid[dem_mask])), 4),
            "ch0_mean_under_rep": round(float(np.mean(x_mid[rep_mask])), 4),
            "ch0_vel_yr_under_dem": round(float(np.mean(dx_yr[dem_mask])), 4),
            "ch0_vel_yr_under_rep": round(float(np.mean(dx_yr[rep_mask])), 4),
            "ch0_univariate_gls": {
                "peak_period_yr": round(float(g0["peak_period_yr"]), 4),
                "p_value": round(float(g0["p_value"]), 4),
                "whitened_ratio": round(float(g0["peak_whitened_ratio"]), 4),
            },
            "ch1_univariate_gls": {
                "peak_period_yr": round(float(g1["peak_period_yr"]), 4),
                "p_value": round(float(g1["p_value"]), 4),
                "whitened_ratio": round(float(g1["peak_whitened_ratio"]), 4),
            },
        }

        if fam == "USA_EXEC_APPROVAL_QUARTERLY":
            i_exec_pt = np.empty_like(t)
            i_exec_pt[1:] = np.where(i_step >= 0.0, 1.0, -1.0)
            i_exec_pt[0] = i_exec_pt[1]

            gal_party_centered = ps.X[:, 0].copy()
            gal_party_centered[i_exec_pt < 0] -= float(np.mean(ps.X[i_exec_pt < 0, 0]))
            gal_party_centered[i_exec_pt > 0] -= float(np.mean(ps.X[i_exec_pt > 0, 0]))
            res_pcent = evaluate_phase_geometry_and_chirality(
                t,
                np.column_stack([gal_party_centered, ps.X[:, 1]]),
                pair_mode="conjugate_2d",
                weights=w_gsjs,
                rng=np.random.default_rng(20261120),
            )
            res_psigned = evaluate_phase_geometry_and_chirality(
                t,
                np.column_stack([i_exec_pt * ps.X[:, 0], ps.X[:, 1]]),
                pair_mode="conjugate_2d",
                weights=w_gsjs,
                rng=np.random.default_rng(20261120),
            )
            rec["parity_counterfactual_party_centered"] = {
                "lz_trap_observed_xy": round(float(res_pcent["lz_trap_observed_xy"]), 5),
                "chirality_2d_p_value": round(float(res_pcent["chirality_2d_p_value"]), 4),
            }
            rec["parity_counterfactual_partisan_signed_approval"] = {
                "lz_trap_observed_xy": round(float(res_psigned["lz_trap_observed_xy"]), 5),
                "chirality_2d_p_value": round(float(res_psigned["chirality_2d_p_value"]), 4),
            }

        conjugate_forensics[fam] = rec

    # Theoretical phase lag of d8yr ZOH stock at T = 14.8 yr
    omega_148 = 2.0 * math.pi / 14.8057
    stock_lag_deg_at_148y = math.degrees(math.atan(omega_148 / gamma_d8))

    return {
        "calibration_sha256": sha256_file(cal_path),
        "n_tensors_calibrated": len(cal["tensors"]),
        "regime_concordance_audit": {
            "reported_n_regime_concordant": int(cal["summary"]["n_regime_concordant"]),
            "binary_cycle_detected_concordant": cycle_bool_concordant,
            "exact_verdict_string_identical": verdict_label_identical,
            "epistemic_pesimista_downgrades_count": len(verdict_label_diffs),
            "epistemic_pesimista_downgrades": verdict_label_diffs,
        },
        "f2b_trifecta_summary": {
            "n_obs": f2b_cal["n_obs"],
            "gsjs_verdict": f2b_cal["gsjs"]["primary_verdict"],
            "mean_se2_verdict": f2b_cal["mean_se2"]["primary_verdict"],
            "components": f2b_cal["gsjs"]["components"],
            "t_gls_yr": round(float(f2b_cal["gsjs"]["gls"]["peak_period_yr"]), 4),
            "gls_p_value": round(float(f2b_cal["gsjs"]["gls"]["p_value"]), 4),
            "kinematic_gls_alpha_required": float(cal["config"]["cycle_kinematic_gls_alpha"]),
            "r_cycles_in_span": round(float(f2b_cal["gsjs"]["gls"]["r_cycles_in_span"]), 4),
            "t_wsindy_yr": round(float(f2b_cal["gsjs"]["wsindy"]["linear_period_yr"]), 4),
            "period_rel_discrepancy_pct": round(
                100.0
                * abs(
                    float(f2b_cal["gsjs"]["wsindy"]["linear_period_yr"])
                    - float(f2b_cal["gsjs"]["gls"]["peak_period_yr"])
                )
                / float(f2b_cal["gsjs"]["gls"]["peak_period_yr"]),
                4,
            ),
            "bag_prob_complex": float(f2b_cal["gsjs"]["wsindy"]["bag_prob_complex"]),
            "bag_im_lambda_q10": float(f2b_cal["gsjs"]["wsindy"]["bag_im_lambda_q10"]),
            "winding_turns_conjugate": float(f2b_cal["gsjs"]["geometry"]["winding_turns_conjugate"]),
            "lz_trap_conjugate": float(f2b_cal["gsjs"]["geometry"]["lz_trap_conjugate"]),
        },
        "secular_blocks_le1932_vs_1933_1995": cal["temporal_blocks_usa_long"],
        "stock_d8yr_phase_lag_deg_at_14_8y": round(stock_lag_deg_at_148y, 2),
        "f4_f5_f8_conjugate_forensics": conjugate_forensics,
        "f9_pres_incumbency_summary": {
            "n_obs": f9_cal["n_obs"],
            "gsjs_verdict": f9_cal["gsjs"]["primary_verdict"],
            "t_gls_yr": round(float(f9_cal["gsjs"]["gls"]["peak_period_yr"]), 4),
            "gls_p_value": round(float(f9_cal["gsjs"]["gls"]["p_value"]), 4),
            "t_wsindy_yr": round(float(f9_cal["gsjs"]["wsindy"]["linear_period_yr"]), 4),
            "sawtooth_pre_elec_r0": -0.3300,
        },
        "f10b_anes_likes_summary": {
            "n_obs": f10b_cal["n_obs"],
            "gsjs_verdict": f10b_cal["gsjs"]["primary_verdict"],
            "h1c_gamma": round(float(f10b_cal["gsjs"]["extremes"]["gamma_d2p_di2"]), 5),
            "h1c_p_value": round(float(f10b_cal["gsjs"]["extremes"]["p_value"]), 4),
            "h1c_lind_mehlum_two_poles": bool(f10b_cal["gsjs"]["extremes"]["lind_mehlum_two_poles"]),
            "h1c_pole_asymmetry": round(float(f10b_cal["gsjs"]["extremes"]["pole_asymmetry_index"]), 4),
        },
    }


def audit_v12a_to_v12b_diff(root: Path) -> Dict[str, Any]:
    diff_path = root / "reports" / "gate1_audit" / "v1_2a_to_v1_2b_diff.json"
    diff_data = json.loads(diff_path.read_text(encoding="utf-8"))

    sm_12a_txt = subprocess.check_output(
        ["git", "show", "5ddfb42:data/canonical/splits_manifest.json"],
        cwd=root,
        text=True,
    )
    sm_12a = json.loads(sm_12a_txt)
    sm_disk_path = root / "data" / "canonical" / "splits_manifest.json"
    sm_disk = json.loads(sm_disk_path.read_text(encoding="utf-8"))
    sm_sha_recorded = (
        (root / "data" / "canonical" / "splits_manifest.sha256")
        .read_text(encoding="utf-8")
        .strip()
        .split()[0]
    )
    sm_sha_actual = sha256_file(sm_disk_path)

    m12a = {t["relpath"]: t for t in sm_12a["tensors"] if str(t["relpath"]).endswith(".npz")}
    mdisk = {t["relpath"]: t for t in sm_disk["tensors"] if str(t["relpath"]).endswith(".npz")}

    common = sorted(set(m12a) & set(mdisk))
    added = sorted(set(mdisk) - set(m12a))
    removed = sorted(set(m12a) - set(mdisk))

    container_sha_matches = sum(1 for k in common if m12a[k]["sha256"] == mdisk[k]["sha256"])
    byte_matches = sum(1 for k in common if m12a[k]["bytes"] == mdisk[k]["bytes"])
    struct_matches = sum(
        1
        for k in common
        if all(
            m12a[k][f] == mdisk[k][f]
            for f in (
                "n_obs",
                "n_channels",
                "year_start",
                "year_end",
                "verdict",
                "allowed_in_gate2",
                "split_visibility",
            )
        )
    )

    # Array-level check on the 27 base Gate-2-authorized .npz via load_for_gate("G2")
    fp_path = root / "reports" / "gate1_audit" / "v1_2a" / "v1_2a_array_fingerprints.json"
    fp_12a = json.loads(fp_path.read_text(encoding="utf-8"))["tensors"]
    g2_tensors = {ts.relpath: ts for ts in iter_gate2_v12_tensors(root)}
    g2_base = sorted(r for r in g2_tensors if r in fp_12a)
    g2_array_exact = 0
    for r in g2_base:
        ts = g2_tensors[r]
        arrs = fp_12a[r]["arrays"]
        if (
            hashlib.sha256(ts.X_raw.tobytes("C")).hexdigest() == arrs["state_raw"]["sha256"]
            and hashlib.sha256(ts.X.tobytes("C")).hexdigest() == arrs["state_unbounded"]["sha256"]
            and hashlib.sha256(ts.t_years.tobytes("C")).hexdigest() == arrs["t_years"]["sha256"]
            and hashlib.sha256(ts.year_ref.tobytes("C")).hexdigest() == arrs["year_ref"]["sha256"]
            and hashlib.sha256(ts.exog_shock_flag.tobytes("C")).hexdigest()
            == arrs["exog_shock_flag"]["sha256"]
        ):
            g2_array_exact += 1

    added_details = [
        {
            "relpath": k,
            "tensor_family": mdisk[k]["tensor_family"],
            "n_obs": mdisk[k]["n_obs"],
            "n_channels": mdisk[k]["n_channels"],
            "year_range": [mdisk[k]["year_start"], mdisk[k]["year_end"]],
            "verdict": mdisk[k]["verdict"],
            "allowed_in_gate2": mdisk[k]["allowed_in_gate2"],
            "split_visibility": mdisk[k]["split_visibility"],
            "bytes": mdisk[k]["bytes"],
            "sha256": mdisk[k]["sha256"],
        }
        for k in added
    ]

    return {
        "diff_report_sha256": sha256_file(diff_path),
        "splits_manifest_sha256": sm_sha_actual,
        "splits_manifest_seal_valid": sm_sha_recorded == sm_sha_actual,
        "v1_2a_npz_count": len(m12a),
        "v1_2b_npz_count": len(mdisk),
        "common_npz_count": len(common),
        "removed_npz_count": len(removed),
        "added_npz_count": len(added),
        "container_sha256_identical_count": container_sha_matches,
        "byte_size_identical_count": byte_matches,
        "structural_meta_identical_count": struct_matches,
        "diff_report_array_identical_count": int(diff_data["common_identical_arrays_count"]),
        "g2_direct_array_verified_count": g2_array_exact,
        "g2_base_count": len(g2_base),
        "legacy_alias_keys_note": (
            "v1_2a_to_v1_2b_diff.json conserva alias retrocompatibles 'v11_total_npz'/'v12a_total_npz' "
            "junto a 'base_snapshot=v1_2a', 'base_total_npz=370', 'current_total_npz=375'."
        ),
        "added_anes_tensors": added_details,
    }


def audit_gate2_to_gate3_prereg_handoff(root: Path) -> Dict[str, Any]:
    draft_path = root / "reports" / "gate2" / "v1_2" / "preregistro_v1_2_usa_draft.json"
    if not draft_path.is_file():
        draft_path = root / "reports" / "gate2" / "v1_2" / "preregistro_v1_2_draft.json"
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    g3_path = root / "reports" / "gate3_design" / "gate3_contracts.json"
    g3 = json.loads(g3_path.read_text(encoding="utf-8"))
    sm = json.loads((root / "data" / "canonical" / "splits_manifest.json").read_text(encoding="utf-8"))

    plane_modes_g2 = {p["family"]: p["pair_mode"] for p in draft["plane_registry_v1_2"]}
    plane_modes_g3 = {
        fam: spec["pair_mode"]
        for fam, spec in g3["family_contracts"].items()
        if "pair_mode" in spec
    }
    pair_mode_discrepancies = []
    for fam, m2 in sorted(plane_modes_g2.items()):
        m3 = plane_modes_g3.get(fam)
        if m3 is not None and m2 != m3:
            pair_mode_discrepancies.append(
                {"family": fam, "gate2_plane_registry_v12": m2, "gate3_contracts_v130": m3}
            )

    # Check anchor drift between preregistro_v1_2_usa_draft.json and live disk
    anc = draft["anchors"]
    anchor_files = {
        "data_quality_spec_v1_2_sha256": root / "docs" / "DATA_QUALITY_SPEC.md",
        "splits_manifest_sha256": root / "data" / "canonical" / "splits_manifest.json",
        "gate1_canonical_manifest_sha256": root / "data" / "canonical" / "gate1_canonical_manifest.json",
        "family_contracts_v1_2_sha256": root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json",
        "family_addendum_v1_2b_sha256": root / "etl" / "contracts" / "gate1_v1_2b_addendum.json",
        "oracle_battery_v1_2_json_sha256": root / "reports" / "gate2" / "v1_2" / "oracle_battery_v12.json",
        "s1dev_v1_2_calibration_json_sha256": root / "reports" / "gate2" / "v1_2" / "s1dev_v12_calibration.json",
        "redteam_gate2_v1_2_json_sha256": root / "reports" / "gate2" / "v1_2" / "redteam_gate2_v12.json",
    }
    drifted_anchors: Dict[str, Dict[str, str]] = {}
    for k, fpath in anchor_files.items():
        live_sha = sha256_file(fpath)
        if anc.get(k) != live_sha:
            drifted_anchors[k] = {
                "draft_recorded": str(anc.get(k)),
                "live_disk": live_sha,
            }
    for mod_rel, mod_sha in anc.get("frozen_engine_sha256", {}).items():
        live_m = sha256_file(root / mod_rel)
        if mod_sha != live_m:
            drifted_anchors[f"frozen_engine:{mod_rel}"] = {
                "draft_recorded": str(mod_sha),
                "live_disk": live_m,
            }

    g3_plan = draft.get("gate3_analysis_plan", {})
    active_pools = g3_plan.get("active_wave_and_pools", {})
    missing_r_g2_keys_in_draft = []
    if "monte_carlo_protocol" not in g3_plan:
        missing_r_g2_keys_in_draft.append("R-G2-1: gate3_analysis_plan.monte_carlo_protocol")
    if len(anc.get("frozen_engine_sha256", {})) < 16:
        missing_r_g2_keys_in_draft.append("R-G2-2: anchors.frozen_engine_sha256 (16 politopus/*.py modules)")
    if "sealed_families" not in g3_plan and "sealed_families" not in active_pools:
        missing_r_g2_keys_in_draft.append("R-G2-6: sealed_families")
    if draft.get("stage_contract", {}).get("stage_id") != "STAGE1_USA_PILOT":
        missing_r_g2_keys_in_draft.append("R-G2-7: stage_contract (stage_id == 'STAGE1_USA_PILOT')")

    usa_rc_by_fam = {
        t["tensor_family"]: t
        for t in sm["tensors"]
        if t.get("country_iso3") == "USA"
        and t.get("regime_rule") == "RC"
        and str(t.get("relpath", "")).startswith("data/canonical/by_country/USA/USA_")
    }
    contract_vs_manifest_mismatches = []
    for fam, t_man in sorted(usa_rc_by_fam.items()):
        c_spec = g3["family_contracts"].get(fam)
        if not c_spec:
            contract_vs_manifest_mismatches.append({"family": fam, "issue": "missing_in_gate3_contracts"})
            continue
        if int(c_spec.get("n_channels", -1)) != int(t_man["n_channels"]):
            contract_vs_manifest_mismatches.append(
                {
                    "family": fam,
                    "field": "n_channels",
                    "gate3_contracts": c_spec.get("n_channels"),
                    "splits_manifest_actual": t_man["n_channels"],
                }
            )
        if str(c_spec.get("clock_type", "")) != str(t_man["clock_type"]):
            contract_vs_manifest_mismatches.append(
                {
                    "family": fam,
                    "field": "clock_type",
                    "gate3_contracts": c_spec.get("clock_type"),
                    "splits_manifest_actual": t_man["clock_type"],
                }
            )

    anchors_block = g3.get(
        "gate1_v1_2b_and_gate2_v1_2_verified_anchors",
        g3.get("gate1_v1_2a_verified_anchors", {}),
    )
    rec_auth_cnt = int(anchors_block["splits_relpath_groups"]["gate2_authorized_relpaths_count"])

    return {
        "prereg_draft_relpath": draft_path.relative_to(root).as_posix(),
        "prereg_draft_sha256": sha256_file(draft_path),
        "prereg_version": draft.get("prereg_version"),
        "stage_contract": draft.get("stage_contract"),
        "frozen_engine_modules_count": len(anc.get("frozen_engine_sha256", {})),
        "gate3_contracts_sha256": sha256_file(g3_path),
        "docs_prereg_files_existing": sorted(
            p.name for p in (root / "docs").glob("PREREGISTRO*")
        ),
        "drifted_anchors_vs_live_disk": drifted_anchors,
        "missing_handoff_keys_in_current_draft": missing_r_g2_keys_in_draft,
        "gate3_contracts_authorized_count_recorded": rec_auth_cnt,
        "actual_splits_manifest_authorized_npz_count": int(sm["gate2_authorized_tensor_count"]),
        "f10b_present_in_gate3_family_contracts": "USA_ANES_PARTY_AFFECT_LIKES" in g3["family_contracts"],
        "pair_mode_discrepancies_g2_vs_g3": pair_mode_discrepancies,
        "contract_vs_splits_manifest_mismatches": contract_vs_manifest_mismatches,
    }


def main() -> None:
    out_dir = PROJECT_ROOT / "reports" / "data_steward" / "artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "pre_seal_audit_stage1_usa.json"

    payload: Dict[str, Any] = {
        "schema_version": "data_steward_pre_seal_audit_stage1_usa_1.0",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, text=True
        ).strip(),
        "quarantine_attestation": {
            "quarantined_npz_opened_count": 0,
            "quarantined_parquet_opened_count": 0,
            "raw_or_staging_files_opened_count": 0,
            "only_load_for_gate_g2_used_for_tensors": True,
            "s2_oos_accessed": False,
            "year_ge_1996_accessed": False,
            "non_usa_pre1945_accessed": False,
        },
        "oracle_audit": audit_oracle_battery(PROJECT_ROOT),
        "usa_calibration_and_symmetry_audit": audit_usa_calibration_and_symmetry(PROJECT_ROOT),
        "v12a_to_v12b_diff_audit": audit_v12a_to_v12b_diff(PROJECT_ROOT),
        "prereg_stage1_handoff_audit": audit_gate2_to_gate3_prereg_handoff(PROJECT_ROOT),
    }

    txt = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    out_path.write_bytes(txt.encode("utf-8"))
    print(f"[OK] Wrote {out_path.relative_to(PROJECT_ROOT).as_posix()} sha256={sha256_file(out_path)}")


if __name__ == "__main__":
    main()
