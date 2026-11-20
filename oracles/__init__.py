"""Paquete sintético `oracles`: verdad analítica y batería anti-Slutsky-Yule (Gate 2A)."""

from oracles.battery import benchmark_single_cell, clopper_pearson_ci, run_oracle_battery
from oracles.noise import VALID_NOISE_REGIMES, apply_dual_noise, select_eta_for_regime
from oracles.nulls import (
    BIVARIATE_NULL_GENERATORS,
    generate_n1_ar1,
    generate_n2_ar1_smooth,
    generate_n3_rw_drift,
    generate_n4_ou1d,
    generate_n5_ou2d_rev,
    generate_n6_ou2d_irrev,
    generate_n7_common_driver,
    generate_n8_monotone_coupled,
)
from oracles.positives import (
    BIVARIATE_POSITIVE_GENERATORS,
    generate_p1_damped,
    generate_p2_thermostat,
    generate_p3_hopf,
    generate_p4_chirp,
    generate_p5_regime_break,
    generate_p6_bounded_logit,
    generate_p7_kuramoto_sync,
    generate_p8_horseshoe,
)
from oracles.sampling import (
    compact_real_profiles_to_six_archetypes,
    default_six_archetypes,
    synthetic_irregular_grid,
)
from oracles.truth import (
    AnalyticalTruth,
    GridDesign,
    OraclePanelSample,
    OracleSample,
    ensure_f64_c,
)

__all__ = [
    "AnalyticalTruth",
    "BIVARIATE_NULL_GENERATORS",
    "BIVARIATE_POSITIVE_GENERATORS",
    "GridDesign",
    "OraclePanelSample",
    "OracleSample",
    "VALID_NOISE_REGIMES",
    "apply_dual_noise",
    "benchmark_single_cell",
    "clopper_pearson_ci",
    "compact_real_profiles_to_six_archetypes",
    "default_six_archetypes",
    "ensure_f64_c",
    "generate_n1_ar1",
    "generate_n2_ar1_smooth",
    "generate_n3_rw_drift",
    "generate_n4_ou1d",
    "generate_n5_ou2d_rev",
    "generate_n6_ou2d_irrev",
    "generate_n7_common_driver",
    "generate_n8_monotone_coupled",
    "generate_p1_damped",
    "generate_p2_thermostat",
    "generate_p3_hopf",
    "generate_p4_chirp",
    "generate_p5_regime_break",
    "generate_p6_bounded_logit",
    "generate_p7_kuramoto_sync",
    "generate_p8_horseshoe",
    "run_oracle_battery",
    "select_eta_for_regime",
    "synthetic_irregular_grid",
]
