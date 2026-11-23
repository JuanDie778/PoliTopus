"""Independent Forensic & Methodological Audit of Gate 3 Stage 1 (USA Pilot) for v2.0.

Strict Isolation Contract:
- READ-ONLY strictly limited to:
  * reports/gate3_stage1_usa/chamber_3a/{3a_execution_receipt.json, .sha256,
    3a_fdr_ledger.json, 3a_manifesto_verdicts.json, 3a_spell_results.json}
  * reports/gate3_stage1_usa/chamber_3b/{3b_emergence_scan.json, .sha256}
  * docs/{PREREGISTRO_v1.2_USA.json, PREREGISTRO_v1.2_USA.sha256}
  * reports/data_steward/artifacts/pre_seal_audit_stage1_usa.json
- ZERO accesses to data/ (0 files opened in data/raw, data/staging, data/canonical).
- ZERO accesses to 3b_emergent_hypotheses.json or chamber_3c/.
- Writes ONLY reports/data_steward/artifacts/audit_ecosystem_for_v2_0.json.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]

ALLOWED_READ_RELPATHS: frozenset[str] = frozenset(
    {
        "docs/PREREGISTRO_v1.2_USA.json",
        "docs/PREREGISTRO_v1.2_USA.sha256",
        "reports/gate3_stage1_usa/chamber_3a/3a_execution_receipt.json",
        "reports/gate3_stage1_usa/chamber_3a/3a_execution_receipt.sha256",
        "reports/gate3_stage1_usa/chamber_3a/3a_fdr_ledger.json",
        "reports/gate3_stage1_usa/chamber_3a/3a_manifesto_verdicts.json",
        "reports/gate3_stage1_usa/chamber_3a/3a_spell_results.json",
        "reports/gate3_stage1_usa/chamber_3b/3b_emergence_scan.json",
        "reports/gate3_stage1_usa/chamber_3b/3b_emergence_scan.sha256",
        "reports/data_steward/artifacts/pre_seal_audit_stage1_usa.json",
    }
)

OPENED_RELPATHS_LOG: list[str] = []


def _guard_path(relpath: str) -> Path:
    norm = relpath.replace("\\", "/")
    if norm.startswith("data/"):
        raise PermissionError(f"FORBIDDEN access to data/: {norm}")
    if norm not in ALLOWED_READ_RELPATHS:
        raise PermissionError(f"Path outside strict Stage 1 audit allowlist: {norm}")
    OPENED_RELPATHS_LOG.append(norm)
    return REPO_ROOT / norm


def _read_bytes_guarded(relpath: str) -> bytes:
    p = _guard_path(relpath)
    return p.read_bytes()


def _read_json_guarded(relpath: str) -> Any:
    raw = _read_bytes_guarded(relpath).decode("utf-8")
    return json.loads(
        raw,
        parse_constant=lambda c: (_ for _ in ()).throw(
            ValueError(f"Non-strict JSON constant {c} in {relpath}")
        ),
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_sha256_sidecar(relpath: str) -> str:
    txt = _read_bytes_guarded(relpath).decode("utf-8").strip()
    return txt.split()[0]


def _bh_qvalues(p_values: list[float]) -> list[float]:
    """Independent Benjamini-Hochberg step-up q-value computation."""
    m = len(p_values)
    if m == 0:
        return []
    indexed = sorted(enumerate(p_values), key=lambda kv: kv[1])
    raw_q = [0.0] * m
    running_min = 1.0
    for rank_minus_1 in range(m - 1, -1, -1):
        orig_idx, p_val = indexed[rank_minus_1]
        rank = rank_minus_1 + 1
        q_val = min(1.0, (p_val * m) / rank)
        running_min = min(running_min, q_val)
        raw_q[orig_idx] = running_min
    return raw_q


def _assert_finite(obj: Any, path: str = "root") -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite float at {path}: {obj}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_finite(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            _assert_finite(v, f"{path}[{idx}]")


def main() -> None:
    # 1. Load & hash-verify all sealed artifacts
    prereg_bytes = _read_bytes_guarded("docs/PREREGISTRO_v1.2_USA.json")
    prereg_sha_actual = _sha256_bytes(prereg_bytes)
    prereg_sha_sidecar = _parse_sha256_sidecar("docs/PREREGISTRO_v1.2_USA.sha256")
    prereg = json.loads(prereg_bytes.decode("utf-8"))

    rec_3a_bytes = _read_bytes_guarded(
        "reports/gate3_stage1_usa/chamber_3a/3a_execution_receipt.json"
    )
    rec_3a_sha_actual = _sha256_bytes(rec_3a_bytes)
    rec_3a_sha_sidecar = _parse_sha256_sidecar(
        "reports/gate3_stage1_usa/chamber_3a/3a_execution_receipt.sha256"
    )
    rec_3a = json.loads(rec_3a_bytes.decode("utf-8"))

    fdr_bytes = _read_bytes_guarded(
        "reports/gate3_stage1_usa/chamber_3a/3a_fdr_ledger.json"
    )
    fdr_sha_actual = _sha256_bytes(fdr_bytes)
    fdr = json.loads(fdr_bytes.decode("utf-8"))

    verdicts_bytes = _read_bytes_guarded(
        "reports/gate3_stage1_usa/chamber_3a/3a_manifesto_verdicts.json"
    )
    verdicts_sha_actual = _sha256_bytes(verdicts_bytes)
    verdicts = json.loads(verdicts_bytes.decode("utf-8"))

    spells_bytes = _read_bytes_guarded(
        "reports/gate3_stage1_usa/chamber_3a/3a_spell_results.json"
    )
    spells_sha_actual = _sha256_bytes(spells_bytes)
    spells_doc = json.loads(spells_bytes.decode("utf-8"))

    scan_3b_bytes = _read_bytes_guarded(
        "reports/gate3_stage1_usa/chamber_3b/3b_emergence_scan.json"
    )
    scan_3b_sha_actual = _sha256_bytes(scan_3b_bytes)
    scan_3b_sha_sidecar = _parse_sha256_sidecar(
        "reports/gate3_stage1_usa/chamber_3b/3b_emergence_scan.sha256"
    )
    scan_3b = json.loads(scan_3b_bytes.decode("utf-8"))

    pre_seal = _read_json_guarded(
        "reports/data_steward/artifacts/pre_seal_audit_stage1_usa.json"
    )

    # 2. Cryptographic & vault isolation checks
    expected_sub = rec_3a["artifact_sha256"]
    hash_checks = {
        "prereg_matches_sidecar": prereg_sha_actual == prereg_sha_sidecar,
        "prereg_matches_3a_receipt": prereg_sha_actual == rec_3a["prereg_sha256"],
        "prereg_matches_3a_verdicts": prereg_sha_actual == verdicts["prereg_sha256"],
        "prereg_sha256": prereg_sha_actual,
        "3a_receipt_matches_sidecar": rec_3a_sha_actual == rec_3a_sha_sidecar,
        "3a_receipt_matches_3b_verified_anchor": (
            rec_3a_sha_actual == scan_3b["verified_3a_receipt_sha256"]
        ),
        "3a_receipt_sha256": rec_3a_sha_actual,
        "3a_fdr_ledger_matches_receipt": (
            fdr_sha_actual == expected_sub["3a_fdr_ledger.json"]
        ),
        "3a_fdr_ledger_sha256": fdr_sha_actual,
        "3a_manifesto_verdicts_matches_receipt": (
            verdicts_sha_actual == expected_sub["3a_manifesto_verdicts.json"]
        ),
        "3a_manifesto_verdicts_sha256": verdicts_sha_actual,
        "3a_spell_results_matches_receipt": (
            spells_sha_actual == expected_sub["3a_spell_results.json"]
        ),
        "3a_spell_results_sha256": spells_sha_actual,
        "3b_emergence_scan_matches_sidecar": (
            scan_3b_sha_actual == scan_3b_sha_sidecar
        ),
        "3b_emergence_scan_sha256": scan_3b_sha_actual,
    }
    assert all(
        v for k, v in hash_checks.items() if isinstance(v, bool)
    ), f"Hash mismatch detected: {hash_checks}"

    opened_rc = rec_3a["vault_audit"]["opened_relpaths"]
    opened_r2 = rec_3a["vault_audit"]["opened_r2_relpaths"]
    all_opened_vault = opened_rc + opened_r2
    non_usa_paths = [
        p
        for p in all_opened_vault
        if not p.startswith("data/canonical/by_country/USA/")
    ]
    agg_paths = [p for p in all_opened_vault if "aggregates" in p]
    s1dev_slice_paths = [
        p for p in all_opened_vault if "s1_dev" in p or "s1_long_dev" in p
    ]

    vault_isolation = {
        "3a_non_usa_files_opened_count": rec_3a["non_usa_files_opened_count"],
        "3a_vault_non_usa_files_opened_count": rec_3a["vault_audit"][
            "non_usa_files_opened_count"
        ],
        "3b_non_usa_files_opened_count": scan_3b["non_usa_files_opened_count"],
        "gate2_slices_skipped_count": rec_3a["vault_audit"][
            "gate2_slices_skipped_count"
        ],
        "usa_files_opened_count": rec_3a["vault_audit"]["usa_files_opened_count"],
        "opened_rc_count": len(opened_rc),
        "opened_r2_count": len(opened_r2),
        "non_usa_paths_found_in_lists": len(non_usa_paths),
        "aggregate_paths_found_in_lists": len(agg_paths),
        "gate2_slice_paths_found_in_lists": len(s1dev_slice_paths),
        "scope_3a": rec_3a["scope"],
        "scope_3b": scan_3b["scope"],
        "stage_id_3a": rec_3a["stage_id"],
        "stage_id_3b": scan_3b["stage_id"],
    }

    # 3. Independent BH-FDR verification & R2 exclusion audit
    by_uid = fdr["by_uid"]
    r2_uids_in_fdr = [
        uid
        for uid, rec in by_uid.items()
        if "_R2_" in uid or "_R2_" in str(rec.get("spell_id", ""))
    ]

    fdr_pool_summary: dict[str, Any] = {}
    max_bh_abs_diff = 0.0
    for pool_name, fam_dict in fdr["pools"].items():
        fdr_pool_summary[pool_name] = {}
        for fam_id, fam_block in fam_dict.items():
            tests = fam_block["tests"]
            p_vals = [float(t["p_value_gsjs"]) for t in tests]
            recomputed_q = _bh_qvalues(p_vals)
            fam_max_diff = 0.0
            for t, rq in zip(tests, recomputed_q):
                diff = abs(float(t["q_value_bh"]) - rq)
                fam_max_diff = max(fam_max_diff, diff)
                max_bh_abs_diff = max(max_bh_abs_diff, diff)
            min_p = min(p_vals) if p_vals else None
            min_q = (
                min(float(t["q_value_bh"]) for t in tests) if tests else None
            )
            fdr_pool_summary[pool_name][fam_id] = {
                "m_tests": fam_block["m_tests"],
                "actual_len": len(tests),
                "n_confirmed": fam_block["n_confirmed"],
                "min_p_gsjs": round(min_p, 6) if min_p is not None else None,
                "min_q_bh": round(min_q, 6) if min_q is not None else None,
                "max_q_recomputation_abs_diff": round(fam_max_diff, 8),
                "top_hits": [
                    {
                        "uid": t["hypothesis_uid"],
                        "family_name": t["family_name"],
                        "p_value_gsjs": t["p_value_gsjs"],
                        "q_value_bh": t["q_value_bh"],
                        "structural_gates_passed_gsjs": t[
                            "structural_gates_passed_gsjs"
                        ],
                        "confirmed_mean_se2": t["confirmed_mean_se2"],
                        "epistemic_status": t["epistemic_status"],
                    }
                    for t in sorted(tests, key=lambda x: float(x["p_value_gsjs"]))[:4]
                ],
            }

    # 4. Verify SAFEGUARD-1, SAFEGUARD-2, SAFEGUARD-3
    spells_by_family = {s["family"]: s for s in spells_doc["spells"]}

    f8_spell = spells_by_family["USA_EXEC_APPROVAL_QUARTERLY"]
    f1_spell = spells_by_family["USA_EXEC_COMPETITION_BIENNIAL"]
    f10b_spell = spells_by_family["USA_ANES_PARTY_AFFECT_LIKES"]
    f10_spell = spells_by_family["USA_ANES_AFFECT_BIENNIAL"]

    underpowered_fams = [
        u["family_name"] for u in fdr["underpowered_registry"]
    ]
    underpowered_fdr_targets = sorted(
        {u["fdr_family"] for u in fdr["underpowered_registry"]}
    )

    # Check active presence of F9, F10, F10b, VPARTY_ELECTION outside F1
    active_outside_f1: dict[str, list[str]] = {fn: [] for fn in underpowered_fams}
    for pool_name, fam_dict in fdr["pools"].items():
        for fam_id, fam_block in fam_dict.items():
            for t in fam_block["tests"]:
                fn = t["family_name"]
                if fn in active_outside_f1:
                    active_outside_f1[fn].append(f"{pool_name}::{fam_id}::{t['hypothesis_uid']}")

    pre_seal_contracts_sha = pre_seal["prereg_stage1_handoff_audit"][
        "gate3_contracts_sha256"
    ]
    pre_seal_f10b_mismatches = pre_seal["prereg_stage1_handoff_audit"][
        "contract_vs_splits_manifest_mismatches"
    ]

    safeguards_audit = {
        "SAFEGUARD_1_W_F8_PARITY": {
            "present_in_manifesto_verdicts": "W-F8-PARITY"
            in verdicts.get("interpretive_safeguards", {}),
            "plane_registry_v12_mutated": verdicts["interpretive_safeguards"][
                "W-F8-PARITY"
            ]["plane_registry_v12_mutated"],
            "f8_spell_note_attached": bool(
                f8_spell.get("interpretive_safeguard_note")
            ),
            "f1_spell_note_attached": bool(
                f1_spell.get("interpretive_safeguard_note")
            ),
            "3b6_evaluated": scan_3b["module_3b6_w_f8_parity_exploration"][
                "evaluated"
            ],
            "3b6_epistemic_class": scan_3b[
                "module_3b6_w_f8_parity_exploration"
            ]["epistemic_class"],
            "3b6_primary_cancelled_lz": scan_3b[
                "module_3b6_w_f8_parity_exploration"
            ]["primary_cancelled_lz"],
            "3b6_primary_cancelled_chirality_p": scan_3b[
                "module_3b6_w_f8_parity_exploration"
            ]["primary_cancelled_chirality_p"],
            "3b6_homogeneous_signed_approval_lz": scan_3b[
                "module_3b6_w_f8_parity_exploration"
            ]["homogeneous_signed_approval_lz"],
            "3b6_homogeneous_signed_approval_chirality_p": scan_3b[
                "module_3b6_w_f8_parity_exploration"
            ]["homogeneous_signed_approval_chirality_p"],
        },
        "SAFEGUARD_2_F10B_METADATA": {
            "pre_seal_contracts_sha256": pre_seal_contracts_sha,
            "pre_seal_detected_mismatches": pre_seal_f10b_mismatches,
            "sealed_3a_contracts_sha256": rec_3a["contracts_sha256"],
            "contracts_updated_without_prereg_mutation": (
                rec_3a["contracts_sha256"] != pre_seal_contracts_sha
                and rec_3a["prereg_sha256"] == prereg_sha_actual
            ),
            "f10b_loaded_clock_type": f10b_spell["clock_type"],
            "f10b_n_obs": f10b_spell["n_obs"],
            "f10b_year_bounds": [
                f10b_spell["year_start"],
                f10b_spell["year_end"],
            ],
            "f10b_plane_id": f10b_spell["plane_id"],
        },
        "SAFEGUARD_3_F1_ONLY_ROUTING": {
            "safeguard3_f1_only_enforced_flag": fdr[
                "safeguard3_f1_only_enforced"
            ],
            "underpowered_count": fdr["underpowered_count"],
            "underpowered_families": underpowered_fams,
            "underpowered_fdr_families_targeted": underpowered_fdr_targets,
            "active_tests_retained_outside_f1": active_outside_f1,
        },
        "SENSITIVITY_R2_EXCLUSION": {
            "r2_uids_in_fdr_ledger_count": len(r2_uids_in_fdr),
            "r2_spells_audited_in_spell_results_count": len(
                spells_doc["sensitivity_r2_audit"]
            ),
            "r2_positive_detections_descriptive": [
                r
                for r in spells_doc["sensitivity_r2_audit"]
                if r["cycle_detected_gsjs"] or r["horseshoe_detected_gsjs"]
            ],
        },
    }

    # 5. Audit all 18 RC spells in detail
    rc_spell_matrix = []
    for s in spells_doc["spells"]:
        g = s["gsjs"]
        m2 = s["mean_se2"]
        geom = g["geometry"]
        gls = g["gls"]
        ws = g["wsindy"]
        cont = s["continuation_1996"]
        h1d_f = s["h1d_full"]
        h1d_o = s["h1d_post1995_oos"]
        rc_spell_matrix.append(
            {
                "family": s["family"],
                "tensor_id": s["tensor_id"],
                "clock_type": s["clock_type"],
                "design_id": s["design_id"],
                "n_obs": s["n_obs"],
                "years": [s["year_start"], s["year_end"]],
                "span_yr": round(float(s["span_yr"]), 4),
                "pair_mode": s["pair_mode"],
                "plane_id": s["plane_id"],
                "f1_uid": s["f1_uid"],
                "f1_epistemic_status": s["f1_epistemic_status"],
                "f1_confirmed_g3": s["f1_confirmed_g3"],
                "f1_q_value_bh": s["f1_q_value_bh"],
                "structural_gates_f1": s["structural_gates_f1"],
                "confirmed_mean_se2_f1": s["confirmed_mean_se2_f1"],
                "gsjs_primary_verdict": g["primary_verdict"],
                "gsjs_cycle_detected_stage1_b199": g["cycle_detected"],
                "gls_p_stage1_b199": round(float(gls["p_value"]), 5),
                "p_gls_bc": s["p_gls_bc"],
                "t_gls_yr": round(float(gls["peak_period_yr"]), 4),
                "r_cycles_in_span": round(float(gls["r_cycles_in_span"]), 4),
                "t_ode_yr": (
                    round(float(g["orbital_period_yr"]), 4)
                    if g.get("orbital_period_yr") is not None
                    else None
                ),
                "period_ratio_gls_vs_ode": g.get("period_ratio_gls_vs_ode"),
                "components_stage1": g["components"],
                "chirality_p_stage1": round(
                    float(geom["chirality_2d_p_value"]), 5
                ),
                "p_chirality_bc": s["p_chirality_bc"],
                "lz_trap_conjugate": round(
                    float(geom["lz_trap_conjugate"]), 5
                ),
                "lz_trap_observed_xy": round(
                    float(geom["lz_trap_observed_xy"]), 5
                ),
                "winding_turns_conjugate": round(
                    float(geom["winding_turns_conjugate"]), 4
                ),
                "spline_df_eff": geom["spline_df_eff"],
                "eta_gsjs_by_ch": g["noise_profile"]["eta_by_ch"],
                "wsindy_status": ws["status"],
                "wsindy_bag_prob_complex": ws.get("bag_prob_complex"),
                "wsindy_selected_library": ws.get("selected_library"),
                "mean_se2_cycle_detected": m2["cycle_detected"],
                "mean_se2_chirality_detected": m2["chirality_detected"],
                "mean_se2_verdict_h1a": m2["verdict_h1a"],
                "pessimistic_not_robust_flag": g["flags"][
                    "pessimistic_not_robust"
                ],
                "below_detectability_frontier_flag": g["flags"][
                    "below_detectability_frontier"
                ],
                "continuation_1996": cont,
                "h1d_full": h1d_f,
                "h1d_post1995_oos": h1d_o,
            }
        )

    # 6. Detailed inspection of Q1, Q4, Q5 (all 16 F3 tests), and H1d (all 6+3 F4 tests)
    f3_tests = fdr["pools"]["CONTINUATION_S1_FULL"]["F3"]["tests"]
    f4_full_tests = fdr["pools"]["CONTINUATION_S1_FULL"]["F4"]["tests"]
    f4_oos_tests = fdr["pools"]["PRIMARY_BLIND"]["F4"]["tests"]
    f2_full_tests = fdr["pools"]["CONTINUATION_S1_FULL"]["F2"]["tests"]
    f2_oos_tests = fdr["pools"]["PRIMARY_BLIND"]["F2"]["tests"]

    # Check Q5 records inside manifesto_verdicts if present
    q5_block = verdicts["questions"]["Q5"]
    q5_all_keys = sorted(q5_block.keys())

    # Compare <=1995 Gate 2 calibration (from our own pre_seal_audit_stage1_usa.json)
    # against full Stage 1 [t0..2025] for key families (F2b, F4, F5, F8, F10b)
    cal_audit = pre_seal["usa_calibration_and_symmetry_audit"]
    f2b_full = spells_by_family["USA_VOTEVIEW_TRIFECTA_BIENNIAL"]
    f4_full = spells_by_family["USA_MACRO_POLITY_ANNUAL"]
    f5_full = spells_by_family["USA_MOOD_QUARTERLY"]
    le1995_vs_full_comparison = {
        "F2b_USA_VOTEVIEW_TRIFECTA_BIENNIAL": {
            "le1995": cal_audit["f2b_trifecta_summary"],
            "full_1933_2025": {
                "n_obs": f2b_full["n_obs"],
                "t_gls_yr": round(float(f2b_full["gsjs"]["gls"]["peak_period_yr"]), 4),
                "gls_p_stage1_b199": round(float(f2b_full["gsjs"]["gls"]["p_value"]), 5),
                "p_gls_bc_b4999": f2b_full["p_gls_bc"],
                "t_ode_yr": round(float(f2b_full["gsjs"]["orbital_period_yr"]), 4),
                "bag_prob_complex": f2b_full["gsjs"]["wsindy"]["bag_prob_complex"],
                "lz_trap_conjugate": round(float(f2b_full["gsjs"]["geometry"]["lz_trap_conjugate"]), 5),
                "winding_turns_conjugate": round(float(f2b_full["gsjs"]["geometry"]["winding_turns_conjugate"]), 4),
                "structural_gates_f1": f2b_full["structural_gates_f1"],
                "confirmed_mean_se2_f1": f2b_full["confirmed_mean_se2_f1"],
                "f1_q_value_bh": f2b_full["f1_q_value_bh"],
                "f1_confirmed_g3": f2b_full["f1_confirmed_g3"],
                "oos_1996_2025_phase_cos": f2b_full["continuation_1996"].get("cos_oos"),
                "oos_1996_2025_phase_p_bc": f2b_full["continuation_1996"].get("p_bc"),
            },
        },
        "F8_USA_EXEC_APPROVAL_QUARTERLY": {
            "le1995_1945_1995": {
                "n_obs": cal_audit["f4_f5_f8_conjugate_forensics"]["USA_EXEC_APPROVAL_QUARTERLY"]["n_obs"],
                "raw_lz_total": cal_audit["f4_f5_f8_conjugate_forensics"]["USA_EXEC_APPROVAL_QUARTERLY"]["lz_total"],
                "signed_counterfactual_lz": cal_audit["f4_f5_f8_conjugate_forensics"]["USA_EXEC_APPROVAL_QUARTERLY"]["parity_counterfactual_partisan_signed_approval"]["lz_trap_observed_xy"],
                "signed_counterfactual_chir_p": cal_audit["f4_f5_f8_conjugate_forensics"]["USA_EXEC_APPROVAL_QUARTERLY"]["parity_counterfactual_partisan_signed_approval"]["chirality_2d_p_value"],
            },
            "full_1945_2025_3b6": scan_3b["module_3b6_w_f8_parity_exploration"],
        },
        "F10_vs_F10b_ANES": {
            "F10_digital_1978_2024": {
                "n_obs": f10_spell["n_obs"],
                "design_id": f10_spell["design_id"],
                "eta_gsjs": f10_spell["gsjs"]["noise_profile"]["eta_by_ch"],
                "spline_df_eff": f10_spell["gsjs"]["geometry"]["spline_df_eff"],
                "q5_gamma": verdicts["questions"]["Q5"]["f10_digital_era_1978_2024_records"][0]["gamma_d2p_di2"],
                "q5_lind_mehlum": verdicts["questions"]["Q5"]["f10_digital_era_1978_2024_records"][0]["lind_mehlum_two_poles"],
                "q5_p_bc": verdicts["questions"]["Q5"]["f10_digital_era_1978_2024_records"][0]["p_bc"],
                "h1d_tau": f10_spell["h1d_full"]["tau_re_lambda_2d"],
                "h1d_p_bc": f10_spell["h1d_full"]["p_bc"],
            },
            "F10b_historical_1952_2004": {
                "le1995_calibration": cal_audit["f10b_anes_likes_summary"],
                "n_obs": f10b_spell["n_obs"],
                "design_id": f10b_spell["design_id"],
                "eta_gsjs": f10b_spell["gsjs"]["noise_profile"]["eta_by_ch"],
                "spline_df_eff": f10b_spell["gsjs"]["geometry"]["spline_df_eff"],
                "q5_gamma": verdicts["questions"]["Q5"]["f10b_historical_1952_2004_records"][0]["gamma_d2p_di2"],
                "q5_lind_mehlum": verdicts["questions"]["Q5"]["f10b_historical_1952_2004_records"][0]["lind_mehlum_two_poles"],
                "q5_p_bc": verdicts["questions"]["Q5"]["f10b_historical_1952_2004_records"][0]["p_bc"],
                "h1d_tau": f10b_spell["h1d_full"]["tau_re_lambda_2d"],
                "h1d_p_bc": f10b_spell["h1d_full"]["p_bc"],
                "h1d_mc_b_used": f10b_spell["h1d_full"]["mc_b_used"],
            },
        },
        "F4_and_F5_conjugate_mood": {
            "F4_USA_MACRO_POLITY_ANNUAL_1953_2025": {
                "n_obs": f4_full["n_obs"],
                "t_gls_yr": round(float(f4_full["gsjs"]["gls"]["peak_period_yr"]), 4),
                "p_gls_bc": f4_full["p_gls_bc"],
                "t_ode_yr": round(float(f4_full["gsjs"]["orbital_period_yr"]), 4),
                "p_chirality_bc": f4_full["p_chirality_bc"],
                "chirality_p_stage1": round(float(f4_full["gsjs"]["geometry"]["chirality_2d_p_value"]), 5),
                "lz_xy": round(float(f4_full["gsjs"]["geometry"]["lz_trap_observed_xy"]), 5),
            },
            "F5_USA_MOOD_QUARTERLY_1958_2024": {
                "n_obs": f5_full["n_obs"],
                "t_gls_yr": round(float(f5_full["gsjs"]["gls"]["peak_period_yr"]), 4),
                "p_gls_bc": f5_full["p_gls_bc"],
                "t_ode_yr": round(float(f5_full["gsjs"]["orbital_period_yr"]), 4),
                "p_chirality_bc": f5_full["p_chirality_bc"],
                "chirality_p_stage1": round(float(f5_full["gsjs"]["geometry"]["chirality_2d_p_value"]), 5),
                "lz_xy": round(float(f5_full["gsjs"]["geometry"]["lz_trap_observed_xy"]), 5),
            },
        },
    }

    # Extract all 3B module summaries
    scan_3b_summary = {
        "module_3b1_cross_couplings": scan_3b["module_3b1_cross_couplings"],
        "module_3b2_divided_gov_and_shocks": scan_3b[
            "module_3b2_divided_gov_and_shocks"
        ],
        "module_3b3_dim1_dim2_realignment": scan_3b[
            "module_3b3_dim1_dim2_realignment"
        ],
        "module_3b4_pelt_bic_changepoints": scan_3b[
            "module_3b4_pelt_bic_changepoints"
        ],
        "module_3b5_outlier_dates": scan_3b["module_3b5_outlier_dates"],
        "module_3b6_w_f8_parity": scan_3b[
            "module_3b6_w_f8_parity_exploration"
        ],
        "top_level_keys": sorted(scan_3b.keys()),
    }

    payload = {
        "schema": "data_steward_stage1_ecosystem_audit_v1.0",
        "blindness_and_isolation_attestation": {
            "only_allowed_files_read": True,
            "opened_relpaths_by_auditor": sorted(set(OPENED_RELPATHS_LOG)),
            "data_dir_files_accessed_count": 0,
            "3b_emergent_hypotheses_accessed": False,
            "chamber_3c_accessed": False,
            "git_commits_executed": 0,
        },
        "cryptographic_integrity": hash_checks,
        "vault_isolation": vault_isolation,
        "bh_fdr_independent_audit": {
            "max_q_recomputation_abs_diff": round(max_bh_abs_diff, 8),
            "exact_bh_match_within_1e5": max_bh_abs_diff <= 1e-5,
            "pools": fdr_pool_summary,
        },
        "safeguards_and_hygiene_audit": safeguards_audit,
        "manifesto_questions_coherence": {
            "Q1_USA": verdicts["questions"]["Q1"],
            "Q2_GLOBAL": verdicts["questions"]["Q2"],
            "Q3_ESP_COL": verdicts["questions"]["Q3"],
            "Q4_USA": verdicts["questions"]["Q4"],
            "Q5_USA_keys": q5_all_keys,
            "Q5_USA_summary": {
                k: v
                for k, v in q5_block.items()
                if not isinstance(v, list)
            },
            "Q5_F3_all_16_tests": f3_tests,
            "H1b_F2_full_tests": f2_full_tests,
            "H1b_F2_oos_tests": f2_oos_tests,
            "H1d_F4_full_6_tests": f4_full_tests,
            "H1d_F4_oos_3_tests": f4_oos_tests,
        },
        "rc_18_spells_diagnostic_matrix": rc_spell_matrix,
        "le1995_vs_full_trajectory_comparison": le1995_vs_full_comparison,
        "chamber_3b_scan_summary": scan_3b_summary,
    }

    _assert_finite(payload)
    out_path = (
        REPO_ROOT
        / "reports"
        / "data_steward"
        / "artifacts"
        / "audit_ecosystem_for_v2_0.json"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_txt = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    out_path.write_text(out_txt, encoding="utf-8")
    out_sha = _sha256_bytes(out_path.read_bytes())

    print(f"OK: wrote {out_path.relative_to(REPO_ROOT)} (sha256={out_sha})")
    print(f"Max BH-FDR recomputation diff: {max_bh_abs_diff:.8f}")
    print(f"3B top-level keys: {scan_3b_summary['top_level_keys']}")
    print(f"Q5 keys: {q5_all_keys}")


if __name__ == "__main__":
    main()
