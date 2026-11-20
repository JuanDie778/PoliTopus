"""Sismógrafo causal 2D `H1d` estrictamente restringido a canales `Tipo A` (Ajuste 2).

Cumplimiento normativo (`DATA_QUALITY_SPEC.md` v1.1 §3 y §5):
  - Lanza `CausalClassViolationError` si se invoca sobre cualquier serie `Tipo B` (`V-Dem`,
    `V-Party`, `Voteview`, `Stimson`), impidiendo atribuir capacidad de alerta temprana en
    tiempo real a variables retro-codificadas ex-post.
  - En series `Tipo A` (`PARLGOV_COMPETITION`), evalúa de forma estrictamente causal por
    prefijos `[:k]` (`t_years[k-1] < event_t`, cero *look-ahead*):
      1. Indicador 2D: trayectoria causal de `Re(lambda_max(J_raw))` vía `engine_bridge` con
         diferencias hacia atrás irregulares sobre la ventana reciente.
      2. Benchmark 1D `Scheffer AR(1)`: tasa continua de retorno `-theta_OU` (equivalente a
         autocorrelación lag-1 corregida por `Delta t_i`) y varianza móvil.
      3. Contraste de tendencia Kendall `tau` frente a `B` prefijos causales `OU 2D` reversibles.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

from politopus.engine_bridge import get_topology_diagnostics
from politopus.surrogates import fit_ou_1d_exact_mle, ou_2d_reversible_batch


class CausalClassViolationError(PermissionError):
    """Bloqueo contra uso predictivo/sismográfico de series retrospectivas `Tipo B`."""


def _causal_backward_velocity_2d(t_sub: np.ndarray, X_sub: np.ndarray) -> np.ndarray:
    """Derivada estrictamente hacia atrás `t_i - t_{i-1}` (cero información futura `> i`)."""
    n = t_sub.size
    vel = np.zeros_like(X_sub)
    if n < 2:
        return vel
    dt = np.maximum(np.diff(t_sub), 1e-9)[:, None]
    vel[1:] = (X_sub[1:] - X_sub[:-1]) / dt
    vel[0] = vel[1]
    return np.ascontiguousarray(vel, dtype=np.float64)


def _kendall_tau_trend(y: np.ndarray) -> float:
    """Tau de Kendall de una serie respecto al índice temporal creciente `0..M-1`."""
    m = y.size
    if m < 3:
        return 0.0
    pairs = 0
    conc = 0
    for i in range(m - 1):
        diffs = y[i + 1 :] - y[i]
        pos = int(np.sum(diffs > 1e-12))
        neg = int(np.sum(diffs < -1e-12))
        conc += pos - neg
        pairs += m - 1 - i
    return float(conc) / max(float(pairs), 1.0)


def _compute_prefix_trajectories(
    t: np.ndarray,
    X: np.ndarray,
    cls_td: Any,
    min_prefix: int,
    win_obs: int,
) -> Dict[str, np.ndarray]:
    n = t.size
    re_list: List[float] = []
    scheffer_list: List[float] = []
    var_list: List[float] = []
    cut_times: List[float] = []

    for end_k in range(int(min_prefix), n + 1):
        s_k = max(0, end_k - int(win_obs))
        t_w = t[s_k:end_k]
        X_w = X[s_k:end_k]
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
        # Critical Slowing Down => pérdida de fuerza restauradora: -theta_OU sube hacia 0
        scheffer_list.append(-float(th_ou))
        var_list.append(float(np.var(X_w[:, 0], ddof=1)))
        cut_times.append(float(t[end_k - 1]))

    return {
        "cut_times": np.asarray(cut_times, dtype=np.float64),
        "re_lambda_max": np.asarray(re_list, dtype=np.float64),
        "scheffer_neg_theta": np.asarray(scheffer_list, dtype=np.float64),
        "rolling_var_ch0": np.asarray(var_list, dtype=np.float64),
    }


def evaluate_causal_seismograph(
    t_years: np.ndarray,
    X: np.ndarray,
    *,
    causal_class: str,
    exog_shock_flag: Optional[np.ndarray] = None,
    min_prefix_obs: int = 8,
    window_obs: int = 8,
    n_surrogates: int = 199,
    alpha: float = 0.05,
    bridge_mode: str = "auto",
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Ejecuta el sismógrafo causal *walk-forward* exclusivamente cuando `causal_class == 'A'`.
    Si existen banderas de crisis/recesión/transición (`exog_shock_flag > 0`) posteriores a
    `min_prefix_obs`, evalúa el prefijo estrictamente anterior (`cut_t < first_post_warmup_crisis_t`);
    en caso contrario evalúa la trayectoria causal completa del tramo.
    """
    if str(causal_class).strip().upper() != "A":
        raise CausalClassViolationError(
            f"Bloqueo H1d (Spec §3): sismógrafo causal prohibido en series Tipo '{causal_class}'."
        )

    gen = np.random.default_rng(20261120) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    Xp = np.ascontiguousarray(X, dtype=np.float64)
    n = t.size

    if n < int(min_prefix_obs) + 3:
        return {
            "status": "INSUFFICIENT_PREFIX_N",
            "csd_alert_2d": False,
            "scheffer_alert_1d": False,
            "tau_re_lambda_2d": 0.0,
            "tau_scheffer_1d": 0.0,
            "p_value_2d": 1.0,
            "p_value_scheffer_1d": 1.0,
            "n_prefixes_evaluated": 0,
        }

    # Si hay crisis interior tras min_prefix_obs + 3, cortar estrictamente en cut_t < event_t
    eval_end = n
    target_event_year: Optional[float] = None
    if exog_shock_flag is not None and exog_shock_flag.size == n:
        # Bits 1..3 = recesión nacional, conflicto o transición de régimen
        endog_crisis = np.where((exog_shock_flag & 0b1110) > 0)[0]
        later = endog_crisis[endog_crisis >= (int(min_prefix_obs) + 3)]
        if later.size > 0:
            eval_end = int(later[0])
            target_event_year = float(t[eval_end])

    t_eval = t[:eval_end]
    X_eval = Xp[:eval_end]
    cls_td, _ = get_topology_diagnostics(mode=bridge_mode)

    obs_traj = _compute_prefix_trajectories(
        t_eval, X_eval, cls_td, int(min_prefix_obs), int(window_obs)
    )
    tau_2d_obs = _kendall_tau_trend(obs_traj["re_lambda_max"])
    tau_1d_obs = _kendall_tau_trend(obs_traj["scheffer_neg_theta"])

    b_cnt = int(n_surrogates)
    surr_2d = ou_2d_reversible_batch(t_eval, X_eval, b_cnt, gen)
    tau_2d_null = np.empty(b_cnt, dtype=np.float64)
    tau_1d_null = np.empty(b_cnt, dtype=np.float64)
    for b_i in range(b_cnt):
        tr_b = _compute_prefix_trajectories(
            t_eval, surr_2d[b_i], cls_td, int(min_prefix_obs), int(window_obs)
        )
        tau_2d_null[b_i] = _kendall_tau_trend(tr_b["re_lambda_max"])
        tau_1d_null[b_i] = _kendall_tau_trend(tr_b["scheffer_neg_theta"])

    # Alerta unilateral derecha: ascenso de Re(lambda_max) o de -theta_OU hacia 0
    p_2d = float((1 + int(np.sum(tau_2d_null >= tau_2d_obs))) / float(b_cnt + 1))
    p_1d = float((1 + int(np.sum(tau_1d_null >= tau_1d_obs))) / float(b_cnt + 1))

    return {
        "status": "OK",
        "target_pre_crisis_year": round(target_event_year, 4) if target_event_year is not None else None,
        "n_prefixes_evaluated": int(obs_traj["cut_times"].size),
        "csd_alert_2d": bool(tau_2d_obs > 0.0 and p_2d <= float(alpha)),
        "scheffer_alert_1d": bool(tau_1d_obs > 0.0 and p_1d <= float(alpha)),
        "tau_re_lambda_2d": round(tau_2d_obs, 4),
        "tau_scheffer_1d": round(tau_1d_obs, 4),
        "p_value_2d": round(p_2d, 4),
        "p_value_scheffer_1d": round(p_1d, 4),
        "terminal_re_lambda_max": round(float(obs_traj["re_lambda_max"][-1]), 5),
    }
