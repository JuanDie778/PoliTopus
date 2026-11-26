"""Suite de pruebas Red Team (`RT-V3-01..RT-V3-14`), CLI en seco y E2E sintético para Física B `v3.0`."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from scripts.audit_level1_physics_b_44p import (
    SANDBOX_4_ISO3 as AUDIT_SANDBOX_4,
    VIRGIN_44_ISO3 as AUDIT_VIRGIN_44,
    classify_constitutional_stratum_v3,
)
from scripts.physics_b_v3 import (
    AUTHORIZED_LEVEL1_MANIFESTS_V3,
    CONSTITUTIONAL_STRATA_V3,
    DEFAULT_CABINET_PANEL_V2_RELPATH,
    DEFAULT_CALIBRATION_1000MC_RELPATH,
    DEFAULT_LEVEL1_AUDIT_RELPATH,
    DEFAULT_OUTPUT_V3_RELPATH,
    DEFAULT_PREREG_V3_RELPATH,
    DEFAULT_SPLITS_MANIFEST_V2_RELPATH,
    FROZEN_V3_CODE_MODULES,
    SANDBOX_4_EXCLUDED,
    SCHEMA_VERSION_V3,
    VIRGIN_44_ISO3,
    sha256_file_v3,
    write_sealed_json_v3,
)
from scripts.physics_b_v3.chamber_3a_v3 import run_chamber_3a_v3
from scripts.physics_b_v3.exceptions_v3 import (
    ConstructValidityErrorV3,
    MasterRunV3AlreadySealedError,
    OracleV3FPRViolationError,
    PreregV3SealError,
    ReportV3IntegrityError,
    SandboxContaminationErrorV3,
    SignMultiplicationBannedError,
    ZeroRetuningV3ViolationError,
)
from scripts.physics_b_v3.redteam_v3 import (
    build_synthetic_virgin_bundle_v3,
    run_physics_b_v3_redteam,
    verify_physics_b_v3_ast_isolation,
)
from scripts.physics_b_v3.report_builder_v3 import (
    compile_stage3_physics_b_report_v3,
    verify_chamber_3a_v3_seals,
)
from scripts.physics_b_v3.seal_prereg_v3 import (
    seal_preregistro_v30,
    validate_calibration_1000mc_v3,
    verify_preregistro_v30_seal,
)
from scripts.physics_b_v3.vault_loader_v3 import (
    LoadedPhysicsBV3VaultBundle,
    _build_parlgov_incumbent_vote_loss_v3,
    load_physics_b_v3_vault_bundle,
    project_step_forcing_to_grid_v3,
    validate_and_filter_cabinet_episode_v3,
)
from scripts.run_physics_b_v3 import build_arg_parser_v3, execute_cli_v3

ROOT = Path(__file__).resolve().parents[1]


def test_virgin_44_and_strata_exact_parity_with_level1_audit() -> None:
    assert SCHEMA_VERSION_V3 == "physics_b_v3.0.0"
    assert tuple(VIRGIN_44_ISO3) == tuple(AUDIT_VIRGIN_44)
    assert tuple(SANDBOX_4_EXCLUDED) == tuple(AUDIT_SANDBOX_4)
    assert len(VIRGIN_44_ISO3) == 44
    assert set(VIRGIN_44_ISO3).isdisjoint(set(SANDBOX_4_EXCLUDED))

    reconstructed = set()
    for stratum, isos in CONSTITUTIONAL_STRATA_V3.items():
        for iso in isos:
            assert classify_constitutional_stratum_v3(iso)["primary_stratum"] == stratum
            reconstructed.add(iso)
    assert reconstructed == set(VIRGIN_44_ISO3)


def test_full_14_vector_redteam_v3_passes_with_zero_virgin_files_opened() -> None:
    res = run_physics_b_v3_redteam(ROOT)
    assert res["total_vectors"] == 14
    assert res["passed_vectors"] == 14
    assert res["all_passed"] is True
    assert res["non_sandbox_files_opened_count"] == 0
    assert res["s2_oos_files_opened_count"] == 0
    ids = [v["id"] for v in res["vectors"]]
    assert ids == [f"RT-V3-{i:02d}" for i in range(1, 15)]


def test_ast_isolation_v3_scans_all_frozen_modules_zero_violations() -> None:
    ast_res = verify_physics_b_v3_ast_isolation(ROOT)
    assert ast_res["zero_violations"] is True, f"Violaciones AST: {ast_res['violations']}"
    assert ast_res["files_scanned"] == len(FROZEN_V3_CODE_MODULES)


def test_cli_dry_run_and_redteam_only_leave_stage3_unsealed_and_blind() -> None:
    """Tras el sellado y ejecución única de Stage 3, --dry-run y --redteam-only operan 100 % en seco y verifican sellos intactos."""
    dry = execute_cli_v3(["--project-root", str(ROOT), "--dry-run"])
    assert dry["mode"] == "DRY_RUN_CERTIFIED"
    assert dry["non_sandbox_files_opened_count"] == 0
    assert dry["s2_oos_files_opened_count"] == 0
    assert dry["stage3_v3_opened"] is False
    assert dry["preflight"]["status"] == "PREFLIGHT_V3_READY"
    assert dry["preflight"]["prereg_v3_sealed_on_disk"] is True
    assert dry["redteam"]["all_passed"] is True
    assert dry["redteam"]["passed_vectors"] == 14

    rt = execute_cli_v3(["--project-root", str(ROOT), "--redteam-only"])
    assert rt["all_passed"] is True
    assert rt["passed_vectors"] == 14

    # Subprocess smoke test
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "run_physics_b_v3.py"), "--redteam-only"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )
    assert proc.returncode == 0, proc.stderr
    parsed = json.loads(proc.stdout)
    assert parsed["passed_vectors"] == 14 and parsed["non_sandbox_files_opened_count"] == 0

    # Garantizar integridad criptográfica post-sello de Stage 3 v3.0 en el repositorio
    assert (ROOT / DEFAULT_PREREG_V3_RELPATH).is_file()
    assert (ROOT / DEFAULT_OUTPUT_V3_RELPATH / "INFORME_STAGE3_PHYSICS_B.md").is_file()
    assert verify_preregistro_v30_seal(ROOT)["verified"] is True
    seals_v3 = verify_chamber_3a_v3_seals(ROOT / DEFAULT_OUTPUT_V3_RELPATH)
    assert len(seals_v3["payloads"]) == 4


def test_seal_rejects_draft_overwrite_and_missing_human_confirmation(tmp_path: Path) -> None:
    with pytest.raises(PreregV3SealError):
        execute_cli_v3(
            ["--project-root", str(ROOT), "--prereg", str(tmp_path / "p.json"), "--seal-prereg-v3"]
        )

    with pytest.raises(PreregV3SealError):
        seal_preregistro_v30(
            ROOT, prereg_out_path=tmp_path / "PREREGISTRO_v3.0_DRAFT.json", confirm_human_seal=True
        )

    prereg_p = tmp_path / "PREREGISTRO_v3.0_PHYSICS_B.json"
    seal_preregistro_v30(ROOT, prereg_out_path=prereg_p, confirm_human_seal=True)
    # Re-sellar sobre archivo existente prohibido
    with pytest.raises(PreregV3SealError):
        seal_preregistro_v30(ROOT, prereg_out_path=prereg_p, confirm_human_seal=True)

    # Verificar borrador prohibido
    draft_p = tmp_path / "draft_prereg.json"
    draft_p.write_text("{}", encoding="utf-8")
    with pytest.raises(PreregV3SealError):
        verify_preregistro_v30_seal(ROOT, prereg_path=draft_p)


def test_synthetic_e2e_seal_3a_report_and_tamper_detection_in_tmp_path(tmp_path: Path) -> None:
    prereg_p = tmp_path / "PREREGISTRO_v3.0_PHYSICS_B.json"
    out_root = tmp_path / "stage3_synth"

    seal = seal_preregistro_v30(ROOT, prereg_out_path=prereg_p, confirm_human_seal=True)
    bundle = build_synthetic_virgin_bundle_v3(
        "P1_PHYSICS_B_MODERATE",
        seed=20261130,
        prereg_sha256=seal["sha256"],
        n_b1=8,
        n_b2_b3=8,
        n_b4=10,
        include_secondary_strong_signal=True,
    )
    res_3a = run_chamber_3a_v3(
        ROOT,
        prereg_path=prereg_p,
        output_root=out_root,
        n_boot=29,
        n_markov_sim=29,
        n_boot_ci=0,
        vault_bundle_override=bundle,
        redteam_passed_vectors=14,
    )
    assert res_3a["sealed"] is True
    assert res_3a["m_primary_endpoints"] == 6
    assert res_3a["hypothesis_verdicts"]["H_B4"] in {"CONFIRMADA", "REFUTADA"}

    verified_3a = verify_chamber_3a_v3_seals(out_root)
    assert len(verified_3a["hashes"]) == 4
    # COL 1958-1974 con sign=None, pact=False en bundle sintético (n_b4=10) debe haberse excluido incondicionalmente
    assert verified_3a["payloads"]["3a_v3_primary_panels.json"]["arm_H_B4"]["excluded_counts"]["anti_blair_window"] >= 1

    rep = compile_stage3_physics_b_report_v3(out_root)
    assert rep["compiled"] is True
    md_path = out_root / "INFORME_STAGE3_PHYSICS_B.md"
    sha_path = out_root / "INFORME_STAGE3_PHYSICS_B.sha256"
    assert md_path.is_file() and sha_path.is_file()
    md_bytes = md_path.read_bytes()
    assert b"\r\n" not in md_bytes
    md_txt = md_bytes.decode("utf-8")
    assert "Parte I" in md_txt and "Parte II" in md_txt and "Parte III" in md_txt and "Parte IV" in md_txt
    assert "BRAZO_EXPLORATORIO_SECUNDARIO_V3" in md_txt
    assert "NaN" not in md_txt and "Infinity" not in md_txt

    # Alterar 1 byte de un JSON sellado de 3A debe disparar ReportV3IntegrityError
    fdr_path = out_root / "chamber_3a" / "3a_v3_fdr_ledger.json"
    fdr_path.write_bytes(fdr_path.read_bytes() + b" ")
    with pytest.raises(ReportV3IntegrityError):
        compile_stage3_physics_b_report_v3(out_root)


def test_vault_loader_cabinet_filter_and_secondary_mood_sign_mult_ban(tmp_path: Path) -> None:
    # Sandbox row bloqueado si allow_drop_sandbox_rows=False y descartado si True
    esp_row = {
        "country_iso3": "ESP",
        "start_year": 1996,
        "episode_duration_yr": 4.0,
        "cabinet_ideology_bloc_sign": 1.0,
        "constitutional_pact_turnover": False,
    }
    with pytest.raises(SandboxContaminationErrorV3):
        validate_and_filter_cabinet_episode_v3(esp_row, allow_drop_sandbox_rows=False)
    kept_sb, reason_sb = validate_and_filter_cabinet_episode_v3(esp_row, allow_drop_sandbox_rows=True)
    assert kept_sb is None and reason_sb == "sandbox_excluded"

    # Anti-Blair COL 1966 con sign=None, pact=False -> excluido incondicionalmente
    col_fn_null = {
        "country_iso3": "COL",
        "start_year": 1966,
        "episode_duration_yr": 4.0,
        "cabinet_ideology_bloc_sign": None,
        "constitutional_pact_turnover": False,
    }
    k_col, r_col = validate_and_filter_cabinet_episode_v3(col_fn_null, allow_drop_sandbox_rows=False)
    assert k_col is None and r_col == "anti_blair_window"

    # Anti-Blair con signo finito -> ConstructValidityErrorV3
    with pytest.raises(ConstructValidityErrorV3):
        validate_and_filter_cabinet_episode_v3(
            {**col_fn_null, "cabinet_ideology_bloc_sign": -1.0}, allow_drop_sandbox_rows=True
        )

    # Serie secundaria Mood que intenta usar s(t)*raw_net -> SignMultiplicationBannedError
    prereg_p = tmp_path / "PREREGISTRO_v3.0_PHYSICS_B.json"
    seal = seal_preregistro_v30(ROOT, prereg_out_path=prereg_p, confirm_human_seal=True)
    base_b = build_synthetic_virgin_bundle_v3(
        "N1_MARKOV_MEMORYLESS", seed=9, prereg_sha256=seal["sha256"], n_b1=5, n_b2_b3=5, n_b4=6
    )
    bad_sec = dict(base_b.secondary_exploratory)
    bad_sec["native_p_odd_mood_series"] = (
        {
            "country_iso3": "DEU",
            "series_id": "BAD_SIGNED_EAD",
            "family": "EAD_DYAD_APPROVAL_QUARTERLY",
            "causal_class": "B",
            "is_native_p_odd": False,
            "s_times_raw_net_used": True,
            "t_years": np.linspace(1990.0, 2010.0, 80),
            "m_series": np.zeros(80),
            "u_forcing": np.ones(80),
        },
    )
    bad_bundle = LoadedPhysicsBV3VaultBundle(
        mode=base_b.mode,
        prereg_sha256=base_b.prereg_sha256,
        is_synthetic_override=True,
        h_b1_ead_wear_series=base_b.h_b1_ead_wear_series,
        h_b2_parl_elections=base_b.h_b2_parl_elections,
        h_b3_parl_votes=base_b.h_b3_parl_votes,
        h_b4_cabinet_episodes=base_b.h_b4_cabinet_episodes,
        secondary_exploratory=bad_sec,
        audit=base_b.audit,
    )
    with pytest.raises(SignMultiplicationBannedError):
        run_chamber_3a_v3(
            ROOT,
            prereg_path=prereg_p,
            output_root=tmp_path / "bad_mood_out",
            n_boot=9,
            n_markov_sim=9,
            n_boot_ci=0,
            vault_bundle_override=bad_bundle,
        )


def test_vault_loader_real_disk_pipeline_on_synthetic_tmp_repo(tmp_path: Path) -> None:
    """Ejercita el pipeline real de E/S de `vault_loader_v3.py` (.npz, .parquet, ParlGov CSV) sobre un repo 100 % sintético."""
    tmp_repo = tmp_path / "synth_repo"
    tmp_repo.mkdir()

    # 1. Copiar los 5 manifiestos Nivel 1 no-splits + calibración 1,000-MC + auditoría 44p
    for rel in (
        *AUTHORIZED_LEVEL1_MANIFESTS_V3,
        DEFAULT_CALIBRATION_1000MC_RELPATH,
        DEFAULT_LEVEL1_AUDIT_RELPATH,
    ):
        if rel == DEFAULT_SPLITS_MANIFEST_V2_RELPATH:
            continue
        dst = tmp_repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)

    def _write_synth_npz(
        rel: str,
        iso: str,
        family: str,
        channels: tuple[str, ...],
        t_years: np.ndarray,
        state_raw: np.ndarray,
        causal_class: str = "A",
    ) -> dict:
        out_p = tmp_repo / rel
        out_p.parent.mkdir(parents=True, exist_ok=True)
        meta = {
            "spell_id": out_p.stem,
            "country_iso3": iso,
            "tensor_family": family,
            "causal_class": causal_class,
            "channel_names": list(channels),
            "allowed_in_gate2": False,
            "split_visibility": "S2_OOS_AND_S3_MODERN_HOLDOUT",
            "quality": {"verdict": "APROBADO"},
        }
        np.savez(
            out_p,
            metadata_json=np.asarray(json.dumps(meta)),
            t_years=t_years.astype(np.float64),
            year_ref=np.floor(t_years).astype(np.int32),
            state_raw=state_raw.astype(np.float64),
            state_unbounded=state_raw.astype(np.float64),
            state_se=np.full_like(state_raw, np.nan, dtype=np.float64),
            exog_shock_flag=np.zeros(t_years.size, dtype=np.uint8),
        )
        return {
            "relpath": rel,
            "country_iso3": iso,
            "tensor_family": family,
            "spell_id": out_p.stem,
            "n_channels": len(channels),
            "n_obs": int(t_years.size),
            "t_start": float(t_years[0]),
            "t_end": float(t_years[-1]),
            "year_start": int(np.floor(t_years[0])),
            "year_end": int(np.floor(t_years[-1])),
            "allowed_in_gate2": False,
            "regime_rule": "RC",
            "verdict": "APROBADO",
            "sha256": sha256_file_v3(out_p),
        }

    # 2. Tensores sintéticos: DEU (MARPOR + EAD), COL (V-Party + EAD), y ESP (sandbox que jamás debe abrirse!)
    t_mp = np.arange(1960.0, 2020.0, 4.0, dtype=np.float64) + 0.70  # 15 elecciones (~septiembre, igual que ParlGov)
    cab_rile = np.where((np.arange(t_mp.size) // 2) % 2 == 0, 12.0, -14.0)
    parl_rile = np.zeros_like(cab_rile)
    mp_x = np.column_stack((0.5 * cab_rile, cab_rile, parl_rile, np.zeros_like(cab_rile), np.zeros_like(cab_rile)))
    e_deu_mp = _write_synth_npz(
        "data/canonical/by_country/DEU/DEU_MARPOR_CABINET_SUPPLY_RC_S1.npz",
        "DEU",
        "MARPOR_CABINET_SUPPLY",
        ("composite_supply_rile", "cab_rile_weighted", "parl_rile_weighted", "cab_exp_stock_d3yr", "cab_exp_stock_d8yr"),
        t_mp,
        mp_x,
        "A",
    )

    t_ead = 1984.0 + 0.25 * np.arange(96, dtype=np.float64)  # 24 años, 96 trimestres
    sw_ten = np.tile(0.25 * np.arange(16, dtype=np.float64), 6)
    raw_net = 10.0 - 2.5 * sw_ten
    ead_x = np.column_stack((-raw_net, raw_net, np.zeros(96), sw_ten, -raw_net))
    e_deu_ead = _write_synth_npz(
        "data/canonical/by_country/DEU/DEU_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1.npz",
        "DEU",
        "EAD_DYAD_APPROVAL_QUARTERLY",
        (
            "signed_ead_unsmoothed_qtr",
            "raw_net_ead_unsmoothed_qtr",
            "exec_exp_stock_qtr_d8yr",
            "exec_unsigned_tenure_qtr_sawtooth",
            "signed_ead_smoothed_qtr",
        ),
        t_ead,
        ead_x,
        "B",
    )
    e_col_ead = _write_synth_npz(
        "data/canonical/by_country/COL/COL_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1.npz",
        "COL",
        "EAD_DYAD_APPROVAL_QUARTERLY",
        (
            "signed_ead_unsmoothed_qtr",
            "raw_net_ead_unsmoothed_qtr",
            "exec_exp_stock_qtr_d8yr",
            "exec_unsigned_tenure_qtr_sawtooth",
            "signed_ead_smoothed_qtr",
        ),
        t_ead,
        ead_x,
        "B",
    )
    vp_x = np.column_stack((0.5 * np.sign(cab_rile), np.sign(cab_rile), np.zeros_like(cab_rile), np.zeros_like(cab_rile), np.zeros_like(cab_rile)))
    e_col_vp = _write_synth_npz(
        "data/canonical/by_country/COL/COL_VPARTY_CABINET_SUPPLY_RC_S1.npz",
        "COL",
        "VPARTY_CABINET_SUPPLY",
        (
            "vparty_composite_supply_lr",
            "vparty_cab_lr_weighted",
            "vparty_parl_lr_weighted",
            "vparty_cab_exp_stock_d3yr",
            "vparty_cab_exp_stock_d8yr",
        ),
        t_mp,
        vp_x,
        "B",
    )
    e_bol_vp_unused = _write_synth_npz(
        "data/canonical/by_country/BOL/BOL_VPARTY_CABINET_SUPPLY_RC_S1.npz",
        "BOL",
        "VPARTY_CABINET_SUPPLY",
        (
            "vparty_composite_supply_lr",
            "vparty_cab_lr_weighted",
            "vparty_parl_lr_weighted",
            "vparty_cab_exp_stock_d3yr",
            "vparty_cab_exp_stock_d8yr",
        ),
        t_mp,
        vp_x,
        "B",
    )
    # ARG: EAD inicia en 1984 pero MARPOR inicia en 1989 -> cero look-ahead para 1984-1988!
    t_arg_mp = np.arange(1989.0, 2020.0, 4.0, dtype=np.float64) + 0.40
    arg_cab = np.where((np.arange(t_arg_mp.size) % 2) == 0, 15.0, -15.0)
    arg_mp_x = np.column_stack((0.5 * arg_cab, arg_cab, np.zeros_like(arg_cab), np.zeros_like(arg_cab), np.zeros_like(arg_cab)))
    e_arg_mp = _write_synth_npz(
        "data/canonical/by_country/ARG/ARG_MARPOR_CABINET_SUPPLY_RC_S1.npz",
        "ARG",
        "MARPOR_CABINET_SUPPLY",
        ("composite_supply_rile", "cab_rile_weighted", "parl_rile_weighted", "cab_exp_stock_d3yr", "cab_exp_stock_d8yr"),
        t_arg_mp,
        arg_mp_x,
        "A",
    )
    e_arg_ead = _write_synth_npz(
        "data/canonical/by_country/ARG/ARG_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1.npz",
        "ARG",
        "EAD_DYAD_APPROVAL_QUARTERLY",
        (
            "signed_ead_unsmoothed_qtr",
            "raw_net_ead_unsmoothed_qtr",
            "exec_exp_stock_qtr_d8yr",
            "exec_unsigned_tenure_qtr_sawtooth",
            "signed_ead_smoothed_qtr",
        ),
        t_ead,
        ead_x,
        "B",
    )
    e_esp_sb = _write_synth_npz(
        "data/canonical/by_country/ESP/ESP_MARPOR_CABINET_SUPPLY_RC_S1.npz",
        "ESP",
        "MARPOR_CABINET_SUPPLY",
        ("composite_supply_rile", "cab_rile_weighted", "parl_rile_weighted", "cab_exp_stock_d3yr", "cab_exp_stock_d8yr"),
        t_mp,
        mp_x,
        "A",
    )

    # 3. Panel parquet sintético (incluye fila ESP sandbox + fila COL 1966 Anti-Blair sign=None, pact=False)
    cab_path = tmp_repo / DEFAULT_CABINET_PANEL_V2_RELPATH
    cab_path.parent.mkdir(parents=True, exist_ok=True)
    cab_df = pd.DataFrame(
        [
            {
                "episode_id": "ESP_1",
                "country_iso3": "ESP",
                "start_year": 1996,
                "end_year": 2000,
                "episode_duration_yr": 4.0,
                "era_post1996_flag": True,
                "turnover_or_termination_event": True,
                "enp_parliament_seats": 2.7,
                "minority_cabinet_flag": True,
                "coalition_cabinet_flag": False,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
                "cabinet_ideology_bloc_sign": 1.0,
                "source_kind": "PARLGOV",
            },
            {
                "episode_id": "COL_FN_1966",
                "country_iso3": "COL",
                "start_year": 1966,
                "end_year": 1970,
                "episode_duration_yr": 4.0,
                "era_post1996_flag": False,
                "turnover_or_termination_event": True,
                "enp_parliament_seats": 2.0,
                "minority_cabinet_flag": False,
                "coalition_cabinet_flag": False,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
                "cabinet_ideology_bloc_sign": None,
                "source_kind": "DPI",
            },
            {
                "episode_id": "DEU_1990",
                "country_iso3": "DEU",
                "start_year": 1990,
                "end_year": 1994,
                "episode_duration_yr": 4.0,
                "era_post1996_flag": False,
                "turnover_or_termination_event": True,
                "enp_parliament_seats": 3.1,
                "minority_cabinet_flag": False,
                "coalition_cabinet_flag": True,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
                "cabinet_ideology_bloc_sign": 1.0,
                "source_kind": "PARLGOV",
            },
            {
                "episode_id": "COL_1998",
                "country_iso3": "COL",
                "start_year": 1998,
                "end_year": 2002,
                "episode_duration_yr": 4.0,
                "era_post1996_flag": True,
                "turnover_or_termination_event": True,
                "enp_parliament_seats": 3.4,
                "minority_cabinet_flag": False,
                "coalition_cabinet_flag": False,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
                "cabinet_ideology_bloc_sign": 1.0,
                "source_kind": "DPI",
            },
        ]
    )
    cab_df.to_parquet(cab_path, index=False)
    e_cab = {
        "relpath": DEFAULT_CABINET_PANEL_V2_RELPATH,
        "artifact_kind": "parquet",
        "table_id": "GLOBAL_CABINET_SURVIVAL_PANEL",
        "allowed_in_gate2": False,
        "sha256": sha256_file_v3(cab_path),
    }

    # 4. Tablas raw ParlGov sintéticas (incluyendo columna prohibida en CSV para probar que nunca se carga)
    pg_dir = tmp_repo / "data" / "raw" / "parlgov"
    pg_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"party_id": 10, "cmp": 41521, "chess": 1, "family_name_short": "con", "left_right": 7.5},
            {"party_id": 20, "cmp": 41320, "chess": 2, "family_name_short": "soc", "left_right": 3.2},
        ]
    ).to_csv(pg_dir / "view_party.csv", index=False)
    elec_rows = []
    cab_pg_rows = []
    # Incluir elección previa 1956 (antes de t_mp[0]=1960.7) como en AUS/CAN/FIN/SWE para probar 0 look-ahead en k=0
    pg_years = [1956.70] + list(t_mp[:6])
    for idx_e, yr_f in enumerate(pg_years, start=1):
        yr_i = int(yr_f)
        vs1 = 44.0 - 2.0 * (idx_e % 3)
        vs2 = 38.0 + 1.5 * (idx_e % 3)
        for pid, pnm, vs, st, is_cab in (
            (10, "CDU", vs1, 220, 1 if idx_e % 2 == 1 else 0),
            (20, "SPD", vs2, 190, 0 if idx_e % 2 == 1 else 1),
        ):
            elec_rows.append(
                {
                    "country_name_short": "DEU",
                    "election_type": "parliament",
                    "election_id": idx_e,
                    "election_date": f"{yr_i}-09-15",
                    "party_id": pid,
                    "party_name_short": pnm,
                    "vote_share": vs,
                    "seats": st,
                    "seats_total": 410,
                }
            )
            cab_pg_rows.append(
                {
                    "country_name_short": "DEU",
                    "election_date": f"{yr_i}-09-15",
                    "start_date": f"{yr_i}-10-20",
                    "cabinet_name": f"Cab_{yr_i}",
                    "caretaker": 0,
                    "cabinet_party": is_cab,
                    "prime_minister": is_cab,
                    "seats": st,
                    "election_seats_total": 410,
                    "party_name_short": pnm,
                    "election_id": idx_e,
                    "cabinet_id": idx_e,
                    "party_id": pid,
                    "left_right": 7.5 if pid == 10 else 3.2,
                }
            )
    pd.DataFrame(elec_rows).to_csv(pg_dir / "view_election.csv", index=False)
    pd.DataFrame(cab_pg_rows).to_csv(pg_dir / "view_cabinet.csv", index=False)

    # 5. Manifiesto splits_manifest_v2_0.json + .sha256 sellado en tmp_repo
    splits_p = tmp_repo / DEFAULT_SPLITS_MANIFEST_V2_RELPATH
    write_sealed_json_v3(
        splits_p,
        {
            "manifest_version": "gate1_splits_v2.0",
            "wave": "v2.0b_marpor",
            "gate2_authorized_relpaths": [],
            "tensors": [
                e_deu_mp,
                e_deu_ead,
                e_col_ead,
                e_col_vp,
                e_bol_vp_unused,
                e_arg_mp,
                e_arg_ead,
                e_esp_sb,
                e_cab,
            ],
        },
    )

    # 6. Sellar prerregistro sobre tmp_repo (con code_root=ROOT) y ejecutar load_physics_b_v3_vault_bundle
    prereg_p = tmp_repo / "docs" / "PREREGISTRO_v3.0_PHYSICS_B.json"
    seal_preregistro_v30(tmp_repo, prereg_out_path=prereg_p, code_root=ROOT, confirm_human_seal=True)

    bundle = load_physics_b_v3_vault_bundle(
        project_root=tmp_repo,
        prereg_path=prereg_p,
        code_root=ROOT,
        mode="stage3_v3_global",
    )
    assert bundle.is_synthetic_override is False
    assert bundle.audit.sandbox_files_opened_count == 0
    assert "ESP" not in bundle.audit.virgin_countries_loaded
    assert "BOL" not in bundle.audit.virgin_countries_loaded  # mínima exposición: V-Party sin EAD no se abre!
    assert bundle.audit.anti_blair_excluded_count == 1  # COL 1966 sign=None, pact=False excluido!
    # Conteo auditado exacto: 5 primarios .npz + 1 secundario .npz (COL V-Party) + 1 .parquet + 3 CSV ParlGov = 10
    expected_opened = (
        len(bundle.audit.opened_virgin_npz_relpaths)
        + len(bundle.audit.opened_secondary_npz_relpaths)
        + len(bundle.audit.opened_parquet_relpaths)
        + len(bundle.audit.opened_parlgov_sources)
    )
    assert bundle.audit.non_sandbox_files_opened_count == expected_opened
    assert {r["country_iso3"] for r in bundle.h_b1_ead_wear_series} == {"ARG", "COL", "DEU"}
    arg_b1 = next(r for r in bundle.h_b1_ead_wear_series if r["country_iso3"] == "ARG")
    # Cero look-ahead en ARG: todo trimestre < t_arg_mp[0] debe tener abs_u_rel == NaN
    pre_arg_mask = arg_b1["t_years"] < float(t_arg_mp[0])
    assert int(np.sum(pre_arg_mask)) > 0
    assert bool(np.all(np.isnan(arg_b1["abs_u_rel"][pre_arg_mask])))
    assert bool(np.all(np.isfinite(arg_b1["abs_u_rel"][~pre_arg_mask])))
    # COL no tiene MARPOR -> abs_u_rel todo NaN (entra en H_B1a, excluido de H_B1b)
    col_b1 = next(r for r in bundle.h_b1_ead_wear_series if r["country_iso3"] == "COL")
    assert bool(np.all(np.isnan(col_b1["abs_u_rel"])))

    assert [r["country_iso3"] for r in bundle.h_b2_parl_elections] == ["DEU"]
    assert [r["country_iso3"] for r in bundle.h_b3_parl_votes] == ["DEU"]
    deu_b3 = bundle.h_b3_parl_votes[0]
    assert deu_b3["is_vote_change_diff"] is True
    # Cero look-ahead en H_B3 k=0 aun cuando ParlGov tiene elección previa 1956!
    assert np.isfinite(deu_b3["delta_v_inc"][0])  # ParlGov tuvo 1956 -> dv[0] finito
    assert np.isnan(deu_b3["pre_tenure_yr"][0]) and np.isnan(deu_b3["pre_abs_e4"][0])
    assert int(np.sum(np.isfinite(deu_b3["delta_v_inc"]) & np.isfinite(deu_b3["pre_abs_e4"]))) == 5
    assert {r["episode_id"] for r in bundle.h_b4_cabinet_episodes} == {"DEU_1990", "COL_1998"}
    assert {r["country_iso3"] for r in bundle.secondary_exploratory["vparty_h_b1b_series"]} == {"ARG", "COL", "DEU"}


def test_causal_projection_no_lookahead_and_interior_nan_recovery() -> None:
    # 1. Pre-t0 debe emitir NaN (cero look-ahead), interior NaN no debe envenenar pasos posteriores
    t_steps = np.array([1995.5, 1989.5, 1999.5])  # desordenado deliberadamente
    u_steps = np.array([np.nan, 0.8, 0.2])
    s_steps = np.array([np.nan, 1.0, 1.0])
    proj = project_step_forcing_to_grid_v3(
        np.array([1984.0, 1989.49, 1990.0, 1996.0, 2000.0]),
        t_steps,
        u_steps,
        s_steps,
    )
    assert np.isnan(proj["u"][0]) and np.isnan(proj["e_tau"][0]) and np.isnan(proj["t_bloc"][0])
    assert np.isnan(proj["u"][1]) and np.isnan(proj["e_tau"][1]) and np.isnan(proj["t_bloc"][1])
    assert np.isfinite(proj["u"][2]) and np.isfinite(proj["e_tau"][2]) and np.isfinite(proj["t_bloc"][2])
    assert np.isnan(proj["u"][3]) and np.isnan(proj["e_tau"][3]) and np.isnan(proj["t_bloc"][3])
    # El paso posterior (2000.0) DEBE recuperarse con valores finitos sin propagar NaN!
    assert np.isfinite(proj["u"][4]) and np.isfinite(proj["e_tau"][4]) and np.isfinite(proj["t_bloc"][4])


def test_seal_verifier_hardening_l1_tamper_forged_contract_empty_sha_and_bool_bypass(tmp_path: Path) -> None:
    # 1. Tamper en level1_readiness_44_virgin.json detectado por verify_preregistro_v30_seal
    l1_copy = tmp_path / "l1_audit.json"
    l1_copy.write_text(
        (ROOT / DEFAULT_LEVEL1_AUDIT_RELPATH).read_text(encoding="utf-8"), encoding="utf-8"
    )
    prereg_p = tmp_path / "PREREGISTRO_v3.0_PHYSICS_B.json"
    seal_preregistro_v30(ROOT, prereg_out_path=prereg_p, level1_audit_path=l1_copy, confirm_human_seal=True)
    assert verify_preregistro_v30_seal(ROOT, prereg_path=prereg_p, level1_audit_path=l1_copy)["verified"] is True
    l1_copy.write_text(json.dumps({"tampered": True}), encoding="utf-8")
    with pytest.raises(PreregV3SealError):
        verify_preregistro_v30_seal(ROOT, prereg_path=prereg_p, level1_audit_path=l1_copy)

    # 2. Sello forjado con blindness != 0, s_times_raw_net_banned=False, strata mutado o path traversal -> rechazado
    prereg_forged = tmp_path / "PREREGISTRO_v3.0_FORGED.json"
    seal_preregistro_v30(ROOT, prereg_out_path=prereg_forged, confirm_human_seal=True)
    base_obj = json.loads(prereg_forged.read_text(encoding="utf-8"))

    for mut_fn, exc_cls in (
        (lambda d: d["blindness_attestation"].__setitem__("non_sandbox_files_opened_count", 1), PreregV3SealError),
        (lambda d: d["stage_contract"].__setitem__("s_times_raw_net_banned", False), ZeroRetuningV3ViolationError),
        (lambda d: d["stage_contract"].__setitem__("constitutional_strata", {}), ZeroRetuningV3ViolationError),
        (lambda d: d["anchors"].__setitem__("calibration_1000mc_relpath", "../../outside.json"), PreregV3SealError),
    ):
        obj = json.loads(json.dumps(base_obj))
        mut_fn(obj)
        write_sealed_json_v3(prereg_forged, obj)
        with pytest.raises(exc_cls):
            verify_preregistro_v30_seal(ROOT, prereg_path=prereg_forged)

    # 3. Sidecar .sha256 vacío -> PreregV3SealError (nunca IndexError)
    prereg_forged.with_suffix(".sha256").write_text("", encoding="utf-8")
    with pytest.raises(PreregV3SealError):
        verify_preregistro_v30_seal(ROOT, prereg_path=prereg_forged)

    # 4. Bool False en calibración (rate=False o non_sandbox_files_opened_count=False) -> OracleV3FPRViolationError
    orig_cal = json.loads((ROOT / DEFAULT_CALIBRATION_1000MC_RELPATH).read_text(encoding="utf-8"))
    cal_b1 = json.loads(json.dumps(orig_cal))
    cal_b1["blindness_attestation"]["non_sandbox_files_opened_count"] = False
    with pytest.raises(OracleV3FPRViolationError):
        validate_calibration_1000mc_v3(cal_b1)

    cal_b2 = json.loads(json.dumps(orig_cal))
    cal_b2["oracles"]["N1_MARKOV_MEMORYLESS"]["rates"]["H_B1a_base_wear"]["rate"] = False
    with pytest.raises(OracleV3FPRViolationError):
        validate_calibration_1000mc_v3(cal_b2)


def test_zero_retuning_b_pin_cli_mutual_exclusion_and_report_cross_checks(tmp_path: Path) -> None:
    # 1. CLI rechaza banderas de modo en conflicto (--dry-run + --seal-prereg-v3)
    with pytest.raises(SystemExit) as exc_info:
        build_arg_parser_v3().parse_args(["--dry-run", "--seal-prereg-v3", "--confirm-human-seal"])
    assert exc_info.value.code == 2

    # 2. run_chamber_3a_v3 bloquea n_boot/n_markov_sim/n_boot_ci degradados en ejecución real + informe ya existente
    prereg_p = tmp_path / "PREREGISTRO_v3.0_PHYSICS_B.json"
    seal_preregistro_v30(ROOT, prereg_out_path=prereg_p, confirm_human_seal=True)
    for nb, nm, nci in ((19, 999, 199), (999, 19, 199), (999, 999, 0)):
        with pytest.raises(ZeroRetuningV3ViolationError):
            run_chamber_3a_v3(
                ROOT,
                prereg_path=prereg_p,
                output_root=tmp_path / f"out_{nb}_{nm}_{nci}",
                n_boot=nb,
                n_markov_sim=nm,
                n_boot_ci=nci,
                vault_bundle_override=None,
            )
    with pytest.raises(ValueError):
        run_chamber_3a_v3(ROOT, prereg_path=prereg_p, output_root=tmp_path / "neg", n_boot=-1)

    out_pre = tmp_path / "out_pre_report"
    out_pre.mkdir(parents=True)
    (out_pre / "INFORME_STAGE3_PHYSICS_B.md").write_text("# sealed\n", encoding="utf-8")
    with pytest.raises(MasterRunV3AlreadySealedError):
        run_chamber_3a_v3(ROOT, prereg_path=prereg_p, output_root=out_pre, vault_bundle_override=None)

    # 3. report_builder_v3 rechaza sidecar .sha256 vacío y descalce de prereg_sha256 entre artefactos 3A
    out_3a = tmp_path / "stage3_report_check"
    seal_info = verify_preregistro_v30_seal(ROOT, prereg_path=prereg_p)
    bundle = build_synthetic_virgin_bundle_v3(
        "N1_MARKOV_MEMORYLESS", seed=41, prereg_sha256=seal_info["prereg_sha256"], n_b1=5, n_b2_b3=5, n_b4=6
    )
    run_chamber_3a_v3(
        ROOT, prereg_path=prereg_p, output_root=out_3a, n_boot=9, n_markov_sim=9, n_boot_ci=0, vault_bundle_override=bundle
    )
    fdr_p = out_3a / "chamber_3a" / "3a_v3_fdr_ledger.json"
    orig_fdr_sha = fdr_p.with_suffix(".sha256").read_text(encoding="utf-8")
    fdr_p.with_suffix(".sha256").write_text("", encoding="utf-8")
    with pytest.raises(ReportV3IntegrityError):
        verify_chamber_3a_v3_seals(out_3a)
    fdr_p.with_suffix(".sha256").write_text(orig_fdr_sha, encoding="utf-8")
    assert len(verify_chamber_3a_v3_seals(out_3a)["hashes"]) == 4


def test_rt12_ast_scanner_catches_aliased_numpy_load_and_dynamic_imports(tmp_path: Path) -> None:
    fake_root = tmp_path / "ast_probe"
    for rel in FROZEN_V3_CODE_MODULES:
        dst = fake_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)

    assert verify_physics_b_v3_ast_isolation(fake_root)["zero_violations"] is True

    sneaky = fake_root / "scripts" / "physics_b_v3" / "subpkg" / "sneaky_io.py"
    sneaky.parent.mkdir(parents=True, exist_ok=True)
    sneaky.write_text(
        "import importlib\n"
        "import numpy as npy\n"
        "def f(p):\n"
        "    importlib.import_module('pandas')\n"
        "    __import__('pyarrow')\n"
        "    return npy.load(p)\n",
        encoding="utf-8",
    )
    res = verify_physics_b_v3_ast_isolation(fake_root)
    assert res["zero_violations"] is False
    joined = "\n".join(res["violations"])
    assert "npy.load" in joined
    assert "import_module" in joined
    assert "__import__" in joined


def test_parlgov_snap_election_1to1_matching_prevents_duplicate_vote_loss() -> None:
    """Regresión: elecciones anticipadas repetidas (<0.65 años, ej. GRC mayo/junio 2012) jamás duplican ParlGov."""
    cabs_df = pd.DataFrame(
        [
            {
                "country_iso3": "GRC",
                "caretaker_flag": False,
                "start_t_years": 2009.80,
                "cabinet_party_specs": [(10, 34210, 160.0)],
            },
            {
                "country_iso3": "GRC",
                "caretaker_flag": True,
                "start_t_years": 2012.37,
                "cabinet_party_specs": [(20, 34310, 108.0)],
            },
        ]
    )

    # Caso A: 2 elecciones MARPOR (<0.65 yr) pero solo 1 elección ParlGov (2012.46) -> asigna solo al más cercano (k=2)
    shares_one_snap = pd.DataFrame(
        [
            {"country_iso3": "GRC", "election_id": 1, "t_years": 2009.75, "parlgov_party_id": 10, "eff_vote_share": 44.0},
            {"country_iso3": "GRC", "election_id": 1, "t_years": 2009.75, "parlgov_party_id": 20, "eff_vote_share": 33.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": 2012.46, "parlgov_party_id": 10, "eff_vote_share": 29.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": 2012.46, "parlgov_party_id": 20, "eff_vote_share": 40.0},
        ]
    )
    mp_a = {
        "t_elec": np.array([2009.76, 2012.35, 2012.45], dtype=np.float64),
        "u_rel": np.array([-0.6, 0.5, 0.7], dtype=np.float64),
        "s_rel": np.array([-1.0, 1.0, 1.0], dtype=np.float64),
    }
    res_a = _build_parlgov_incumbent_vote_loss_v3("GRC", shares_one_snap, cabs_df, mp_a)
    dv_a = res_a["delta_v_inc"]
    assert res_a["is_vote_change_diff"] is True
    assert int(np.sum(np.isfinite(dv_a))) == 1
    assert np.isnan(dv_a[0])
    assert np.isnan(dv_a[1])  # 2012.35 (diff=0.11) no puede duplicar eid=2
    assert dv_a[2] == pytest.approx(-15.0)  # 2012.45 (diff=0.01) recibe estrictamente eid=2

    # Caso B: orden inverso (el primero del par snap es el más cercano: 2012.45 vs 2012.56)
    mp_b = {
        "t_elec": np.array([2009.76, 2012.45, 2012.56], dtype=np.float64),
        "u_rel": np.array([-0.6, 0.5, 0.7], dtype=np.float64),
        "s_rel": np.array([-1.0, 1.0, 1.0], dtype=np.float64),
    }
    res_b = _build_parlgov_incumbent_vote_loss_v3("GRC", shares_one_snap, cabs_df, mp_b)
    dv_b = res_b["delta_v_inc"]
    assert int(np.sum(np.isfinite(dv_b))) == 1
    assert np.isnan(dv_b[0])
    assert dv_b[1] == pytest.approx(-15.0)
    assert np.isnan(dv_b[2])

    # Caso C: 2 elecciones MARPOR + 2 elecciones ParlGov snap (<0.65 yr) -> emparejamiento 1-a-1 exacto
    shares_two_snap = pd.DataFrame(
        [
            {"country_iso3": "GRC", "election_id": 1, "t_years": 2009.75, "parlgov_party_id": 10, "eff_vote_share": 44.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": 2012.345, "parlgov_party_id": 10, "eff_vote_share": 34.0},
            {"country_iso3": "GRC", "election_id": 3, "t_years": 2012.462, "parlgov_party_id": 10, "eff_vote_share": 29.0},
        ]
    )
    mp_c = {
        "t_elec": np.array([2009.76, 2012.35, 2012.46], dtype=np.float64),
        "u_rel": np.array([-0.6, 0.5, 0.7], dtype=np.float64),
        "s_rel": np.array([-1.0, 1.0, 1.0], dtype=np.float64),
    }
    res_c = _build_parlgov_incumbent_vote_loss_v3("GRC", shares_two_snap, cabs_df, mp_c)
    dv_c = res_c["delta_v_inc"]
    assert np.isnan(dv_c[0])
    assert dv_c[1] == pytest.approx(-10.0)
    assert dv_c[2] == pytest.approx(-5.0)

    # Caso D: idx_e == 0 consumido 1-a-1 impide que el primer timestamp MARPOR salte a idx_e == 1 (<0.65 yr)
    shares_idx0 = pd.DataFrame(
        [
            {"country_iso3": "GRC", "election_id": 1, "t_years": 2012.00, "parlgov_party_id": 10, "eff_vote_share": 44.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": 2012.45, "parlgov_party_id": 10, "eff_vote_share": 30.0},
        ]
    )
    mp_d = {
        "t_elec": np.array([2012.02], dtype=np.float64),
        "u_rel": np.array([0.4], dtype=np.float64),
        "s_rel": np.array([1.0], dtype=np.float64),
    }
    res_d = _build_parlgov_incumbent_vote_loss_v3("GRC", shares_idx0, cabs_df, mp_d)
    assert np.isnan(res_d["delta_v_inc"][0])

    # Caso E: filas ParlGov con t_years=NaN (al inicio, medio o desordenadas) jamás corrompen map_prev ni idx_e==0
    cabs_e = pd.DataFrame(
        [
            {"country_iso3": "GRC", "caretaker_flag": False, "start_t_years": 2005.0, "cabinet_party_specs": [(10, 1, 150.0)]},
            {"country_iso3": "GRC", "caretaker_flag": False, "start_t_years": 2009.8, "cabinet_party_specs": [(10, 1, 160.0)]},
        ]
    )
    mp_e = {
        "t_elec": np.array([2009.76, 2012.45], dtype=np.float64),
        "u_rel": np.array([-0.6, 0.7], dtype=np.float64),
        "s_rel": np.array([-1.0, 1.0], dtype=np.float64),
    }
    for rows_nan in (
        [
            {"country_iso3": "GRC", "election_id": 1, "t_years": 2009.75, "parlgov_party_id": 10, "eff_vote_share": 44.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": float("nan"), "parlgov_party_id": 10, "eff_vote_share": 99.0},
            {"country_iso3": "GRC", "election_id": 3, "t_years": 2012.46, "parlgov_party_id": 10, "eff_vote_share": 29.0},
        ],
        [
            {"country_iso3": "GRC", "election_id": 1, "t_years": float("nan"), "parlgov_party_id": 10, "eff_vote_share": 99.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": 2009.75, "parlgov_party_id": 10, "eff_vote_share": 44.0},
            {"country_iso3": "GRC", "election_id": 3, "t_years": 2012.46, "parlgov_party_id": 10, "eff_vote_share": 29.0},
        ],
        [
            {"country_iso3": "GRC", "election_id": 3, "t_years": 2012.46, "parlgov_party_id": 10, "eff_vote_share": 29.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": float("nan"), "parlgov_party_id": 10, "eff_vote_share": 99.0},
            {"country_iso3": "GRC", "election_id": 1, "t_years": 2009.75, "parlgov_party_id": 10, "eff_vote_share": 44.0},
        ],
    ):
        res_e = _build_parlgov_incumbent_vote_loss_v3("GRC", pd.DataFrame(rows_nan), cabs_e, mp_e)
        assert np.isnan(res_e["delta_v_inc"][0])
        assert res_e["delta_v_inc"][1] == pytest.approx(-15.0)

    # Caso F: empates matemáticamente equidistantes (±0.10 yr) desempatan determinísticamente a k menor pese a ruido float64
    for t_center in (2012.15, 2012.35, 2012.45, 2012.65):
        shares_tie = pd.DataFrame(
            [
                {"country_iso3": "GRC", "election_id": 1, "t_years": 2009.75, "parlgov_party_id": 10, "eff_vote_share": 44.0},
                {"country_iso3": "GRC", "election_id": 2, "t_years": t_center, "parlgov_party_id": 10, "eff_vote_share": 29.0},
            ]
        )
        mp_tie = {
            "t_elec": np.array([2009.76, round(t_center - 0.10, 2), round(t_center + 0.10, 2)], dtype=np.float64),
            "u_rel": np.array([-0.6, 0.5, 0.7], dtype=np.float64),
            "s_rel": np.array([-1.0, 1.0, 1.0], dtype=np.float64),
        }
        res_tie = _build_parlgov_incumbent_vote_loss_v3("GRC", shares_tie, cabs_e, mp_tie)
        dv_tie = res_tie["delta_v_inc"]
        assert int(np.sum(np.isfinite(dv_tie))) == 1
        assert dv_tie[1] == pytest.approx(-15.0)
        assert np.isnan(dv_tie[2])

    # Caso G: prohibición de cruce cronológico (una elección MARPOR anterior jamás se empareja con ParlGov posterior cruzando un par previo)
    shares_cross = pd.DataFrame(
        [
            {"country_iso3": "GRC", "election_id": 1, "t_years": 2008.00, "parlgov_party_id": 10, "eff_vote_share": 50.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": 2012.30, "parlgov_party_id": 10, "eff_vote_share": 40.0},
            {"country_iso3": "GRC", "election_id": 3, "t_years": 2012.60, "parlgov_party_id": 10, "eff_vote_share": 25.0},
        ]
    )
    mp_cross = {
        "t_elec": np.array([2008.00, 2012.00, 2012.44], dtype=np.float64),
        "u_rel": np.array([-0.5, 0.5, 0.8], dtype=np.float64),
        "s_rel": np.array([-1.0, 1.0, 1.0], dtype=np.float64),
    }
    res_cross = _build_parlgov_incumbent_vote_loss_v3("GRC", shares_cross, cabs_e, mp_cross)
    dv_cross = res_cross["delta_v_inc"]
    assert np.isnan(dv_cross[0])
    assert np.isnan(dv_cross[1])  # 2012.00 NO puede cruzar a 2012.60 cuando 2012.44 ya emparejó con 2012.30
    assert dv_cross[2] == pytest.approx(-10.0)

    shares_cross2 = pd.DataFrame(
        [
            {"country_iso3": "GRC", "election_id": 1, "t_years": 2009.75, "parlgov_party_id": 10, "eff_vote_share": 44.0},
            {"country_iso3": "GRC", "election_id": 2, "t_years": 2012.46, "parlgov_party_id": 10, "eff_vote_share": 34.0},
            {"country_iso3": "GRC", "election_id": 3, "t_years": 2012.80, "parlgov_party_id": 10, "eff_vote_share": 24.0},
        ]
    )
    mp_cross2 = {
        "t_elec": np.array([2009.76, 2012.35, 2012.46], dtype=np.float64),
        "u_rel": np.array([-0.6, 0.5, 0.7], dtype=np.float64),
        "s_rel": np.array([-1.0, 1.0, 1.0], dtype=np.float64),
    }
    res_cross2 = _build_parlgov_incumbent_vote_loss_v3("GRC", shares_cross2, cabs_e, mp_cross2)
    assert np.isnan(res_cross2["delta_v_inc"][1])  # mayo 2012.35 no puede cruzar junio -> octubre 2012.80
    assert res_cross2["delta_v_inc"][2] == pytest.approx(-10.0)

    # Caso H: t_steps con NaN en project_step_forcing_to_grid_v3 coincide exactamente con la serie filtrada sin NaN
    tg = np.array([2002.0, 2006.0, 2010.0], dtype=np.float64)
    clean_p = project_step_forcing_to_grid_v3(
        tg,
        np.array([2000.0, 2004.0, 2008.0]),
        np.array([0.5, -0.5, 0.8]),
        np.array([1.0, -1.0, 1.0]),
    )
    for ts_dirty, us_dirty, ss_dirty in (
        (
            np.array([2000.0, float("nan"), 2004.0, 2008.0]),
            np.array([0.5, 0.2, -0.5, 0.8]),
            np.array([1.0, 1.0, -1.0, 1.0]),
        ),
        (
            np.array([float("nan"), 2000.0, 2004.0, 2008.0]),
            np.array([0.9, 0.5, -0.5, 0.8]),
            np.array([1.0, 1.0, -1.0, 1.0]),
        ),
    ):
        dirty_p = project_step_forcing_to_grid_v3(tg, ts_dirty, us_dirty, ss_dirty)
        for key in ("u", "s", "e_tau", "t_bloc"):
            np.testing.assert_allclose(dirty_p[key], clean_p[key], rtol=1e-12, atol=1e-12)
