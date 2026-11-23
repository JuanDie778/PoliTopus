"""Generadores nulos `v2.0` aditivos a `oracles/nulls.py` (`R-G2-V2-1`, `R-G2-V2-2`, `R-G2-V2-7`).

Implementa:
  1. `generate_n10_signed_honeymoon_wear_zoh` (`N10_ZOH_ALTERNATION_INDEPENDENT` v2.0):
     luna de miel + desgaste intra-mandato multiplicado por signo de bloque dinámico suave
     `I_bloc(t) = tanh(R_cab_m / 25.0)` (o discreto `+-1.0` DPI) emparejado con stock ZOH `D_8(t)`.
     100 % independiente de `u_OU(t)`, cero fuerza restauradora oscilatoria.
  2. `generate_n11_secular_drift_noncritical` (`N11_SECULAR_DRIFT_NONCRITICAL`, Boettiger & Hastings 2012):
     `X(t) = mu(tau(t)) + U(t)` con `Re(lambda_max(A_0)) == -0.45` constante (`dRe(lambda)/dt == 0`),
     deriva suave `psi(tau)` e inflación de varianza `1 + eta_sigma * tau`.
  3. `generate_n7_wdi_macro_retrospective` (`N7_WDI_MACRO_RETROSPECTIVE`, `Q2`):
     panel multi-país con shocks macro globales, episodios de hiperinflación (`wdi_cpi_asinh`),
     desempleo OIT (`1991+`) y voto anti-incumbente simétrico sin acoplamiento ideológico (`K = 0`).
  4. `generate_n12_mechanical_enp_hazard` (`N12_MECHANICAL_ENP_HAZARD`, `Q4 Arm 4B.1`):
     panel global de supervivencia de gabinetes (`47` países, `>= 600` episodios regulares) con
     `beta_era == 0.0`, fragmentación creciente post-1996 (`ENP`) y filas `caretaker` / pacto COL.
  5. `generate_n8_panel_monotone_coupled` (`N8_PANEL_MONOTONE_COUPLED`, `Q5` Driscoll-Kraay):
     panel multi-país lineal monótono espacialmente correlacionado (`gamma == 0`, bisagras `== 0`).

Preserva `oracles/nulls.py` intacto byte a byte. Cero E/S y cero importación de `politopus/`.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.linalg import expm, solve_continuous_lyapunov

from oracles.noise import apply_dual_noise
from oracles.nulls import simulate_ou_1d_exact
from oracles.truth import AnalyticalTruth, GridDesign, OracleSample, ensure_f64_c


@dataclass(frozen=True)
class N7WdiPanelSample:
    """Panel sintético multi-país `N7_WDI_MACRO_RETROSPECTIVE` para certificar `politopus/sync_v2.py`."""

    oracle_id: str
    t_years: np.ndarray
    year_ref: np.ndarray
    entries: Tuple[Dict[str, Any], ...]
    wdi_controls_by_country: Dict[str, Dict[int, Dict[str, float]]]
    truth: AnalyticalTruth


@dataclass(frozen=True)
class N12CabinetPanelSample:
    """Panel sintético de episodios de gabinete `N12_MECHANICAL_ENP_HAZARD` para certificar `Q4 Arm 4B.1`."""

    oracle_id: str
    episodes: Tuple[Dict[str, Any], ...]
    n_countries: int
    n_regular_episodes: int
    beta_era_true: float
    beta_enp_true: float
    truth: AnalyticalTruth


@dataclass(frozen=True)
class N8PanelMonotoneSample:
    """Panel sintético lineal monótono espacialmente correlacionado para certificar `Q5` Paso 1."""

    oracle_id: str
    observations: Tuple[Dict[str, Any], ...]
    n_countries: int
    n_years: int
    truth: AnalyticalTruth


def generate_n10_signed_honeymoon_wear_zoh(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    k_spell: float = 2.0,
    lambda_turn: float = 0.14,
    h_0: float = 0.85,
    tau_h_yr: float = 0.75,
    beta_w_per_yr: float = 0.14,
    tau_cap_yr: float = 8.0,
    theta_a_per_yr: float = 0.45,
    sigma_a: float = 1.0,
    bloc_tanh_scale_rile: float = 25.0,
    tau_half_stock_yr: float = 8.0,
    discrete_dpi_mode: bool = False,
) -> OracleSample:
    """
    `N10_ZOH_ALTERNATION_INDEPENDENT` v2.0 (`R-G2-V2-1`):
      - Renovación de mandatos independiente `Delta_T_m ~ Gamma(k_spell, 1/(k_spell*lambda_turn))`.
      - Magnitud programática alternante `R_cab_m = (-1)^m * I_0 * U_m`, `U_m ~ U(12, 45)`,
        `I_bloc(t) = tanh(R_cab_m / 25.0)` (o `+-1.0` si `discrete_dpi_mode=True`).
      - Desgaste intra-mandato + luna de miel `A_net(t) = h_0 exp(-tau/tau_h) - beta_w min(tau, tau_cap) + u_OU(t)`.
      - Par conjugado de paridad homogénea:
            X0 = I_bloc(t) * A_net(t)
            X1 = D_8(t), solución analítica exacta de dD_8/dt = (ln 2 / tau_half) * (I_bloc(t) - D_8(t)).
    """
    t = ensure_f64_c(design.t_years)
    n = t.size
    t_burn_start = float(t[0]) - 40.0
    t_end = float(t[-1]) + 0.5

    k_val = max(float(k_spell), 0.25)
    lam_val = max(float(lambda_turn), 1e-3)
    theta_gamma = 1.0 / (k_val * lam_val)

    # Generar secuencia completa de mandatos [t_start_m, t_end_m, I_bloc_m]
    spell_starts: List[float] = [t_burn_start]
    spell_signs: List[float] = []
    cur_t = t_burn_start
    sign_m = 1.0 if float(rng.random()) >= 0.5 else -1.0
    while cur_t < t_end:
        if discrete_dpi_mode:
            i_bloc_m = float(sign_m)
        else:
            u_m = float(rng.uniform(12.0, 45.0))
            i_bloc_m = math.tanh((sign_m * u_m) / max(float(bloc_tanh_scale_rile), 1e-6))
        spell_signs.append(i_bloc_m)
        dt_m = max(float(rng.gamma(shape=k_val, scale=theta_gamma)), 0.50)
        cur_t += dt_m
        spell_starts.append(cur_t)
        sign_m = -sign_m

    # u_OU(t) estacionario exacto independiente de los relevos
    ou_stat_std = float(sigma_a) / math.sqrt(max(2.0 * float(theta_a_per_yr), 1e-6))
    u_ou = simulate_ou_1d_exact(t, float(theta_a_per_yr), ou_stat_std, rng)

    gamma_stock = math.log(2.0) / max(float(tau_half_stock_yr), 0.25)
    x0 = np.empty(n, dtype=np.float64)
    x1 = np.empty(n, dtype=np.float64)

    d_val = 0.0
    sw_idx = 0
    prev_t = t_burn_start
    n_spells = len(spell_signs)

    for i in range(n):
        target_t = float(t[i])
        while sw_idx + 1 < n_spells and spell_starts[sw_idx + 1] <= target_t:
            nxt_t = spell_starts[sw_idx + 1]
            dt_seg = max(0.0, nxt_t - prev_t)
            ib_cur = spell_signs[sw_idx]
            d_val = ib_cur + (d_val - ib_cur) * math.exp(-gamma_stock * dt_seg)
            prev_t = nxt_t
            sw_idx += 1

        dt_rem = max(0.0, target_t - prev_t)
        ib_now = spell_signs[sw_idx]
        d_val = ib_now + (d_val - ib_now) * math.exp(-gamma_stock * dt_rem)
        prev_t = target_t

        tau_elapsed = max(0.0, target_t - spell_starts[sw_idx])
        a_net = (
            float(h_0) * math.exp(-tau_elapsed / max(float(tau_h_yr), 1e-6))
            - float(beta_w_per_yr) * min(tau_elapsed, float(tau_cap_yr))
            + float(u_ou[i])
        )
        x0[i] = ib_now * a_net
        x1[i] = d_val

    for arr in (x0, x1):
        sd = float(np.std(arr, ddof=1))
        if sd > 1e-12:
            arr[:] = (arr - float(np.mean(arr))) / sd

    X_clean = ensure_f64_c(np.column_stack((x0, x1)))
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)
    truth = AnalyticalTruth(
        oracle_id="N10_ZOH_ALTERNATION_INDEPENDENT_V2",
        is_null=True,
        has_true_cycle=False,
        has_true_chirality=False,
        has_true_horseshoe=False,
        true_eigenvalues_real=(-float(theta_a_per_yr), -gamma_stock),
        true_eigenvalues_imag=(0.0, 0.0),
        true_lz_sign=0,
        pair_mode="conjugate_2d",
        notes=(
            f"Nulo duro N10 v2.0 (k_spell={k_val}, lambda={lam_val}, "
            f"mode={'DPI_discrete' if discrete_dpi_mode else 'tanh_Rcab_25'}): "
            "desgaste + luna de miel firmados por alternancia independiente."
        ),
    )
    return OracleSample(
        "N10_ZOH_ALTERNATION_INDEPENDENT_V2",
        design.design_id,
        regime,
        t,
        X_clean,
        X_obs,
        se_obs,
        truth,
    )


def generate_n11_secular_drift_noncritical(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    theta_1: float = 0.38,
    theta_2: float = 0.52,
    kappa_12: float = 0.10,
    kappa_21: float = -0.08,
    delta_1_sd: float = 1.8,
    delta_2_sd: float = -1.4,
    eta_sigma: float = 0.80,
    b0_var: Tuple[float, float] = (0.55, 0.45),
) -> OracleSample:
    """
    `N11_SECULAR_DRIFT_NONCRITICAL` (`R-G2-V2-2`, Boettiger & Hastings 2012):
      - SDE 2D no-crítica con matriz constante `A_0 = [[-0.38, 0.10], [-0.08, -0.52]]`,
        `Re(lambda_max(A_0)) == -0.45` constante (`dRe(lambda)/dt == 0`).
      - Inflación de varianza sin bifurcación `Q(tau) = (1 + eta_sigma * tau) * diag(0.55, 0.45)`.
      - Deriva secular suave de media `mu_j(tau) = delta_j * sigma_{U,j} * (0.65*tau + 0.35*tanh(3*(tau-0.5)))`.
    """
    t = ensure_f64_c(design.t_years)
    n = t.size
    span = max(float(t[-1] - t[0]), 1e-6)
    tau = (t - float(t[0])) / span

    A0 = np.array(
        [[-float(theta_1), float(kappa_12)], [float(kappa_21), -float(theta_2)]],
        dtype=np.float64,
    )
    Q0 = np.diag([float(b0_var[0]), float(b0_var[1])]).astype(np.float64)
    sigma0 = solve_continuous_lyapunov(A0, -Q0)
    sigma0 = 0.5 * (sigma0 + sigma0.T)
    sig_u1 = math.sqrt(max(float(sigma0[0, 0]), 1e-12))
    sig_u2 = math.sqrt(max(float(sigma0[1, 1]), 1e-12))

    # Estado inicial estacionario en tau=0
    w0, v0 = np.linalg.eigh(sigma0)
    L0 = v0 @ np.diag(np.sqrt(np.maximum(w0, 0.0)))
    U = np.empty((n, 2), dtype=np.float64)
    U[0] = L0 @ rng.standard_normal(2)

    for i in range(n - 1):
        dt_i = float(t[i + 1] - t[i])
        n_sub = max(1, int(math.ceil(dt_i / 0.25)))
        h = dt_i / float(n_sub)
        Phi_h = expm(A0 * h)
        base_cov = sigma0 - Phi_h @ sigma0 @ Phi_h.T
        base_cov = 0.5 * (base_cov + base_cov.T)
        ws, vs = np.linalg.eigh(base_cov)
        L_base = vs @ np.diag(np.sqrt(np.maximum(ws, 0.0)))

        u_cur = U[i].copy()
        for s in range(n_sub):
            t_mid = float(t[i]) + (s + 0.5) * h
            tau_mid = float(np.clip((t_mid - float(t[0])) / span, 0.0, 1.0))
            noise_scale = math.sqrt(max(1.0 + float(eta_sigma) * tau_mid, 1e-6))
            u_cur = Phi_h @ u_cur + (noise_scale * (L_base @ rng.standard_normal(2)))
        U[i + 1] = u_cur

    psi = 0.65 * tau + 0.35 * np.tanh(3.0 * (tau - 0.5))
    mu_1 = float(delta_1_sd) * sig_u1 * psi
    mu_2 = float(delta_2_sd) * sig_u2 * psi
    X_clean = ensure_f64_c(np.column_stack((mu_1 + U[:, 0], mu_2 + U[:, 1])))
    X_obs, se_obs = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)

    eigs = np.linalg.eigvals(A0)
    re_eigs = tuple(sorted(float(np.real(e)) for e in eigs))
    im_eigs = tuple(sorted(float(np.imag(e)) for e in eigs))

    truth = AnalyticalTruth(
        oracle_id="N11_SECULAR_DRIFT_NONCRITICAL",
        is_null=True,
        has_true_cycle=False,
        has_true_chirality=False,
        has_true_horseshoe=False,
        true_eigenvalues_real=(re_eigs[0], re_eigs[1]),
        true_eigenvalues_imag=(im_eigs[0], im_eigs[1]),
        true_lz_sign=0,
        pair_mode=design.pair_mode,
        notes=(
            f"Deriva secular no-crítica Boettiger-Hastings (Re(lambda_max)={re_eigs[-1]:.3f} cte, "
            f"delta=({delta_1_sd},{delta_2_sd}) SD, eta_sigma={eta_sigma})."
        ),
        extra={"re_lambda_max_constant": round(re_eigs[-1], 6), "d_re_lambda_dt": 0.0},
    )
    return OracleSample(
        "N11_SECULAR_DRIFT_NONCRITICAL",
        design.design_id,
        regime,
        t,
        X_clean,
        X_obs,
        se_obs,
        truth,
    )


def generate_n7_wdi_macro_retrospective(
    design: GridDesign,
    regime: str,
    rng: np.random.Generator,
    *,
    n_countries: int = 12,
    macro_beta_cpi: float = 0.55,
    macro_beta_gdp: float = -0.50,
    macro_beta_unemp: float = 0.35,
    hyperinfl_prob: float = 0.03,
) -> N7WdiPanelSample:
    """
    `N7_WDI_MACRO_RETROSPECTIVE` (`R-G2-V2-7` / `Q2`):
      Panel multi-país donde la sincronización aparente proviene EXCLUSIVAMENTE de shocks
      macroeconómicos comunes WDI (`wdi_cpi_asinh`, `wdi_gdp_growth_pct`, `wdi_unemp_ilo_pct`)
      incluyendo episodios de hiperinflación (`> 500%`) y voto anti-incumbente simétrico,
      con acoplamiento de fase ideológico verdadero `K == 0`.
    """
    t = ensure_f64_c(design.t_years)
    n = t.size
    yr_ref = np.floor(t).astype(np.int32)

    # Factores globales comunes (inflación, PIB y desempleo OIT)
    g_gdp = simulate_ou_1d_exact(t, 0.45, 2.2, rng)
    g_cpi_asinh = simulate_ou_1d_exact(t, 0.35, 0.70, rng)
    g_unemp = simulate_ou_1d_exact(t, 0.28, 1.8, rng)

    # Años de shock global extremo (bit 0 de exog_shock_flag)
    crisis_thr = float(np.quantile(g_gdp, 0.12))
    shock_bit0 = (g_gdp <= crisis_thr).astype(np.uint8)

    # Medias globales del panel para el escudo WDI
    cpi_asinh_mat = np.empty((n_countries, n), dtype=np.float64)
    gdp_mat = np.empty((n_countries, n), dtype=np.float64)
    unemp_ilo_mat = np.full((n_countries, n), np.nan, dtype=np.float64)

    for c in range(n_countries):
        gdp_c = 2.4 + g_gdp + simulate_ou_1d_exact(t, 0.65, 1.5, rng)
        cpi_base = 5.0 + 6.0 * g_cpi_asinh + 3.0 * simulate_ou_1d_exact(t, 0.50, 1.0, rng)
        # Inyectar hiperinflación puntual en algunos países (< 1995 o cola extrema)
        if c % 4 == 0:
            hi_mask = rng.random(n) < float(hyperinfl_prob)
            cpi_base = np.where(hi_mask, rng.uniform(400.0, 2200.0, size=n), cpi_base)
        cpi_asinh_c = np.arcsinh(cpi_base / 10.0)
        unemp_c = np.clip(7.5 + g_unemp + simulate_ou_1d_exact(t, 0.35, 1.6, rng), 1.5, 28.0)

        gdp_mat[c] = gdp_c
        cpi_asinh_mat[c] = cpi_asinh_c
        # OIT disponible estrictamente desde 1991 (jamás concatenado antes)
        unemp_ilo_mat[c] = np.where(yr_ref >= 1991, unemp_c, np.nan)

    glob_mean_cpi = np.mean(cpi_asinh_mat, axis=0)
    glob_mean_gdp = np.mean(gdp_mat, axis=0)

    entries: List[Dict[str, Any]] = []
    wdi_controls: Dict[str, Dict[int, Dict[str, float]]] = {}

    for c in range(n_countries):
        iso = f"S{c + 1:02d}"
        # Ciclo incumbente independiente por país (alternancia sin sincronía ideológica)
        inc_sign = np.where(np.sin(2.0 * math.pi * (t - float(t[0])) / (7.5 + 0.6 * c) + rng.uniform(0, 6.28)) >= 0, 1.0, -1.0)
        # Voto anti-incumbente simétrico + deriva común macro que desaparece al residualizar WDI
        u_eff = np.where(np.isfinite(unemp_ilo_mat[c]), unemp_ilo_mat[c] - 7.5, 0.0)
        macro_drive = (
            float(macro_beta_cpi) * cpi_asinh_mat[c]
            + float(macro_beta_gdp) * (gdp_mat[c] - 2.4) / 2.2
            + float(macro_beta_unemp) * (u_eff / 2.0)
        )
        idio0 = simulate_ou_1d_exact(t, 0.32 + 0.02 * (c % 5), 1.0, rng)
        idio1 = simulate_ou_1d_exact(t, 0.42 + 0.02 * (c % 4), 1.0, rng)

        # Canal 0 direccional (contaminado por factor macro común antes de residualizar)
        x0 = 0.85 * macro_drive + 0.65 * idio0
        # Canal 1 auxiliar (polarización / ruido independiente)
        x1 = idio1
        X_clean = ensure_f64_c(np.column_stack((x0, x1)))
        X_obs, _ = apply_dual_noise(X_clean, t, design=design, regime=regime, rng=rng)

        # Aprobación/desempeño anti-incumbente puro (simétrico ante malas noticias macro)
        inc_approval = -0.70 * macro_drive + 0.70 * simulate_ou_1d_exact(t, 0.50, 1.0, rng)

        entries.append(
            {
                "country_iso3": iso,
                "t_years": t.copy(),
                "year_ref": yr_ref.copy(),
                "X": X_obs,
                "pair_mode": "ideology_polarization",
                "exog_shock_flag": shock_bit0.copy(),
                "incumbent_bloc_sign": inc_sign,
                "incumbent_net_eval": inc_approval,
            }
        )
        wdi_controls[iso] = {
            int(yr_ref[i]): {
                "wdi_cpi_asinh": float(cpi_asinh_mat[c, i]),
                "wdi_gdp_growth_pct": float(gdp_mat[c, i]),
                "wdi_unemp_ilo_pct": float(unemp_ilo_mat[c, i]) if np.isfinite(unemp_ilo_mat[c, i]) else math.nan,
                "global_mean_cpi_asinh": float(glob_mean_cpi[i]),
                "global_mean_gdp_growth_pct": float(glob_mean_gdp[i]),
            }
            for i in range(n)
        }

    truth = AnalyticalTruth(
        oracle_id="N7_WDI_MACRO_RETROSPECTIVE",
        is_null=True,
        has_true_cycle=False,
        has_true_sync=False,
        true_kuramoto_k=0.0,
        pair_mode="ideology_polarization",
        notes="Panel multi-país con shock macro común WDI (hiperinflación asinh + PIB + OIT 1991+) y K=0.",
    )
    return N7WdiPanelSample(
        oracle_id="N7_WDI_MACRO_RETROSPECTIVE",
        t_years=t,
        year_ref=yr_ref,
        entries=tuple(entries),
        wdi_controls_by_country=wdi_controls,
        truth=truth,
    )


def generate_n12_mechanical_enp_hazard(
    rng: np.random.Generator,
    *,
    n_countries: int = 47,
    episodes_per_country: int = 15,
    beta_enp: float = 0.45,
    beta_minority: float = 0.45,
    beta_coalition: float = 0.20,
    enp_shift_post1996: float = 1.60,
    beta_era_true: float = 0.0,
    include_caretaker_and_pact: bool = True,
) -> N12CabinetPanelSample:
    """
    `N12_MECHANICAL_ENP_HAZARD` (`R-G2-V2-7` / `Q4 Arm 4B.1`):
      Genera un panel sintético de `47` países (`29` ParlGov + `18` DPI, `>= 600` episodios regulares)
      con `beta_era_true == 0.0` (CERO aceleración intrínseca post-1996), pero aumento mecánico de
      fragmentación parlamentaria `ENP` tras 1996 (`+enp_shift_post1996`) y `beta_enp = +0.45`.
      Certifica que el modelo crudo detecta el sesgo mecánico mientras el modelo neto controlado por
      `ENP` mantiene `FPR <= 0.05`.
    """
    episodes: List[Dict[str, Any]] = []
    n_reg = 0

    for c in range(int(n_countries)):
        iso = "COL" if c == 29 else f"C{c + 1:02d}"
        src_kind = "PARLGOV" if c < 29 else "DPI"
        alpha_c = float(rng.normal(-0.85, 0.35))
        base_enp = float(rng.uniform(2.2, 4.4))

        cur_yr = 1975.0 if iso == "COL" else 1962.0
        for e_idx in range(int(episodes_per_country)):
            era = 1 if cur_yr >= 1996.0 else 0
            enp_val = max(1.2, base_enp + float(enp_shift_post1996) * era + float(rng.normal(0.0, 0.45)))
            minority = 1 if (src_kind == "PARLGOV" and float(rng.random()) < (0.20 + 0.06 * enp_val)) else 0
            coalition = 1 if float(rng.random()) < min(0.92, 0.25 + 0.14 * enp_val) else 0
            dur_yr = float(np.clip(rng.gamma(shape=2.0, scale=1.4), 0.35, 6.5))

            eta = (
                alpha_c
                + 0.35 * math.log(max(dur_yr, 0.25))
                + float(beta_era_true) * float(era)
                + float(beta_enp) * (enp_val - 3.5)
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
            cur_yr += max(dur_yr, 1.5)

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

    truth = AnalyticalTruth(
        oracle_id="N12_MECHANICAL_ENP_HAZARD",
        is_null=True,
        has_true_cycle=False,
        has_true_chirality=False,
        has_true_horseshoe=False,
        pair_mode="competition_2d",
        notes=(
            f"Panel de supervivencia mecánico por ENP (47 países, {n_reg} episodios regulares, "
            f"beta_era_true={beta_era_true}, beta_enp={beta_enp})."
        ),
    )
    return N12CabinetPanelSample(
        oracle_id="N12_MECHANICAL_ENP_HAZARD",
        episodes=tuple(episodes),
        n_countries=int(n_countries),
        n_regular_episodes=n_reg,
        beta_era_true=float(beta_era_true),
        beta_enp_true=float(beta_enp),
        truth=truth,
    )


def generate_n8_panel_monotone_coupled(
    rng: np.random.Generator,
    *,
    n_countries: int = 18,
    n_years: int = 30,
    slope_b: float = 0.75,
    common_factor_w: float = 0.45,
) -> N8PanelMonotoneSample:
    """
    `N8_PANEL_MONOTONE_COUPLED` (`R-G2-V2-7` / `Q5` Paso 1 Driscoll-Kraay):
      Panel espacial y temporalmente correlacionado con relación puramente lineal
      `Y_{c,t} = alpha_c + lambda_reg * t_c + slope_b * I_{c,t} + u_{c,t}`
      (`gamma == 0`, bisagras `theta_+ == theta_- == 0`).
    """
    t = 1990.5 + np.arange(int(n_years), dtype=np.float64)
    yr_arr = np.floor(t).astype(np.int32)
    t_norm = (t - float(np.mean(t))) / max(float(np.std(t)), 1e-8)

    # Factor espacial común (correlación contemporánea cross-país que Driscoll-Kraay absorbe)
    f_common = simulate_ou_1d_exact(t, 0.25, 1.0, rng)
    f_ideol_common = simulate_ou_1d_exact(t, 0.22, 1.0, rng)
    w_c = float(common_factor_w)
    w_i = math.sqrt(max(1.0 - w_c * w_c, 0.0))

    obs: List[Dict[str, Any]] = []
    regions = ("WEST_22", "LATAM_18", "CEE_8")
    for c in range(int(n_countries)):
        iso = f"P{c + 1:02d}"
        reg = regions[c % 3]
        alpha_c = float(rng.normal(0.0, 0.6))
        reg_slope = 0.12 if reg == "WEST_22" else (-0.08 if reg == "LATAM_18" else 0.05)

        i_c = 0.35 * f_ideol_common + 0.9367 * simulate_ou_1d_exact(t, 0.20, 1.0, rng)
        u_c = w_c * f_common + w_i * simulate_ou_1d_exact(t, 0.28, 0.75, rng)
        y_c = alpha_c + reg_slope * t_norm + float(slope_b) * i_c + u_c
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

    truth = AnalyticalTruth(
        oracle_id="N8_PANEL_MONOTONE_COUPLED",
        is_null=True,
        has_true_cycle=False,
        has_true_horseshoe=False,
        true_horseshoe_kappa=0.0,
        pair_mode="ideology_polarization",
        notes="Panel multi-país lineal monótono con correlación espacial y serial (curvatura/bisagras = 0).",
    )
    return N8PanelMonotoneSample(
        oracle_id="N8_PANEL_MONOTONE_COUPLED",
        observations=tuple(obs),
        n_countries=int(n_countries),
        n_years=int(n_years),
        truth=truth,
    )
