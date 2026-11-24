"""Generadores positivos `v2.0` aditivos a `oracles/positives.py` (`R-G2-V2-4`).

Implementa `generate_p2_thermostat_v2_scaled` con escalado físico invariante de escala:
    omega_ref = 6.4 * pi / 50.0 (~0.4021238597 rad/yr)
    s(omega_d) = omega_d / omega_ref
    a_m = 0.025 * s(omega_d),   a_p = 0.035 * s(omega_d)
    Q   = s(omega_d) * diag(0.14, 0.10)

Invariantes analíticas exactas en todo `Span_yr` (30..196+ yr):
  1. Razón de amortiguamiento efectiva `zeta_eff == 0.0744010...` constante e independiente de `Span_yr`.
  2. Covarianza estacionaria de Lyapunov `Sigma_inf` exactamente invariante (el factor `s` se cancela en
     `A Sigma + Sigma A^T = -Q`).

Preserva `oracles/positives.py` intacto byte a byte. Cero E/S y cero importación de `politopus/`.
"""

from __future__ import annotations

import math
from typing import Any, Dict

import numpy as np
from scipy.linalg import solve_continuous_lyapunov

from oracles.noise import apply_dual_noise
from oracles.nulls import simulate_linear_sde_2d_exact
from oracles.truth import AnalyticalTruth, GridDesign, OracleSample

OMEGA_REF_V2 = 6.4 * math.pi / 50.0  # 0.40212385965949354 rad/yr
BASE_A_M = 0.025
BASE_A_P = 0.035
BASE_Q_M = 0.14
BASE_Q_P = 0.10
TARGET_ZETA_EFF_V2 = 0.030 / math.hypot(0.030, OMEGA_REF_V2)  # 0.0744010074...


def p2_thermostat_v2_matrices(
    span_yr: float,
    *,
    r_cycles: float = 3.2,
) -> Dict[str, Any]:
    """Devuelve `(A, Q, sigma_inf, zeta_eff, omega_d, scale, t_orb)` exactos del termostato escalado."""
    span = max(float(span_yr), 12.0)
    t_orb = span / max(float(r_cycles), 0.5)
    omega_d = 2.0 * math.pi / t_orb
    scale = omega_d / OMEGA_REF_V2

    a_m = BASE_A_M * scale
    a_p = BASE_A_P * scale
    diff_half = 0.5 * (a_m - a_p)
    prod_b = omega_d * omega_d + diff_half * diff_half
    b_mp = math.sqrt(prod_b * 1.25)
    b_pm = prod_b / b_mp

    A = np.array([[-a_m, -b_mp], [b_pm, -a_p]], dtype=np.float64)
    Q = np.diag([BASE_Q_M * scale, BASE_Q_P * scale]).astype(np.float64)
    sigma_inf = solve_continuous_lyapunov(A, -Q)
    sigma_inf = 0.5 * (sigma_inf + sigma_inf.T)

    re_eig = -0.5 * (a_m + a_p)
    zeta_eff = abs(re_eig) / math.hypot(re_eig, omega_d)
    return {
        "A": A,
        "Q": Q,
        "sigma_inf": sigma_inf,
        "re_eig": float(re_eig),
        "omega_d": float(omega_d),
        "t_orb": float(t_orb),
        "scale": float(scale),
        "zeta_eff": float(zeta_eff),
    }


def generate_p2_thermostat_v2_scaled(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    r_cycles: float = 3.2,
) -> OracleSample:
    """
    `P2_THERMOSTAT_V2_SCALED` (`R-G2-V2-4`): termostato Wlezien acoplado invariante de escala
    `(a_m, a_p) proportional to omega_d` y `Q proportional to omega_d`, preservando
    `zeta_eff == 0.074401` y `Sigma_inf` constantes en todo `Span` (`30..196` años).
    """
    diag = p2_thermostat_v2_matrices(design.span_yr, r_cycles=float(r_cycles))
    A = diag["A"]
    Q = diag["Q"]
    re_eig = float(diag["re_eig"])
    omega_d = float(diag["omega_d"])
    t_orb = float(diag["t_orb"])
    zeta_eff = float(diag["zeta_eff"])

    X_clean = simulate_linear_sde_2d_exact(design.t_years, A, Q, rng)
    X_obs, se_obs = apply_dual_noise(X_clean, design.t_years, design=design, regime=regime, rng=rng)

    truth = AnalyticalTruth(
        oracle_id="P2_THERMOSTAT_V2_SCALED",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        true_period_yr=t_orb,
        true_damping_ratio=zeta_eff,
        true_eigenvalues_real=(re_eig, re_eig),
        true_eigenvalues_imag=(-omega_d, omega_d),
        true_lz_sign=1,
        pair_mode="conjugate_2d",
        notes=(
            f"Termostato Wlezien v2.0 invariante de escala "
            f"(T={t_orb:.2f} yr, zeta_eff={zeta_eff:.6f}, scale={diag['scale']:.4f})."
        ),
        extra={
            "omega_ref": round(OMEGA_REF_V2, 10),
            "scale_factor": round(float(diag["scale"]), 6),
            "sigma_inf_diag": [round(float(diag["sigma_inf"][0, 0]), 6), round(float(diag["sigma_inf"][1, 1]), 6)],
        },
    )
    return OracleSample(
        "P2_THERMOSTAT_V2_SCALED",
        design.design_id,
        regime,
        design.t_years,
        X_clean,
        X_obs,
        se_obs,
        truth,
    )


# ---------------------------------------------------------------------------
# Generadores positivos aditivos `W1-A` (`P5..P8` para `Q6`, `Q2`, `Q4`, `Q5`)
# ---------------------------------------------------------------------------

from dataclasses import dataclass
from typing import List, Optional, Tuple

from oracles.nulls import simulate_ou_1d_exact
from oracles.nulls_v2 import (
    N7WdiPanelSample,
    N12CabinetPanelSample,
    generate_n7_wdi_macro_retrospective,
)
from oracles.truth import ensure_f64_c

P5_CSD_INTENSITY_ENDPOINTS: Dict[str, Tuple[float, float]] = {
    "weak": (-0.60, -0.22),
    "moderate": (-0.60, -0.12),
    "strong": (-0.60, -0.06),
}


@dataclass(frozen=True)
class P8PanelHorseshoeSample:
    """Panel sintético multi-país `P8_PANEL_HORSESHOE_SYMMETRIC_VS_MONOPOLAR` (`Q5` Pasos 1 y 2)."""

    oracle_id: str
    mode: str
    observations: Tuple[Dict[str, Any], ...]
    n_countries: int
    n_years: int
    expected_step2_classification: str
    truth: AnalyticalTruth


def generate_p5_critical_slowing_down(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    intensity: str = "strong",
    re_lambda_start: Optional[float] = None,
    re_lambda_end: Optional[float] = None,
    theta_fast_offset: float = 0.28,
    coupling_angle_rad: float = math.pi / 6.0,
    delta_1_sd: float = 1.8,
    delta_2_sd: float = -1.4,
    eta_sigma: float = 0.35,
    b0_var: Tuple[float, float] = (0.55, 0.45),
) -> OracleSample:
    """
    `P5_CRITICAL_SLOWING_DOWN` (`Q6` / `W1-A`):
      SDE 2D acoplada cuyo autovalor real dominante deriva suavemente hacia la bifurcación
      (`Re(lambda_max(t)): -0.60 -> -0.06` en intensidad `"strong"`, `dRe(lambda)/dt > 0`),
      superpuesta a una deriva secular suave de media estilo Boettiger & Hastings (2012).
    """
    key = str(intensity).strip().lower()
    if key not in P5_CSD_INTENSITY_ENDPOINTS and (re_lambda_start is None or re_lambda_end is None):
        raise ValueError(
            f"intensity inválida '{intensity}' en generate_p5_critical_slowing_down; "
            f"use {sorted(P5_CSD_INTENSITY_ENDPOINTS)}."
        )
    default_s, default_e = P5_CSD_INTENSITY_ENDPOINTS.get(key, (-0.60, -0.06))
    lam_start = float(default_s if re_lambda_start is None else re_lambda_start)
    lam_end = float(default_e if re_lambda_end is None else re_lambda_end)
    if not (lam_start < lam_end < -1e-5):
        raise ValueError(
            f"generate_p5_critical_slowing_down exige lam_start < lam_end < 0 "
            f"(recibido {lam_start} -> {lam_end})."
        )

    t = ensure_f64_c(design.t_years)
    n = t.size
    span = max(float(t[-1] - t[0]), 1e-6)
    tau = (t - float(t[0])) / span

    c_ang = math.cos(float(coupling_angle_rad))
    s_ang = math.sin(float(coupling_angle_rad))
    R_rot = np.array([[c_ang, -s_ang], [s_ang, c_ang]], dtype=np.float64)

    q1 = max(float(b0_var[0]), 1e-8)
    q2 = max(float(b0_var[1]), 1e-8)
    fast_gap = max(abs(float(theta_fast_offset)), 0.05)

    lam1_0 = lam_start
    lam2_0 = min(-0.65, lam1_0 - fast_gap)
    v1_0 = q1 / max(2.0 * abs(lam1_0), 1e-8)
    v2_0 = q2 / max(2.0 * abs(lam2_0), 1e-8)
    sigma0 = R_rot @ np.diag([v1_0, v2_0]) @ R_rot.T
    sig_u1 = math.sqrt(max(float(sigma0[0, 0]), 1e-12))
    sig_u2 = math.sqrt(max(float(sigma0[1, 1]), 1e-12))

    z_cur = np.array(
        [
            math.sqrt(v1_0) * float(rng.standard_normal()),
            math.sqrt(v2_0) * float(rng.standard_normal()),
        ],
        dtype=np.float64,
    )
    U = np.empty((n, 2), dtype=np.float64)
    U[0] = R_rot @ z_cur

    for i in range(n - 1):
        dt_i = float(t[i + 1] - t[i])
        n_sub = max(2, int(math.ceil(dt_i / 0.05)))
        h = dt_i / float(n_sub)
        eps_sub = rng.standard_normal((n_sub, 2))
        for s in range(n_sub):
            t_mid = float(t[i]) + (s + 0.5) * h
            tau_mid = float(np.clip((t_mid - float(t[0])) / span, 0.0, 1.0))
            lam1_m = lam_start + (lam_end - lam_start) * tau_mid
            lam2_m = min(-0.65, lam1_m - fast_gap)
            infl = max(1.0 + float(eta_sigma) * tau_mid, 1e-6)

            p1 = math.exp(lam1_m * h)
            p2 = math.exp(lam2_m * h)
            sd1 = math.sqrt(max((q1 * infl / (2.0 * abs(lam1_m))) * (1.0 - p1 * p1), 0.0))
            sd2 = math.sqrt(max((q2 * infl / (2.0 * abs(lam2_m))) * (1.0 - p2 * p2), 0.0))
            z_cur[0] = p1 * z_cur[0] + sd1 * float(eps_sub[s, 0])
            z_cur[1] = p2 * z_cur[1] + sd2 * float(eps_sub[s, 1])
        U[i + 1] = R_rot @ z_cur

    psi = 0.65 * tau + 0.35 * np.tanh(3.0 * (tau - 0.5))
    mu_1 = float(delta_1_sd) * sig_u1 * psi
    mu_2 = float(delta_2_sd) * sig_u2 * psi
    X_clean = ensure_f64_c(np.column_stack((mu_1 + U[:, 0], mu_2 + U[:, 1])))
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)

    d_re_dt = (lam_end - lam_start) / span
    truth = AnalyticalTruth(
        oracle_id="P5_CRITICAL_SLOWING_DOWN",
        is_null=False,
        has_true_cycle=False,
        has_true_chirality=False,
        has_true_horseshoe=False,
        true_eigenvalues_real=(lam_start, lam_end),
        true_eigenvalues_imag=(0.0, 0.0),
        true_lz_sign=0,
        pair_mode=design.pair_mode,
        notes=(
            f"Aproximación crítica 2D ({key}: Re(lambda_max) {lam_start:.2f} -> {lam_end:.2f}, "
            f"dRe/dt={d_re_dt:.5f}/yr) superpuesta a deriva secular Boettiger-Hastings."
        ),
        extra={
            "intensity": key,
            "re_lambda_start": round(lam_start, 6),
            "re_lambda_end": round(lam_end, 6),
            "d_re_lambda_dt": round(d_re_dt, 8),
        },
    )
    return OracleSample(
        "P5_CRITICAL_SLOWING_DOWN",
        design.design_id,
        regime,
        t,
        X_clean,
        X_obs,
        se_obs,
        truth,
    )


def generate_p6_kuramoto_wdi_coupled(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    n_countries: int = 6,
    coupling_k: float = 0.35,
    r_cycles: float = 3.5,
    freq_dispersion: float = 0.22,
    sl_mu: float = 0.50,
    dyn_sigma: float = 0.28,
    macro_mix_weight: float = 0.80,
    ideol_signal_weight: float = 1.05,
) -> N7WdiPanelSample:
    """
    `P6_KURAMOTO_WDI_COUPLED` (`Q2` / `W1-A`):
      Panel multi-país (`n_countries=6`, malla `G16`) con acoplamiento ideológico de fase real
      (`coupling_k` en `{0.15, 0.35, 0.60}`) superpuesto a shocks macroeconómicos globales WDI
      (`wdi_cpi_asinh`, `wdi_gdp_growth_pct`, `wdi_unemp_ilo_pct >= 1991`).
    """
    m_cnt = int(n_countries)
    k_val = max(0.0, float(coupling_k))
    base = generate_n7_wdi_macro_retrospective(design, "CLEAN", rng, n_countries=m_cnt)
    t = ensure_f64_c(design.t_years)
    n = t.size
    span = max(float(design.span_yr), 12.0)

    omega_base = 2.0 * math.pi * float(r_cycles) / span
    disp = max(0.0, float(freq_dispersion))
    omegas = omega_base * (1.0 + rng.uniform(-disp, disp, size=m_cnt))
    mu_v = max(float(sl_mu), 0.05)
    sig_d = max(float(dyn_sigma), 0.01)

    phases = rng.uniform(0.0, 2.0 * math.pi, size=m_cnt)
    x = math.sqrt(mu_v) * np.cos(phases)
    y = math.sqrt(mu_v) * np.sin(phases)

    # Burn-in de 15 años sobre el atractor acoplado
    h_b = 0.02
    for _ in range(int(round(15.0 / h_b))):
        r2 = x * x + y * y
        xm, ym = float(np.mean(x)), float(np.mean(y))
        nx = rng.standard_normal(m_cnt) * (math.sqrt(h_b) * sig_d)
        ny = rng.standard_normal(m_cnt) * (math.sqrt(h_b) * sig_d)
        x = x + (mu_v * x - omegas * y - r2 * x + k_val * (xm - x)) * h_b + nx
        y = y + (omegas * x + mu_v * y - r2 * y + k_val * (ym - y)) * h_b + ny

    X_id = np.empty((m_cnt, n), dtype=np.float64)
    X_id[:, 0] = x
    for i in range(n - 1):
        dt_i = float(t[i + 1] - t[i])
        m_sub = max(8, int(math.ceil(dt_i / 0.02)))
        h = dt_i / float(m_sub)
        for _ in range(m_sub):
            r2 = x * x + y * y
            xm, ym = float(np.mean(x)), float(np.mean(y))
            nx = rng.standard_normal(m_cnt) * (math.sqrt(h) * sig_d)
            ny = rng.standard_normal(m_cnt) * (math.sqrt(h) * sig_d)
            x = x + (mu_v * x - omegas * y - r2 * x + k_val * (xm - x)) * h + nx
            y = y + (omegas * x + mu_v * y - r2 * y + k_val * (ym - y)) * h + ny
        X_id[:, i + 1] = x

    entries: List[Dict[str, Any]] = []
    for c_idx, ent in enumerate(base.entries):
        base_x = np.asarray(ent["X"], dtype=np.float64)
        id_raw = X_id[c_idx]
        sd_id = max(float(np.std(id_raw, ddof=1)), 1e-8)
        id_std = (id_raw - float(np.mean(id_raw))) / sd_id

        x0_clean = float(macro_mix_weight) * base_x[:, 0] + float(ideol_signal_weight) * id_std
        x1_clean = 0.50 * (id_std * id_std - 1.0) + 0.45 * base_x[:, 1]
        X_c_clean = ensure_f64_c(np.column_stack((x0_clean, x1_clean)))
        X_c_obs, _ = apply_dual_noise(X_c_clean, t, design=design, regime=regime, rng=rng)

        ec = dict(ent)
        ec["X"] = X_c_obs
        entries.append(ec)

    has_sync = bool(k_val > 1e-9)
    truth = AnalyticalTruth(
        oracle_id="P6_KURAMOTO_WDI_COUPLED",
        is_null=not has_sync,
        has_true_cycle=True,
        has_true_sync=has_sync,
        true_period_yr=float(span / float(r_cycles)),
        true_kuramoto_k=k_val,
        pair_mode="ideology_polarization",
        notes=(
            f"Panel M={m_cnt} Kuramoto acoplado (K={k_val:.2f}) contaminado por shocks globales WDI "
            "(hiperinflación asinh + PIB + OIT 1991+)."
        ),
        extra={"coupling_k": round(k_val, 4), "freq_dispersion": round(disp, 4)},
    )
    return N7WdiPanelSample(
        oracle_id="P6_KURAMOTO_WDI_COUPLED",
        t_years=t,
        year_ref=base.year_ref,
        entries=tuple(entries),
        wdi_controls_by_country=base.wdi_controls_by_country,
        truth=truth,
    )


def generate_p7_cloglog_era_acceleration(
    rng: np.random.Generator,
    *,
    n_countries: int = 47,
    episodes_per_country: int = 12,
    beta_era_net: float = 0.45,
    beta_enp: float = 0.42,
    beta_minority: float = 0.35,
    beta_coalition: float = 0.18,
    enp_shift_post1996: float = 0.85,
    enp_within_sd: float = 0.80,
    include_caretaker_and_pact: bool = True,
) -> N12CabinetPanelSample:
    """
    `P7_CLOGLOG_ERA_ACCEL` (`Q4 Arm 4B.1` / `W1-A`):
      Panel global de `47` países (`~564` episodios regulares + filas `caretaker` y pacto `COL`
      Frente Nacional `1962–1970`) con aceleración institucional neta real post-1996
      (`beta_era_net` en `{0.25, 0.45, 0.65}`) en presencia de confusión creciente de `ENP`.
    """
    episodes: List[Dict[str, Any]] = []
    n_reg = 0
    b_era = float(beta_era_net)
    b_enp = float(beta_enp)

    for c in range(int(n_countries)):
        iso = "COL" if c == 29 else f"C{c + 1:02d}"
        src_kind = "PARLGOV" if c < 29 else "DPI"
        alpha_c = float(rng.normal(-1.35, 0.35))
        base_enp = float(rng.uniform(2.2, 4.4))

        cur_yr = 1975.0 if iso == "COL" else 1962.0
        for e_idx in range(int(episodes_per_country)):
            era = 1 if cur_yr >= 1996.0 else 0
            enp_val = max(
                1.2,
                base_enp + float(enp_shift_post1996) * era + float(rng.normal(0.0, float(enp_within_sd))),
            )
            minority = 1 if (src_kind == "PARLGOV" and float(rng.random()) < (0.18 + 0.05 * enp_val)) else 0
            coalition = 1 if float(rng.random()) < min(0.90, 0.22 + 0.12 * enp_val) else 0
            dur_yr = float(np.clip(rng.gamma(shape=2.2, scale=1.35), 0.35, 6.5))

            eta = (
                alpha_c
                + 0.30 * math.log(max(dur_yr, 0.25))
                + b_era * float(era)
                + b_enp * (enp_val - 3.5)
                + float(beta_minority) * float(minority)
                + float(beta_coalition) * float(coalition)
            )
            p_term = float(1.0 - math.exp(-math.exp(np.clip(eta, -8.0, 3.0))))
            event = 1 if float(rng.random()) < p_term else 0

            s_yr = int(round(cur_yr))
            e_yr = int(round(cur_yr + dur_yr))
            episodes.append(
                {
                    "country_iso3": iso,
                    "episode_id": f"{iso}_{src_kind}_{e_idx:03d}",
                    "source_kind": src_kind,
                    "start_year": s_yr,
                    "end_year": max(s_yr, e_yr),
                    "episode_duration_yr": round(dur_yr, 4),
                    "turnover_or_termination_event": int(event),
                    "era_post1996_flag": int(era),
                    "enp_parliament_seats": round(enp_val, 4),
                    "minority_cabinet_flag": int(minority),
                    "coalition_cabinet_flag": int(coalition),
                    "cabinet_ideology_bloc_sign": float(rng.choice([-0.75, 0.75])),
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": False,
                }
            )
            n_reg += 1
            cur_yr += max(dur_yr, 1.8)

        if include_caretaker_and_pact and src_kind == "PARLGOV" and c < 15:
            episodes.append(
                {
                    "country_iso3": iso,
                    "episode_id": f"{iso}_CARETAKER",
                    "source_kind": "PARLGOV",
                    "start_year": 2012,
                    "end_year": 2012,
                    "episode_duration_yr": 0.25,
                    "turnover_or_termination_event": 1,
                    "era_post1996_flag": 1,
                    "enp_parliament_seats": 4.2,
                    "minority_cabinet_flag": 1,
                    "coalition_cabinet_flag": 1,
                    "cabinet_ideology_bloc_sign": 0.0,
                    "caretaker_flag": True,
                    "constitutional_pact_turnover": False,
                }
            )

    if include_caretaker_and_pact:
        for yr_fn in (1962, 1966, 1970):
            episodes.append(
                {
                    "country_iso3": "COL",
                    "episode_id": f"COL_FN_{yr_fn}",
                    "source_kind": "DPI",
                    "start_year": yr_fn,
                    "end_year": yr_fn + 4,
                    "episode_duration_yr": 4.0,
                    "turnover_or_termination_event": 1,
                    "era_post1996_flag": 0,
                    "enp_parliament_seats": 2.0,
                    "minority_cabinet_flag": 0,
                    "coalition_cabinet_flag": 1,
                    "cabinet_ideology_bloc_sign": None,
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": True,
                }
            )

    is_null = bool(abs(b_era) <= 1e-12)
    truth = AnalyticalTruth(
        oracle_id="P7_CLOGLOG_ERA_ACCEL",
        is_null=is_null,
        has_true_cycle=False,
        has_true_chirality=False,
        has_true_horseshoe=False,
        pair_mode="competition_2d",
        notes=(
            f"Panel cloglog FE ({n_countries} países, {n_reg} episodios regulares, "
            f"beta_era_net={b_era:.2f}, beta_enp={b_enp:.2f}, enp_shift={enp_shift_post1996:.2f})."
        ),
        extra={
            "beta_era_net": round(b_era, 5),
            "beta_enp": round(b_enp, 5),
            "enp_shift_post1996": round(float(enp_shift_post1996), 4),
        },
    )
    return N12CabinetPanelSample(
        oracle_id="P7_CLOGLOG_ERA_ACCEL",
        episodes=tuple(episodes),
        n_countries=int(n_countries),
        n_regular_episodes=n_reg,
        beta_era_true=b_era,
        beta_enp_true=b_enp,
        truth=truth,
    )


def generate_p8_panel_horseshoe_regimes(
    rng: np.random.Generator,
    *,
    mode: str = "symmetric_two_pole",
    n_countries: int = 18,
    n_years: int = 30,
    kappa_sym: float = 0.84,
    monopolar_hinge: float = 1.15,
    common_factor_w: float = 0.45,
    common_ideol_w: float = 0.45,
) -> P8PanelHorseshoeSample:
    """
    `P8_PANEL_HORSESHOE_SYMMETRIC_VS_MONOPOLAR` (`Q5` / `W1-A`):
      Genera paneles multi-país (`18` países x `30` años) con correlación espacial y persistencia
      temporal OU en dos regímenes positivos contrastantes:
        - `mode="symmetric_two_pole"`: herradura genuina de 2 polos (`SYMMETRIC_TWO_POLE_HORSESHOE`).
        - `mode="monopolar_right"`: erosión asimétrica de un solo polo (`MONOPOLAR_OR_ASYMMETRIC_EROSION`).
    """
    mode_norm = str(mode).strip().lower()
    if mode_norm not in {"symmetric_two_pole", "monopolar_right"}:
        raise ValueError(
            f"mode inválido '{mode}' en generate_p8_panel_horseshoe_regimes; "
            "use 'symmetric_two_pole' o 'monopolar_right'."
        )

    t = 1990.5 + np.arange(int(n_years), dtype=np.float64)
    yr_arr = np.floor(t).astype(np.int32)
    t_norm = (t - float(np.mean(t))) / max(float(np.std(t)), 1e-8)

    f_common = simulate_ou_1d_exact(t, 0.25, 1.0, rng)
    f_ideol_common = simulate_ou_1d_exact(t, 0.22, 1.0, rng)
    w_c = float(np.clip(common_factor_w, 0.0, 0.95))
    w_i = math.sqrt(max(1.0 - w_c * w_c, 0.0))
    w_id = float(np.clip(common_ideol_w, 0.0, 0.95))
    w_id_idio = math.sqrt(max(1.0 - w_id * w_id, 0.0))

    obs: List[Dict[str, Any]] = []
    regions = ("WEST_22", "LATAM_18", "CEE_8")
    kap = float(kappa_sym)
    h_mono = float(monopolar_hinge)

    for c in range(int(n_countries)):
        iso = f"P{c + 1:02d}"
        reg = regions[c % 3]
        alpha_c = float(rng.normal(0.0, 0.6))
        reg_slope = 0.12 if reg == "WEST_22" else (-0.08 if reg == "LATAM_18" else 0.05)

        i_c = w_id * f_ideol_common + w_id_idio * simulate_ou_1d_exact(t, 0.20, 1.0, rng)
        u_c = w_c * f_common + w_i * simulate_ou_1d_exact(t, 0.28, 0.75, rng)

        if mode_norm == "symmetric_two_pole":
            y_c = alpha_c + reg_slope * t_norm + 0.02 * i_c + 0.5 * kap * (i_c * i_c - 1.0) + u_c
        else:
            right_ex = np.maximum(0.0, i_c - 0.45)
            right_pos = np.maximum(0.0, i_c)
            y_c = alpha_c + reg_slope * t_norm + 0.35 * i_c + h_mono * right_ex + 0.25 * (right_pos * right_pos) + u_c

        for k in range(int(n_years)):
            obs.append(
                {
                    "country_iso3": iso,
                    "region": reg,
                    "year_ref": int(yr_arr[k]),
                    "t_years": float(t[k]),
                    "i_val": float(i_c[k]),
                    "y_val": float(y_c[k]),
                }
            )

    is_sym = mode_norm == "symmetric_two_pole"
    exp_cls = "SYMMETRIC_TWO_POLE_HORSESHOE" if is_sym else "MONOPOLAR_OR_ASYMMETRIC_EROSION"
    truth = AnalyticalTruth(
        oracle_id="P8_PANEL_HORSESHOE_SYMMETRIC_VS_MONOPOLAR",
        is_null=False,
        has_true_cycle=False,
        has_true_horseshoe=is_sym,
        true_horseshoe_kappa=kap if is_sym else 0.0,
        pair_mode="ideology_polarization",
        notes=(
            f"Panel Q5 ({n_countries} países x {n_years} años, mode={mode_norm}, "
            f"expected_step2={exp_cls})."
        ),
        extra={"mode": mode_norm, "expected_step2_classification": exp_cls},
    )
    return P8PanelHorseshoeSample(
        oracle_id="P8_PANEL_HORSESHOE_SYMMETRIC_VS_MONOPOLAR",
        mode=mode_norm,
        observations=tuple(obs),
        n_countries=int(n_countries),
        n_years=int(n_years),
        expected_step2_classification=exp_cls,
        truth=truth,
    )


def _hopf_stationary_cov_2x2(
    alpha: float,
    omega: float,
    q1: float,
    q2: float,
) -> Tuple[float, float, float]:
    """Solución analítica cerrada de `A Sigma + Sigma A^T = -diag(q1, q2)` para `A = [[alpha, -omega], [omega, alpha]]`."""
    abs_a = max(abs(float(alpha)), 1e-9)
    s_sum = (float(q1) + float(q2)) / (2.0 * abs_a)
    denom = 2.0 * (float(alpha) * float(alpha) + float(omega) * float(omega))
    dq = float(q1) - float(q2)
    s_diff = (abs_a * dq) / max(denom, 1e-15)
    s11 = 0.5 * (s_sum + s_diff)
    s22 = 0.5 * (s_sum - s_diff)
    s12 = (float(omega) * dq) / max(2.0 * denom, 1e-15)
    return (s11, s12, s22)


def generate_p5b_hopf_critical_slowing_down(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    re_lambda_start: float = -0.60,
    re_lambda_end: float = -0.06,
    omega_rad_per_yr: float = 0.45,
    delta_1_sd: float = 1.8,
    delta_2_sd: float = -1.4,
    eta_sigma: float = 0.35,
    b0_var: Tuple[float, float] = (0.55, 0.45),
) -> OracleSample:
    """
    `P5b_HOPF_CRITICAL_SLOWING_DOWN` (`Q6` / `v2.0.4`):
      SDE 2D oscilatoria acoplada en aproximación a bifurcación de Hopf
      (`Re(lambda(t)): -0.60 -> -0.06`, `omega = 0.45 rad/yr`, `dRe(lambda)/dt > 0`),
      superpuesta a deriva secular suave Boettiger & Hastings (2012) y ruido dual
      `GSJS` / `MEAN_SE2`.
    """
    lam_start = float(re_lambda_start)
    lam_end = float(re_lambda_end)
    omega = float(omega_rad_per_yr)
    if not (lam_start < lam_end < -1e-5):
        raise ValueError(
            f"generate_p5b_hopf_critical_slowing_down exige lam_start < lam_end < 0 "
            f"(recibido {lam_start} -> {lam_end})."
        )
    if not (math.isfinite(omega) and omega > 0.0):
        raise ValueError(
            f"generate_p5b_hopf_critical_slowing_down exige omega_rad_per_yr > 0 (recibido {omega})."
        )

    t = ensure_f64_c(design.t_years)
    n = t.size
    span = max(float(t[-1] - t[0]), 1e-6)
    tau = (t - float(t[0])) / span

    q1 = max(float(b0_var[0]), 1e-8)
    q2 = max(float(b0_var[1]), 1e-8)

    s11_0, s12_0, s22_0 = _hopf_stationary_cov_2x2(lam_start, omega, q1, q2)
    sig_u1 = math.sqrt(max(s11_0, 1e-12))
    sig_u2 = math.sqrt(max(s22_0, 1e-12))
    l00_0 = math.sqrt(max(s11_0, 0.0))
    l10_0 = s12_0 / l00_0 if l00_0 > 1e-15 else 0.0
    l11_0 = math.sqrt(max(s22_0 - l10_0 * l10_0, 0.0))

    z0 = rng.standard_normal(2)
    u0 = l00_0 * float(z0[0])
    u1 = l10_0 * float(z0[0]) + l11_0 * float(z0[1])

    U = np.empty((n, 2), dtype=np.float64)
    U[0, 0] = u0
    U[0, 1] = u1

    for i in range(n - 1):
        dt_i = float(t[i + 1] - t[i])
        n_sub = max(2, int(math.ceil(dt_i / 0.05)))
        h = dt_i / float(n_sub)
        eps_sub = rng.standard_normal((n_sub, 2))
        c_wh = math.cos(omega * h)
        s_wh = math.sin(omega * h)

        for s in range(n_sub):
            t_mid = float(t[i]) + (s + 0.5) * h
            tau_mid = float(np.clip((t_mid - float(t[0])) / span, 0.0, 1.0))
            lam_m = lam_start + (lam_end - lam_start) * tau_mid
            infl = max(1.0 + float(eta_sigma) * tau_mid, 1e-6)

            s11_m, s12_m, s22_m = _hopf_stationary_cov_2x2(lam_m, omega, q1 * infl, q2 * infl)
            e_ah = math.exp(lam_m * h)
            f00 = e_ah * c_wh
            f01 = -e_ah * s_wh
            f10 = e_ah * s_wh
            f11 = e_ah * c_wh

            # F @ Sigma_m @ F^T
            fs00 = f00 * s11_m + f01 * s12_m
            fs01 = f00 * s12_m + f01 * s22_m
            fs10 = f10 * s11_m + f11 * s12_m
            fs11 = f10 * s12_m + f11 * s22_m

            c00 = max(s11_m - (fs00 * f00 + fs01 * f01), 0.0)
            c10 = s12_m - (fs10 * f00 + fs11 * f01)
            c11 = max(s22_m - (fs10 * f10 + fs11 * f11), 0.0)

            l00 = math.sqrt(c00)
            l10 = c10 / l00 if l00 > 1e-15 else 0.0
            l11 = math.sqrt(max(c11 - l10 * l10, 0.0))

            e0 = float(eps_sub[s, 0])
            e1 = float(eps_sub[s, 1])
            nu0 = f00 * u0 + f01 * u1 + l00 * e0
            nu1 = f10 * u0 + f11 * u1 + l10 * e0 + l11 * e1
            u0, u1 = nu0, nu1

        U[i + 1, 0] = u0
        U[i + 1, 1] = u1

    psi = 0.65 * tau + 0.35 * np.tanh(3.0 * (tau - 0.5))
    mu_1 = float(delta_1_sd) * sig_u1 * psi
    mu_2 = float(delta_2_sd) * sig_u2 * psi
    X_clean = ensure_f64_c(np.column_stack((mu_1 + U[:, 0], mu_2 + U[:, 1])))
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)

    d_re_dt = (lam_end - lam_start) / span
    t_orb = 2.0 * math.pi / omega
    truth = AnalyticalTruth(
        oracle_id="P5b_HOPF_CRITICAL_SLOWING_DOWN",
        is_null=False,
        has_true_cycle=True,
        has_true_chirality=True,
        has_true_horseshoe=False,
        true_period_yr=t_orb,
        true_eigenvalues_real=(lam_start, lam_end),
        true_eigenvalues_imag=(-omega, omega),
        true_lz_sign=1,
        pair_mode=design.pair_mode,
        notes=(
            f"Aproximación crítica a bifurcación de Hopf 2D "
            f"(Re(lambda) {lam_start:.2f} -> {lam_end:.2f}, omega={omega:.2f} rad/yr, "
            f"T={t_orb:.2f} yr, dRe/dt={d_re_dt:.5f}/yr) con deriva secular Boettiger-Hastings."
        ),
        extra={
            "re_lambda_start": round(lam_start, 6),
            "re_lambda_end": round(lam_end, 6),
            "omega_rad_per_yr": round(omega, 6),
            "d_re_lambda_dt": round(d_re_dt, 8),
        },
    )
    return OracleSample(
        "P5b_HOPF_CRITICAL_SLOWING_DOWN",
        design.design_id,
        regime,
        t,
        X_clean,
        X_obs,
        se_obs,
        truth,
    )

