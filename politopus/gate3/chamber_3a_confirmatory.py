"""Orquestador de la Cámara `3A` (Tribunal Confirmatorio Congelado) de `Gate 3` (`v1.3.2`).

100% determinista bajo el prerregistro sellado:
  - Resuelve `BH-FDR` separado en `PRIMARY_BLIND` y `CONTINUATION_S1_FULL` (`D4 = A`).
  - Aplica `Besag-Clifford` (`999 -> 4,999`, `D2 = A`).
  - Enruta bajo `SAFEGUARD-3` (`D1 = A`) únicamente `F1` (`H1a`) a `underpowered_registry`.
  - Incorpora la cláusula hermenéutica obligatoria `W-F8-PARITY` (`SAFEGUARD-1`) sin mutar `PLANE_REGISTRY_V12`.
  - Lacra `chamber_3a/3a_execution_receipt.sha256` e impide re-ejecuciones (`MasterRunAlreadySealedError`).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliSeries, PoliTensorND
from politopus.decision import evaluate_series_decisions
from politopus.engine_bridge import get_topology_diagnostics
from politopus.gate3.continuation import (
    assert_not_isolated_modern_holdout_slice,
    evaluate_prospective_continuation_1996,
)
from politopus.gate3.exceptions import MasterRunAlreadySealedError
from politopus.gate3.fdr import HypothesisEntry, build_fdr_ledger
from politopus.gate3.figures_svg import render_stage_3a_svgs
from politopus.gate3.manifesto_q1 import evaluate_manifesto_q1
from politopus.gate3.manifesto_q2 import evaluate_manifesto_q2
from politopus.gate3.manifesto_q3 import evaluate_manifesto_q3
from politopus.gate3.manifesto_q4 import (
    build_q4_hypothesis_entries_and_arm_outputs,
    resolve_manifesto_q4_verdict,
)
from politopus.gate3.manifesto_q5 import (
    build_q5_hypothesis_entries_and_outputs,
    resolve_manifesto_q5_verdict,
)
from politopus.gate3.monte_carlo import resolve_mc_params, run_besag_clifford_two_stage, stateless_stage_rng
from politopus.gate3.power_filter import evaluate_power_eligibility, map_family_to_design_id
from politopus.gate3.preflight import PreflightContext
from politopus.gate3.vault_loader import (
    LoadedVaultBundle,
    extract_h1d_tipo_a_plane,
    load_stage_vault_bundle,
    project_primary_2d_plane,
)
from politopus.geometry import evaluate_phase_geometry_and_chirality
from politopus.io_utils import write_json_lf, write_text_lf
from politopus.noise import compute_dual_observation_weights
from politopus.pipeline import analyze_poli_series
from politopus.seismograph import evaluate_causal_seismograph
from politopus.spectral import evaluate_gls_against_red_null

S1_COUNTRIES = {"USA", "GBR", "CRI", "SWE", "NLD", "DEU"}


def _evaluate_single_primary_tensor(
    ts: PoliTensorND,
    *,
    ctx: PreflightContext,
    b_base: int,
    b_max: int,
    esc_thr: float,
) -> Dict[str, Any]:
    cfg: Gate2Config = ctx.cfg
    assert_not_isolated_modern_holdout_slice(ts.year_ref, ts.t_years, tensor_id=ts.tensor_id)
    ps = project_primary_2d_plane(ts)
    design_id = map_family_to_design_id(ts.family, ts.t_years)
    pow_f1 = evaluate_power_eligibility(design_id, "F1", ctx.prereg)

    # 1. Corrida base determinista del motor congelado en GSJS y MEAN_SE2
    rng_gsjs, _ = stateless_stage_rng(cfg.master_seed, ts.tensor_id, "GSJS", "ANALYZE_POLI_SERIES", 1)
    rng_mse2, _ = stateless_stage_rng(cfg.master_seed, ts.tensor_id, "MEAN_SE2", "ANALYZE_POLI_SERIES", 1)

    res_gsjs = analyze_poli_series(
        ps,
        noise_regime="GSJS",
        cfg=cfg,
        compute_wwz=True,
        run_wwz_drift=False,
        pessimistic_not_robust=False,
        below_detectability_frontier=not pow_f1.eligible_for_fdr,
        rng=rng_gsjs,
    )
    res_mse2 = analyze_poli_series(
        ps,
        noise_regime="MEAN_SE2",
        cfg=cfg,
        compute_wwz=False,
        run_wwz_drift=False,
        pessimistic_not_robust=pow_f1.pessimistic_not_robust,
        below_detectability_frontier=not pow_f1.eligible_for_fdr,
        rng=rng_mse2,
    )

    # 2. Besag-Clifford de dos etapas sobre GLS (H1a) y Quiralidad 2D (H1b en conjugate_2d)
    w_gsjs, _ = compute_dual_observation_weights(
        ps.t_years,
        ps.X,
        ps.se,
        regime="GSJS",
        conventional_eta_opt=cfg.conventional_eta_opt,
        conventional_eta_pes=cfg.conventional_eta_pes,
    )
    is_conj = ps.pair_mode == "conjugate_2d"

    def _gls_bc_fn(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
        g = evaluate_gls_against_red_null(
            ps.t_years,
            ps.X[:, 0],
            w_gsjs[:, 0],
            values_secondary=ps.X[:, 1] if is_conj else None,
            weights_secondary=w_gsjs[:, 1] if is_conj else None,
            n_surrogates=n_surr,
            min_cycles_in_span=cfg.gls_min_cycles_in_span,
            nyquist_factor=cfg.gls_nyquist_factor,
            oversample=cfg.gls_oversample,
            daniell_half_bins=cfg.gls_daniell_half_bins,
            bg_floor=cfg.gls_bg_floor,
            rng=rng,
        )
        return float(g["p_value"]), {"peak_period_yr": round(float(g["peak_period_yr"]), 4)}

    bc_gls = run_besag_clifford_two_stage(
        master_seed=cfg.master_seed,
        spell_id=ts.tensor_id,
        noise_regime="GSJS",
        test_id="H1A_GLS_REDFIT",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
        eval_fn=_gls_bc_fn,
    )

    bc_chir_p: Optional[float] = None
    if is_conj:
        def _chir_bc_fn(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
            gm = evaluate_phase_geometry_and_chirality(
                ps.t_years,
                ps.X,
                pair_mode=ps.pair_mode,
                weights=w_gsjs,
                lambda_scale=cfg.spline_lambda_scale,
                spline_n_grid=cfg.spline_lambda_grid_size,
                spline_log10_min=cfg.spline_lambda_log10_min,
                spline_log10_max=cfg.spline_lambda_log10_max,
                n_chirality_surrogates=n_surr,
                rng=rng,
            )
            return float(gm["chirality_2d_p_value"]), {"lz_trap_obs": round(float(gm["lz_trap_observed_xy"]), 5)}

        bc_chir = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=ts.tensor_id,
            noise_regime="GSJS",
            test_id="H1B_CHIRALITY_2D",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=esc_thr,
            eval_fn=_chir_bc_fn,
        )
        bc_chir_p = bc_chir.p_bc

    # Evaluar reglas compuestas exactas de H1a con p-valores Besag-Clifford y alfas calibrados de Gate2Config
    gls_for_dec = dict(res_gsjs["gls"])
    gls_for_dec["p_value"] = bc_gls.p_bc
    geom_full = evaluate_phase_geometry_and_chirality(
        ps.t_years,
        ps.X,
        pair_mode=ps.pair_mode,
        weights=w_gsjs,
        lambda_scale=cfg.spline_lambda_scale,
        spline_n_grid=cfg.spline_lambda_grid_size,
        spline_log10_min=cfg.spline_lambda_log10_min,
        spline_log10_max=cfg.spline_lambda_log10_max,
        n_chirality_surrogates=0,
    )
    geom_full["chirality_2d_p_value"] = bc_chir_p if bc_chir_p is not None else 1.0
    dec_struct = evaluate_series_decisions(
        cfg=cfg,
        gls_res=gls_for_dec,
        wwz_res=res_gsjs["wwz"],
        geom_res=geom_full,
        wsindy_res=res_gsjs["wsindy"],
        extremes_res=res_gsjs["extremes"],
        n_obs=int(ps.t_years.size),
        span_yr=float(ps.t_years[-1] - ps.t_years[0]),
        pessimistic_not_robust=False,
        below_detectability_frontier=False,
    )
    structural_gates_f1 = bool(dec_struct["cycle_detected"])

    # 3. Continuación prospectiva <= 1995 -> >= 1996 (PRIMARY_BLIND)
    cont_1996 = evaluate_prospective_continuation_1996(
        ps,
        cfg=cfg,
        noise_regime="GSJS",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )

    # 4. Sismógrafo causal H1d sobre plano Tipo A (§8.2)
    ps_a, status_a, chans_a = extract_h1d_tipo_a_plane(ts)
    h1d_full_res: Dict[str, Any] = {"status": status_a, "evaluated": False, "channels": list(chans_a)}
    h1d_oos_res: Dict[str, Any] = {"status": "NOT_APPLICABLE", "evaluated": False}

    if ps_a is not None and status_a.startswith("OK"):
        def _seis_full_fn(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
            s_out = evaluate_causal_seismograph(
                ps_a.t_years,
                ps_a.X,
                causal_class=ps_a.causal_class,
                exog_shock_flag=ps_a.exog_shock_flag,
                min_prefix_obs=cfg.seismograph_min_prefix_obs,
                window_obs=cfg.seismograph_window_obs,
                n_surrogates=n_surr,
                alpha=cfg.alpha_level,
                rng=rng,
            )
            return float(s_out.get("p_value_2d", 1.0)), {
                "tau_re_lambda_2d": round(float(s_out.get("tau_re_lambda_2d", 0.0)), 5),
                "n_prefixes": int(s_out.get("n_prefixes_evaluated", 0)),
                "inner_status": str(s_out.get("status", "OK")),
            }

        bc_seis = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=ts.tensor_id,
            noise_regime="GSJS",
            test_id="H1D_SEISMOGRAPH_FULL",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=esc_thr,
            eval_fn=_seis_full_fn,
        )
        if int(bc_seis.payload.get("n_prefixes", 0)) > 0:
            h1d_full_res = {
                "status": "OK",
                "evaluated": True,
                "channels": list(chans_a),
                "p_bc": bc_seis.p_bc,
                **bc_seis.payload,
            }

        # Prefijo prospectivo puro sobre ventana moderna >= 1996 (todos los cortes caen en year_ref >= 1996)
        post_idx = np.where(ps_a.year_ref >= 1996)[0]
        if post_idx.size >= int(cfg.seismograph_min_prefix_obs) + 3:
            s_p0 = max(0, int(post_idx[0]) - int(cfg.seismograph_window_obs) + 1)
            t_mod = ps_a.t_years[s_p0:]
            X_mod = ps_a.X[s_p0:]
            shk_mod = ps_a.exog_shock_flag[s_p0:]

            def _seis_oos_fn(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
                s_o = evaluate_causal_seismograph(
                    t_mod,
                    X_mod,
                    causal_class=ps_a.causal_class,
                    exog_shock_flag=shk_mod,
                    min_prefix_obs=cfg.seismograph_min_prefix_obs,
                    window_obs=cfg.seismograph_window_obs,
                    n_surrogates=n_surr,
                    alpha=cfg.alpha_level,
                    rng=rng,
                )
                return float(s_o.get("p_value_2d", 1.0)), {
                    "tau_re_lambda_2d": round(float(s_o.get("tau_re_lambda_2d", 0.0)), 5),
                    "n_prefixes": int(s_o.get("n_prefixes_evaluated", 0)),
                }

            bc_seis_oos = run_besag_clifford_two_stage(
                master_seed=cfg.master_seed,
                spell_id=ts.tensor_id,
                noise_regime="GSJS",
                test_id="H1D_SEISMOGRAPH_POST1995_OOS",
                b_base=b_base,
                b_max=b_max,
                escalation_p_threshold=esc_thr,
                eval_fn=_seis_oos_fn,
            )
            if int(bc_seis_oos.payload.get("n_prefixes", 0)) > 0:
                h1d_oos_res = {
                    "status": "OK",
                    "evaluated": True,
                    "p_bc": bc_seis_oos.p_bc,
                    **bc_seis_oos.payload,
                }

    # SAFEGUARD-1: adjuntar cláusula W-F8-PARITY cuando aplica
    parity_note: Optional[str] = None
    if ts.family in {"USA_EXEC_APPROVAL_QUARTERLY", "USA_EXEC_COMPETITION_BIENNIAL"}:
        parity_note = "W-F8-PARITY: P-even x P-odd structural cancellation in primary H1b plane; see Q4 Arm 4B.2 & H1d."

    pool_full = "CONTINUATION_S1_FULL" if ts.country_iso3 in S1_COUNTRIES else "PRIMARY_BLIND"
    f1_uid = f"F1::{pool_full}::{ts.tensor_id}"

    return {
        "tensor_id": ts.tensor_id,
        "relpath": ts.relpath,
        "country_iso3": ts.country_iso3,
        "family": ts.family,
        "clock_type": ts.clock_type,
        "n_obs": int(ts.t_years.size),
        "span_yr": round(float(ts.t_years[-1] - ts.t_years[0]), 4),
        "year_start": int(ts.year_ref[0]),
        "year_end": int(ts.year_ref[-1]),
        "design_id": design_id,
        "plane_id": ps.plane_id,
        "pair_mode": ps.pair_mode,
        "f1_uid": f1_uid,
        "pool_full": pool_full,
        "power_f1": pow_f1,
        "p_gls_bc": round(bc_gls.p_bc, 6),
        "p_chirality_bc": round(bc_chir_p, 6) if bc_chir_p is not None else None,
        "structural_gates_f1": structural_gates_f1,
        "confirmed_mean_se2_f1": bool(res_mse2.get("cycle_detected", False)),
        "gsjs": res_gsjs,
        "mean_se2": {
            "cycle_detected": bool(res_mse2.get("cycle_detected", False)),
            "chirality_detected": bool(res_mse2.get("chirality_detected", False)),
            "horseshoe_detected": bool(res_mse2.get("horseshoe_detected", False)),
            "verdict_h1a": res_mse2.get("verdict_h1a"),
        },
        "continuation_1996": cont_1996,
        "h1d_full": h1d_full_res,
        "h1d_post1995_oos": h1d_oos_res,
        "interpretive_safeguard_note": parity_note,
        "projected_ps": ps,
    }


def execute_chamber_3a(
    ctx: PreflightContext,
    *,
    output_dir: Optional[Path] = None,
    workers: int = 4,
    b_base_override: Optional[int] = None,
    b_max_override: Optional[int] = None,
    allow_ephemeral_verify: bool = False,
    vault_bundle: Optional[LoadedVaultBundle] = None,
) -> Dict[str, Any]:
    """Ejecuta y sella con `.sha256` toda la Cámara `3A` de la etapa activa."""
    stage_cfg = ctx.contracts.get_stage_contract(ctx.scope)
    stage_root = (output_dir or (ctx.project_root / str(stage_cfg["output_root"]))).resolve()
    c3a_dir = stage_root / "chamber_3a"
    receipt_sha_path = c3a_dir / "3a_execution_receipt.sha256"

    if receipt_sha_path.is_file() and not allow_ephemeral_verify:
        raise MasterRunAlreadySealedError(
            f"Bloqueo de Corrida Maestra Única: '{receipt_sha_path}' ya está sellado. "
            "Los veredictos confirmatorios de la Cámara 3A son inmutables."
        )

    c3a_dir.mkdir(parents=True, exist_ok=True)
    b_base, b_max, esc_thr = resolve_mc_params(
        ctx.prereg, b_base_override=b_base_override, b_max_override=b_max_override
    )

    aw_pools = ctx.prereg.get("gate3_analysis_plan", {}).get("active_wave_and_pools", {})
    sealed_fams = (
        aw_pools.get("usa_stage1_sealed_families")
        if ctx.scope == "usa-only"
        else aw_pools.get("sealed_families")
    )

    bundle = vault_bundle or load_stage_vault_bundle(
        project_root=ctx.project_root,
        scope=ctx.scope,
        contracts=ctx.contracts,
        sealed_families=sealed_fams,
    )

    n_workers = max(1, int(workers))
    if n_workers == 1 or len(bundle.primary_rc_tensors) <= 1:
        raw_spell_records = [
            _evaluate_single_primary_tensor(ts, ctx=ctx, b_base=b_base, b_max=b_max, esc_thr=esc_thr)
            for ts in bundle.primary_rc_tensors
        ]
    else:
        # Pre-calentar en el hilo principal la caché aislada de KineTopus para evitar carrera en sys.modules
        _ = get_topology_diagnostics(mode="auto")
        with ThreadPoolExecutor(max_workers=n_workers) as pool_exec:
            futs = [
                pool_exec.submit(
                    _evaluate_single_primary_tensor,
                    ts,
                    ctx=ctx,
                    b_base=b_base,
                    b_max=b_max,
                    esc_thr=esc_thr,
                )
                for ts in bundle.primary_rc_tensors
            ]
            raw_spell_records = [f.result() for f in futs]

    # Auditoría ligera sobre sensitivity_R2 (fuera de BH-FDR)
    r2_records: List[Dict[str, Any]] = []
    for ts_r2 in bundle.sensitivity_r2_tensors:
        ps_r2 = project_primary_2d_plane(ts_r2)
        rng_r2, _ = stateless_stage_rng(ctx.cfg.master_seed, ts_r2.tensor_id, "GSJS", "R2_AUDIT", 1)
        out_r2 = analyze_poli_series(ps_r2, noise_regime="GSJS", cfg=ctx.cfg, compute_wwz=False, rng=rng_r2)
        r2_records.append(
            {
                "tensor_id": ts_r2.tensor_id,
                "family": ts_r2.family,
                "n_obs": int(ts_r2.t_years.size),
                "cycle_detected_gsjs": bool(out_r2.get("cycle_detected", False)),
                "horseshoe_detected_gsjs": bool(out_r2.get("horseshoe_detected", False)),
            }
        )

    # Construir entradas BH-FDR para F1, F2 y F4 (excluyendo VOTEVIEW_HOUSE legado que no duplica F2a/F3a)
    fdr_entries_f1_f2_f4: List[HypothesisEntry] = []
    for rec in raw_spell_records:
        fam = str(rec["family"])
        ts_id = str(rec["tensor_id"])
        pool_full = str(rec["pool_full"])
        des_id = str(rec["design_id"])

        if fam != "VOTEVIEW_HOUSE":
            fdr_entries_f1_f2_f4.append(
                HypothesisEntry(
                    hypothesis_uid=str(rec["f1_uid"]),
                    pool=pool_full,
                    fdr_family="F1",
                    spell_id=ts_id,
                    family_name=fam,
                    test_label="H1A_CYCLE_DETECTION",
                    p_value_gsjs=float(rec["p_gls_bc"]),
                    structural_gates_passed_gsjs=bool(rec["structural_gates_f1"]),
                    confirmed_mean_se2=bool(rec["confirmed_mean_se2_f1"]),
                    power=rec["power_f1"],
                    extra={"plane_id": rec["plane_id"]},
                )
            )

        if rec["p_chirality_bc"] is not None and fam != "VOTEVIEW_HOUSE":
            pow_f2 = evaluate_power_eligibility(des_id, "F2", ctx.prereg)
            lz_obs = float(rec["gsjs"]["geometry"]["lz_trap_observed_xy"])
            p_chir_val = float(rec["p_chirality_bc"])
            fdr_entries_f1_f2_f4.append(
                HypothesisEntry(
                    hypothesis_uid=f"F2::{pool_full}::CHIRALITY::{ts_id}",
                    pool=pool_full,
                    fdr_family="F2",
                    spell_id=ts_id,
                    family_name=fam,
                    test_label="H1B_CHIRALITY_2D",
                    p_value_gsjs=p_chir_val,
                    structural_gates_passed_gsjs=bool(
                        abs(lz_obs) >= float(ctx.cfg.min_lz_conjugate_2d)
                        and p_chir_val <= float(ctx.cfg.chirality_alpha)
                    ),
                    confirmed_mean_se2=bool(rec["mean_se2"]["chirality_detected"]),
                    power=pow_f2,
                    extra={"lz_trap_obs": rec["gsjs"]["geometry"]["lz_trap_observed_xy"]},
                )
            )

        cont = rec["continuation_1996"]
        if cont.get("prospective_evaluated") and fam != "VOTEVIEW_HOUSE":
            pow_f2_oos = evaluate_power_eligibility(des_id, "F2", ctx.prereg)
            fdr_entries_f1_f2_f4.append(
                HypothesisEntry(
                    hypothesis_uid=f"F2::PRIMARY_BLIND::OOS_PHASE::{ts_id}",
                    pool="PRIMARY_BLIND",
                    fdr_family="F2",
                    spell_id=ts_id,
                    family_name=fam,
                    test_label="H1B_PROSPECTIVE_PHASE_1996_2026",
                    p_value_gsjs=float(cont["p_value_bc"]),
                    structural_gates_passed_gsjs=bool(float(cont["prospective_phase_alignment_cos"]) > 0.30),
                    confirmed_mean_se2=bool(float(cont["p_value_bc"]) <= 0.05 and float(cont["prospective_phase_alignment_cos"]) > 0.30),
                    power=pow_f2_oos,
                    extra={"cos_oos": cont["prospective_phase_alignment_cos"]},
                )
            )

        h1d_full = rec["h1d_full"]
        if h1d_full.get("evaluated"):
            pow_f4 = evaluate_power_eligibility(des_id, "F4", ctx.prereg)
            tau_f = float(h1d_full.get("tau_re_lambda_2d", 0.0))
            fdr_entries_f1_f2_f4.append(
                HypothesisEntry(
                    hypothesis_uid=f"F4::{pool_full}::CSD_FULL::{ts_id}",
                    pool=pool_full,
                    fdr_family="F4",
                    spell_id=ts_id,
                    family_name=fam,
                    test_label="H1D_SEISMOGRAPH_FULL",
                    p_value_gsjs=float(h1d_full["p_bc"]),
                    structural_gates_passed_gsjs=bool(tau_f > 0.0),
                    confirmed_mean_se2=bool(float(h1d_full["p_bc"]) <= 0.05 and tau_f > 0.0),
                    power=pow_f4,
                    extra={"tau_re_lambda_2d": tau_f},
                )
            )

        h1d_oos = rec["h1d_post1995_oos"]
        if h1d_oos.get("evaluated"):
            pow_f4_oos = evaluate_power_eligibility(des_id, "F4", ctx.prereg)
            tau_o = float(h1d_oos.get("tau_re_lambda_2d", 0.0))
            fdr_entries_f1_f2_f4.append(
                HypothesisEntry(
                    hypothesis_uid=f"F4::PRIMARY_BLIND::CSD_POST1995::{ts_id}",
                    pool="PRIMARY_BLIND",
                    fdr_family="F4",
                    spell_id=ts_id,
                    family_name=fam,
                    test_label="H1D_SEISMOGRAPH_POST1995_OOS",
                    p_value_gsjs=float(h1d_oos["p_bc"]),
                    structural_gates_passed_gsjs=bool(tau_o > 0.0),
                    confirmed_mean_se2=bool(float(h1d_oos["p_bc"]) <= 0.05 and tau_o > 0.0),
                    power=pow_f4_oos,
                    extra={"tau_re_lambda_2d": tau_o},
                )
            )

    # Pre-evaluación exacta de F1 para activar Arm 4A condicionado a CICLO_CONFIRMADO_G3 == True
    prelim_ledger = build_fdr_ledger(fdr_entries_f1_f2_f4, q_threshold=ctx.cfg.fdr_q_gate3)
    f1_confirmed_uids = {
        uid for uid, row in prelim_ledger["by_uid"].items()
        if row.get("fdr_family") == "F1" and bool(row.get("confirmed_g3", False))
    }

    q4_entries, q4_arms = build_q4_hypothesis_entries_and_arm_outputs(
        tensors=bundle.primary_rc_tensors,
        spell_records=raw_spell_records,
        f1_confirmed_uids=f1_confirmed_uids,
        prereg=ctx.prereg,
        cfg=ctx.cfg,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )
    q5_entries, q5_records = build_q5_hypothesis_entries_and_outputs(
        scope=ctx.scope,
        tensors=bundle.primary_rc_tensors,
        prereg=ctx.prereg,
        cfg=ctx.cfg,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )

    all_entries = fdr_entries_f1_f2_f4 + q4_entries + q5_entries
    fdr_ledger = build_fdr_ledger(all_entries, q_threshold=ctx.cfg.fdr_q_gate3)

    projected_all = [r["projected_ps"] for r in raw_spell_records]
    v_q1 = evaluate_manifesto_q1(
        scope=ctx.scope, spell_records=raw_spell_records, fdr_ledger=fdr_ledger, r2_records=r2_records
    )
    v_q2 = evaluate_manifesto_q2(
        scope=ctx.scope, projected_series=projected_all, cfg=ctx.cfg,
        b_base=b_base, b_max=b_max, escalation_p_threshold=esc_thr,
    )
    v_q3 = evaluate_manifesto_q3(
        scope=ctx.scope, projected_series=projected_all, cfg=ctx.cfg,
        b_base=b_base, b_max=b_max, escalation_p_threshold=esc_thr,
    )
    v_q4 = resolve_manifesto_q4_verdict(
        scope=ctx.scope,
        q4_arms=q4_arms,
        fdr_ledger=fdr_ledger,
        wwz_drift_alpha=float(ctx.cfg.wwz_drift_alpha),
    )
    v_q5 = resolve_manifesto_q5_verdict(scope=ctx.scope, q5_records=q5_records, fdr_ledger=fdr_ledger)

    fig_hashes = render_stage_3a_svgs(
        stage_root,
        spell_records=raw_spell_records,
        q4_verdict=v_q4,
        q5_verdict=v_q5,
        fdr_ledger=fdr_ledger,
    )

    # Limpiar objetos en memoria (PoliSeries / PowerEligibility) antes de serializar JSON
    serializable_spells: List[Dict[str, Any]] = []
    for rec in raw_spell_records:
        clean_r = {k: v for k, v in rec.items() if k not in {"projected_ps", "power_f1"}}
        f1_row = fdr_ledger["by_uid"].get(str(rec["f1_uid"]), {})
        clean_r["f1_q_value_bh"] = f1_row.get("q_value_bh")
        clean_r["f1_confirmed_g3"] = bool(f1_row.get("confirmed_g3", False))
        clean_r["f1_epistemic_status"] = f1_row.get("epistemic_status", "N/A")
        serializable_spells.append(clean_r)

    spell_json_payload = {
        "schema": "gate3_3a_spell_results_v1.3.2",
        "scope": ctx.scope,
        "stage_id": ctx.stage_id,
        "n_primary_rc_spells": len(serializable_spells),
        "n_sensitivity_r2_spells": len(r2_records),
        "spells": serializable_spells,
        "sensitivity_r2_audit": r2_records,
    }
    verdicts_payload = {
        "schema": "gate3_3a_manifesto_verdicts_v1.3.2",
        "scope": ctx.scope,
        "stage_id": ctx.stage_id,
        "prereg_sha256": ctx.prereg_sha256,
        "interpretive_safeguards": {
            "W-F8-PARITY": dict(ctx.contracts.get_w_f8_parity_clause()),
        },
        "questions": {
            "Q1": v_q1,
            "Q2": v_q2,
            "Q3": v_q3,
            "Q4": v_q4,
            "Q5": v_q5,
        },
    }

    p_spells = c3a_dir / "3a_spell_results.json"
    p_fdr = c3a_dir / "3a_fdr_ledger.json"
    p_verdicts = c3a_dir / "3a_manifesto_verdicts.json"

    sha_spells = write_json_lf(p_spells, spell_json_payload)
    sha_fdr = write_json_lf(p_fdr, fdr_ledger)
    sha_verdicts = write_json_lf(p_verdicts, verdicts_payload)

    receipt_payload = {
        "schema": "gate3_3a_execution_receipt_v1.3.2",
        "chamber": "3A_CONFIRMATORY_TRIBUNAL",
        "scope": ctx.scope,
        "stage_id": ctx.stage_id,
        "prereg_sha256": ctx.prereg_sha256,
        "contracts_sha256": ctx.contracts.contracts_sha256,
        "monte_carlo": {"b_base": b_base, "b_max": b_max, "escalation_p_threshold": esc_thr},
        "vault_audit": bundle.audit.to_dict(),
        "non_usa_files_opened_count": int(bundle.audit.non_usa_files_opened_count),
        "artifact_sha256": {
            "3a_spell_results.json": sha_spells,
            "3a_fdr_ledger.json": sha_fdr,
            "3a_manifesto_verdicts.json": sha_verdicts,
        },
        "figure_sha256": fig_hashes,
    }
    p_receipt = c3a_dir / "3a_execution_receipt.json"
    sha_receipt = write_json_lf(p_receipt, receipt_payload)
    write_text_lf(receipt_sha_path, f"{sha_receipt}  3a_execution_receipt.json\n")

    return {
        "receipt": receipt_payload,
        "receipt_sha256": sha_receipt,
        "verdicts": verdicts_payload,
        "fdr_ledger": fdr_ledger,
        "spell_results": spell_json_payload,
    }
