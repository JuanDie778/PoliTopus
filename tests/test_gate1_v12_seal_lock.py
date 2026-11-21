"""Tests de cierre Fase E (Gate 1 v1.2a): candado anti-deriva de PREREGISTRO_v1, Red Team G2 en memoria e invariancia S1_DEV."""

from __future__ import annotations

from pathlib import Path

import pytest

from etl.core.canonical_diff import compute_v11_to_v12_canonical_diff
from politopus.runners.redteam_gate2 import run_gate2_redteam
from politopus.runners.seal_prereg import PreregSealError, seal_preregistro_v1

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_preregistro_not_sealed_and_drift_lock_blocks_seal() -> None:
    prereg_json = REPO_ROOT / "docs" / "PREREGISTRO_v1.json"
    prereg_sha = REPO_ROOT / "docs" / "PREREGISTRO_v1.sha256"
    assert not prereg_json.exists()
    assert not prereg_sha.exists()

    with pytest.raises(PreregSealError, match="Candado anti-deriva activo"):
        seal_preregistro_v1(project_root=REPO_ROOT)

    assert not prereg_json.exists()
    assert not prereg_sha.exists()


def test_gate2_redteam_in_memory_and_s1_dev_16_array_invariance() -> None:
    rt_g2 = run_gate2_redteam(project_root=REPO_ROOT, write_report=False)
    assert rt_g2["verdict"] == "PASS_ZERO_LEAKS"
    assert rt_g2["blocked_count"] == rt_g2["total_vectors"] == 8

    diff_res = compute_v11_to_v12_canonical_diff(
        project_root=REPO_ROOT,
        base_v11_dir=REPO_ROOT / "reports" / "gate1_audit" / "v1_1",
        strict_s1_dev=True,
    )
    assert diff_res["s1_dev_16_bit_for_bit_array_identical"] is True
    assert diff_res["s1_dev_legacy_count_v12a"] == 16
    assert diff_res["common_modified_arrays_count"] == 0
