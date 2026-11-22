"""Tests unitarios y de integración sintética para `vault_loader.py`, `SAFEGUARD-1..3`, `fdr.py` y `monte_carlo.py`."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pytest

from etl.core.splits import QuarantineViolationError
from politopus.data_access import PoliTensorND
from politopus.gate3.contracts import load_gate3_contracts
from politopus.gate3.exceptions import ScopeLockViolationError
from politopus.gate3.fdr import HypothesisEntry, benjamini_hochberg_qvalues, build_fdr_ledger
from politopus.gate3.manifesto_q4 import _extract_turnover_episodes_from_counter, resolve_manifesto_q4_verdict
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage, stateless_stage_rng
from politopus.gate3.power_filter import PowerEligibility, evaluate_power_eligibility, map_family_to_design_id
from politopus.gate3.redteam_gate3 import _write_synthetic_npz, build_synthetic_tmp_project
from politopus.gate3.vault_loader import load_single_gate3_tensor, load_stage_vault_bundle
from politopus.io_utils import write_json_lf, write_text_lf


def test_vault_loader_wall1_wall2_r2_separation_and_gate2_exclusion(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    env = build_synthetic_tmp_project(tmp_path, repo_root)
    contracts = load_gate3_contracts(tmp_path)

    # Añadir un tensor sensitivity_R2 de USA y un tensor Caballo de Troya (ruta USA pero metadata interna ESP)
    t_ann = 1950.0 + np.arange(30, dtype=np.float64)
    yr_ann = t_ann.astype(np.int32)
    X_syn = np.column_stack((np.cos(0.2 * t_ann), np.sin(0.2 * t_ann)))

    rel_r2 = "data/canonical/by_country/USA/sensitivity_R2/USA_VDEM_IDEOL_R2_S1.npz"
    sha_r2, _ = _write_synthetic_npz(
        tmp_path / rel_r2,
        spell_id="SYN_USA_R2",
        country_iso3="USA",
        family="VDEM_IDEOL",
        clock_type="annual",
        channel_names=["vdem_econ_lr", "v2cacamps"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_ann,
        year_ref=yr_ann,
        X=X_syn,
        split_visibility="SENSITIVITY_R2_QUARANTINED",
    )

    rel_trojan = "data/canonical/by_country/USA/TROJAN_NON_USA.npz"
    sha_trojan, _ = _write_synthetic_npz(
        tmp_path / rel_trojan,
        spell_id="SYN_TROJAN_ESP",
        country_iso3="ESP",  # Cabecera interna ilegal para probar Muro 2
        family="VDEM_IDEOL",
        clock_type="annual",
        channel_names=["vdem_econ_lr", "v2cacamps"],
        causal_class="B",
        channel_causal_classes=["B", "B"],
        deterministic_counter=[False, False],
        wsindy_derivative_allowed=[True, True],
        t_years=t_ann,
        year_ref=yr_ann,
        X=X_syn,
    )

    splits_p = tmp_path / "data" / "canonical" / "splits_manifest.json"
    splits_data = json.loads(splits_p.read_text(encoding="utf-8"))
    splits_data["quarantined_relpaths"].extend([rel_r2, rel_trojan])
    splits_data["tensors"].append(
        {
            "relpath": rel_r2,
            "sha256": sha_r2,
            "country_iso3": "USA",
            "tensor_family": "VDEM_IDEOL",
            "allowed_in_gate2": False,
            "is_aggregate": False,
            "verdict": "ESPECTRAL",
        }
    )
    # Engañar Muro 1 en el manifiesto (country_iso3='USA') para obligar a que el Muro 2 atrape la cabecera ESP
    splits_data["tensors"].append(
        {
            "relpath": rel_trojan,
            "sha256": sha_trojan,
            "country_iso3": "USA",
            "tensor_family": "VDEM_IDEOL",
            "allowed_in_gate2": False,
            "is_aggregate": False,
            "verdict": "ESPECTRAL",
        }
    )
    new_sha = write_json_lf(splits_p, splits_data)
    write_text_lf(splits_p.with_suffix(".sha256"), f"{new_sha}  splits_manifest.json\n")

    # Muro 1 bloquea ESP, agregados y .parquet
    for forbidden_rel in (env["rel_esp"], env["rel_agg"], "data/canonical/panels/s2_oos_long.parquet"):
        with pytest.raises(ScopeLockViolationError):
            load_single_gate3_tensor(tmp_path / forbidden_rel, scope="usa-only", contracts=contracts, project_root=tmp_path)

    # Muro 2 bloquea Caballo de Troya con cabecera interna country_iso3 == 'ESP'
    with pytest.raises(ScopeLockViolationError, match="Muro 2"):
        load_single_gate3_tensor(tmp_path / rel_trojan, scope="usa-only", contracts=contracts, project_root=tmp_path)

    # Rebanada Gate 2 bloqueada permanentemente
    with pytest.raises(QuarantineViolationError):
        load_single_gate3_tensor(tmp_path / env["rel_g2"], scope="usa-only", contracts=contracts, project_root=tmp_path)

    # Quitar el troyano para probar load_stage_vault_bundle limpio con separación RC vs R2
    splits_data["tensors"] = [t for t in splits_data["tensors"] if t["relpath"] != rel_trojan]
    splits_data["quarantined_relpaths"] = [r for r in splits_data["quarantined_relpaths"] if r != rel_trojan]
    new_sha2 = write_json_lf(splits_p, splits_data)
    write_text_lf(splits_p.with_suffix(".sha256"), f"{new_sha2}  splits_manifest.json\n")

    bundle = load_stage_vault_bundle(project_root=tmp_path, scope="usa-only", contracts=contracts)
    assert len(bundle.primary_rc_tensors) == 2
    assert len(bundle.sensitivity_r2_tensors) == 1
    assert bundle.sensitivity_r2_tensors[0].tensor_id == "SYN_USA_R2"
    assert bundle.audit.non_usa_files_opened_count == 0
    assert bundle.audit.gate2_slices_skipped_count == 1


def test_safeguard3_power_filter_f1_only_confinement_for_f9_and_f10b() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    prereg = json.loads((repo_root / "docs" / "PREREGISTRO_v1.2_USA.json").read_text(encoding="utf-8"))

    t_f9 = 1828.0 + np.arange(50, dtype=np.float64) * 4.0
    t_f10b = 1952.0 + np.arange(27, dtype=np.float64) * 2.0
    des_f9 = map_family_to_design_id("USA_PRES_ELECTION_INCUMBENCY", t_f9)
    des_f10b = map_family_to_design_id("USA_ANES_PARTY_AFFECT_LIKES", t_f10b)
    assert des_f9 == "G12_ELECTORAL_42"
    assert des_f10b == "G5_ELECTORAL_14_HIGH"

    # En F1 (H1a), ambos caen bajo 0.85 (0.8293 y 0.5468) y van a underpowered_registry
    p_f9_f1 = evaluate_power_eligibility(des_f9, "F1", prereg)
    p_f10b_f1 = evaluate_power_eligibility(des_f10b, "F1", prereg)
    assert p_f9_f1.routed_to_underpowered_registry is True and p_f9_f1.eligible_for_fdr is False
    assert p_f10b_f1.routed_to_underpowered_registry is True and p_f10b_f1.eligible_for_fdr is False
    assert p_f9_f1.gsjs_mean_sensitivity_ref == pytest.approx(0.8293, abs=1e-3)
    assert p_f10b_f1.gsjs_mean_sensitivity_ref == pytest.approx(0.5468, abs=1e-3)

    # En F1_Q4, F2, F3 y F4 permanecen 100% elegibles y activos (SAFEGUARD-3)
    for active_fam in ("F1_Q4", "F2", "F3", "F4"):
        el_9 = evaluate_power_eligibility(des_f9, active_fam, prereg)
        el_10b = evaluate_power_eligibility(des_f10b, active_fam, prereg)
        assert el_9.eligible_for_fdr is True and el_9.routed_to_underpowered_registry is False
        assert el_10b.eligible_for_fdr is True and el_10b.routed_to_underpowered_registry is False

    # Verificar en fdr.py que un intento ilegal de desviar F3 o F1_Q4 a underpowered_registry lanza RuntimeError
    illegal_pow = PowerEligibility(
        design_id="G5_ELECTORAL_14_HIGH",
        fdr_family="F3",
        gsjs_mean_sensitivity_ref=0.5468,
        mean_se2_sensitivity_ref=0.50,
        gsjs_h1c_sensitivity=1.0,
        mean_se2_h1c_sensitivity=1.0,
        threshold=0.85,
        eligible_for_fdr=False,
        routed_to_underpowered_registry=True,
        pessimistic_not_robust=False,
    )
    bad_ent = HypothesisEntry(
        hypothesis_uid="F3::CONTINUATION_S1_FULL::BAD",
        pool="CONTINUATION_S1_FULL",
        fdr_family="F3",
        spell_id="SYN",
        family_name="USA_ANES_PARTY_AFFECT_LIKES",
        test_label="Q5",
        p_value_gsjs=0.01,
        structural_gates_passed_gsjs=True,
        confirmed_mean_se2=True,
        power=illegal_pow,
        extra={},
    )
    with pytest.raises(RuntimeError, match="SAFEGUARD-3"):
        build_fdr_ledger([bad_ent])


def test_besag_clifford_two_stage_superuniformity_and_bh_monotonicity() -> None:
    # Monotonía exacta BH
    q = benjamini_hochberg_qvalues([0.004, 0.031, 0.018, 0.250])
    assert q.shape == (4,)
    assert q[0] <= q[2] <= q[1] <= q[3]

    # No escalada cuando p1 > 0.05
    res_hi = run_besag_clifford_two_stage(
        master_seed=2026,
        spell_id="SP1",
        noise_regime="GSJS",
        test_id="T1",
        b_base=999,
        b_max=4999,
        eval_fn=lambda b, _rng: (0.12, {"b": b}),
    )
    assert res_hi.escalated is False
    assert res_hi.b_stage2 == 0
    assert res_hi.p_bc == pytest.approx(0.12)

    # Escalada independiente cuando p1 <= 0.05
    res_lo = run_besag_clifford_two_stage(
        master_seed=2026,
        spell_id="SP1",
        noise_regime="GSJS",
        test_id="T2",
        b_base=999,
        b_max=4999,
        eval_fn=lambda b, _rng: (0.012 if b == 999 else 0.0034, {"b": b}),
    )
    assert res_lo.escalated is True
    assert res_lo.b_stage2 == 4999
    assert res_lo.p_bc == pytest.approx(0.0034)

    # Super-uniformidad Monte Carlo bajo H_0 exacto (4,000 réplicas vectorizadas con B_base=99, B_max=499)
    rng = np.random.default_rng(12345)
    n_rep = 4000
    t_obs = rng.uniform(0.0, 1.0, size=n_rep)
    t_s1 = rng.uniform(0.0, 1.0, size=(n_rep, 99))
    c1 = np.sum(t_s1 >= t_obs[:, None], axis=1)
    p1 = (1.0 + c1) / 100.0
    esc = p1 <= 0.05
    p_bc = p1.copy()
    n_esc = int(np.sum(esc))
    if n_esc > 0:
        t_s2 = rng.uniform(0.0, 1.0, size=(n_esc, 499))
        c2 = np.sum(t_s2 >= t_obs[esc, None], axis=1)
        p_bc[esc] = (1.0 + c2) / 500.0

    fpr_05 = float(np.mean(p_bc <= 0.05))
    fpr_01 = float(np.mean(p_bc <= 0.01))
    assert fpr_05 <= 0.058, f"Violación super-uniformidad a 0.05: {fpr_05}"
    assert fpr_01 <= 0.016, f"Violación super-uniformidad a 0.01: {fpr_01}"

    # Determinismo sin estado respecto al orden de evaluación
    r_a1, _ = stateless_stage_rng(99, "SPELL_X", "GSJS", "GLS", 1)
    r_b1, _ = stateless_stage_rng(99, "SPELL_Y", "GSJS", "GLS", 1)
    _ = r_b1.normal(size=10)
    r_a2, _ = stateless_stage_rng(99, "SPELL_X", "GSJS", "GLS", 1)
    assert np.array_equal(r_a1.normal(size=16), r_a2.normal(size=16))


def test_vault_loader_blocks_1byte_corrupted_usa_npz(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    env = build_synthetic_tmp_project(tmp_path, repo_root)
    contracts = load_gate3_contracts(tmp_path)

    usa_npz = tmp_path / env["rel_usa_th"]
    orig_bytes = usa_npz.read_bytes()
    # Corromper 1 byte al final del .npz autorizado de USA sin actualizar splits_manifest.json
    usa_npz.write_bytes(orig_bytes[:-1] + bytes([orig_bytes[-1] ^ 0xFF]))
    try:
        with pytest.raises(QuarantineViolationError, match="Hash SHA-256 inválido"):
            load_single_gate3_tensor(usa_npz, scope="usa-only", contracts=contracts, project_root=tmp_path)
    finally:
        usa_npz.write_bytes(orig_bytes)


def test_q4_f9_consecutive_single_term_4y_4y_4y_episodes_and_arm4a_lengthening() -> None:
    # Serie F9 con secuencia final tipo 2012(win,4y)->2016(lose,8y)->2020(lose,4y)->2024(lose,4y)
    years = np.array([1992, 1996, 2000, 2004, 2008, 2012, 2016, 2020, 2024], dtype=np.int32)
    t_yrs = years.astype(np.float64) + 0.85
    # Duraciones previas a cada elección:
    # 1992: Rep lleva 12y y pierde (EV=31)
    # 1996: Dem lleva 4y y gana (EV=70)
    # 2000: Dem lleva 8y y pierde (EV=49.4)
    # 2004: Rep lleva 4y y gana (EV=53.2)
    # 2008: Rep lleva 8y y pierde (EV=32.2)
    # 2012: Dem lleva 4y y gana (EV=61.7)
    # 2016: Dem lleva 8y y pierde (EV=42.2) -> corte!
    # 2020: Rep lleva 4y y pierde (EV=43.1) -> corte (4y -> 4y)!
    # 2024: Dem lleva 4y y pierde (EV=42.0) -> episodio propio [8, 9)!
    tenure = np.array([12.0, 4.0, 8.0, 4.0, 8.0, 4.0, 8.0, 4.0, 4.0], dtype=np.float64)
    ev_share = np.array([31.0, 70.0, 49.4, 53.2, 32.2, 61.7, 42.2, 43.1, 42.0], dtype=np.float64)
    pv_margin = ev_share - 50.0
    X = np.column_stack((pv_margin, ev_share, tenure))

    ts_f9 = PoliTensorND(
        tensor_id="SYN_F9_4Y4Y4Y",
        relpath="data/canonical/by_country/USA/SYN_F9_4Y4Y4Y.npz",
        country_iso3="USA",
        family="USA_PRES_ELECTION_INCUMBENCY",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="MIXED",
        gate2_bucket="gate3_vault",
        channel_names=("incumbent_party_pop_vote_margin_2p", "incumbent_party_ev_share", "incumbent_wh_tenure_yr_pre_elec"),
        channel_causal_classes=("A", "A", "A"),
        channel_se_semantics=("none", "none", "exact_count"),
        deterministic_counter=(False, False, True),
        wsindy_derivative_allowed=(True, True, False),
        t_years=t_yrs,
        year_ref=years,
        X=X,
        X_raw=X,
        se=np.full_like(X, np.nan),
        exog_shock_flag=np.zeros(years.size, dtype=np.uint8),
        meta={},
    )

    _, _, event_y, episodes = _extract_turnover_episodes_from_counter(ts_f9, 2)
    assert list(event_y.astype(int)) == [1, 0, 1, 0, 1, 0, 1, 1, 1]
    # Verificar que 2016 ([5,7)), 2020 ([7,8)) y 2024 ([8,9)) NO se fusionan en un único episodio
    assert episodes == [(0, 1), (1, 3), (3, 5), (5, 7), (7, 8), (8, 9)]

    # Verificar que un alargamiento real en Arm 4A (slope > +0.035 y p_bc <= 0.017) bloquea CONFIRMADA/MATIZADA
    fake_fdr = {
        "by_uid": {
            "F1_Q4::ARM4B1_PRIMARY::SYN": {"confirmed_g3": True},
            "F1_Q4::ARM4B2_PRIMARY::SYN": {"confirmed_g3": True},
        }
    }
    q4_with_lengthening = {
        "arm_4a": [{"uid": "F1_Q4::ARM4A::LONG", "slope_yr_per_yr": 0.062, "p_bc": 0.010}],
        "arm_4b1_hazard": [{"uid": "F1_Q4::ARM4B1_PRIMARY::SYN", "accelerates_directionally": True}],
        "arm_4b2_wear": [{"uid": "F1_Q4::ARM4B2_PRIMARY::SYN", "accelerates_directionally": True}],
    }
    v_len = resolve_manifesto_q4_verdict(
        scope="usa-only", q4_arms=q4_with_lengthening, fdr_ledger=fake_fdr, wwz_drift_alpha=0.017
    )
    assert v_len["verdict"] == "REFUTADA"
