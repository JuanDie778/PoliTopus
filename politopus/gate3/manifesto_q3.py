"""Motor para la Pregunta #3 del Manifiesto (`Q3`: Espejo y Desfase Transatlántico `ESP` vs `COL`).

En `Stage 1 (--scope usa-only)`, emite `DEFERRED_STAGE2_GLOBAL` (`executed = False`) garantizando
que `ESP` y `COL` permanezcan 100% vírgenes en `S2_OOS`.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliSeries
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.surrogates import ols_detrend_batch, overdamped_car2_batch


def _max_lagged_ccf(x: np.ndarray, y: np.ndarray, max_lag: int = 10) -> tuple[float, int]:
    n = x.size
    best_r = -2.0
    best_lag = 0
    for lag in range(-int(max_lag), int(max_lag) + 1):
        if lag < 0:
            a, b = x[: n + lag], y[-lag:]
        elif lag > 0:
            a, b = x[lag:], y[: n - lag]
        else:
            a, b = x, y
        if a.size < 8:
            continue
        ac = a - float(np.mean(a))
        bc = b - float(np.mean(b))
        den = math.sqrt(float(np.dot(ac, ac) * np.dot(bc, bc)))
        r = float(np.dot(ac, bc) / den) if den > 1e-15 else 0.0
        if r > best_r:
            best_r = r
            best_lag = lag
    return (best_r if best_r > -1.5 else 0.0), best_lag


def evaluate_manifesto_q3(
    *,
    scope: str,
    projected_series: List[PoliSeries],
    cfg: Gate2Config,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Dict[str, Any]:
    if scope == "usa-only":
        return {
            "question_id": "Q3_ESP_COL",
            "status": "DEFERRED_STAGE2_GLOBAL",
            "executed": False,
            "verdict": "DEFERRED_STAGE2_GLOBAL",
            "reason": "ESP y COL permanecen 100% vírgenes en S2_OOS durante Stage 1 (--scope usa-only).",
        }

    esp_list = [ps for ps in projected_series if ps.country_iso3 == "ESP" and ps.family == "VDEM_IDEOL"]
    col_list = [ps for ps in projected_series if ps.country_iso3 == "COL" and ps.family == "VDEM_IDEOL"]
    if not esp_list or not col_list:
        return {
            "question_id": "Q3_ESP_COL",
            "status": "MISSING_ESP_OR_COL_SERIES",
            "executed": False,
            "verdict": "INCONCLUSO_BAJO_FRONTERA",
        }

    ps_esp = max(esp_list, key=lambda s: s.t_years.size)
    ps_col = max(col_list, key=lambda s: s.t_years.size)

    col_map = {int(yr): idx for idx, yr in enumerate(ps_col.year_ref)}
    idx_e, idx_c = [], []
    for i_e, yr_e in enumerate(ps_esp.year_ref):
        yi = int(yr_e)
        if yi in col_map:
            idx_e.append(i_e)
            idx_c.append(col_map[yi])

    if len(idx_e) < 15:
        return {
            "question_id": "Q3_ESP_COL",
            "status": "INSUFFICIENT_COMMON_YEARS",
            "executed": True,
            "verdict": "REFUTADA",
        }

    t_com = ps_esp.t_years[idx_e]
    x_esp = ols_detrend_batch(t_com, ps_esp.X[idx_e, 0])
    x_col = ols_detrend_batch(t_com, ps_col.X[idx_c, 0])
    r_obs, lag_star = _max_lagged_ccf(x_esp, x_col, max_lag=10)

    def _eval_ccf_null(n_surr: int, rng: np.random.Generator) -> tuple[float, Dict[str, Any]]:
        s_esp, _ = overdamped_car2_batch(t_com, x_esp, n_surr, rng)
        s_col, _ = overdamped_car2_batch(t_com, x_col, n_surr, rng)
        r_null = np.empty(n_surr, dtype=np.float64)
        for b_i in range(n_surr):
            r_null[b_i], _ = _max_lagged_ccf(s_esp[:, b_i], s_col[:, b_i], max_lag=10)
        p_v = float((1 + int(np.sum(r_null >= r_obs))) / float(n_surr + 1))
        return p_v, {"max_ccf_i": round(r_obs, 5), "optimal_lag_yr": int(lag_star)}

    bc = run_besag_clifford_two_stage(
        master_seed=cfg.master_seed,
        spell_id="ESP_COL_VDEM_IDEOL",
        noise_regime="GSJS",
        test_id="Q3_MAX_CCF_CAR2",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
        eval_fn=_eval_ccf_null,
    )
    if bc.p_bc <= 0.05 and lag_star != 0:
        verdict = "CONFIRMADA"
    elif bc.p_bc <= 0.05 and lag_star == 0:
        verdict = "MATIZADA"
    else:
        verdict = "REFUTADA"

    return {
        "question_id": "Q3_ESP_COL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "p_value_bc": round(bc.p_bc, 6),
        **bc.payload,
    }
