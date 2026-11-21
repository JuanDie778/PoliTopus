"""Motor matemático `politopus` (Gate 2B/2C): topología, espectral irregular, WSINDy y Kuramoto."""

from politopus.config import Gate2Config
from politopus.decision import evaluate_series_decisions
from politopus.engine_bridge import (
    PINNED_SHA256,
    EngineDriftError,
    evaluate_2d_topology_via_bridge,
    get_topology_diagnostics,
)
from politopus.extremes import evaluate_extremes_curvature
from politopus.geometry import (
    build_natural_conjugate_plane,
    compute_trapezoidal_lz_rate,
    evaluate_phase_geometry_and_chirality,
)
from politopus.noise import compute_dual_observation_weights, gsjs_noise_variance_1d
from politopus.pipeline import (
    analyze_oracle_panel,
    analyze_oracle_sample,
    analyze_single_spell,
)
from politopus.seismograph import CausalClassViolationError, evaluate_causal_seismograph
from politopus.smoothing import (
    fornberg_3pt_irregular_derivative,
    precompute_spline_basis,
    smooth_batch_with_basis,
    smooth_series_exact_t,
)
from politopus.spectral import (
    compute_wwz_morlet,
    evaluate_gls_against_red_null,
    gls_periodogram_batch,
    precompute_gls_basis,
)
from politopus.surrogates import (
    IrregularGridError,
    block_bootstrap_irregular,
    car2_2d_reversible_batch,
    iaaft_batch,
    ols_detrend_batch,
    ou_2d_reversible_batch,
    ou_exact_1d_batch,
    overdamped_car2_batch,
)
from politopus.sync import evaluate_kuramoto_synchronization
from politopus.wsindy import (
    build_weak_test_matrices,
    compute_bic_shared_neff,
    compute_bretherton_neff_residual,
    compute_causal_velocity_1d,
    fit_weak_esindy,
)

__all__ = [
    "CausalClassViolationError",
    "EngineDriftError",
    "Gate2Config",
    "IrregularGridError",
    "PINNED_SHA256",
    "analyze_oracle_panel",
    "analyze_oracle_sample",
    "analyze_single_spell",
    "block_bootstrap_irregular",
    "build_natural_conjugate_plane",
    "build_weak_test_matrices",
    "car2_2d_reversible_batch",
    "compute_bic_shared_neff",
    "compute_bretherton_neff_residual",
    "compute_causal_velocity_1d",
    "compute_dual_observation_weights",
    "compute_trapezoidal_lz_rate",
    "compute_wwz_morlet",
    "evaluate_2d_topology_via_bridge",
    "evaluate_causal_seismograph",
    "evaluate_extremes_curvature",
    "evaluate_gls_against_red_null",
    "evaluate_kuramoto_synchronization",
    "evaluate_phase_geometry_and_chirality",
    "evaluate_series_decisions",
    "fit_weak_esindy",
    "fornberg_3pt_irregular_derivative",
    "get_topology_diagnostics",
    "gls_periodogram_batch",
    "gsjs_noise_variance_1d",
    "iaaft_batch",
    "ols_detrend_batch",
    "ou_2d_reversible_batch",
    "ou_exact_1d_batch",
    "overdamped_car2_batch",
    "precompute_gls_basis",
    "precompute_spline_basis",
    "smooth_batch_with_basis",
    "smooth_series_exact_t",
]
