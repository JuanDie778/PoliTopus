"""Configuración canónica inmutable (`Gate2Config`) congelable en `PREREGISTRO_v1.json`."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Tuple


@dataclass(frozen=True)
class Gate2Config:
    """
    Todos los hiperparámetros de estimación, subrogados y reglas de decisión de Gate 2.
    Ningún módulo de `politopus/` emplea umbrales mágicos fuera de este contrato.
    """

    config_version: str = "gate2_v1.0"
    master_seed: int = 20261120
    alpha_level: float = 0.05
    cycle_kinematic_gls_alpha: float = 0.028  # calibrado en oracles/ para FPR simultáneo <= 0.05 en 86 celdas
    chirality_alpha: float = 0.022  # calibrado en oracles/ para FPR simultáneo <= 0.05 en celdas conjugate_2d
    extremes_alpha: float = 0.020
    kuramoto_alpha: float = 0.025
    wwz_drift_alpha: float = 0.017
    fdr_q_gate3: float = 0.05

    # Suavizado sobre t_years exacto (escala adimensional tau in [0, 1])
    spline_lambda_grid_size: int = 25
    spline_lambda_log10_min: float = -5.5
    spline_lambda_log10_max: float = -0.5
    spline_lambda_scale: float = 1.0  # factor multiplicativo para perturbación ±20% en 2C

    # Espectral: GLS Lomb-Scargle + WWZ Morlet
    gls_oversample: int = 8
    gls_min_cycles_in_span: float = 1.75
    gls_nyquist_factor: float = 0.55  # exige ~3.6 obs por ciclo mínimo para resolver retrato de fases
    gls_daniell_half_bins: int = 4
    gls_bg_floor: float = 0.08
    gls_n_surrogates: int = 199
    wwz_decay_c: float = 0.045  # constante de Foster (1996, §4) para evolución secular en series de 2–5 ciclos
    wwz_n_freqs: int = 48
    wwz_drift_n_surrogates: int = 199

    # Geometría, rotación y quiralidad 2D
    chirality_n_surrogates: int = 199
    min_r_cycles_for_detection: float = 2.0
    period_concordance_max_ratio: float = 1.65
    min_lz_conjugate_2d: float = 0.05
    min_lz_kinematic: float = 0.10
    min_winding_conjugate_2d: float = 1.15
    min_winding_kinematic: float = 1.35
    bag_complex_prob_conjugate: float = 0.85
    bag_complex_prob_kinematic: float = 0.75

    # Weak-SINDy / E-SINDy y BIC con N_eff común sobre residuos
    wsindy_min_nobs: int = 28
    wsindy_test_poly_p: int = 4
    wsindy_n_test_funcs: int = 28
    wsindy_support_frac: float = 0.16
    wsindy_stlsq_thresholds: Tuple[float, ...] = (0.05, 0.14, 0.28)
    wsindy_ridge: float = 1e-5
    esindy_n_bags: int = 60
    esindy_inclusion_prob: float = 0.60
    neff_floor: float = 2.0

    # Extremos simétricos H1c (Lind-Mehlum + HAC pivotal OU bootstrap)
    extremes_hac_max_lags: int = 0  # 0 => automático Newey-West floor(4*(N/100)^(2/9))
    extremes_vertex_quantile_bounds: Tuple[float, float] = (0.10, 0.90)
    extremes_n_surrogates: int = 249

    # Sismógrafo causal H1d (exclusivo Tipo A)
    seismograph_min_prefix_obs: int = 8
    seismograph_window_obs: int = 8
    seismograph_n_surrogates: int = 199

    # Sincronización de Kuramoto R(t)
    kuramoto_n_surrogates: int = 299
    kuramoto_min_countries: int = 3

    # Ruido convencional para canales sin error estándar reportado
    conventional_eta_opt: float = 0.10
    conventional_eta_pes: float = 0.50

    # Punto operativo de referencia de sensibilidad en oracles/
    operating_point_r_cycles: float = 3.2
    operating_point_zeta: float = 0.08
    sensitivity_min_threshold: float = 0.85

    def to_canonical_dict(self) -> Dict[str, Any]:
        raw = asdict(self)
        out: Dict[str, Any] = {}
        for k, v in sorted(raw.items()):
            if isinstance(v, tuple):
                out[k] = list(v)
            else:
                out[k] = v
        return out
