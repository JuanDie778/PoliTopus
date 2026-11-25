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
    PreregV3SealError,
    ReportV3IntegrityError,
    SandboxContaminationErrorV3,
    SignMultiplicationBannedError,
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
    verify_preregistro_v30_seal,
)
from scripts.physics_b_v3.vault_loader_v3 import (
    LoadedPhysicsBV3VaultBundle,
    load_physics_b_v3_vault_bundle,
    validate_and_filter_cabinet_episode_v3,
)
from scripts.run_physics_b_v3 import execute_cli_v3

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
    dry = execute_cli_v3(["--project-root", str(ROOT), "--dry-run"])
    assert dry["mode"] == "DRY_RUN_CERTIFIED"
    assert dry["non_sandbox_files_opened_count"] == 0
    assert dry["s2_oos_files_opened_count"] == 0
    assert dry["stage3_v3_opened"] is False
    assert dry["preflight"]["status"] == "PREFLIGHT_V3_READY"
    assert dry["preflight"]["prereg_v3_sealed_on_disk"] is False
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

    # Garantizar que el repositorio real sigue 100% sin sellar ni abrir Stage 3
    assert not (ROOT / DEFAULT_PREREG_V3_RELPATH).exists()
    assert not (ROOT / DEFAULT_OUTPUT_V3_RELPATH).exists()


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
    for idx_e, yr_f in enumerate(t_mp[:6], start=1):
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
            "tensors": [e_deu_mp, e_deu_ead, e_col_ead, e_col_vp, e_esp_sb, e_cab],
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
    assert bundle.audit.anti_blair_excluded_count == 1  # COL 1966 sign=None, pact=False excluido!
    assert {r["country_iso3"] for r in bundle.h_b1_ead_wear_series} == {"COL", "DEU"}
    assert [r["country_iso3"] for r in bundle.h_b2_parl_elections] == ["DEU"]
    assert [r["country_iso3"] for r in bundle.h_b3_parl_votes] == ["DEU"]
    assert bundle.h_b3_parl_votes[0]["is_vote_change_diff"] is True
    assert int(np.sum(np.isfinite(bundle.h_b3_parl_votes[0]["delta_v_inc"]))) >= 4
    assert {r["episode_id"] for r in bundle.h_b4_cabinet_episodes} == {"DEU_1990", "COL_1998"}
    assert {r["country_iso3"] for r in bundle.secondary_exploratory["vparty_h_b1b_series"]} == {"COL", "DEU"}
