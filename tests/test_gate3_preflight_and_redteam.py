"""Certificación en seco de `preflight.py` y los 13 vectores Red Team (`G3-RT1..G3-RT13`, `0` datos reales)."""

from __future__ import annotations

from pathlib import Path
import shutil
import pytest

import etl.core.splits as splits_mod
from politopus.gate3.preflight import resolve_prereg_path, run_gate3_preflight
from politopus.gate3.redteam_gate3 import build_synthetic_tmp_project, run_gate3_redteam
from politopus.runners.run_gate3 import run_cli


def test_preflight_real_sealed_prereg_zero_npz_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    opened_gates: list[str] = []

    orig_load = splits_mod.load_for_gate

    def _spy_load(gate: str, artifact_path: Path, *args, **kwargs):  # type: ignore[no-untyped-def]
        opened_gates.append(str(artifact_path))
        return orig_load(gate, artifact_path, *args, **kwargs)

    monkeypatch.setattr(splits_mod, "load_for_gate", _spy_load)

    ctx = run_gate3_preflight(repo_root, scope="usa-only")
    assert ctx.stage_id == "STAGE1_USA_PILOT"
    assert ctx.frozen_modules_verified == 16
    assert ctx.prereg_sha256 == "ebc38cda8c043daa20706242bd796602ccd0bca0b65ad3ed0b367de07bfe22f7"
    assert ctx.active_wave == "v1.2b_anes"
    assert opened_gates == [], "Preflight no debe abrir ningún .npz ni .parquet."

    cli_res = run_cli(
        ["--prereg", "docs/PREREGISTRO_v1.2_USA.json", "--scope", "usa-only", "--preflight-only"],
        project_root=repo_root,
    )
    assert cli_res["status"] == "PASS"
    assert cli_res["npz_or_parquet_files_opened"] == 0
    assert opened_gates == []


def test_preflight_fallback_preregistro_v12_json_when_stage_matches(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    env = build_synthetic_tmp_project(tmp_path, repo_root)
    primary = env["prereg_path"]
    primary_sha = primary.with_suffix(".sha256")
    fallback = tmp_path / "docs" / "PREREGISTRO_v1.2.json"
    shutil.move(str(primary), str(fallback))
    sha_hex = primary_sha.read_text(encoding="utf-8").split()[0]
    primary_sha.unlink()
    fallback.with_suffix(".sha256").write_text(f"{sha_hex}  PREREGISTRO_v1.2.json\n", encoding="utf-8")

    resolved = resolve_prereg_path(tmp_path, scope="usa-only")
    assert resolved == fallback.resolve()
    ctx = run_gate3_preflight(tmp_path, scope="usa-only")
    assert ctx.stage_id == "STAGE1_USA_PILOT"


def test_redteam_13_of_13_vectors_pass_strictly_in_synthetic_tmp(monkeypatch: pytest.MonkeyPatch) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    real_canonical_dir = (repo_root / "data" / "canonical").resolve()
    real_access_violations: list[str] = []

    orig_load = splits_mod.load_for_gate

    def _guard_real_vault(gate: str, artifact_path: Path, *args, **kwargs):  # type: ignore[no-untyped-def]
        resolved = Path(artifact_path).resolve()
        if resolved.is_relative_to(real_canonical_dir):
            real_access_violations.append(str(resolved))
        return orig_load(gate, artifact_path, *args, **kwargs)

    monkeypatch.setattr(splits_mod, "load_for_gate", _guard_real_vault)

    rt = run_gate3_redteam(project_root=repo_root)
    assert rt["verdict"] == "PASS_ZERO_VIOLATIONS"
    assert rt["blocked_count"] == 13
    assert rt["total_vectors"] == 13
    assert rt["real_quarantined_files_accessed"] == 0
    assert [v["id"] for v in rt["vectors"]] == [f"G3-RT{i}" for i in range(1, 14)]
    assert real_access_violations == [], f"Red Team tocó datos reales: {real_access_violations}"
