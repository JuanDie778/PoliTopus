"""Arnés de evaluación Monte Carlo (`1,000` réplicas/celda) con cotas Clopper-Pearson y multiproceso determinista."""

from __future__ import annotations

import concurrent.futures
import os
import time
import tracemalloc
from typing import Any, Callable, Dict, List, Mapping, Sequence, Tuple

import numpy as np
from scipy.stats import beta as beta_dist

from oracles.nulls import (
    BIVARIATE_NULL_GENERATORS,
    generate_n7_common_driver,
)
from oracles.positives import (
    BIVARIATE_POSITIVE_GENERATORS,
    generate_p1_damped,
    generate_p7_kuramoto_sync,
)
from oracles.truth import GridDesign, OraclePanelSample, OracleSample

SeriesAnalyzerFn = Callable[[OracleSample], Mapping[str, Any]]
PanelAnalyzerFn = Callable[[OraclePanelSample], Mapping[str, Any]]


def _init_single_thread_blas() -> None:
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[var] = "1"


def clopper_pearson_ci(k: int, n: int, alpha: float = 0.05) -> Tuple[float, float]:
    """Intervalo binomial exacto de Clopper-Pearson al nivel `1 - alpha`."""
    if n <= 0:
        return (0.0, 1.0)
    k_c = int(np.clip(k, 0, n))
    lo = 0.0 if k_c == 0 else float(beta_dist.ppf(alpha / 2.0, k_c, n - k_c + 1))
    hi = 1.0 if k_c == n else float(beta_dist.ppf(1.0 - alpha / 2.0, k_c + 1, n - k_c))
    return (lo, hi)


def benchmark_single_cell(
    design: GridDesign,
    analyzer: SeriesAnalyzerFn,
    *,
    oracle_id: str = "N2_AR1_SMOOTH",
    n_replicates: int = 100,
    seed: int = 20261120,
) -> Dict[str, Any]:
    """
    Ejecuta el benchmark obligatorio `1 celda × 100 réplicas` sobre `oracle_id`
    midiendo tiempo de pared real y memoria pico (`tracemalloc` en sub-muestra separada).
    """
    ss = np.random.SeedSequence([int(seed), 999999])
    child_seeds = ss.spawn(int(n_replicates))
    gen_fn = BIVARIATE_NULL_GENERATORS[str(oracle_id)]

    t0 = time.perf_counter()
    fp_count = 0
    chir_fp_count = 0
    for s_seq in child_seeds:
        rng = np.random.default_rng(s_seq)
        sample = gen_fn(design, "GSJS", rng)
        res = analyzer(sample)
        if bool(res.get("cycle_detected", False)):
            fp_count += 1
        if bool(res.get("chirality_detected", False)):
            chir_fp_count += 1
    elapsed_s = time.perf_counter() - t0

    tracemalloc.start()
    for s_seq in child_seeds[:5]:
        rng_m = np.random.default_rng(s_seq)
        smp_m = gen_fn(design, "GSJS", rng_m)
        _ = analyzer(smp_m)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    per_rep_ms = (elapsed_s * 1000.0) / max(int(n_replicates), 1)
    return {
        "cell": f"{oracle_id}__{design.design_id}__GSJS",
        "design_id": design.design_id,
        "oracle_id": str(oracle_id),
        "n_obs": int(design.n_obs),
        "n_replicates": int(n_replicates),
        "elapsed_sec": round(float(elapsed_s), 4),
        "ms_per_replicate": round(float(per_rep_ms), 3),
        "peak_ram_mb": round(float(peak_bytes) / (1024.0 * 1024.0), 3),
        "fp_count": int(fp_count),
        "fpr_hat": round(float(fp_count) / max(int(n_replicates), 1), 4),
        "chirality_fp_count": int(chir_fp_count),
        "chirality_fpr_hat": round(float(chir_fp_count) / max(int(n_replicates), 1), 4),
    }


def _eval_null_cell_task(task: Tuple[Any, ...]) -> Dict[str, Any]:
    oracle_id, design, reg, n_rep, master_seed, cell_idx, series_analyzer = task
    gen_fn = BIVARIATE_NULL_GENERATORS[oracle_id]
    ss = np.random.SeedSequence([int(master_seed), int(cell_idx)])
    rngs = [np.random.default_rng(cs) for cs in ss.spawn(int(n_rep))]

    cyc_fp = 0
    chir_fp = 0
    horse_fp = 0
    drift_fp = 0
    cell_pair_mode = design.pair_mode
    chirality_null_applicable = False
    for idx_r, rng in enumerate(rngs):
        smp = gen_fn(design, reg, rng)
        if idx_r == 0:
            cell_pair_mode = smp.truth.pair_mode
            chirality_null_applicable = bool(
                smp.truth.pair_mode == "conjugate_2d" and not smp.truth.has_true_chirality
            )
        out = series_analyzer(smp)
        if bool(out.get("cycle_detected", False)):
            cyc_fp += 1
        if bool(out.get("chirality_detected", False)):
            chir_fp += 1
        if bool(out.get("horseshoe_detected", False)):
            horse_fp += 1
        if bool(out.get("period_drift_detected", False)):
            drift_fp += 1

    fpr_cyc = cyc_fp / float(n_rep)
    ci_lo, ci_hi = clopper_pearson_ci(cyc_fp, n_rep)
    chir_rate = chir_fp / float(n_rep)
    fpr_horse = horse_fp / float(n_rep)
    h_lo, h_hi = clopper_pearson_ci(horse_fp, n_rep)
    fpr_drift = drift_fp / float(n_rep)
    return {
        "oracle_id": oracle_id,
        "design_id": design.design_id,
        "family_archetype": design.family_archetype,
        "pair_mode": cell_pair_mode,
        "noise_regime": reg,
        "n_obs": design.n_obs,
        "n_replicates": n_rep,
        "cycle_fp_count": cyc_fp,
        "cycle_fpr": round(fpr_cyc, 4),
        "cycle_fpr_ci95": [round(ci_lo, 4), round(ci_hi, 4)],
        "chirality_null_applicable": chirality_null_applicable,
        "chirality_fp_count": chir_fp if chirality_null_applicable else None,
        "chirality_fpr": round(chir_rate, 4) if chirality_null_applicable else None,
        "chirality_rate": round(chir_rate, 4),
        "horseshoe_fp_count": horse_fp,
        "horseshoe_fpr": round(fpr_horse, 4),
        "horseshoe_fpr_ci95": [round(h_lo, 4), round(h_hi, 4)],
        "drift_fp_count": drift_fp,
        "drift_fpr": round(fpr_drift, 4),
        "pass_cycle_fpr_le_005": bool(fpr_cyc <= 0.05),
        "pass_chirality_fpr_le_005": bool((not chirality_null_applicable) or (chir_rate <= 0.05)),
        "pass_horseshoe_fpr_le_005": bool(fpr_horse <= 0.05),
        "pass_drift_fpr_le_005": bool(fpr_drift <= 0.05),
    }


def _eval_pos_cell_task(task: Tuple[Any, ...]) -> Dict[str, Any]:
    oracle_id, design, reg, n_rep, master_seed, cell_idx, series_analyzer = task
    gen_fn = BIVARIATE_POSITIVE_GENERATORS[oracle_id]
    ss = np.random.SeedSequence([int(master_seed), int(cell_idx)])
    rngs = [np.random.default_rng(cs) for cs in ss.spawn(int(n_rep))]

    cyc_tp = 0
    chir_tp = 0
    horse_tp = 0
    drift_tp = 0
    period_rel_errs: List[float] = []
    stationary_osc_null = oracle_id in {"P1_DAMPED", "P2_THERMOSTAT", "P3_HOPF"}

    for rng in rngs:
        smp = gen_fn(design, reg, rng)
        out = series_analyzer(smp)
        if bool(out.get("cycle_detected", False)):
            cyc_tp += 1
        if bool(out.get("chirality_detected", False)):
            chir_tp += 1
        if bool(out.get("horseshoe_detected", False)):
            horse_tp += 1
        if bool(out.get("period_drift_detected", False)):
            drift_tp += 1
        est_p = out.get("estimated_period_yr")
        if est_p is not None and smp.truth.true_period_yr is not None and smp.truth.true_period_yr > 0:
            period_rel_errs.append(abs(float(est_p) - smp.truth.true_period_yr) / smp.truth.true_period_yr)

    sens_cyc = cyc_tp / float(n_rep)
    s_lo, s_hi = clopper_pearson_ci(cyc_tp, n_rep)
    drift_rate = drift_tp / float(n_rep)
    return {
        "oracle_id": oracle_id,
        "design_id": design.design_id,
        "family_archetype": design.family_archetype,
        "noise_regime": reg,
        "n_obs": design.n_obs,
        "n_replicates": n_rep,
        "cycle_tp_count": cyc_tp,
        "cycle_sensitivity": round(sens_cyc, 4),
        "cycle_sens_ci95": [round(s_lo, 4), round(s_hi, 4)],
        "chirality_sensitivity": round(chir_tp / float(n_rep), 4),
        "horseshoe_sensitivity": round(horse_tp / float(n_rep), 4),
        "period_drift_sensitivity": round(drift_rate, 4),
        "stationary_oscillator_drift_null": stationary_osc_null,
        "drift_fpr": round(drift_rate, 4) if stationary_osc_null else None,
        "pass_stationary_drift_fpr_le_005": bool((not stationary_osc_null) or (drift_rate <= 0.05)),
        "median_period_rel_error": round(float(np.median(period_rel_errs)), 4) if period_rel_errs else None,
        "robust_ge_085": bool(sens_cyc >= 0.85),
    }


def _eval_panel_cell_task(task: Tuple[Any, ...]) -> Dict[str, Any]:
    design, reg, n_rep, master_seed, idx_cd, idx_ind, idx_p7, panel_analyzer = task
    rngs_n7 = [
        np.random.default_rng(cs)
        for cs in np.random.SeedSequence([int(master_seed), int(idx_cd)]).spawn(int(n_rep))
    ]
    rngs_n7_indep = [
        np.random.default_rng(cs)
        for cs in np.random.SeedSequence([int(master_seed), int(idx_ind)]).spawn(int(n_rep))
    ]
    rngs_p7 = [
        np.random.default_rng(cs)
        for cs in np.random.SeedSequence([int(master_seed), int(idx_p7)]).spawn(int(n_rep))
    ]

    sync_fp_indep = 0
    for rng in rngs_n7_indep:
        pan0 = generate_n7_common_driver(design, reg, rng, common_weight=0.0)
        r0 = panel_analyzer(pan0)
        if bool(r0.get("sync_excess_detected", False)):
            sync_fp_indep += 1

    sync_fp_unmasked = 0
    sync_fp_shock_masked = 0
    for rng in rngs_n7:
        pan_cd = generate_n7_common_driver(design, reg, rng, common_weight=0.55)
        rcd = panel_analyzer(pan_cd)
        if bool(rcd.get("sync_excess_detected", False)):
            sync_fp_unmasked += 1
        if bool(rcd.get("sync_excess_shock_masked", False)):
            sync_fp_shock_masked += 1

    sync_tp = 0
    for rng in rngs_p7:
        pan_p = generate_p7_kuramoto_sync(design, reg, rng, coupling_k=1.25)
        rp = panel_analyzer(pan_p)
        if bool(rp.get("sync_excess_detected", False)):
            sync_tp += 1

    indep_fpr = sync_fp_indep / float(n_rep)
    return {
        "design_id": design.design_id,
        "noise_regime": reg,
        "n_replicates": n_rep,
        "independent_null_fpr": round(indep_fpr, 4),
        "pass_independent_fpr_le_005": bool(indep_fpr <= 0.05),
        "common_driver_confounder_rate": round(sync_fp_unmasked / float(n_rep), 4),
        "common_driver_shock_masked_rate": round(sync_fp_shock_masked / float(n_rep), 4),
        "kuramoto_coupled_sensitivity": round(sync_tp / float(n_rep), 4),
    }


def _eval_frontier_cell_task(task: Tuple[Any, ...]) -> Dict[str, Any]:
    design, r_cyc, z_val, n_front, master_seed, cell_idx, series_analyzer = task
    ss = np.random.SeedSequence([int(master_seed), int(cell_idx)])
    rngs_f = [np.random.default_rng(cs) for cs in ss.spawn(int(n_front))]

    det_cnt = 0
    wsindy_ok_cnt = 0
    for rng in rngs_f:
        smp = generate_p1_damped(design, "GSJS", rng, r_cycles=r_cyc, zeta=z_val)
        out = series_analyzer(smp)
        if bool(out.get("cycle_detected", False)):
            det_cnt += 1
        if bool(out.get("wsindy_complex_recovered", False)):
            wsindy_ok_cnt += 1
    return {
        "design_id": design.design_id,
        "n_obs": design.n_obs,
        "r_cycles": r_cyc,
        "zeta": z_val,
        "n_replicates": n_front,
        "cycle_power_gsjs": round(det_cnt / float(n_front), 4),
        "wsindy_recovery_gsjs": round(wsindy_ok_cnt / float(n_front), 4),
    }


def run_oracle_battery(
    designs: Sequence[GridDesign],
    series_analyzer: SeriesAnalyzerFn,
    panel_analyzer: PanelAnalyzerFn,
    *,
    n_replicates: int = 1000,
    regimes: Sequence[str] = ("GSJS", "MEAN_SE2"),
    master_seed: int = 20261120,
    include_irt_stress: bool = True,
    include_frontier: bool = True,
    n_workers: int = 1,
) -> Dict[str, Any]:
    """
    Ejecuta de forma 100% determinista (`SeedSequence` pre-asignada por celda) la batería de Gate 2A,
    produciendo resultados bit a bit idénticos con `n_workers = 1` o `n_workers > 1`.
    """
    n_rep = int(n_replicates)
    cell_counter = 0

    def _next_idx() -> int:
        nonlocal cell_counter
        cell_counter += 1
        return cell_counter

    null_tasks: List[Tuple[Any, ...]] = []
    for oracle_id in BIVARIATE_NULL_GENERATORS:
        for design in designs:
            active_regs = list(regimes)
            if (
                include_irt_stress
                and oracle_id in {"N1_AR1", "N2_AR1_SMOOTH", "N9_STEP_IRT"}
                and design.design_id == "G1_ANNUAL_51"
            ):
                active_regs.append("MEAN_SE2_IRT_STRESS")
            for reg in active_regs:
                null_tasks.append((oracle_id, design, reg, n_rep, master_seed, _next_idx(), series_analyzer))

    pos_tasks: List[Tuple[Any, ...]] = []
    for oracle_id in BIVARIATE_POSITIVE_GENERATORS:
        for design in designs:
            for reg in regimes:
                pos_tasks.append((oracle_id, design, reg, n_rep, master_seed, _next_idx(), series_analyzer))

    panel_tasks: List[Tuple[Any, ...]] = []
    panel_designs = [d for d in designs if d.design_id in {"G1_ANNUAL_51", "G2_BIENNIAL_26"}]
    for design in panel_designs:
        for reg in regimes:
            panel_tasks.append(
                (design, reg, n_rep, master_seed, _next_idx(), _next_idx(), _next_idx(), panel_analyzer)
            )

    front_tasks: List[Tuple[Any, ...]] = []
    if include_frontier:
        n_front = min(n_rep, 200)
        front_designs = [
            d
            for d in designs
            if d.design_id
            in {
                "G1_ANNUAL_51",
                "G2_BIENNIAL_26",
                "G4_ELECTORAL_16_MOD",
                "G6_SYNTH_IRREG_40",
                "G9_ANNUAL_44",
                "G10_QUARTERLY_149",
            }
        ]
        for design in front_designs:
            for r_cyc in (1.5, 2.2, 3.2, 4.2):
                for z_val in (0.05, 0.12, 0.25, 0.40):
                    front_tasks.append((design, r_cyc, z_val, n_front, master_seed, _next_idx(), series_analyzer))

    eff_workers = max(1, int(n_workers))
    if eff_workers == 1:
        null_cells = [_eval_null_cell_task(t) for t in null_tasks]
        positive_cells = [_eval_pos_cell_task(t) for t in pos_tasks]
        panel_cells = [_eval_panel_cell_task(t) for t in panel_tasks]
        frontier_cells = [_eval_frontier_cell_task(t) for t in front_tasks]
    else:
        with concurrent.futures.ProcessPoolExecutor(
            max_workers=eff_workers, initializer=_init_single_thread_blas
        ) as ex:
            null_cells = list(ex.map(_eval_null_cell_task, null_tasks))
            positive_cells = list(ex.map(_eval_pos_cell_task, pos_tasks))
            panel_cells = list(ex.map(_eval_panel_cell_task, panel_tasks))
            frontier_cells = list(ex.map(_eval_frontier_cell_task, front_tasks)) if front_tasks else []

    max_cycle_fpr = max((c["cycle_fpr"] for c in null_cells), default=0.0)
    max_chir_fpr = max(
        (c["chirality_fpr"] for c in null_cells if c["chirality_null_applicable"] and c["chirality_fpr"] is not None),
        default=0.0,
    )
    max_horse_fpr = max((c["horseshoe_fpr"] for c in null_cells), default=0.0)
    max_null_drift_fpr = max((c["drift_fpr"] for c in null_cells), default=0.0)
    max_stat_osc_drift_fpr = max(
        (
            c["drift_fpr"]
            for c in positive_cells
            if c["stationary_oscillator_drift_null"] and c["drift_fpr"] is not None
        ),
        default=0.0,
    )
    max_drift_fpr = max(float(max_null_drift_fpr), float(max_stat_osc_drift_fpr))
    max_panel_fpr = max((c["independent_null_fpr"] for c in panel_cells), default=0.0)

    failing_null_cells = [
        f"{c['oracle_id']}|{c['design_id']}|{c['noise_regime']}"
        f"(cyc={c['cycle_fpr']},chir={c['chirality_fpr']},horse={c['horseshoe_fpr']},drift={c['drift_fpr']})"
        for c in null_cells
        if not (
            c["pass_cycle_fpr_le_005"]
            and c["pass_chirality_fpr_le_005"]
            and c["pass_horseshoe_fpr_le_005"]
            and c["pass_drift_fpr_le_005"]
        )
    ]
    failing_stat_drift_cells = [
        f"{c['oracle_id']}_DRIFT_NULL|{c['design_id']}|{c['noise_regime']}(drift={c['drift_fpr']})"
        for c in positive_cells
        if not c["pass_stationary_drift_fpr_le_005"]
    ]
    failing_panel_nulls = [
        f"PANEL_INDEP|{c['design_id']}|{c['noise_regime']}({c['independent_null_fpr']})"
        for c in panel_cells
        if not c["pass_independent_fpr_le_005"]
    ]

    ref_oracles = {"P1_DAMPED", "P2_THERMOSTAT", "P3_HOPF", "P6_BOUNDED_LOGIT"}
    sens_by_design_regime: Dict[str, Dict[str, Any]] = {}
    for d in designs:
        sens_by_design_regime[d.design_id] = {}
        for reg in regimes:
            vals = [
                c["cycle_sensitivity"]
                for c in positive_cells
                if c["design_id"] == d.design_id and c["noise_regime"] == reg and c["oracle_id"] in ref_oracles
            ]
            h1c_vals = [
                c["horseshoe_sensitivity"]
                for c in positive_cells
                if c["design_id"] == d.design_id and c["noise_regime"] == reg and c["oracle_id"] == "P8_HORSESHOE"
            ]
            mean_s = float(np.mean(vals)) if vals else 0.0
            min_s = float(np.min(vals)) if vals else 0.0
            h1c_s = float(np.mean(h1c_vals)) if h1c_vals else None
            passes_085 = bool(mean_s >= 0.85)
            if passes_085:
                q2_cls = "ROBUSTO"
            elif reg == "GSJS":
                q2_cls = "BAJO_FRONTERA_GSJS"
            else:
                q2_cls = "NO_ROBUSTO_PESIMISTA"
            sens_by_design_regime[d.design_id][reg] = {
                "ref_cycle_oracles": sorted(ref_oracles),
                "mean_sensitivity_ref": round(mean_s, 4),
                "min_sensitivity_ref": round(min_s, 4),
                "passes_085": passes_085,
                "q2_classification": q2_cls,
                "pessimistic_flag": q2_cls,
                "h1c_horseshoe_sensitivity": round(h1c_s, 4) if h1c_s is not None else None,
                "passes_h1c_085": bool(h1c_s >= 0.85) if h1c_s is not None else None,
            }

    all_failing = failing_null_cells + failing_stat_drift_cells + failing_panel_nulls
    return {
        "n_replicates_per_cell": n_rep,
        "master_seed": int(master_seed),
        "designs": [d.to_summary_dict() for d in designs],
        "summary": {
            "max_cycle_fpr": round(float(max_cycle_fpr), 4),
            "max_chirality_fpr": round(float(max_chir_fpr), 4),
            "max_horseshoe_fpr": round(float(max_horse_fpr), 4),
            "max_null_drift_fpr": round(float(max_null_drift_fpr), 4),
            "max_stationary_osc_drift_fpr": round(float(max_stat_osc_drift_fpr), 4),
            "max_drift_fpr": round(float(max_drift_fpr), 4),
            "max_panel_independent_fpr": round(float(max_panel_fpr), 4),
            "all_nulls_fpr_le_005": bool(len(all_failing) == 0),
            "failing_null_cells": all_failing,
            "sensitivity_by_design_regime": sens_by_design_regime,
        },
        "null_cells": null_cells,
        "positive_cells": positive_cells,
        "panel_cells": panel_cells,
        "frontier_cells": frontier_cells,
    }
