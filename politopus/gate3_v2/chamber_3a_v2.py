"""Cámara `3A` Confirmatoria de `Stage 2 Global` (`47` países vírgenes + `USA` Benchmark aislado, `v2.0.2`).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Garantías estructurales:
  1. Precalentamiento en hilo principal de `get_topology_diagnostics(mode='auto')` antes de abrir workers.
  2. Inmutabilidad de disparo único (`MasterRunAlreadySealedError` si `3a_execution_receipt.json` ya existe).
  3. Exactamente `<= 1` reloj primario por país virgen en `F1` (`MARPOR_CABINET_SUPPLY` primario universal),
     respetando `signed_approval_promoted_to_3a` (`False` en `44ee564` -> `AutoDowngradeTo3B`).
  4. Segregación física y epistémica total de `USA` (`3a_usa_post_stage1_benchmark.json`,
     `BENCHMARK_CALIBRADO_POST_STAGE1`, `0` entradas en `3a_fdr_ledger.json`).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliSeries, PoliTensorND
from politopus.decision import evaluate_series_decisions
from politopus.engine_bridge import get_topology_diagnostics
from politopus.extremes import evaluate_extremes_curvature
from politopus.gate3.continuation import (
    assert_not_isolated_modern_holdout_slice,
    evaluate_prospective_continuation_1996,
)
from politopus.gate3.manifesto_q5 import compute_signed_pole_asymmetry_with_ci
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage, stateless_stage_rng
from politopus.gate3_v2.contracts_v2 import Gate3V2Contracts
from politopus.gate3_v2.exceptions_v2 import (
    CausalClassViolationError,
    MasterRunAlreadySealedError,
)
from politopus.gate3_v2.fdr_v2 import (
    HypothesisEntryV2,
    build_fdr_ledger_v2,
    evaluate_power_eligibility_v2,
    map_family_to_design_id_v2,
    pool_for_country_v2,
    select_primary_f1_clock_for_country,
)
from politopus.gate3_v2.manifesto_q1_v2 import (
    build_secondary_corroboration_summary_v2,
    evaluate_orthogonal_erosion_guard_for_country,
    resolve_manifesto_q1_v2_verdict,
)
from politopus.gate3_v2.manifesto_q2_v2 import (
    build_q2_v2_hypothesis_entries_and_outputs,
    resolve_manifesto_q2_v2_verdict,
)
from politopus.gate3_v2.manifesto_q3_v2 import (
    build_q3_v2_hypothesis_entries_and_outputs,
    resolve_manifesto_q3_v2_verdict,
)
from politopus.gate3_v2.manifesto_q4_v2 import (
    build_q4_v2_hypothesis_entries_and_outputs,
    evaluate_arm_4b2_wear_and_iqr_v2,
    resolve_manifesto_q4_v2_verdict,
)
from politopus.gate3_v2.manifesto_q5_v2 import (
    build_q5_v2_hypothesis_entries_and_outputs,
    resolve_manifesto_q5_v2_verdict,
)
from politopus.gate3_v2.manifesto_q6_v2 import (
    build_q6_v2_hypothesis_entries_and_outputs,
    evaluate_single_tensor_q6_v2,
    resolve_manifesto_q6_v2_verdict,
)
from politopus.gate3_v2.preflight_v2 import PreflightV2Context
from politopus.gate3_v2.vault_loader_v2 import (
    LoadedStage2VaultBundle,
    build_exact_year_ref_join_v2,
    load_stage2_vault_bundle,
    project_primary_plane_v2,
)
from politopus.geometry import evaluate_phase_geometry_and_chirality
from politopus.io_utils import write_json_lf, write_text_lf
from politopus.noise import compute_dual_observation_weights
from politopus.pipeline import analyze_single_spell
from politopus.spectral import evaluate_gls_against_red_null

WSINDY_PHYSICAL_LAW_REGIMES: Tuple[str, ...] = (
    "HOOKE_DAMPED_OR_COUPLED_2D",
    "NONLINEAR_DUFFING_OR_HOPF",
    "OVERDAMPED_MARKOV_DRIFT_L0",
    "SUBTHRESHOLD_N",
)

USA_Q5_POL_AFFECT_FAMILIES: Tuple[str, ...] = (
    "PARTY_POLES_MARPOR",
    "GARZIA_AFFECT_ELECTION",
    "USA_PARTY_POLES_HOUSE",
    "USA_PARTY_POLES_SENATE",
)

USA_Q5_EROSION_JOIN_CANDIDATES: Tuple[Tuple[str, str], ...] = (
    ("MARPOR_CABINET_SUPPLY", "composite_supply_rile"),
    ("PARTY_POLES_MARPOR", "marpor_rile_center"),
    ("GARZIA_AFFECT_ELECTION", "marpor_rile_center"),
    ("USA_PARTY_POLES_HOUSE", "rep_p90_dim1"),
    ("USA_PARTY_POLES_SENATE", "rep_p90_dim1"),
    ("VDEM_IDEOL", "vdem_econ_lr"),
)

USA_Q6_ELIGIBLE_TIPO_A_FAMILIES: frozenset[str] = frozenset(
    {
        "MARPOR_CABINET_SUPPLY",
        "PARTY_POLES_MARPOR",
        "GARZIA_AFFECT_ELECTION",
        "EXEC_APPROVAL_QUARTERLY",
        "USA_EXEC_APPROVAL_QUARTERLY",
    }
)


def _safe_round(val: Any, ndigits: int = 5) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(fv):
        return None
    return round(fv, int(ndigits))


def _sanitize_json_tree(obj: Any) -> Any:
    """Sanitiza recursivamente un árbol JSON (RFC 8259): NaN/Inf -> None y escalares NumPy -> nativos."""
    if obj is None or isinstance(obj, bool):
        return obj
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        fv = float(obj)
        return fv if math.isfinite(fv) else None
    if isinstance(obj, str):
        return obj
    if isinstance(obj, Mapping):
        return {str(k): _sanitize_json_tree(obj[k]) for k in sorted(obj.keys(), key=str)}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json_tree(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return _sanitize_json_tree(obj.tolist())
    return obj


def _classify_wsindy_physical_law_regime(selected_library: Any) -> str:
    lib = str(selected_library or "").strip().upper()
    if lib in {"L1_DAMPED_2ND", "L1_LINEAR"}:
        return "HOOKE_DAMPED_OR_COUPLED_2D"
    if lib.startswith("L2_") or lib.startswith("L3_"):
        return "NONLINEAR_DUFFING_OR_HOPF"
    if lib.startswith("L0_"):
        return "OVERDAMPED_MARKOV_DRIFT_L0"
    return "SUBTHRESHOLD_N"


def _summarize_wsindy_physics(wsindy_res: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    w = dict(wsindy_res or {})
    sel_lib = str(w.get("selected_library", "NONE"))
    raw_inc = w.get("inclusion_probabilities") or {}
    inc_sorted = {
        str(k): _safe_round(raw_inc[k], 4)
        for k in sorted(raw_inc.keys(), key=str)
    }
    active_terms = sorted(str(t) for t in (w.get("active_esindy_terms") or []))
    return {
        "status": str(w.get("status", "NOT_EVALUATED")),
        "identifiable_nonlinear": bool(w.get("identifiable_nonlinear", False)),
        "selected_library": sel_lib,
        "selected_bic": _safe_round(w.get("selected_bic"), 4),
        "neff_residual_shared": _safe_round(w.get("neff_residual_shared"), 4),
        "linear_im_lambda": _safe_round(w.get("linear_im_lambda"), 5),
        "linear_period_yr": _safe_round(w.get("linear_period_yr"), 4),
        "bag_prob_complex": _safe_round(w.get("bag_prob_complex"), 4),
        "bag_im_lambda_q10": _safe_round(w.get("bag_im_lambda_q10"), 5),
        "bag_im_lambda_median": _safe_round(w.get("bag_im_lambda_median"), 5),
        "inclusion_probabilities": inc_sorted,
        "active_esindy_terms": active_terms,
        "physical_law_regime": _classify_wsindy_physical_law_regime(sel_lib),
    }


def _count_wsindy_law_regimes(regimes: Sequence[str]) -> Dict[str, int]:
    counts: Dict[str, int] = {reg: 0 for reg in WSINDY_PHYSICAL_LAW_REGIMES}
    for reg in regimes:
        key = str(reg)
        counts[key] = counts.get(key, 0) + 1
    return {k: counts[k] for k in sorted(counts.keys())}


def _summarize_phase_geometry(geom_full: Mapping[str, Any]) -> Dict[str, Any]:
    conj = geom_full.get("conjugate_topology") or {}
    jac = conj.get("jacobian") or {}
    return {
        "pair_mode": str(geom_full.get("pair_mode", "")),
        "lz_trap_observed_xy": _safe_round(geom_full.get("lz_trap_observed_xy"), 5),
        "chirality_2d_p_value": _safe_round(geom_full.get("chirality_2d_p_value"), 6),
        "winding_turns": _safe_round(conj.get("winding_turns"), 4),
        "jacobian_im_lambda_abs": _safe_round(jac.get("im_lambda_abs"), 5),
    }


def _is_sensitivity_r2_tensor(ts: PoliTensorND) -> bool:
    rel_norm = f"/{str(ts.relpath).replace(chr(92), '/')}".lower()
    if "/sensitivity_r2/" in rel_norm:
        return True
    if str(ts.split_visibility) == "SENSITIVITY_R2_QUARANTINED":
        return True
    if str(ts.meta.get("split_visibility", "")) == "SENSITIVITY_R2_QUARANTINED":
        return True
    if str(ts.meta.get("regime_rule", "")).upper() == "R2":
        return True
    return False


def _filter_usa_rc_tensors(usa_tensors: Sequence[PoliTensorND]) -> List[PoliTensorND]:
    return sorted(
        (
            ts
            for ts in usa_tensors
            if ts.country_iso3 == "USA"
            and not bool(ts.meta.get("is_aggregate", False))
            and not _is_sensitivity_r2_tensor(ts)
        ),
        key=lambda s: (str(s.family), str(s.tensor_id)),
    )


def _safe_flag_bool(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, float, np.integer, np.floating)):
        fv = float(val)
        return math.isfinite(fv) and fv != 0.0
    if isinstance(val, str):
        return val.strip().lower() in {"1", "true", "t", "yes"}
    return bool(val)


def _select_usa_benchmark_primary_f1_clock(
    usa_rc_tensors: Sequence[PoliTensorND],
    *,
    signed_approval_promoted_to_3a: bool = False,
) -> Optional[PoliTensorND]:
    """Selecciona el reloj primario `F1` espejo para `USA` sin tocar `fdr_v2` ni `pool_for_country_v2`."""
    if not usa_rc_tensors:
        return None
    by_fam: Dict[str, List[PoliTensorND]] = {}
    for ts in usa_rc_tensors:
        if (
            ts.country_iso3 == "USA"
            and not bool(ts.meta.get("is_aggregate", False))
            and not _is_sensitivity_r2_tensor(ts)
        ):
            by_fam.setdefault(ts.family, []).append(ts)

    priority: List[str] = ["MARPOR_CABINET_SUPPLY"]
    if signed_approval_promoted_to_3a:
        priority.append("EXEC_APPROVAL_QUARTERLY")
    priority.extend(["PARLGOV_COMPETITION", "VPARTY_CABINET_SUPPLY"])

    for fam in priority:
        cands = by_fam.get(fam, [])
        if cands:
            return sorted(cands, key=lambda s: (-int(s.t_years.size), str(s.tensor_id)))[0]
    return None


def _find_usa_erosion_tensor(usa_rc_tensors: Sequence[PoliTensorND]) -> Optional[PoliTensorND]:
    for fam in ("USA_INST_EROSION_ANNUAL", "INST_EROSION_ANNUAL"):
        cands = [ts for ts in usa_rc_tensors if ts.family == fam]
        if cands:
            return sorted(cands, key=lambda s: (-int(s.t_years.size), str(s.tensor_id)))[0]
    return None


def _load_stage1_v12_reference(project_root: Optional[Path]) -> Dict[str, Any]:
    if project_root is None:
        return {"available": False}
    s1_dir = project_root / "reports" / "gate3_stage1_usa" / "chamber_3a"
    v_path = s1_dir / "3a_manifesto_verdicts.json"
    s_path = s1_dir / "3a_spell_results.json"
    if not v_path.is_file() or not s_path.is_file():
        return {"available": False}
    v_raw = json.loads(v_path.read_text(encoding="utf-8"))
    s_raw = json.loads(s_path.read_text(encoding="utf-8"))
    q_raw = v_raw.get("questions") or {}
    stage1_verdicts: Dict[str, Any] = {}
    for qk in ("Q1", "Q2", "Q3", "Q4", "Q5", "Q6"):
        q_obj = q_raw.get(qk)
        stage1_verdicts[qk] = q_obj.get("verdict") if isinstance(q_obj, Mapping) else None
    spells_list = s_raw.get("spells")
    f1_count = (
        int(s_raw["n_primary_rc_spells"])
        if "n_primary_rc_spells" in s_raw and s_raw["n_primary_rc_spells"] is not None
        else (len(spells_list) if isinstance(spells_list, list) else 0)
    )
    return {
        "available": True,
        "stage1_stage_id": v_raw.get("stage_id", "STAGE1_USA_PILOT"),
        "stage1_prereg_sha256": v_raw.get("prereg_sha256"),
        "stage1_verdicts": stage1_verdicts,
        "stage1_f1_spells_count": f1_count,
    }


def _evaluate_primary_f1_spell_v2(
    ts: PoliTensorND,
    *,
    contracts: Gate3V2Contracts,
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    b_base: int,
    b_max: int,
    esc_thr: float,
) -> Dict[str, Any]:
    assert_not_isolated_modern_holdout_slice(ts.year_ref, ts.t_years, tensor_id=ts.tensor_id)
    ps = project_primary_plane_v2(ts, contracts=contracts)
    pool = pool_for_country_v2(ts.country_iso3)
    des_id = map_family_to_design_id_v2(ts.family, ts.t_years)
    is_conj = str(ps.pair_mode) == "conjugate_2d"

    rng_gsjs, _ = stateless_stage_rng(cfg.master_seed, ts.tensor_id, "GSJS", "BASE_SPELL_V2", 1)
    res_gsjs = analyze_single_spell(
        ps.t_years,
        ps.X,
        ps.se,
        pair_mode=ps.pair_mode,
        noise_regime="GSJS",
        cfg=cfg,
        compute_wwz=True,
        run_wwz_drift=False,
        plane_meta=ps.meta,
        rng=rng_gsjs,
    )
    rng_mse2, _ = stateless_stage_rng(cfg.master_seed, ts.tensor_id, "MEAN_SE2", "BASE_SPELL_V2", 1)
    res_mse2 = analyze_single_spell(
        ps.t_years,
        ps.X,
        ps.se,
        pair_mode=ps.pair_mode,
        noise_regime="MEAN_SE2",
        cfg=cfg,
        compute_wwz=True,
        run_wwz_drift=False,
        plane_meta=ps.meta,
        rng=rng_mse2,
    )

    w_gsjs, _ = compute_dual_observation_weights(
        ps.t_years,
        ps.X,
        ps.se,
        regime="GSJS",
        conventional_eta_opt=cfg.conventional_eta_opt,
        conventional_eta_pes=cfg.conventional_eta_pes,
    )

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
        test_id="H1A_GLS_REDFIT_V2",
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
            test_id="H1B_CHIRALITY_2D_V2",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=esc_thr,
            eval_fn=_chir_bc_fn,
        )
        bc_chir_p = bc_chir.p_bc

    # Dict geométrico completo (preserva conjugate_topology['lz_mean'] y jacobian['im_lambda_abs'])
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

    cont_1996 = evaluate_prospective_continuation_1996(
        ps,
        cfg=cfg,
        noise_regime="GSJS",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )

    fdr_entries: List[HypothesisEntryV2] = []
    f1_uid = f"F1::{pool}::{ts.country_iso3}::{ts.tensor_id}"
    pow_f1 = evaluate_power_eligibility_v2(des_id, "F1", prereg)
    fdr_entries.append(
        HypothesisEntryV2(
            hypothesis_uid=f1_uid,
            country_iso3=ts.country_iso3,
            pool=pool,
            fdr_family="F1",
            spell_id=ts.tensor_id,
            family_name=ts.family,
            test_label="H1A_PRIMARY_COUNTRY_CLOCK",
            p_value_gsjs=bc_gls.p_bc,
            structural_gates_passed_gsjs=structural_gates_f1,
            confirmed_mean_se2=bool(res_mse2["cycle_detected"]),
            power=pow_f1,
            extra={
                "estimated_period_yr": res_gsjs.get("estimated_period_yr"),
                "plane_id": ps.plane_id,
            },
        )
    )

    if is_conj and bc_chir_p is not None and ts.family not in {
        "EXEC_APPROVAL_QUARTERLY",
        "EAD_DYAD_APPROVAL_QUARTERLY",
    }:
        f2_uid = f"F2::{pool}::{ts.country_iso3}::H1B_CHIRAL::{ts.tensor_id}"
        pow_f2 = evaluate_power_eligibility_v2(des_id, "F2", prereg)
        chir_ok = bool(bc_chir_p <= float(cfg.chirality_alpha))
        fdr_entries.append(
            HypothesisEntryV2(
                hypothesis_uid=f2_uid,
                country_iso3=ts.country_iso3,
                pool=pool,
                fdr_family="F2",
                spell_id=ts.tensor_id,
                family_name=ts.family,
                test_label="H1B_CONJUGATE_CHIRALITY_2D",
                p_value_gsjs=bc_chir_p,
                structural_gates_passed_gsjs=chir_ok,
                confirmed_mean_se2=bool(res_mse2["chirality_detected"]),
                power=pow_f2,
                extra={"lz_trap_xy": round(float(geom_full["lz_trap_observed_xy"]), 5)},
            )
        )

    return {
        "country_iso3": ts.country_iso3,
        "tensor_id": ts.tensor_id,
        "family": ts.family,
        "design_id": des_id,
        "pool": pool,
        "n_obs": int(ps.t_years.size),
        "span_yr": round(float(ps.t_years[-1] - ps.t_years[0]), 4),
        "f1_uid": f1_uid,
        "p_gls_bc": bc_gls.p_bc,
        "p_chirality_bc": bc_chir_p,
        "structural_gates_f1": structural_gates_f1,
        "estimated_period_yr": res_gsjs.get("estimated_period_yr"),
        "gsjs": res_gsjs,
        "geom_full": geom_full,
        "decisions": dec_struct,
        "mean_se2_cycle_detected": bool(res_mse2["cycle_detected"]),
        "continuation_1996": cont_1996,
        "projected_ps": ps,
        "fdr_entries": fdr_entries,
    }


def _evaluate_usa_primary_f1_mirror(
    usa_rc_tensors: Sequence[PoliTensorND],
    *,
    contracts: Gate3V2Contracts,
    cfg: Gate2Config,
    signed_approval_promoted_to_3a: bool,
    b_base: int,
    b_max: int,
    esc_thr: float,
) -> Optional[Dict[str, Any]]:
    chosen = _select_usa_benchmark_primary_f1_clock(
        usa_rc_tensors,
        signed_approval_promoted_to_3a=signed_approval_promoted_to_3a,
    )
    if chosen is None or chosen.t_years.size < 10:
        return None
    try:
        ps = project_primary_plane_v2(chosen, contracts=contracts)
    except KeyError:
        return None

    des_id = map_family_to_design_id_v2(chosen.family, chosen.t_years)
    is_conj = str(ps.pair_mode) == "conjugate_2d"

    rng_gsjs, _ = stateless_stage_rng(cfg.master_seed, chosen.tensor_id, "GSJS", "USA_BENCH_PRIMARY_F1", 1)
    res_gsjs = analyze_single_spell(
        ps.t_years,
        ps.X,
        ps.se,
        pair_mode=ps.pair_mode,
        noise_regime="GSJS",
        cfg=cfg,
        compute_wwz=True,
        run_wwz_drift=False,
        plane_meta=ps.meta,
        rng=rng_gsjs,
    )
    rng_mse2, _ = stateless_stage_rng(cfg.master_seed, chosen.tensor_id, "MEAN_SE2", "USA_BENCH_PRIMARY_F1", 1)
    res_mse2 = analyze_single_spell(
        ps.t_years,
        ps.X,
        ps.se,
        pair_mode=ps.pair_mode,
        noise_regime="MEAN_SE2",
        cfg=cfg,
        compute_wwz=True,
        run_wwz_drift=False,
        plane_meta=ps.meta,
        rng=rng_mse2,
    )

    w_gsjs, _ = compute_dual_observation_weights(
        ps.t_years,
        ps.X,
        ps.se,
        regime="GSJS",
        conventional_eta_opt=cfg.conventional_eta_opt,
        conventional_eta_pes=cfg.conventional_eta_pes,
    )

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
        spell_id=chosen.tensor_id,
        noise_regime="GSJS",
        test_id="USA_BENCH_H1A_GLS_REDFIT_V2",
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
            spell_id=chosen.tensor_id,
            noise_regime="GSJS",
            test_id="USA_BENCH_H1B_CHIRALITY_2D_V2",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=esc_thr,
            eval_fn=_chir_bc_fn,
        )
        bc_chir_p = bc_chir.p_bc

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

    span_val = float(ps.t_years[-1] - ps.t_years[0])
    if int(np.min(ps.year_ref)) >= 1996 and span_val <= 35.0:
        cont_1996: Dict[str, Any] = {
            "status": "NOT_APPLICABLE_ISOLATED_MODERN_SLICE",
            "prospective_evaluated": False,
        }
    else:
        cont_1996 = evaluate_prospective_continuation_1996(
            ps,
            cfg=cfg,
            noise_regime="GSJS",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=esc_thr,
        )

    return {
        "country_iso3": "USA",
        "tensor_id": chosen.tensor_id,
        "family": chosen.family,
        "plane_id": ps.plane_id,
        "design_id": des_id,
        "n_obs": int(ps.t_years.size),
        "span_yr": round(span_val, 4),
        "p_gls_bc": round(float(bc_gls.p_bc), 6),
        "mc_b_used_gls": int(bc_gls.payload.get("mc_b_used", bc_gls.b_stage2 if bc_gls.escalated else bc_gls.b_stage1)),
        "mc_escalated_gls": bool(bc_gls.escalated),
        "p_chirality_bc": round(float(bc_chir_p), 6) if bc_chir_p is not None else None,
        "structural_gates_f1_gsjs": bool(dec_struct["cycle_detected"]),
        "cycle_detected_gsjs": bool(dec_struct["cycle_detected"]),
        "cycle_detected_mean_se2": bool(res_mse2["cycle_detected"]),
        "estimated_period_yr": res_gsjs.get("estimated_period_yr"),
        "wsindy_physics": _summarize_wsindy_physics(res_gsjs.get("wsindy")),
        "phase_geometry": _summarize_phase_geometry(geom_full),
        "continuation_1996": cont_1996,
        "included_in_stage2_fdr": False,
    }


def _evaluate_usa_q5_isolated_mirror(
    usa_rc_tensors: Sequence[PoliTensorND],
    usa_ero_ts: Optional[PoliTensorND],
    *,
    contracts: Gate3V2Contracts,
    cfg: Gate2Config,
    b_base: int,
    b_max: int,
    esc_thr: float,
) -> Dict[str, Any]:
    def _eval_series_h1c(ps: PoliSeries, *, outcome_domain: str, base_family: str) -> Dict[str, Any]:
        def _eval_ext(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
            res = evaluate_extremes_curvature(
                ps.t_years,
                ps.X,
                hac_max_lags=cfg.extremes_hac_max_lags,
                vertex_quantiles=cfg.extremes_vertex_quantile_bounds,
                n_surrogates=n_surr,
                alpha=cfg.extremes_alpha,
                rng=rng,
            )
            return float(res["p_value"]), {
                "gamma_d2p_di2": _safe_round(res["gamma_d2p_di2"], 5),
                "t_hac": _safe_round(res["t_hac"], 4),
                "lind_mehlum_two_poles": bool(res["lind_mehlum_two_poles"]),
                "vertex_ic": _safe_round(res.get("vertex_ic"), 4),
            }

        bc = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=f"USA_BENCH::{ps.tensor_id}",
            noise_regime="GSJS",
            test_id=f"USA_BENCH_Q5_H1C_{outcome_domain}",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=esc_thr,
            eval_fn=_eval_ext,
        )
        asym = compute_signed_pole_asymmetry_with_ci(
            ps.t_years,
            ps.X,
            master_seed=cfg.master_seed,
            spell_id=f"USA_BENCH::{ps.tensor_id}",
        )
        return {
            "tensor_id": ps.tensor_id,
            "family": base_family,
            "plane_id": ps.plane_id,
            "channels": list(ps.channel_names),
            "outcome_domain": outcome_domain,
            "n_obs": int(ps.t_years.size),
            "p_bc": _safe_round(bc.p_bc, 6),
            **bc.payload,
            **asym,
        }

    pol_affect_records: List[Dict[str, Any]] = []
    pol_fam_set = set(USA_Q5_POL_AFFECT_FAMILIES)
    for ts in usa_rc_tensors:
        if ts.family not in pol_fam_set or ts.t_years.size < 10:
            continue
        try:
            ps = project_primary_plane_v2(ts, contracts=contracts)
        except KeyError:
            continue
        pol_affect_records.append(
            _eval_series_h1c(ps, outcome_domain="POLARIZATION_OR_AFFECT", base_family=ts.family)
        )

    erosion_records: List[Dict[str, Any]] = []
    if usa_ero_ts is not None:
        ero_ch = "v2x_horacc" if "v2x_horacc" in usa_ero_ts.channel_names else (
            "v2x_libdem" if "v2x_libdem" in usa_ero_ts.channel_names else None
        )
        if ero_ch is not None:
            by_fam_usa: Dict[str, List[PoliTensorND]] = {}
            for ts in usa_rc_tensors:
                by_fam_usa.setdefault(ts.family, []).append(ts)
            for l_fam, l_ch in USA_Q5_EROSION_JOIN_CANDIDATES:
                cands = by_fam_usa.get(l_fam, [])
                if not cands:
                    continue
                ts_l = sorted(cands, key=lambda s: (-int(s.t_years.size), str(s.tensor_id)))[0]
                joined = build_exact_year_ref_join_v2(
                    ts_l,
                    l_ch,
                    usa_ero_ts,
                    ero_ch,
                    invert_right_sign=True,
                    pair_mode="ideology_polarization",
                    join_id=f"USA_BENCH_Q5_{l_fam}_{l_ch}_X_NEG_{ero_ch}",
                )
                if joined is not None:
                    rec_e = _eval_series_h1c(
                        joined,
                        outcome_domain="INSTITUTIONAL_EROSION",
                        base_family=l_fam,
                    )
                    rec_e["erosion_tensor_id"] = usa_ero_ts.tensor_id
                    rec_e["erosion_channel"] = f"neg_{ero_ch}"
                    erosion_records.append(rec_e)

    n_total = len(pol_affect_records) + len(erosion_records)
    return {
        "status": "OK" if n_total > 0 else "NO_ELIGIBLE_USA_SERIES",
        "erosion_tensor_id": usa_ero_ts.tensor_id if usa_ero_ts is not None else None,
        "n_records_evaluated": n_total,
        "polarization_or_affect_records": pol_affect_records,
        "institutional_erosion_records": erosion_records,
        "included_in_stage2_fdr": False,
    }


def _evaluate_usa_q6_v204_mirror(
    usa_rc_tensors: Sequence[PoliTensorND],
    usa_ero_ts: Optional[PoliTensorND],
    *,
    contracts: Gate3V2Contracts,
    cfg: Gate2Config,
    b_base: int,
    b_max: int,
    esc_thr: float,
) -> Dict[str, Any]:
    ero_info = evaluate_orthogonal_erosion_guard_for_country(usa_ero_ts)
    brk_yr = ero_info.get("pelt_break_year")
    target_break_year = float(brk_yr) if brk_yr is not None else None

    sensor_records: List[Dict[str, Any]] = []
    skipped_sensors: List[str] = []

    for ts in usa_rc_tensors:
        if ts.family not in USA_Q6_ELIGIBLE_TIPO_A_FAMILIES or ts.causal_class != "A":
            skipped_sensors.append(f"{ts.family}:{ts.tensor_id}")
            continue
        try:
            res_q6 = evaluate_single_tensor_q6_v2(
                ts,
                contracts=contracts,
                target_break_year=target_break_year,
                cfg=cfg,
                b_base=b_base,
                b_max=b_max,
                escalation_p_threshold=esc_thr,
            )
        except (CausalClassViolationError, KeyError):
            skipped_sensors.append(f"{ts.family}:{ts.tensor_id}")
            continue
        sensor_records.append(res_q6)

    return {
        "status": "OK" if sensor_records else "NO_ELIGIBLE_TIPO_A_SENSORS",
        "erosion_tensor_id": usa_ero_ts.tensor_id if usa_ero_ts is not None else None,
        "target_break_year_used": _safe_round(target_break_year, 4) if target_break_year is not None else None,
        "erosion_guard": ero_info,
        "n_sensors_evaluated": len(sensor_records),
        "sensor_records": sensor_records,
        "skipped_non_tipo_a_or_ineligible_count": len(skipped_sensors),
        "included_in_stage2_fdr": False,
    }


def _evaluate_usa_benchmark_summary(
    usa_tensors: Sequence[PoliTensorND],
    contracts: Gate3V2Contracts,
    cfg: Gate2Config,
    *,
    cabinet_episodes: Sequence[Mapping[str, Any]] = (),
    signed_approval_promoted_to_3a: bool = False,
    b_base: int = 999,
    b_max: int = 4999,
    esc_thr: float = 0.05,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    usa_rc_tensors = _filter_usa_rc_tensors(usa_tensors)
    n_r2_excluded = sum(
        1
        for ts in usa_tensors
        if ts.country_iso3 == "USA"
        and not bool(ts.meta.get("is_aggregate", False))
        and _is_sensitivity_r2_tensor(ts)
    )
    usa_ero_ts = _find_usa_erosion_tensor(usa_rc_tensors)

    rows: List[Dict[str, Any]] = []
    for ts in usa_rc_tensors:
        if ts.t_years.size < 10:
            continue
        try:
            ps = project_primary_plane_v2(ts, contracts=contracts)
        except KeyError:
            continue
        rng, _ = stateless_stage_rng(cfg.master_seed, ts.tensor_id, "GSJS", "USA_BENCHMARK_POST_STAGE1", 1)
        res = analyze_single_spell(
            ps.t_years,
            ps.X,
            ps.se,
            pair_mode=ps.pair_mode,
            noise_regime="GSJS",
            cfg=cfg,
            compute_wwz=False,
            plane_meta=ps.meta,
            rng=rng,
        )
        w_gsjs, _ = compute_dual_observation_weights(
            ps.t_years,
            ps.X,
            ps.se,
            regime="GSJS",
            conventional_eta_opt=cfg.conventional_eta_opt,
            conventional_eta_pes=cfg.conventional_eta_pes,
        )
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
        geom_full["chirality_2d_p_value"] = float(res["geometry"]["chirality_2d_p_value"])
        rows.append(
            {
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "plane_id": ps.plane_id,
                "n_obs": int(ps.t_years.size),
                "estimated_period_yr": res.get("estimated_period_yr"),
                "gls_p_benchmark": round(float(res["gls"]["p_value"]), 6),
                "cycle_detected_benchmark": bool(res["cycle_detected"]),
                "wsindy_physics": _summarize_wsindy_physics(res.get("wsindy")),
                "phase_geometry": _summarize_phase_geometry(geom_full),
            }
        )

    primary_f1_mirror = _evaluate_usa_primary_f1_mirror(
        usa_rc_tensors,
        contracts=contracts,
        cfg=cfg,
        signed_approval_promoted_to_3a=signed_approval_promoted_to_3a,
        b_base=b_base,
        b_max=b_max,
        esc_thr=esc_thr,
    )

    arm_4b2_usa = evaluate_arm_4b2_wear_and_iqr_v2(
        usa_rc_tensors,
        cfg=cfg,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
        allow_usa_benchmark_only=True,
    )
    usa_eps = [
        ep
        for ep in cabinet_episodes
        if str(ep.get("country_iso3", "")).strip().upper() == "USA"
    ]
    usa_comp_eps = [
        ep
        for ep in usa_eps
        if not _safe_flag_bool(ep.get("caretaker_flag", False))
        and not _safe_flag_bool(ep.get("constitutional_pact_turnover", False))
    ]
    q4_arm_4b2_mirror = {
        **arm_4b2_usa,
        "usa_cabinet_episodes_total_count": len(usa_eps),
        "usa_cabinet_episodes_competitive_count": len(usa_comp_eps),
        "included_in_stage2_fdr": False,
    }

    q5_mirror = _evaluate_usa_q5_isolated_mirror(
        usa_rc_tensors,
        usa_ero_ts,
        contracts=contracts,
        cfg=cfg,
        b_base=b_base,
        b_max=b_max,
        esc_thr=esc_thr,
    )

    q6_mirror = _evaluate_usa_q6_v204_mirror(
        usa_rc_tensors,
        usa_ero_ts,
        contracts=contracts,
        cfg=cfg,
        b_base=b_base,
        b_max=b_max,
        esc_thr=esc_thr,
    )

    stage1_ref = _load_stage1_v12_reference(project_root)

    return {
        "country_iso3": "USA",
        "epistemic_role": "BENCHMARK_CALIBRADO_POST_STAGE1",
        "included_in_stage2_fdr": False,
        "n_sensitivity_r2_excluded": int(n_r2_excluded),
        "n_tensors_evaluated": len(rows),
        "records": rows,
        "primary_f1_mirror": primary_f1_mirror,
        "q4_arm_4b2_mirror": q4_arm_4b2_mirror,
        "q5_curvature_and_erosion_mirror": q5_mirror,
        "q6_v204_seismograph_mirror": q6_mirror,
        "stage1_v12_reference": stage1_ref,
    }


def run_chamber_3a_v2(
    ctx: PreflightV2Context,
    *,
    stage_root: Path,
    workers: int = 4,
    vault_bundle_override: Optional[LoadedStage2VaultBundle] = None,
    redteam_report: Optional[Mapping[str, Any]] = None,
    b_base_override: Optional[int] = None,
    b_max_override: Optional[int] = None,
) -> Dict[str, Any]:
    """Ejecuta la Cámara `3A` de `Stage 2 Global` y sella `3a_execution_receipt.json` + `.sha256`."""
    c3a_dir = stage_root / "chamber_3a"
    rec_path = c3a_dir / "3a_execution_receipt.json"
    sha_path = c3a_dir / "3a_execution_receipt.sha256"
    if rec_path.exists() or sha_path.exists():
        raise MasterRunAlreadySealedError(
            f"La Cámara 3A de Stage 2 en '{c3a_dir}' ya fue ejecutada y sellada; prohibido re-ejecutar."
        )

    # Precalentamiento hilo principal antes de abrir ThreadPoolExecutor
    get_topology_diagnostics(mode="auto")

    bundle = (
        vault_bundle_override
        if vault_bundle_override is not None
        else load_stage2_vault_bundle(
            project_root=ctx.project_root,
            mode="stage2_global",
            contracts=ctx.contracts,
        )
    )

    mc_cfg = ctx.prereg.get("gate3_analysis_plan", {}).get("monte_carlo_protocol", {})
    b_base = int(b_base_override if b_base_override is not None else mc_cfg.get("b_base", 999))
    b_max = int(b_max_override if b_max_override is not None else mc_cfg.get("b_max", 4999))
    esc_thr = float(mc_cfg.get("escalation_p_threshold", 0.05))

    rc_tensors_sorted: Tuple[PoliTensorND, ...] = tuple(
        sorted(
            bundle.virgin_47_rc_tensors,
            key=lambda s: (str(s.country_iso3), str(s.family), str(s.tensor_id)),
        )
    )

    # Agrupar los 47 países vírgenes y seleccionar <= 1 reloj primario F1 por país
    by_iso: Dict[str, List[PoliTensorND]] = {}
    inst_erosion_by_country: Dict[str, PoliTensorND] = {}
    for ts in rc_tensors_sorted:
        by_iso.setdefault(ts.country_iso3, []).append(ts)
        if ts.family == "INST_EROSION_ANNUAL":
            prev = inst_erosion_by_country.get(ts.country_iso3)
            if prev is None or ts.t_years.size > prev.t_years.size:
                inst_erosion_by_country[ts.country_iso3] = ts

    primary_f1_tensors: List[PoliTensorND] = []
    for iso in sorted(by_iso.keys()):
        chosen = select_primary_f1_clock_for_country(
            by_iso[iso],
            signed_approval_promoted_to_3a=ctx.signed_approval_promoted_to_3a,
        )
        if chosen is not None and chosen.t_years.size >= 10:
            primary_f1_tensors.append(chosen)

    # Evaluar también GBR_POLICY_MOOD_ANNUAL en F2 quiralidad (sin entrar en F1)
    gbr_mood_f2_entries: List[HypothesisEntryV2] = []
    for ts_g in by_iso.get("GBR", []):
        if ts_g.family == "GBR_POLICY_MOOD_ANNUAL" and ts_g.t_years.size >= 15:
            ps_g = project_primary_plane_v2(ts_g, contracts=ctx.contracts)
            w_g, _ = compute_dual_observation_weights(
                ps_g.t_years,
                ps_g.X,
                ps_g.se,
                regime="GSJS",
                conventional_eta_opt=ctx.cfg.conventional_eta_opt,
                conventional_eta_pes=ctx.cfg.conventional_eta_pes,
            )

            def _gbr_chir_fn(n_surr: int, rng: np.random.Generator, _ps: Any = ps_g, _w: Any = w_g) -> Tuple[float, Dict[str, Any]]:
                gm = evaluate_phase_geometry_and_chirality(
                    _ps.t_years,
                    _ps.X,
                    pair_mode=_ps.pair_mode,
                    weights=_w,
                    lambda_scale=ctx.cfg.spline_lambda_scale,
                    spline_n_grid=ctx.cfg.spline_lambda_grid_size,
                    spline_log10_min=ctx.cfg.spline_lambda_log10_min,
                    spline_log10_max=ctx.cfg.spline_lambda_log10_max,
                    n_chirality_surrogates=n_surr,
                    rng=rng,
                )
                return float(gm["chirality_2d_p_value"]), {"lz_trap_obs": round(float(gm["lz_trap_observed_xy"]), 5)}

            bc_gbr = run_besag_clifford_two_stage(
                master_seed=ctx.cfg.master_seed,
                spell_id=ts_g.tensor_id,
                noise_regime="GSJS",
                test_id="GBR_MOOD_CHIRALITY_F2",
                b_base=b_base,
                b_max=b_max,
                escalation_p_threshold=esc_thr,
                eval_fn=_gbr_chir_fn,
            )
            des_g = map_family_to_design_id_v2(ts_g.family, ts_g.t_years)
            pow_g = evaluate_power_eligibility_v2(des_g, "F2", ctx.prereg)
            ok_g = bool(bc_gbr.p_bc <= float(ctx.cfg.chirality_alpha))
            gbr_mood_f2_entries.append(
                HypothesisEntryV2(
                    hypothesis_uid=f"F2::CONTINUATION_S1_FULL::GBR::GBR_MOOD_CHIRALITY::{ts_g.tensor_id}",
                    country_iso3="GBR",
                    pool="CONTINUATION_S1_FULL",
                    fdr_family="F2",
                    spell_id=ts_g.tensor_id,
                    family_name=ts_g.family,
                    test_label="H1B_GBR_POLICY_MOOD_CLASS_II",
                    p_value_gsjs=bc_gbr.p_bc,
                    structural_gates_passed_gsjs=ok_g,
                    confirmed_mean_se2=ok_g,
                    power=pow_g,
                    extra=dict(bc_gbr.payload),
                )
            )
            break

    eff_workers = max(1, int(workers))
    if eff_workers == 1 or len(primary_f1_tensors) <= 1:
        f1_records = [
            _evaluate_primary_f1_spell_v2(
                ts,
                contracts=ctx.contracts,
                prereg=ctx.prereg,
                cfg=ctx.cfg,
                b_base=b_base,
                b_max=b_max,
                esc_thr=esc_thr,
            )
            for ts in primary_f1_tensors
        ]
    else:
        with ThreadPoolExecutor(max_workers=eff_workers) as pool_ex:
            futs = [
                pool_ex.submit(
                    _evaluate_primary_f1_spell_v2,
                    ts,
                    contracts=ctx.contracts,
                    prereg=ctx.prereg,
                    cfg=ctx.cfg,
                    b_base=b_base,
                    b_max=b_max,
                    esc_thr=esc_thr,
                )
                for ts in primary_f1_tensors
            ]
            f1_records = [f.result() for f in futs]

    f1_records = sorted(f1_records, key=lambda r: (str(r["country_iso3"]), str(r["tensor_id"])))

    base_entries: List[HypothesisEntryV2] = []
    for rec in f1_records:
        base_entries.extend(rec["fdr_entries"])
    base_entries.extend(gbr_mood_f2_entries)

    q2_entries, q2_out = build_q2_v2_hypothesis_entries_and_outputs(
        tensors=rc_tensors_sorted,
        wdi_controls_by_country=bundle.wdi_controls_by_country,
        contracts=ctx.contracts,
        prereg=ctx.prereg,
        cfg=ctx.cfg,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )
    base_entries.extend(q2_entries)

    q3_entries, q3_out = build_q3_v2_hypothesis_entries_and_outputs(
        tensors=rc_tensors_sorted,
        primary_f1_records=f1_records,
        contracts=ctx.contracts,
        prereg=ctx.prereg,
        cfg=ctx.cfg,
        signed_approval_promoted_to_3a=ctx.signed_approval_promoted_to_3a,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )
    base_entries.extend(q3_entries)

    q5_entries, q5_out = build_q5_v2_hypothesis_entries_and_outputs(
        tensors=rc_tensors_sorted,
        contracts=ctx.contracts,
        prereg=ctx.prereg,
        cfg=ctx.cfg,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )
    base_entries.extend(q5_entries)

    q6_entries, q6_out = build_q6_v2_hypothesis_entries_and_outputs(
        tensors=rc_tensors_sorted,
        inst_erosion_by_country=inst_erosion_by_country,
        contracts=ctx.contracts,
        prereg=ctx.prereg,
        cfg=ctx.cfg,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )
    base_entries.extend(q6_entries)

    # Pasada 1 FDR para identificar los ciclos F1 confirmados antes de Arm 4A
    ledger_pass1 = build_fdr_ledger_v2(
        base_entries,
        signed_approval_promoted_to_3a=ctx.signed_approval_promoted_to_3a,
    )
    f1_conf_uids = {
        uid
        for uid, row in ledger_pass1["by_uid"].items()
        if row.get("fdr_family") == "F1" and bool(row.get("confirmed_g3", False))
    }

    q4_entries, q4_out = build_q4_v2_hypothesis_entries_and_outputs(
        tensors=rc_tensors_sorted,
        cabinet_episodes=bundle.cabinet_episodes_records,
        primary_f1_records=f1_records,
        f1_confirmed_uids=f1_conf_uids,
        prereg=ctx.prereg,
        cfg=ctx.cfg,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=esc_thr,
    )

    all_entries = base_entries + q4_entries
    final_fdr_ledger = build_fdr_ledger_v2(
        all_entries,
        signed_approval_promoted_to_3a=ctx.signed_approval_promoted_to_3a,
    )

    sec_corrob = build_secondary_corroboration_summary_v2(
        tensors=rc_tensors_sorted,
        contracts=ctx.contracts,
        cfg=ctx.cfg,
        signed_approval_promoted_to_3a=ctx.signed_approval_promoted_to_3a,
    )

    verdicts_payload = {
        "stage_id": "STAGE2_GLOBAL_47",
        "schema_version": ctx.contracts.schema_version,
        "signed_approval_promoted_to_3a": ctx.signed_approval_promoted_to_3a,
        "usa_excluded_from_stage2_fdr": True,
        "questions": {
            "Q1_GLOBAL": resolve_manifesto_q1_v2_verdict(
                primary_f1_records=f1_records,
                fdr_ledger=final_fdr_ledger,
                inst_erosion_by_country=inst_erosion_by_country,
                secondary_corroboration=sec_corrob,
                signed_approval_promoted_to_3a=ctx.signed_approval_promoted_to_3a,
            ),
            "Q2_GLOBAL": resolve_manifesto_q2_v2_verdict(
                basket_results=q2_out,
                fdr_ledger=final_fdr_ledger,
            ),
            "Q3_GLOBAL": resolve_manifesto_q3_v2_verdict(
                q3_outputs=q3_out,
                fdr_ledger=final_fdr_ledger,
            ),
            "Q4_GLOBAL": resolve_manifesto_q4_v2_verdict(
                q4_outputs=q4_out,
                fdr_ledger=final_fdr_ledger,
            ),
            "Q5_GLOBAL": resolve_manifesto_q5_v2_verdict(
                q5_outputs=q5_out,
                fdr_ledger=final_fdr_ledger,
            ),
            "Q6_GLOBAL": resolve_manifesto_q6_v2_verdict(
                q6_outputs=q6_out,
                fdr_ledger=final_fdr_ledger,
            ),
        },
    }

    spells_serialized: List[Dict[str, Any]] = []
    for rec in f1_records:
        f1_row = final_fdr_ledger["by_uid"].get(rec["f1_uid"], {})
        ws_phys = _summarize_wsindy_physics(rec["gsjs"].get("wsindy"))
        ph_geom = _summarize_phase_geometry(rec["geom_full"])
        spells_serialized.append(
            {
                "country_iso3": rec["country_iso3"],
                "tensor_id": rec["tensor_id"],
                "family": rec["family"],
                "design_id": rec["design_id"],
                "pool": rec["pool"],
                "n_obs": rec["n_obs"],
                "span_yr": rec["span_yr"],
                "f1_uid": rec["f1_uid"],
                "p_gls_bc": round(float(rec["p_gls_bc"]), 6),
                "f1_q_value_bh": f1_row.get("q_value_bh"),
                "f1_epistemic_status": f1_row.get("epistemic_status", "INCONCLUSO_BAJO_FRONTERA"),
                "estimated_period_yr": rec.get("estimated_period_yr"),
                "continuation_1996": rec["continuation_1996"],
                "wsindy_physics": ws_phys,
                "phase_geometry": ph_geom,
            }
        )

    wsindy_law_counts_f1 = _count_wsindy_law_regimes(
        [str(sp["wsindy_physics"]["physical_law_regime"]) for sp in spells_serialized]
    )

    spells_payload = {
        "stage_id": "STAGE2_GLOBAL_47",
        "n_primary_f1_countries": len(spells_serialized),
        "n_virgin_47_rc_tensors_loaded": len(bundle.virgin_47_rc_tensors),
        "n_sensitivity_r2_tensors_loaded": len(bundle.virgin_47_r2_tensors),
        "wsindy_law_counts_f1": wsindy_law_counts_f1,
        "spells": spells_serialized,
    }
    usa_bench_payload = _evaluate_usa_benchmark_summary(
        bundle.usa_benchmark_tensors,
        ctx.contracts,
        ctx.cfg,
        cabinet_episodes=bundle.cabinet_episodes_records,
        signed_approval_promoted_to_3a=ctx.signed_approval_promoted_to_3a,
        b_base=b_base,
        b_max=b_max,
        esc_thr=esc_thr,
        project_root=ctx.project_root,
    )

    c3a_dir.mkdir(parents=True, exist_ok=True)
    artifact_hashes: Dict[str, str] = {}
    artifact_hashes["3a_spell_results.json"] = write_json_lf(
        c3a_dir / "3a_spell_results.json", _sanitize_json_tree(spells_payload)
    )
    artifact_hashes["3a_fdr_ledger.json"] = write_json_lf(
        c3a_dir / "3a_fdr_ledger.json", _sanitize_json_tree(final_fdr_ledger)
    )
    artifact_hashes["3a_manifesto_verdicts.json"] = write_json_lf(
        c3a_dir / "3a_manifesto_verdicts.json", _sanitize_json_tree(verdicts_payload)
    )
    artifact_hashes["3a_usa_post_stage1_benchmark.json"] = write_json_lf(
        c3a_dir / "3a_usa_post_stage1_benchmark.json", _sanitize_json_tree(usa_bench_payload)
    )
    if redteam_report is not None:
        artifact_hashes["3a_redteam_v2.json"] = write_json_lf(
            c3a_dir / "3a_redteam_v2.json", _sanitize_json_tree(redteam_report)
        )

    receipt_payload = {
        "stage_id": "STAGE2_GLOBAL_47",
        "scope": "global",
        "prereg_sha256": ctx.prereg_sha256,
        "contracts_schema_version": ctx.contracts.schema_version,
        "contracts_sha256": ctx.contracts.contracts_sha256,
        "signed_approval_promoted_to_3a": ctx.signed_approval_promoted_to_3a,
        "usa_excluded_from_stage2_fdr": True,
        "vault_audit": bundle.audit.to_dict(),
        "artifact_sha256": artifact_hashes,
    }
    rec_digest = write_json_lf(rec_path, _sanitize_json_tree(receipt_payload))
    write_text_lf(sha_path, f"{rec_digest}  {rec_path.name}\n")

    return {
        "status": "SEALED_CHAMBER_3A_V2",
        "receipt_path": str(rec_path),
        "receipt_sha256": rec_digest,
        "n_primary_f1_countries": len(spells_serialized),
    }
