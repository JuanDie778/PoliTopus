"""Reglas compuestas de decisión congelables (`decision.py`) para Gate 2 y Gate 3."""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

from politopus.config import Gate2Config


def evaluate_series_decisions(
    *,
    cfg: Gate2Config,
    gls_res: Mapping[str, Any],
    wwz_res: Mapping[str, Any],
    geom_res: Mapping[str, Any],
    wsindy_res: Mapping[str, Any],
    extremes_res: Mapping[str, Any],
    n_obs: int,
    span_yr: float,
    pessimistic_not_robust: bool = False,
    below_detectability_frontier: bool = False,
) -> Dict[str, Any]:
    """
    Aplica sin re-ajuste manual las reglas de decisión compuestas sobre los invariantes
    calculados por `spectral`, `geometry`, `wsindy` y `extremes`.
    """
    alpha = float(cfg.alpha_level)
    pair_mode = str(geom_res.get("pair_mode", "ideology_polarization"))

    # 1. Quiralidad 2D observada (H1b, aplicable a pares conjugados observados)
    chir_p = float(geom_res.get("chirality_2d_p_value", 1.0))
    chirality_detected = bool(pair_mode == "conjugate_2d" and chir_p <= float(cfg.chirality_alpha))

    # 2. Evaluación espectral primaria (umbral finito calibrado en modo cinemático 1D vs conjugado 2D)
    gls_p = float(gls_res.get("p_value", 1.0))
    t_gls = float(gls_res.get("peak_period_yr", 0.0))
    r_cyc = float(gls_res.get("r_cycles_in_span", 0.0))
    eff_gls_alpha = alpha if pair_mode == "conjugate_2d" else float(cfg.cycle_kinematic_gls_alpha)
    gls_sig = bool(gls_p <= eff_gls_alpha and r_cyc >= float(cfg.min_r_cycles_for_detection))

    # 3. Rotación y autovalores complejos sobre el par conjugado natural (Ajuste 1)
    conj_topo = geom_res.get("conjugate_topology", {})
    lz_conj = abs(float(conj_topo.get("lz_mean", 0.0)))
    winding_conj = float(conj_topo.get("winding_turns", 0.0))
    jac_conj = conj_topo.get("jacobian", {})
    jac_im = float(jac_conj.get("im_lambda_abs", 0.0))
    jac_period = jac_conj.get("orbital_period")

    bag_im_q10 = float(wsindy_res.get("bag_im_lambda_q10", 0.0))
    bag_prob_complex = float(wsindy_res.get("bag_prob_complex", 0.0))
    wsindy_period = wsindy_res.get("linear_period_yr")

    if pair_mode == "conjugate_2d":
        # En 2D observado exigimos quiralidad significativa + autovalores complejos robustos
        # (bloquea N6_OU2D_IRREV donde L_z != 0 pero Im(lambda) == 0)
        rotation_ok = bool(
            chirality_detected
            and lz_conj > float(cfg.min_lz_conjugate_2d)
            and winding_conj >= float(cfg.min_winding_conjugate_2d)
        )
        complex_eigs_ok = bool(
            bag_im_q10 > 1e-4 and bag_prob_complex >= float(cfg.bag_complex_prob_conjugate)
        )
    else:
        # En familias (I, P) evaluamos rotación sobre (Ĩ, -dĨ/dt_norm) sin exigir L_z(I, P) != 0
        rotation_ok = bool(
            lz_conj > float(cfg.min_lz_kinematic)
            and winding_conj >= float(cfg.min_winding_kinematic)
        )
        complex_eigs_ok = bool(
            (bag_im_q10 > 1e-4 and bag_prob_complex >= float(cfg.bag_complex_prob_kinematic))
            or jac_im > 1e-4
        )

    # 4. Concordancia de período entre estimador espectral GLS y operador diferencial
    ref_orb_period: Optional[float] = None
    if wsindy_period is not None and float(wsindy_period) > 0.0:
        ref_orb_period = float(wsindy_period)
    elif jac_period is not None and float(jac_period) > 0.0:
        ref_orb_period = float(jac_period)

    if ref_orb_period is not None and t_gls > 0.0:
        ratio_T = max(t_gls / ref_orb_period, ref_orb_period / t_gls)
        concordant_period = bool(ratio_T <= float(cfg.period_concordance_max_ratio))
    else:
        ratio_T = None
        concordant_period = False

    cycle_detected = bool(gls_sig and rotation_ok and complex_eigs_ok and concordant_period)

    # 5. Curvatura de extremos H1c y deriva de período Q4 (condicionada estrictamente a cycle_detected)
    horseshoe_detected = bool(extremes_res.get("horseshoe_detected", False))
    drift_p = float(wwz_res.get("period_drift_p_value", 1.0))
    drift_slope = float(wwz_res.get("period_drift_slope_yr_per_yr", 0.0))
    period_drift_detected = bool(
        cycle_detected and drift_p <= float(cfg.wwz_drift_alpha) and abs(drift_slope) > 0.035
    )

    # 6. Etiqueta epistémica global ante potencia limitada / régimen pesimista (Q2 = A)
    if cycle_detected:
        primary_verdict = "CICLO_DETECTADO"
    elif below_detectability_frontier:
        primary_verdict = "INCONCLUSO_BAJO_FRONTERA"
    elif pessimistic_not_robust:
        primary_verdict = "INCONCLUSO_NO_ROBUSTO_PESIMISTA"
    else:
        primary_verdict = "NO_CICLO_SOBRE_FRONTERA"

    return {
        "primary_verdict": primary_verdict,
        "cycle_detected": cycle_detected,
        "chirality_detected": chirality_detected,
        "horseshoe_detected": horseshoe_detected,
        "period_drift_detected": period_drift_detected,
        "wsindy_complex_recovered": bool(bag_im_q10 > 1e-4 and bag_prob_complex >= 0.80),
        "estimated_period_yr": round(t_gls, 4) if t_gls > 0.0 else None,
        "orbital_period_yr": round(ref_orb_period, 4) if ref_orb_period is not None else None,
        "period_ratio_gls_vs_ode": round(float(ratio_T), 4) if ratio_T is not None else None,
        "components": {
            "gls_significant": gls_sig,
            "rotation_conjugate_ok": rotation_ok,
            "complex_eigenvalues_ok": complex_eigs_ok,
            "period_concordant": concordant_period,
        },
        "flags": {
            "pessimistic_not_robust": bool(pessimistic_not_robust),
            "below_detectability_frontier": bool(below_detectability_frontier),
            "n_obs": int(n_obs),
            "span_yr": round(float(span_yr), 4),
        },
    }
