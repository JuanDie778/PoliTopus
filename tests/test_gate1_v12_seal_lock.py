"""Tests de candados de prerregistro (v1 deshabilitado + v1.2 protegido por hash), Red Team G2 11/11 e invariancia."""

from __future__ import annotations

from pathlib import Path

import pytest

from etl.core.canonical_diff import (
    compute_canonical_diff_against_snapshot,
    compute_v11_to_v12_canonical_diff,
)
from politopus.io_utils import sha256_file
from politopus.runners.redteam_gate2 import run_gate2_redteam
from politopus.runners.seal_prereg import (
    FROZEN_ENGINE_MODULES,
    PreregSealError,
    seal_preregistro_v1,
    seal_preregistro_v12,
    verify_preregistro_v12,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_preregistro_sealed_verified_and_locks_block_unauthorized_seal() -> None:
    import json

    assert not (REPO_ROOT / "docs" / "PREREGISTRO_v1.json").exists()
    assert not (REPO_ROOT / "docs" / "PREREGISTRO_v1.sha256").exists()

    sealed_json = REPO_ROOT / "docs" / "PREREGISTRO_v1.2_USA.json"
    sealed_sha = REPO_ROOT / "docs" / "PREREGISTRO_v1.2_USA.sha256"
    assert sealed_json.is_file() and sealed_sha.is_file()
    ver = verify_preregistro_v12(project_root=REPO_ROOT)
    assert ver["verified"] is True
    assert ver["sha256"] == sha256_file(sealed_json)

    draft_json = REPO_ROOT / "reports" / "gate2" / "v1_2" / "preregistro_v1_2_usa_draft.json"
    draft_md = REPO_ROOT / "reports" / "gate2" / "v1_2" / "preregistro_v1_2_usa_draft.md"
    assert draft_json.is_file() and draft_md.is_file()
    assert sha256_file(draft_json) == ver["sha256"]

    payload = json.loads(sealed_json.read_text(encoding="utf-8"))

    # R-G2-2: 16 módulos politopus/*.py congelados con SHA-256
    fe = payload["anchors"]["frozen_engine_sha256"]
    assert len(FROZEN_ENGINE_MODULES) == 16
    assert set(fe.keys()) == set(FROZEN_ENGINE_MODULES)
    for rel, expected_sha in fe.items():
        assert sha256_file(REPO_ROOT / rel) == expected_sha

    # R-G2-1: Protocolo Monte Carlo Besag-Clifford
    mc = payload["gate3_analysis_plan"]["monte_carlo_protocol"]
    assert mc["mode"] == "besag_clifford_two_stage"
    assert mc["b_base"] == 999
    assert mc["b_max"] == 4999
    assert mc["escalation_p_threshold"] == 0.05
    assert mc["escalation_max_hits_stage1"] == 49
    assert mc["min_resolvable_p"] == 0.0002

    # R-G2-6 + D1/D3/D4/D5: Oleada v1.2b_anes, F10/F10b selladas, F11 NOT_SEALED_IN_PREREG y pools
    aw = payload["gate3_analysis_plan"]["active_wave_and_pools"]
    assert aw["active_wave"] == "v1.2b_anes"
    assert "USA_ANES_AFFECT_BIENNIAL" in aw["sealed_families"]
    assert "USA_ANES_PARTY_AFFECT_LIKES" in aw["sealed_families"]
    assert aw["conditional_family_status"]["F10"]["status"] == "SEALED_IN_PREREG"
    assert aw["conditional_family_status"]["F10b"]["status"] == "SEALED_IN_PREREG"
    assert aw["conditional_family_status"]["F11"]["status"] == "NOT_SEALED_IN_PREREG"
    assert aw["epistemic_pools_d4"]["pools"] == ["PRIMARY_BLIND", "CONTINUATION_S1_FULL"]
    assert aw["ex_ante_power_filter_d1"]["gsjs_sensitivity_min"] == 0.85
    assert aw["h1c_q5_hierarchy_d3"]["decision"] == "D3=A"
    assert aw["q4_dual_arm_d5"]["fdr_subfamily"] == "F1_Q4"

    # R-G2-7: stage_contract Stage 1 USA Pilot
    sc = payload["stage_contract"]
    assert sc["stage_id"] == "STAGE1_USA_PILOT"
    assert sc["cli_scope_required"] == "usa-only"
    assert sc["allowed_countries"] == ["USA"]
    assert sc["allow_aggregates"] is False
    assert sc["active_questions"] == ["Q1_USA", "Q4_USA", "Q5_USA", "H1d_USA"]
    assert sc["deferred_questions"] == ["Q2_GLOBAL", "Q3_ESP_COL"]

    with pytest.raises(PreregSealError, match="superseded by v1.2"):
        seal_preregistro_v1(project_root=REPO_ROOT)

    with pytest.raises(PreregSealError):
        seal_preregistro_v12(project_root=REPO_ROOT, authorize_draft_sha="")

    with pytest.raises(PreregSealError):
        seal_preregistro_v12(project_root=REPO_ROOT, authorize_draft_sha="0" * 64)

    assert verify_preregistro_v12(project_root=REPO_ROOT)["sha256"] == ver["sha256"]


def test_gate2_redteam_v1_and_v12_plus_array_invariance() -> None:
    rt_v1 = run_gate2_redteam(target="v1", project_root=REPO_ROOT, write_report=False)
    assert rt_v1["verdict"] == "PASS_ZERO_LEAKS"
    assert rt_v1["blocked_count"] == rt_v1["total_vectors"] == 8

    rt_v12 = run_gate2_redteam(target="v1.2", project_root=REPO_ROOT, write_report=False)
    assert rt_v12["verdict"] == "PASS_ZERO_LEAKS"
    assert rt_v12["blocked_count"] == rt_v12["total_vectors"] == 11

    diff_v11 = compute_v11_to_v12_canonical_diff(
        project_root=REPO_ROOT,
        base_v11_dir=REPO_ROOT / "reports" / "gate1_audit" / "v1_1",
        strict_s1_dev=True,
    )
    assert diff_v11["s1_dev_16_bit_for_bit_array_identical"] is True
    assert diff_v11["s1_dev_legacy_count_v12a"] == 16

    diff_v12a = compute_canonical_diff_against_snapshot(
        project_root=REPO_ROOT,
        base_dir=REPO_ROOT / "reports" / "gate1_audit" / "v1_2a",
        strict_s1_dev=True,
        strict_zero_modified_or_removed=True,
    )
    assert diff_v12a["all_base_npz_bit_for_bit_array_identical"] is True
    assert diff_v12a["common_identical_arrays_count"] == 370
