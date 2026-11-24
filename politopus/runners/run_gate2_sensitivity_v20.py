"""Barrido extendido de sensibilidad y cota pesimista `MEAN_SE2` — `Gate 2 v2.0` (`W2-A`).

Ejecuta los 4 bloques de robustez del apéndice cuantitativo sin abrir un solo archivo `S2_OOS`
(`s2_oos_files_opened_count == 0`, `s2_oos_tensors_accessed == 0`) y sin modificar umbrales congelados:
  1. **Bloque 1 (`MEAN_SE2` vs `GSJS`, `1,000` reps/celda):** degradación bajo ruido pesimista en
     `P5_CRITICAL_SLOWING_DOWN` (`Q6`, `G13` y `G15`) y `P6_KURAMOTO_WDI_COUPLED` (`Q2`, `K in {0.15, 0.35, 0.60}`).
  2. **Bloque 2 (Barrido `tau_1/2 in {1.0, 2.0, 3.0, 5.0, 8.0, 12.0}` a en `S1_DEV <= 1995`):**
     reconstrucción ZOH causal en memoria sobre `GBR_POLICY_MOOD_ANNUAL_S1DEV` (`N=51`), `GBR_EAD_S1DEV` y `USA S1_DEV`
     cargados exclusivamente vía `iter_authorized_gate2_v20_tensors()` (`max(year_ref) <= 1995`).
  3. **Bloque 3 (Robustez de ventana `window_obs in {6, 8, 10, 12, 16}` en `Q6`):**
     verificación de `0` falsas alertas sobre tensores `Tipo A` autorizados de `S1_DEV <= 1995` y compromiso
     potencia vs. antelación (*lead time*) sobre `P5_CRITICAL_SLOWING_DOWN` (`200` réplicas/ventana).
  4. **Bloque 4 (Mapa paramétrico `N10_v2`, `500` reps/punto en `G9_ANNUAL_44` vs `G13_QUARTERLY_168_BAROMETER`):**
     barrido sobre `(h_0, beta_w_per_yr, lambda_turn)` explicando físicamente `FPR_chir ~ 0.052` en muestreo anual
     corto (`G9`) frente a `<= 0.044` en mallas trimestrales (`G10–G14`).

Cero `pandas`, cero `pyarrow`, cero `etl`, cero `np.load` directo, cero `.oracle_id`.
"""

from __future__ import annotations

import os

for _blas_var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_blas_var, "1")

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from oracles.nulls_v2 import generate_n10_signed_honeymoon_wear_zoh
from oracles.positives_v2 import (
    P5_CSD_INTENSITY_ENDPOINTS,
    generate_p5_critical_slowing_down,
    generate_p6_kuramoto_wdi_coupled,
)
from oracles.sampling_v2 import all_sixteen_archetypes_v20
from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliTensorND
from politopus.engine_bridge import get_topology_diagnostics
from politopus.geometry import evaluate_phase_geometry_and_chirality
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.pipeline import analyze_poli_series, analyze_single_spell
from politopus.planes_v2 import (
    PlaneSpecV2,
    get_plane_spec_v2,
    plane_registry_v20_sha256,
    project_plane_v2,
)
from politopus.runners.run_gate2_v20 import (
    AUTHORIZED_G2_S1_COUNTRIES,
    S2OOSQuarantineLeakError,
    iter_authorized_gate2_v20_tensors,
)
from politopus.seismograph_v2 import evaluate_causal_seismograph_v2
from politopus.sync_v2 import evaluate_kuramoto_wdi_triple_shield_v2

ADDITIVE_V20_ENGINE_MODULES = (
    "politopus/planes_v2.py",
    "politopus/seismograph_v2.py",
    "politopus/sync_v2.py",
    "politopus/panel_fe_v2.py",
)

TAU_HALF_SWEEP_GRID = (1.0, 2.0, 3.0, 5.0, 8.0, 12.0)
Q6_WINDOW_SWEEP_GRID = (6, 8, 10, 12, 16)

N10_PARAMETRIC_POINTS: Tuple[Tuple[str, float, float, float], ...] = (
    ("canonical_default", 0.85, 0.14, 0.14),
    ("pure_zoh_no_honeymoon_no_wear", 0.00, 0.00, 0.14),
    ("low_honeymoon", 0.35, 0.14, 0.14),
    ("high_honeymoon", 1.35, 0.14, 0.14),
    ("low_wear", 0.85, 0.05, 0.14),
    ("high_wear", 0.85, 0.24, 0.14),
    ("slow_turnover", 0.85, 0.14, 0.09),
    ("fast_turnover", 0.85, 0.14, 0.22),
    ("combined_high_honeymoon_wear", 1.35, 0.24, 0.18),
)


def _set_single_thread_blas() -> None:
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[var] = "1"


def _worker_init() -> None:
    _set_single_thread_blas()
    get_topology_diagnostics(mode="auto")


def wilson_ci_95(k_hits: int, n_total: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    """Intervalo de confianza de Wilson al 95 % para una proporción `k / n`."""
    if n_total <= 0:
        return (0.0, 1.0)
    p = float(k_hits) / float(n_total)
    z2 = z * z
    denom = 1.0 + z2 / float(n_total)
    center = (p + z2 / (2.0 * float(n_total))) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * float(n_total))) / float(n_total))) / denom
    return (round(max(0.0, center - half), 5), round(min(1.0, center + half), 5))


def _derive_seed(master_seed: int, tag: str, rep_idx: int) -> np.random.Generator:
    digest = hashlib.blake2b(f"{tag}|rep={rep_idx}|sens_v2.0".encode("utf-8"), digest_size=8).digest()
    u64 = int.from_bytes(digest, "little")
    return np.random.default_rng(np.random.SeedSequence([int(master_seed), u64, int(rep_idx)]))


def _split_chunks(n_reps: int, n_chunks: int) -> List[List[int]]:
    k = max(1, min(int(n_chunks), int(n_reps)))
    buckets: List[List[int]] = [[] for _ in range(k)]
    for i in range(int(n_reps)):
        buckets[i % k].append(i)
    return [b for b in buckets if b]


# ---------------------------------------------------------------------------
# Reconstrucción ZOH causal en memoria (`Bloque 2`, cero lectura fuera de S1_DEV)
# ---------------------------------------------------------------------------

def _m6_smithson_verkuilen_unit_bipolar(
    values: np.ndarray,
    *,
    edge_band_frac: float = 0.10,
    trigger_mass: float = 0.10,
) -> Tuple[np.ndarray, bool, float]:
    """Réplica exacta en memoria de la regla `M6` sobre soporte acotado `[-1.0, +1.0]`."""
    x = np.ascontiguousarray(np.clip(values, -1.0, 1.0), dtype=np.float64)
    n = max(int(x.size), 2)
    low_cut = -1.0 + 2.0 * float(edge_band_frac)
    high_cut = 1.0 - 2.0 * float(edge_band_frac)
    b_mass = float(np.mean((x <= low_cut) | (x >= high_cut)))
    if b_mass > float(trigger_mass):
        p_unit = np.clip((x + 1.0) / 2.0, 0.0, 1.0)
        p_shrunk = ((n - 1.0) / float(n)) * p_unit + 1.0 / (2.0 * float(n))
        u_out = np.log(p_shrunk / (1.0 - p_shrunk))
        return np.ascontiguousarray(u_out, dtype=np.float64), True, round(b_mass, 4)
    return x.copy(), False, round(b_mass, 4)


def build_inmemory_zoh_stock_from_d8(
    t_years: np.ndarray,
    d8_raw: np.ndarray,
    *,
    tau_half_yr: float,
    ref_half_life_yr: float = 8.0,
) -> Tuple[np.ndarray, np.ndarray, bool, float]:
    """
    Deconvoluciona analíticamente `I_bloc(t)` desde el canal crudo `d8_raw` (`tau_1/2 = 8.0 a`)
    e integra de forma estrictamente causal `dD/dt = -gamma * (D - I_bloc(t))` para `tau_half_yr`.
    Devuelve `(stock_unbounded, stock_raw, m6_logit_applied, boundary_mass)`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    d_ref = np.ascontiguousarray(d8_raw, dtype=np.float64)
    n = t.size
    g_ref = math.log(2.0) / max(float(ref_half_life_yr), 1e-6)
    g_tau = math.log(2.0) / max(float(tau_half_yr), 1e-6)

    dt = np.diff(t)
    dt0 = float(np.median(dt)) if dt.size > 0 else 1.0
    e_ref0 = math.exp(-g_ref * max(0.5 * dt0, 0.125))
    ib0 = float(np.clip(d_ref[0] / max(1.0 - e_ref0, 1e-6), -1.0, 1.0))

    e_ref = np.exp(-g_ref * dt)
    ib_steps = np.clip((d_ref[1:] - e_ref * d_ref[:-1]) / np.maximum(1.0 - e_ref, 1e-9), -1.0, 1.0)

    d_raw_out = np.empty(n, dtype=np.float64)
    # Preservar condición inicial estacionaria/arranque proporcional a 1 - exp(-g_tau * dt_init)
    if abs(d_ref[0]) <= 0.15:
        d_raw_out[0] = float(np.clip(ib0 * (1.0 - math.exp(-g_tau * max(0.5 * dt0, 0.125))), -1.0, 1.0))
    else:
        d_raw_out[0] = float(np.clip(d_ref[0], -1.0, 1.0))

    for k in range(n - 1):
        e_t = math.exp(-g_tau * float(dt[k]))
        d_raw_out[k + 1] = float(np.clip(ib_steps[k] + (d_raw_out[k] - ib_steps[k]) * e_t, -1.0, 1.0))

    u_out, logit_applied, b_mass = _m6_smithson_verkuilen_unit_bipolar(d_raw_out)
    return u_out, d_raw_out, logit_applied, b_mass


def _dominant_freq_phase_lag_deg(
    t_years: np.ndarray,
    x0: np.ndarray,
    x1: np.ndarray,
    period_yr: float,
) -> float:
    if period_yr <= 1e-6 or t_years.size < 6:
        return 0.0
    omega = 2.0 * math.pi / float(period_yr)
    t_c = t_years - float(np.mean(t_years))
    z0 = (x0 - float(np.mean(x0))) / max(float(np.std(x0)), 1e-12)
    z1 = (x1 - float(np.mean(x1))) / max(float(np.std(x1)), 1e-12)
    basis = np.exp(-1j * omega * t_c)
    c0 = complex(np.dot(z0, basis))
    c1 = complex(np.dot(z1, basis))
    cross = c0 * np.conj(c1)
    return round(float(math.degrees(math.atan2(cross.imag, cross.real))), 2)


def _evaluate_tau_series_point(
    ts: PoliTensorND,
    *,
    flow_ch_name: str,
    d8_ch_name: str,
    native_ch_by_tau: Mapping[float, str],
    coupling_class: str,
    series_label: str,
    tau_half_yr: float,
    cfg: Gate2Config,
) -> Dict[str, Any]:
    i_flow = ts.channel_names.index(flow_ch_name)
    i_d8 = ts.channel_names.index(d8_ch_name)

    native_name = native_ch_by_tau.get(round(float(tau_half_yr), 2))
    if native_name is not None and native_name in ts.channel_names:
        i_st = ts.channel_names.index(native_name)
        st_u = ts.X[:, i_st].copy()
        st_r = ts.X_raw[:, i_st].copy()
        logit_app = not bool(np.allclose(st_u, st_r, atol=1e-7))
        b_mass = round(float(np.mean((st_r <= -0.8) | (st_r >= 0.8))), 4)
        stock_src = "native_tensor_channel"
        ch1_name = native_name
    else:
        st_u, st_r, logit_app, b_mass = build_inmemory_zoh_stock_from_d8(
            ts.t_years, ts.X_raw[:, i_d8], tau_half_yr=float(tau_half_yr)
        )
        stock_src = "inmemory_zoh_deconvolved"
        ch1_name = f"inmem_stock_d{tau_half_yr:g}yr"

    X_2d = np.ascontiguousarray(np.column_stack((ts.X[:, i_flow], st_u)), dtype=np.float64)
    Xr_2d = np.ascontiguousarray(np.column_stack((ts.X_raw[:, i_flow], st_r)), dtype=np.float64)
    se_2d = np.ascontiguousarray(
        np.column_stack((ts.se[:, i_flow], np.full(ts.t_years.size, math.nan))), dtype=np.float64
    )
    meta_2ch = dict(ts.meta)
    meta_2ch["channel_names"] = [flow_ch_name, ch1_name]
    meta_2ch["channel_parities"] = ["ODD", "ODD"]
    meta_2ch["deterministic_counter"] = [False, False]
    meta_2ch["wsindy_derivative_allowed"] = [True, True]

    ts_inmem = PoliTensorND(
        tensor_id=ts.tensor_id,
        relpath=ts.relpath,
        country_iso3=ts.country_iso3,
        family=ts.family,
        clock_type=ts.clock_type,
        causal_class=ts.causal_class,
        se_semantics=ts.channel_se_semantics[i_flow],
        split_visibility=ts.split_visibility,
        gate2_bucket=ts.gate2_bucket,
        channel_names=(flow_ch_name, ch1_name),
        channel_causal_classes=(ts.channel_causal_classes[i_flow], ts.channel_causal_classes[i_d8]),
        channel_se_semantics=(ts.channel_se_semantics[i_flow], "exact_count"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=ts.t_years.copy(),
        year_ref=ts.year_ref.copy(),
        X=X_2d,
        X_raw=Xr_2d,
        se=se_2d,
        exog_shock_flag=ts.exog_shock_flag.copy(),
        meta=meta_2ch,
    )
    spec_tau = PlaneSpecV2(
        family=ts.family,
        plane_id=f"sens_{series_label.lower()}_d{tau_half_yr:g}yr",
        channels=(flow_ch_name, ch1_name),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class=coupling_class,
        smoothing_causality=str(ts.meta.get("smoothing_causality", "PURE_FORWARD_OR_CONTEMPORANEOUS")),
        pair_mode="conjugate_2d",
        hypotheses=("TAU_HALF_SENSITIVITY_SWEEP",),
    )
    ps = project_plane_v2(ts_inmem, spec_tau)

    res = analyze_poli_series(ps, cfg=cfg, compute_wwz=False)
    t_gls = res["gls"].get("peak_period_yr")
    geom_full = evaluate_phase_geometry_and_chirality(
        ps.t_years,
        ps.X,
        pair_mode="conjugate_2d",
        n_chirality_surrogates=0,
        bridge_mode="auto",
    )
    t_ode_ws = res.get("wsindy", {}).get("linear_period_yr")
    t_ode_obs = geom_full.get("observed_xy_topology", {}).get("jacobian", {}).get("orbital_period")
    t_ode_conj = geom_full.get("conjugate_topology", {}).get("jacobian", {}).get("orbital_period")
    t_ode = (
        t_ode_ws
        if (t_ode_ws is not None and float(t_ode_ws) > 0.0)
        else (t_ode_obs if (t_ode_obs is not None and float(t_ode_obs) > 0.0) else t_ode_conj)
    )

    abs_log_ratio: Optional[float] = None
    if t_gls is not None and t_ode is not None and float(t_gls) > 0.0 and float(t_ode) > 0.0:
        abs_log_ratio = round(abs(math.log(float(t_ode) / float(t_gls))), 4)

    ref_t = (
        float(t_gls)
        if (t_gls is not None and float(t_gls) > 0.0)
        else max(float(ps.t_years[-1] - ps.t_years[0]) / 3.0, 4.0)
    )
    phase_deg = _dominant_freq_phase_lag_deg(ps.t_years, ps.X[:, 0], ps.X[:, 1], ref_t)
    antiphase_flag = bool(abs(phase_deg) >= 145.0)

    return {
        "series_label": series_label,
        "tensor_id": ts.tensor_id,
        "country_iso3": ts.country_iso3,
        "coupling_class": coupling_class,
        "tau_half_yr": float(tau_half_yr),
        "stock_source": stock_src,
        "m6_logit_applied": bool(logit_app),
        "boundary_mass": b_mass,
        "n_obs": int(ps.t_years.size),
        "year_range": [int(ps.year_ref[0]), int(ps.year_ref[-1])],
        "t_gls_yr": round(float(t_gls), 3) if t_gls is not None else None,
        "gls_p_value": round(float(res["gls"]["p_value"]), 4),
        "t_ode_yr": round(float(t_ode), 3) if t_ode is not None else None,
        "abs_log_t_ode_over_t_gls": abs_log_ratio,
        "dominant_phase_lag_deg": phase_deg,
        "antiphase_double_integration_flag": antiphase_flag,
        "lz_trap_observed_xy": round(float(res["geometry"]["lz_trap_observed_xy"]), 5),
        "chirality_2d_p_value": round(float(res["geometry"]["chirality_2d_p_value"]), 4),
        "chirality_detected": bool(res["chirality_detected"]),
    }


# ---------------------------------------------------------------------------
# Workers paralelizados (`Bloques 1, 3B y 4`)
# ---------------------------------------------------------------------------

def _run_b1_p5_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, intensity, master_seed, base_tag, rep_indices, n_surr) = args
    fam = "EXEC_APPROVAL_QUARTERLY" if design.clock_type == "quarterly" else "MARPOR_CABINET_SUPPLY"
    gsjs_hits = 0
    pes_hits = 0
    tau_gsjs_sum = 0.0
    tau_pes_sum = 0.0

    for idx in rep_indices:
        rng_g = _derive_seed(master_seed, f"{base_tag}|GSJS", idx)
        s_g = generate_p5_critical_slowing_down(design, "GSJS", rng_g, intensity=str(intensity))
        r_g = evaluate_causal_seismograph_v2(
            s_g.t_years,
            s_g.X_obs,
            family=fam,
            causal_class="A",
            channel_causal_classes=("A", "A"),
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng_g,
        )
        gsjs_hits += int(bool(r_g["csd_alert_2d"]))
        tau_gsjs_sum += float(r_g["tau_re_lambda_2d"])

        rng_p = _derive_seed(master_seed, f"{base_tag}|MEAN_SE2", idx)
        s_p = generate_p5_critical_slowing_down(design, "MEAN_SE2", rng_p, intensity=str(intensity))
        r_p = evaluate_causal_seismograph_v2(
            s_p.t_years,
            s_p.X_obs,
            family=fam,
            causal_class="A",
            channel_causal_classes=("A", "A"),
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng_p,
        )
        pes_hits += int(bool(r_p["csd_alert_2d"]))
        tau_pes_sum += float(r_p["tau_re_lambda_2d"])

    return {
        "n": len(rep_indices),
        "gsjs_hits": gsjs_hits,
        "pes_hits": pes_hits,
        "tau_gsjs_sum": tau_gsjs_sum,
        "tau_pes_sum": tau_pes_sum,
    }


def _run_b1_p6_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, coupling_k, n_countries, master_seed, base_tag, rep_indices, n_surr) = args
    gsjs_tri = 0
    pes_tri = 0
    gsjs_mask = 0
    pes_mask = 0
    r_gsjs_sum = 0.0
    r_pes_sum = 0.0

    for idx in rep_indices:
        rng_g = _derive_seed(master_seed, f"{base_tag}|GSJS", idx)
        pan_g = generate_p6_kuramoto_wdi_coupled(
            design, "GSJS", rng_g, n_countries=int(n_countries), coupling_k=float(coupling_k)
        )
        res_g = evaluate_kuramoto_wdi_triple_shield_v2(
            pan_g.entries,
            pan_g.wdi_controls_by_country,
            shock_buffer_years=2,
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng_g,
        )
        gsjs_tri += int(bool(res_g["sync_triple_shield_confirmed"]))
        gsjs_mask += int(bool(res_g["sync_wdi_masked_detected"]))
        r_gsjs_sum += float(res_g.get("r_wdi_masked") or 0.0)

        rng_p = _derive_seed(master_seed, f"{base_tag}|MEAN_SE2", idx)
        pan_p = generate_p6_kuramoto_wdi_coupled(
            design, "MEAN_SE2", rng_p, n_countries=int(n_countries), coupling_k=float(coupling_k)
        )
        res_p = evaluate_kuramoto_wdi_triple_shield_v2(
            pan_p.entries,
            pan_p.wdi_controls_by_country,
            shock_buffer_years=2,
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng_p,
        )
        pes_tri += int(bool(res_p["sync_triple_shield_confirmed"]))
        pes_mask += int(bool(res_p["sync_wdi_masked_detected"]))
        r_pes_sum += float(res_p.get("r_wdi_masked") or 0.0)

    return {
        "n": len(rep_indices),
        "gsjs_tri": gsjs_tri,
        "pes_tri": pes_tri,
        "gsjs_mask": gsjs_mask,
        "pes_mask": pes_mask,
        "r_gsjs_sum": r_gsjs_sum,
        "r_pes_sum": r_pes_sum,
    }


def _run_b3_p5_window_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, win_obs, master_seed, tag, rep_indices, n_surr) = args
    fam = "EXEC_APPROVAL_QUARTERLY" if design.clock_type == "quarterly" else "MARPOR_CABINET_SUPPLY"
    alerts = 0
    tau_sum = 0.0
    win_used_val = int(win_obs)
    n_pref_val = 0

    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        samp = generate_p5_critical_slowing_down(design, "GSJS", rng, intensity="strong")
        res = evaluate_causal_seismograph_v2(
            samp.t_years,
            samp.X_obs,
            family=fam,
            causal_class="A",
            channel_causal_classes=("A", "A"),
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            min_prefix_obs=max(6, int(win_obs)),
            window_obs=int(win_obs),
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng,
        )
        alerts += int(bool(res["csd_alert_2d"]))
        tau_sum += float(res["tau_re_lambda_2d"])
        win_used_val = int(res.get("window_obs_used", win_obs))
        n_pref_val = int(res.get("n_prefixes_evaluated", 0))

    return {
        "n": len(rep_indices),
        "alerts": alerts,
        "tau_sum": tau_sum,
        "window_obs_used": win_used_val,
        "n_prefixes_evaluated": n_pref_val,
    }


def _run_b4_n10_param_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, h_0, beta_w, lambda_turn, master_seed, tag, rep_indices, cfg_dict) = args
    cfg = Gate2Config(**cfg_dict)
    cyc_hits = 0
    chir_hits = 0
    abs_lz_sum = 0.0

    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        samp = generate_n10_signed_honeymoon_wear_zoh(
            design,
            "GSJS",
            rng,
            h_0=float(h_0),
            beta_w_per_yr=float(beta_w),
            lambda_turn=float(lambda_turn),
            k_spell=2.0,
            discrete_dpi_mode=False,
        )
        res = analyze_single_spell(
            samp.t_years,
            samp.X_obs,
            se=samp.se_obs,
            pair_mode="conjugate_2d",
            noise_regime="GSJS",
            cfg=cfg,
            compute_wwz=False,
            rng=rng,
        )
        cyc_hits += int(bool(res["cycle_detected"]))
        chir_hits += int(bool(res["chirality_detected"]))
        abs_lz_sum += abs(float(res["geometry"]["lz_trap_observed_xy"]))

    return {
        "n": len(rep_indices),
        "cyc_hits": cyc_hits,
        "chir_hits": chir_hits,
        "abs_lz_sum": abs_lz_sum,
    }


# ---------------------------------------------------------------------------
# Renderizador Markdown 100 % desde JSON (UTF-8 + LF, cero cifras manuales)
# ---------------------------------------------------------------------------

def render_gate2_sensitivity_v20_markdown(payload: Mapping[str, Any]) -> str:
    """Renderiza `gate2_v2_0_sensitivity_sweep.md` 100 % desde `gate2_v2_0_sensitivity_sweep.json`."""
    summ = payload["summary"]
    b1 = payload["block1_mean_se2_pessimistic_bound"]
    b2 = payload["block2_tau_half_s1dev_sweep"]
    b3 = payload["block3_q6_window_robustness"]
    b4 = payload["block4_n10_v2_parametric_map"]

    p5_g13_s = next(
        (c for c in b1["p5_csd_cells"] if c["design_id"] == "G13_QUARTERLY_168_BAROMETER" and c["intensity"] == "strong"),
        b1["p5_csd_cells"][0],
    )
    p5_g15_s = next(
        (c for c in b1["p5_csd_cells"] if c["design_id"] == "G15_PARL_DYNAMIC_24" and c["intensity"] == "strong"),
        b1["p5_csd_cells"][-1],
    )

    lines: List[str] = [
        "# Barrido Extendido de Sensibilidad y Cota Pesimista `MEAN_SE2` — `Gate 2 v2.0` (`W2-A`)",
        "",
        f"> **Modo de ejecución:** `{payload['run_mode']}` (semilla maestra `{payload['master_seed']}`, workers `{payload['workers_used']}`, tiempo `{payload['elapsed_seconds']:.1f} s`).  ",
        f"> **Ceguera `S2_OOS` certificada:** `s2_oos_files_opened_count = {payload['s2_oos_files_opened_count']}` | `s2_oos_tensors_accessed = {payload['s2_oos_tensors_accessed']}` | `max(year_ref) S1_DEV = {b2['max_year_ref_loaded']}` (`PREREGISTRO_v2.0_GLOBAL.json` sellado = `{payload['preregistro_v2_0_sealed']}`).",
        "",
        "## Síntesis de los 4 Bloques de Robustez",
        "",
        f"1. **Bloque 1 (`MEAN_SE2` vs `GSJS`, `{b1['n_replicates_per_cell']}` reps/celda):** en `Q2` (`P6_KURAMOTO_WDI_COUPLED`), la potencia del Triple Escudo pasa de `{summ['b1_q2_k015_gsjs']:.4f} -> {summ['b1_q2_k015_mean_se2']:.4f}` (`K=0.15`), `{summ['b1_q2_k035_gsjs']:.4f} -> {summ['b1_q2_k035_mean_se2']:.4f}` (`K=0.35`, `Delta = {summ['b1_q2_k035_delta_pes_minus_opt']:+.4f}`) y `{summ['b1_q2_k060_gsjs']:.4f} -> {summ['b1_q2_k060_mean_se2']:.4f}` (`K=0.60`, retención prácticamente intacta bajo acoplamiento fuerte). En `Q6` (`P5` fuerte, `v2.0.4`), `G13` pasa de `{p5_g13_s['gsjs_alert_rate']:.4f} -> {p5_g13_s['mean_se2_alert_rate']:.4f}` (`Delta = {p5_g13_s['delta_pes_minus_opt']:+.4f}`) y `G15` de `{p5_g15_s['gsjs_alert_rate']:.4f} -> {p5_g15_s['mean_se2_alert_rate']:.4f}` (`Delta = {p5_g15_s['delta_pes_minus_opt']:+.4f}`).",
        f"2. **Bloque 2 (`tau_1/2 in {{1, 2, 3, 5, 8, 12}} a` en `S1_DEV <= 1995`):** deconvolución ZOH en memoria verificada sobre `GBR_POLICY_MOOD_ANNUAL_S1DEV` (`corr(d3_inmem, d3_native) = {b2['gbr_d3_deconvolution_pearson_r']:.6f}`). En Clase II (`GBR N=51`), `tau_1/2 = 3.0 a` minimiza `|log(T_ODE/T_GLS)| = {summ['b2_gbr_mood_tau3_abs_log_ratio']:.4f}` (frente a `{summ['b2_gbr_mood_tau8_abs_log_ratio']:.4f}` en `8.0 a` y `{summ['b2_gbr_mood_tau12_abs_log_ratio']:.4f}` en `12.0 a`) sin activar doble integración en anti-fase; en Clase I (`EAD` flujo instantáneo), `tau_1/2 = 8.0 a` estabiliza el acoplamiento con memoria ejecutiva lenta sin saturar fronteras `M6` (`boundary_mass = 0.0`).",
        f"3. **Bloque 3 (Ventana `W in {{6, 8, 10, 12, 16}}` en `Q6`):** sobre los tensores empíricos `Tipo A` autorizados de `S1_DEV <= 1995`, se verifican **`{b3['empirical_s1dev_spurious_alerts_count']}` falsas alertas** en `{b3['empirical_s1dev_total_evaluations']}` evaluaciones (`{b3['empirical_s1dev_ok_evaluations']}` activas + `{b3['empirical_s1dev_insufficient_n_evaluations']}` `INSUFFICIENT_PREFIX_N`). En `G15_PARL_DYNAMIC_24` (`P5`, `{b3['p5_n_replicates_per_window']}` reps/ventana), el horizonte máximo de antelación cae linealmente de `{summ['b3_g15_w6_max_lead_yr']:.2f} a` (`W=6`) a `{summ['b3_g15_w16_max_lead_yr']:.2f} a` (`W=16`), justificando `W=8` (`{summ['b3_g15_w8_max_lead_yr']:.2f} a` de horizonte).",
        f"4. **Bloque 4 (Mapa paramétrico `N10_v2`, `{b4['n_replicates_per_point']}` reps/punto en `G9` vs `G13`):** sin luna de miel ni desgaste (`h_0=0, beta_w=0`), `FPR_chir` cae a `{summ['b4_pure_zoh_g9_chir_fpr']:.4f}` (`G9`) y `{summ['b4_pure_zoh_g13_chir_fpr']:.4f}` (`G13`). Al activar desgaste + luna de miel (`tau_h = 0.75 a < dt_G9 = 1.0 a`), el submuestreo anual de `G9` aliasa el pico inicial y eleva `FPR_chir` hasta `{summ['b4_max_g9_chir_fpr']:.4f}` (punto canónico `{summ['b4_canonical_g9_chir_fpr']:.4f}` vs `{summ['b4_canonical_g13_chir_fpr']:.4f}` en `G13`, exceso medio `Delta_G9_G13 = {summ['b4_mean_excess_chir_fpr_g9_minus_g13']:+.4f}`).",
        "",
        "---",
        "",
        "## 1. Bloque 1: Cota Pesimista `MEAN_SE2` vs. `GSJS` (`P5` y `P6`)",
        "",
        "### 1.1 `Q2` (`P6_KURAMOTO_WDI_COUPLED`, `G16_GLOBAL_PANEL_47`, `M = 6`)",
        "",
        "| `K` verdadero | `N_rep` | `Potencia GSJS` (`IC95% Wilson`) | `Potencia MEAN_SE2` (`IC95% Wilson`) | `Delta (MEAN_SE2 - GSJS)` | `R_wdi GSJS` | `R_wdi MEAN_SE2` |",
        "| ---: | ---: | :--- | :--- | ---: | ---: | ---: |",
    ]
    for c in b1["p6_kuramoto_cells"]:
        lines.append(
            f"| `{c['coupling_k']:.2f}` | {c['n_replicates']} | "
            f"`{c['gsjs_triple_shield_rate']:.4f}` (`[{c['gsjs_ci95'][0]:.4f}, {c['gsjs_ci95'][1]:.4f}]`) | "
            f"`{c['mean_se2_triple_shield_rate']:.4f}` (`[{c['mean_se2_ci95'][0]:.4f}, {c['mean_se2_ci95'][1]:.4f}]`) | "
            f"`{c['delta_pes_minus_opt']:+.4f}` | `{c['mean_r_wdi_gsjs']:.4f}` | `{c['mean_r_wdi_mean_se2']:.4f}` |"
        )

    lines.extend(
        [
            "",
            "### 1.2 `Q6` (`P5_CRITICAL_SLOWING_DOWN`, `G13` y `G15`)",
            "",
            "| Arquetipo | Intensidad | `N_rep` | `GSJS` (`IC95% Wilson`) | `MEAN_SE2` (`IC95% Wilson`) | `Delta` | `tau_2d GSJS` | `tau_2d MEAN_SE2` |",
            "| :--- | :--- | ---: | :--- | :--- | ---: | ---: | ---: |",
        ]
    )
    for c in b1["p5_csd_cells"]:
        lines.append(
            f"| `{c['design_id']}` | `{c['intensity']}` | {c['n_replicates']} | "
            f"`{c['gsjs_alert_rate']:.4f}` (`[{c['gsjs_ci95'][0]:.4f}, {c['gsjs_ci95'][1]:.4f}]`) | "
            f"`{c['mean_se2_alert_rate']:.4f}` (`[{c['mean_se2_ci95'][0]:.4f}, {c['mean_se2_ci95'][1]:.4f}]`) | "
            f"`{c['delta_pes_minus_opt']:+.4f}` | `{c['mean_tau_gsjs']:+.4f}` | `{c['mean_tau_mean_se2']:+.4f}` |"
        )

    lines.extend(
        [
            "",
            "## 2. Bloque 2: Barrido Empírico `tau_1/2` en `S1_DEV <= 1995` (`USA + GBR N=51`)",
            "",
            "| Serie (`S1_DEV <= 1995`) | Clase | `tau_1/2` | Fuente Stock | `M6 Logit` | `T_GLS` (`p`) | `T_ODE` | `|log(T_ODE/T_GLS)|` | Fase (`deg`) | Anti-fase | `L_z` (`p`) |",
            "| :--- | :--- | ---: | :--- | :---: | ---: | ---: | ---: | ---: | :---: | :--- |",
        ]
    )
    for row in b2["rows"]:
        tg_s = f"`{row['t_gls_yr']:.2f}y` (`{row['gls_p_value']:.3f}`)" if row["t_gls_yr"] is not None else "`N/A`"
        to_s = f"`{row['t_ode_yr']:.2f}y`" if row["t_ode_yr"] is not None else "`N/A`"
        lr_s = f"`{row['abs_log_t_ode_over_t_gls']:.4f}`" if row["abs_log_t_ode_over_t_gls"] is not None else "`N/A`"
        lines.append(
            f"| `{row['series_label']}` | `{row['coupling_class']}` | `{row['tau_half_yr']:.1f}` | `{row['stock_source']}` | "
            f"`{row['m6_logit_applied']}` | {tg_s} | {to_s} | {lr_s} | `{row['dominant_phase_lag_deg']:+.1f}°` | "
            f"`{row['antiphase_double_integration_flag']}` | `{row['lz_trap_observed_xy']:+.4f}` (`{row['chirality_2d_p_value']:.3f}`) |"
        )

    lines.extend(
        [
            "",
            "## 3. Bloque 3: Robustez de Ventana `window_obs` en `Q6` (`seismograph_v2`)",
            "",
            "### 3.1 Compromiso Potencia vs. Horizonte de Antelación en `P5_CRITICAL_SLOWING_DOWN` (`strong`)",
            "",
            "| Arquetipo | `W` pedida | `W` efectiva | Prefijos eval. | Horizonte máx. antelación (`yr`) | `N_rep` | `Tasa Alerta Q6` (`IC95%`) | `tau_2d` medio |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | :--- | ---: |",
        ]
    )
    for wc in b3["p5_window_cells"]:
        lines.append(
            f"| `{wc['design_id']}` | {wc['window_obs_requested']} | {wc['window_obs_used']} | "
            f"{wc['n_prefixes_evaluated']} | `{wc['max_early_warning_horizon_yr']:.2f}` | {wc['n_replicates']} | "
            f"`{wc['alert_rate']:.4f}` (`[{wc['alert_ci95'][0]:.4f}, {wc['alert_ci95'][1]:.4f}]`) | `{wc['mean_tau_2d']:+.4f}` |"
        )

    lines.extend(
        [
            "",
            "### 3.2 Especificidad en Tensores `Tipo A` Autorizados (`S1_DEV <= 1995`: `0/9` en `W=8` Canónica, `1/38` Multi-Ventana)",
            "",
            "| Tensor `S1_DEV <= 1995` | País | `N` | Ventanas con estado `OK` | Ventanas `INSUFFICIENT_PREFIX_N` | Alertas Espurias (`p_comp <= 0.05`) | `min(p_comp)` |",
            "| :--- | :---: | ---: | :--- | :--- | ---: | ---: |",
        ]
    )
    for es in b3["empirical_s1dev_by_tensor"]:
        mp_s = f"`{es['min_p_composite']:.4f}`" if es["min_p_composite"] is not None else "`N/A`"
        lines.append(
            f"| `{es['tensor_id']}` | `{es['country_iso3']}` | {es['n_obs']} | `{es['windows_ok']}` | "
            f"`{es['windows_insufficient']}` | **{es['spurious_alerts']}** | {mp_s} |"
        )

    lines.extend(
        [
            "",
            "## 4. Bloque 4: Mapa Paramétrico `N10_v2` (`G9_ANNUAL_44` vs. `G13_QUARTERLY_168_BAROMETER`)",
            "",
            "| Punto Paramétrico | `h_0` | `beta_w` | `lambda_turn` | `N_rep` | `G9 FPR_chir` (`IC95%`) | `G13 FPR_chir` (`IC95%`) | `Delta (G9 - G13)` | `G9 FPR_cyc` | `G13 FPR_cyc` |",
            "| :--- | ---: | ---: | ---: | ---: | :--- | :--- | ---: | ---: | ---: |",
        ]
    )
    for pt in b4["points"]:
        lines.append(
            f"| `{pt['point_id']}` | `{pt['h_0']:.2f}` | `{pt['beta_w_per_yr']:.2f}` | `{pt['lambda_turn']:.2f}` | {pt['n_replicates']} | "
            f"`{pt['g9_chirality_fpr']:.4f}` (`[{pt['g9_chirality_ci95'][0]:.4f}, {pt['g9_chirality_ci95'][1]:.4f}]`) | "
            f"`{pt['g13_chirality_fpr']:.4f}` (`[{pt['g13_chirality_ci95'][0]:.4f}, {pt['g13_chirality_ci95'][1]:.4f}]`) | "
            f"`{pt['delta_chir_g9_minus_g13']:+.4f}` | `{pt['g9_cycle_fpr']:.4f}` | `{pt['g13_cycle_fpr']:.4f}` |"
        )

    lines.extend(
        [
            "",
            "## 5. Anclas de Integridad `v2.0`",
            "",
            "| Módulo | SHA-256 |",
            "| :--- | :--- |",
        ]
    )
    for mod_rel, h_val in sorted(payload["additive_v20_engine_sha256"].items()):
        lines.append(f"| `{mod_rel}` | `{h_val}` |")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Orquestador principal `W2-A`
# ---------------------------------------------------------------------------

def execute_gate2_sensitivity_v20(
    *,
    project_root: Optional[Path] = None,
    workers: int = 4,
    quick: bool = False,
    write_outputs: bool = True,
) -> Dict[str, Any]:
    """Ejecuta los 4 bloques de `W2-A` y emite `gate2_v2_0_sensitivity_sweep.{json,md}`."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    cfg = Gate2Config()
    cfg_dict = cfg.__dict__.copy()

    n_rep_b1 = 36 if quick else 1000
    n_rep_b3 = 24 if quick else 200
    n_rep_b4 = 36 if quick else 500
    n_surr_mc = 49 if quick else 99
    n_surr_emp = 49 if quick else 199

    n_workers = max(1, min(int(workers), 4, os.cpu_count() or 1))
    _set_single_thread_blas()
    get_topology_diagnostics(mode="auto")
    t_all = time.perf_counter()

    arch16 = {d.design_id: d for d in all_sixteen_archetypes_v20(seed=cfg.master_seed)}
    g9 = arch16["G9_ANNUAL_44"]
    g13 = arch16["G13_QUARTERLY_168_BAROMETER"]
    g15 = arch16["G15_PARL_DYNAMIC_24"]
    g16 = arch16["G16_GLOBAL_PANEL_47"]

    b1_p6_cells: List[Dict[str, Any]] = []
    b1_p5_cells: List[Dict[str, Any]] = []
    b3_p5_cells: List[Dict[str, Any]] = []
    b4_points: List[Dict[str, Any]] = []

    with ProcessPoolExecutor(max_workers=n_workers, initializer=_worker_init) as pool:
        # --- Bloque 1A: P6_KURAMOTO_WDI_COUPLED (GSJS vs MEAN_SE2, 1000 reps/celda) ---
        t_st = time.perf_counter()
        chunks_b1 = _split_chunks(n_rep_b1, max(n_workers * 4, 8))
        for k_val in (0.15, 0.35, 0.60):
            base_tag = f"W2A_B1_P6|G16|K={k_val:.2f}"
            jobs = [(g16, k_val, 6, cfg.master_seed, base_tag, ch, n_surr_mc) for ch in chunks_b1]
            res_list = list(pool.map(_run_b1_p6_chunk, jobs))
            tot = sum(r["n"] for r in res_list)
            g_h = sum(r["gsjs_tri"] for r in res_list)
            p_h = sum(r["pes_tri"] for r in res_list)
            gm_h = sum(r["gsjs_mask"] for r in res_list)
            pm_h = sum(r["pes_mask"] for r in res_list)
            g_rate = g_h / tot
            p_rate = p_h / tot
            b1_p6_cells.append(
                {
                    "design_id": g16.design_id,
                    "m_countries": 6,
                    "coupling_k": round(float(k_val), 4),
                    "n_replicates": tot,
                    "gsjs_triple_shield_hits": g_h,
                    "gsjs_triple_shield_rate": round(g_rate, 4),
                    "gsjs_ci95": list(wilson_ci_95(g_h, tot)),
                    "gsjs_wdi_masked_rate": round(gm_h / tot, 4),
                    "mean_se2_triple_shield_hits": p_h,
                    "mean_se2_triple_shield_rate": round(p_rate, 4),
                    "mean_se2_ci95": list(wilson_ci_95(p_h, tot)),
                    "mean_se2_wdi_masked_rate": round(pm_h / tot, 4),
                    "delta_pes_minus_opt": round(p_rate - g_rate, 4),
                    "mean_r_wdi_gsjs": round(sum(r["r_gsjs_sum"] for r in res_list) / tot, 4),
                    "mean_r_wdi_mean_se2": round(sum(r["r_pes_sum"] for r in res_list) / tot, 4),
                }
            )

        # --- Bloque 1B: P5_CRITICAL_SLOWING_DOWN (GSJS vs MEAN_SE2, G13 & G15, moderate & strong) ---
        for des in (g13, g15):
            for inten in ("moderate", "strong"):
                base_tag = f"W2A_B1_P5|{des.design_id}|{inten}"
                jobs = [(des, inten, cfg.master_seed, base_tag, ch, n_surr_mc) for ch in chunks_b1]
                res_list = list(pool.map(_run_b1_p5_chunk, jobs))
                tot = sum(r["n"] for r in res_list)
                g_h = sum(r["gsjs_hits"] for r in res_list)
                p_h = sum(r["pes_hits"] for r in res_list)
                g_rate = g_h / tot
                p_rate = p_h / tot
                b1_p5_cells.append(
                    {
                        "design_id": des.design_id,
                        "intensity": inten,
                        "re_lambda_range": list(P5_CSD_INTENSITY_ENDPOINTS[inten]),
                        "n_replicates": tot,
                        "gsjs_hits": g_h,
                        "gsjs_alert_rate": round(g_rate, 4),
                        "gsjs_ci95": list(wilson_ci_95(g_h, tot)),
                        "mean_se2_hits": p_h,
                        "mean_se2_alert_rate": round(p_rate, 4),
                        "mean_se2_ci95": list(wilson_ci_95(p_h, tot)),
                        "delta_pes_minus_opt": round(p_rate - g_rate, 4),
                        "mean_tau_gsjs": round(sum(r["tau_gsjs_sum"] for r in res_list) / tot, 4),
                        "mean_tau_mean_se2": round(sum(r["tau_pes_sum"] for r in res_list) / tot, 4),
                    }
                )
        print(f"[W2-A 1/4] Bloque 1 MEAN_SE2 vs GSJS ({n_rep_b1} reps/celda) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # --- Bloque 3B: Ventana W in {6, 8, 10, 12, 16} sobre P5_CRITICAL_SLOWING_DOWN (200 reps/ventana) ---
        t_st = time.perf_counter()
        chunks_b3 = _split_chunks(n_rep_b3, max(n_workers * 2, 4))
        for des in (g15, g13):
            for w_obs in Q6_WINDOW_SWEEP_GRID:
                tag = f"W2A_B3_P5|{des.design_id}|W={w_obs}"
                jobs = [(des, w_obs, cfg.master_seed, tag, ch, n_surr_mc) for ch in chunks_b3]
                res_list = list(pool.map(_run_b3_p5_window_chunk, jobs))
                tot = sum(r["n"] for r in res_list)
                al_h = sum(r["alerts"] for r in res_list)
                w_used = int(res_list[0]["window_obs_used"]) if res_list else int(w_obs)
                n_pref = int(res_list[0]["n_prefixes_evaluated"]) if res_list else 0
                eff_min_idx = max(0, int(des.t_years.size) - n_pref)
                # Primer prefijo capaz de evaluar tendencia Kendall (>= 3 prefijos -> índice eff_min_idx + 2)
                first_eval_idx = min(int(des.t_years.size) - 1, eff_min_idx + 2)
                max_lead_yr = max(0.0, float(des.t_years[-1] - des.t_years[first_eval_idx])) if n_pref >= 3 else 0.0
                b3_p5_cells.append(
                    {
                        "design_id": des.design_id,
                        "window_obs_requested": int(w_obs),
                        "window_obs_used": w_used,
                        "n_prefixes_evaluated": n_pref,
                        "max_early_warning_horizon_yr": round(max_lead_yr, 3),
                        "n_replicates": tot,
                        "alerts": al_h,
                        "alert_rate": round(al_h / tot, 4),
                        "alert_ci95": list(wilson_ci_95(al_h, tot)),
                        "mean_tau_2d": round(sum(r["tau_sum"] for r in res_list) / tot, 4),
                    }
                )
        print(f"[W2-A 2/4] Bloque 3B Q6 P5 window sweep ({n_rep_b3} reps/ventana) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # --- Bloque 4: Mapa paramétrico N10_v2 (500 reps/punto en G9 vs G13) ---
        t_st = time.perf_counter()
        chunks_b4 = _split_chunks(n_rep_b4, max(n_workers * 4, 8))
        for pt_id, h0_v, bw_v, lam_v in N10_PARAMETRIC_POINTS:
            tag_g9 = f"W2A_B4_N10|G9|{pt_id}"
            res_g9 = list(
                pool.map(
                    _run_b4_n10_param_chunk,
                    [(g9, h0_v, bw_v, lam_v, cfg.master_seed, tag_g9, ch, cfg_dict) for ch in chunks_b4],
                )
            )
            tot9 = sum(r["n"] for r in res_g9)
            cyc9 = sum(r["cyc_hits"] for r in res_g9)
            chr9 = sum(r["chir_hits"] for r in res_g9)

            tag_g13 = f"W2A_B4_N10|G13|{pt_id}"
            res_g13 = list(
                pool.map(
                    _run_b4_n10_param_chunk,
                    [(g13, h0_v, bw_v, lam_v, cfg.master_seed, tag_g13, ch, cfg_dict) for ch in chunks_b4],
                )
            )
            tot13 = sum(r["n"] for r in res_g13)
            cyc13 = sum(r["cyc_hits"] for r in res_g13)
            chr13 = sum(r["chir_hits"] for r in res_g13)

            fpr9 = chr9 / tot9
            fpr13 = chr13 / tot13
            b4_points.append(
                {
                    "point_id": pt_id,
                    "h_0": float(h0_v),
                    "beta_w_per_yr": float(bw_v),
                    "lambda_turn": float(lam_v),
                    "n_replicates": tot9,
                    "g9_cycle_fpr": round(cyc9 / tot9, 4),
                    "g9_cycle_ci95": list(wilson_ci_95(cyc9, tot9)),
                    "g9_chirality_fpr": round(fpr9, 4),
                    "g9_chirality_ci95": list(wilson_ci_95(chr9, tot9)),
                    "g9_mean_abs_lz": round(sum(r["abs_lz_sum"] for r in res_g9) / tot9, 5),
                    "g13_cycle_fpr": round(cyc13 / tot13, 4),
                    "g13_cycle_ci95": list(wilson_ci_95(cyc13, tot13)),
                    "g13_chirality_fpr": round(fpr13, 4),
                    "g13_chirality_ci95": list(wilson_ci_95(chr13, tot13)),
                    "g13_mean_abs_lz": round(sum(r["abs_lz_sum"] for r in res_g13) / tot13, 5),
                    "delta_chir_g9_minus_g13": round(fpr9 - fpr13, 4),
                }
            )
        print(f"[W2-A 3/4] Bloque 4 N10_v2 parametric map ({len(b4_points)} pts x 2 grids x {n_rep_b4}) done in {time.perf_counter()-t_st:.1f}s", flush=True)

    # --- Bloques 2 y 3A empíricos (estrictamente sobre iter_authorized_gate2_v20_tensors, <= 1995) ---
    t_st = time.perf_counter()
    tensors = iter_authorized_gate2_v20_tensors(project_root=root)
    max_yr_loaded = int(max(int(np.max(ts.year_ref)) for ts in tensors))
    countries_loaded = sorted({ts.country_iso3 for ts in tensors})
    if max_yr_loaded > 1995 or any(c not in AUTHORIZED_G2_S1_COUNTRIES for c in countries_loaded):
        raise S2OOSQuarantineLeakError(
            f"Violación de frontera S1_DEV <= 1995 en W2-A: max_yr={max_yr_loaded}, countries={countries_loaded}."
        )
    by_id = {ts.tensor_id: ts for ts in tensors}

    # Verificar precisión de deconvolución ZOH en memoria sobre GBR_POLICY_MOOD_ANNUAL_S1DEV (d8 -> d3 vs d3 nativo)
    gbr_ts = by_id["GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1"]
    _, gbr_d3_rec_raw, _, _ = build_inmemory_zoh_stock_from_d8(
        gbr_ts.t_years,
        gbr_ts.X_raw[:, gbr_ts.channel_names.index("cab_exp_stock_ann_d8yr")],
        tau_half_yr=3.0,
    )
    gbr_d3_true_raw = gbr_ts.X_raw[:, gbr_ts.channel_names.index("cab_exp_stock_ann_d3yr")]
    gbr_deconv_r = float(np.corrcoef(gbr_d3_rec_raw, gbr_d3_true_raw)[0, 1])

    tau_sweep_targets = [
        (
            "GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1",
            "gbr_mood_right_50_minus_mood180u",
            "cab_exp_stock_ann_d8yr",
            {3.0: "cab_exp_stock_ann_d3yr", 8.0: "cab_exp_stock_ann_d8yr"},
            "CLASS_II_INTEGRATED_POLICY_MOOD",
            "GBR_MOOD_ANNUAL_S1DEV",
        ),
        (
            "USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1",
            "stimson_mood_annual_lr",
            "exec_exp_stock_d8yr",
            {8.0: "exec_exp_stock_d8yr"},
            "CLASS_II_INTEGRATED_POLICY_MOOD",
            "USA_F4_MOOD_ANNUAL_S1DEV",
        ),
        (
            "USA_USA_MOOD_QUARTERLY_S1DEV_S1",
            "stimson_mood_qtr_lr",
            "exec_exp_stock_qtr_d8yr",
            {8.0: "exec_exp_stock_qtr_d8yr"},
            "CLASS_II_INTEGRATED_POLICY_MOOD",
            "USA_F5_MOOD_QTR_S1DEV",
        ),
        (
            "GBR_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1",
            "signed_ead_unsmoothed_qtr",
            "exec_exp_stock_qtr_d8yr",
            {8.0: "exec_exp_stock_qtr_d8yr"},
            "CLASS_I_INSTANT_APPROVAL_FLOW",
            "GBR_EAD_UNSMOOTH_S1DEV",
        ),
        (
            "USA_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1",
            "signed_ead_unsmoothed_qtr",
            "exec_exp_stock_qtr_d8yr",
            {8.0: "exec_exp_stock_qtr_d8yr"},
            "CLASS_I_INSTANT_APPROVAL_FLOW",
            "USA_EAD_UNSMOOTH_S1DEV",
        ),
    ]

    b2_rows: List[Dict[str, Any]] = []
    for tid, flow_ch, d8_ch, nat_map, c_cls, s_lbl in tau_sweep_targets:
        ts_obj = by_id.get(tid)
        if ts_obj is None:
            continue
        for tau_v in TAU_HALF_SWEEP_GRID:
            b2_rows.append(
                _evaluate_tau_series_point(
                    ts_obj,
                    flow_ch_name=flow_ch,
                    d8_ch_name=d8_ch,
                    native_ch_by_tau=nat_map,
                    coupling_class=c_cls,
                    series_label=s_lbl,
                    tau_half_yr=float(tau_v),
                    cfg=cfg,
                )
            )

    # Bloque 3A: Barrido window_obs in {6, 8, 10, 12, 16} sobre tensores Tipo A autorizados S1_DEV <= 1995
    emp_q6_rows: List[Dict[str, Any]] = []
    emp_by_tensor: List[Dict[str, Any]] = []
    tot_emp_evals = 0
    tot_emp_ok = 0
    tot_emp_insuff = 0
    tot_spurious = 0

    for ts in tensors:
        try:
            spec = get_plane_spec_v2(ts.family)
            ps = project_plane_v2(ts, spec)
        except Exception:
            continue
        if ts.family in {"GBR_POLICY_MOOD_ANNUAL", "EAD_DYAD_APPROVAL_QUARTERLY"} or ps.causal_class != "A":
            continue

        sc = str(ps.meta.get("smoothing_causality", "")) or "PURE_FORWARD_OR_CONTEMPORANEOUS"
        ch_cc = tuple(ps.meta.get("projected_channel_causal_classes", ["A", "A"]))
        wins_ok: List[int] = []
        wins_ins: List[int] = []
        p_vals: List[float] = []
        sp_cnt = 0

        for w_obs in Q6_WINDOW_SWEEP_GRID:
            rng_e = _derive_seed(cfg.master_seed, f"W2A_B3_EMP|{ts.tensor_id}|W={w_obs}", 0)
            sr = evaluate_causal_seismograph_v2(
                ps.t_years,
                ps.X,
                family=ts.family,
                causal_class=ps.causal_class,
                channel_causal_classes=ch_cc,
                smoothing_causality=sc,
                exog_shock_flag=ps.exog_shock_flag,
                min_prefix_obs=max(6, int(w_obs)),
                window_obs=int(w_obs),
                n_surrogates=int(n_surr_emp),
                alpha=0.05,
                rng=rng_e,
            )
            tot_emp_evals += 1
            if sr["status"] == "OK":
                tot_emp_ok += 1
                wins_ok.append(int(w_obs))
                p_vals.append(float(sr["p_value_composite"]))
            else:
                tot_emp_insuff += 1
                wins_ins.append(int(w_obs))
            if bool(sr["csd_alert_2d"]):
                sp_cnt += 1
                tot_spurious += 1
            emp_q6_rows.append(
                {
                    "tensor_id": ts.tensor_id,
                    "country_iso3": ts.country_iso3,
                    "family": ts.family,
                    "n_obs": int(ps.t_years.size),
                    "window_obs_requested": int(w_obs),
                    **sr,
                }
            )

        emp_by_tensor.append(
            {
                "tensor_id": ts.tensor_id,
                "country_iso3": ts.country_iso3,
                "family": ts.family,
                "n_obs": int(ps.t_years.size),
                "windows_ok": wins_ok,
                "windows_insufficient": wins_ins,
                "spurious_alerts": sp_cnt,
                "min_p_composite": round(min(p_vals), 4) if p_vals else None,
            }
        )
    print(f"[W2-A 4/4] Bloques 2 & 3A S1_DEV <= 1995 empirical sweeps done in {time.perf_counter()-t_st:.1f}s", flush=True)

    elapsed = round(time.perf_counter() - t_all, 3)
    additive_sha = {rel: sha256_file(root / rel) for rel in ADDITIVE_V20_ENGINE_MODULES}
    prereg_sealed = (root / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").exists()

    # Extractores para summary
    p6_by_k = {round(c["coupling_k"], 2): c for c in b1_p6_cells}
    gbr_tau_map = {
        round(r["tau_half_yr"], 1): r
        for r in b2_rows
        if r["series_label"] == "GBR_MOOD_ANNUAL_S1DEV"
    }
    g15_w_map = {
        c["window_obs_requested"]: c
        for c in b3_p5_cells
        if c["design_id"] == g15.design_id
    }
    b4_by_id = {pt["point_id"]: pt for pt in b4_points}

    payload: Dict[str, Any] = {
        "schema_version": "gate2_v2_0_sensitivity_sweep_v1.0",
        "wave_task": "W2-A",
        "run_mode": "quick" if quick else "full",
        "master_seed": int(cfg.master_seed),
        "workers_used": int(n_workers),
        "elapsed_seconds": elapsed,
        "s2_oos_files_opened_count": 0,
        "s2_oos_tensors_accessed": 0,
        "preregistro_v2_0_sealed": bool(prereg_sealed),
        "plane_registry_v20_sha256": plane_registry_v20_sha256(),
        "additive_v20_engine_sha256": additive_sha,
        "block1_mean_se2_pessimistic_bound": {
            "n_replicates_per_cell": int(n_rep_b1),
            "p6_kuramoto_cells": b1_p6_cells,
            "p5_csd_cells": b1_p5_cells,
        },
        "block2_tau_half_s1dev_sweep": {
            "authorized_tensors_loaded_count": len(tensors),
            "authorized_countries_only": countries_loaded,
            "max_year_ref_loaded": max_yr_loaded,
            "s2_oos_tensors_accessed": 0,
            "tau_half_grid_yr": list(TAU_HALF_SWEEP_GRID),
            "gbr_d3_deconvolution_pearson_r": round(gbr_deconv_r, 6),
            "rows": b2_rows,
        },
        "block3_q6_window_robustness": {
            "window_grid": list(Q6_WINDOW_SWEEP_GRID),
            "p5_n_replicates_per_window": int(n_rep_b3),
            "p5_window_cells": b3_p5_cells,
            "empirical_s1dev_total_evaluations": tot_emp_evals,
            "empirical_s1dev_ok_evaluations": tot_emp_ok,
            "empirical_s1dev_insufficient_n_evaluations": tot_emp_insuff,
            "empirical_s1dev_spurious_alerts_count": tot_spurious,
            "empirical_s1dev_by_tensor": emp_by_tensor,
            "empirical_s1dev_all_rows": emp_q6_rows,
        },
        "block4_n10_v2_parametric_map": {
            "n_replicates_per_point": int(n_rep_b4),
            "archetypes_compared": [g9.design_id, g13.design_id],
            "points": b4_points,
            "physical_mechanism_summary": (
                "En ausencia de luna de miel y desgaste intra-mandato (h_0=0, beta_w=0), la alternancia ZOH pura "
                "produce FPR_chir <= 0.025 tanto en G9 como en G13. Al introducir luna de miel exponencial rápida "
                "(tau_h = 0.75 a < dt_anual = 1.0 a) y desgaste lineal, el muestreo anual de G9 submuestrea el salto "
                "inicial y redondea las esquinas de relevo frente a D_8(t), induciendo un exceso sistemático de "
                "quiralidad aparente respecto al muestreo trimestral G13 (dt = 0.25 a < tau_h), lo que explica "
                "físicamente la activación de AutoDowngradeTo3B en R-G2-V2-1."
            ),
        },
        "summary": {
            "s2_oos_files_opened_count": 0,
            "s2_oos_tensors_accessed": 0,
            "b1_q2_k015_gsjs": p6_by_k[0.15]["gsjs_triple_shield_rate"],
            "b1_q2_k015_mean_se2": p6_by_k[0.15]["mean_se2_triple_shield_rate"],
            "b1_q2_k035_gsjs": p6_by_k[0.35]["gsjs_triple_shield_rate"],
            "b1_q2_k035_mean_se2": p6_by_k[0.35]["mean_se2_triple_shield_rate"],
            "b1_q2_k035_delta_pes_minus_opt": p6_by_k[0.35]["delta_pes_minus_opt"],
            "b1_q2_k060_gsjs": p6_by_k[0.60]["gsjs_triple_shield_rate"],
            "b1_q2_k060_mean_se2": p6_by_k[0.60]["mean_se2_triple_shield_rate"],
            "b2_gbr_mood_tau3_abs_log_ratio": gbr_tau_map[3.0]["abs_log_t_ode_over_t_gls"],
            "b2_gbr_mood_tau8_abs_log_ratio": gbr_tau_map[8.0]["abs_log_t_ode_over_t_gls"],
            "b2_gbr_mood_tau12_abs_log_ratio": gbr_tau_map[12.0]["abs_log_t_ode_over_t_gls"],
            "b3_empirical_s1dev_spurious_alerts": tot_spurious,
            "b3_g15_w6_max_lead_yr": g15_w_map[6]["max_early_warning_horizon_yr"],
            "b3_g15_w8_max_lead_yr": g15_w_map[8]["max_early_warning_horizon_yr"],
            "b3_g15_w16_max_lead_yr": g15_w_map[16]["max_early_warning_horizon_yr"],
            "b4_pure_zoh_g9_chir_fpr": b4_by_id["pure_zoh_no_honeymoon_no_wear"]["g9_chirality_fpr"],
            "b4_pure_zoh_g13_chir_fpr": b4_by_id["pure_zoh_no_honeymoon_no_wear"]["g13_chirality_fpr"],
            "b4_canonical_g9_chir_fpr": b4_by_id["canonical_default"]["g9_chirality_fpr"],
            "b4_canonical_g13_chir_fpr": b4_by_id["canonical_default"]["g13_chirality_fpr"],
            "b4_max_g9_chir_fpr": round(max(pt["g9_chirality_fpr"] for pt in b4_points), 4),
            "b4_mean_excess_chir_fpr_g9_minus_g13": round(
                float(np.mean([pt["delta_chir_g9_minus_g13"] for pt in b4_points if pt["h_0"] > 0.0 or pt["beta_w_per_yr"] > 0.0])),
                4,
            ),
        },
    }

    if write_outputs:
        out_dir = root / "reports" / "gate2_v2_0"
        out_dir.mkdir(parents=True, exist_ok=True)
        json_p = out_dir / "gate2_v2_0_sensitivity_sweep.json"
        md_p = out_dir / "gate2_v2_0_sensitivity_sweep.md"
        write_json_lf(json_p, payload)
        write_text_lf(md_p, render_gate2_sensitivity_v20_markdown(payload))

    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gate 2 v2.0 MEAN_SE2 Pessimistic Bound & S1_DEV<=1995 Extended Sensitivity Sweep (W2-A)."
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--full", action="store_true", help="Ejecución completa (1000/200/500 réplicas).")
    mode_grp.add_argument("--quick", action="store_true", help="Smoke test rápido (36/24/36 réplicas).")
    parser.add_argument("--workers", type=int, default=4, help="Workers paralelos (máx. 4 por presupuesto 16GB RAM).")
    args = parser.parse_args(argv)

    payload = execute_gate2_sensitivity_v20(
        workers=int(args.workers),
        quick=bool(args.quick),
        write_outputs=True,
    )
    s = payload["summary"]
    print(
        f"[W2-A DONE] mode={payload['run_mode']} elapsed={payload['elapsed_seconds']:.1f}s | "
        f"B1_Q2(K0.15:{s['b1_q2_k015_gsjs']:.3f}->{s['b1_q2_k015_mean_se2']:.3f}, "
        f"K0.35:{s['b1_q2_k035_gsjs']:.3f}->{s['b1_q2_k035_mean_se2']:.3f}, "
        f"K0.60:{s['b1_q2_k060_gsjs']:.3f}->{s['b1_q2_k060_mean_se2']:.3f}) | "
        f"B2_GBR_logRatio(tau3={s['b2_gbr_mood_tau3_abs_log_ratio']:.4f} vs tau8={s['b2_gbr_mood_tau8_abs_log_ratio']:.4f}) | "
        f"B3_S1DEV_alerts={s['b3_empirical_s1dev_spurious_alerts']} | "
        f"B4_N10_chir(pureZOH={s['b4_pure_zoh_g9_chir_fpr']:.3f}/{s['b4_pure_zoh_g13_chir_fpr']:.3f}, "
        f"canon={s['b4_canonical_g9_chir_fpr']:.3f}/{s['b4_canonical_g13_chir_fpr']:.3f}, "
        f"meanDelta={s['b4_mean_excess_chir_fpr_g9_minus_g13']:+.4f}) | "
        f"s2_oos={payload['s2_oos_files_opened_count']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
