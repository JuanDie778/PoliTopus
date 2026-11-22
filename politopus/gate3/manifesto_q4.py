"""Motor de doble brazo confirmatorio para la Pregunta #4 (`Q4`: Aceleración Histórica, `D5 = A`).

Combina:
  - `Arm 4A` (`WWZ dT/dt`): evaluado estrictamente cuando `Span_yr >= 75.0` y `CICLO_CONFIRMADO_G3 == True`
    (`period_drift_slope_yr_per_yr < -0.035`), usando subrogados irregulares en `F8` (`CV_dt = 0.2045`).
  - `Arm 4B.1` (Hazard discreto cloglog/Weibull de alternancia en la Casa Blanca):
    primario en **`F9` (`USA_PRES_ELECTION_INCUMBENCY`, `1828–2024`, `SAFEGUARD-3`)** y corroborativo
    en `F1` (`USA_EXEC_COMPETITION_BIENNIAL`), contrastado con permutaciones exactas Besag-Clifford.
  - `Arm 4B.2` (Aceleración de desgaste intra-mandato):
    primario en **`F8` (`USA_EXEC_APPROVAL_QUARTERLY`, `tenure_yr >= 0` sin signo)** y secundario en
    `F4`/`F5` (`sawtooth` con signo `-Dem/+Rep` -> retroceso del humor de oposición).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliTensorND
from politopus.gate3.fdr import HypothesisEntry
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.gate3.power_filter import evaluate_power_eligibility, map_family_to_design_id
from politopus.noise import compute_dual_observation_weights
from politopus.spectral import compute_wwz_morlet
from politopus.surrogates import ols_detrend_batch


def _fit_cloglog_hazard_beta_era(
    log_dur: np.ndarray,
    era_1996: np.ndarray,
    event_y: np.ndarray,
) -> float:
    """
    Ajuste IRLS / Newton amortiguado para el modelo discreto de riesgo proporcional cloglog/Weibull:
        eta_i = alpha_0 + alpha_L * log(L_i) + beta_era * E_1996_i
        h_i = 1 - exp(-exp(eta_i))
    Devuelve `beta_era` (positivo => mayor riesgo de pérdida de la Casa Blanca tras 1996 a igual duración).
    """
    n = event_y.size
    if n < 8 or float(np.std(era_1996)) < 1e-8 or float(np.sum(event_y)) < 1.0:
        return 0.0

    X = np.column_stack(
        (
            np.ones(n, dtype=np.float64),
            (log_dur - float(np.mean(log_dur))) / max(float(np.std(log_dur)), 1e-6),
            era_1996.astype(np.float64),
        )
    )
    p0 = float(np.clip(np.mean(event_y), 0.05, 0.95))
    beta = np.array([math.log(-math.log(1.0 - p0)), 0.0, 0.0], dtype=np.float64)
    eye3 = np.eye(3, dtype=np.float64) * 1e-3

    for _ in range(18):
        eta = np.clip(X @ beta, -8.0, 4.0)
        lam = np.exp(eta)
        one_minus_h = np.exp(-lam)
        h = np.clip(1.0 - one_minus_h, 1e-6, 1.0 - 1e-6)
        # dh/deta = exp(eta) * exp(-exp(eta)) = lam * one_minus_h
        dh = lam * one_minus_h
        w = np.maximum((dh * dh) / (h * (1.0 - h)), 1e-6)
        z = eta + (event_y - h) / np.maximum(dh, 1e-6)
        XtWX = (X.T * w[None, :]) @ X + eye3
        XtWz = X.T @ (w * z)
        beta_new = np.linalg.solve(XtWX, XtWz)
        if float(np.max(np.abs(beta_new - beta))) < 1e-6:
            beta = beta_new
            break
        beta = beta_new

    return float(beta[2])


def _extract_turnover_episodes_from_counter(
    ts: PoliTensorND,
    counter_idx: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, List[Tuple[int, int]]]:
    """
    Reconstruye las observaciones discretas `(log_tenure, E_1996, turnover_event)` y los bloques
    de episodios partidistas completos para permutación exacta del orden de episodios.
    """
    tenure = np.maximum(np.asarray(ts.X_raw[:, counter_idx], dtype=np.float64), 0.25)
    n = tenure.size
    event_y = np.zeros(n, dtype=np.float64)

    # En F9 (USA_PRES_ELECTION_INCUMBENCY), incumbent_party_ev_share está en [0, 100] (< 50.0 => derrota EV)
    if ts.family == "USA_PRES_ELECTION_INCUMBENCY" and ts.X_raw.shape[1] >= 2:
        ev_idx = ts.channel_names.index("incumbent_party_ev_share") if "incumbent_party_ev_share" in ts.channel_names else 1
        ev_share = np.asarray(ts.X_raw[:, ev_idx], dtype=np.float64)
        ev_thresh = 50.0 if float(np.nanmax(ev_share)) > 1.5 else 0.50
        event_y = (ev_share < ev_thresh).astype(np.float64)
    else:
        # En F1 bienal, caída de duración en t_{i+1} indica alternancia partidista tras t_i
        for i in range(n - 1):
            if tenure[i + 1] < tenure[i] - 0.1:
                event_y[i] = 1.0

    # Segmentar episodios continuos de partido en el poder (cortando en derrota EV o caída de duración)
    episodes: List[Tuple[int, int]] = []
    start = 0
    for i in range(1, n):
        if event_y[i - 1] > 0.5 or tenure[i] < tenure[i - 1] - 0.1:
            episodes.append((start, i))
            start = i
    episodes.append((start, n))

    log_dur = np.log(np.maximum(tenure, 0.5))
    era_1996 = (ts.year_ref >= 1996).astype(np.float64)
    return log_dur, era_1996, event_y, episodes


def _evaluate_arm_4b1_hazard_on_tensor(
    ts: PoliTensorND,
    counter_idx: int,
    *,
    cfg: Gate2Config,
    b_base: int,
    b_max: int,
    escalation_p_threshold: float,
) -> Dict[str, Any]:
    log_dur, era_1996, event_y, episodes = _extract_turnover_episodes_from_counter(ts, counter_idx)
    if int(np.sum(era_1996 > 0.5)) < 2 or int(np.sum(era_1996 < 0.5)) < 4 or len(episodes) < 4:
        return {"status": "INSUFFICIENT_ERA_EPISODES", "evaluated": False, "p_bc": 1.0, "beta_era": 0.0}

    beta_obs = _fit_cloglog_hazard_beta_era(log_dur, era_1996, event_y)

    def _perm_eval(n_surr: int, rng: np.random.Generator) -> tuple[float, Dict[str, Any]]:
        ep_blocks = [(log_dur[s:e], event_y[s:e]) for s, e in episodes]
        n_ep = len(ep_blocks)
        null_betas = np.empty(n_surr, dtype=np.float64)
        for b_i in range(n_surr):
            perm_idx = rng.permutation(n_ep)
            ld_p = np.concatenate([ep_blocks[j][0] for j in perm_idx])
            ev_p = np.concatenate([ep_blocks[j][1] for j in perm_idx])
            null_betas[b_i] = _fit_cloglog_hazard_beta_era(ld_p, era_1996, ev_p)
        hits = int(np.sum(null_betas >= beta_obs))
        p_val = float((1 + hits) / float(n_surr + 1))
        return p_val, {
            "beta_era_cloglog": round(beta_obs, 5),
            "n_episodes": n_ep,
            "n_turnovers": int(np.sum(event_y)),
            "null_q95_beta_era": round(float(np.quantile(null_betas, 0.95)), 5),
        }

    bc = run_besag_clifford_two_stage(
        master_seed=cfg.master_seed,
        spell_id=ts.tensor_id,
        noise_regime="GSJS",
        test_id="Q4_ARM4B1_CLOGLOG_HAZARD",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
        eval_fn=_perm_eval,
    )
    return {
        "status": "OK",
        "evaluated": True,
        "tensor_id": ts.tensor_id,
        "family": ts.family,
        "beta_era": round(beta_obs, 5),
        "accelerates_directionally": bool(beta_obs > 0.0),
        "p_bc": bc.p_bc,
        **bc.payload,
    }


def _interaction_hac_tstat(
    y: np.ndarray,
    tenure_abs: np.ndarray,
    era: np.ndarray,
    *,
    accelerating_sign: float,
) -> tuple[float, float]:
    """
    Regresión OLS `y = b0 + b1*tenure + b2*era + b3*(tenure*era) + e` con `t_HAC` de Newey-West.
    `accelerating_sign = -1.0` para aprobación (`F8`: desgaste más negativo => `b3 < 0`),
    `accelerating_sign = +1.0` para retroceso de oposición (`F4/F5`: `b3 > 0`).
    """
    n = y.size
    tc = tenure_abs - float(np.mean(tenure_abs))
    ec = era - float(np.mean(era))
    inter = tc * era
    X = np.column_stack((np.ones(n, dtype=np.float64), tc, ec, inter))
    XtX_inv = np.linalg.inv(X.T @ X + 1e-9 * np.eye(4, dtype=np.float64))
    beta = (XtX_inv @ X.T) @ y
    res = y - X @ beta
    c_row = XtX_inv[3, :]
    u = (X @ c_row) * res
    lags = max(1, int(math.floor(4.0 * ((float(n) / 100.0) ** (2.0 / 9.0)))))
    var_b3 = float(np.dot(u, u))
    for l_i in range(1, lags + 1):
        w_l = 1.0 - float(l_i) / float(lags + 1)
        var_b3 += 2.0 * w_l * float(np.dot(u[l_i:], u[:-l_i]))
    se_b3 = math.sqrt(max(var_b3 * (float(n) / max(float(n - 4), 1.0)), 1e-16))
    slope = float(beta[3])
    t_oriented = float(accelerating_sign) * (slope / se_b3)
    return slope, t_oriented


def _evaluate_arm_4b2_wear_on_tensor(
    ts: PoliTensorND,
    counter_idx: int,
    *,
    signed_partisan_counter: bool,
    cfg: Gate2Config,
    b_base: int,
    b_max: int,
    escalation_p_threshold: float,
) -> Dict[str, Any]:
    raw_cnt = np.asarray(ts.X_raw[:, counter_idx], dtype=np.float64)
    era = (ts.year_ref >= 1996).astype(np.float64)
    if int(np.sum(era > 0.5)) < 4 or int(np.sum(era < 0.5)) < 8:
        return {"status": "INSUFFICIENT_ERA_OBS", "evaluated": False, "p_bc": 1.0, "delta_slope": 0.0}

    if signed_partisan_counter:
        # F4 / F5: ch[2] lleva signo -Dem / +Rep; medimos retroceso del humor en contra del presidente
        mood_det = ols_detrend_batch(ts.t_years, ts.X[:, 0])
        p_sign = np.where(raw_cnt >= 0.0, 1.0, -1.0)
        y_resp = -p_sign * mood_det
        tenure_abs = np.abs(raw_cnt)
        acc_sign = 1.0
    else:
        # F8: ch[2] almacena tenure_yr >= 0 SIN SIGNO alineado con gallup_net_approval incumbente
        y_resp = ols_detrend_batch(ts.t_years, ts.X[:, 0])
        tenure_abs = np.maximum(raw_cnt, 0.0)
        acc_sign = -1.0

    slope_obs, t_obs = _interaction_hac_tstat(y_resp, tenure_abs, era, accelerating_sign=acc_sign)
    n = y_resp.size
    blk_len = max(4, int(round(math.sqrt(float(n)))))

    # Residuos bajo el nulo sin interacción (imponiendo b3 == 0) para moving-block bootstrap
    X0 = np.column_stack((np.ones(n, dtype=np.float64), tenure_abs - float(np.mean(tenure_abs)), era))
    b0_hat, _, _, _ = np.linalg.lstsq(X0, y_resp, rcond=None)
    y_null_hat = X0 @ b0_hat
    resid0 = y_resp - y_null_hat
    n_blocks = int(math.ceil(float(n) / float(blk_len)))

    def _boot_eval(n_surr: int, rng: np.random.Generator) -> tuple[float, Dict[str, Any]]:
        t_boot = np.empty(n_surr, dtype=np.float64)
        max_start = max(1, n - blk_len + 1)
        for b_i in range(n_surr):
            starts = rng.integers(0, max_start, size=n_blocks)
            idx_b = np.concatenate([np.arange(s, s + blk_len) for s in starts])[:n]
            yb = y_null_hat + resid0[idx_b]
            _, t_boot[b_i] = _interaction_hac_tstat(yb, tenure_abs, era, accelerating_sign=acc_sign)
        if t_obs <= 0.0:
            p_v = 1.0
        else:
            p_v = float((1 + int(np.sum(t_boot >= t_obs))) / float(n_surr + 1))
        return p_v, {
            "delta_wear_slope": round(slope_obs, 6),
            "oriented_t_hac": round(t_obs, 4),
            "signed_partisan_counter": bool(signed_partisan_counter),
        }

    bc = run_besag_clifford_two_stage(
        master_seed=cfg.master_seed,
        spell_id=ts.tensor_id,
        noise_regime="GSJS",
        test_id="Q4_ARM4B2_WEAR_INTERACTION",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
        eval_fn=_boot_eval,
    )
    return {
        "status": "OK",
        "evaluated": True,
        "tensor_id": ts.tensor_id,
        "family": ts.family,
        "delta_slope": round(slope_obs, 6),
        "accelerates_directionally": bool(t_obs > 0.0),
        "p_bc": bc.p_bc,
        **bc.payload,
    }


def build_q4_hypothesis_entries_and_arm_outputs(
    *,
    tensors: Sequence[PoliTensorND],
    spell_records: Sequence[Mapping[str, Any]],
    f1_confirmed_uids: set[str],
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Tuple[List[HypothesisEntry], Dict[str, Any]]:
    """
    Construye todas las hipótesis de la sub-familia jerárquica `F1_Q4` (`Arm 4A` + `Arm 4B.1` + `Arm 4B.2`)
    respetando `SAFEGUARD-3` (`F9` es 100% elegible y primario en `F1_Q4`).
    """
    entries: List[HypothesisEntry] = []
    arm_4a_results: List[Dict[str, Any]] = []
    arm_4b1_results: List[Dict[str, Any]] = []
    arm_4b2_results: List[Dict[str, Any]] = []

    ts_by_id = {ts.tensor_id: ts for ts in tensors}

    # 1. Arm 4A: WWZ dT/dt únicamente en series con Span >= 75y y CICLO_CONFIRMADO_G3 en F1
    for rec in spell_records:
        span_yr = float(rec.get("span_yr", 0.0))
        f1_uid = str(rec.get("f1_uid", ""))
        if span_yr < 75.0 or f1_uid not in f1_confirmed_uids:
            continue
        ts_id = str(rec["tensor_id"])
        ps = rec["projected_ps"]
        dom_f = float(rec["gsjs"]["gls"]["peak_freq_cpy"])

        def _eval_wwz_bc(
            n_surr: int,
            rng: np.random.Generator,
            _ps: Any = ps,
            _dom_f: float = dom_f,
        ) -> tuple[float, Dict[str, Any]]:
            w_gsjs, _ = compute_dual_observation_weights(
                _ps.t_years, _ps.X, _ps.se, regime="GSJS",
                conventional_eta_opt=cfg.conventional_eta_opt,
                conventional_eta_pes=cfg.conventional_eta_pes,
            )
            wwz = compute_wwz_morlet(
                _ps.t_years,
                _ps.X[:, 0],
                w_gsjs[:, 0],
                decay_c=cfg.wwz_decay_c,
                n_freqs=cfg.wwz_n_freqs,
                n_drift_surrogates=n_surr,
                run_drift_test=True,
                dominant_freq_hint=_dom_f,
                rng=rng,
            )
            slope = float(wwz["period_drift_slope_yr_per_yr"])
            p_two = float(wwz["period_drift_p_value"])
            return p_two, {
                "period_drift_slope_yr_per_yr": round(slope, 5),
                "raw_two_sided_p": round(p_two, 6),
            }

        bc_4a = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=ts_id,
            noise_regime="GSJS",
            test_id="Q4_ARM4A_WWZ_DRIFT",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
            eval_fn=_eval_wwz_bc,
        )
        slope_4a = float(bc_4a.payload["period_drift_slope_yr_per_yr"])
        arm4a_shortening_ok = bool(slope_4a < -0.035 and bc_4a.p_bc <= float(cfg.wwz_drift_alpha))
        uid_4a = f"F1_Q4::ARM4A::{ts_id}"
        des_id = map_family_to_design_id(ps.family, ps.t_years)
        pow_el = evaluate_power_eligibility(des_id, "F1_Q4", prereg)
        entries.append(
            HypothesisEntry(
                hypothesis_uid=uid_4a,
                pool="CONTINUATION_S1_FULL",
                fdr_family="F1_Q4",
                spell_id=ts_id,
                family_name=ps.family,
                test_label="Q4_ARM4A_WWZ_PERIOD_SHORTENING",
                p_value_gsjs=bc_4a.p_bc,
                structural_gates_passed_gsjs=arm4a_shortening_ok,
                confirmed_mean_se2=arm4a_shortening_ok,
                power=pow_el,
                extra={"slope_yr_per_yr": slope_4a, "arm": "4A"},
            )
        )
        arm_4a_results.append(
            {
                "uid": uid_4a,
                "tensor_id": ts_id,
                "family": ps.family,
                "slope_yr_per_yr": slope_4a,
                "p_bc": bc_4a.p_bc,
            }
        )

    # 2. Arm 4B.1 (F9 primario, F1 corroboración) y Arm 4B.2 (F8 primario sin signo, F4/F5 con signo)
    for ts in tensors:
        if ts.family == "USA_PRES_ELECTION_INCUMBENCY" and ts.X_raw.shape[1] >= 3:
            res_h = _evaluate_arm_4b1_hazard_on_tensor(
                ts, 2, cfg=cfg, b_base=b_base, b_max=b_max, escalation_p_threshold=escalation_p_threshold
            )
            if res_h.get("evaluated"):
                uid = f"F1_Q4::ARM4B1_PRIMARY::{ts.tensor_id}"
                des_id = map_family_to_design_id(ts.family, ts.t_years)
                pow_el = evaluate_power_eligibility(des_id, "F1_Q4", prereg)
                entries.append(
                    HypothesisEntry(
                        hypothesis_uid=uid,
                        pool="CONTINUATION_S1_FULL",
                        fdr_family="F1_Q4",
                        spell_id=ts.tensor_id,
                        family_name=ts.family,
                        test_label="Q4_ARM4B1_PRESIDENTIAL_HAZARD_PRIMARY",
                        p_value_gsjs=float(res_h["p_bc"]),
                        structural_gates_passed_gsjs=bool(res_h["accelerates_directionally"]),
                        confirmed_mean_se2=bool(float(res_h["p_bc"]) <= 0.05 and res_h["accelerates_directionally"]),
                        power=pow_el,
                        extra={"beta_era": res_h["beta_era"], "arm": "4B.1_PRIMARY"},
                    )
                )
                res_h["uid"] = uid
                res_h["role"] = "PRIMARY"
                arm_4b1_results.append(res_h)

        elif ts.family == "USA_EXEC_COMPETITION_BIENNIAL" and ts.X_raw.shape[1] >= 2:
            res_h = _evaluate_arm_4b1_hazard_on_tensor(
                ts, 1, cfg=cfg, b_base=b_base, b_max=b_max, escalation_p_threshold=escalation_p_threshold
            )
            if res_h.get("evaluated"):
                uid = f"F1_Q4::ARM4B1_CORROB::{ts.tensor_id}"
                des_id = map_family_to_design_id(ts.family, ts.t_years)
                pow_el = evaluate_power_eligibility(des_id, "F1_Q4", prereg)
                entries.append(
                    HypothesisEntry(
                        hypothesis_uid=uid,
                        pool="CONTINUATION_S1_FULL",
                        fdr_family="F1_Q4",
                        spell_id=ts.tensor_id,
                        family_name=ts.family,
                        test_label="Q4_ARM4B1_EXEC_HAZARD_CORROBORATION",
                        p_value_gsjs=float(res_h["p_bc"]),
                        structural_gates_passed_gsjs=bool(res_h["accelerates_directionally"]),
                        confirmed_mean_se2=bool(float(res_h["p_bc"]) <= 0.05 and res_h["accelerates_directionally"]),
                        power=pow_el,
                        extra={"beta_era": res_h["beta_era"], "arm": "4B.1_CORROB"},
                    )
                )
                res_h["uid"] = uid
                res_h["role"] = "CORROBORATION"
                arm_4b1_results.append(res_h)

        elif ts.family == "USA_EXEC_APPROVAL_QUARTERLY" and ts.X_raw.shape[1] >= 3:
            res_w = _evaluate_arm_4b2_wear_on_tensor(
                ts,
                2,
                signed_partisan_counter=False,
                cfg=cfg,
                b_base=b_base,
                b_max=b_max,
                escalation_p_threshold=escalation_p_threshold,
            )
            if res_w.get("evaluated"):
                uid = f"F1_Q4::ARM4B2_PRIMARY::{ts.tensor_id}"
                des_id = map_family_to_design_id(ts.family, ts.t_years)
                pow_el = evaluate_power_eligibility(des_id, "F1_Q4", prereg)
                entries.append(
                    HypothesisEntry(
                        hypothesis_uid=uid,
                        pool="CONTINUATION_S1_FULL",
                        fdr_family="F1_Q4",
                        spell_id=ts.tensor_id,
                        family_name=ts.family,
                        test_label="Q4_ARM4B2_GALLUP_WEAR_PRIMARY",
                        p_value_gsjs=float(res_w["p_bc"]),
                        structural_gates_passed_gsjs=bool(res_w["accelerates_directionally"]),
                        confirmed_mean_se2=bool(float(res_w["p_bc"]) <= 0.05 and res_w["accelerates_directionally"]),
                        power=pow_el,
                        extra={"delta_slope": res_w["delta_slope"], "arm": "4B.2_PRIMARY"},
                    )
                )
                res_w["uid"] = uid
                res_w["role"] = "PRIMARY"
                arm_4b2_results.append(res_w)

        elif ts.family in {"USA_MACRO_POLITY_ANNUAL", "USA_MOOD_QUARTERLY"} and ts.X_raw.shape[1] >= 3:
            res_w = _evaluate_arm_4b2_wear_on_tensor(
                ts,
                2,
                signed_partisan_counter=True,
                cfg=cfg,
                b_base=b_base,
                b_max=b_max,
                escalation_p_threshold=escalation_p_threshold,
            )
            if res_w.get("evaluated"):
                uid = f"F1_Q4::ARM4B2_SEC::{ts.tensor_id}"
                des_id = map_family_to_design_id(ts.family, ts.t_years)
                pow_el = evaluate_power_eligibility(des_id, "F1_Q4", prereg)
                entries.append(
                    HypothesisEntry(
                        hypothesis_uid=uid,
                        pool="CONTINUATION_S1_FULL",
                        fdr_family="F1_Q4",
                        spell_id=ts.tensor_id,
                        family_name=ts.family,
                        test_label="Q4_ARM4B2_MOOD_RECOIL_SECONDARY",
                        p_value_gsjs=float(res_w["p_bc"]),
                        structural_gates_passed_gsjs=bool(res_w["accelerates_directionally"]),
                        confirmed_mean_se2=bool(float(res_w["p_bc"]) <= 0.05 and res_w["accelerates_directionally"]),
                        power=pow_el,
                        extra={"delta_slope": res_w["delta_slope"], "arm": "4B.2_SECONDARY"},
                    )
                )
                res_w["uid"] = uid
                res_w["role"] = "SECONDARY"
                arm_4b2_results.append(res_w)

    return entries, {
        "arm_4a": arm_4a_results,
        "arm_4b1_hazard": arm_4b1_results,
        "arm_4b2_wear": arm_4b2_results,
    }


def resolve_manifesto_q4_verdict(
    *,
    scope: str,
    q4_arms: Mapping[str, Any],
    fdr_ledger: Mapping[str, Any],
    wwz_drift_alpha: float = 0.017,
) -> Dict[str, Any]:
    by_uid = fdr_ledger.get("by_uid", {})

    arm4a_conf = [
        r for r in q4_arms.get("arm_4a", [])
        if bool(by_uid.get(str(r["uid"]), {}).get("confirmed_g3", False))
    ]
    arm4a_lengthening = [
        r for r in q4_arms.get("arm_4a", [])
        if float(r.get("slope_yr_per_yr", 0.0)) > 0.035 and float(r.get("p_bc", 1.0)) <= float(wwz_drift_alpha)
    ]

    arm4b1_conf = [
        r for r in q4_arms.get("arm_4b1_hazard", [])
        if bool(by_uid.get(str(r["uid"]), {}).get("confirmed_g3", False))
    ]
    arm4b2_conf = [
        r for r in q4_arms.get("arm_4b2_wear", [])
        if bool(by_uid.get(str(r["uid"]), {}).get("confirmed_g3", False))
    ]

    dir_4b_ok = any(bool(r.get("accelerates_directionally")) for r in q4_arms.get("arm_4b1_hazard", [])) or any(
        bool(r.get("accelerates_directionally")) for r in q4_arms.get("arm_4b2_wear", [])
    )

    if (len(arm4a_conf) >= 1 and len(arm4a_lengthening) == 0 and dir_4b_ok) or (
        len(arm4b1_conf) >= 1 and len(arm4b2_conf) >= 1 and len(arm4a_lengthening) == 0
    ):
        verdict = "CONFIRMADA"
    elif (len(arm4b2_conf) >= 1 or len(arm4b1_conf) >= 1 or len(arm4a_conf) >= 1) and len(arm4a_lengthening) == 0:
        verdict = "MATIZADA"
    else:
        verdict = "REFUTADA"

    return {
        "question_id": "Q4_USA" if scope == "usa-only" else "Q4_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "arm_4a_confirmed_count": len(arm4a_conf),
        "arm_4b1_hazard_confirmed_count": len(arm4b1_conf),
        "arm_4b2_wear_confirmed_count": len(arm4b2_conf),
        "details": dict(q4_arms),
    }
