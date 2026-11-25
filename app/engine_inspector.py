"""Inspector de caja blanca sobre el motor congelado `politopus/` (`app/engine_inspector.py`).

Ejecuta el pipeline real inmutable `politopus.pipeline.analyze_single_spell` y extrae,
sin alterar jamás el veredicto del motor congelado, todos los objetos matemáticos
necesarios para visualización diagnóstica:
  - Curvas GLS completas (`freqs_cpy`, `periods_yr`, `power_obs`, `z_obs_smooth`,
    `z_null_mean`, `z_null_q95`, `ratio_obs`) sincronizadas bit a bit por estado RNG.
  - Espectrograma WWZ Morlet 2D completo (`tau_years`, `periods_yr`, `z_matrix`, `ridge_period_yr`).
  - Retrato de fases 2D (`u/v_raw_norm`, `u/v_smooth_norm`, `du_dt`, `dv_dt`), contorno
    cónico exacto de Fitzgibbon y campo vectorial 2D (`13x13`) del Jacobiano lineal.
  - Reconstrucción simbólica EXACTA de las EDOs Weak-SINDy (`L0..L3`) con paridad
    100 % idéntica en `selected_library` y `selected_bic`, ecuaciones LaTeX/texto plano
    y curva de predicción causal a 1 paso (`ode_1step_*`, `ode_1step_r2`).
  - Curvatura simétrica de herradura H1c (dispersión + parábola cuadrática + vértice).
  - Pistas físicas objetivas en español (`diagnostic_hints`).
"""

from __future__ import annotations

import copy
from dataclasses import replace as dc_replace
import math
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from app.catalog import StudioCatalog, _array_to_strict_list, _safe_float, sanitize_json
from politopus.config import Gate2Config
from politopus.data_access import PoliSeries, PoliTensorND
from politopus.engine_bridge import evaluate_2d_topology_via_bridge, get_topology_diagnostics
from politopus.gate3.monte_carlo import stateless_stage_rng
from politopus.geometry import build_natural_conjugate_plane
from politopus.noise import compute_dual_observation_weights
from politopus.pipeline import analyze_single_spell
from politopus.planes import DerivativeGuardError, PlaneSpec
from politopus.planes_v2 import (
    ParityMismatchError,
    PlaneSpecV2,
    get_plane_spec_v2,
    project_plane_v2,
    validate_conjugate_parity,
)
from politopus.spectral import (
    _daniell_bartlett_smooth,
    _wwz_core_ridge,
    gls_periodogram_batch,
    precompute_gls_basis,
)
from politopus.surrogates import ols_detrend_batch, overdamped_car2_batch
from politopus.wsindy import (
    _propagate_2d_rhs_one_step,
    _propagate_affine_2d_exact,
    _reclassify_1d_2nd_library,
    _reclassify_2d_library,
    _stlsq_1d,
    build_weak_test_matrices,
    compute_bic_shared_neff,
    compute_bretherton_neff_residual,
    compute_causal_velocity_1d,
)

# Precalentamiento obligatorio en hilo principal antes de atender peticiones concurrentes (AGENTS.md §3)
_WARMED_TOPOLOGY_CLS, _WARMED_BRIDGE_INFO = get_topology_diagnostics(mode="auto")

VALID_PAIR_MODES = frozenset(
    {
        "conjugate_2d",
        "ideology_kinematic",
        "ideology_polarization",
        "institutional_polarization",
        "competition_2d",
    }
)


class StudioInputError(ValueError):
    """Error controlado de entrada / guarda científica mapeable a HTTP 400/404."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        error_code: str = "INVALID_REQUEST",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = int(status_code)
        self.error_code = str(error_code)
        self.details = dict(details or {})


def get_bridge_status() -> Dict[str, Any]:
    """Devuelve metadatos del puente `engine_bridge` ya precalentado."""
    return {
        "mode_used": str(_WARMED_BRIDGE_INFO.get("mode_used", "unknown")),
        "source_dir": str(_WARMED_BRIDGE_INFO.get("source_dir", "")),
        "topology_class_loaded": _WARMED_TOPOLOGY_CLS is not None,
    }


def _classify_wsindy_physical_law_regime(selected_library: Any) -> str:
    lib = str(selected_library or "").strip().upper()
    if lib in {"L1_DAMPED_2ND", "L1_LINEAR"}:
        return "HOOKE_DAMPED_OR_COUPLED_2D"
    if lib.startswith("L2_") or lib.startswith("L3_"):
        return "NONLINEAR_DUFFING_OR_HOPF"
    if lib.startswith("L0_"):
        return "OVERDAMPED_MARKOV_DRIFT_L0"
    return "SUBTHRESHOLD_N"


def _classify_regime_class(
    cycle_detected: bool,
    wsindy_physical_regime: str,
    primary_verdict: str,
) -> str:
    if cycle_detected:
        return "CYCLE_DETECTED"
    if wsindy_physical_regime == "HOOKE_DAMPED_OR_COUPLED_2D":
        return "HOOKE_UNCONFIRMED_CYCLE"
    if wsindy_physical_regime == "NONLINEAR_DUFFING_OR_HOPF":
        return "NONLINEAR_UNCONFIRMED_CYCLE"
    if wsindy_physical_regime == "SUBTHRESHOLD_N":
        return "SUBTHRESHOLD_N"
    if primary_verdict == "INCONCLUSO_BAJO_FRONTERA":
        return "INCONCLUSIVE_BELOW_FRONTIER"
    return "OVERDAMPED_OR_RED_NOISE"


def _crop_tensor_nd(
    ts: PoliTensorND,
    t_start: Optional[float],
    t_end: Optional[float],
) -> Tuple[PoliTensorND, bool]:
    t_all = ts.t_years
    n_orig = int(t_all.size)
    lo = float(t_all[0]) if t_start is None else float(t_start)
    hi = float(t_all[-1]) if t_end is None else float(t_end)
    if lo > hi:
        lo, hi = hi, lo

    mask = (t_all >= lo - 1e-4) & (t_all <= hi + 1e-4)
    n_sel = int(np.sum(mask))
    if n_sel < 6:
        raise StudioInputError(
            f"El tramo seleccionado [{lo:.2f}, {hi:.2f}] contiene solo N={n_sel} observaciones "
            "(se exigen al menos N >= 6 para ejecutar PoliTopus). Amplía la ventana temporal.",
            status_code=400,
            error_code="INSUFFICIENT_WINDOW_N",
            details={"n_obs": n_sel, "t_start": lo, "t_end": hi},
        )

    is_cropped = bool(
        n_sel < n_orig
        or (t_start is not None and float(t_start) > float(t_all[0]) + 1e-4)
        or (t_end is not None and float(t_end) < float(t_all[-1]) - 1e-4)
    )
    if not is_cropped and n_sel == n_orig:
        return ts, False

    cropped = PoliTensorND(
        tensor_id=ts.tensor_id,
        relpath=ts.relpath,
        country_iso3=ts.country_iso3,
        family=ts.family,
        clock_type=ts.clock_type,
        causal_class=ts.causal_class,
        se_semantics=ts.se_semantics,
        split_visibility=ts.split_visibility,
        gate2_bucket=ts.gate2_bucket,
        channel_names=ts.channel_names,
        channel_causal_classes=ts.channel_causal_classes,
        channel_se_semantics=ts.channel_se_semantics,
        deterministic_counter=ts.deterministic_counter,
        wsindy_derivative_allowed=ts.wsindy_derivative_allowed,
        t_years=np.ascontiguousarray(ts.t_years[mask], dtype=np.float64),
        year_ref=np.ascontiguousarray(ts.year_ref[mask], dtype=np.int32),
        X=np.ascontiguousarray(ts.X[mask], dtype=np.float64),
        X_raw=np.ascontiguousarray(ts.X_raw[mask], dtype=np.float64),
        se=np.ascontiguousarray(ts.se[mask], dtype=np.float64),
        exog_shock_flag=np.ascontiguousarray(ts.exog_shock_flag[mask], dtype=np.uint8),
        meta=dict(ts.meta),
    )
    return cropped, True


def _project_tensor_for_studio(
    ts: PoliTensorND,
    *,
    canonical_mode: bool,
    custom_channels: Optional[Sequence[str]],
    pair_mode_override: Optional[str],
    is_oracle: bool,
    oracle_pair_mode: str,
) -> Tuple[PoliSeries, List[str]]:
    """Proyecta el plano 2D respetando DerivativeGuardError (§8.1) y ParityMismatchError (R-G2-V2-5)."""
    modified: List[str] = []

    if is_oracle:
        eff_pm = oracle_pair_mode
        if not canonical_mode and pair_mode_override:
            pm_clean = str(pair_mode_override).strip()
            if pm_clean not in VALID_PAIR_MODES:
                raise StudioInputError(
                    f"pair_mode inválido '{pm_clean}'. Válidos: {sorted(VALID_PAIR_MODES)}.",
                    error_code="INVALID_PAIR_MODE",
                )
            if pm_clean != eff_pm:
                eff_pm = pm_clean
                modified.append(f"pair_mode={pm_clean}")

        ch_names = (ts.channel_names[0], ts.channel_names[1])
        X_2d = np.ascontiguousarray(ts.X[:, :2], dtype=np.float64)
        Xr_2d = np.ascontiguousarray(ts.X_raw[:, :2], dtype=np.float64)
        se_2d = np.ascontiguousarray(ts.se[:, :2], dtype=np.float64)
        if not canonical_mode and custom_channels and len(custom_channels) == 2:
            c0, c1 = str(custom_channels[0]), str(custom_channels[1])
            ch_map = {n: i for i, n in enumerate(ts.channel_names)}
            if c0 not in ch_map or c1 not in ch_map:
                raise StudioInputError(
                    f"Canales personalizados {list(custom_channels)} no existen en {list(ts.channel_names)}.",
                    error_code="INVALID_CUSTOM_CHANNELS",
                )
            i0, i1 = ch_map[c0], ch_map[c1]
            X_2d = np.ascontiguousarray(np.column_stack((ts.X[:, i0], ts.X[:, i1])), dtype=np.float64)
            Xr_2d = np.ascontiguousarray(
                np.column_stack((ts.X_raw[:, i0], ts.X_raw[:, i1])), dtype=np.float64
            )
            se_2d = np.ascontiguousarray(
                np.column_stack((ts.se[:, i0], ts.se[:, i1])), dtype=np.float64
            )
            if (c0, c1) != ch_names:
                ch_names = (c0, c1)
                modified.append(f"custom_channels={c0},{c1}")

        meta_out = dict(ts.meta)
        meta_out["projected_plane_id"] = f"oracle_{ts.family.lower()}_2d"
        meta_out["derivative_guard_passed"] = True
        return (
            PoliSeries(
                tensor_id=ts.tensor_id,
                relpath=ts.relpath,
                country_iso3=ts.country_iso3,
                family=ts.family,
                clock_type=ts.clock_type,
                causal_class="A",
                se_semantics=ts.se_semantics,
                pair_mode=eff_pm,
                channel_names=ch_names,
                t_years=ts.t_years,
                year_ref=ts.year_ref,
                X=X_2d,
                X_raw=Xr_2d,
                se=se_2d,
                exog_shock_flag=ts.exog_shock_flag,
                meta=meta_out,
                derivative_guard_passed=True,
                plane_id=str(meta_out["projected_plane_id"]),
            ),
            modified,
        )

    # Tensor canónico real: siempre validar vía `get_plane_spec_v2` / `project_plane_v2`
    try:
        base_spec: PlaneSpecV2 | PlaneSpec = get_plane_spec_v2(ts.family)
    except KeyError as exc:
        raise StudioInputError(
            f"Familia '{ts.family}' no tiene plano canónico registrado en PLANE_REGISTRY_V20/V12.",
            error_code="UNKNOWN_FAMILY_PLANE",
        ) from exc

    use_custom = (not canonical_mode) and bool(custom_channels) and len(custom_channels) == 2
    eff_pair_mode = base_spec.pair_mode
    if not canonical_mode and pair_mode_override:
        pm_clean = str(pair_mode_override).strip()
        if pm_clean not in VALID_PAIR_MODES:
            raise StudioInputError(
                f"pair_mode inválido '{pm_clean}'. Válidos: {sorted(VALID_PAIR_MODES)}.",
                error_code="INVALID_PAIR_MODE",
            )
        if pm_clean != eff_pair_mode:
            eff_pair_mode = pm_clean
            modified.append(f"pair_mode={pm_clean}")

    if not use_custom:
        try:
            ps_base = project_plane_v2(ts, base_spec)
        except DerivativeGuardError as exc:
            raise StudioInputError(
                f"Bloqueo científico §8.1 (DerivativeGuardError): {exc}",
                status_code=400,
                error_code="DERIVATIVE_GUARD_BLOCKED",
            ) from exc
        except ParityMismatchError as exc:
            raise StudioInputError(
                f"Bloqueo científico R-G2-V2-5 (ParityMismatchError): {exc}",
                status_code=400,
                error_code="PARITY_MISMATCH_BLOCKED",
            ) from exc

        if eff_pair_mode != ps_base.pair_mode:
            # Verificar paridad si se intenta forzar conjugate_2d sobre paridad incompatible
            meta_pars = ps_base.meta.get("projected_channel_parities")
            if isinstance(meta_pars, (list, tuple)) and len(meta_pars) == 2:
                try:
                    validate_conjugate_parity(
                        meta_pars, pair_mode=eff_pair_mode, plane_id=ps_base.plane_id
                    )
                except ParityMismatchError as exc:
                    raise StudioInputError(
                        f"Bloqueo de paridad partidista R-G2-V2-5 al forzar pair_mode='{eff_pair_mode}': {exc}",
                        status_code=400,
                        error_code="PARITY_MISMATCH_BLOCKED",
                    ) from exc

            ps_base = PoliSeries(
                tensor_id=ps_base.tensor_id,
                relpath=ps_base.relpath,
                country_iso3=ps_base.country_iso3,
                family=ps_base.family,
                clock_type=ps_base.clock_type,
                causal_class=ps_base.causal_class,
                se_semantics=ps_base.se_semantics,
                pair_mode=eff_pair_mode,
                channel_names=ps_base.channel_names,
                t_years=ps_base.t_years,
                year_ref=ps_base.year_ref,
                X=ps_base.X,
                X_raw=ps_base.X_raw,
                se=ps_base.se,
                exog_shock_flag=ps_base.exog_shock_flag,
                meta=dict(ps_base.meta),
                derivative_guard_passed=ps_base.derivative_guard_passed,
                plane_id=f"{ps_base.plane_id}__pm_{eff_pair_mode}",
            )
        return ps_base, modified

    # Modo ajuste con canales personalizados `(c0, c1)`
    c0, c1 = str(custom_channels[0]), str(custom_channels[1])
    ch_map = {n: i for i, n in enumerate(ts.channel_names)}
    if c0 not in ch_map or c1 not in ch_map:
        raise StudioInputError(
            f"Canales personalizados '{c0}', '{c1}' no encontrados en '{ts.tensor_id}' "
            f"(disponibles: {list(ts.channel_names)}).",
            status_code=400,
            error_code="INVALID_CUSTOM_CHANNELS",
        )
    i0, i1 = ch_map[c0], ch_map[c1]

    # Respetar guarda §8.1 sobre canales en diente de sierra
    for cname, idx in ((c0, i0), (c1, i1)):
        if bool(ts.deterministic_counter[idx]) or not bool(ts.wsindy_derivative_allowed[idx]):
            raise StudioInputError(
                f"Bloqueo §8.1 (DerivativeGuardError): el canal '{cname}' es un contador "
                "determinista en diente de sierra (wsindy_derivative_allowed=False) y tiene "
                "prohibida la derivación numérica y WSINDy. Elige otro canal derivable.",
                status_code=400,
                error_code="DERIVATIVE_GUARD_BLOCKED",
                details={"blocked_channel": cname},
            )

    # Respetar guarda R-G2-V2-5 de paridad partidista si existe metadata `channel_parities`
    meta_parities = ts.meta.get("channel_parities")
    if isinstance(meta_parities, (list, tuple)) and max(i0, i1) < len(meta_parities):
        par_pair = (
            str(meta_parities[i0]).strip().upper(),
            str(meta_parities[i1]).strip().upper(),
        )
    else:
        par_pair = ("ODD", "ODD") if eff_pair_mode == "conjugate_2d" else ("UNSIGNED_INDEX", "UNSIGNED_INDEX")

    try:
        custom_spec = PlaneSpecV2(
            family=ts.family,
            plane_id=f"custom_studio_{c0}_vs_{c1}",
            channels=(c0, c1),
            derived=None,
            derived_names=None,
            channel_parities=par_pair,
            coupling_class="STUDIO_CUSTOM_DIAGNOSTIC",
            smoothing_causality=str(ts.meta.get("smoothing_causality", "CUSTOM")),
            pair_mode=eff_pair_mode,
            hypotheses=("STUDIO_DIAGNOSTIC",),
        )
        ps_custom = project_plane_v2(ts, custom_spec)
    except ParityMismatchError as exc:
        raise StudioInputError(
            f"Bloqueo R-G2-V2-5 (ParityMismatchError): los canales '{c0}' ({par_pair[0]}) y "
            f"'{c1}' ({par_pair[1]}) tienen paridad incompatible para pair_mode='{eff_pair_mode}'. "
            "En modo conjugate_2d ambos ejes deben ser ODD; cambia pair_mode o selecciona otro eje.",
            status_code=400,
            error_code="PARITY_MISMATCH_BLOCKED",
            details={"channels": [c0, c1], "parities": list(par_pair), "pair_mode": eff_pair_mode},
        ) from exc
    except DerivativeGuardError as exc:
        raise StudioInputError(
            f"Bloqueo §8.1 (DerivativeGuardError): {exc}",
            status_code=400,
            error_code="DERIVATIVE_GUARD_BLOCKED",
        ) from exc

    base_ch = base_spec.channels if base_spec.channels is not None else base_spec.derived_names
    if base_ch != (c0, c1):
        modified.append(f"custom_channels={c0},{c1}")
    return ps_custom, modified


def _build_effective_config(
    canonical_mode: bool,
    surrogate_speed: str,
    overrides: Mapping[str, Any],
) -> Tuple[Gate2Config, str, bool, bool, bool, List[str]]:
    """Construye `Gate2Config` canónico o ajustado y registra exactamente qué perillas cambiaron."""
    base = Gate2Config()
    updates: Dict[str, Any] = {}
    modified: List[str] = []

    speed = str(surrogate_speed or "canonical").strip().lower()
    if speed not in {"canonical", "fast"}:
        speed = "canonical"
    if speed == "fast":
        updates["gls_n_surrogates"] = 49
        updates["chirality_n_surrogates"] = 49
        updates["extremes_n_surrogates"] = 49
        updates["esindy_n_bags"] = 40
        updates["wwz_drift_n_surrogates"] = 49
        modified.append("surrogate_speed=fast")

    compute_wwz = bool(overrides.get("compute_wwz", True))
    run_exp_ext = bool(overrides.get("run_exploratory_extremes", True))
    use_raw = False
    noise_regime = "GSJS"

    if not canonical_mode:
        if "use_raw_instead_of_unbounded" in overrides:
            use_raw = bool(overrides["use_raw_instead_of_unbounded"])
            if use_raw:
                modified.append("use_raw_instead_of_unbounded=True")

        if overrides.get("noise_regime") is not None:
            nr_raw = str(overrides["noise_regime"]).strip().upper()
            nr_map = {
                "GSJS": "GSJS",
                "GSJS_OPT": "GSJS",
                "MEAN_SE2": "MEAN_SE2",
                "MEAN_SE2_PES": "MEAN_SE2",
                "MEAN_SE2_IRT_STRESS": "MEAN_SE2_IRT_STRESS",
                "CLEAN": "CLEAN",
            }
            if nr_raw not in nr_map:
                raise StudioInputError(
                    f"noise_regime inválido '{nr_raw}'. Use GSJS o MEAN_SE2.",
                    error_code="INVALID_NOISE_REGIME",
                )
            noise_regime = nr_map[nr_raw]
            if noise_regime != "GSJS":
                modified.append(f"noise_regime={noise_regime}")

        float_knobs = (
            ("spline_lambda_scale", 0.05, 20.0),
            ("wsindy_support_frac", 0.06, 0.45),
            ("gls_min_cycles_in_span", 1.0, 4.0),
            ("gls_nyquist_factor", 0.25, 1.0),
        )
        for k, lo, hi in float_knobs:
            if overrides.get(k) is not None:
                fv = float(overrides[k])
                if not math.isfinite(fv) or fv < lo or fv > hi:
                    raise StudioInputError(
                        f"Parámetro '{k}={fv}' fuera de rango seguro [{lo}, {hi}].",
                        error_code="INVALID_PARAMETER",
                    )
                if abs(fv - float(getattr(base, k))) > 1e-9:
                    updates[k] = fv
                    modified.append(f"{k}={fv:g}")

        int_knobs = (
            ("wsindy_min_nobs", 12, 120),
            ("wsindy_n_test_funcs", 8, 80),
        )
        for k, lo, hi in int_knobs:
            if overrides.get(k) is not None:
                iv = int(overrides[k])
                if iv < lo or iv > hi:
                    raise StudioInputError(
                        f"Parámetro '{k}={iv}' fuera de rango seguro [{lo}, {hi}].",
                        error_code="INVALID_PARAMETER",
                    )
                if iv != int(getattr(base, k)):
                    updates[k] = iv
                    modified.append(f"{k}={iv}")

        if overrides.get("wsindy_stlsq_thresholds") is not None:
            raw_th = overrides["wsindy_stlsq_thresholds"]
            if not isinstance(raw_th, (list, tuple)) or not raw_th:
                raise StudioInputError(
                    "wsindy_stlsq_thresholds debe ser una lista no vacía de números positivos.",
                    error_code="INVALID_PARAMETER",
                )
            th_tuple = tuple(sorted({round(float(v), 5) for v in raw_th if float(v) > 0.0}))
            if not th_tuple:
                raise StudioInputError(
                    "wsindy_stlsq_thresholds debe contener al menos un umbral > 0.",
                    error_code="INVALID_PARAMETER",
                )
            if th_tuple != tuple(base.wsindy_stlsq_thresholds):
                updates["wsindy_stlsq_thresholds"] = th_tuple
                modified.append(f"wsindy_stlsq_thresholds={list(th_tuple)}")

    cfg = dc_replace(base, **updates) if updates else base
    return cfg, noise_regime, use_raw, compute_wwz, run_exp_ext, modified


def _extract_full_gls_curves(
    t: np.ndarray,
    X_use: np.ndarray,
    weights: np.ndarray,
    *,
    is_conj: bool,
    cfg: Gate2Config,
    rng_clone: np.random.Generator,
) -> Dict[str, Any]:
    """Replica exactamente la primera etapa de `analyze_single_spell` para extraer curvas GLS completas."""
    x0_det = ols_detrend_batch(t, X_use[:, 0])
    basis0 = precompute_gls_basis(
        t,
        weights[:, 0],
        min_cycles_in_span=cfg.gls_min_cycles_in_span,
        nyquist_factor=cfg.gls_nyquist_factor,
        oversample=cfg.gls_oversample,
    )
    p0_obs = gls_periodogram_batch(basis0, x0_det)
    z0_obs = -np.log(np.maximum(1.0 - p0_obs, 1e-9))

    b_cnt = int(cfg.gls_n_surrogates)
    Y0_surr, _ = overdamped_car2_batch(t, x0_det, b_cnt, rng_clone)
    P0_surr = gls_periodogram_batch(basis0, ols_detrend_batch(t, Y0_surr))
    Z0_surr = -np.log(np.maximum(1.0 - P0_surr, 1e-9))

    if is_conj:
        x1_det = ols_detrend_batch(t, X_use[:, 1])
        basis1 = precompute_gls_basis(t, weights[:, 1], freqs=basis0.freqs)
        p1_obs = gls_periodogram_batch(basis1, x1_det)
        z1_obs = -np.log(np.maximum(1.0 - p1_obs, 1e-9))

        s0_std = max(float(np.std(x0_det)), 1e-12)
        s1_std = max(float(np.std(x1_det)), 1e-12)
        rho_01 = float(np.clip(np.corrcoef(x0_det / s0_std, x1_det / s1_std)[0, 1], -0.95, 0.95))
        Y1_indep, _ = overdamped_car2_batch(t, x1_det, b_cnt, rng_clone)
        y0_n = Y0_surr / np.maximum(np.std(Y0_surr, axis=0, keepdims=True), 1e-12)
        y1_n = Y1_indep / np.maximum(np.std(Y1_indep, axis=0, keepdims=True), 1e-12)
        Y1_corr = s1_std * (rho_01 * y0_n + math.sqrt(max(1.0 - rho_01 * rho_01, 0.0)) * y1_n)

        P1_surr = gls_periodogram_batch(basis1, ols_detrend_batch(t, Y1_corr))
        Z1_surr = -np.log(np.maximum(1.0 - P1_surr, 1e-9))

        z_obs_sm = _daniell_bartlett_smooth(0.5 * (z0_obs + z1_obs), cfg.gls_daniell_half_bins)
        Z_surr_sm = _daniell_bartlett_smooth(0.5 * (Z0_surr + Z1_surr), cfg.gls_daniell_half_bins)
        p_obs_ref = 0.5 * (p0_obs + p1_obs)
    else:
        z_obs_sm = _daniell_bartlett_smooth(z0_obs, cfg.gls_daniell_half_bins)
        Z_surr_sm = _daniell_bartlett_smooth(Z0_surr, cfg.gls_daniell_half_bins)
        p_obs_ref = p0_obs

    fl = max(float(cfg.gls_bg_floor), 1e-4)
    sum_surr = np.sum(Z_surr_sm, axis=1)
    z_null_mean = sum_surr / float(b_cnt)
    z_null_q95 = np.quantile(Z_surr_sm, 0.95, axis=1)
    bg_obs = z_null_mean + fl
    ratio_obs = z_obs_sm / bg_obs
    best_idx = int(np.argmax(ratio_obs))
    max_ratio_obs = float(ratio_obs[best_idx])

    if b_cnt > 1:
        bg_loo = (sum_surr[:, None] - Z_surr_sm) / float(b_cnt - 1) + fl
    else:
        bg_loo = bg_obs[:, None]
    max_ratios_surr = np.max(Z_surr_sm / bg_loo, axis=0)
    p_val = float((1 + int(np.sum(max_ratios_surr >= max_ratio_obs))) / float(b_cnt + 1))
    peak_freq = float(basis0.freqs[best_idx])

    return {
        "freqs_cpy": _array_to_strict_list(basis0.freqs, 6),
        "periods_yr": _array_to_strict_list(1.0 / np.maximum(basis0.freqs, 1e-12), 4),
        "power_obs": _array_to_strict_list(p_obs_ref, 5),
        "z_obs_smooth": _array_to_strict_list(z_obs_sm, 5),
        "z_null_mean": _array_to_strict_list(z_null_mean, 5),
        "z_null_q95": _array_to_strict_list(z_null_q95, 5),
        "ratio_obs": _array_to_strict_list(ratio_obs, 5),
        "peak_freq_cpy": round(peak_freq, 6),
        "peak_period_yr": round(1.0 / peak_freq, 4),
        "p_value": round(p_val, 6),
    }


def _extract_full_wwz_spectrogram(
    t: np.ndarray,
    x0: np.ndarray,
    w0: np.ndarray,
    *,
    cfg: Gate2Config,
    compute_wwz: bool,
) -> Dict[str, Any]:
    """Extrae la matriz WWZ 2D `(len(periods_yr), len(tau_years))` y cresta dominante."""
    if not compute_wwz or t.size < 8:
        return {
            "available": False,
            "tau_years": [],
            "periods_yr": [],
            "z_matrix": [],
            "ridge_period_yr": [],
            "wwz_max": 0.0,
            "coi_valid_fraction": 0.0,
        }

    x = ols_detrend_batch(t, x0)
    w_obs = np.where(np.isfinite(w0) & (w0 > 1e-12), w0, 1.0)
    span = max(float(t[-1] - t[0]), 1e-6)
    med_dt = max(float(np.median(np.diff(t))), 0.2)
    f_min = 2.0 / span
    f_max = 0.55 / (2.0 * med_dt)
    if f_max <= f_min * 1.20:
        f_max = 1.0 / (2.0 * med_dt)
    if f_max <= f_min * 1.15:
        f_max = f_min * 2.0
    freqs = np.linspace(f_min, f_max, int(cfg.wwz_n_freqs), dtype=np.float64)

    wwz_map, _, _, ridge_T = _wwz_core_ridge(t, x, w_obs, t, freqs, float(cfg.wwz_decay_c))
    # Ordenar períodos de menor a mayor (invertir eje de frecuencias) y transponer a (F, M_tau) para Plotly
    periods_asc = (1.0 / np.maximum(freqs, 1e-12))[::-1]
    z_mat = wwz_map[:, ::-1].T  # shape (F, N)
    valid_r = np.isfinite(ridge_T)

    return {
        "available": True,
        "tau_years": _array_to_strict_list(t, 4),
        "periods_yr": _array_to_strict_list(periods_asc, 4),
        "z_matrix": [[round(float(v), 4) if math.isfinite(v) else None for v in row] for row in z_mat.tolist()],
        "ridge_period_yr": _array_to_strict_list(ridge_T, 4),
        "wwz_max": round(float(np.max(wwz_map)) if wwz_map.size else 0.0, 4),
        "coi_valid_fraction": round(float(np.mean(valid_r)), 4),
    }


def _sample_fitzgibbon_conic_curve(
    xn: np.ndarray,
    yn: np.ndarray,
    *,
    conic_type: str,
    sampson_residual: float,
) -> Dict[str, Any]:
    """Muestrea el contorno de la cónica directa de Fitzgibbon (con fallback a elipse de covarianza)."""
    n = int(xn.size)
    n_pts = 161
    theta = np.linspace(0.0, 2.0 * math.pi, n_pts, dtype=np.float64)

    if n >= 8 and np.all(np.isfinite(xn)) and np.all(np.isfinite(yn)):
        max_r = max(1.0, float(np.max(np.hypot(xn, yn))))
        D = np.column_stack((xn * xn, xn * yn, yn * yn, xn, yn, np.ones(n, dtype=np.float64)))
        D1, D2 = D[:, :3], D[:, 3:]
        S1 = D1.T @ D1
        S2 = D1.T @ D2
        S3 = D2.T @ D2 + np.eye(3, dtype=np.float64) * 1e-9
        C1 = np.array([[0.0, 0.0, 2.0], [0.0, -1.0, 0.0], [2.0, 0.0, 0.0]], dtype=np.float64)

        try:
            T_mat = -np.linalg.solve(S3, S2.T)
            M_pre = np.linalg.solve(C1, S1 + S2 @ T_mat)
            eigvals, eigvecs = np.linalg.eig(M_pre)
            eigvecs = np.real(eigvecs)
            cond = 4.0 * eigvecs[0, :] * eigvecs[2, :] - eigvecs[1, :] ** 2
            pos_idx = np.where(cond > 1e-12)[0]
            if len(pos_idx) > 0:
                best_i = pos_idx[int(np.argmin(np.abs(eigvals[pos_idx])))]
                a1 = eigvecs[:, best_i] / math.sqrt(float(cond[best_i]))
                p_ell = np.concatenate([a1, T_mat @ a1])
                a, b, c, d, e, f = [float(v) for v in p_ell]
                if a < 0.0:
                    a, b, c, d, e, f = -a, -b, -c, -d, -e, -f
                Q = np.array([[a, 0.5 * b], [0.5 * b, c]], dtype=np.float64)
                lin = np.array([d, e], dtype=np.float64)
                center = -0.5 * np.linalg.solve(Q, lin)
                rhs = float(center @ (Q @ center) - f)
                if rhs > 1e-12:
                    evals, evecs = np.linalg.eigh(Q)
                    if evals[0] > 1e-12 and evals[1] > 1e-12:
                        rx = math.sqrt(rhs / float(evals[0]))
                        ry = math.sqrt(rhs / float(evals[1]))
                        if (
                            math.isfinite(rx)
                            and math.isfinite(ry)
                            and 0.05 <= min(rx, ry)
                            and max(rx, ry) <= 4.5 * max_r
                            and math.hypot(float(center[0]), float(center[1])) <= 3.5 * max_r
                        ):
                            pts = center[:, None] + evecs @ np.vstack(
                                (rx * np.cos(theta), ry * np.sin(theta))
                            )
                            return {
                                "x": _array_to_strict_list(pts[0], 4),
                                "y": _array_to_strict_list(pts[1], 4),
                                "conic_type": str(conic_type),
                                "sampson_residual": round(float(sampson_residual), 5),
                            }
        except Exception:
            pass

    # Fallback limpio: elipse de covarianza 1.5 sigma sobre (xn, yn)
    if n >= 3 and np.all(np.isfinite(xn)) and np.all(np.isfinite(yn)):
        cov = np.cov(np.vstack((xn, yn))) + 1e-6 * np.eye(2, dtype=np.float64)
        evals, evecs = np.linalg.eigh(cov)
        evals = np.maximum(evals, 1e-6)
        cx, cy = float(np.mean(xn)), float(np.mean(yn))
        rx = 1.5 * math.sqrt(float(evals[0]))
        ry = 1.5 * math.sqrt(float(evals[1]))
        pts = np.array([[cx], [cy]]) + evecs @ np.vstack((rx * np.cos(theta), ry * np.sin(theta)))
        return {
            "x": _array_to_strict_list(pts[0], 4),
            "y": _array_to_strict_list(pts[1], 4),
            "conic_type": str(conic_type),
            "sampson_residual": round(float(sampson_residual), 5),
        }

    return {
        "x": [],
        "y": [],
        "conic_type": str(conic_type),
        "sampson_residual": round(float(sampson_residual), 5),
    }


def _build_phase_portrait_payload(
    t: np.ndarray,
    X_use: np.ndarray,
    X_det: np.ndarray,
    weights: np.ndarray,
    *,
    pair_mode: str,
    axis_labels: Tuple[str, str],
    cfg: Gate2Config,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Extrae trayectoria de fase normalizada, cónica Fitzgibbon, Jacobiano y campo vectorial 13x13."""
    planes = build_natural_conjugate_plane(
        t,
        X_use,
        pair_mode=pair_mode,
        weights=weights,
        lambda_scale=cfg.spline_lambda_scale,
        spline_n_grid=cfg.spline_lambda_grid_size,
        spline_log10_min=cfg.spline_lambda_log10_min,
        spline_log10_max=cfg.spline_lambda_log10_max,
    )
    conj_plane = planes["conj_plane"]
    conj_vel = planes["conj_vel"]
    obs_plane = planes["obs_plane"]
    obs_vel = planes["obs_vel"]

    conj_diag = evaluate_2d_topology_via_bridge(conj_plane, conj_vel, mode="auto")
    jac_info = conj_diag.get("jacobian") or {}
    J_mat = np.asarray(jac_info.get("J_raw", [[0.0, 0.0], [0.0, 0.0]]), dtype=np.float64)
    if J_mat.shape != (2, 2) or not np.all(np.isfinite(J_mat)):
        J_mat = np.zeros((2, 2), dtype=np.float64)

    mu_u = float(np.mean(conj_plane[:, 0]))
    mu_v = float(np.mean(conj_plane[:, 1]))
    su = max(float(np.std(conj_plane[:, 0])), 1e-12)
    sv = max(float(np.std(conj_plane[:, 1])), 1e-12)

    u_smooth_norm = (conj_plane[:, 0] - mu_u) / su
    v_smooth_norm = (conj_plane[:, 1] - mu_v) / sv
    du_dt = conj_vel[:, 0] / su
    dv_dt = conj_vel[:, 1] / sv

    if str(pair_mode) == "conjugate_2d":
        u_raw_norm = (X_det[:, 0] - mu_u) / su
        v_raw_norm = (X_det[:, 1] - mu_v) / sv
        u_label = f"{axis_labels[0]} (detrend + spline)"
        v_label = f"{axis_labels[1]} (detrend + spline)"
    else:
        s_i = max(float(np.std(obs_plane[:, 0])), 1e-12)
        s_vi = max(float(np.std(obs_vel[:, 0])), 1e-12)
        u_raw_norm = (X_det[:, 0] - float(np.mean(obs_plane[:, 0]))) / s_i
        v_raw_causal = compute_causal_velocity_1d(t, X_det[:, 0])
        v_raw_norm = np.clip(-v_raw_causal / s_vi, -6.0, 6.0)
        u_label = f"{axis_labels[0]} (Ĩ normalizado)"
        v_label = f"-d({axis_labels[0]})/dt (cinemático)"

    conic_curve = _sample_fitzgibbon_conic_curve(
        u_smooth_norm,
        v_smooth_norm,
        conic_type=str(conj_diag.get("conic_type", "DEGENERADO")),
        sampson_residual=float(conj_diag.get("sampson_residual", 1.0)),
    )

    # Autovalores exactos del Jacobiano 2x2
    tr = float(J_mat[0, 0] + J_mat[1, 1])
    det = float(J_mat[0, 0] * J_mat[1, 1] - J_mat[0, 1] * J_mat[1, 0])
    disc = tr * tr - 4.0 * det
    if disc < -1e-12:
        re_p = 0.5 * tr
        im_p = 0.5 * math.sqrt(-disc)
        eigs_list = [
            {"re": round(re_p, 5), "im": round(im_p, 5)},
            {"re": round(re_p, 5), "im": round(-im_p, 5)},
        ]
    else:
        root = math.sqrt(max(0.0, disc))
        eigs_list = [
            {"re": round(0.5 * (tr + root), 5), "im": 0.0},
            {"re": round(0.5 * (tr - root), 5), "im": 0.0},
        ]

    # Campo vectorial 13x13 del operador lineal dZ/dt = J Z
    lim_x = min(4.5, max(2.2, 1.15 * float(np.max(np.abs(u_smooth_norm)))))
    lim_y = min(4.5, max(2.2, 1.15 * float(np.max(np.abs(v_smooth_norm)))))
    gx_1d = np.linspace(-lim_x, lim_x, 13, dtype=np.float64)
    gy_1d = np.linspace(-lim_y, lim_y, 13, dtype=np.float64)
    GX, GY = np.meshgrid(gx_1d, gy_1d)
    gx_f = GX.ravel()
    gy_f = GY.ravel()
    vx_f = J_mat[0, 0] * gx_f + J_mat[0, 1] * gy_f
    vy_f = J_mat[1, 0] * gx_f + J_mat[1, 1] * gy_f
    spd_f = np.hypot(vx_f, vy_f)

    phase_payload = {
        "plane_kind": str(planes["plane_kind"]),
        "u_label": u_label,
        "v_label": v_label,
        "t_years": _array_to_strict_list(t, 4),
        "u_raw_norm": _array_to_strict_list(u_raw_norm, 5),
        "v_raw_norm": _array_to_strict_list(v_raw_norm, 5),
        "u_smooth_norm": _array_to_strict_list(u_smooth_norm, 5),
        "v_smooth_norm": _array_to_strict_list(v_smooth_norm, 5),
        "du_dt": _array_to_strict_list(du_dt, 5),
        "dv_dt": _array_to_strict_list(dv_dt, 5),
        "conic_curve": conic_curve,
        "jacobian_2x2": [
            [round(float(J_mat[0, 0]), 5), round(float(J_mat[0, 1]), 5)],
            [round(float(J_mat[1, 0]), 5), round(float(J_mat[1, 1]), 5)],
        ],
        "jacobian_eigenvalues": eigs_list,
        "vector_field": {
            "grid_x": _array_to_strict_list(gx_f, 4),
            "grid_y": _array_to_strict_list(gy_f, 4),
            "vx": _array_to_strict_list(vx_f, 5),
            "vy": _array_to_strict_list(vy_f, 5),
            "speed": _array_to_strict_list(spd_f, 5),
        },
    }
    overlay_smooth = {
        "x0_smooth": _array_to_strict_list(obs_plane[:, 0], 6),
        "x1_smooth": _array_to_strict_list(obs_plane[:, 1], 6),
        "dx0_dt": _array_to_strict_list(obs_vel[:, 0], 6),
        "dx1_dt": _array_to_strict_list(obs_vel[:, 1], 6),
    }
    return phase_payload, overlay_smooth


def _fmt_coef(val: float) -> str:
    av = abs(val)
    if av < 1e-3:
        return f"{av:.5f}"
    if av < 10.0:
        return f"{av:.4f}"
    return f"{av:.3f}"


def _format_linear_comb(
    coeffs: Sequence[float],
    latex_terms: Sequence[str],
    plain_terms: Sequence[str],
    *,
    zero_tol: float = 1e-10,
) -> Tuple[str, str]:
    lat_parts: List[str] = []
    pln_parts: List[str] = []
    for c_raw, lt, pt in zip(coeffs, latex_terms, plain_terms):
        c = float(c_raw)
        if not math.isfinite(c) or abs(c) <= zero_tol:
            continue
        mag = _fmt_coef(c)
        sign_first = "-" if c < 0.0 else ""
        sign_next = " - " if c < 0.0 else " + "
        lt_str = f"{mag} {lt}".strip() if lt else mag
        pt_str = f"{mag}*{pt}" if (pt and pt != "1") else mag
        if not lat_parts:
            lat_parts.append(f"{sign_first}{lt_str}")
            pln_parts.append(f"{sign_first}{pt_str}")
        else:
            lat_parts.append(f"{sign_next}{lt_str}")
            pln_parts.append(f"{sign_next}{pt_str}")
    if not lat_parts:
        return "0", "0"
    return "".join(lat_parts), "".join(pln_parts)


def _format_2d_odes(Xi_8x2: np.ndarray) -> Tuple[List[str], List[str], Dict[str, Dict[str, float]]]:
    term_names = ["1", "X", "Y", "X^2", "X*Y", "Y^2", "X*r^2", "Y*r^2"]
    latex_terms = ["", "X", "Y", "X^2", "XY", "Y^2", "X r^2", "Y r^2"]
    plain_terms = ["1", "X", "Y", "X^2", "X*Y", "Y^2", "X*(X^2+Y^2)", "Y*(X^2+Y^2)"]

    rhs0_lat, rhs0_pln = _format_linear_comb(Xi_8x2[:, 0], latex_terms, plain_terms)
    rhs1_lat, rhs1_pln = _format_linear_comb(Xi_8x2[:, 1], latex_terms, plain_terms)

    latex_eqs = [f"\\frac{{dX}}{{dt}} = {rhs0_lat}", f"\\frac{{dY}}{{dt}} = {rhs1_lat}"]
    plain_eqs = [f"dX/dt = {rhs0_pln}", f"dY/dt = {rhs1_pln}"]
    coef_dict = {
        "eq0": {
            term_names[i]: round(float(Xi_8x2[i, 0]), 5)
            for i in range(8)
            if abs(float(Xi_8x2[i, 0])) > 1e-10
        },
        "eq1": {
            term_names[i]: round(float(Xi_8x2[i, 1]), 5)
            for i in range(8)
            if abs(float(Xi_8x2[i, 1])) > 1e-10
        },
    }
    return latex_eqs, plain_eqs, coef_dict


def _format_1d_ou_ode(c2: np.ndarray) -> Tuple[List[str], List[str], Dict[str, Dict[str, float]]]:
    rhs_lat, rhs_pln = _format_linear_comb(c2, ["", "I"], ["1", "I"])
    coef_dict = {
        "eq0": {
            name: round(float(c2[i]), 5)
            for i, name in enumerate(("1", "I"))
            if abs(float(c2[i])) > 1e-10
        }
    }
    return [f"\\frac{{dI}}{{dt}} = {rhs_lat}"], [f"dI/dt = {rhs_pln}"], coef_dict


def _format_1d_2nd_ode(c6: np.ndarray) -> Tuple[List[str], List[str], Dict[str, Dict[str, float]]]:
    term_names = ["1", "I", "dI/dt", "I^2", "I^3", "I^2*dI/dt"]
    latex_terms = ["", "I", "\\frac{dI}{dt}", "I^2", "I^3", "I^2 \\frac{dI}{dt}"]
    plain_terms = ["1", "I", "(dI/dt)", "I^2", "I^3", "I^2*(dI/dt)"]
    rhs_lat, rhs_pln = _format_linear_comb(c6, latex_terms, plain_terms)
    coef_dict = {
        "eq0": {
            term_names[i]: round(float(c6[i]), 5)
            for i in range(6)
            if abs(float(c6[i])) > 1e-10
        }
    }
    return [f"\\frac{{d^2 I}}{{dt^2}} = {rhs_lat}"], [f"d2I/dt2 = {rhs_pln}"], coef_dict


def _select_display_candidates(
    all_records: Sequence[Dict[str, Any]],
    best_idx: int,
    lib_rank: Mapping[str, int],
) -> List[Dict[str, Any]]:
    """Selecciona el ganador + mejor representante de cada biblioteca (L0..L3) + top BIC."""
    chosen_indices: List[int] = [best_idx]
    seen_keys: set[Tuple[str, int, float, Tuple[str, ...]]] = set()

    def _rec_key(rec: Mapping[str, Any]) -> Tuple[str, int, float, Tuple[str, ...]]:
        return (
            str(rec["library"]),
            int(rec["k_params"]),
            float(rec["bic"]),
            tuple(str(s) for s in rec["plain"]),
        )

    seen_keys.add(_rec_key(all_records[best_idx]))

    # Mejor por cada biblioteca efectiva presente y por cada biblioteca propuesta
    order_all = sorted(
        range(len(all_records)),
        key=lambda i: (
            float(all_records[i]["bic"]),
            int(all_records[i]["k_params"]),
            lib_rank.get(str(all_records[i]["library"]), 9),
        ),
    )

    seen_eff_libs: set[str] = {str(all_records[best_idx]["library"])}
    seen_prop_libs: set[str] = {str(all_records[best_idx]["proposed_library"])}

    for idx in order_all:
        rec = all_records[idx]
        lib = str(rec["library"])
        prop = str(rec["proposed_library"])
        rk = _rec_key(rec)
        if rk in seen_keys:
            continue
        if lib not in seen_eff_libs or prop not in seen_prop_libs:
            chosen_indices.append(idx)
            seen_keys.add(rk)
            seen_eff_libs.add(lib)
            seen_prop_libs.add(prop)

    # Rellenar hasta 8 candidatos distintos ordenados por BIC
    for idx in order_all:
        if len(chosen_indices) >= 8:
            break
        rk = _rec_key(all_records[idx])
        if rk not in seen_keys:
            chosen_indices.append(idx)
            seen_keys.add(rk)

    chosen_sorted = sorted(
        chosen_indices,
        key=lambda i: (
            0 if i == best_idx else 1,
            float(all_records[i]["bic"]),
            int(all_records[i]["k_params"]),
            lib_rank.get(str(all_records[i]["library"]), 9),
        ),
    )
    out: List[Dict[str, Any]] = []
    for idx in chosen_sorted:
        rec = all_records[idx]
        out.append(
            {
                "library": str(rec["library"]),
                "proposed_library": str(rec["proposed_library"]),
                "threshold": float(rec["threshold"]),
                "k_params": int(rec["k_params"]),
                "rss": float(rec["rss"]),
                "bic": float(rec["bic"]),
                "is_selected": bool(idx == best_idx),
                "latex": list(rec["latex"]),
                "plain": list(rec["plain"]),
            }
        )
    return out


def _extract_exact_symbolic_wsindy(
    t: np.ndarray,
    X_det: np.ndarray,
    *,
    pair_mode: str,
    cfg: Gate2Config,
    wsindy_engine_res: Mapping[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Reproduce bit a bit la selección determinista `L0..L3` de `politopus/wsindy.py`
    para emitir las EDOs simbólicas exactas y la predicción causal a 1 paso.
    """
    n = int(t.size)
    dt_arr = np.diff(t)
    inc_probs = dict(wsindy_engine_res.get("inclusion_probabilities") or {})
    active_terms = list(wsindy_engine_res.get("active_esindy_terms") or [])

    if n < 12:
        sym = {
            "mode": str(pair_mode),
            "selected_library": "NONE",
            "selected_threshold": None,
            "selected_latex": [],
            "selected_plain": [],
            "selected_coefficients": {},
            "candidate_models": [],
            "inclusion_probabilities": inc_probs,
            "active_esindy_terms": active_terms,
        }
        ode_ov = {
            "ode_1step_t": [],
            "ode_1step_x0": [],
            "ode_1step_x1": [],
            "ode_1step_residual_x0": [],
            "ode_1step_r2": None,
        }
        return sym, ode_ov

    W0, W1, W2 = build_weak_test_matrices(
        t,
        n_test_funcs=cfg.wsindy_n_test_funcs,
        support_frac=cfg.wsindy_support_frac,
        poly_p=cfg.wsindy_test_poly_p,
    )
    k_eq = int(W0.shape[0])
    max_k_per_eq = max(2, k_eq // 3)
    identifiable_nl = bool(n >= int(cfg.wsindy_min_nobs) and k_eq >= 9)
    all_thresholds: Tuple[float, ...] = (0.0,) + tuple(
        float(th) for th in cfg.wsindy_stlsq_thresholds if float(th) > 0.0
    )
    ridge = float(cfg.wsindy_ridge)

    if str(pair_mode) == "conjugate_2d":
        sx = max(float(np.std(X_det[:, 0])), 1e-12)
        sy = max(float(np.std(X_det[:, 1])), 1e-12)
        Z = np.ascontiguousarray(
            np.column_stack((X_det[:, 0] / sx, X_det[:, 1] / sy)), dtype=np.float64
        )
        B_lhs = -(W1 @ Z)
        x_c, y_c = Z[:, 0], Z[:, 1]
        r2_c = x_c * x_c + y_c * y_c
        Theta_full = np.column_stack(
            (
                np.ones(n, dtype=np.float64),
                x_c,
                y_c,
                x_c * x_c,
                x_c * y_c,
                y_c * y_c,
                x_c * r2_c,
                y_c * r2_c,
            )
        )
        G_full = W0 @ Theta_full
        step_scales = np.maximum(np.std(np.diff(Z, axis=0), axis=0), 1e-6)
        n_eval = n - 1

        def _eval_2d(Xi_8x2: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
            if np.all(np.abs(Xi_8x2[3:, :]) <= 1e-12):
                c_v = Xi_8x2[0, :]
                J_m = Xi_8x2[1:3, :].T
                preds = _propagate_affine_2d_exact(Z[:-1], dt_arr, c_v, J_m)
            else:
                def _rhs_b(z_mat: np.ndarray) -> np.ndarray:
                    zx, zy = z_mat[:, 0], z_mat[:, 1]
                    zr2 = zx * zx + zy * zy
                    feat = np.column_stack(
                        (
                            np.ones_like(zx),
                            zx,
                            zy,
                            zx * zx,
                            zx * zy,
                            zy * zy,
                            zx * zr2,
                            zy * zr2,
                        )
                    )
                    return feat @ Xi_8x2

                preds = _propagate_2d_rhs_one_step(Z[:-1], dt_arr, _rhs_b)

            res = (Z[1:] - preds) / step_scales[None, :]
            rss = float(np.sum(res * res) / 2.0)
            return preds, res, rss

        ref_cols = [0, 1, 2, 3, 4, 5, 6, 7] if identifiable_nl else [0, 1, 2]
        Xi_ref = np.zeros((8, 2), dtype=np.float64)
        for eq_j in range(2):
            Xi_ref[ref_cols, eq_j] = _stlsq_1d(
                G_full[:, ref_cols],
                B_lhs[:, eq_j],
                threshold=0.0,
                ridge=max(ridge, 1e-3),
                max_active=max_k_per_eq,
            )
        _, res_ref, _ = _eval_2d(Xi_ref)
        neff_ref, _, _, _ = compute_bretherton_neff_residual(res_ref, neff_floor=cfg.neff_floor)

        records: List[Dict[str, Any]] = []
        for thr in all_thresholds:
            Xi_l0 = np.zeros((8, 2), dtype=np.float64)
            Xi_l0[[0, 1], 0] = _stlsq_1d(G_full[:, [0, 1]], B_lhs[:, 0], threshold=thr, ridge=ridge)
            Xi_l0[[0, 2], 1] = _stlsq_1d(G_full[:, [0, 2]], B_lhs[:, 1], threshold=thr, ridge=ridge)
            preds_l0, _, rss_l0 = _eval_2d(Xi_l0)
            k_l0 = int(np.sum(np.abs(Xi_l0) > 1e-10))
            lat_l0, pln_l0, coef_l0 = _format_2d_odes(Xi_l0)
            records.append(
                {
                    "library": "L0_OU_DIAG",
                    "proposed_library": "L0_OU_DIAG",
                    "threshold": float(thr),
                    "k_params": k_l0,
                    "rss": round(rss_l0, 6),
                    "bic": round(compute_bic_shared_neff(rss_l0, n_eval, k_l0, neff_ref), 4),
                    "latex": lat_l0,
                    "plain": pln_l0,
                    "coefficients": coef_l0,
                    "preds": preds_l0,
                }
            )

            Xi_l1 = np.zeros((8, 2), dtype=np.float64)
            for eq_j in range(2):
                Xi_l1[:3, eq_j] = _stlsq_1d(G_full[:, :3], B_lhs[:, eq_j], threshold=thr, ridge=ridge)
            preds_l1, _, rss_l1 = _eval_2d(Xi_l1)
            k_l1 = int(np.sum(np.abs(Xi_l1) > 1e-10))
            eff_l1 = _reclassify_2d_library(Xi_l1)
            lat_l1, pln_l1, coef_l1 = _format_2d_odes(Xi_l1)
            records.append(
                {
                    "library": eff_l1,
                    "proposed_library": "L1_LINEAR",
                    "threshold": float(thr),
                    "k_params": k_l1,
                    "rss": round(rss_l1, 6),
                    "bic": round(compute_bic_shared_neff(rss_l1, n_eval, k_l1, neff_ref), 4),
                    "latex": lat_l1,
                    "plain": pln_l1,
                    "coefficients": coef_l1,
                    "preds": preds_l1,
                }
            )

        if identifiable_nl:
            for lib_name, cols in (("L2_QUAD", [0, 1, 2, 3, 4, 5]), ("L3_HOPF", [0, 1, 2, 6, 7])):
                for thr in cfg.wsindy_stlsq_thresholds:
                    if float(thr) <= 0.0:
                        continue
                    Xi_c = np.zeros((8, 2), dtype=np.float64)
                    for eq_j in range(2):
                        Xi_c[cols, eq_j] = _stlsq_1d(
                            G_full[:, cols],
                            B_lhs[:, eq_j],
                            threshold=float(thr),
                            ridge=ridge,
                            max_active=max_k_per_eq,
                        )
                    preds_c, _, rss_c = _eval_2d(Xi_c)
                    k_c = int(np.sum(np.abs(Xi_c) > 1e-10))
                    eff_lib = _reclassify_2d_library(Xi_c)
                    lat_c, pln_c, coef_c = _format_2d_odes(Xi_c)
                    records.append(
                        {
                            "library": eff_lib,
                            "proposed_library": lib_name,
                            "threshold": float(thr),
                            "k_params": k_c,
                            "rss": round(rss_c, 6),
                            "bic": round(compute_bic_shared_neff(rss_c, n_eval, k_c, neff_ref), 4),
                            "latex": lat_c,
                            "plain": pln_c,
                            "coefficients": coef_c,
                            "preds": preds_c,
                        }
                    )

        lib_rank = {"L0_OU_DIAG": 0, "L1_LINEAR": 1, "L2_QUAD": 2, "L3_HOPF": 3}
        best_idx = min(
            range(len(records)),
            key=lambda i: (
                float(records[i]["bic"]),
                int(records[i]["k_params"]),
                lib_rank.get(str(records[i]["library"]), 9),
            ),
        )
        best = records[best_idx]
        preds_best = best["preds"]
        pred_x0 = preds_best[:, 0] * sx
        pred_x1 = preds_best[:, 1] * sy
        obs_x0 = X_det[1:, 0]
        resid_x0 = obs_x0 - pred_x0
        ss_tot = float(np.sum((obs_x0 - float(np.mean(obs_x0))) ** 2))
        ss_res = float(np.sum(resid_x0 * resid_x0))
        r2_val = round(1.0 - ss_res / ss_tot, 4) if ss_tot > 1e-12 else None

        ode_ov = {
            "ode_1step_t": _array_to_strict_list(t[1:], 4),
            "ode_1step_x0": _array_to_strict_list(pred_x0, 6),
            "ode_1step_x1": _array_to_strict_list(pred_x1, 6),
            "ode_1step_residual_x0": _array_to_strict_list(resid_x0, 6),
            "ode_1step_r2": r2_val,
        }
        cand_display = _select_display_candidates(records, best_idx, lib_rank)

    else:
        si = max(float(np.std(X_det[:, 0])), 1e-12)
        i_obs = np.ascontiguousarray(X_det[:, 0] / si, dtype=np.float64)
        v_causal = compute_causal_velocity_1d(t, i_obs)
        Z2_causal_init = np.column_stack((i_obs[1:-1], v_causal[1:-1]))
        dt_eval = dt_arr[1:]
        target_next = i_obs[2:]
        n_eval = n - 2
        step_scale_i = max(float(np.std(target_next - i_obs[1:-1])), 1e-6)

        i2 = i_obs * i_obs
        i3 = i2 * i_obs
        b_2nd = W2 @ i_obs
        G_2nd = np.column_stack(
            (
                W0 @ np.ones(n, dtype=np.float64),
                W0 @ i_obs,
                -(W1 @ i_obs),
                W0 @ i2,
                W0 @ i3,
                -(1.0 / 3.0) * (W1 @ i3),
            )
        )

        def _eval_2nd(c6: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
            if np.all(np.abs(c6[3:]) <= 1e-12):
                c_vec = np.array([0.0, float(c6[0])], dtype=np.float64)
                J_m = np.array([[0.0, 1.0], [float(c6[1]), float(c6[2])]], dtype=np.float64)
                preds = _propagate_affine_2d_exact(Z2_causal_init, dt_eval, c_vec, J_m)
            else:
                def _rhs2_b(z_mat: np.ndarray) -> np.ndarray:
                    iv, vv = z_mat[:, 0], z_mat[:, 1]
                    acc = (
                        c6[0]
                        + c6[1] * iv
                        + c6[2] * vv
                        + c6[3] * iv * iv
                        + c6[4] * iv * iv * iv
                        + c6[5] * iv * iv * vv
                    )
                    return np.column_stack((vv, acc))

                preds = _propagate_2d_rhs_one_step(Z2_causal_init, dt_eval, _rhs2_b)

            pred_i = preds[:, 0]
            res = (target_next - pred_i) / step_scale_i
            return pred_i, res, float(np.sum(res * res))

        def _eval_1st_ou(c2: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
            a0_ou = float(c2[0])
            a1_ou = float(c2[1])
            if abs(a1_ou) > 1e-8:
                e_a = np.exp(np.clip(a1_ou * dt_eval, -20.0, 5.0))
                preds_1d = e_a * i_obs[1:-1] + ((e_a - 1.0) / a1_ou) * a0_ou
            else:
                preds_1d = i_obs[1:-1] + a0_ou * dt_eval
            res = (target_next - preds_1d) / step_scale_i
            return preds_1d, res, float(np.sum(res * res))

        ref_cols = [0, 1, 2, 3, 4, 5] if identifiable_nl else [0, 1, 2]
        c_ref = np.zeros(6, dtype=np.float64)
        c_ref[ref_cols] = _stlsq_1d(
            G_2nd[:, ref_cols], b_2nd, threshold=0.0, ridge=max(ridge, 1e-3), max_active=max_k_per_eq
        )
        _, res_ref, _ = _eval_2nd(c_ref)
        neff_ref, _, _, _ = compute_bretherton_neff_residual(res_ref, neff_floor=cfg.neff_floor)

        b_1st = -(W1 @ i_obs)
        G_1st = np.column_stack((W0 @ np.ones(n, dtype=np.float64), W0 @ i_obs))

        records = []
        for thr in all_thresholds:
            c_ou = _stlsq_1d(G_1st, b_1st, threshold=thr, ridge=ridge)
            preds_ou, _, rss_ou = _eval_1st_ou(c_ou)
            k_ou = int(np.sum(np.abs(c_ou) > 1e-10))
            lat_ou, pln_ou, coef_ou = _format_1d_ou_ode(c_ou)
            records.append(
                {
                    "library": "L0_OU1D",
                    "proposed_library": "L0_OU1D",
                    "threshold": float(thr),
                    "k_params": k_ou,
                    "rss": round(rss_ou, 6),
                    "bic": round(compute_bic_shared_neff(rss_ou, n_eval, k_ou, neff_ref), 4),
                    "latex": lat_ou,
                    "plain": pln_ou,
                    "coefficients": coef_ou,
                    "preds_i": preds_ou,
                }
            )

            c_l1 = np.zeros(6, dtype=np.float64)
            c_l1[:3] = _stlsq_1d(G_2nd[:, :3], b_2nd, threshold=thr, ridge=ridge)
            preds_l1, _, rss_l1 = _eval_2nd(c_l1)
            k_l1 = int(np.sum(np.abs(c_l1) > 1e-10))
            eff_l1_1d = "L1_DAMPED_2ND" if k_l1 > 0 else "L0_OU1D"
            if eff_l1_1d == "L0_OU1D":
                c_zero = np.zeros(2, dtype=np.float64)
                preds_l1, _, rss_l1 = _eval_1st_ou(c_zero)
                lat_l1, pln_l1, coef_l1 = _format_1d_ou_ode(c_zero)
            else:
                lat_l1, pln_l1, coef_l1 = _format_1d_2nd_ode(c_l1)
            records.append(
                {
                    "library": eff_l1_1d,
                    "proposed_library": "L1_DAMPED_2ND",
                    "threshold": float(thr),
                    "k_params": k_l1,
                    "rss": round(rss_l1, 6),
                    "bic": round(compute_bic_shared_neff(rss_l1, n_eval, k_l1, neff_ref), 4),
                    "latex": lat_l1,
                    "plain": pln_l1,
                    "coefficients": coef_l1,
                    "preds_i": preds_l1,
                }
            )

        if identifiable_nl:
            for lib_name, cols in (("L2_DUFFING", [0, 1, 2, 3, 4]), ("L3_VDP_HOPF", [0, 1, 2, 4, 5])):
                for thr in cfg.wsindy_stlsq_thresholds:
                    if float(thr) <= 0.0:
                        continue
                    c_cand = np.zeros(6, dtype=np.float64)
                    c_cand[cols] = _stlsq_1d(
                        G_2nd[:, cols],
                        b_2nd,
                        threshold=float(thr),
                        ridge=ridge,
                        max_active=max_k_per_eq,
                    )
                    k_c = int(np.sum(np.abs(c_cand) > 1e-10))
                    if k_c == 0:
                        eff_1d = "L0_OU1D"
                        c_zero = np.zeros(2, dtype=np.float64)
                        preds_c, _, rss_c = _eval_1st_ou(c_zero)
                        lat_c, pln_c, coef_c = _format_1d_ou_ode(c_zero)
                    else:
                        eff_1d = _reclassify_1d_2nd_library(c_cand)
                        preds_c, _, rss_c = _eval_2nd(c_cand)
                        lat_c, pln_c, coef_c = _format_1d_2nd_ode(c_cand)
                    records.append(
                        {
                            "library": eff_1d,
                            "proposed_library": lib_name,
                            "threshold": float(thr),
                            "k_params": k_c,
                            "rss": round(rss_c, 6),
                            "bic": round(compute_bic_shared_neff(rss_c, n_eval, k_c, neff_ref), 4),
                            "latex": lat_c,
                            "plain": pln_c,
                            "coefficients": coef_c,
                            "preds_i": preds_c,
                        }
                    )

        lib_rank_1d = {"L0_OU1D": 0, "L1_DAMPED_2ND": 1, "L2_DUFFING": 2, "L3_VDP_HOPF": 3}
        best_idx = min(
            range(len(records)),
            key=lambda i: (
                float(records[i]["bic"]),
                int(records[i]["k_params"]),
                lib_rank_1d.get(str(records[i]["library"]), 9),
            ),
        )
        best = records[best_idx]
        pred_x0 = best["preds_i"] * si
        obs_x0 = X_det[2:, 0]
        resid_x0 = obs_x0 - pred_x0
        ss_tot = float(np.sum((obs_x0 - float(np.mean(obs_x0))) ** 2))
        ss_res = float(np.sum(resid_x0 * resid_x0))
        r2_val = round(1.0 - ss_res / ss_tot, 4) if ss_tot > 1e-12 else None

        ode_ov = {
            "ode_1step_t": _array_to_strict_list(t[2:], 4),
            "ode_1step_x0": _array_to_strict_list(pred_x0, 6),
            "ode_1step_x1": [None] * int(t.size - 2),
            "ode_1step_residual_x0": _array_to_strict_list(resid_x0, 6),
            "ode_1step_r2": r2_val,
        }
        cand_display = _select_display_candidates(records, best_idx, lib_rank_1d)

    sym = {
        "mode": str(pair_mode),
        "selected_library": str(best["library"]),
        "selected_threshold": float(best["threshold"]),
        "selected_latex": list(best["latex"]),
        "selected_plain": list(best["plain"]),
        "selected_coefficients": dict(best["coefficients"]),
        "candidate_models": cand_display,
        "inclusion_probabilities": inc_probs,
        "active_esindy_terms": active_terms,
    }
    return sym, ode_ov


def _build_horseshoe_payload(
    t: np.ndarray,
    X_use: np.ndarray,
    *,
    pair_mode: str,
    run_exploratory_extremes: bool,
    extremes_res: Mapping[str, Any],
) -> Dict[str, Any]:
    """Extrae dispersión normalizada `(I_norm, P_norm)` y parábola cuadrática H1c."""
    evaluated = bool(str(pair_mode) == "ideology_polarization" or bool(run_exploratory_extremes))
    n = int(t.size)
    if not evaluated or n < 10:
        return {
            "evaluated": False,
            "i_norm": [],
            "p_norm": [],
            "t_years": [],
            "curve_i": [],
            "curve_p": [],
            "vertex_ic": None,
            "gamma_d2p_di2": _safe_float(extremes_res.get("gamma_d2p_di2"), 5),
            "t_hac": _safe_float(extremes_res.get("t_hac"), 4),
            "lind_mehlum_two_poles": bool(extremes_res.get("lind_mehlum_two_poles", False)),
            "p_value": _safe_float(extremes_res.get("p_value"), 4),
            "horseshoe_detected": bool(extremes_res.get("horseshoe_detected", False)),
        }

    i_det = ols_detrend_batch(t, X_use[:, 0])
    p_raw = np.ascontiguousarray(X_use[:, 1], dtype=np.float64)
    si = max(float(np.std(i_det, ddof=1)), 1e-8)
    sp = max(float(np.std(ols_detrend_batch(t, p_raw), ddof=1)), 1e-8)
    i_c = i_det / si
    p_std = (p_raw - float(np.mean(p_raw))) / sp
    t_c = (t - float(np.mean(t))) / max(float(np.std(t)), 1e-8)

    X_reg = np.column_stack((np.ones(n, dtype=np.float64), t_c, i_c, 0.5 * (i_c * i_c)))
    XtX_inv = np.linalg.inv(X_reg.T @ X_reg + 1e-10 * np.eye(4, dtype=np.float64))
    beta = (XtX_inv @ X_reg.T) @ p_std
    b0, bt, b1, gamma = [float(v) for v in beta]

    # Polarización ajustada por tendencia secular (idéntica a la relación parcial contrastada por H1c)
    p_adj = p_std - bt * t_c
    curve_i = np.linspace(float(np.min(i_c)), float(np.max(i_c)), 80, dtype=np.float64)
    curve_p = b0 + b1 * curve_i + 0.5 * gamma * (curve_i * curve_i)

    return {
        "evaluated": True,
        "i_norm": _array_to_strict_list(i_c, 5),
        "p_norm": _array_to_strict_list(p_adj, 5),
        "t_years": _array_to_strict_list(t, 4),
        "curve_i": _array_to_strict_list(curve_i, 5),
        "curve_p": _array_to_strict_list(curve_p, 5),
        "vertex_ic": _safe_float(extremes_res.get("vertex_ic"), 4),
        "gamma_d2p_di2": _safe_float(extremes_res.get("gamma_d2p_di2"), 5),
        "t_hac": _safe_float(extremes_res.get("t_hac"), 4),
        "lind_mehlum_two_poles": bool(extremes_res.get("lind_mehlum_two_poles", False)),
        "p_value": _safe_float(extremes_res.get("p_value"), 4),
        "horseshoe_detected": bool(extremes_res.get("horseshoe_detected", False)),
    }


def _build_diagnostic_hints(
    *,
    n_obs: int,
    span_yr: float,
    causal_class: str,
    pair_mode: str,
    cfg: Gate2Config,
    surrogate_speed: str,
    res: Mapping[str, Any],
    symbolic_odes: Mapping[str, Any],
    ode_1step_r2: Optional[float],
    oracle_truth: Optional[Mapping[str, Any]],
) -> List[str]:
    """Genera pistas físicas objetivas en español derivadas exclusivamente de las salidas reales."""
    hints: List[str] = []
    ws = res.get("wsindy") or {}
    gls = res.get("gls") or {}
    geom = res.get("geometry") or {}
    ext = res.get("extremes") or {}
    comps = res.get("components") or {}

    if surrogate_speed == "fast":
        hints.append(
            "Modo rápido activo (49/49/40 subrogados): excelente para explorar ventanas; "
            "cambia a velocidad 'Canónica (199/249/60)' para validar valores-p definitivos."
        )

    if n_obs < 12:
        hints.append(
            f"Tramo muy corto (N={n_obs} < 12): Weak-SINDy queda bloqueado (INSUFFICIENT_N); "
            "amplía la ventana para recuperar dinámicas diferenciales."
        )
    elif n_obs < int(cfg.wsindy_min_nobs):
        hints.append(
            f"Sub-umbral no lineal (N={n_obs} < {cfg.wsindy_min_nobs}): WSINDy restringido a "
            "bibliotecas lineales L0/L1 (los términos no lineales L2/L3 no son identificables)."
        )

    if causal_class == "B":
        hints.append(
            "Serie Tipo B (suavizado dyad-ratios o IRT): útil para corroboración geométrica y "
            "WSINDy, pero excluida de pruebas causales prospectivas Q6 por posible inercia de filtro."
        )

    # Comparación L0 vs L1/L2 en tabla BIC
    sel_lib = str(symbolic_odes.get("selected_library", "NONE"))
    cands = symbolic_odes.get("candidate_models") or []
    best_by_prefix: Dict[str, Dict[str, Any]] = {}
    for c in cands:
        pref = str(c["library"]).split("_")[0]
        if pref not in best_by_prefix or float(c["bic"]) < float(best_by_prefix[pref]["bic"]):
            best_by_prefix[pref] = c

    if "L0" in best_by_prefix and "L1" in best_by_prefix:
        b0 = float(best_by_prefix["L0"]["bic"])
        b1 = float(best_by_prefix["L1"]["bic"])
        delta = b1 - b0
        if sel_lib.startswith("L0"):
            hints.append(
                f"Parsimonia BIC: L0 ({b0:.3f}) supera a L1 ({b1:.3f}, ΔBIC={delta:+.3f}); "
                "el acoplamiento oscilatorio no reduce suficiente error a 1 paso para justificar parámetros extra."
            )
        elif sel_lib.startswith("L1"):
            hints.append(
                f"Ley de Hooke / acoplamiento lineal ganado por BIC: L1 ({b1:.3f}) bate a L0 ({b0:.3f}, "
                f"ΔBIC={delta:+.3f}), indicando fuerza restauradora estructurada."
            )
    if sel_lib.startswith("L2") or sel_lib.startswith("L3"):
        b_sel = _safe_float(ws.get("selected_bic"), 3)
        hints.append(
            f"Dinámica no lineal seleccionada ({sel_lib}, BIC={b_sel}): términos de orden superior "
            "mejoran la predicción causal a 1 paso sobre L0 y L1."
        )

    bag_p = float(ws.get("bag_prob_complex", 0.0) or 0.0)
    if sel_lib.startswith("L0") and bag_p >= 0.75:
        hints.append(
            f"Tensión rotación vs parsimonia: el bagging lineal detecta raíces complejas en "
            f"{bag_p * 100:.1f}% de las réplicas (bag_P(C)={bag_p:.2f}), pero el BIC causal "
            "prefiere deriva markoviana L0 por varianza de predicción."
        )

    # Concordancia T_GLS vs T_ODE
    t_gls = _safe_float(gls.get("peak_period_yr"), 2)
    t_ode = _safe_float(ws.get("linear_period_yr"), 2)
    ratio_t = _safe_float(res.get("period_ratio_gls_vs_ode"), 2)
    if t_gls is not None and t_ode is not None and ratio_t is not None:
        if ratio_t <= float(cfg.period_concordance_max_ratio):
            hints.append(
                f"Concordancia espectral-diferencial lograda: T_GLS={t_gls:.1f} yr vs T_ODE={t_ode:.1f} yr "
                f"(razón {ratio_t:.2f}x <= {cfg.period_concordance_max_ratio:.2f}x)."
            )
        else:
            hints.append(
                f"Brecha de período T_GLS vs T_ODE: pico espectral en {t_gls:.1f} yr frente a "
                f"T_ODE={t_ode:.1f} yr (razón {ratio_t:.2f}x > {cfg.period_concordance_max_ratio:.2f}x)."
            )

    if pair_mode == "conjugate_2d":
        p_chir = float(geom.get("chirality_2d_p_value", 1.0))
        lz_xy = float(geom.get("lz_trap_observed_xy", 0.0))
        if p_chir <= float(cfg.chirality_alpha):
            direction = "antihoraria (X lidera Y)" if lz_xy > 0 else "horaria (Y lidera X)"
            hints.append(
                f"Quiralidad 2D significativa (L_z={lz_xy:+.4f}, p={p_chir:.4f}): rotación {direction}."
            )
        elif abs(lz_xy) > 0.10:
            hints.append(
                f"Momento angular apreciable (L_z={lz_xy:+.4f}), pero indistinguible de ruido rojo "
                f"reversible CAR(2) (p_chir={p_chir:.3f} > {cfg.chirality_alpha:.3f})."
            )

    if ode_1step_r2 is not None:
        hints.append(
            f"Ajuste predictivo causal a 1 paso del modelo {sel_lib}: R²={ode_1step_r2:.3f} "
            f"(N_eff residual={float(ws.get('neff_residual_shared', 0.0)):.1f}, Span={span_yr:.1f} yr)."
        )

    if bool(ext.get("horseshoe_detected", False)):
        hints.append(
            f"Curvatura de Herradura H1c DETECTADA: γ=d²P/dI²={float(ext.get('gamma_d2p_di2', 0.0)):+.3f}, "
            f"t_HAC={float(ext.get('t_hac', 0.0)):.2f}, p={float(ext.get('p_value', 1.0)):.4f} con dos polos Lind-Mehlum."
        )
    elif float(ext.get("gamma_d2p_di2", 0.0) or 0.0) > 0.25 and bool(ext.get("lind_mehlum_two_poles", False)):
        hints.append(
            f"Indicio no significativo de curvatura U (γ={float(ext.get('gamma_d2p_di2', 0.0)):+.3f}, "
            f"p_H1c={float(ext.get('p_value', 1.0)):.3f}; supera Lind-Mehlum pero no el nulo CAR(2))."
        )

    if not bool(res.get("cycle_detected", False)):
        failed = [k for k, ok in comps.items() if not bool(ok)]
        if failed:
            hints.append(
                f"Compuertas F1 no superadas para ciclo confirmado: {', '.join(failed)}."
            )

    if oracle_truth is not None:
        exp_cyc = bool(oracle_truth.get("has_true_cycle", False))
        got_cyc = bool(res.get("cycle_detected", False))
        t_true = oracle_truth.get("true_period_yr")
        match_lbl = "COINCIDE" if exp_cyc == got_cyc else "DIFIERE"
        t_msg = f" (T_real={float(t_true):.2f} yr vs T_GLS={t_gls} yr)" if t_true is not None else ""
        hints.append(
            f"Calibración Oráculo ({oracle_truth.get('oracle_id')}): veredicto {match_lbl} con la "
            f"verdad analítica (ciclo_real={exp_cyc}, detectado={got_cyc}){t_msg}."
        )

    return hints


def run_diagnostic_analysis(
    request_payload: Mapping[str, Any],
    catalog: StudioCatalog,
) -> Dict[str, Any]:
    """Ejecuta el análisis completo de caja blanca sobre un tensor canónico u oráculo sintético."""
    t0_wall = time.perf_counter()
    req = dict(request_payload or {})
    kind = str(req.get("kind", "canonical")).strip().lower()
    canonical_mode = bool(req.get("canonical_mode", True))
    surrogate_speed = str(req.get("surrogate_speed", "canonical")).strip().lower()
    overrides = dict(req.get("overrides") or {})
    t_start = _safe_float(req.get("t_start"))
    t_end = _safe_float(req.get("t_end"))

    oracle_truth: Optional[Dict[str, Any]] = None
    is_oracle = kind == "oracle" or req.get("oracle") is not None

    if is_oracle:
        ora_req = dict(req.get("oracle") or {})
        oid = str(ora_req.get("oracle_id") or "").strip()
        if not oid:
            raw_tid = str(req.get("tensor_id") or "")
            oid = raw_tid[len("ORACLE_") :] if raw_tid.startswith("ORACLE_") else "P1_DAMPED"
        try:
            sample, ch_names, used_params = catalog.build_oracle_sample(oid, ora_req)
        except (KeyError, ValueError) as exc:
            raise StudioInputError(str(exc), status_code=400, error_code="INVALID_ORACLE") from exc
        oracle_truth = catalog.oracle_sample_to_truth_dict(sample, used_params)
        yr_ref = np.floor(sample.t_years).astype(np.int32)
        ts_full = PoliTensorND(
            tensor_id=f"ORACLE_{sample.truth.oracle_id}",
            relpath="synthetic://oracle",
            country_iso3="SYN",
            family=f"ORACLE_{sample.truth.oracle_id}",
            clock_type="synthetic",
            causal_class="A",
            se_semantics="sampling_error" if sample.noise_regime != "CLEAN" else "none",
            split_visibility="SYNTHETIC_ORACLE",
            gate2_bucket="synthetic_oracle",
            channel_names=ch_names,
            channel_causal_classes=("A", "A"),
            channel_se_semantics=("sampling_error", "sampling_error"),
            deterministic_counter=(False, False),
            wsindy_derivative_allowed=(True, True),
            t_years=sample.t_years,
            year_ref=yr_ref,
            X=sample.X_obs,
            X_raw=sample.X_obs,
            se=sample.se_obs,
            exog_shock_flag=np.zeros(sample.t_years.size, dtype=np.uint8),
            meta={"oracle_truth": oracle_truth},
        )
        oracle_pair_mode = sample.truth.pair_mode
        default_noise_regime = sample.noise_regime if sample.noise_regime != "CLEAN" else "GSJS"
    else:
        tensor_id = str(req.get("tensor_id") or "").strip()
        if not tensor_id:
            raise StudioInputError(
                "Falta 'tensor_id' en la solicitud de análisis.",
                status_code=400,
                error_code="MISSING_TENSOR_ID",
            )
        try:
            ts_full = catalog.load_tensor_nd(tensor_id)
        except KeyError as exc:
            raise StudioInputError(
                f"Tensor '{tensor_id}' no existe en el catálogo canónico.",
                status_code=404,
                error_code="UNKNOWN_TENSOR_ID",
            ) from exc
        oracle_pair_mode = "conjugate_2d"
        default_noise_regime = "GSJS"

    # 1. Recorte de ventana temporal [t_start, t_end]
    ts_crop, is_window_cropped = _crop_tensor_nd(ts_full, t_start, t_end)

    # 2. Configuración efectiva Gate2Config y seguimiento de perillas modificadas
    cfg, noise_regime, use_raw, compute_wwz, run_exp_ext, cfg_modified = _build_effective_config(
        canonical_mode, surrogate_speed, overrides
    )
    if is_oracle and canonical_mode:
        noise_regime = default_noise_regime

    # 3. Proyección 2D segura (con DerivativeGuardError / ParityMismatchError manejados)
    ps, proj_modified = _project_tensor_for_studio(
        ts_crop,
        canonical_mode=canonical_mode,
        custom_channels=overrides.get("custom_channels"),
        pair_mode_override=overrides.get("pair_mode"),
        is_oracle=is_oracle,
        oracle_pair_mode=oracle_pair_mode,
    )

    modified_params = list(proj_modified) + list(cfg_modified)
    if (not canonical_mode) or len(modified_params) > 0:
        mode_badge = "MODO_AJUSTE"
    elif is_window_cropped:
        mode_badge = "CANONICO_RECORTADO"
    else:
        mode_badge = "CANONICO_EXACTO"

    t = np.ascontiguousarray(ps.t_years, dtype=np.float64)
    X_use = np.ascontiguousarray(ps.X_raw if use_raw else ps.X, dtype=np.float64)
    se_use = np.ascontiguousarray(ps.se, dtype=np.float64)
    n_obs = int(t.size)
    span_yr = float(t[-1] - t[0])

    warnings: List[str] = []
    if n_obs < 12:
        warnings.append(
            f"Ventana muy corta (N={n_obs} < 12): WSINDy no es evaluable (INSUFFICIENT_N)."
        )
    elif n_obs < int(cfg.wsindy_min_nobs):
        warnings.append(
            f"N={n_obs} < wsindy_min_nobs={cfg.wsindy_min_nobs}: las bibliotecas no lineales L2/L3 están deshabilitadas."
        )
    if not np.all(np.isfinite(X_use)):
        raise StudioInputError(
            "La serie proyectada contiene valores NaN o infinitos no finitos en el tramo seleccionado.",
            status_code=400,
            error_code="NON_FINITE_SERIES",
        )

    # 4. RNG determinista alineado con Stage 2 (`USA_BENCHMARK_POST_STAGE1` / `BASE_SPELL_V2`)
    if not is_oracle and not is_window_cropped and not modified_params:
        stage_tag = "USA_BENCHMARK_POST_STAGE1" if ps.country_iso3 == "USA" else "BASE_SPELL_V2"
    else:
        stage_tag = f"STUDIO_{mode_badge}_{t[0]:.3f}_{t[-1]:.3f}"
    rng_main, _ = stateless_stage_rng(cfg.master_seed, ps.tensor_id, noise_regime, stage_tag, 1)
    # Clonar estado inicial exacto para que las curvas GLS reproduzcan bit a bit la etapa 1 del motor
    initial_bg_state = copy.deepcopy(rng_main.bit_generator.state)

    # 5. Invocar el motor congelado REAL `politopus.pipeline.analyze_single_spell`
    try:
        res = analyze_single_spell(
            t,
            X_use,
            se_use,
            pair_mode=ps.pair_mode,
            noise_regime=noise_regime,
            cfg=cfg,
            compute_wwz=compute_wwz,
            run_wwz_drift=False,
            run_exploratory_extremes=run_exp_ext,
            plane_meta=ps.meta,
            bridge_mode="auto",
            rng=rng_main,
        )
    except DerivativeGuardError as exc:
        raise StudioInputError(
            f"Bloqueo §8.1 en analyze_single_spell: {exc}",
            status_code=400,
            error_code="DERIVATIVE_GUARD_BLOCKED",
        ) from exc

    # 6. Extraer curvas completas de caja blanca (sin alterar jamás `res`)
    weights, _ = compute_dual_observation_weights(
        t,
        X_use,
        se_use,
        regime=noise_regime,
        conventional_eta_opt=cfg.conventional_eta_opt,
        conventional_eta_pes=cfg.conventional_eta_pes,
    )
    X_det = ols_detrend_batch(t, X_use)
    is_conj = str(ps.pair_mode) == "conjugate_2d"

    rng_gls_clone = np.random.default_rng()
    rng_gls_clone.bit_generator.state = initial_bg_state
    gls_curves = _extract_full_gls_curves(
        t, X_use, weights, is_conj=is_conj, cfg=cfg, rng_clone=rng_gls_clone
    )
    wwz_spec = _extract_full_wwz_spectrogram(
        t, X_use[:, 0], weights[:, 0], cfg=cfg, compute_wwz=compute_wwz
    )
    phase_portrait, smooth_ov = _build_phase_portrait_payload(
        t,
        X_use,
        X_det,
        weights,
        pair_mode=ps.pair_mode,
        axis_labels=ps.channel_names,
        cfg=cfg,
    )
    symbolic_odes, ode_ov = _extract_exact_symbolic_wsindy(
        t, X_det, pair_mode=ps.pair_mode, cfg=cfg, wsindy_engine_res=res["wsindy"]
    )
    horseshoe = _build_horseshoe_payload(
        t,
        X_use,
        pair_mode=ps.pair_mode,
        run_exploratory_extremes=run_exp_ext,
        extremes_res=res["extremes"],
    )

    # 7. Empaquetar veredicto, engine_raw, sealed_comparison y pistas diagnósticas
    ws_res = res["wsindy"]
    gls_res = res["gls"]
    geom_res = res["geometry"]
    ext_res = res["extremes"]
    sel_lib = str(ws_res.get("selected_library", "NONE"))
    ws_phys_regime = _classify_wsindy_physical_law_regime(sel_lib)
    regime_class = _classify_regime_class(
        bool(res.get("cycle_detected", False)),
        ws_phys_regime,
        str(res.get("primary_verdict", "")),
    )

    decision_raw = {
        k: v
        for k, v in res.items()
        if k not in {"gls", "wwz", "geometry", "wsindy", "extremes"}
    }

    if is_oracle:
        sealed_comp = {"available": False, "source": "NONE", "sealed_values": {}}
    else:
        sref = catalog.get_sealed_reference(ps.tensor_id)
        sealed_comp = {
            "available": bool(sref["source"] != "NONE"),
            "source": str(sref["source"]),
            "sealed_values": dict(sref["summary"]),
        }

    hints = _build_diagnostic_hints(
        n_obs=n_obs,
        span_yr=span_yr,
        causal_class=ps.causal_class,
        pair_mode=ps.pair_mode,
        cfg=cfg,
        surrogate_speed=surrogate_speed,
        res=res,
        symbolic_odes=symbolic_odes,
        ode_1step_r2=ode_ov.get("ode_1step_r2"),
        oracle_truth=oracle_truth,
    )

    runtime_ms = round((time.perf_counter() - t0_wall) * 1000.0, 2)

    response = {
        "meta": {
            "tensor_id": ps.tensor_id,
            "mode_badge": mode_badge,
            "is_window_cropped": bool(is_window_cropped),
            "modified_params": modified_params,
            "runtime_ms": runtime_ms,
            "n_obs": n_obs,
            "span_yr": round(span_yr, 4),
            "t_start": round(float(t[0]), 4),
            "t_end": round(float(t[-1]), 4),
            "plane_id": ps.plane_id,
            "pair_mode": ps.pair_mode,
            "axis_labels": [str(ps.channel_names[0]), str(ps.channel_names[1])],
            "causal_class": ps.causal_class,
            "bridge_mode": str(_WARMED_BRIDGE_INFO.get("mode_used", "unknown")),
            "warnings": warnings,
        },
        "verdict": {
            "cycle_detected": bool(res.get("cycle_detected", False)),
            "regime_class": regime_class,
            "wsindy_physical_regime": ws_phys_regime,
            "selected_library": sel_lib,
            "selected_bic": _safe_float(ws_res.get("selected_bic"), 4),
            "p_gls": _safe_float(gls_res.get("p_value"), 6),
            "gls_peak_period_yr": _safe_float(gls_res.get("peak_period_yr"), 4),
            "wsindy_linear_period_yr": _safe_float(ws_res.get("linear_period_yr"), 4),
            "lz_trap_conjugate": _safe_float(geom_res.get("lz_trap_conjugate"), 5),
            "lz_trap_observed_xy": _safe_float(geom_res.get("lz_trap_observed_xy"), 5),
            "chirality_p_value": _safe_float(geom_res.get("chirality_2d_p_value"), 6),
            "winding_turns": _safe_float(geom_res.get("winding_turns_conjugate"), 4),
            "conic_type": str(geom_res.get("conic_type_conjugate", "DEGENERADO")),
            "poincare_regime": str(geom_res.get("poincare_regime_conjugate", "ECUACION_NULA")),
            "sampson_residual": _safe_float(geom_res.get("sampson_residual_conjugate"), 5),
            "bag_prob_complex": _safe_float(ws_res.get("bag_prob_complex"), 4),
            "horseshoe_detected": bool(ext_res.get("horseshoe_detected", False)),
            "horseshoe_gamma": _safe_float(ext_res.get("gamma_d2p_di2"), 5),
            "horseshoe_p_value": _safe_float(ext_res.get("p_value"), 4),
            "neff_residual_shared": _safe_float(ws_res.get("neff_residual_shared"), 4),
        },
        "engine_raw": {
            "decision": decision_raw,
            "gls": gls_res,
            "wwz": res["wwz"],
            "geometry": geom_res,
            "wsindy": ws_res,
            "extremes": ext_res,
        },
        "series_overlay": {
            "t_years": _array_to_strict_list(t, 4),
            "x0_raw": _array_to_strict_list(X_use[:, 0], 6),
            "x1_raw": _array_to_strict_list(X_use[:, 1], 6),
            "x0_detrended": _array_to_strict_list(X_det[:, 0], 6),
            "x1_detrended": _array_to_strict_list(X_det[:, 1], 6),
            **smooth_ov,
            **ode_ov,
        },
        "phase_portrait": phase_portrait,
        "symbolic_odes": symbolic_odes,
        "spectral": {
            **gls_curves,
            "wwz": wwz_spec,
        },
        "horseshoe": horseshoe,
        "sealed_comparison": sealed_comp,
        "diagnostic_hints": hints,
        "oracle_truth": oracle_truth,
    }
    return sanitize_json(response)
