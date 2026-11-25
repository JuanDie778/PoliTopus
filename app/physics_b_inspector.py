"""Inspector visual de Física B para PoliTopus Studio (`app/physics_b_inspector.py`).

CORTAFUEGOS ESTRICTO SANDBOX:
  - ÚNICAMENTE permite los 4 países del sandbox `{ESP, GBR, NOR, USA}` y 4 oráculos sintéticos
    de Física B v3.0.
  - CUALQUIER solicitud de uno de los `44` países vírgenes bloquea inmediatamente con
    `SandboxFirewallError` (HTTP 403 `SANDBOX_FIREWALL_BLOCKED`) y garantiza
    `non_sandbox_files_opened_count == 0`.
  - Prohibición absoluta de `s(t) * raw_net`; usa exclusivamente desgaste intralegislatura sin
    saltos electorales, `R_cab - R_parl` centrado, `Delta V_inc` (con `dv_pres` corregido para USA),
    Weibull discreto-exacto (solo elecciones ejecutivas) y supervivencia real con censura por la derecha.
"""

from __future__ import annotations

import datetime as dt_mod
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np
from scipy import optimize, stats

from etl.connectors.exec_calendar import wh_status_at_date
from etl.core.splits import UNIVERSE_48
from scripts.physics_b_v3_panel import (
    DEFAULT_ALPHA_CALIBRATED,
    _extract_bloc_transitions,
    _fit_weibull_profile_k,
    _simulate_panel_dataset,
    _weibull_discrete_country_alpha,
    compute_kaplan_meier_curve,
    deterministic_seed_v3,
    evaluate_h_b1_within_term_wear_panel,
    evaluate_h_b2_weibull_hazard_panel,
    evaluate_h_b3_vote_loss_panel,
    evaluate_h_b4_cabinet_survival_panel,
    summarize_country_mandate_wear,
)
from scripts.pilot_physics_b import (
    ALLOWED_SANDBOX_ISO3,
    DEFAULT_TAU_PRIMARY_YR,
    SandboxFirewall,
    SandboxFirewallError,
    build_parlgov_incumbent_vote_loss_for_iso,
    build_usa_exec_forcing_on_grid,
    compute_centered_marpor_forcing,
    evaluate_intraleg_approval_wear,
    evaluate_metric3_psi_loop,
    project_step_forcing_to_grid,
    segment_mandates_from_sawtooth,
)

VIRGIN_44_ISO3 = frozenset(c for c in UNIVERSE_48 if c not in ALLOWED_SANDBOX_ISO3)

SANDBOX_COUNTRY_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "ESP",
        "kind": "sandbox_country",
        "name": "España (ESP)",
        "stratum": "PARL_NO_TERM_LIMIT",
        "badge": "Parlamentario · Sandbox",
        "description": "MARPOR R_cab − R_parl (corrige Rajoy 2011/2016), desgaste EAD sin saltos, ΔV_inc ParlGov y supervivencia pre/post-1996.",
        "has_quarterly_approval": True,
        "approval_causal_class": "B",
    },
    {
        "id": "GBR",
        "kind": "sandbox_country",
        "name": "Reino Unido (GBR)",
        "stratum": "PARL_NO_TERM_LIMIT",
        "badge": "Parlamentario · Sandbox",
        "description": "MARPOR centrado (corrige Blair 1997/2001 y Cameron/May), desgaste EAD 8 mandatos, ΔV_inc ParlGov y hazard Weibull.",
        "has_quarterly_approval": True,
        "approval_causal_class": "B",
    },
    {
        "id": "NOR",
        "kind": "sandbox_country",
        "name": "Noruega (NOR)",
        "stratum": "PARL_NO_TERM_LIMIT",
        "badge": "Parlamentario · Sandbox",
        "description": "MARPOR centrado (corrige Solberg 2013, 8 giros), ΔV_inc ParlGov, hazard de alternancia y supervivencia de gabinetes.",
        "has_quarterly_approval": False,
        "approval_causal_class": None,
    },
    {
        "id": "USA",
        "kind": "sandbox_country",
        "name": "Estados Unidos (USA)",
        "stratum": "PRES_TERM_LIMITED",
        "badge": "Presidencial (Enm. 22) · Sandbox",
        "description": "Aprobación Gallup Tipo A (N=313, 11 mandatos), ΔV_inc presidencial (dv_pres corregido) y estrato separado con límite de 2 mandatos.",
        "has_quarterly_approval": True,
        "approval_causal_class": "A",
    },
)

SYNTHETIC_ORACLE_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "P1_PHYSICS_B_MODERATE",
        "kind": "synthetic_oracle",
        "name": "Oráculo Positivo · Física B Moderado",
        "stratum": "PARL_NO_TERM_LIMIT",
        "badge": "Positivo · Verdad Conocida",
        "description": "Panel sintético con desgaste real (-2.5/a), Hooke θ₂=+2.6, Weibull k=1.48, pérdida voto Hooke y Cox β_era=+0.38.",
        "has_quarterly_approval": True,
        "approval_causal_class": "SYNTHETIC",
    },
    {
        "id": "N1_MARKOV_MEMORYLESS",
        "kind": "synthetic_oracle",
        "name": "Oráculo Nulo N1 · Markov Sin Memoria",
        "stratum": "PARL_NO_TERM_LIMIT",
        "badge": "Nulo · k = 1, θ₂ = 0",
        "description": "Alternancia Markov geométrica pura (k=1), aprobación OU estacionaria (wear=0) y supervivencia constante pre/post-1996.",
        "has_quarterly_approval": True,
        "approval_causal_class": "SYNTHETIC",
    },
    {
        "id": "N2_CONST_FRICTION_NO_HOOKE",
        "kind": "synthetic_oracle",
        "name": "Oráculo Nulo N2 · Fricción Constante (θ₂ = 0)",
        "stratum": "PARL_NO_TERM_LIMIT",
        "badge": "Nulo Hooke · Desgaste No Ideológico",
        "description": "Desgaste fijo (-3.0 pts/año) independiente de |R_cab − R_parl| (θ₂=0): muestra que H_B1b no confunde fricción pura con Hooke.",
        "has_quarterly_approval": True,
        "approval_causal_class": "SYNTHETIC",
    },
    {
        "id": "N5_CENSORING_SEPARATION_TRAP",
        "kind": "synthetic_oracle",
        "name": "Oráculo Nulo N5 · Trampa de Censura Stage 2",
        "stratum": "PARL_NO_TERM_LIMIT",
        "badge": "Nulo Censura · β_era = 0",
        "description": "100% de gabinetes pre-1996 terminados + censura derecha solo en 2025 (β_era=0): muestra la inmunidad de Cox PH/Kaplan-Meier.",
        "has_quarterly_approval": True,
        "approval_causal_class": "SYNTHETIC",
    },
)

ALLOWED_ORACLE_IDS = frozenset(o["id"] for o in SYNTHETIC_ORACLE_SPECS)


def get_physics_b_catalog() -> Dict[str, Any]:
    """Devuelve catálogo autorizado de la pestaña Física B (4 sandbox + 4 oráculos sintéticos)."""
    return {
        "schema_version": "physics_b_studio_catalog_v1.0",
        "firewall_policy": {
            "allowed_sandbox_iso3": sorted(ALLOWED_SANDBOX_ISO3),
            "virgin_44_locked": True,
            "virgin_44_count": len(VIRGIN_44_ISO3),
            "non_sandbox_files_opened_count": 0,
            "s_times_raw_net_banned": True,
        },
        "sandbox_countries": list(SANDBOX_COUNTRY_SPECS),
        "synthetic_oracles": list(SYNTHETIC_ORACLE_SPECS),
        "default_target": "ESP",
    }


def _single_country_cox_era(
    durations: np.ndarray,
    events: np.ndarray,
    era_flags: np.ndarray,
) -> Dict[str, Any]:
    """Cox PH univariado exacto con censura derecha (ties Breslow) para un país individual del sandbox."""
    T = np.ascontiguousarray(durations, dtype=np.float64)
    D = np.ascontiguousarray(events, dtype=np.float64)
    X = np.ascontiguousarray(era_flags, dtype=np.float64)
    n = T.size
    if n < 6 or int(np.sum(D)) < 3 or float(np.std(X)) < 1e-6:
        return {"status": "INSUFFICIENT_DATA", "beta_era": None, "hr_era_post1996": None, "p_two_sided": None}

    ord_i = np.argsort(-T, kind="mergesort")
    ts, ds, xs = T[ord_i], D[ord_i], X[ord_i]
    tie_end = np.arange(n, dtype=np.int32)
    for k in range(n - 2, -1, -1):
        if abs(ts[k] - ts[k + 1]) <= 1e-9:
            tie_end[k] = tie_end[k + 1]

    beta = 0.0
    info = 1.0
    for _ in range(20):
        eta = np.clip(beta * xs, -12.0, 12.0)
        w = np.exp(eta)
        S0 = np.cumsum(w)
        S1 = np.cumsum(w * xs)
        S2 = np.cumsum(w * xs * xs)
        ev_m = ds > 0.5
        te = tie_end[ev_m]
        s0 = np.maximum(S0[te], 1e-15)
        xbar = S1[te] / s0
        grad = float(np.sum(xs[ev_m] - xbar)) - 1e-4 * beta
        info = float(np.sum((S2[te] / s0) - xbar * xbar)) + 1e-4
        step = max(-2.0, min(2.0, grad / max(info, 1e-9)))
        beta += step
        if abs(step) < 1e-7:
            break

    se = math.sqrt(1.0 / max(info, 1e-9))
    z = beta / se
    p_two = float(2.0 * stats.norm.sf(abs(z)))
    return {
        "status": "OK",
        "beta_era": round(beta, 4),
        "se": round(se, 4),
        "hr_era_post1996": round(math.exp(max(-8.0, min(8.0, beta))), 4),
        "p_two_sided": round(p_two, 4),
    }


def _build_hazard_curve_payload(
    t_elec: np.ndarray,
    bloc_signs: np.ndarray,
    *,
    rng: np.random.Generator,
    n_markov_sim: int = 399,
) -> Dict[str, Any]:
    """Construye curva de hazard empírica vs nulo Markov plano (con banda IC 95%) + ajuste Weibull discreto."""
    dt_arr, d_pre, flips = _extract_bloc_transitions(t_elec, bloc_signs)
    if flips.size < 5:
        return {"status": "INSUFFICIENT_TRANSITIONS"}

    k_hat, ll_hat, ll_k1 = _fit_weibull_profile_k([(dt_arr, d_pre, flips)])
    alpha_k_hat, _ = _weibull_discrete_country_alpha(dt_arr, d_pre, flips, k_hat)
    alpha_k1, _ = _weibull_discrete_country_alpha(dt_arr, d_pre, flips, 1.0)
    lam_k_hat = math.exp(max(-16.0, min(8.0, alpha_k_hat)))
    lam_k1 = math.exp(max(-16.0, min(8.0, alpha_k1)))
    p0_emp = float(np.mean(flips))

    bins_def = [
        (0.0, 4.5, 2.5, "0–4.5a"),
        (4.5, 8.5, 6.5, "4.5–8.5a"),
        (8.5, 12.5, 10.5, "8.5–12.5a"),
        (12.5, 99.0, 15.0, ">12.5a"),
    ]
    p0_vec = 1.0 - np.exp(-np.clip(lam_k1 * dt_arr, 1e-10, 40.0))

    # Simular B realizaciones Markov sin memoria para banda 95% en cada bin, p_markov y k_weibull_bc
    bin_sim_rates: List[List[float]] = [[] for _ in bins_def]
    has_obs_both = bool(np.any(flips > 0.5) and np.any(flips < 0.5))
    diff_obs = (
        float(np.mean(d_pre[flips > 0.5]) - np.mean(d_pre[flips < 0.5]))
        if has_obs_both
        else 0.0
    )
    k_sim_ge = 0
    n_valid_sim = 0
    k_null_samples: List[float] = []
    n_bc_target = min(25, int(n_markov_sim))
    for sim_i in range(int(n_markov_sim)):
        fl_b = (rng.random(dt_arr.size) < p0_vec).astype(np.float64)
        d_b = np.empty_like(dt_arr)
        cur = float(dt_arr[0])
        for j in range(fl_b.size):
            d_b[j] = cur
            if j + 1 < fl_b.size:
                cur = float(dt_arr[j + 1]) if fl_b[j] > 0.5 else (cur + float(dt_arr[j + 1]))
        # Comparar diferencia media d(flip) - d(stay) solo sobre simulaciones válidas (sin inflar denominador)
        if np.any(fl_b > 0.5) and np.any(fl_b < 0.5):
            n_valid_sim += 1
            diff_b = float(np.mean(d_b[fl_b > 0.5]) - np.mean(d_b[fl_b < 0.5]))
            if diff_b >= diff_obs:
                k_sim_ge += 1
            if len(k_null_samples) < n_bc_target:
                kb_i, _, _ = _fit_weibull_profile_k([(dt_arr, d_b, fl_b)])
                k_null_samples.append(kb_i)
        for bi, (lo, hi, _, _) in enumerate(bins_def):
            mb = (d_b > lo) & (d_b <= hi)
            if np.any(mb):
                bin_sim_rates[bi].append(float(np.mean(fl_b[mb])))

    p_markov = float((1 + k_sim_ge) / float(n_valid_sim + 1)) if has_obs_both and n_valid_sim > 0 else 1.0
    k_weibull_bc = (
        round(max(0.35, k_hat - (float(np.median(k_null_samples)) - 1.0)), 4)
        if len(k_null_samples) >= 9
        else None
    )

    dt_med = float(np.median(dt_arr))
    bins_out: List[Dict[str, Any]] = []
    for bi, (lo, hi, mid, lbl) in enumerate(bins_def):
        mb = (d_pre > lo) & (d_pre <= hi)
        cnt = int(np.sum(mb))
        fl_c = int(np.sum(flips[mb])) if cnt > 0 else 0
        # Probabilidad predicha Weibull en una elección típica de duración dt_med terminando en `mid`
        d_end_m = max(mid, dt_med)
        d_prev_m = max(0.0, d_end_m - dt_med)
        p_weib_m = 1.0 - math.exp(-lam_k_hat * max((d_end_m**k_hat) - (d_prev_m**k_hat), 1e-12))
        sim_b = bin_sim_rates[bi]
        ci_lo = round(float(np.quantile(sim_b, 0.025)), 4) if len(sim_b) >= 10 else None
        ci_hi = round(float(np.quantile(sim_b, 0.975)), 4) if len(sim_b) >= 10 else None
        bins_out.append(
            {
                "label": lbl,
                "mid_yr": mid,
                "n_transitions": cnt,
                "n_flips": fl_c,
                "empirical_prob": round(fl_c / cnt, 4) if cnt > 0 else None,
                "markov_flat_prob": round(p0_emp, 4),
                "markov_ci95_lo": ci_lo,
                "markov_ci95_hi": ci_hi,
                "weibull_pred_prob": round(p_weib_m, 4),
            }
        )

    # Curva suave Weibull y Markov en malla continua d in [2, 18] yr
    d_grid = np.linspace(2.0, 18.0, 33, dtype=np.float64)
    weib_curve = [
        round(1.0 - math.exp(-lam_k_hat * max((float(dg) ** k_hat) - (max(0.0, float(dg) - dt_med) ** k_hat), 1e-12)), 4)
        for dg in d_grid
    ]
    markov_curve = [round(1.0 - math.exp(-lam_k1 * dt_med), 4) for _ in d_grid]

    mean_d_flip = float(np.mean(d_pre[flips > 0.5])) if np.any(flips > 0.5) else None
    mean_d_stay = float(np.mean(d_pre[flips < 0.5])) if np.any(flips < 0.5) else None

    return {
        "status": "OK",
        "n_transitions": int(flips.size),
        "n_alternations": int(np.sum(flips)),
        "empirical_turnover_rate": round(p0_emp, 4),
        "k_weibull_hat": round(k_hat, 4),
        "k_weibull_bc": k_weibull_bc,
        "lrt_2dll_vs_k1": round(max(0.0, 2.0 * (ll_hat - ll_k1)), 4),
        "p_markov_sim": round(p_markov, 4),
        "mean_d_flip_yr": round(mean_d_flip, 2) if mean_d_flip is not None else None,
        "mean_d_stay_yr": round(mean_d_stay, 2) if mean_d_stay is not None else None,
        "bins": bins_out,
        "smooth_d_yr": [round(float(x), 2) for x in d_grid],
        "smooth_weibull_prob": weib_curve,
        "smooth_markov_prob": markov_curve,
    }


def _build_usa_presidential_episodes_sandbox() -> List[Dict[str, Any]]:
    """Construye episodios presidenciales USA (1933–2025, con censura derecha 2025) vía exec_calendar estático."""
    episodes: List[Dict[str, Any]] = []
    # Muestreo trimestral 1933.25 .. 2025.0 para segmentar mandatos presidenciales continuos
    cur_pres = None
    cur_party = None
    start_t = None
    t_end_censor = 2025.0
    ts = np.arange(1933.25, t_end_censor + 0.01, 0.25, dtype=np.float64)
    for t_val in ts:
        yr = int(math.floor(float(t_val)))
        doy = max(1, min(365, int(round((float(t_val) - yr) * 365.0)) + 1))
        st = wh_status_at_date(dt_mod.date(yr, 1, 1) + dt_mod.timedelta(days=doy - 1))
        pres = str(st["president"])
        party = int(st["party_code"])
        if cur_pres is None:
            cur_pres, cur_party, start_t = pres, party, float(t_val)
        elif pres != cur_pres:
            episodes.append(
                {
                    "country_iso3": "USA",
                    "start_year": int(math.floor(float(start_t))),
                    "end_year": int(math.floor(float(t_val))),
                    "episode_duration_yr": max(0.25, float(t_val - float(start_t))),
                    "era_post1996_flag": bool(float(start_t) >= 1996.0),
                    "turnover_or_termination_event": True,
                    "enp_parliament_seats": 2.0,
                    "minority_cabinet_flag": False,
                    "coalition_cabinet_flag": False,
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": False,
                    "cabinet_ideology_bloc_sign": 1.0 if cur_party == 200 else -1.0,
                }
            )
            cur_pres, cur_party, start_t = pres, party, float(t_val)
    if cur_pres is not None and start_t is not None:
        episodes.append(
            {
                "country_iso3": "USA",
                "start_year": int(math.floor(float(start_t))),
                "end_year": 2025,
                "episode_duration_yr": max(0.25, float(t_end_censor - float(start_t))),
                "era_post1996_flag": bool(float(start_t) >= 1996.0),
                "turnover_or_termination_event": False,  # activo en 2025 -> censurado por la derecha!
                "enp_parliament_seats": 2.0,
                "minority_cabinet_flag": False,
                "coalition_cabinet_flag": False,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
                "cabinet_ideology_bloc_sign": 1.0 if cur_party == 200 else -1.0,
            }
        )
    return episodes


def _build_within_term_wear_visual(
    t_years: np.ndarray,
    raw_approval: np.ndarray,
    mandate_ids: np.ndarray,
    abs_u_rel: np.ndarray,
    *,
    causal_class: str,
    series_label: str,
    rng: np.random.Generator,
) -> Dict[str, Any]:
    """Construye trayectorias segmentadas por mandato (cero saltos) y dispersión Hooke |u_rel|."""
    mandates = summarize_country_mandate_wear(
        t_years, raw_approval, mandate_ids, abs_u_rel, h_qtr=4, transform_mode="raw_unsigned_only"
    )
    wear_eval = evaluate_intraleg_approval_wear(
        t_years, raw_approval, mandate_ids, abs_u_rel, horizons=(4, 8), n_perm=199, rng=rng
    )
    h4 = wear_eval["by_horizon"].get("4", {})

    trajectories: List[Dict[str, Any]] = []
    for m in mandates:
        mid = int(m["mandate_id"])
        idx = np.where(mandate_ids == mid)[0]
        if idx.size < 3:
            continue
        t_m = t_years[idx]
        a_m = raw_approval[idx]
        fin = np.isfinite(a_m)
        if int(np.sum(fin)) < 3:
            continue
        t_m, a_m = t_m[fin], a_m[fin]
        trajectories.append(
            {
                "mandate_id": mid,
                "label": f"M{mid + 1} ({int(math.floor(float(t_m[0])))}–{int(math.floor(float(t_m[-1])))})",
                "t_years": [round(float(x), 3) for x in t_m],
                "dt_from_start_yr": [round(float(x - t_m[0]), 3) for x in t_m],
                "approval": [round(float(x), 3) for x in a_m],
                "approval_centered_start": [round(float(x - a_m[0]), 3) for x in a_m],
                "wear_rate_per_yr": round(float(m["wear_rate_per_yr"]), 4),
                "abs_u_rel": round(float(m["abs_u_rel"]), 4),
                "era_post1996": bool(m["era_post1996"]),
                "n_pairs": int(m["n_pairs"]),
            }
        )

    # Línea de tendencia Hooke OLS simple para la nube de mandatos (-wear_rate vs |u_rel|)
    u_pts = [float(m["abs_u_rel"]) for m in mandates]
    neg_w_pts = [-float(m["wear_rate_per_yr"]) for m in mandates]
    fit_x: List[float] = []
    fit_y: List[float] = []
    if len(u_pts) >= 4 and float(np.std(u_pts)) > 1e-4:
        slope, intercept = np.polyfit(np.asarray(u_pts), np.asarray(neg_w_pts), 1)
        x0, x1 = float(min(u_pts)), float(max(u_pts))
        fit_x = [round(x0, 4), round(x1, 4)]
        fit_y = [round(float(intercept + slope * x0), 4), round(float(intercept + slope * x1), 4)]

    # Promedio pre-1996 vs post-1996 de desgaste
    pre_w = [float(m["wear_rate_per_yr"]) for m in mandates if not m["era_post1996"]]
    post_w = [float(m["wear_rate_per_yr"]) for m in mandates if m["era_post1996"]]

    return {
        "available": True,
        "series_label": series_label,
        "causal_class": causal_class,
        "s_times_raw_net_banned": True,
        "n_mandates": len(trajectories),
        "mean_wear_rate_per_yr": h4.get("mean_wear_rate_per_yr"),
        "t_wear": h4.get("t_wear_cost_of_ruling"),
        "p_wear_wild": h4.get("p_wear_cluster_wild"),
        "theta2_hooke": h4.get("theta2_ideology_accel"),
        "p_theta2": h4.get("p_theta2_cluster_perm"),
        "wear_pre1996_mean": round(float(np.mean(pre_w)), 3) if pre_w else None,
        "wear_post1996_mean": round(float(np.mean(post_w)), 3) if post_w else None,
        "trajectories": trajectories,
        "hooke_scatter": {
            "abs_u_rel": [round(x, 4) for x in u_pts],
            "neg_wear_rate": [round(x, 4) for x in neg_w_pts],
            "labels": [t["label"] for t in trajectories],
            "era_post1996": [bool(m["era_post1996"]) for m in mandates],
            "fit_line_x": fit_x,
            "fit_line_y": fit_y,
        },
    }


def _inspect_sandbox_country(iso: str, project_root: Path) -> Dict[str, Any]:
    fw = SandboxFirewall(project_root=project_root)
    rng = np.random.default_rng(deterministic_seed_v3("STUDIO_PHYSICS_B_SANDBOX", iso))
    spec = next(s for s in SANDBOX_COUNTRY_SPECS if s["id"] == iso)

    # 1. MARPOR centrado (R_cab - R_parl) vs crudo (R_cab)
    mp = fw.load_canonical_npz(iso, f"{iso}_MARPOR_CABINET_SUPPLY_RC_S1")
    ch = {name: mp["state_raw"][:, i] for i, name in enumerate(mp["channel_names"])}
    fc = compute_centered_marpor_forcing(mp["t_years"], ch["cab_rile_weighted"], ch["parl_rile_weighted"])

    sign_corrections: List[Dict[str, Any]] = []
    for k in range(fc["t_elec"].size):
        if fc["s_raw"][k] != 0.0 and fc["s_rel"][k] != 0.0 and fc["s_raw"][k] != fc["s_rel"][k]:
            sign_corrections.append(
                {
                    "year": round(float(fc["t_elec"][k]), 2),
                    "calendar_year": int(math.floor(float(fc["t_elec"][k]))),
                    "r_cab_raw": round(float(fc["r_cab"][k]), 2),
                    "r_parl": round(float(fc["r_parl"][k]), 2),
                    "delta_r_centered": round(float(fc["delta_r"][k]), 2),
                    "raw_sign": int(fc["s_raw"][k]),
                    "centered_sign": int(fc["s_rel"][k]),
                }
            )

    marpor_payload = {
        "n_elections": int(fc["t_elec"].size),
        "year_range": [round(float(fc["t_elec"][0]), 2), round(float(fc["t_elec"][-1]), 2)],
        "t_elec": [round(float(x), 3) for x in fc["t_elec"]],
        "r_cab_raw": [round(float(x), 3) for x in fc["r_cab"]],
        "r_parl": [round(float(x), 3) for x in fc["r_parl"]],
        "delta_r_centered": [round(float(x), 3) for x in fc["delta_r"]],
        "u_rel": [round(float(x), 4) for x in fc["u_rel"]],
        "s_rel": [int(x) for x in fc["s_rel"]],
        "s_raw": [int(x) for x in fc["s_raw"]],
        "raw_pct_negative": round(float(np.mean(fc["r_cab"] < 0.0) * 100.0), 1),
        "centered_pct_negative": round(float(np.mean(fc["delta_r"] < 0.0) * 100.0), 1),
        "raw_sign_flips": int(np.sum(np.diff(fc["s_raw"]) != 0)),
        "centered_sign_flips": int(np.sum(np.diff(fc["s_rel"][fc["s_rel"] != 0.0]) != 0)),
        "sign_corrections": sign_corrections,
    }

    # 2. Desgaste intralegislatura (sin saltos electorales, cero s(t) * raw_net)
    if iso == "USA":
        u_app = fw.load_canonical_npz("USA", "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2")
        u_raw = u_app["state_raw"][:, 0]
        u_mids = segment_mandates_from_sawtooth(u_app["state_raw"][:, 2])
        u_proj = project_step_forcing_to_grid(
            u_app["t_years"], fc["t_elec"], fc["u_rel"], fc["s_rel"], tau_half_yr=DEFAULT_TAU_PRIMARY_YR
        )
        wear_payload = _build_within_term_wear_visual(
            u_app["t_years"],
            u_raw,
            u_mids,
            np.abs(u_proj["u"]),
            causal_class="A",
            series_label="USA_EXEC_APPROVAL_QUARTERLY (Gallup, Tipo A)",
            rng=rng,
        )
    elif iso in ("ESP", "GBR"):
        ead = fw.load_canonical_npz(iso, f"{iso}_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1")
        ch_e = {name: ead["state_raw"][:, i] for i, name in enumerate(ead["channel_names"])}
        raw_net = ch_e["raw_net_ead_unsmoothed_qtr"]
        mids_e = segment_mandates_from_sawtooth(ch_e["exec_unsigned_tenure_qtr_sawtooth"])
        e_proj = project_step_forcing_to_grid(
            ead["t_years"], fc["t_elec"], fc["u_rel"], fc["s_rel"], tau_half_yr=DEFAULT_TAU_PRIMARY_YR
        )
        wear_payload = _build_within_term_wear_visual(
            ead["t_years"],
            raw_net,
            mids_e,
            np.abs(e_proj["u"]),
            causal_class="B",
            series_label=f"{iso}_EAD_DYAD_APPROVAL_QUARTERLY (raw_net sin suavizar, Tipo B)",
            rng=rng,
        )
    else:
        wear_payload = {
            "available": False,
            "series_label": "Sin serie trimestral EAD en bóveda v2.0b para NOR",
            "causal_class": None,
            "s_times_raw_net_banned": True,
            "note": (
                "Noruega no posee tensor trimestral EAD_DYAD_APPROVAL_QUARTERLY en la bóveda v2.0b; "
                "su contraste en Física B v3.0 opera en los brazos Tipo A de forzamiento centrado MARPOR, "
                "hazard electoral Weibull (H_B2), pérdida de voto ParlGov (H_B3) y supervivencia de gabinetes (H_B4)."
            ),
            "trajectories": [],
            "hooke_scatter": {"abs_u_rel": [], "neg_wear_rate": [], "labels": [], "era_post1996": [], "fit_line_x": [], "fit_line_y": []},
        }

    # 3. Alternancia electoral (Weibull vs nulo Markov) + ΔV_inc (corrigiendo USA dv_pres!)
    if iso in ("ESP", "GBR", "NOR"):
        shares_df, cabs_df = fw.load_parlgov_sandbox()
        el_data = build_parlgov_incumbent_vote_loss_for_iso(iso, shares_df, cabs_df, fc)
        t_el = el_data["t_elec"]
        dv_inc = el_data["delta_v_inc"]
        pre_ten = el_data["pre_tenure_yr"]
        pre_e4 = el_data["pre_exposure"]
        s_el = el_data["bloc_signs"]
        vote_fix_note = "ΔV_inc ParlGov Tipo A (cambio de cuota de voto del gabinete saliente no-caretaker)."

        # Episodios de gabinete ParlGov sandbox post-1945 (respeta Regla Anti-Tony-Blair GBR <= 1944
        # y homogeneidad democrática de posguerra) usando el evento canónico de terminación/censura
        cb_iso = cabs_df[
            (cabs_df["country_iso3"] == iso)
            & (~cabs_df["caretaker_flag"].astype(bool))
            & (cabs_df["start_year"].astype(int) >= 1945)
        ].copy()
        cb_iso = cb_iso.sort_values("start_t_years").reset_index(drop=True)
        cab_durs = np.maximum(cb_iso["episode_duration_yr"].astype(float).to_numpy(), 0.08)
        cab_era = (cb_iso["start_year"].astype(int).to_numpy() >= 1996).astype(np.float64)
        cab_ev = cb_iso["turnover_or_termination_event"].astype(bool).astype(np.float64).to_numpy()
        surv_src = f"PARLGOV_SANDBOX_POST1945_{iso}"
    else:
        # USA: elecciones presidenciales ejecutivas post-1933 (Anti-Blair), con ΔV_inc MISMO PARTIDO corregido!
        # PROHIBIDO usar USA_HOUSE bienal para hazard ejecutivo (corrige bug L990/L1698).
        usa_pres = fw.load_canonical_npz("USA", "USA_USA_PRES_ELECTION_INCUMBENCY_RC_S1")
        mask33 = usa_pres["t_years"] >= 1933.0
        t_el = usa_pres["t_years"][mask33]
        v_pres = usa_pres["state_raw"][mask33, 0]  # incumbent_party_pop_vote_margin_2p (2 * V_inc - 100)
        pre_ten = usa_pres["state_raw"][mask33, 2]
        f_pre = build_usa_exec_forcing_on_grid(t_el - 0.10, tau_half_yr=DEFAULT_TAU_PRIMARY_YR)
        f_post = build_usa_exec_forcing_on_grid(t_el + 0.30, tau_half_yr=DEFAULT_TAU_PRIMARY_YR)
        pre_e4 = f_pre["e_tau"]
        s_pre = f_pre["s"]
        s_el = f_post["s"]
        # Cambio interelectoral real del MISMO partido incumbente en puntos porcentuales (cuota 2-partidos = 0.5 * margen):
        # Si la Casa Blanca cambió de partido en k-1 (s_pre[k] != s_pre[k-1]), el margen previo del nuevo incumbente fue -v_pres[k-1]!
        dv_inc = np.full(v_pres.size, math.nan, dtype=np.float64)
        for k in range(1, v_pres.size):
            prev_own_margin = float(v_pres[k - 1]) if (s_pre[k] == s_pre[k - 1]) else (-float(v_pres[k - 1]))
            dv_inc[k] = 0.5 * (float(v_pres[k]) - prev_own_margin)
        vote_fix_note = (
            "Corrección forense L1674 + alineación de partido aplicada: ΔV_inc = 0.5 * (margen_k − margen_propio_{k−1}) "
            "en puntos porcentuales 2-partidos (invierte signo de margen_{k-1} tras alternancias en Casa Blanca); "
            "solo elecciones presidenciales ejecutivas post-1933; USA estratificado como PRES_TERM_LIMITED (Enm. 22)."
        )
        usa_eps = _build_usa_presidential_episodes_sandbox()
        cab_durs = np.array([e["episode_duration_yr"] for e in usa_eps], dtype=np.float64)
        cab_era = np.array([1.0 if e["era_post1996_flag"] else 0.0 for e in usa_eps], dtype=np.float64)
        cab_ev = np.array([1.0 if e["turnover_or_termination_event"] else 0.0 for e in usa_eps], dtype=np.float64)
        surv_src = "USA_EXEC_CALENDAR_SANDBOX"

    haz_payload = _build_hazard_curve_payload(t_el, s_el, rng=rng, n_markov_sim=399)
    psi_res = evaluate_metric3_psi_loop(t_el, dv_inc, pre_e4, pre_ten, s_el, n_perm=299, rng=rng)
    a3a = psi_res["arm_3a_incumbent_vote_loss"]

    valid_v = np.isfinite(dv_inc)
    dv_pre96 = dv_inc[valid_v & (t_el < 1996.0)]
    dv_post96 = dv_inc[valid_v & (t_el >= 1996.0)]

    # Tasa de alternancia pre-1996 vs post-1996
    dt_a, _, fl_a = _extract_bloc_transitions(t_el, s_el)
    nz_t = t_el[s_el != 0.0]
    t_tr = nz_t[1:] if nz_t.size >= 2 else np.empty(0)
    fl_pre96 = fl_a[t_tr < 1996.0] if t_tr.size == fl_a.size else np.empty(0)
    fl_post96 = fl_a[t_tr >= 1996.0] if t_tr.size == fl_a.size else np.empty(0)

    # 4. Contraste Pre-1996 vs Post-1996 (Kaplan-Meier + Cox PH con censura real)
    pre_m = cab_era < 0.5
    post_m = cab_era > 0.5
    cox_1c = _single_country_cox_era(cab_durs, cab_ev, cab_era)

    pre_post_payload = {
        "survival_source": surv_src,
        "n_pre1996": int(np.sum(pre_m)),
        "n_post1996": int(np.sum(post_m)),
        "censored_frac_pre1996": round(float(1.0 - np.mean(cab_ev[pre_m])), 4) if np.any(pre_m) else 0.0,
        "censored_frac_post1996": round(float(1.0 - np.mean(cab_ev[post_m])), 4) if np.any(post_m) else 0.0,
        "median_dur_pre1996_yr": round(float(np.median(cab_durs[pre_m])), 2) if np.any(pre_m) else None,
        "median_dur_post1996_yr": round(float(np.median(cab_durs[post_m])), 2) if np.any(post_m) else None,
        "cox_ph_era": cox_1c,
        "kaplan_meier_pre1996": compute_kaplan_meier_curve(cab_durs[pre_m], cab_ev[pre_m]),
        "kaplan_meier_post1996": compute_kaplan_meier_curve(cab_durs[post_m], cab_ev[post_m]),
        "era_comparison_bars": {
            "metrics": ["Duración med. gab. (a)", "Desgaste aprob. (pts/a)", "ΔV_inc medio (pp)", "Tasa alternancia (%)"],
            "pre1996": [
                round(float(np.median(cab_durs[pre_m])), 2) if np.any(pre_m) else None,
                wear_payload.get("wear_pre1996_mean"),
                round(float(np.mean(dv_pre96)), 2) if dv_pre96.size > 0 else None,
                round(float(np.mean(fl_pre96) * 100.0), 1) if fl_pre96.size > 0 else None,
            ],
            "post1996": [
                round(float(np.median(cab_durs[post_m])), 2) if np.any(post_m) else None,
                wear_payload.get("wear_post1996_mean"),
                round(float(np.mean(dv_post96)), 2) if dv_post96.size > 0 else None,
                round(float(np.mean(fl_post96) * 100.0), 1) if fl_post96.size > 0 else None,
            ],
        },
    }

    fw_audit = fw.audit_summary()
    assert fw_audit["non_sandbox_files_opened_count"] == 0
    assert fw_audit["firewall_intact"] is True

    return {
        "target_id": iso,
        "kind": "sandbox_country",
        "name": spec["name"],
        "badge": spec["badge"],
        "stratum": spec["stratum"],
        "term_limit_confounded": bool(spec["stratum"] != "PARL_NO_TERM_LIMIT"),
        "description": spec["description"],
        "marpor_forcing": marpor_payload,
        "within_term_wear": wear_payload,
        "alternation_hazard": haz_payload,
        "vote_loss": {
            "status": a3a.get("status", "UNAVAILABLE"),
            "fix_note": vote_fix_note,
            "n_elections": a3a.get("n_elections", 0),
            "mean_delta_v_inc": a3a.get("mean_delta_v_inc"),
            "psi_vs_tenure": a3a.get("vs_tenure", {}).get("psi_v") if a3a.get("status") == "OK" else None,
            "p_vs_tenure": a3a.get("vs_tenure", {}).get("p_perm") if a3a.get("status") == "OK" else None,
            "psi_vs_abs_e4": a3a.get("vs_abs_exposure", {}).get("psi_v") if a3a.get("status") == "OK" else None,
            "p_vs_abs_e4": a3a.get("vs_abs_exposure", {}).get("p_perm") if a3a.get("status") == "OK" else None,
            "points": {
                "t_elec": [round(float(x), 2) for x in t_el[valid_v]],
                "delta_v_inc": [round(float(x), 3) for x in dv_inc[valid_v]],
                "pre_tenure_yr": [round(float(x), 2) for x in pre_ten[valid_v]],
                "pre_abs_e4": [round(float(abs(x)), 4) for x in pre_e4[valid_v]],
            },
        },
        "pre_post_1996_contrast": pre_post_payload,
        "firewall_audit": {
            **fw_audit,
            "virgin_44_locked": True,
        },
    }


def _inspect_synthetic_oracle(oracle_id: str, seed: int) -> Dict[str, Any]:
    spec = next(s for s in SYNTHETIC_ORACLE_SPECS if s["id"] == oracle_id)
    rng = np.random.default_rng(deterministic_seed_v3("STUDIO_PHYSICS_B_ORACLE", oracle_id, int(seed)))
    sim = _simulate_panel_dataset(
        oracle_id,
        rng,
        n_countries_b1=18,
        n_countries_b1_hooke=18,
        n_countries_b2_b3=18,
        n_countries_b4=24,
    )

    # Panel evaluation across synthetic countries (fast, zero real files touched!)
    r_b1 = evaluate_h_b1_within_term_wear_panel(sim["b1_series"], h_qtr=4, alpha_cal=DEFAULT_ALPHA_CALIBRATED, n_boot=99, rng=rng)
    r_b2 = evaluate_h_b2_weibull_hazard_panel(sim["b2_elecs"], alpha_cal=DEFAULT_ALPHA_CALIBRATED, n_markov_sim=99, rng=rng)
    r_b3 = evaluate_h_b3_vote_loss_panel(sim["b3_votes"], alpha_cal=DEFAULT_ALPHA_CALIBRATED, n_boot=99, rng=rng)
    r_b4 = evaluate_h_b4_cabinet_survival_panel(sim["cab_episodes"], alpha_cal=DEFAULT_ALPHA_CALIBRATED, n_boot=99, include_diagnostics=True, rng=rng)

    # País representativo #0 del panel sintético para gráficos de trayectorias + forcing
    p0_el = sim["b2_elecs"][0]
    p0_v = sim["b3_votes"][0]
    t_el = p0_el["t_elec"]
    s_el = p0_el["bloc_signs"]
    # Emular R_parl con deriva izquierda europea (-10) y R_cab centrado alrededor de R_parl
    r_parl = -10.0 + rng.normal(0.0, 4.0, size=t_el.size)
    delta_r = s_el * rng.uniform(5.0, 22.0, size=t_el.size)
    r_cab = r_parl + delta_r
    fc = compute_centered_marpor_forcing(t_el, r_cab, r_parl)

    synth_sign_corrections: List[Dict[str, Any]] = []
    for k in range(fc["t_elec"].size):
        if fc["s_raw"][k] != 0.0 and fc["s_rel"][k] != 0.0 and fc["s_raw"][k] != fc["s_rel"][k]:
            synth_sign_corrections.append(
                {
                    "year": round(float(fc["t_elec"][k]), 2),
                    "calendar_year": int(math.floor(float(fc["t_elec"][k]))),
                    "r_cab_raw": round(float(fc["r_cab"][k]), 2),
                    "r_parl": round(float(fc["r_parl"][k]), 2),
                    "delta_r_centered": round(float(fc["delta_r"][k]), 2),
                    "raw_sign": int(fc["s_raw"][k]),
                    "centered_sign": int(fc["s_rel"][k]),
                }
            )

    marpor_payload = {
        "n_elections": int(t_el.size),
        "year_range": [round(float(t_el[0]), 2), round(float(t_el[-1]), 2)],
        "t_elec": [round(float(x), 3) for x in fc["t_elec"]],
        "r_cab_raw": [round(float(x), 3) for x in fc["r_cab"]],
        "r_parl": [round(float(x), 3) for x in fc["r_parl"]],
        "delta_r_centered": [round(float(x), 3) for x in fc["delta_r"]],
        "u_rel": [round(float(x), 4) for x in fc["u_rel"]],
        "s_rel": [int(x) for x in fc["s_rel"]],
        "s_raw": [int(x) for x in fc["s_raw"]],
        "raw_pct_negative": round(float(np.mean(fc["r_cab"] < 0.0) * 100.0), 1),
        "centered_pct_negative": round(float(np.mean(fc["delta_r"] < 0.0) * 100.0), 1),
        "raw_sign_flips": int(np.sum(np.diff(fc["s_raw"]) != 0)),
        "centered_sign_flips": int(np.sum(np.diff(fc["s_rel"][fc["s_rel"] != 0.0]) != 0)),
        "sign_corrections": synth_sign_corrections,
    }

    # Desgaste intralegislatura visual desde país #0 + métricas de panel H_B1
    s0 = sim["b1_series"][0]
    wear_vis = _build_within_term_wear_visual(
        s0["t_years"],
        s0["raw_approval"],
        s0["mandate_ids"],
        s0["abs_u_rel"],
        causal_class="SYNTHETIC",
        series_label=f"{oracle_id} (país muestra + panel M=18)",
        rng=rng,
    )
    wear_vis["mean_wear_rate_per_yr"] = r_b1["arm_H_B1a_base_wear"].get("mean_wear_rate_per_yr")
    wear_vis["t_wear"] = r_b1["arm_H_B1a_base_wear"].get("t_wear")
    wear_vis["p_wear_wild"] = r_b1["arm_H_B1a_base_wear"].get("p_combined")
    wear_vis["theta2_hooke"] = r_b1["arm_H_B1b_hooke_theta2"].get("theta2_hooke")
    wear_vis["p_theta2"] = r_b1["arm_H_B1b_hooke_theta2"].get("p_combined")

    # Hazard agregado del panel sintético H_B2
    p0_emp = float(r_b2["empirical_turnover_rate"])
    k_hat = float(r_b2["k_weibull_hat"])
    lam_eff = -math.log(max(1.0 - p0_emp, 1e-4)) / (4.0**k_hat)
    d_grid = np.linspace(2.0, 18.0, 33, dtype=np.float64)
    bins_synth: List[Dict[str, Any]] = []
    mids = [2.5, 6.5, 10.5, 15.0]
    for bi, b_rec in enumerate(r_b2["empirical_hazard_bins"]):
        n_tr = int(b_rec["n_transitions"])
        se_b = math.sqrt(max(p0_emp * (1.0 - p0_emp), 1e-4) / max(n_tr, 1))
        d_end_m = max(mids[bi], 4.0)
        p_w = 1.0 - math.exp(-lam_eff * max((d_end_m**k_hat) - (max(0.0, d_end_m - 4.0) ** k_hat), 1e-12))
        bins_synth.append(
            {
                "label": b_rec["label"],
                "mid_yr": mids[bi],
                "n_transitions": n_tr,
                "n_flips": int(b_rec["n_flips"]),
                "empirical_prob": b_rec["empirical_flip_prob"],
                "markov_flat_prob": round(p0_emp, 4),
                "markov_ci95_lo": round(max(0.0, p0_emp - 1.96 * se_b), 4),
                "markov_ci95_hi": round(min(1.0, p0_emp + 1.96 * se_b), 4),
                "weibull_pred_prob": round(p_w, 4),
            }
        )

    haz_payload = {
        "status": "OK",
        "n_transitions": r_b2["n_transitions_total"],
        "n_alternations": r_b2["n_alternations_total"],
        "empirical_turnover_rate": round(p0_emp, 4),
        "k_weibull_hat": round(k_hat, 4),
        "k_weibull_bc": r_b2.get("k_weibull_bc"),
        "lrt_2dll_vs_k1": r_b2["lrt_2dll_vs_k1"],
        "p_markov_sim": r_b2["p_combined"],
        "mean_d_flip_yr": None,
        "mean_d_stay_yr": None,
        "bins": bins_synth,
        "smooth_d_yr": [round(float(x), 2) for x in d_grid],
        "smooth_weibull_prob": [
            round(1.0 - math.exp(-lam_eff * max((float(dg) ** k_hat) - (max(0.0, float(dg) - 4.0) ** k_hat), 1e-12)), 4)
            for dg in d_grid
        ],
        "smooth_markov_prob": [round(p0_emp, 4) for _ in d_grid],
    }

    # Voto incumbente y alternancia reales pre-1996 vs post-1996 del panel sintético (cero copias idénticas)
    valid_v = np.isfinite(p0_v["delta_v_inc"])
    synth_dv_pre: List[float] = []
    synth_dv_post: List[float] = []
    for vr in sim["b3_votes"]:
        dv_c = np.asarray(vr["delta_v_inc"], dtype=np.float64)
        te_c = np.asarray(vr["t_elec"], dtype=np.float64)
        fin_c = np.isfinite(dv_c) & np.isfinite(te_c)
        synth_dv_pre.extend(dv_c[fin_c & (te_c < 1996.0)].tolist())
        synth_dv_post.extend(dv_c[fin_c & (te_c >= 1996.0)].tolist())

    synth_fl_pre: List[float] = []
    synth_fl_post: List[float] = []
    for er in sim["b2_elecs"]:
        te_c = np.asarray(er["t_elec"], dtype=np.float64)
        sb_c = np.asarray(er["bloc_signs"], dtype=np.float64)
        _, _, fl_c = _extract_bloc_transitions(te_c, sb_c)
        nz_t = te_c[sb_c != 0.0]
        if nz_t.size >= 2 and fl_c.size == nz_t.size - 1:
            t_tr = nz_t[1:]
            synth_fl_pre.extend(fl_c[t_tr < 1996.0].tolist())
            synth_fl_post.extend(fl_c[t_tr >= 1996.0].tolist())

    ca = r_b4["censoring_audit"]
    cox_s = r_b4["cox_ph_stratified"]
    weib_s = r_b4["weibull_fe_right_censored"]

    pre_post_payload = {
        "survival_source": f"SYNTHETIC_PANEL_{oracle_id}_M24",
        "n_pre1996": ca["n_pre1996"],
        "n_post1996": ca["n_post1996"],
        "censored_frac_pre1996": ca["right_censored_frac_pre1996"],
        "censored_frac_post1996": ca["right_censored_frac_post1996"],
        "median_dur_pre1996_yr": ca["median_dur_pre1996_yr"],
        "median_dur_post1996_yr": ca["median_dur_post1996_yr"],
        "cox_ph_era": {
            "status": "OK",
            "beta_era": cox_s["beta_era_net"],
            "se": cox_s["se_lin_wei"],
            "hr_era_post1996": cox_s["hr_era_post1996"],
            "p_two_sided": cox_s["p_two_sided_combined"],
            "weibull_k_shape": weib_s.get("k_weibull_shape"),
            "weibull_hr_post1996": weib_s.get("hr_era_post1996"),
        },
        "kaplan_meier_pre1996": r_b4["kaplan_meier_pre1996"],
        "kaplan_meier_post1996": r_b4["kaplan_meier_post1996"],
        "era_comparison_bars": {
            "metrics": ["Duración med. gab. (a)", "Desgaste aprob. (pts/a)", "ΔV_inc medio (pp)", "Tasa alternancia (%)"],
            "pre1996": [
                ca["median_dur_pre1996_yr"],
                wear_vis.get("wear_pre1996_mean"),
                round(float(np.mean(synth_dv_pre)), 2) if synth_dv_pre else None,
                round(float(np.mean(synth_fl_pre) * 100.0), 1) if synth_fl_pre else None,
            ],
            "post1996": [
                ca["median_dur_post1996_yr"],
                wear_vis.get("wear_post1996_mean"),
                round(float(np.mean(synth_dv_post)), 2) if synth_dv_post else None,
                round(float(np.mean(synth_fl_post) * 100.0), 1) if synth_fl_post else None,
            ],
        },
    }

    return {
        "target_id": oracle_id,
        "kind": "synthetic_oracle",
        "seed": int(seed),
        "name": spec["name"],
        "badge": spec["badge"],
        "stratum": spec["stratum"],
        "term_limit_confounded": False,
        "description": spec["description"],
        "marpor_forcing": marpor_payload,
        "within_term_wear": wear_vis,
        "alternation_hazard": haz_payload,
        "vote_loss": {
            "status": "OK",
            "fix_note": f"Panel sintético M=18 ({oracle_id}): Wild Cluster Bootstrap-t por país.",
            "n_elections": r_b3["n_elections_total"],
            "mean_delta_v_inc": r_b3["unconditional_cost_of_ruling"]["mean_delta_v_inc_pp"],
            "psi_vs_tenure": r_b3["arm_H_B3a_cost_of_ruling_tenure"]["psi_tenure"],
            "p_vs_tenure": r_b3["arm_H_B3a_cost_of_ruling_tenure"]["p_combined"],
            "psi_vs_abs_e4": r_b3["arm_H_B3b_hooke_vote_loss"]["psi_hooke_e4"],
            "p_vs_abs_e4": r_b3["arm_H_B3b_hooke_vote_loss"]["p_combined"],
            "points": {
                "t_elec": [round(float(x), 2) for x in p0_v["t_elec"][valid_v]],
                "delta_v_inc": [round(float(x), 3) for x in p0_v["delta_v_inc"][valid_v]],
                "pre_tenure_yr": [round(float(x), 2) for x in p0_v["pre_tenure_yr"][valid_v]],
                "pre_abs_e4": [round(float(x), 4) for x in p0_v["pre_abs_e4"][valid_v]],
            },
        },
        "pre_post_1996_contrast": pre_post_payload,
        "firewall_audit": {
            "allowed_sandbox_iso3": sorted(ALLOWED_SANDBOX_ISO3),
            "countries_touched": [],
            "non_sandbox_files_opened_count": 0,
            "sandbox_npz_opened_count": 0,
            "firewall_intact": True,
            "virgin_44_locked": True,
        },
    }


def inspect_physics_b_target(
    target_id: str,
    *,
    seed: int = 20261130,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Punto de entrada principal del endpoint `/api/physics-b/inspect`.
    Bloquea CUALQUIER país fuera de `{ESP, GBR, NOR, USA}` con `SandboxFirewallError`.
    """
    raw_t = str(target_id or "").strip().upper()
    root = (project_root or Path(__file__).resolve().parents[1]).resolve()

    if raw_t in ALLOWED_SANDBOX_ISO3:
        return _inspect_sandbox_country(raw_t, root)
    if raw_t in ALLOWED_ORACLE_IDS:
        return _inspect_synthetic_oracle(raw_t, int(seed))
    if raw_t in VIRGIN_44_ISO3 or (len(raw_t) == 3 and raw_t.isalpha()):
        raise SandboxFirewallError(
            f"Cortafuegos Física B bloqueó '{raw_t}': los 44 países vírgenes permanecen 100 % sellados "
            f"pre-prerregistro v3.0. Solo están autorizados {sorted(ALLOWED_SANDBOX_ISO3)} y oráculos sintéticos."
        )
    raise KeyError(
        f"Objetivo Física B desconocido: '{target_id}'. "
        f"Permitidos: {sorted(ALLOWED_SANDBOX_ISO3)} o {sorted(ALLOWED_ORACLE_IDS)}."
    )
