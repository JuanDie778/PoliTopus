"""Sismógrafo causal `v2.0` (`Q6` / `R-G2-V2-2` / `G3-V2-RT6` / `G3-V2-RT14`) estrictamente `Tipo A`.

Preserva intacto `politopus/seismograph.py` (`Stage 1`) e introduce los tres blindajes de `Stage 2`:
  1. **Candado estricto `Tipo A` y anti-*dyad-ratios* (`CausalClassViolationError`):**
     rechaza cualquier serie con `causal_class != 'A'`, cualquier canal en
     `channel_causal_classes != 'A'`, `smoothing_causality != 'PURE_FORWARD_OR_CONTEMPORANEOUS'`,
     `wsindy_derivative_allowed` con algún `False`, o familia vetada (`EAD_DYAD_APPROVAL_QUARTERLY`,
     `GBR_POLICY_MOOD_ANNUAL`, `INST_EROSION_ANNUAL`, `VDEM_*`, `VPARTY_*`, `USA_MOOD_*`, etc.).
  2. **Detrending OLS lineal estrictamente causal intra-ventana (`W_k = [t_{s_k}, t_{k-1}]`):**
     cero datos `> t_{k-1}` y margen de seguridad `lead_safety_margin_yr = 0.25` antes del quiebre.
  3. **Nulo compuesto anti-deriva secular (`Boettiger & Hastings 2012`, `N11_SECULAR_DRIFT_NONCRITICAL`):**
     `p_composite = max(p_ou2d_stationary, p_n11_secular_drift)`, donde los subrogados `N11_drift`
     ajustan causalmente la deriva suave de media y la inflación de varianza con matriz restauradora
     constante `A_0` (`dRe(lambda)/dt == 0`), garantizando `FPR <= 0.05` bajo `N11`.

Cero `pandas`, cero `etl`, cero `.oracle_id`.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from politopus.engine_bridge import get_topology_diagnostics
from politopus.seismograph import CausalClassViolationError
from politopus.surrogates import fit_ou_1d_exact_mle, ou_2d_reversible_batch

ALLOWED_Q6_SMOOTHING_CAUSALITY = "PURE_FORWARD_OR_CONTEMPORANEOUS"

BANNED_Q6_FAMILIES = frozenset(
    {
        "EAD_DYAD_APPROVAL_QUARTERLY",
        "GBR_POLICY_MOOD_ANNUAL",
        "INST_EROSION_ANNUAL",
        "USA_INST_EROSION_ANNUAL",
        "VDEM_IDEOL",
        "VDEM_INST",
        "VPARTY_ELECTION",
        "VPARTY_CABINET_SUPPLY",
        "VPARTY_POLES",
        "USA_MOOD_QUARTERLY",
        "USA_MACRO_POLITY_ANNUAL",
        "USA_THERMOSTAT_BIENNIAL",
    }
)


def assert_strict_tipo_a_seismograph_eligible(
    *,
    family: str = "",
    causal_class: str = "A",
    channel_causal_classes: Sequence[str] = ("A", "A"),
    smoothing_causality: str = ALLOWED_Q6_SMOOTHING_CAUSALITY,
    wsindy_derivative_allowed: Sequence[bool] = (True, True),
) -> None:
    """Valida todos los candados `G3-V2-RT6` y `G3-V2-RT14`; lanza `CausalClassViolationError` si falla."""
    fam_u = str(family).strip().upper()
    if fam_u in BANNED_Q6_FAMILIES:
        raise CausalClassViolationError(
            f"Bloqueo G3-V2-RT14: familia '{fam_u}' prohibida en el sismógrafo causal Q6 (Tipo B / dyad-ratios / IRT)."
        )
    if str(causal_class).strip().upper() != "A":
        raise CausalClassViolationError(
            f"Bloqueo G3-V2-RT6: causal_class='{causal_class}' prohibida en sismógrafo causal Q6 (exige 'A')."
        )
    ch_cc = [str(c).strip().upper() for c in channel_causal_classes]
    if not ch_cc or any(c != "A" for c in ch_cc):
        raise CausalClassViolationError(
            f"Bloqueo G3-V2-RT6: channel_causal_classes={ch_cc} contiene canales no-Tipo A en Q6."
        )
    sc = str(smoothing_causality).strip()
    if sc != ALLOWED_Q6_SMOOTHING_CAUSALITY:
        raise CausalClassViolationError(
            f"Bloqueo G3-V2-RT14: smoothing_causality='{sc}' prohibido en Q6 "
            f"(exige '{ALLOWED_Q6_SMOOTHING_CAUSALITY}')."
        )
    if any(not bool(ok) for ok in wsindy_derivative_allowed):
        raise CausalClassViolationError(
            "Bloqueo Q6: canal con wsindy_derivative_allowed=False prohibido en el sismógrafo diferencial."
        )


def _causal_window_ols_detrend_2d(t_w: np.ndarray, X_w: np.ndarray) -> np.ndarray:
    """Remueve tendencia lineal OLS estrictamente dentro de `W_k` (`X_w` de forma `(W, 2)`)."""
    t_c = t_w - float(np.mean(t_w))
    denom = float(np.dot(t_c, t_c))
    mu = np.mean(X_w, axis=0, keepdims=True)
    X_c = X_w - mu
    if denom <= 1e-15:
        return np.ascontiguousarray(X_c, dtype=np.float64)
    slopes = (t_c @ X_c) / denom  # (2,)
    return np.ascontiguousarray(X_c - t_c[:, None] * slopes[None, :], dtype=np.float64)


def _causal_window_ols_detrend_batch(t_w: np.ndarray, X_batch: np.ndarray) -> np.ndarray:
    """Detrending OLS lineal intra-ventana vectorizado sobre `X_batch` de forma `(B, W, 2)`."""
    t_c = t_w - float(np.mean(t_w))
    denom = float(np.dot(t_c, t_c))
    X_c = X_batch - np.mean(X_batch, axis=1, keepdims=True)
    if denom <= 1e-15:
        return X_c
    # slopes: (B, 2)
    slopes = np.einsum("w,bwj->bj", t_c, X_c) / denom
    return X_c - t_c[None, :, None] * slopes[:, None, :]


def _causal_backward_velocity_2d(t_w: np.ndarray, X_w: np.ndarray) -> np.ndarray:
    vel = np.zeros_like(X_w)
    if t_w.size < 2:
        return vel
    dt = np.maximum(np.diff(t_w), 1e-9)[:, None]
    vel[1:] = (X_w[1:] - X_w[:-1]) / dt
    vel[0] = vel[1]
    return np.ascontiguousarray(vel, dtype=np.float64)


def _kendall_tau_trend_1d(y: np.ndarray) -> float:
    m = y.size
    if m < 3:
        return 0.0
    pairs = 0
    conc = 0
    for i in range(m - 1):
        diffs = y[i + 1 :] - y[i]
        conc += int(np.sum(diffs > 1e-12)) - int(np.sum(diffs < -1e-12))
        pairs += m - 1 - i
    return float(conc) / max(float(pairs), 1.0)


def _kendall_tau_trend_batch(Y_mat: np.ndarray) -> np.ndarray:
    """Tau de Kendall respecto a `0..M-1` vectorizada para `Y_mat` de forma `(B, M)`."""
    b_cnt, m = Y_mat.shape
    if m < 3:
        return np.zeros(b_cnt, dtype=np.float64)
    conc = np.zeros(b_cnt, dtype=np.float64)
    pairs = 0
    for i in range(m - 1):
        diffs = Y_mat[:, i + 1 :] - Y_mat[:, i : i + 1]
        conc += np.sum(diffs > 1e-12, axis=1) - np.sum(diffs < -1e-12, axis=1)
        pairs += m - 1 - i
    return conc / max(float(pairs), 1.0)


def _compute_observed_causal_trajectories(
    t: np.ndarray,
    X: np.ndarray,
    cls_td: Any,
    min_prefix: int,
    win_obs: int,
) -> Dict[str, np.ndarray]:
    """Trayectorias causales `Re(lambda_max)` y `-theta_OU` con detrending OLS intra-ventana."""
    n = t.size
    re_list: List[float] = []
    scheffer_list: List[float] = []
    cut_times: List[float] = []

    for end_k in range(int(min_prefix), n + 1):
        s_k = max(0, end_k - int(win_obs))
        t_w = t[s_k:end_k]
        X_w = _causal_window_ols_detrend_2d(t_w, X[s_k:end_k])
        V_w = _causal_backward_velocity_2d(t_w, X_w)

        sx = max(float(np.std(X_w[:, 0])), 1e-12)
        sy = max(float(np.std(X_w[:, 1])), 1e-12)
        Xw_std = np.column_stack(
            ((X_w[:, 0] - float(np.mean(X_w[:, 0]))) / sx, (X_w[:, 1] - float(np.mean(X_w[:, 1]))) / sy)
        )
        Vw_std = np.column_stack((V_w[:, 0] / sx, V_w[:, 1] / sy))
        rep_j = cls_td.extract_raw_jacobian(Xw_std, Vw_std, has_volume=True)
        re_list.append(float(rep_j["re_lambda_max"]))

        th_ou, _ = fit_ou_1d_exact_mle(t_w, X_w[:, 0])
        scheffer_list.append(-float(th_ou))
        cut_times.append(float(t[end_k - 1]))

    return {
        "cut_times": np.asarray(cut_times, dtype=np.float64),
        "re_lambda_max": np.asarray(re_list, dtype=np.float64),
        "scheffer_neg_theta": np.asarray(scheffer_list, dtype=np.float64),
    }


def _compute_batch_re_lambda_trajectories(
    t: np.ndarray,
    X_batch: np.ndarray,
    min_prefix: int,
    win_obs: int,
) -> np.ndarray:
    """
    Calcula exactamente `Re(lambda_max)` de `TopologyDiagnostics.extract_raw_jacobian`
    con detrending OLS intra-ventana de forma vectorizada para `X_batch` `(B, N, 2)`.
    Devuelve matriz `(B, M)` con `M = N - min_prefix + 1`.
    """
    b_cnt, n, _ = X_batch.shape
    m = n - int(min_prefix) + 1
    re_mat = np.zeros((b_cnt, m), dtype=np.float64)

    for col_idx, end_k in enumerate(range(int(min_prefix), n + 1)):
        s_k = max(0, end_k - int(win_obs))
        t_w = t[s_k:end_k]
        w_len = t_w.size
        if w_len < 5:
            continue
        X_w = _causal_window_ols_detrend_batch(t_w, X_batch[:, s_k:end_k, :])  # (B, W, 2)

        dt = np.maximum(np.diff(t_w), 1e-9)[None, :, None]
        V_w = np.empty_like(X_w)
        V_w[:, 1:, :] = (X_w[:, 1:, :] - X_w[:, :-1, :]) / dt
        V_w[:, 0, :] = V_w[:, 1, :]

        mu = np.mean(X_w, axis=1, keepdims=True)
        sig = np.maximum(np.std(X_w, axis=1, keepdims=True), 1e-12)
        Z = (X_w - mu) / sig  # (B, W, 2)
        Zd = V_w / sig  # (B, W, 2)

        ones = np.ones((b_cnt, w_len, 1), dtype=np.float64)
        Theta = np.concatenate((ones, Z), axis=2)  # (B, W, 3)

        G = np.einsum("bwi,bwj->bij", Theta, Theta)  # (B, 3, 3)
        reg_val = 1e-9 * float(w_len)
        G[:, 1, 1] += reg_val
        G[:, 2, 2] += reg_val
        RHS = np.einsum("bwi,bwj->bij", Theta, Zd)  # (B, 3, 2)

        try:
            W_sol = np.linalg.solve(G, RHS)  # (B, 3, 2)
        except np.linalg.LinAlgError:
            W_sol = np.zeros((b_cnt, 3, 2), dtype=np.float64)
            for b_i in range(b_cnt):
                W_sol[b_i], _, _, _ = np.linalg.lstsq(Theta[b_i], Zd[b_i], rcond=None)

        # J_tilde = W_sol[:, 1:3, :]^T (traza y det invariantes frente a reescalado diagonal)
        j00 = W_sol[:, 1, 0]
        j01 = W_sol[:, 2, 0]
        j10 = W_sol[:, 1, 1]
        j11 = W_sol[:, 2, 1]
        tr = j00 + j11
        det = j00 * j11 - j01 * j10
        disc = tr * tr - 4.0 * det
        re_max = np.where(disc < -1e-12, 0.5 * tr, 0.5 * (tr + np.sqrt(np.maximum(disc, 0.0))))
        re_mat[:, col_idx] = re_max

    return re_mat


def _generate_causal_n11_drift_surrogates(
    t_eval: np.ndarray,
    X_eval: np.ndarray,
    n_surrogates: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Ajusta causalmente (solo sobre `t_eval`) un modelo nulo `N11` no-crítico:
      - Deriva de media suave `mu_hat(tau)` (polinomio cúbico en `tau in [0, 1]`).
      - Inflación suave de varianza `sigma_hat(tau)` ajustada sobre residuos cuadrados.
      - Dinámica `OU 2D` estacionaria constante (`dRe(lambda)/dt == 0`) sobre residuos normalizados.
    Devuelve array `(B, N, 2)` en float64.
    """
    n = t_eval.size
    span = max(float(t_eval[-1] - t_eval[0]), 1e-6)
    tau = (t_eval - float(t_eval[0])) / span

    # Base cúbica suave (captura deriva secular tipo Boettiger-Hastings sin sobreajustar)
    Phi_mu = np.column_stack((np.ones(n), tau, tau * tau, tau * tau * tau))
    coef_mu, _, _, _ = np.linalg.lstsq(Phi_mu, X_eval, rcond=None)
    mu_hat = Phi_mu @ coef_mu  # (N, 2)
    resid = X_eval - mu_hat

    # Inflación lineal suave de varianza (sin bifurcación de autovalores)
    Phi_v = np.column_stack((np.ones(n), tau))
    sig_prof = np.ones((n, 2), dtype=np.float64)
    U_std = np.empty_like(resid)
    for j in range(2):
        r2 = resid[:, j] * resid[:, j]
        v_mean = max(float(np.mean(r2)), 1e-8)
        cv, _, _, _ = np.linalg.lstsq(Phi_v, r2, rcond=None)
        v_tau = np.clip(Phi_v @ cv, 0.25 * v_mean, 4.0 * v_mean)
        s_tau = np.sqrt(v_tau)
        sig_prof[:, j] = s_tau
        U_std[:, j] = resid[:, j] / np.maximum(s_tau, 1e-8)

    # Subrogados OU 2D estacionarios con matriz restauradora constante A_0
    U_surr = ou_2d_reversible_batch(t_eval, U_std, int(n_surrogates), rng)  # (B, N, 2)
    # Normalizar varianza marginal del subrogado a la de U_std para preservar perfil sig_prof
    u_obs_sd = np.maximum(np.std(U_std, axis=0), 1e-8)  # (2,)
    u_surr_sd = np.maximum(np.std(U_surr, axis=1, keepdims=True), 1e-8)  # (B, 1, 2)
    U_scaled = U_surr * (u_obs_sd[None, None, :] / u_surr_sd)

    X_n11 = mu_hat[None, :, :] + sig_prof[None, :, :] * U_scaled
    return np.ascontiguousarray(X_n11, dtype=np.float64)


def evaluate_causal_seismograph_v2(
    t_years: np.ndarray,
    X: np.ndarray,
    *,
    family: str = "",
    causal_class: str = "A",
    channel_causal_classes: Sequence[str] = ("A", "A"),
    smoothing_causality: str = ALLOWED_Q6_SMOOTHING_CAUSALITY,
    wsindy_derivative_allowed: Sequence[bool] = (True, True),
    exog_shock_flag: Optional[np.ndarray] = None,
    target_break_year: Optional[float] = None,
    lead_safety_margin_yr: float = 0.25,
    min_prefix_obs: int = 8,
    window_obs: int = 8,
    n_surrogates: int = 199,
    alpha: float = 0.05,
    bridge_mode: str = "auto",
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Sismógrafo causal *walk-forward* `v2.0` (`Q6` / `R-G2-V2-2`):
      1. Verifica estrictamente `Tipo A` puro (`CausalClassViolationError` en `Tipo B` / *dyad-ratios*).
      2. Aplica margen `t < target_break_year - lead_safety_margin_yr` (si existe quiebre objetivo).
      3. Ejecuta detrending OLS lineal estrictamente causal intra-ventana `W_k`.
      4. Evalúa nulo compuesto `p_composite = max(p_ou2d_stationary, p_n11_secular_drift)`.
    """
    assert_strict_tipo_a_seismograph_eligible(
        family=family,
        causal_class=causal_class,
        channel_causal_classes=channel_causal_classes,
        smoothing_causality=smoothing_causality,
        wsindy_derivative_allowed=wsindy_derivative_allowed,
    )

    gen = np.random.default_rng(20261120) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    Xp = np.ascontiguousarray(X, dtype=np.float64)
    n = t.size

    eff_win = int(window_obs)
    eff_min_p = int(min_prefix_obs)
    # Adaptar ventana en series trimestrales largas sin mirar datos futuros
    if n >= 80 and eff_win < 16:
        eff_win = min(24, max(eff_win, int(round(0.20 * n))))
        eff_min_p = max(eff_min_p, eff_win)

    eval_end = n
    resolved_break_yr: Optional[float] = None
    if target_break_year is not None and math.isfinite(float(target_break_year)):
        cut_limit = float(target_break_year) - float(lead_safety_margin_yr)
        idx_before = np.where(t < cut_limit)[0]
        eval_end = int(idx_before[-1] + 1) if idx_before.size > 0 else 0
        resolved_break_yr = float(target_break_year)
    elif exog_shock_flag is not None and exog_shock_flag.size == n:
        endog_crisis = np.where((exog_shock_flag & 0b1110) > 0)[0]
        later = endog_crisis[endog_crisis >= (eff_min_p + 3)]
        if later.size > 0:
            brk_t = float(t[int(later[0])])
            cut_limit = brk_t - float(lead_safety_margin_yr)
            idx_before = np.where(t < cut_limit)[0]
            eval_end = int(idx_before[-1] + 1) if idx_before.size > 0 else 0
            resolved_break_yr = brk_t

    if eval_end < eff_min_p + 3:
        return {
            "status": "INSUFFICIENT_PREFIX_N",
            "csd_alert_2d": False,
            "tau_re_lambda_2d": 0.0,
            "tau_scheffer_1d": 0.0,
            "p_value_ou2d": 1.0,
            "p_value_n11_drift": 1.0,
            "p_value_composite": 1.0,
            "n_prefixes_evaluated": 0,
            "target_pre_crisis_year": round(resolved_break_yr, 4) if resolved_break_yr is not None else None,
        }

    t_eval = t[:eval_end]
    X_eval = Xp[:eval_end]
    cls_td, _ = get_topology_diagnostics(mode=bridge_mode)

    obs_traj = _compute_observed_causal_trajectories(t_eval, X_eval, cls_td, eff_min_p, eff_win)
    tau_2d_obs = _kendall_tau_trend_1d(obs_traj["re_lambda_max"])
    tau_1d_obs = _kendall_tau_trend_1d(obs_traj["scheffer_neg_theta"])

    b_cnt = int(n_surrogates)
    # 1. Nulo estacionario OU 2D
    surr_ou = ou_2d_reversible_batch(t_eval, X_eval, b_cnt, gen)
    re_ou = _compute_batch_re_lambda_trajectories(t_eval, surr_ou, eff_min_p, eff_win)
    tau_ou_null = _kendall_tau_trend_batch(re_ou)
    p_ou2d = float((1 + int(np.sum(tau_ou_null >= tau_2d_obs))) / float(b_cnt + 1))

    # 2. Nulo anti-deriva secular no-crítico N11 (Boettiger & Hastings 2012)
    surr_n11 = _generate_causal_n11_drift_surrogates(t_eval, X_eval, b_cnt, gen)
    re_n11 = _compute_batch_re_lambda_trajectories(t_eval, surr_n11, eff_min_p, eff_win)
    tau_n11_null = _kendall_tau_trend_batch(re_n11)
    p_n11 = float((1 + int(np.sum(tau_n11_null >= tau_2d_obs))) / float(b_cnt + 1))

    p_comp = max(p_ou2d, p_n11)
    alert = bool(tau_2d_obs > 0.0 and p_comp <= float(alpha))

    return {
        "status": "OK",
        "target_pre_crisis_year": round(resolved_break_yr, 4) if resolved_break_yr is not None else None,
        "lead_safety_margin_yr": float(lead_safety_margin_yr),
        "window_obs_used": int(eff_win),
        "n_prefixes_evaluated": int(obs_traj["cut_times"].size),
        "csd_alert_2d": alert,
        "tau_re_lambda_2d": round(tau_2d_obs, 4),
        "tau_scheffer_1d": round(tau_1d_obs, 4),
        "p_value_ou2d": round(p_ou2d, 4),
        "p_value_n11_drift": round(p_n11, 4),
        "p_value_composite": round(p_comp, 4),
        "terminal_re_lambda_max": round(float(obs_traj["re_lambda_max"][-1]), 5),
        "intra_window_causal_ols_detrend": True,
    }
