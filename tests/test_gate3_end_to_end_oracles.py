"""Certificación End-to-End en seco (`3A` -> `3B-scan` -> `3C` -> `compile-report` + idempotencia) con Oráculos Sintéticos."""

from __future__ import annotations

import json
import math
from pathlib import Path
import shutil
import numpy as np
import pytest

from politopus.config import Gate2Config
from politopus.gate3 import chamber_3a_confirmatory as c3a_mod
from politopus.gate3.chamber_3a_confirmatory import _evaluate_single_primary_tensor, execute_chamber_3a
from politopus.gate3.chamber_3b_discovery import EMERGENT_LABEL, execute_chamber_3b_scan
from politopus.gate3.fdr import HypothesisEntry, build_fdr_ledger
from politopus.gate3.monte_carlo import BesagCliffordResult
from politopus.gate3.power_filter import evaluate_power_eligibility
from politopus.gate3.preflight import run_gate3_preflight
from politopus.gate3.redteam_gate3 import _write_synthetic_npz
from politopus.gate3.report_builder import compile_stage_report
from politopus.gate3.vault_loader import load_single_gate3_tensor
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.runners.run_gate3 import run_cli
from politopus.runners.seal_prereg import FROZEN_ENGINE_MODULES
from politopus.seismograph import _compute_prefix_trajectories
from politopus.engine_bridge import _CACHED_BRIDGE, get_topology_diagnostics


def _build_rich_oracle_usa_sandbox(tmp_root: Path, repo_root: Path) -> Path:
    (tmp_root / "docs").mkdir(parents=True, exist_ok=True)
    (tmp_root / "etl" / "contracts").mkdir(parents=True, exist_ok=True)
    (tmp_root / "data" / "canonical").mkdir(parents=True, exist_ok=True)
    (tmp_root / "reports" / "gate3_design").mkdir(parents=True, exist_ok=True)
    (tmp_root / "politopus").mkdir(parents=True, exist_ok=True)

    for rel_m in FROZEN_ENGINE_MODULES:
        shutil.copy2(repo_root / rel_m, tmp_root / rel_m)
    shutil.copy2(
        repo_root / "reports" / "gate3_design" / "gate3_contracts.json",
        tmp_root / "reports" / "gate3_design" / "gate3_contracts.json",
    )
    write_text_lf(tmp_root / "docs" / "DATA_QUALITY_SPEC.md", "# Synthetic Oracle Spec\n")
    write_json_lf(tmp_root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json", {"ok": True})
    write_json_lf(tmp_root / "etl" / "contracts" / "gate1_v1_2b_addendum.json", {"ok": True})

    rng = np.random.default_rng(20261122)
    tensors_manifest = []
    quarantined_rels = []

    def _add_tensor(rel: str, sha_h: str, iso: str, fam: str, is_agg: bool = False) -> None:
        quarantined_rels.append(rel)
        tensors_manifest.append(
            {
                "relpath": rel,
                "sha256": sha_h,
                "country_iso3": iso,
                "tensor_family": fam,
                "allowed_in_gate2": False,
                "is_aggregate": is_agg,
                "verdict": "ESPECTRAL",
            }
        )

    # 1. USA_THERMOSTAT_BIENNIAL (1933..2025, N=47, Span=92y >= 75y, oscilador conjugado 2D limpio)
    t_th = 1933.0 + np.arange(47, dtype=np.float64) * 2.0
    yr_th = t_th.astype(np.int32)
    om = 2.0 * math.pi / 24.0
    dt_th = t_th - 1933.0
    X_th = np.column_stack((np.cos(om * dt_th), np.sin(om * dt_th))) + 0.025 * rng.standard_normal((47, 2))
    rel_th = "data/canonical/by_country/USA/USA_USA_THERMOSTAT_BIENNIAL_RC_S1.npz"
    sha_th, _ = _write_synthetic_npz(
        tmp_root / rel_th,
        spell_id="ORA_USA_THERM_S1",
        country_iso3="USA",
        family="USA_THERMOSTAT_BIENNIAL",
        clock_type="biennial",
        channel_names=["stimson_mood_lr", "house_lr_center"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_th,
        year_ref=yr_th,
        X=X_th,
    )
    _add_tensor(rel_th, sha_th, "USA", "USA_THERMOSTAT_BIENNIAL")

    # 1b. F2a USA_VOTEVIEW_BICAMERAL_BIENNIAL (1857..2025, N=85, Span=168y >= 75y, oscilador ideology_kinematic limpio)
    t_f2a = 1857.0 + np.arange(85, dtype=np.float64) * 2.0
    yr_f2a = t_f2a.astype(np.int32)
    om_2a = 2.0 * math.pi / 36.0
    dt_2a = t_f2a - 1857.0
    h_lr = np.cos(om_2a * dt_2a) + 0.025 * rng.standard_normal(85)
    s_lr = np.cos(om_2a * dt_2a - 0.35) + 0.025 * rng.standard_normal(85)
    h_d2 = 0.1 * rng.standard_normal(85)
    s_d2 = 0.1 * rng.standard_normal(85)
    rel_f2a = "data/canonical/by_country/USA/USA_USA_VOTEVIEW_BICAMERAL_BIENNIAL_RC_S1.npz"
    sha_f2a, _ = _write_synthetic_npz(
        tmp_root / rel_f2a,
        spell_id="ORA_USA_F2A_S1",
        country_iso3="USA",
        family="USA_VOTEVIEW_BICAMERAL_BIENNIAL",
        clock_type="biennial",
        channel_names=["house_lr_center", "senate_lr_center", "house_center_dim2", "senate_center_dim2"],
        causal_class="B",
        channel_causal_classes=["B", "B", "B", "B"],
        deterministic_counter=[False, False, False, False],
        wsindy_derivative_allowed=[True, True, True, True],
        t_years=t_f2a,
        year_ref=yr_f2a,
        X=np.column_stack((h_lr, s_lr, h_d2, s_d2)),
    )
    _add_tensor(rel_f2a, sha_f2a, "USA", "USA_VOTEVIEW_BICAMERAL_BIENNIAL")

    # 2. F8 USA_EXEC_APPROVAL_QUARTERLY (malla irregular CV_dt > 0.20, figura en 8 P-par x P-impar W-F8-PARITY)
    dt_f8 = rng.gamma(shape=25.0, scale=0.25 / 25.0, size=159)
    dt_f8[::6] *= 2.6
    t_f8 = np.concatenate(([1953.0], 1953.0 + np.cumsum(dt_f8)))
    yr_f8 = np.floor(t_f8).astype(np.int32)
    # Alternancia partidista cada 8 años: I_exec in {-1, +1}
    phase_8yr = ((t_f8 - 1953.0) / 8.0).astype(int)
    i_exec_true = np.where((phase_8yr % 2) == 0, 1.0, -1.0)
    tenure_unsigned = (t_f8 - 1953.0) - 8.0 * phase_8yr  # [0, 8) sin signo
    gamma_d = math.log(2.0) / 8.0
    D_t = np.zeros_like(t_f8)
    for k in range(1, t_f8.size):
        dt_k = t_f8[k] - t_f8[k - 1]
        D_t[k] = D_t[k - 1] + dt_k * gamma_d * (i_exec_true[k] - D_t[k - 1])
    # Aprobación firmada partidista que lidera a D_t con quiralidad fuerte, pero proyectada a incumbente P-par:
    # A_incumbent = I_exec * A_signed => cancelación exacta P-par x P-impar en (A_incumbent, D_t)!
    era_f8 = (yr_f8 >= 1996).astype(np.float64)
    A_inc = 0.45 - (0.10 + 0.14 * era_f8) * tenure_unsigned + 0.03 * rng.standard_normal(t_f8.size)
    X_f8 = np.column_stack((A_inc, D_t, tenure_unsigned))
    rel_f8 = "data/canonical/by_country/USA/USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2.npz"
    sha_f8, _ = _write_synthetic_npz(
        tmp_root / rel_f8,
        spell_id="ORA_USA_F8_S2",
        country_iso3="USA",
        family="USA_EXEC_APPROVAL_QUARTERLY",
        clock_type="quarterly",
        channel_names=["gallup_net_approval", "exec_exp_stock_qtr_d8yr", "exec_signed_tenure_qtr_sawtooth"],
        causal_class="A",
        channel_causal_classes=["A", "A", "A"],
        deterministic_counter=[False, False, True],
        wsindy_derivative_allowed=[True, True, False],
        t_years=t_f8,
        year_ref=yr_f8,
        X=X_f8,
    )
    _add_tensor(rel_f8, sha_f8, "USA", "USA_EXEC_APPROVAL_QUARTERLY")

    # 3. F9 USA_PRES_ELECTION_INCUMBENCY (1828..2024, N=50, SAFEGUARD-3 primario en Q4 Arm 4B.1, EV share en [0, 100])
    t_f9 = 1828.0 + np.arange(50, dtype=np.float64) * 4.0
    yr_f9 = t_f9.astype(np.int32)
    tenure_f9 = np.zeros(50, dtype=np.float64)
    ev_f9 = np.zeros(50, dtype=np.float64)
    cur_t = 4.0
    for k in range(50):
        tenure_f9[k] = cur_t
        lose = (cur_t >= 4.0) if yr_f9[k] >= 1996 else (cur_t >= 12.0)
        ev_f9[k] = 42.0 if lose else 58.0
        cur_t = 4.0 if lose else (cur_t + 4.0)
    pv_margin_f9 = (ev_f9 - 50.0) * 0.8 + 0.5 * rng.standard_normal(50)
    rel_f9 = "data/canonical/by_country/USA/USA_USA_PRES_ELECTION_INCUMBENCY_RC_S1.npz"
    sha_f9, _ = _write_synthetic_npz(
        tmp_root / rel_f9,
        spell_id="ORA_USA_F9_S1",
        country_iso3="USA",
        family="USA_PRES_ELECTION_INCUMBENCY",
        clock_type="electoral",
        channel_names=["incumbent_party_pop_vote_margin_2p", "incumbent_party_ev_share", "incumbent_wh_tenure_yr_pre_elec"],
        causal_class="A",
        channel_causal_classes=["A", "A", "A"],
        deterministic_counter=[False, False, True],
        wsindy_derivative_allowed=[True, True, False],
        t_years=t_f9,
        year_ref=yr_f9,
        X=np.column_stack((pv_margin_f9, ev_f9, tenure_f9)),
    )
    _add_tensor(rel_f9, sha_f9, "USA", "USA_PRES_ELECTION_INCUMBENCY")

    # 4. F3a USA_PARTY_POLES_HOUSE (D=6) + F7 USA_INST_EROSION_ANNUAL (D=2, cruce exacto year_ref)
    t_f3a = 1947.0 + np.arange(39, dtype=np.float64) * 2.0
    yr_f3a = t_f3a.astype(np.int32)
    mid_i = 1.3 * np.sin(2.0 * math.pi * (t_f3a - 1947.0) / 24.0)
    spread = 0.6 + 0.55 * (mid_i ** 2) + 0.04 * rng.standard_normal(39)
    dem_med = mid_i - 0.4 * spread
    rep_med = mid_i + 0.4 * spread
    dem_p10 = mid_i - 0.5 * spread
    rep_p90 = mid_i + 0.5 * spread
    iqr_d2 = 0.5 - 0.18 * (mid_i ** 2) + 0.02 * rng.standard_normal(39)
    X_f3a = np.column_stack((dem_med, rep_med, dem_p10, rep_p90, iqr_d2, iqr_d2))
    rel_f3a = "data/canonical/by_country/USA/USA_USA_PARTY_POLES_HOUSE_RC_S1.npz"
    sha_f3a, _ = _write_synthetic_npz(
        tmp_root / rel_f3a,
        spell_id="ORA_USA_F3A_S1",
        country_iso3="USA",
        family="USA_PARTY_POLES_HOUSE",
        clock_type="biennial",
        channel_names=[
            "dem_median_dim1", "rep_median_dim1", "dem_p10_dim1", "rep_p90_dim1",
            "dem_iqr_dim2", "rep_iqr_dim2",
        ],
        causal_class="B",
        channel_causal_classes=["B"] * 6,
        deterministic_counter=[False] * 6,
        wsindy_derivative_allowed=[True] * 6,
        t_years=t_f3a,
        year_ref=yr_f3a,
        X=X_f3a,
    )
    _add_tensor(rel_f3a, sha_f3a, "USA", "USA_PARTY_POLES_HOUSE")

    t_f7 = 1947.0 + np.arange(78, dtype=np.float64)
    yr_f7 = t_f7.astype(np.int32)
    i_ann = 1.3 * np.sin(2.0 * math.pi * (t_f7 - 1947.0) / 24.0)
    horacc = 1.5 - 0.65 * (i_ann ** 2) + 0.05 * rng.standard_normal(78)  # sin logit en R, cae en ambos extremos
    libdem = 1.8 - 0.55 * (i_ann ** 2) + 0.05 * rng.standard_normal(78)
    X_f7 = np.column_stack((horacc, libdem))
    rel_f7 = "data/canonical/by_country/USA/USA_USA_INST_EROSION_ANNUAL_RC_S1.npz"
    sha_f7, _ = _write_synthetic_npz(
        tmp_root / rel_f7,
        spell_id="ORA_USA_F7_S1",
        country_iso3="USA",
        family="USA_INST_EROSION_ANNUAL",
        clock_type="annual",
        channel_names=["v2x_horacc", "v2x_libdem"],
        causal_class="B",
        channel_causal_classes=["B"] * 2,
        deterministic_counter=[False] * 2,
        wsindy_derivative_allowed=[True] * 2,
        t_years=t_f7,
        year_ref=yr_f7,
        X=X_f7,
    )
    _add_tensor(rel_f7, sha_f7, "USA", "USA_INST_EROSION_ANNUAL")

    # 5. F10 (1978..2024, D=3) y F10b (1952..2004, D=3, biennial)
    t_f10 = 1978.0 + np.arange(24, dtype=np.float64) * 2.0
    yr_f10 = t_f10.astype(np.int32)
    i_10 = np.sin(2.0 * math.pi * (t_f10 - 1978.0) / 16.0) * 1.3
    p_10 = 0.8 * (i_10 ** 2) + 0.05 * rng.standard_normal(24)
    rel_f10 = "data/canonical/by_country/USA/USA_USA_ANES_AFFECT_BIENNIAL_RC_S1.npz"
    sha_f10, _ = _write_synthetic_npz(
        tmp_root / rel_f10,
        spell_id="ORA_USA_F10_S1",
        country_iso3="USA",
        family="USA_ANES_AFFECT_BIENNIAL",
        clock_type="biennial",
        channel_names=["affective_polarization_in_minus_out", "mean_lr_selfplacement", "ideological_sorting"],
        causal_class="A",
        channel_causal_classes=["A"] * 3,
        deterministic_counter=[False] * 3,
        wsindy_derivative_allowed=[True] * 3,
        t_years=t_f10,
        year_ref=yr_f10,
        X=np.column_stack((p_10, i_10, np.clip(0.4 + 0.1 * np.abs(i_10), 0.0, 0.99))),
    )
    _add_tensor(rel_f10, sha_f10, "USA", "USA_ANES_AFFECT_BIENNIAL")

    t_f10b = 1952.0 + np.arange(27, dtype=np.float64) * 2.0
    yr_f10b = t_f10b.astype(np.int32)
    i_10b = np.cos(2.0 * math.pi * (t_f10b - 1952.0) / 18.0) * 1.4
    p_10b = 0.85 * (i_10b ** 2) + 0.04 * rng.standard_normal(27)
    rel_f10b = "data/canonical/by_country/USA/USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1.npz"
    sha_f10b, _ = _write_synthetic_npz(
        tmp_root / rel_f10b,
        spell_id="ORA_USA_F10B_S1",
        country_iso3="USA",
        family="USA_ANES_PARTY_AFFECT_LIKES",
        clock_type="biennial",
        channel_names=["net_party_affect_dem_minus_rep", "affective_polarization_likes", "partisan_strength_mean"],
        causal_class="A",
        channel_causal_classes=["A", "A", "A"],
        deterministic_counter=[False, False, False],
        wsindy_derivative_allowed=[True, True, True],
        t_years=t_f10b,
        year_ref=yr_f10b,
        X=np.column_stack((i_10b, p_10b, np.full(27, 1.9))),
    )
    _add_tensor(rel_f10b, sha_f10b, "USA", "USA_ANES_PARTY_AFFECT_LIKES")

    # 6. USA sensitivity_R2 + ESP no-USA (para auditar aislamiento)
    rel_r2 = "data/canonical/by_country/USA/sensitivity_R2/USA_VDEM_IDEOL_R2_S1.npz"
    sha_r2, _ = _write_synthetic_npz(
        tmp_root / rel_r2,
        spell_id="ORA_USA_VDEM_R2",
        country_iso3="USA",
        family="VDEM_IDEOL",
        clock_type="annual",
        channel_names=["vdem_econ_lr", "v2cacamps"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_th,
        year_ref=yr_th,
        X=X_th,
        split_visibility="SENSITIVITY_R2_QUARANTINED",
    )
    _add_tensor(rel_r2, sha_r2, "USA", "VDEM_IDEOL")

    rel_esp = "data/canonical/by_country/ESP/ESP_VDEM_IDEOL_RC_S1.npz"
    sha_esp, _ = _write_synthetic_npz(
        tmp_root / rel_esp,
        spell_id="ORA_ESP_VDEM_S1",
        country_iso3="ESP",
        family="VDEM_IDEOL",
        clock_type="annual",
        channel_names=["vdem_econ_lr", "v2cacamps"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_th,
        year_ref=yr_th,
        X=X_th,
    )
    _add_tensor(rel_esp, sha_esp, "ESP", "VDEM_IDEOL")

    splits_payload = {
        "manifest_version": "gate1_splits_v1.2",
        "s1_dev_relpaths": [],
        "s1_dev_v12_ext_relpaths": [],
        "s1_long_dev_relpaths": [],
        "gate2_authorized_relpaths": [],
        "quarantined_relpaths": quarantined_rels,
        "tensors": tensors_manifest,
    }
    p_splits = tmp_root / "data" / "canonical" / "splits_manifest.json"
    sha_splits = write_json_lf(p_splits, splits_payload)
    write_text_lf(p_splits.with_suffix(".sha256"), f"{sha_splits}  splits_manifest.json\n")

    p_canon = tmp_root / "data" / "canonical" / "gate1_canonical_manifest.json"
    sha_canon = write_json_lf(p_canon, {"manifest_version": "oracle_v1.2b", "count": len(tensors_manifest)})

    real_prereg = json.loads((repo_root / "docs" / "PREREGISTRO_v1.2_USA.json").read_text(encoding="utf-8"))
    syn_prereg = json.loads(json.dumps(real_prereg))
    syn_prereg["anchors"]["data_quality_spec_v1_2_sha256"] = sha256_file(tmp_root / "docs" / "DATA_QUALITY_SPEC.md")
    syn_prereg["anchors"]["splits_manifest_sha256"] = sha_splits
    syn_prereg["anchors"]["gate1_canonical_manifest_sha256"] = sha_canon
    syn_prereg["anchors"]["family_contracts_v1_2_sha256"] = sha256_file(
        tmp_root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json"
    )
    syn_prereg["anchors"]["family_addendum_v1_2b_sha256"] = sha256_file(
        tmp_root / "etl" / "contracts" / "gate1_v1_2b_addendum.json"
    )
    # Usar B rápido con resolución 1/200 = 0.005 <= 0.017 en el flujo Besag-Clifford de 2 etapas (49 -> 199)
    syn_prereg["gate3_analysis_plan"]["monte_carlo_protocol"]["b_base"] = 49
    syn_prereg["gate3_analysis_plan"]["monte_carlo_protocol"]["b_max"] = 199

    p_prereg = tmp_root / "docs" / "PREREGISTRO_v1.2_USA.json"
    sha_prereg = write_json_lf(p_prereg, syn_prereg)
    write_text_lf(p_prereg.with_suffix(".sha256"), f"{sha_prereg}  PREREGISTRO_v1.2_USA.json\n")
    return p_prereg


def test_end_to_end_stage1_usa_chambers_3a_3b_3c_and_worker_determinism(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _build_rich_oracle_usa_sandbox(tmp_path, repo_root)

    ctx = run_gate3_preflight(tmp_path, scope="usa-only")
    out_w1 = tmp_path / "out_w1"
    out_w4 = tmp_path / "out_w4"

    # 1. Cámara 3A con workers=1 vs workers=4 (con caché fría _CACHED_BRIDGE vacía) -> paridad bit a bit exacta
    res_w1 = execute_chamber_3a(ctx, output_dir=out_w1, workers=1)
    _CACHED_BRIDGE.clear()
    res_w4 = execute_chamber_3a(ctx, output_dir=out_w4, workers=4)
    assert res_w1["receipt"]["artifact_sha256"] == res_w4["receipt"]["artifact_sha256"]
    assert res_w1["receipt"]["figure_sha256"] == res_w4["receipt"]["figure_sha256"]
    assert res_w1["receipt"]["non_usa_files_opened_count"] == 0
    assert res_w1["spell_results"]["n_primary_rc_spells"] == 8
    assert res_w1["spell_results"]["n_sensitivity_r2_spells"] == 1

    # Verificar que TANTO el oscilador conjugate_2d (ORA_USA_THERM_S1) COMO el oscilador ideology_kinematic
    # (ORA_USA_F2A_S1, Span >= 75y) superan todas las compuertas estructurales F1 (f1_confirmed_g3 == True)
    # y activan Q4 Arm 4A
    spells_by_id = {s["tensor_id"]: s for s in res_w1["spell_results"]["spells"]}
    assert spells_by_id["ORA_USA_THERM_S1"]["f1_confirmed_g3"] is True
    assert spells_by_id["ORA_USA_F2A_S1"]["f1_confirmed_g3"] is True

    qs = res_w1["verdicts"]["questions"]
    arm4a_ids = {r["tensor_id"] for r in qs["Q4"]["details"]["arm_4a"]}
    assert {"ORA_USA_THERM_S1", "ORA_USA_F2A_S1"}.issubset(arm4a_ids)

    # Verificar Q2/Q3 diferidas y SAFEGUARD-1 / SAFEGUARD-3 en 3A
    assert qs["Q2"]["status"] == "DEFERRED_STAGE2_GLOBAL" and qs["Q2"]["executed"] is False
    assert qs["Q3"]["status"] == "DEFERRED_STAGE2_GLOBAL" and qs["Q3"]["executed"] is False
    assert "W-F8-PARITY" in res_w1["verdicts"]["interpretive_safeguards"]

    fdr = res_w1["fdr_ledger"]
    up_fams = {u["family_name"] for u in fdr["underpowered_registry"]}
    assert up_fams == {"USA_PRES_ELECTION_INCUMBENCY", "USA_ANES_PARTY_AFFECT_LIKES"}
    assert all(u["fdr_family"] == "F1" for u in fdr["underpowered_registry"])
    # Pero F9 está activo en F1_Q4 y F10b está activo en F3 (Q5-USA)
    f1_q4_fams = {r["family_name"] for r in fdr["pools"]["CONTINUATION_S1_FULL"]["F1_Q4"]["tests"]}
    f3_fams = {r["family_name"] for r in fdr["pools"]["CONTINUATION_S1_FULL"]["F3"]["tests"]}
    assert "USA_PRES_ELECTION_INCUMBENCY" in f1_q4_fams
    assert "USA_ANES_PARTY_AFFECT_LIKES" in f3_fams

    # 2. Cámara 3B sobre out_w1 -> Top-5 descriptivo + recuperación de paridad homogénea 3B.6 W-F8-PARITY
    res_3b = execute_chamber_3b_scan(ctx, output_dir=out_w1, n_surr_exploratory=49)
    scan = res_3b["scan"]
    assert scan["mandatory_epistemic_label"] == EMERGENT_LABEL
    assert len(scan["module_3b1_cross_couplings"]["descriptive_top_5"]) >= 1
    assert scan["module_3b6_w_f8_parity_exploration"]["evaluated"] is True

    # 3. Cámara 3C + Compilación de INFORME_STAGE1_USA.md + verify-idempotency vía CLI
    c3c_dir = out_w1 / "chamber_3c"
    c3c_dir.mkdir(parents=True, exist_ok=True)
    write_json_lf(
        c3c_dir / "3c_context_triangulation.json",
        {
            "w_f8_parity_acknowledged": True,
            "entries": [
                {
                    "target_id": "Q4_USA_HAZARD",
                    "question_ref": "Q4_USA",
                    "claimed_3a_verdict": qs["Q4"]["verdict"],
                    "convergent_or_contextual_sources": [
                        {
                            "source_kind": "academic_doi",
                            "identifier_or_url": "10.1017/S0003055400271451",
                            "title_or_description": "Stokes & Iversen (1962) Forces Restoring Party Competition, APSR",
                        },
                        {
                            "source_kind": "legislative_record_url",
                            "identifier_or_url": "https://history.house.gov/Institution/Party-Divisions/Party-Divisions/",
                            "title_or_description": "U.S. House of Representatives Historical Party Divisions",
                        },
                    ],
                    "rival_explanations_and_contradictions": [
                        "Calcified nationalized partisanship narrowing electoral margins near 50-50 (Sides, Tausanovitch & Vavreck)."
                    ],
                }
            ],
        },
    )
    rep = compile_stage_report(out_w1, scope="usa-only")
    assert rep["validated_3c"] is True
    md_text = Path(rep["report_path"]).read_text(encoding="utf-8")
    assert "PARTE_I_EVIDENCIA_MATEMATICA_CONFIRMATORIA_3A" in md_text
    assert "PARTE_II_DESCUBRIMIENTO_DINAMICO_Y_ANOMALIAS_3B" in md_text
    assert "PARTE_III_TRIANGULACION_HISTORICA_Y_BIBLIOGRAFICA_3C" in md_text
    assert "W-F8-PARITY" in md_text

    idemp = run_cli(
        ["--scope", "usa-only", "--chamber", "verify-idempotency", "--output-dir", str(out_w1), "--workers", "2"],
        project_root=tmp_path,
    )
    assert idemp["status"] == "PASS_IDEMPOTENT"


def test_kinematic_gls_alpha_0028_blocks_p0035_even_with_fdr_q_le_005_and_h1d_post1995_cuts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _build_rich_oracle_usa_sandbox(tmp_path, repo_root)
    ctx = run_gate3_preflight(tmp_path, scope="usa-only")

    rel_f2a = "data/canonical/by_country/USA/USA_USA_VOTEVIEW_BICAMERAL_BIENNIAL_RC_S1.npz"
    ts_f2a = load_single_gate3_tensor(
        tmp_path / rel_f2a, scope="usa-only", contracts=ctx.contracts, project_root=tmp_path
    )

    orig_bc = c3a_mod.run_besag_clifford_two_stage

    def _make_bc_override(forced_gls_p: float):  # type: ignore[no-untyped-def]
        def _patched_bc(*, master_seed: int, spell_id: str, noise_regime: str, test_id: str, **kwargs):  # type: ignore[no-untyped-def]
            if test_id == "H1A_GLS_REDFIT":
                return BesagCliffordResult(
                    p_bc=forced_gls_p,
                    p_stage1=forced_gls_p,
                    p_stage2=forced_gls_p,
                    escalated=True,
                    b_stage1=49,
                    b_stage2=199,
                    seed_u64=1,
                    payload={"peak_period_yr": 36.0},
                )
            return orig_bc(
                master_seed=master_seed, spell_id=spell_id, noise_regime=noise_regime, test_id=test_id, **kwargs
            )
        return _patched_bc

    # Caso A (negativo): p_gls_bc = 0.035 > cycle_kinematic_gls_alpha (0.028) => bloqueado aunque q_BH <= 0.05
    monkeypatch.setattr(c3a_mod, "run_besag_clifford_two_stage", _make_bc_override(0.035))
    rec_035 = _evaluate_single_primary_tensor(ts_f2a, ctx=ctx, b_base=29, b_max=59, esc_thr=0.05)
    assert rec_035["structural_gates_f1"] is False

    pow_ok = evaluate_power_eligibility("G7_BIENNIAL_70", "F1", ctx.prereg)
    peers = [
        HypothesisEntry(
            hypothesis_uid=f"F1::CONTINUATION_S1_FULL::PEER_{i}",
            pool="CONTINUATION_S1_FULL",
            fdr_family="F1",
            spell_id=f"PEER_{i}",
            family_name="USA_THERMOSTAT_BIENNIAL",
            test_label="H1A",
            p_value_gsjs=0.001,
            structural_gates_passed_gsjs=True,
            confirmed_mean_se2=True,
            power=pow_ok,
            extra={},
        )
        for i in range(3)
    ]
    ent_035 = HypothesisEntry(
        hypothesis_uid=rec_035["f1_uid"],
        pool="CONTINUATION_S1_FULL",
        fdr_family="F1",
        spell_id=ts_f2a.tensor_id,
        family_name=ts_f2a.family,
        test_label="H1A",
        p_value_gsjs=0.035,
        structural_gates_passed_gsjs=rec_035["structural_gates_f1"],
        confirmed_mean_se2=True,
        power=pow_ok,
        extra={},
    )
    ledger_035 = build_fdr_ledger(peers + [ent_035], q_threshold=0.05)
    row_035 = ledger_035["by_uid"][rec_035["f1_uid"]]
    assert row_035["q_value_bh"] == pytest.approx(0.035)
    assert row_035["confirmed_g3"] is False

    # Caso B (positivo): misma trayectoria exacta con p_gls_bc = 0.020 <= 0.028 => confirmado
    monkeypatch.setattr(c3a_mod, "run_besag_clifford_two_stage", _make_bc_override(0.020))
    rec_020 = _evaluate_single_primary_tensor(ts_f2a, ctx=ctx, b_base=29, b_max=59, esc_thr=0.05)
    assert rec_020["structural_gates_f1"] is True

    # Verificar que todos los cortes del sismógrafo H1D_SEISMOGRAPH_POST1995_OOS caen estrictamente en year_ref >= 1996
    cfg = Gate2Config()
    yr_grid = np.arange(1980, 2025, dtype=np.int32)
    t_grid = yr_grid.astype(np.float64) + 0.5
    X_grid = np.column_stack((np.cos(0.2 * t_grid), np.sin(0.2 * t_grid)))
    post_idx = np.where(yr_grid >= 1996)[0]
    s_p0 = max(0, int(post_idx[0]) - int(cfg.seismograph_window_obs) + 1)
    cls_td, _ = get_topology_diagnostics(mode="auto")
    traj = _compute_prefix_trajectories(
        t_grid[s_p0:], X_grid[s_p0:], cls_td, int(cfg.seismograph_min_prefix_obs), int(cfg.seismograph_window_obs)
    )
    assert traj["cut_times"].size > 0
    assert float(np.min(traj["cut_times"])) >= 1996.0
