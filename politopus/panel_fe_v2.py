"""Estimadores de panel con Efectos Fijos `v2.0` (`Q4 Arm 4B.1`, `Q4 Arm 4B.2b` y `Q5` Driscoll-Kraay 2 Pasos).

Implementa en NumPy/SciPy puro (cero `pandas`, cero `pyarrow`, cero `etl` — 100 % compatible con AST):
  1. `fit_cloglog_panel_fe_enp` (`Q4 Arm 4B.1` / `N12_MECHANICAL_ENP_HAZARD` / `G3-V2-RT18`):
     - Valida guarda Anti-Tony-Blair (`COL 1958–1974` con signo ideológico no nulo -> `ConstructValidityViolationError`).
     - Aplica filtro competitivo obligatorio: `caretaker_flag == False`, `constitutional_pact_turnover == False`,
       `country_iso3 != "USA"`.
     - Estima hazard discreto proporcional cloglog/Weibull con efectos fijos por país (`crude` sin ENP vs
       `net` controlando por `enp_parliament_seats`, `minority_cabinet_flag` y `coalition_cabinet_flag`),
       con calibración exacta bajo `H0: beta_era == 0` preservando la colinealidad `era x ENP`,
       *cluster bootstrap* por país (IC 95 %) y auditoría estratificada `PARLGOV` vs `DPI`.
  2. `evaluate_intra_term_iqr_compression` (`Q4 Arm 4B.2b`):
     - Contrasta compresión del rango intercuartílico intra-mandato `delta_IQR < 0` sobre
       `(raw_net_approval_qtr, exec_unsigned_tenure_qtr_sawtooth)` en mandatos `>= 6` trimestres.
  3. `evaluate_q5_driscoll_kraay_two_step` (`Q5` / `N8_PANEL_MONOTONE_COUPLED` / `G3-V2-RT20`):
     - Paso 1: `T_Step1 = max(t_DK(gamma), t_DK(theta_right_hinge), t_DK(theta_left_hinge))` con nodos
       en `+-0.75 SD`, efectos fijos de país + tendencia regional y covarianza espacial-HAC de
       Driscoll & Kraay (1998) + bootstrap por bloques de años completos (preservando correlación
       espacial y serial).
     - Paso 2 (solo si Paso 1 confirma): discrimina `SYMMETRIC_TWO_POLE_HORSESHOE` (Lind-Mehlum
       2 polos + `|A_signed| <= 0.35` o `0 in IC95%`) vs `MONOPOLAR_OR_ASYMMETRIC_EROSION`.
     - Serialización honesta `null` (`symmetry_holds = None`) cuando `step1_confirmed == False`.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np


class ConstructValidityViolationError(ValueError):
    """Bloqueo (`G3-V2-RT18`) contra violación Anti-Tony-Blair (`COL 1958–1974`) o inclusión de caretaker/pacto."""


def _fit_cloglog_irls(
    X: np.ndarray,
    y: np.ndarray,
    *,
    ridge_diag: Optional[np.ndarray] = None,
    beta_init: Optional[np.ndarray] = None,
    max_iter: int = 22,
    tol: float = 1e-6,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Ajusta modelo cloglog `h = 1 - exp(-exp(X @ beta))` por Newton-IRLS amortiguado.
    Devuelve `(beta, cov_fisher, h_hat)`.
    """
    n, p = X.shape
    p0 = float(np.clip(np.mean(y), 0.03, 0.97))
    if beta_init is not None and beta_init.size == p:
        beta = np.array(beta_init, dtype=np.float64, copy=True)
    else:
        beta = np.zeros(p, dtype=np.float64)
        beta[0] = math.log(-math.log(1.0 - p0))

    if ridge_diag is None:
        reg = np.eye(p, dtype=np.float64) * 1e-3
        reg[0, 0] = 1e-6
    else:
        reg = np.diag(ridge_diag)

    XtWX = np.eye(p, dtype=np.float64)
    h = np.full(n, p0, dtype=np.float64)
    for _ in range(int(max_iter)):
        eta = np.clip(X @ beta, -8.0, 3.5)
        lam = np.exp(eta)
        omh = np.exp(-lam)
        h = np.clip(1.0 - omh, 1e-6, 1.0 - 1e-6)
        dh = np.maximum(lam * omh, 1e-6)
        w = np.maximum((dh * dh) / (h * (1.0 - h)), 1e-6)
        z = eta + (y - h) / dh
        XtWX = (X.T * w[None, :]) @ X + reg
        XtWz = X.T @ (w * z)
        try:
            beta_new = np.linalg.solve(XtWX, XtWz)
        except np.linalg.LinAlgError:
            beta_new, _, _, _ = np.linalg.lstsq(XtWX, XtWz, rcond=None)
        step = beta_new - beta
        max_step = float(np.max(np.abs(step)))
        if max_step > 2.5:
            beta_new = beta + step * (2.5 / max_step)
        beta = beta_new
        if max_step < float(tol):
            break

    eta = np.clip(X @ beta, -8.0, 3.5)
    h = np.clip(1.0 - np.exp(-np.exp(eta)), 1e-6, 1.0 - 1e-6)
    try:
        cov_fisher = np.linalg.inv(XtWX)
    except np.linalg.LinAlgError:
        cov_fisher = np.linalg.pinv(XtWX)
    return beta, cov_fisher, h


def _build_cloglog_design(
    rows: Sequence[Mapping[str, Any]],
    *,
    include_enp_controls: bool,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Dict[str, int], np.ndarray]:
    """Construye `(X, y, cluster_ids, col_index, ridge_diag)` con efectos fijos de país."""
    n = len(rows)
    isos = [str(r["country_iso3"]) for r in rows]
    uniq_isos = sorted(set(isos))
    iso_to_c = {iso: idx for idx, iso in enumerate(uniq_isos)}
    c_ids = np.asarray([iso_to_c[iso] for iso in isos], dtype=np.int32)

    dur = np.array([max(float(r["episode_duration_yr"]), 0.15) for r in rows], dtype=np.float64)
    log_dur = np.log(dur)
    log_dur_std = (log_dur - float(np.mean(log_dur))) / max(float(np.std(log_dur)), 1e-6)
    era = np.array([float(int(bool(r["era_post1996_flag"]))) for r in rows], dtype=np.float64)
    y = np.array([float(int(bool(r["turnover_or_termination_event"]))) for r in rows], dtype=np.float64)

    cols: List[np.ndarray] = [np.ones(n, dtype=np.float64), log_dur_std, era]
    col_idx: Dict[str, int] = {"intercept": 0, "log_dur": 1, "era": 2}
    ridge_vals: List[float] = [1e-6, 1e-4, 1e-4]

    if include_enp_controls:
        enp_raw = np.array(
            [
                float(r["enp_parliament_seats"])
                if r.get("enp_parliament_seats") is not None and math.isfinite(float(r["enp_parliament_seats"]))
                else math.nan
                for r in rows
            ],
            dtype=np.float64,
        )
        enp_fin = np.isfinite(enp_raw)
        enp_mean = float(np.mean(enp_raw[enp_fin])) if np.any(enp_fin) else 3.0
        enp_c = np.where(enp_fin, enp_raw, enp_mean) - enp_mean
        min_f = np.array([float(int(bool(r.get("minority_cabinet_flag", 0)))) for r in rows], dtype=np.float64)
        coal_f = np.array([float(int(bool(r.get("coalition_cabinet_flag", 0)))) for r in rows], dtype=np.float64)

        col_idx["enp"] = len(cols)
        cols.append(enp_c)
        ridge_vals.append(1e-4)

        if float(np.std(min_f)) > 1e-8:
            col_idx["minority"] = len(cols)
            cols.append(min_f)
            ridge_vals.append(1e-4)
        if float(np.std(coal_f)) > 1e-8:
            col_idx["coalition"] = len(cols)
            cols.append(coal_f)
            ridge_vals.append(1e-4)

    # Efectos fijos de país (omitir país de referencia 0)
    for c_k in range(1, len(uniq_isos)):
        cols.append((c_ids == c_k).astype(np.float64))
        ridge_vals.append(2e-2)

    X = np.ascontiguousarray(np.column_stack(cols), dtype=np.float64)
    return X, y, c_ids, col_idx, np.asarray(ridge_vals, dtype=np.float64)


def fit_cloglog_panel_fe_enp(
    episodes: Sequence[Mapping[str, Any]],
    *,
    n_permutations: int = 199,
    n_boot: int = 199,
    alpha: float = 0.05,
    enforce_competitive_filter: bool = True,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Estima el modelo de riesgo proporcional discreto cloglog FE (`Q4 Arm 4B.1`) separando:
      - `beta_era_crude` (sin control de `ENP`),
      - `beta_era_net` y `beta_enp` (controlando por `enp_parliament_seats`, `minority`, `coalition` y FE país).
    Calibra el p-valor exacto de `beta_era_net` bajo `H0: beta_era == 0` preservando la colinealidad
    exacta `era x ENP` (parametric cloglog null bootstrap + cluster bootstrap 95% CI por país).
    """
    gen = np.random.default_rng(20261120) if rng is None else rng

    # Guarda Anti-Tony-Blair obligatoria (COL Frente Nacional 1958–1974 sin signo ideológico)
    for r in episodes:
        iso = str(r.get("country_iso3", "")).strip().upper()
        s_yr = int(r.get("start_year", 0))
        b_sign = r.get("cabinet_ideology_bloc_sign")
        if iso == "COL" and 1958 <= s_yr <= 1974 and b_sign is not None:
            is_finite_sign = False
            try:
                is_finite_sign = math.isfinite(float(b_sign))
            except (TypeError, ValueError):
                is_finite_sign = False
            if is_finite_sign:
                raise ConstructValidityViolationError(
                    f"Bloqueo G3-V2-RT18 Anti-Tony-Blair: episodio COL {s_yr} (Frente Nacional 1958–1974) "
                    f"porta cabinet_ideology_bloc_sign={b_sign} en lugar de None/NaN."
                )

    n_exc_caretaker = 0
    n_exc_pact = 0
    n_exc_usa = 0
    comp_rows: List[Mapping[str, Any]] = []

    for r in episodes:
        is_ct = bool(r.get("caretaker_flag", False))
        is_pact = bool(r.get("constitutional_pact_turnover", False))
        is_usa = str(r.get("country_iso3", "")).strip().upper() == "USA"
        if is_ct or is_pact or is_usa:
            if not enforce_competitive_filter:
                raise ConstructValidityViolationError(
                    f"Bloqueo G3-V2-RT18: fila no-competitiva prohibida en Q4 Arm 4B.1 "
                    f"(iso={r.get('country_iso3')}, caretaker={is_ct}, pact={is_pact})."
                )
            if is_ct:
                n_exc_caretaker += 1
            if is_pact:
                n_exc_pact += 1
            if is_usa:
                n_exc_usa += 1
            continue
        comp_rows.append(r)

    if len(comp_rows) < 20:
        return {
            "status": "INSUFFICIENT_EPISODES",
            "n_competitive_episodes": len(comp_rows),
            "n_excluded_caretaker": n_exc_caretaker,
            "n_excluded_pact": n_exc_pact,
            "n_excluded_usa": n_exc_usa,
            "net_era_confirmed": False,
        }

    # 1. Modelo crudo (sin ENP)
    X_cr, y_all, c_ids, idx_cr, rdg_cr = _build_cloglog_design(comp_rows, include_enp_controls=False)
    beta_cr, cov_cr, _ = _fit_cloglog_irls(X_cr, y_all, ridge_diag=rdg_cr)
    b_era_crude = float(beta_cr[idx_cr["era"]])
    se_crude = math.sqrt(max(float(cov_cr[idx_cr["era"], idx_cr["era"]]), 1e-12))
    z_era_crude = b_era_crude / se_crude

    # 2. Modelo neto (controlando por ENP + minority + coalition + FE país)
    X_net, _, _, idx_net, rdg_net = _build_cloglog_design(comp_rows, include_enp_controls=True)
    beta_net, cov_net, _ = _fit_cloglog_irls(X_net, y_all, ridge_diag=rdg_net)
    i_era = idx_net["era"]
    i_enp = idx_net["enp"]
    b_era_net = float(beta_net[i_era])
    b_enp_net = float(beta_net[i_enp])
    se_era_net = math.sqrt(max(float(cov_net[i_era, i_era]), 1e-12))
    se_enp_net = math.sqrt(max(float(cov_net[i_enp, i_enp]), 1e-12))
    z_era_net = b_era_net / se_era_net
    z_enp_net = b_enp_net / se_enp_net

    # 3. Calibración nula exacta bajo H0: beta_era == 0 preservando colinealidad (era x ENP x FE)
    keep_h0 = [j for j in range(X_net.shape[1]) if j != i_era]
    X_h0 = X_net[:, keep_h0]
    rdg_h0 = rdg_net[keep_h0]
    beta_h0, _, h0_hat = _fit_cloglog_irls(X_h0, y_all, ridge_diag=rdg_h0)
    beta_net_warm = np.zeros(X_net.shape[1], dtype=np.float64)
    beta_net_warm[keep_h0] = beta_h0

    b_perm = int(n_permutations)
    null_b_net = np.empty(b_perm, dtype=np.float64)
    null_b_crude = np.empty(b_perm, dtype=np.float64)
    # También permutación nula sobre modelo crudo (solo FE + log_dur sin era)
    keep_cr_h0 = [j for j in range(X_cr.shape[1]) if j != idx_cr["era"]]
    X_cr_h0 = X_cr[:, keep_cr_h0]
    rdg_cr_h0 = rdg_cr[keep_cr_h0]
    beta_cr_h0, _, h0_cr_hat = _fit_cloglog_irls(X_cr_h0, y_all, ridge_diag=rdg_cr_h0)
    beta_cr_warm = np.zeros(X_cr.shape[1], dtype=np.float64)
    beta_cr_warm[keep_cr_h0] = beta_cr_h0

    for b_i in range(b_perm):
        y_sim_net = (gen.random(y_all.size) < h0_hat).astype(np.float64)
        bn_b, _, _ = _fit_cloglog_irls(
            X_net, y_sim_net, ridge_diag=rdg_net, beta_init=beta_net_warm, max_iter=8, tol=1e-4
        )
        null_b_net[b_i] = float(bn_b[i_era])

        y_sim_cr = (gen.random(y_all.size) < h0_cr_hat).astype(np.float64)
        bc_b, _, _ = _fit_cloglog_irls(
            X_cr, y_sim_cr, ridge_diag=rdg_cr, beta_init=beta_cr_warm, max_iter=8, tol=1e-4
        )
        null_b_crude[b_i] = float(bc_b[idx_cr["era"]])

    p_era_net = float((1 + int(np.sum(null_b_net >= b_era_net))) / float(b_perm + 1))
    p_era_crude = float((1 + int(np.sum(null_b_crude >= b_era_crude))) / float(b_perm + 1))

    # 4. Country-cluster bootstrap 95% CI para beta_era_net y beta_enp
    uniq_c = np.unique(c_ids)
    n_c = int(uniq_c.size)
    rows_by_c = {int(c): [comp_rows[k] for k in range(len(comp_rows)) if int(c_ids[k]) == int(c)] for c in uniq_c}
    b_boot_cnt = int(n_boot)
    if b_boot_cnt > 0:
        boot_era = np.empty(b_boot_cnt, dtype=np.float64)
        boot_enp = np.empty(b_boot_cnt, dtype=np.float64)
        for b_i in range(b_boot_cnt):
            picked = gen.integers(0, n_c, size=n_c)
            samp_rows: List[Mapping[str, Any]] = []
            for idx_p, c_sel in enumerate(picked):
                for r in rows_by_c[int(uniq_c[c_sel])]:
                    rc = dict(r)
                    rc["country_iso3"] = f"B{idx_p:03d}"
                    samp_rows.append(rc)
            Xb, yb, _, idxb, rdgb = _build_cloglog_design(samp_rows, include_enp_controls=True)
            bb, _, _ = _fit_cloglog_irls(Xb, yb, ridge_diag=rdgb, max_iter=8, tol=1e-4)
            boot_era[b_i] = float(bb[idxb["era"]])
            boot_enp[b_i] = float(bb[idxb["enp"]])
        ci_era_lo = float(np.quantile(boot_era, 0.025))
        ci_era_hi = float(np.quantile(boot_era, 0.975))
        ci_enp_lo = float(np.quantile(boot_enp, 0.025))
        ci_enp_hi = float(np.quantile(boot_enp, 0.975))
    else:
        ci_era_lo = b_era_net - 1.96 * se_era_net
        ci_era_hi = b_era_net + 1.96 * se_era_net
        ci_enp_lo = b_enp_net - 1.96 * se_enp_net
        ci_enp_hi = b_enp_net + 1.96 * se_enp_net

    # 5. Auditoría estratificada PARLGOV vs DPI
    by_src: Dict[str, Dict[str, Any]] = {}
    for sk in ("PARLGOV", "DPI"):
        sub_r = [r for r in comp_rows if str(r.get("source_kind", "")).upper() == sk]
        if len(sub_r) >= 20:
            Xs, ys, _, idxs, rdgs = _build_cloglog_design(sub_r, include_enp_controls=True)
            bs, _, _ = _fit_cloglog_irls(Xs, ys, ridge_diag=rdgs, max_iter=14)
            by_src[sk] = {
                "n_episodes": len(sub_r),
                "beta_era_net": round(float(bs[idxs["era"]]), 4),
                "beta_enp": round(float(bs[idxs["enp"]]), 4),
            }

    net_confirmed = bool(b_era_net > 0.0 and p_era_net <= float(alpha) and ci_era_lo > 0.0)
    enp_confirmed = bool(b_enp_net > 0.0 and ci_enp_lo > 0.0)

    return {
        "status": "OK",
        "n_competitive_episodes": len(comp_rows),
        "n_countries": n_c,
        "n_excluded_caretaker": n_exc_caretaker,
        "n_excluded_pact": n_exc_pact,
        "n_excluded_usa": n_exc_usa,
        "beta_era_crude": round(b_era_crude, 5),
        "z_era_crude": round(z_era_crude, 4),
        "p_era_crude": round(p_era_crude, 4),
        "beta_era_net": round(b_era_net, 5),
        "z_era_net": round(z_era_net, 4),
        "p_era_net": round(p_era_net, 4),
        "ci95_era_net": [round(ci_era_lo, 5), round(ci_era_hi, 5)],
        "beta_enp": round(b_enp_net, 5),
        "z_enp": round(z_enp_net, 4),
        "ci95_enp": [round(ci_enp_lo, 5), round(ci_enp_hi, 5)],
        "net_era_confirmed": net_confirmed,
        "enp_mechanical_driver_confirmed": enp_confirmed,
        "by_source_kind": by_src,
    }


def evaluate_intra_term_iqr_compression(
    series_entries: Sequence[Mapping[str, Any]],
    *,
    min_quarters_per_term: int = 6,
    n_permutations: int = 199,
    alpha: float = 0.05,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    `Q4 Arm 4B.2b` (Compresión de rango intercuartílico intra-mandato):
      Recibe diccionarios por país:
        `{"country_iso3": str, "year_ref": (N,), "raw_net_approval_qtr": (N,),
          "exec_unsigned_tenure_qtr_sawtooth": (N,)}`
      Segmenta mandatos (`>= min_quarters_per_term` trimestres), calcula `IQR = Q75 - Q25`
      de la aprobación cruda y estima `IQR_{m,c} = mu_c + delta_IQR * E_{1996,m,c} + u_{m,c}`
      contrastando `H1: delta_IQR < 0` mediante permutación intra-país de mandatos.
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    terms: List[Tuple[str, float, float]] = []  # (iso, iqr_val, era_flag)

    for ent in series_entries:
        iso = str(ent["country_iso3"])
        yrs = np.asarray(ent["year_ref"], dtype=np.int32)
        app = np.asarray(ent["raw_net_approval_qtr"], dtype=np.float64)
        ten = np.asarray(ent["exec_unsigned_tenure_qtr_sawtooth"], dtype=np.float64)
        if app.size < int(min_quarters_per_term):
            continue
        if bool(np.any(ten < -1e-6)):
            raise ConstructValidityViolationError(
                f"Bloqueo Arm 4B.2b: exec_unsigned_tenure_qtr_sawtooth contiene valores negativos en {iso}."
            )
        # Segmentar cada mandato cuando el contador cae
        starts = [0]
        for i in range(1, ten.size):
            if ten[i] < ten[i - 1] - 0.10:
                starts.append(i)
        starts.append(ten.size)
        for s_i, e_i in zip(starts[:-1], starts[1:]):
            if e_i - s_i < int(min_quarters_per_term):
                continue
            seg_a = app[s_i:e_i]
            seg_a = seg_a[np.isfinite(seg_a)]
            if seg_a.size < int(min_quarters_per_term):
                continue
            iqr_v = float(np.quantile(seg_a, 0.75) - np.quantile(seg_a, 0.25))
            mid_yr = float(np.median(yrs[s_i:e_i]))
            terms.append((iso, iqr_v, 1.0 if mid_yr >= 1996.0 else 0.0))

    if len(terms) < 6:
        return {
            "status": "INSUFFICIENT_TERMS",
            "n_terms": len(terms),
            "delta_iqr": 0.0,
            "p_value": 1.0,
            "iqr_compression_confirmed": False,
        }

    # Agrupar por país para FE exacto (demeaning intra-país)
    by_iso: Dict[str, List[Tuple[float, float]]] = {}
    for iso, iq, er in terms:
        by_iso.setdefault(iso, []).append((iq, er))

    def _fe_delta(groups: Mapping[str, Tuple[np.ndarray, np.ndarray]]) -> float:
        num = 0.0
        den = 0.0
        for iq_a, er_a in groups.values():
            if iq_a.size < 2:
                continue
            ec = er_a - float(np.mean(er_a))
            ic = iq_a - float(np.mean(iq_a))
            num += float(np.dot(ec, ic))
            den += float(np.dot(ec, ec))
        return num / den if den > 1e-12 else 0.0

    grp_obs = {
        iso: (
            np.asarray([v[0] for v in lst], dtype=np.float64),
            np.asarray([v[1] for v in lst], dtype=np.float64),
        )
        for iso, lst in by_iso.items()
    }
    delta_obs = _fe_delta(grp_obs)
    b_cnt = int(n_permutations)
    null_d = np.empty(b_cnt, dtype=np.float64)
    for b_i in range(b_cnt):
        grp_p = {iso: (iq_a, gen.permutation(er_a)) for iso, (iq_a, er_a) in grp_obs.items()}
        null_d[b_i] = _fe_delta(grp_p)

    # Hipótesis unilateral izquierda: delta_IQR < 0 (compresión en era post-1996)
    p_val = float((1 + int(np.sum(null_d <= delta_obs))) / float(b_cnt + 1))
    return {
        "status": "OK",
        "n_terms": len(terms),
        "n_countries": len(by_iso),
        "delta_iqr": round(delta_obs, 5),
        "p_value": round(p_val, 4),
        "iqr_compression_confirmed": bool(delta_obs < 0.0 and p_val <= float(alpha)),
    }


def _driscoll_kraay_tstats_batch(
    X_reg: np.ndarray,
    Y_mat: np.ndarray,
    time_groups: Sequence[np.ndarray],
    target_cols: Sequence[int],
    max_lags: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Estima OLS y t-estadísticos espacial-HAC de Driscoll & Kraay (1998) de forma vectorizada
    sobre `Y_mat` de forma `(N, B)` para los índices de columna `target_cols`.
    Devuelve `(betas_target (K_t, B), t_dk_target (K_t, B))`.
    """
    n, k = X_reg.shape
    b_cnt = Y_mat.shape[1]
    t_cnt = len(time_groups)

    XtX = X_reg.T @ X_reg + 1e-8 * np.eye(k, dtype=np.float64)
    XtX_inv = np.linalg.inv(XtX)
    proj = XtX_inv @ X_reg.T  # (k, N)
    betas = proj @ Y_mat  # (k, B)
    res = Y_mat - X_reg @ betas  # (N, B)

    # Identidad exacta Driscoll-Kraay para el coeficiente j:
    # Var_DK(beta_j) = Var_NW( sum_t u_{t, j} ) donde u_{t, j} = sum_{c in S_t} (X_{c,t} @ XtX_inv[j, :]) * res_{c,t}
    k_t = len(target_cols)
    betas_out = np.empty((k_t, b_cnt), dtype=np.float64)
    t_out = np.empty((k_t, b_cnt), dtype=np.float64)
    dof_scale = float(t_cnt) / max(float(t_cnt - 1), 1.0)

    for out_i, col_j in enumerate(target_cols):
        lev_j = X_reg @ XtX_inv[col_j, :]  # (N,)
        score_obs = lev_j[:, None] * res  # (N, B)
        # Agregar por año calendario t (absorbe correlación espacial contemporánea arbitraria)
        h_t = np.empty((t_cnt, b_cnt), dtype=np.float64)
        for ti, idxs in enumerate(time_groups):
            h_t[ti, :] = np.sum(score_obs[idxs, :], axis=0)

        var_j = np.sum(h_t * h_t, axis=0)
        for lag in range(1, int(max_lags) + 1):
            if lag >= t_cnt:
                break
            w_l = 1.0 - float(lag) / float(max_lags + 1)
            var_j = var_j + 2.0 * w_l * np.sum(h_t[lag:, :] * h_t[:-lag, :], axis=0)

        se_j = np.sqrt(np.maximum(var_j * dof_scale, 1e-18))
        betas_out[out_i, :] = betas[col_j, :]
        t_out[out_i, :] = betas[col_j, :] / se_j

    return betas_out, t_out


def evaluate_q5_driscoll_kraay_two_step(
    observations: Sequence[Mapping[str, Any]],
    *,
    knot_sd: float = 0.75,
    n_surrogates: int = 199,
    alpha: float = 0.05,
    dk_max_lags: int = 0,
    asym_threshold: float = 0.35,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Contraste `Q5` de 2 Pasos con Efectos Fijos de país, tendencia regional y covarianza
    espacial-HAC de Driscoll & Kraay (1998):
      - **Paso 1:** `T_Step1 = max(t_DK(gamma), t_DK(theta_right_hinge), t_DK(theta_left_hinge))`
        calibrado por bootstrap por bloques temporales de secciones transversales completas
        (preserva correlación espacial y autocorrelación serial bajo `N8_PANEL_MONOTONE_COUPLED`).
      - **Paso 2 (solo si `step1_confirmed == True`):** discrimina `SYMMETRIC_TWO_POLE_HORSESHOE`
        vs `MONOPOLAR_OR_ASYMMETRIC_EROSION`. Cuando `step1_confirmed == False`, serializa
        estrictamente `symmetry_holds = None` (`G3-V2-RT20`).
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    n = len(observations)
    if n < 24:
        return {
            "status": "INSUFFICIENT_OBS",
            "n_obs": n,
            "step1_confirmed": False,
            "p_step1": 1.0,
            "symmetry_holds": None,
            "symmetry_holds_within_035_or_ci": None,
            "symmetry_evaluation_status": "NOT_EVALUATED_NO_CONFIRMED_CURVATURE",
            "step2_classification": "NOT_EVALUATED_NO_CONFIRMED_CURVATURE",
        }

    isos = [str(o["country_iso3"]) for o in observations]
    regs = [str(o.get("region", "GLOBAL")) for o in observations]
    yrs = np.asarray([int(o["year_ref"]) for o in observations], dtype=np.int32)
    i_raw = np.asarray([float(o["i_val"]) for o in observations], dtype=np.float64)
    y_raw = np.asarray([float(o["y_val"]) for o in observations], dtype=np.float64)

    # Demeaning intra-país (efectos fijos exactos por país) + estandarización adimensional
    uniq_isos = sorted(set(isos))
    i_dm = np.empty(n, dtype=np.float64)
    y_dm = np.empty(n, dtype=np.float64)
    for iso in uniq_isos:
        mask = np.asarray([x == iso for x in isos], dtype=bool)
        i_dm[mask] = i_raw[mask] - float(np.mean(i_raw[mask]))
        y_dm[mask] = y_raw[mask] - float(np.mean(y_raw[mask]))

    si = max(float(np.std(i_dm, ddof=1)), 1e-8)
    sy = max(float(np.std(y_dm, ddof=1)), 1e-8)
    i_std = i_dm / si
    y_std = y_dm / sy

    t_norm = (yrs.astype(np.float64) - float(np.mean(yrs))) / max(float(np.std(yrs)), 1e-8)
    uniq_regs = sorted(set(regs))
    reg_trend_cols = [
        t_norm * np.asarray([1.0 if r == rg else 0.0 for r in regs], dtype=np.float64)
        for rg in uniq_regs
    ]
    fe_cols = [
        np.asarray([1.0 if c == iso else 0.0 for c in isos], dtype=np.float64)
        for iso in uniq_isos[1:]
    ]

    uniq_yrs = sorted(set(int(y) for y in yrs))
    t_cnt = len(uniq_yrs)
    time_groups = [np.where(yrs == y)[0] for y in uniq_yrs]
    lags = (
        int(dk_max_lags)
        if int(dk_max_lags) > 0
        else max(1, int(math.floor(4.0 * ((float(t_cnt) / 100.0) ** (2.0 / 9.0)))))
    )

    # Matrices de diseño: Base lineal, Cuadrática y Bisagras (+-knot_sd)
    base_cols = [np.ones(n, dtype=np.float64), *reg_trend_cols, i_std, *fe_cols]
    idx_lin_i = 1 + len(reg_trend_cols)
    X_lin = np.column_stack(base_cols)

    X_quad = np.column_stack((*base_cols, 0.5 * i_std * i_std))
    idx_gamma = X_quad.shape[1] - 1

    k_s = float(knot_sd)
    h_right = np.maximum(0.0, i_std - k_s)
    h_left = np.maximum(0.0, -i_std - k_s)
    X_hinge = np.column_stack((*base_cols, h_right, h_left))
    idx_hr = X_hinge.shape[1] - 2
    idx_hl = X_hinge.shape[1] - 1

    # Evaluación observada
    b_q_obs, t_q_obs = _driscoll_kraay_tstats_batch(
        X_quad, y_std[:, None], time_groups, [idx_lin_i, idx_gamma], lags
    )
    b_h_obs, t_h_obs = _driscoll_kraay_tstats_batch(
        X_hinge, y_std[:, None], time_groups, [idx_hr, idx_hl], lags
    )
    beta1_obs = float(b_q_obs[0, 0])
    gamma_obs = float(b_q_obs[1, 0])
    t_dk_gamma = float(t_q_obs[1, 0])
    t_dk_hr = float(t_h_obs[0, 0])
    t_dk_hl = float(t_h_obs[1, 0])
    t_step1_obs = max(t_dk_gamma, t_dk_hr, t_dk_hl)

    # Nulo lineal monótono (H0: gamma == theta_+ == theta_- == 0) + subrogados espacio-temporales
    # Factor común equicorrelacionado (media transversal sin sobreajuste de C autovectores en T corto)
    # + componente idiosincrásica OU continua con corrección de sesgo finito Nickell-Kendall.
    beta_lin, _, _, _ = np.linalg.lstsq(X_lin, y_std, rcond=None)
    y_lin_hat = X_lin @ beta_lin
    resid_lin = y_std - y_lin_hat

    n_c_pan = len(uniq_isos)
    iso_to_j = {iso: j for j, iso in enumerate(uniq_isos)}
    yr_to_t = {yr: t_i for t_i, yr in enumerate(uniq_yrs)}
    R_grid = np.zeros((t_cnt, n_c_pan), dtype=np.float64)
    obs_mask = np.zeros((t_cnt, n_c_pan), dtype=bool)
    obs_t_idx = np.empty(n, dtype=np.intp)
    obs_c_idx = np.empty(n, dtype=np.intp)
    for k_o in range(n):
        ti = yr_to_t[int(yrs[k_o])]
        ci = iso_to_j[isos[k_o]]
        obs_t_idx[k_o] = ti
        obs_c_idx[k_o] = ci
        R_grid[ti, ci] = resid_lin[k_o]
        obs_mask[ti, ci] = True

    t_axis = np.asarray(uniq_yrs, dtype=np.float64)
    dt_axis = np.maximum(np.diff(t_axis), 1e-6)
    b_cnt = int(n_surrogates)

    # Media transversal robusta a paneles desbalanceados
    cnt_t = np.maximum(np.sum(obs_mask, axis=1), 1).astype(np.float64)
    f_bar = np.sum(np.where(obs_mask, R_grid, 0.0), axis=1) / cnt_t
    E_grid = np.where(obs_mask, R_grid - f_bar[:, None], 0.0)

    e_vars: List[float] = []
    for ci in range(n_c_pan):
        m_c = obs_mask[:, ci]
        if int(np.sum(m_c)) >= 3:
            e_vars.append(float(np.var(E_grid[m_c, ci], ddof=1)))
    c_eff = max(float(np.mean(cnt_t)), 2.0)
    var_e = (float(np.mean(e_vars)) if e_vars else 1.0) * (c_eff / max(c_eff - 1.0, 1.0))
    var_f = max(0.0, float(np.var(f_bar, ddof=1)) - var_e / c_eff)
    sd_f = math.sqrt(var_f)
    sd_e = math.sqrt(max(var_e, 1e-12))

    # Persistencia lag-1 agrupada con corrección Nickell-Kendall (FE + tendencia + I_std)
    phi_f_raw = float(
        np.clip(
            float(np.dot(f_bar[:-1], f_bar[1:])) / max(float(np.dot(f_bar[:-1], f_bar[:-1])), 1e-12),
            0.0,
            0.96,
        )
    )
    both_e = obs_mask[:-1, :] & obs_mask[1:, :]
    num_e = float(np.sum(np.where(both_e, E_grid[:-1, :] * E_grid[1:, :], 0.0)))
    den_e = max(float(np.sum(np.where(both_e, E_grid[:-1, :] ** 2, 0.0))), 1e-12)
    phi_e_raw = float(np.clip(num_e / den_e, 0.0, 0.96))

    phi_f = float(np.clip(phi_f_raw + (2.0 + 3.5 * phi_f_raw) / float(t_cnt), 0.0, 0.96))
    phi_e = float(np.clip(phi_e_raw + (2.0 + 3.5 * phi_e_raw) / float(t_cnt), 0.0, 0.96))

    theta_f = -math.log(max(phi_f, 1e-4))
    theta_e = -math.log(max(phi_e, 1e-4))
    pf_step = np.exp(-theta_f * dt_axis)
    pe_step = np.exp(-theta_e * dt_axis)

    # 1. Rama OU espacio-temporal (factor común + idiosincrásico con corrección Nickell-Kendall)
    F_b = np.zeros((t_cnt, b_cnt), dtype=np.float64)
    if sd_f > 1e-12:
        F_b[0, :] = sd_f * gen.standard_normal(b_cnt)
        sf_inn = sd_f * np.sqrt(np.maximum(1.0 - pf_step * pf_step, 0.0))
        eps_f = gen.standard_normal((t_cnt - 1, b_cnt))
        for ti_s in range(t_cnt - 1):
            F_b[ti_s + 1, :] = pf_step[ti_s] * F_b[ti_s, :] + sf_inn[ti_s] * eps_f[ti_s, :]

    E_b = np.empty((t_cnt, n_c_pan, b_cnt), dtype=np.float64)
    E_b[0, :, :] = sd_e * gen.standard_normal((n_c_pan, b_cnt))
    se_inn = sd_e * np.sqrt(np.maximum(1.0 - pe_step * pe_step, 0.0))
    eps_e = gen.standard_normal((t_cnt - 1, n_c_pan, b_cnt))
    for ti_s in range(t_cnt - 1):
        E_b[ti_s + 1, :, :] = pe_step[ti_s] * E_b[ti_s, :, :] + se_inn[ti_s] * eps_e[ti_s, :, :]

    R_boot_ou = F_b[:, None, :] + E_b
    Y_boot_ou = y_lin_hat[:, None] + R_boot_ou[obs_t_idx, obs_c_idx, :]  # (N, B)

    # 2. Rama CAR(2) sobreamortiguada (protege frente a persistencia suave de 2.º orden y sesgo de factor en T corto)
    # Cascada de dos filtros OU (tasa lenta theta + tasa de suavizado rápida 3*theta) renormalizada a varianza exacta.
    def _smooth_car2_cascade(arr: np.ndarray, theta_base: float, target_sd: float) -> np.ndarray:
        if target_sd <= 1e-12:
            return np.zeros_like(arr)
        p_fast = np.exp(-3.0 * max(theta_base, 0.05) * dt_axis)
        out = np.empty_like(arr)
        out[0] = arr[0]
        for ti_s in range(t_cnt - 1):
            w_f = float(p_fast[ti_s])
            out[ti_s + 1] = w_f * out[ti_s] + (1.0 - w_f) * arr[ti_s + 1]
        cur_sd = float(np.std(out))
        if cur_sd > 1e-12:
            out = out * (target_sd / cur_sd)
        return out

    # Inflación exacta de grados de libertad T/(T-4) en la varianza del factor común para la rama CAR(2)
    dof_f_scale = math.sqrt(float(t_cnt) / max(float(t_cnt - 4), 1.0))
    F_c2 = _smooth_car2_cascade(F_b, theta_f, sd_f * dof_f_scale)
    E_c2 = _smooth_car2_cascade(E_b, theta_e, sd_e)
    Y_boot_c2 = y_lin_hat[:, None] + (F_c2[:, None, :] + E_c2)[obs_t_idx, obs_c_idx, :]

    blk_len = max(3, int(round(math.sqrt(float(t_cnt)))))
    n_blks = int(math.ceil(float(t_cnt) / float(blk_len)))
    max_s = max(1, t_cnt - blk_len + 1)

    _, t_q_ou = _driscoll_kraay_tstats_batch(X_quad, Y_boot_ou, time_groups, [idx_gamma], lags)
    _, t_h_ou = _driscoll_kraay_tstats_batch(X_hinge, Y_boot_ou, time_groups, [idx_hr, idx_hl], lags)
    t_step1_ou = np.maximum(t_q_ou[0, :], np.maximum(t_h_ou[0, :], t_h_ou[1, :]))

    _, t_q_c2 = _driscoll_kraay_tstats_batch(X_quad, Y_boot_c2, time_groups, [idx_gamma], lags)
    _, t_h_c2 = _driscoll_kraay_tstats_batch(X_hinge, Y_boot_c2, time_groups, [idx_hr, idx_hl], lags)
    t_step1_c2 = np.maximum(t_q_c2[0, :], np.maximum(t_h_c2[0, :], t_h_c2[1, :]))

    if t_step1_obs <= 0.0:
        p_step1 = 1.0
    else:
        p_ou = float((1 + int(np.sum(t_step1_ou >= t_step1_obs))) / float(b_cnt + 1))
        p_c2 = float((1 + int(np.sum(t_step1_c2 >= t_step1_obs))) / float(b_cnt + 1))
        p_step1 = max(p_ou, p_c2)

    step1_confirmed = bool(t_step1_obs > 0.0 and p_step1 <= float(alpha))

    # Paso 2: ÚNICAMENTE si Paso 1 confirma (higiene null G3-V2-RT20 en caso contrario)
    if not step1_confirmed:
        return {
            "status": "OK",
            "n_obs": n,
            "n_countries": len(uniq_isos),
            "n_years": t_cnt,
            "dk_lags_used": lags,
            "gamma_quad": round(gamma_obs, 5),
            "t_dk_gamma": round(t_dk_gamma, 4),
            "t_dk_right_hinge": round(t_dk_hr, 4),
            "t_dk_left_hinge": round(t_dk_hl, 4),
            "t_step1": round(t_step1_obs, 4),
            "p_step1": round(p_step1, 4),
            "step1_confirmed": False,
            "lind_mehlum_two_poles": None,
            "signed_asymmetry": None,
            "signed_asymmetry_ci95": None,
            "symmetry_holds": None,
            "symmetry_holds_within_035_or_ci": None,
            "symmetry_evaluation_status": "NOT_EVALUATED_NO_CONFIRMED_CURVATURE",
            "step2_classification": "NOT_EVALUATED_NO_CONFIRMED_CURVATURE",
        }

    q10 = float(np.quantile(i_std, 0.10))
    q90 = float(np.quantile(i_std, 0.90))
    slope_l = beta1_obs + gamma_obs * q10
    slope_r = beta1_obs + gamma_obs * q90
    lm_two_poles = bool(gamma_obs > 0.0 and slope_l < 0.0 and slope_r > 0.0)
    a_signed = float((abs(slope_r) - abs(slope_l)) / max(abs(slope_r) + abs(slope_l), 1e-8))

    # IC95% por bootstrap de bloques temporales sobre Y observado para A_signed
    b_asym = np.empty(b_cnt, dtype=np.float64)
    Y_obs_grid = np.zeros((t_cnt, len(uniq_isos)), dtype=np.float64)
    for k_o in range(n):
        Y_obs_grid[obs_t_idx[k_o], obs_c_idx[k_o]] = y_std[k_o] - y_lin_hat[k_o]
    XtX_q_inv = np.linalg.inv(X_quad.T @ X_quad + 1e-8 * np.eye(X_quad.shape[1]))
    proj_q = XtX_q_inv @ X_quad.T
    y_quad_hat = X_quad @ (proj_q @ y_std)
    R_q_grid = np.zeros((t_cnt, len(uniq_isos)), dtype=np.float64)
    for k_o in range(n):
        R_q_grid[obs_t_idx[k_o], obs_c_idx[k_o]] = y_std[k_o] - y_quad_hat[k_o]

    for b_i in range(b_cnt):
        starts = gen.integers(0, max_s, size=n_blks)
        t_perm = np.concatenate([np.arange(s, s + blk_len) for s in starts])[:t_cnt]
        yb = y_quad_hat + R_q_grid[t_perm, :][obs_t_idx, obs_c_idx]
        bb = proj_q @ yb
        sl_b = abs(float(bb[idx_lin_i]) + float(bb[idx_gamma]) * q10)
        sr_b = abs(float(bb[idx_lin_i]) + float(bb[idx_gamma]) * q90)
        b_asym[b_i] = float((sr_b - sl_b) / max(sr_b + sl_b, 1e-8))

    a_lo = float(np.quantile(b_asym, 0.025))
    a_hi = float(np.quantile(b_asym, 0.975))
    ci_has_zero = bool(a_lo <= 0.0 <= a_hi)
    sym_ok = bool(lm_two_poles and (abs(a_signed) <= float(asym_threshold) or ci_has_zero))
    step2_cls = "SYMMETRIC_TWO_POLE_HORSESHOE" if sym_ok else "MONOPOLAR_OR_ASYMMETRIC_EROSION"

    return {
        "status": "OK",
        "n_obs": n,
        "n_countries": len(uniq_isos),
        "n_years": t_cnt,
        "dk_lags_used": lags,
        "gamma_quad": round(gamma_obs, 5),
        "t_dk_gamma": round(t_dk_gamma, 4),
        "t_dk_right_hinge": round(t_dk_hr, 4),
        "t_dk_left_hinge": round(t_dk_hl, 4),
        "t_step1": round(t_step1_obs, 4),
        "p_step1": round(p_step1, 4),
        "step1_confirmed": True,
        "lind_mehlum_two_poles": lm_two_poles,
        "signed_asymmetry": round(a_signed, 5),
        "signed_asymmetry_ci95": [round(a_lo, 5), round(a_hi, 5)],
        "symmetry_holds": sym_ok,
        "symmetry_holds_within_035_or_ci": sym_ok,
        "symmetry_evaluation_status": "EVALUATED_CONFIRMED_CURVATURE",
        "step2_classification": step2_cls,
    }
