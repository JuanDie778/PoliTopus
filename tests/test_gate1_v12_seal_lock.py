"""Tests de candados de prerregistro (v1 deshabilitado + v1.2 protegido por hash), Red Team G2 11/11 e invariancia."""

from __future__ import annotations

from pathlib import Path

import pytest

from etl.core.canonical_diff import (
    compute_canonical_diff_against_snapshot,
    compute_v11_to_v12_canonical_diff,
)
from politopus.runners.redteam_gate2 import run_gate2_redteam
from politopus.runners.seal_prereg import (
    PreregSealError,
    seal_preregistro_v1,
    seal_preregistro_v12,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_preregistro_not_sealed_and_locks_block_unauthorized_seal() -> None:
    assert list((REPO_ROOT / "docs").glob("PREREGISTRO_v1*")) == []

    with pytest.raises(PreregSealError, match="superseded by v1.2"):
        seal_preregistro_v1(project_root=REPO_ROOT)

    with pytest.raises(PreregSealError):
        seal_preregistro_v12(project_root=REPO_ROOT, authorize_draft_sha="")

    with pytest.raises(PreregSealError):
        seal_preregistro_v12(project_root=REPO_ROOT, authorize_draft_sha="0" * 64)

    assert list((REPO_ROOT / "docs").glob("PREREGISTRO_v1*")) == []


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
