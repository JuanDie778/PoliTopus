"""Sincronización transnacional `Q2` `v2.0` con Triple Escudo anti-`N7_WDI_MACRO_RETROSPECTIVE`.

Preserva intacto `politopus/sync.py` (`Stage 1`) e implementa el triple escudo exigido en
`gate3_contracts_v2_0.json` (`Q2_GLOBAL`) y `R-G2-V2-7`:
  - **Capa 1 (Máscara de crisis + buffer `+2` años):** excluye años con `(exog_shock_flag & 1) == 1`
    más los 2 años posteriores al shock (`t, t+1, t+2`).
  - **Capa 2 (Residualización OLS WDI país por país):** proyecta ortogonalmente cada serie sobre
    `wdi_cpi_asinh = asinh(cpi / 10.0)` (robusta a hiperinflaciones), `wdi_gdp_growth_pct`,
    `wdi_unemp_ilo_pct` (estrictamente `1991+`, jamás concatenada con `wdi_unemp_nat_pct` — verifica
    y lanza `UnempRegimeConcatenationError` si aparecen valores ILO `< 1991`), `global_mean_cpi_asinh`
    y `global_mean_gdp_growth_pct` ANTES de extraer fases geométricas / WWZ.
  - **Capa 3 (Subrogados independientes + `LOCO` + contraste anti-incumbente):** evalúa
    `evaluate_kuramoto_synchronization`, `max_c p_LOCO`, salto digital `delta_R_wdi (1996+ vs <=1995)`
    y contraste frente a castigo simétrico anti-incumbente.

100 % NumPy/stdlib puro (cero `pandas`, cero `pyarrow`, cero `etl`).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from politopus.smoothing import precompute_spline_basis, smooth_batch_with_basis
from politopus.surrogates import check_grid_cv, iaaft_batch, ols_detrend_batch, overdamped_car2_batch


class UnempRegimeConcatenationError(ValueError):
    """Bloqueo contra concatenación ilegal de `wdi_unemp_nat_pct` (<1991) dentro de `wdi_unemp_ilo_pct`."""


def _extract_geom_phase_and_surrogates_fast(
    t_years: np.ndarray,
    X: np.ndarray,
    pair_mode: str,
    n_surrogates: int,
    rng: np.random.Generator,
    *,
    spline_n_grid: int = 25,
    spline_log10_min: float = -5.5,
    spline_log10_max: float = -0.5,
) -> Dict[str, Any]:
    """Extracción idéntica a `politopus/sync.py` de fase geométrica + subrogados IAAFT/CAR(2) sin WWZ redundante."""
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    X_det = ols_detrend_batch(t, X)
    use_iaaft = check_grid_cv(t) < 0.05
    b_cnt = int(n_surrogates)

    b0 = precompute_spline_basis(
        t, n_grid=spline_n_grid, log10_min=spline_log10_min, log10_max=spline_log10_max
    )
    x0_s, dx0_s, _, lam0, _ = smooth_batch_with_basis(b0, X_det[:, 0])
    lam0_val = float(lam0[0])

    if str(pair_mode) == "conjugate_2d":
        b1 = precompute_spline_basis(
            t, n_grid=spline_n_grid, log10_min=spline_log10_min, log10_max=spline_log10_max
        )
        x1_s, _, _, lam1, _ = smooth_batch_with_basis(b1, X_det[:, 1])
        lam1_val = float(lam1[0])
        sx = max(float(np.std(x0_s)), 1e-12)
        sy = max(float(np.std(x1_s)), 1e-12)
        theta_obs = np.arctan2((x1_s - float(np.mean(x1_s))) / sy, (x0_s - float(np.mean(x0_s))) / sx)
        if use_iaaft:
            s0_raw = iaaft_batch(t, X_det[:, 0], b_cnt, rng)
            s1_raw = iaaft_batch(t, X_det[:, 1], b_cnt, rng)
        else:
            s0_raw, _ = overdamped_car2_batch(t, X_det[:, 0], b_cnt, rng)
            s1_raw, _ = overdamped_car2_batch(t, X_det[:, 1], b_cnt, rng)
        s0_sm, _, _, _, _ = smooth_batch_with_basis(b0, ols_detrend_batch(t, s0_raw), fixed_lambda=lam0_val)
        s1_sm, _, _, _, _ = smooth_batch_with_basis(b1, ols_detrend_batch(t, s1_raw), fixed_lambda=lam1_val)
        sx_b = np.maximum(np.std(s0_sm, axis=0, keepdims=True), 1e-12)
        sy_b = np.maximum(np.std(s1_sm, axis=0, keepdims=True), 1e-12)
        theta_surr = np.arctan2(
            (s1_sm - np.mean(s1_sm, axis=0, keepdims=True)) / sy_b,
            (s0_sm - np.mean(s0_sm, axis=0, keepdims=True)) / sx_b,
        )
    else:
        si = max(float(np.std(x0_s)), 1e-12)
        sv = max(float(np.std(dx0_s)), 1e-12)
        theta_obs = np.arctan2(-dx0_s / sv, (x0_s - float(np.mean(x0_s))) / si)
        if use_iaaft:
            s0_raw = iaaft_batch(t, X_det[:, 0], b_cnt, rng)
        else:
            s0_raw, _ = overdamped_car2_batch(t, X_det[:, 0], b_cnt, rng)
        s0_sm, ds0_sm, _, _, _ = smooth_batch_with_basis(
            b0, ols_detrend_batch(t, s0_raw), fixed_lambda=lam0_val
        )
        si_b = np.maximum(np.std(s0_sm, axis=0, keepdims=True), 1e-12)
        sv_b = np.maximum(np.std(ds0_sm, axis=0, keepdims=True), 1e-12)
        theta_surr = np.arctan2(-ds0_sm / sv_b, (s0_sm - np.mean(s0_sm, axis=0, keepdims=True)) / si_b)

    return {
        "theta_obs": np.ascontiguousarray(theta_obs, dtype=np.float64),
        "theta_surr": np.ascontiguousarray(theta_surr, dtype=np.float64),
        "null_method": "iaaft_independent" if use_iaaft else "overdamped_car2_independent",
    }


def _apply_shock_buffer(year_ref: np.ndarray, shock_bit0: np.ndarray, buffer_years: int = 2) -> np.ndarray:
    """Devuelve máscara booleana de años con shock global o dentro de `+buffer_years` posteriores."""
    shocked_yrs = {int(year_ref[i]) for i in range(year_ref.size) if bool(shock_bit0[i])}
    if not shocked_yrs or int(buffer_years) <= 0:
        return np.asarray(shock_bit0, dtype=bool)
    expanded = set(shocked_yrs)
    for y in shocked_yrs:
        for b in range(1, int(buffer_years) + 1):
            expanded.add(y + b)
    return np.asarray([int(y) in expanded for y in year_ref], dtype=bool)


def _residualize_country_on_wdi(
    year_ref: np.ndarray,
    X: np.ndarray,
    pair_mode: str,
    country_wdi: Mapping[int, Mapping[str, float]],
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Residualiza por país mediante OLS sobre las covariables WDI disponibles sin interpolar:
      - `wdi_cpi_asinh`, `wdi_gdp_growth_pct`, `global_mean_cpi_asinh`, `global_mean_gdp_growth_pct`
      - `wdi_unemp_ilo_pct` únicamente cuando existen observaciones finitas `>= 1991` (y >= 50% de la serie).
    Lanza `UnempRegimeConcatenationError` si `wdi_unemp_ilo_pct` contiene valores finitos en `year_ref < 1991`.
    """
    n = year_ref.size
    for yr_k, row_d in country_wdi.items():
        if int(yr_k) < 1991:
            u_ilo = row_d.get("wdi_unemp_ilo_pct", math.nan)
            if u_ilo is not None and math.isfinite(float(u_ilo)):
                raise UnempRegimeConcatenationError(
                    f"Violación de higiene de desempleo WDI: wdi_unemp_ilo_pct finito en year_ref={yr_k} < 1991."
                )

    base_covs = (
        "wdi_cpi_asinh",
        "wdi_gdp_growth_pct",
        "global_mean_cpi_asinh",
        "global_mean_gdp_growth_pct",
    )
    cols: List[np.ndarray] = [np.ones(n, dtype=np.float64)]
    used_names: List[str] = []

    for cname in base_covs:
        vals = np.array(
            [
                float(country_wdi.get(int(y), {}).get(cname, math.nan))
                if country_wdi.get(int(y), {}).get(cname) is not None
                else math.nan
                for y in year_ref
            ],
            dtype=np.float64,
        )
        fin = np.isfinite(vals)
        if int(np.sum(fin)) >= max(6, int(0.5 * n)):
            mu = float(np.mean(vals[fin]))
            filled = np.where(fin, vals, mu)
            sd = float(np.std(filled))
            if sd > 1e-10:
                cols.append((filled - mu) / sd)
                used_names.append(cname)

    # Desempleo OIT 1991+ (jamás mezclado con serie nacional pre-1991)
    u_vals = np.array(
        [
            float(country_wdi.get(int(y), {}).get("wdi_unemp_ilo_pct", math.nan))
            if int(y) >= 1991 and country_wdi.get(int(y), {}).get("wdi_unemp_ilo_pct") is not None
            else math.nan
            for y in year_ref
        ],
        dtype=np.float64,
    )
    u_fin = np.isfinite(u_vals)
    if int(np.sum(u_fin)) >= max(6, int(0.45 * n)):
        mu_u = float(np.mean(u_vals[u_fin]))
        filled_u = np.where(u_fin, u_vals, mu_u)
        sd_u = float(np.std(filled_u))
        if sd_u > 1e-10:
            cols.append((filled_u - mu_u) / sd_u)
            used_names.append("wdi_unemp_ilo_pct")

    if len(cols) <= 1:
        return np.ascontiguousarray(X, dtype=np.float64), {"covariates_used": [], "r2_ch0": 0.0}

    Z = np.column_stack(cols)
    X_res = np.array(X, dtype=np.float64, copy=True)
    # Residualizar canal 0 (y canal 1 si es par conjugado)
    ch_to_res = [0, 1] if str(pair_mode) == "conjugate_2d" else [0]
    r2_ch0 = 0.0
    for j in ch_to_res:
        y_col = X_res[:, j]
        beta, _, _, _ = np.linalg.lstsq(Z, y_col, rcond=None)
        fit = Z @ beta
        res = y_col - fit
        if j == 0:
            tot = float(np.sum((y_col - float(np.mean(y_col))) ** 2))
            sse = float(np.sum(res * res))
            r2_ch0 = float(np.clip(1.0 - sse / max(tot, 1e-12), 0.0, 1.0))
        X_res[:, j] = res

    return np.ascontiguousarray(X_res, dtype=np.float64), {
        "covariates_used": used_names,
        "r2_ch0": round(r2_ch0, 4),
    }


def evaluate_kuramoto_wdi_triple_shield_v2(
    entries: Sequence[Mapping[str, Any]],
    wdi_controls_by_country: Mapping[str, Mapping[int, Mapping[str, float]]],
    *,
    shock_buffer_years: int = 2,
    n_surrogates: int = 199,
    min_countries: int = 3,
    alpha: float = 0.05,
    digital_split_year: int = 1996,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Evalúa el Triple Escudo `Q2` `v2.0` frente a `N7_WDI_MACRO_RETROSPECTIVE`:
      1. Calcula sincronización cruda (`R_raw`, `p_raw`).
      2. Residualiza cada país contra WDI (`wdi_cpi_asinh`, `PIB`, `OIT 1991+`, factores globales).
      3. Aplica máscara de shocks globales + buffer `+shock_buffer_years` (`+2` años).
      4. Evalúa `R_wdi_masked`, `p_wdi_masked`, `max_c p_LOCO_c` y salto digital `delta_R_wdi`.
    """
    gen = np.random.default_rng(20261120) if rng is None else rng
    m_cnt = len(entries)
    if m_cnt < int(min_countries):
        return {
            "status": "INSUFFICIENT_COUNTRIES",
            "m_countries": m_cnt,
            "sync_raw_detected": False,
            "sync_wdi_masked_detected": False,
            "sync_triple_shield_confirmed": False,
        }

    # 1. Diagnóstico crudo (sin escudo WDI) para detectar colapso al residualizar
    year_sets = [set(int(y) for y in e["year_ref"]) for e in entries]
    common_years = sorted(set.intersection(*year_sets))
    if len(common_years) < 10:
        return {
            "status": "INSUFFICIENT_COMMON_YEARS",
            "m_countries": m_cnt,
            "n_common_years": len(common_years),
            "sync_raw_detected": False,
            "sync_wdi_masked_detected": False,
            "sync_triple_shield_confirmed": False,
        }

    n_common = len(common_years)
    common_arr = np.asarray(common_years, dtype=np.int32)
    b_cnt = int(n_surrogates)

    thetas_raw_obs = np.empty((m_cnt, n_common), dtype=np.float64)
    thetas_raw_surr = np.empty((m_cnt, n_common, b_cnt), dtype=np.float64)
    thetas_obs = np.empty((m_cnt, n_common), dtype=np.float64)
    thetas_surr = np.empty((m_cnt, n_common, b_cnt), dtype=np.float64)
    global_shock_raw = np.zeros(n_common, dtype=bool)
    country_ids: List[str] = []
    wdi_r2_by_country: Dict[str, float] = {}

    for c_idx, item in enumerate(entries):
        iso = str(item.get("country_iso3", f"C{c_idx}"))
        country_ids.append(iso)
        t_c = np.ascontiguousarray(item["t_years"], dtype=np.float64)
        yr_c = np.asarray(item["year_ref"], dtype=np.int32)
        X_c = np.ascontiguousarray(item["X"], dtype=np.float64)
        pm_c = str(item.get("pair_mode", "ideology_polarization"))

        yr_to_idx = {int(yr): idx for idx, yr in enumerate(yr_c)}
        sel_idx = np.asarray([yr_to_idx[y] for y in common_years], dtype=np.int64)

        ph_raw = _extract_geom_phase_and_surrogates_fast(t_c, X_c, pm_c, b_cnt, gen)
        thetas_raw_obs[c_idx, :] = ph_raw["theta_obs"][sel_idx]
        thetas_raw_surr[c_idx, :, :] = ph_raw["theta_surr"][sel_idx, :]

        # Capa 2: residualización OLS WDI antes de extraer fases
        X_wdi, r_info = _residualize_country_on_wdi(
            yr_c, X_c, pm_c, wdi_controls_by_country.get(iso, {})
        )
        wdi_r2_by_country[iso] = float(r_info["r2_ch0"])

        ph = _extract_geom_phase_and_surrogates_fast(t_c, X_wdi, pm_c, b_cnt, gen)
        thetas_obs[c_idx, :] = ph["theta_obs"][sel_idx]
        thetas_surr[c_idx, :, :] = ph["theta_surr"][sel_idx, :]

        sh = item.get("exog_shock_flag")
        if sh is not None:
            sh_arr = np.asarray(sh, dtype=np.uint8)[sel_idx]
            global_shock_raw |= (sh_arr & 1) > 0

    r_raw_obs = float(np.mean(np.abs(np.mean(np.exp(1j * thetas_raw_obs), axis=0))))
    r_raw_surr = np.mean(np.abs(np.mean(np.exp(1j * thetas_raw_surr), axis=0)), axis=0)
    p_raw = float((1 + int(np.sum(r_raw_surr >= r_raw_obs))) / float(b_cnt + 1))
    raw_res = {
        "r_mean_geometric": round(r_raw_obs, 4),
        "p_value": round(p_raw, 4),
        "sync_excess_detected": bool(p_raw <= float(alpha)),
    }

    # Capa 1: máscara de crisis + buffer de +2 años
    shock_buffered = _apply_shock_buffer(common_arr, global_shock_raw, buffer_years=int(shock_buffer_years))
    unmasked = ~shock_buffered
    if int(np.sum(unmasked)) < 6:
        unmasked = np.ones(n_common, dtype=bool)

    z_obs = np.exp(1j * thetas_obs)  # (M, T)
    z_surr = np.exp(1j * thetas_surr)  # (M, T, B)

    r_t_obs = np.abs(np.mean(z_obs, axis=0))
    r_t_surr = np.abs(np.mean(z_surr, axis=0))

    r_wdi_all = float(np.mean(r_t_obs))
    r_wdi_all_surr = np.mean(r_t_surr, axis=0)
    p_wdi_all = float((1 + int(np.sum(r_wdi_all_surr >= r_wdi_all))) / float(b_cnt + 1))

    r_wdi_masked = float(np.mean(r_t_obs[unmasked]))
    r_wdi_masked_surr = np.mean(r_t_surr[unmasked, :], axis=0)
    p_wdi_masked = float((1 + int(np.sum(r_wdi_masked_surr >= r_wdi_masked))) / float(b_cnt + 1))

    # Capa 3a: LOCO p-valores (max_c p_LOCO_c <= alpha)
    loco_p_by_country: Dict[str, float] = {}
    if m_cnt >= 4:
        for c_idx, iso in enumerate(country_ids):
            keep = [k for k in range(m_cnt) if k != c_idx]
            r_l_obs = float(np.mean(np.abs(np.mean(z_obs[keep, :][:, unmasked], axis=0))))
            r_l_surr = np.mean(np.abs(np.mean(z_surr[keep, :, :][:, unmasked, :], axis=0)), axis=0)
            p_l = float((1 + int(np.sum(r_l_surr >= r_l_obs))) / float(b_cnt + 1))
            loco_p_by_country[iso] = round(p_l, 4)
        max_loco_p = float(max(loco_p_by_country.values()))
    else:
        max_loco_p = p_wdi_masked

    # Capa 3b: contraste de salto digital (post-1996 minus pre-1995) sobre años no enmascarados
    pre_m = unmasked & (common_arr < int(digital_split_year))
    post_m = unmasked & (common_arr >= int(digital_split_year))
    delta_r_wdi: Optional[float] = None
    p_delta_r_wdi: Optional[float] = None
    if int(np.sum(pre_m)) >= 6 and int(np.sum(post_m)) >= 6:
        delta_obs = float(np.mean(r_t_obs[post_m]) - np.mean(r_t_obs[pre_m]))
        delta_surr = np.mean(r_t_surr[post_m, :], axis=0) - np.mean(r_t_surr[pre_m, :], axis=0)
        delta_r_wdi = round(delta_obs, 4)
        p_delta_r_wdi = round(float((1 + int(np.sum(delta_surr >= delta_obs))) / float(b_cnt + 1)), 4)

    # Capa 3c: rival anti-incumbente (correlación media de la aprobación incumbente residualizada vs direccional)
    anti_inc_mean_corr: Optional[float] = None
    inc_rows = [e for e in entries if e.get("incumbent_net_eval") is not None]
    if len(inc_rows) >= 3:
        mat_inc = []
        for e in inc_rows:
            yr_to_i = {int(y): i for i, y in enumerate(e["year_ref"])}
            sel = np.asarray([yr_to_i[y] for y in common_years], dtype=np.int64)
            v = np.asarray(e["incumbent_net_eval"], dtype=np.float64)[sel][unmasked]
            sd = float(np.std(v))
            if sd > 1e-8:
                mat_inc.append((v - float(np.mean(v))) / sd)
        if len(mat_inc) >= 3:
            M_i = np.vstack(mat_inc)
            C_i = np.corrcoef(M_i)
            tri = C_i[np.triu_indices(C_i.shape[0], k=1)]
            anti_inc_mean_corr = round(float(np.mean(tri)), 4)

    sync_wdi_masked = bool(p_wdi_masked <= float(alpha))
    triple_confirmed = bool(sync_wdi_masked and (max_loco_p <= float(alpha)))

    return {
        "status": "OK",
        "m_countries": m_cnt,
        "n_common_years": n_common,
        "n_unmasked_years": int(np.sum(unmasked)),
        "shock_buffer_years": int(shock_buffer_years),
        "r_raw_mean": raw_res.get("r_mean_geometric"),
        "p_raw": raw_res.get("p_value"),
        "sync_raw_detected": bool(raw_res.get("sync_excess_detected", False)),
        "r_wdi_all": round(r_wdi_all, 4),
        "p_wdi_all": round(p_wdi_all, 4),
        "r_wdi_masked": round(r_wdi_masked, 4),
        "r_wdi_masked_q95_null": round(float(np.quantile(r_wdi_masked_surr, 0.95)), 4),
        "p_wdi_masked": round(p_wdi_masked, 4),
        "sync_wdi_masked_detected": sync_wdi_masked,
        "max_loco_p": round(max_loco_p, 4),
        "loco_p_per_iso": loco_p_by_country,
        "sync_triple_shield_confirmed": triple_confirmed,
        "delta_r_wdi_digital": delta_r_wdi,
        "p_delta_r_wdi_digital": p_delta_r_wdi,
        "mean_wdi_r2_ch0": round(float(np.mean(list(wdi_r2_by_country.values()))), 4),
        "anti_incumbent_mean_pairwise_corr": anti_inc_mean_corr,
    }
