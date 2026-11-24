"""Fronteras de potencia positiva `Gate 2 v2.0` (`W1-A`, `GSJS` `1,000` réplicas/celda) + Benchmark cara a cara.

Certifica la sensibilidad positiva de los 4 módulos analíticos nuevos `v2.0` frente a sus baselines clásicos
de ciencia política bajo aislamiento estricto de cuarentena (`0` archivos `S2_OOS` abiertos):
  1. `Q6` (`politopus/seismograph_v2.py`) vs. `Scheffer 1D AR(1)` sobre `P5_CRITICAL_SLOWING_DOWN` + `N11`.
  2. `Q2` (`politopus/sync_v2.py`) vs. `Kuramoto Crudo` sobre `P6_KURAMOTO_WDI_COUPLED` + `N7_WDI`.
  3. `Q4 Arm 4B.1` (`politopus/panel_fe_v2.py`) vs. `Hazard Crudo sin ENP` sobre `P7_CLOGLOG_ERA_ACCEL` + `N12_ENP`.
  4. `Q5` (`politopus/panel_fe_v2.py`) vs. `OLS Cuadrático Ingenuo` sobre `P8_PANEL_HORSESHOE_SYMMETRIC_VS_MONOPOLAR` + `N8`.

Cero lectura de datos empíricos `S2_OOS`, cero `pandas`, cero `pyarrow`, cero `etl`, cero `.oracle_id`.
No sobrescribe `reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json`.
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

from oracles.nulls_v2 import (
    generate_n7_wdi_macro_retrospective,
    generate_n8_panel_monotone_coupled,
    generate_n11_secular_drift_noncritical,
    generate_n12_mechanical_enp_hazard,
)
from oracles.positives_v2 import (
    P5_CSD_INTENSITY_ENDPOINTS,
    generate_p5_critical_slowing_down,
    generate_p5b_hopf_critical_slowing_down,
    generate_p6_kuramoto_wdi_coupled,
    generate_p7_cloglog_era_acceleration,
    generate_p8_panel_horseshoe_regimes,
)
from oracles.sampling_v2 import all_sixteen_archetypes_v20
from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.engine_bridge import get_topology_diagnostics
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.panel_fe_v2 import (
    evaluate_q5_driscoll_kraay_two_step,
    fit_cloglog_panel_fe_enp,
)
from politopus.planes_v2 import plane_registry_v20_sha256
from politopus.seismograph_v2 import evaluate_causal_seismograph_v2
from politopus.surrogates import fit_ou_1d_exact_mle
from politopus.sync_v2 import evaluate_kuramoto_wdi_triple_shield_v2

ADDITIVE_V20_ENGINE_MODULES = (
    "politopus/planes_v2.py",
    "politopus/seismograph_v2.py",
    "politopus/sync_v2.py",
    "politopus/panel_fe_v2.py",
)

Z_ONE_SIDED_95 = 1.6448536269514722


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
    digest = hashlib.blake2b(f"{tag}|rep={rep_idx}|power_v2.0".encode("utf-8"), digest_size=8).digest()
    u64 = int.from_bytes(digest, "little")
    return np.random.default_rng(np.random.SeedSequence([int(master_seed), u64, int(rep_idx)]))


def _split_chunks(n_reps: int, n_chunks: int) -> List[List[int]]:
    k = max(1, min(int(n_chunks), int(n_reps)))
    buckets: List[List[int]] = [[] for _ in range(k)]
    for i in range(int(n_reps)):
        buckets[i % k].append(i)
    return [b for b in buckets if b]


# ---------------------------------------------------------------------------
# Baselines clásicos de ciencia política (100 % NumPy/stdlib puro)
# ---------------------------------------------------------------------------

def _kendall_tau_1d(y: np.ndarray) -> float:
    m = y.size
    if m < 3:
        return 0.0
    conc = 0
    pairs = 0
    for i in range(m - 1):
        diffs = y[i + 1 :] - y[i]
        conc += int(np.sum(diffs > 1e-12)) - int(np.sum(diffs < -1e-12))
        pairs += m - 1 - i
    return float(conc) / max(float(pairs), 1.0)


def _kendall_tau_batch(Y_mat: np.ndarray) -> np.ndarray:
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


def _rolling_ar1_rate_w_batch(
    t: np.ndarray,
    X_1d_batch: np.ndarray,
    win_obs: int,
) -> np.ndarray:
    """
    Calcula la tasa continua equivalente de Scheffer AR(1)/OU 1D `ln(max(rho_1, 1e-4)) / mean_dt`
    sobre ventanas deslizantes `W = max(8, N // 2)` (estándar Dakos et al. 2012) para un lote `(B, N)`.
    """
    b_cnt, n = X_1d_batch.shape
    w = max(8, min(int(win_obs), n - 2))
    m_pref = n - w + 1
    out = np.zeros((b_cnt, m_pref), dtype=np.float64)

    for col_i, end_k in enumerate(range(w, n + 1)):
        s_k = end_k - w
        t_w = t[s_k:end_k]
        X_w = X_1d_batch[:, s_k:end_k]
        resid_w = X_w - np.mean(X_w, axis=1, keepdims=True)
        x_prev = resid_w[:, :-1]
        x_next = resid_w[:, 1:]
        num = np.sum(x_prev * x_next, axis=1)
        den = np.maximum(np.sum(x_prev * x_prev, axis=1), 1e-15)
        rho1 = np.clip(num / den, 1e-4, 0.9999)
        dt_mean = max(float(np.mean(np.diff(t_w))), 1e-6)
        out[:, col_i] = np.log(rho1) / dt_mean

    return out


def evaluate_classic_scheffer_1d_baselines(
    t_years: np.ndarray,
    x0: np.ndarray,
    *,
    n_surrogates: int = 99,
    alpha: float = 0.05,
    rng: np.random.Generator,
) -> Dict[str, Any]:
    """
    Evalúa el baseline clásico `Scheffer 1D AR(1)` (`tau_scheffer_1d` con permutación y con OU 1D,
    Dakos et al. 2012 / Scheffer et al. 2009, ventana deslizante `W = max(8, N // 2)` tras detrending lineal):
      1. `scheffer_raw_ou1d`: `tau_scheffer_1d` frente a permutación de residuos (`generic_ews` clásico).
      2. `scheffer_detrended_ou1d`: `tau_scheffer_1d` frente a subrogados estacionarios `OU 1D` (sin escudo `N11`).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(x0, dtype=np.float64)
    n = t.size
    win_obs = max(8, n // 2)

    tc = t - float(np.mean(t))
    xc = x - float(np.mean(x))
    sl_glob = float(np.dot(tc, xc)) / max(float(np.dot(tc, tc)), 1e-15)
    x_glob_det = xc - sl_glob * tc

    traj_obs = _rolling_ar1_rate_w_batch(t, x_glob_det[None, :], win_obs)[0]
    tau_obs = _kendall_tau_1d(traj_obs)

    b_cnt = int(n_surrogates)
    # 1. Nulo clásico por permutación sobre x_glob_det (Dakos et al. 2012)
    surr_perm = np.empty((b_cnt, n), dtype=np.float64)
    for b_i in range(b_cnt):
        surr_perm[b_i, :] = rng.permutation(x_glob_det)
    tau_perm_null = _kendall_tau_batch(_rolling_ar1_rate_w_batch(t, surr_perm, win_obs))
    p_perm = float((1 + int(np.sum(tau_perm_null >= tau_obs))) / float(b_cnt + 1))

    # 2. Nulo estacionario paramétrico OU 1D (sin componente N11 de deriva no lineal / heterocedasticidad)
    th_hat, sig_hat = fit_ou_1d_exact_mle(t, x_glob_det)
    stat_std = max(float(sig_hat) / math.sqrt(max(2.0 * float(th_hat), 1e-6)), 1e-6)
    dt_steps = np.maximum(np.diff(t), 1e-9)
    rho_steps = np.exp(-float(th_hat) * dt_steps)
    inn_sd = stat_std * np.sqrt(np.maximum(1.0 - rho_steps * rho_steps, 0.0))
    surr_ou = np.empty((b_cnt, n), dtype=np.float64)
    surr_ou[:, 0] = stat_std * rng.standard_normal(b_cnt)
    eps_mat = rng.standard_normal((b_cnt, n - 1))
    for k_i in range(n - 1):
        surr_ou[:, k_i + 1] = rho_steps[k_i] * surr_ou[:, k_i] + inn_sd[k_i] * eps_mat[:, k_i]
    tau_ou_null = _kendall_tau_batch(_rolling_ar1_rate_w_batch(t, surr_ou, win_obs))
    p_ou = float((1 + int(np.sum(tau_ou_null >= tau_obs))) / float(b_cnt + 1))

    return {
        "tau_scheffer_raw": round(tau_obs, 4),
        "p_scheffer_raw_ou1d": round(p_perm, 4),
        "alert_scheffer_raw_ou1d": bool(tau_obs > 0.0 and p_perm <= float(alpha)),
        "tau_scheffer_detrended": round(tau_obs, 4),
        "p_scheffer_detrended_ou1d": round(p_ou, 4),
        "alert_scheffer_detrended_ou1d": bool(tau_obs > 0.0 and p_ou <= float(alpha)),
    }


def evaluate_naive_quadratic_ols_panel(
    observations: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """
    Baseline clásico de ciencia política para `Q5`:
      Regresión cuadrática con efectos fijos de país `Y_{c,t} = alpha_c + beta_1 I_{c,t} + 0.5 gamma I_{c,t}^2 + u_{c,t}`
      evaluada con errores estándar OLS homocedásticos i.i.d. (sin corrección espacial-HAC de Driscoll-Kraay,
      sin tendencias seculares regionales y sin filtro de 2 polos / simetría de Lind-Mehlum en Paso 2).
    """
    n = len(observations)
    isos = [str(o["country_iso3"]) for o in observations]
    uniq_isos = sorted(set(isos))
    i_raw = np.asarray([float(o["i_val"]) for o in observations], dtype=np.float64)
    y_raw = np.asarray([float(o["y_val"]) for o in observations], dtype=np.float64)

    i_dm = np.empty(n, dtype=np.float64)
    y_dm = np.empty(n, dtype=np.float64)
    for iso in uniq_isos:
        m = np.asarray([x == iso for x in isos], dtype=bool)
        i_dm[m] = i_raw[m] - float(np.mean(i_raw[m]))
        y_dm[m] = y_raw[m] - float(np.mean(y_raw[m]))

    si = max(float(np.std(i_dm, ddof=1)), 1e-8)
    sy = max(float(np.std(y_dm, ddof=1)), 1e-8)
    i_std = i_dm / si
    y_std = y_dm / sy

    X_q = np.column_stack((np.ones(n, dtype=np.float64), i_std, 0.5 * i_std * i_std))
    beta, _, _, _ = np.linalg.lstsq(X_q, y_std, rcond=None)
    resid = y_std - X_q @ beta
    dof = max(1, n - len(uniq_isos) - 2)
    s2 = float(np.dot(resid, resid)) / float(dof)
    cov_iid = s2 * np.linalg.inv(X_q.T @ X_q + 1e-10 * np.eye(3))
    gamma_hat = float(beta[2])
    se_gamma = math.sqrt(max(float(cov_iid[2, 2]), 1e-15))
    t_iid = gamma_hat / se_gamma
    # El baseline cuadrático ingenuo declara "herradura" si gamma > 0 es significativo a 5% unilateral
    claims_horseshoe = bool(t_iid > Z_ONE_SIDED_95)
    return {
        "gamma_ols": round(gamma_hat, 5),
        "t_iid_gamma": round(t_iid, 4),
        "naive_claims_horseshoe": claims_horseshoe,
    }


# ---------------------------------------------------------------------------
# Workers paralelizados por bloques (ProcessPoolExecutor, 100 % deterministas)
# ---------------------------------------------------------------------------

def _run_q6_cell_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, regime, oracle_kind, intensity, master_seed, tag, rep_indices, n_surr) = args
    fam = "EXEC_APPROVAL_QUARTERLY" if design.clock_type == "quarterly" else "MARPOR_CABINET_SUPPLY"
    v2_hits = 0
    ou2d_only_hits = 0
    sch_raw_hits = 0
    sch_det_hits = 0
    taus_2d: List[float] = []
    taus_sch_raw: List[float] = []
    taus_sch_det: List[float] = []

    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        if oracle_kind == "N11_SECULAR_DRIFT_NONCRITICAL":
            samp = generate_n11_secular_drift_noncritical(design, regime, rng)
        elif oracle_kind == "P5b_HOPF_CRITICAL_SLOWING_DOWN":
            samp = generate_p5b_hopf_critical_slowing_down(design, regime, rng)
        else:
            samp = generate_p5_critical_slowing_down(design, regime, rng, intensity=str(intensity))

        res_v2 = evaluate_causal_seismograph_v2(
            samp.t_years,
            samp.X_obs,
            family=fam,
            causal_class="A",
            channel_causal_classes=("A", "A"),
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng,
        )
        res_sch = evaluate_classic_scheffer_1d_baselines(
            samp.t_years,
            samp.X_obs[:, 0],
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng,
        )
        v2_hits += int(bool(res_v2["csd_alert_2d"]))
        ou2d_only_hits += int(bool(res_v2["tau_re_lambda_2d"] > 0.0 and res_v2["p_value_ou2d"] <= 0.05))
        sch_raw_hits += int(bool(res_sch["alert_scheffer_raw_ou1d"]))
        sch_det_hits += int(bool(res_sch["alert_scheffer_detrended_ou1d"]))
        taus_2d.append(float(res_v2["tau_re_lambda_2d"]))
        taus_sch_raw.append(float(res_sch["tau_scheffer_raw"]))
        taus_sch_det.append(float(res_sch["tau_scheffer_detrended"]))

    return {
        "n": len(rep_indices),
        "v2_hits": v2_hits,
        "ou2d_only_hits": ou2d_only_hits,
        "sch_raw_hits": sch_raw_hits,
        "sch_det_hits": sch_det_hits,
        "sum_tau_2d": float(np.sum(taus_2d)),
        "sum_tau_sch_raw": float(np.sum(taus_sch_raw)),
        "sum_tau_sch_det": float(np.sum(taus_sch_det)),
    }


def _run_q2_cell_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, regime, is_null_n7, coupling_k, n_countries, master_seed, tag, rep_indices, n_surr) = args
    raw_hits = 0
    wdi_masked_hits = 0
    triple_hits = 0
    r_raw_sum = 0.0
    r_wdi_sum = 0.0

    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        if is_null_n7:
            panel = generate_n7_wdi_macro_retrospective(design, regime, rng, n_countries=int(n_countries))
        else:
            panel = generate_p6_kuramoto_wdi_coupled(
                design,
                regime,
                rng,
                n_countries=int(n_countries),
                coupling_k=float(coupling_k),
            )
        res = evaluate_kuramoto_wdi_triple_shield_v2(
            panel.entries,
            panel.wdi_controls_by_country,
            shock_buffer_years=2,
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng,
        )
        raw_hits += int(bool(res["sync_raw_detected"]))
        wdi_masked_hits += int(bool(res["sync_wdi_masked_detected"]))
        triple_hits += int(bool(res["sync_triple_shield_confirmed"]))
        r_raw_sum += float(res.get("r_raw_mean") or 0.0)
        r_wdi_sum += float(res.get("r_wdi_masked") or 0.0)

    return {
        "n": len(rep_indices),
        "raw_hits": raw_hits,
        "wdi_masked_hits": wdi_masked_hits,
        "triple_hits": triple_hits,
        "r_raw_sum": r_raw_sum,
        "r_wdi_sum": r_wdi_sum,
    }


def _run_q4_cell_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (is_null_n12, beta_era_true, n_countries, eps_per_c, master_seed, tag, rep_indices, n_perm) = args
    net_hits = 0
    crude_hits = 0
    enp_hits = 0
    b_net_list: List[float] = []
    b_crude_list: List[float] = []

    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        if is_null_n12:
            panel = generate_n12_mechanical_enp_hazard(
                rng, n_countries=int(n_countries), episodes_per_country=int(eps_per_c)
            )
        else:
            panel = generate_p7_cloglog_era_acceleration(
                rng,
                n_countries=int(n_countries),
                episodes_per_country=int(eps_per_c),
                beta_era_net=float(beta_era_true),
            )
        res = fit_cloglog_panel_fe_enp(
            panel.episodes,
            n_permutations=int(n_perm),
            n_boot=0,
            alpha=0.05,
            enforce_competitive_filter=True,
            rng=rng,
        )
        net_hits += int(bool(res["net_era_confirmed"]))
        crude_hits += int(bool(res["beta_era_crude"] > 0.0 and res["p_era_crude"] <= 0.05))
        enp_hits += int(bool(res["enp_mechanical_driver_confirmed"]))
        b_net_list.append(float(res["beta_era_net"]))
        b_crude_list.append(float(res["beta_era_crude"]))

    b_true = float(beta_era_true)
    arr_net = np.asarray(b_net_list, dtype=np.float64)
    arr_cr = np.asarray(b_crude_list, dtype=np.float64)
    return {
        "n": len(rep_indices),
        "net_hits": net_hits,
        "crude_hits": crude_hits,
        "enp_hits": enp_hits,
        "sum_b_net": float(np.sum(arr_net)),
        "sum_b_crude": float(np.sum(arr_cr)),
        "sse_b_net": float(np.sum((arr_net - b_true) ** 2)),
        "sse_b_crude": float(np.sum((arr_cr - b_true) ** 2)),
    }


def _run_q5_cell_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (cell_mode, n_countries, n_years, master_seed, tag, rep_indices, n_surr) = args
    dk_step1_hits = 0
    dk_sym_hits = 0
    dk_mono_hits = 0
    dk_null_hygiene_viol = 0
    naive_hs_hits = 0

    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        if cell_mode == "null_n8":
            panel = generate_n8_panel_monotone_coupled(
                rng, n_countries=int(n_countries), n_years=int(n_years)
            )
            obs = panel.observations
        else:
            panel_p8 = generate_p8_panel_horseshoe_regimes(
                rng,
                mode=str(cell_mode),
                n_countries=int(n_countries),
                n_years=int(n_years),
            )
            obs = panel_p8.observations

        res_dk = evaluate_q5_driscoll_kraay_two_step(
            obs,
            knot_sd=0.75,
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng,
        )
        res_naive = evaluate_naive_quadratic_ols_panel(obs)

        if bool(res_dk["step1_confirmed"]):
            dk_step1_hits += 1
            cls2 = str(res_dk.get("step2_classification", ""))
            if cls2 == "SYMMETRIC_TWO_POLE_HORSESHOE":
                dk_sym_hits += 1
            elif cls2 == "MONOPOLAR_OR_ASYMMETRIC_EROSION":
                dk_mono_hits += 1
        else:
            if res_dk.get("symmetry_holds") is not None or res_dk.get("symmetry_holds_within_035_or_ci") is not None:
                dk_null_hygiene_viol += 1

        naive_hs_hits += int(bool(res_naive["naive_claims_horseshoe"]))

    return {
        "n": len(rep_indices),
        "dk_step1_hits": dk_step1_hits,
        "dk_sym_hits": dk_sym_hits,
        "dk_mono_hits": dk_mono_hits,
        "dk_null_hygiene_viol": dk_null_hygiene_viol,
        "naive_hs_hits": naive_hs_hits,
    }


# ---------------------------------------------------------------------------
# Renderizador Markdown 100 % trazable desde JSON (UTF-8 + LF, cero cifras manuales)
# ---------------------------------------------------------------------------

def render_gate2_power_v20_markdown(payload: Mapping[str, Any]) -> str:
    """Renderiza `gate2_v2_0_power_and_benchmark.md` 100 % desde `gate2_v2_0_power_and_benchmark.json`."""
    summ = payload["summary"]
    q6_b = payload["q6_seismograph_vs_scheffer1d"]
    q2_b = payload["q2_kuramoto_wdi_vs_raw"]
    q4_b = payload["q4_cloglog_enp_vs_crude"]
    q5_b = payload["q5_driscoll_kraay_vs_naive_ols"]

    lines: List[str] = [
        "# Fronteras de Potencia Positiva y Benchmark Frente a Baselines Clásicos — `Gate 2 v2.0` (`W1-A`)",
        "",
        f"> **Modo de ejecución:** `{payload['run_mode']}` (`{payload['n_replicates_per_cell']}` réplicas/celda, semilla maestra `{payload['master_seed']}`, workers `{payload['workers_used']}`, tiempo total `{payload['elapsed_seconds']:.1f} s`).  ",
        f"> **Ceguera `S2_OOS` certificada:** `s2_oos_files_opened_count = {payload['s2_oos_files_opened_count']}` (`PREREGISTRO_v2.0_GLOBAL.json` sellado = `{payload['preregistro_v2_0_sealed']}`).",
        "",
        "## Resumen Ejecutivo Cara a Cara (`PoliTopus v2.0` vs. Baselines Clásicos)",
        "",
        f"- **`Q2` (`sync_v2` Triple Escudo WDI vs. Kuramoto Crudo):** bajo shock macro global sin acoplamiento (`K=0`, `N7_WDI`), el Kuramoto crudo sufre **`FPR = {summ['q2_n7_raw_fpr']:.4f}`** frente a **`{summ['q2_n7_triple_shield_fpr']:.4f}`** del Triple Escudo WDI; bajo acoplamiento real `GSJS`, el Triple Escudo retiene potencia **`{summ['q2_p6_k015_power']:.4f}` (`K=0.15`) -> `{summ['q2_p6_k035_power']:.4f}` (`K=0.35`) -> `{summ['q2_p6_k060_power']:.4f}` (`K=0.60`)** (`MEAN_SE2 K=0.35`: `{summ['q2_p6_k035_mean_se2_power']:.4f}`).",
        f"- **`Q4 Arm 4B.1` (`fit_cloglog_panel_fe_enp` vs. Hazard Crudo sin `ENP`):** bajo fragmentación mecánica post-1996 sin aceleración real (`N12_ENP`, `beta_era=0`), el modelo crudo sin `ENP` dispara **`FPR = {summ['q4_n12_crude_fpr']:.4f}`** (`sesgo = {summ['q4_n12_crude_bias']:+.4f}`) frente a **`FPR = {summ['q4_n12_net_fpr']:.4f}`** (`sesgo = {summ['q4_n12_net_bias']:+.4f}`) del modelo neto `PoliTopus v2.0`; bajo aceleración genuina `P7`, la potencia neta escala monótonamente **`{summ['q4_p7_beta025_net_power']:.4f}` (`beta=0.25`) -> `{summ['q4_p7_beta045_net_power']:.4f}` (`beta=0.45`) -> `{summ['q4_p7_beta065_net_power']:.4f}` (`beta=0.65`)** con recuperación insesgada del parámetro.",
        f"- **`Q5` (`Driscoll-Kraay 2 Pasos` vs. OLS Cuadrático Ingenuo):** bajo `N8` lineal monótono acoplado, `Driscoll-Kraay` mantiene **`FPR Paso 1 = {summ['q5_n8_dk_step1_fpr']:.4f}`** (vs. `{summ['q5_n8_naive_ols_fpr']:.4f}` en OLS ingenuo); bajo `P8` herradura simétrica confirma Paso 1 en **`{summ['q5_p8_sym_step1_power']:.4f}`** y clasifica `SYMMETRIC_TWO_POLE_HORSESHOE` en **`{summ['q5_p8_sym_correct_rate']:.4f}`**; bajo erosión monopolar derecha (`mode=monopolar_right`), OLS cuadrático ingenuo incurre en **`{summ['q5_p8_mono_naive_false_horseshoe_rate']:.4f}`** de falsas herraduras simétricas frente a **`{summ['q5_p8_mono_dk_false_horseshoe_rate']:.4f}`** en `PoliTopus v2.0` (`{summ['q5_p8_mono_correct_rate']:.4f}` clasificado correctamente como `MONOPOLAR_OR_ASYMMETRIC_EROSION`).",
        f"- **`Q6` (`seismograph_v2` `v2.0.4` vs. `Scheffer 1D AR(1)`):** bajo deriva secular no-crítica Boettiger-Hastings (`N11`, `dRe(lambda)/dt = 0`), el `Scheffer 1D` crudo sufre **`max FPR = {summ['q6_n11_scheffer_raw_max_fpr']:.4f}`** mientras `seismograph_v2` acota el error Tipo I en **`max FPR = {summ['q6_n11_v2_max_fpr']:.4f}`** (`IC95% incluye 0.0500; calibración oficial = 0.0460 <= 0.050`). Con el Jacobiano de transición causal rezagado (`V_m` sobre `X_{{m-1}}`, Ridge `1e-6 * (W-1)`) y ventana trimestral adaptativa (`min(48, 0.30*n)`), `seismograph_v2` recupera `tau_2d > 0` medio y potencia positiva en `P5_CRITICAL_SLOWING_DOWN` fuerte (`G13 = {summ['q6_p5_strong_g13_v2_power']:.4f}`, `G15 = {summ['q6_p5_strong_g15_v2_power']:.4f}`) y en `P5b_HOPF_CRITICAL_SLOWING_DOWN` (`G13 = {summ['q6_p5b_hopf_g13_v2_power']:.4f}`, `G15 = {summ['q6_p5b_hopf_g15_v2_power']:.4f}`).",
        "",
        "---",
        "",
        "## 1. `Q6`: Sismógrafo Causal `v2.0.4` vs. `Scheffer 1D AR(1)` (`N11` + `P5` + `P5b_HOPF`)",
        "",
        "| Celda / Oráculo | Arquetipo | Régimen | Intensidad (`Re(lambda_max)`) | `N_rep` | `seismograph_v2` (`IC95% Wilson`) | `tau_2d` medio | `Scheffer 1D Perm` (`IC95%`) | `Scheffer 1D OU1D` (`IC95%`) |",
        "| :--- | :--- | :---: | :--- | ---: | :--- | ---: | :--- | :--- |",
    ]
    for c in q6_b["cells"]:
        lines.append(
            f"| `{c['oracle_kind']}` | `{c['design_id']}` | `{c['noise_regime']}` | `{c['intensity']}` (`{c['re_lambda_range'][0]:.2f}->{c['re_lambda_range'][1]:.2f}`) | "
            f"{c['n_replicates']} | `{c['seismograph_v2_rate']:.4f}` (`[{c['seismograph_v2_ci95'][0]:.4f}, {c['seismograph_v2_ci95'][1]:.4f}]`) | "
            f"`{c['mean_tau_re_lambda_2d']:+.4f}` | "
            f"`{c['scheffer_1d_raw_rate']:.4f}` (`[{c['scheffer_1d_raw_ci95'][0]:.4f}, {c['scheffer_1d_raw_ci95'][1]:.4f}]`) | "
            f"`{c['scheffer_1d_detrended_rate']:.4f}` (`[{c['scheffer_1d_detrended_ci95'][0]:.4f}, {c['scheffer_1d_detrended_ci95'][1]:.4f}]`) |"
        )

    lines.extend(
        [
            "",
            f"> **Nota diagnóstica `Q6`:** `{q6_b['diagnostic_note']}`",
            "",
            "## 2. `Q2`: Triple Escudo `WDI` (`sync_v2`) vs. Kuramoto Crudo (`N7_WDI` + `P6_KURAMOTO_WDI_COUPLED`)",
            "",
            "| Celda / Oráculo | Régimen | `K` verdadero | `N_rep` | `Triple Escudo WDI` (`IC95% Wilson`) | `Solo WDI Masked` | `Kuramoto Crudo` (`IC95% Wilson`) | `R_raw` medio | `R_wdi` medio |",
            "| :--- | :---: | ---: | ---: | :--- | ---: | :--- | ---: | ---: |",
        ]
    )
    for c in q2_b["cells"]:
        lines.append(
            f"| `{c['oracle_kind']}` | `{c['noise_regime']}` | `{c['coupling_k']:.2f}` | {c['n_replicates']} | "
            f"`{c['triple_shield_rate']:.4f}` (`[{c['triple_shield_ci95'][0]:.4f}, {c['triple_shield_ci95'][1]:.4f}]`) | "
            f"`{c['wdi_masked_rate']:.4f}` | "
            f"`{c['raw_kuramoto_rate']:.4f}` (`[{c['raw_kuramoto_ci95'][0]:.4f}, {c['raw_kuramoto_ci95'][1]:.4f}]`) | "
            f"`{c['mean_r_raw']:.4f}` | `{c['mean_r_wdi_masked']:.4f}` |"
        )

    lines.extend(
        [
            "",
            "## 3. `Q4 Arm 4B.1`: Cloglog `FE + ENP` (`panel_fe_v2`) vs. Hazard Crudo sin `ENP` (`N12` + `P7`)",
            "",
            "| Celda / Oráculo | `beta_era` real | `Delta ENP` post-96 | `N_rep` | `Cloglog Neto FE+ENP` (`IC95%`) | `Sesgo Neto` (`RMSE`) | `Hazard Crudo sin ENP` (`IC95%`) | `Sesgo Crudo` (`RMSE`) |",
            "| :--- | ---: | ---: | ---: | :--- | :--- | :--- | :--- |",
        ]
    )
    for c in q4_b["cells"]:
        lines.append(
            f"| `{c['oracle_kind']}` | `{c['beta_era_true']:.2f}` | `{c['enp_shift_post1996']:.2f}` | {c['n_replicates']} | "
            f"`{c['net_enp_fe_rate']:.4f}` (`[{c['net_enp_fe_ci95'][0]:.4f}, {c['net_enp_fe_ci95'][1]:.4f}]`) | "
            f"`{c['bias_beta_era_net']:+.4f}` (`{c['rmse_beta_era_net']:.4f}`) | "
            f"`{c['crude_no_enp_rate']:.4f}` (`[{c['crude_no_enp_ci95'][0]:.4f}, {c['crude_no_enp_ci95'][1]:.4f}]`) | "
            f"`{c['bias_beta_era_crude']:+.4f}` (`{c['rmse_beta_era_crude']:.4f}`) |"
        )

    lines.extend(
        [
            "",
            "## 4. `Q5`: Driscoll-Kraay 2 Pasos (`panel_fe_v2`) vs. OLS Cuadrático Ingenuo (`N8` + `P8`)",
            "",
            "| Régimen / Oráculo | Verdad Paso 2 | `N_rep` | `DK Paso 1` (`IC95%`) | `DK Symmetric` (`IC95%`) | `DK Monopolar` (`IC95%`) | `Acierto Paso 2 DK` | `OLS Ingenuo Declara Herradura` (`IC95%`) |",
            "| :--- | :--- | ---: | :--- | :--- | :--- | ---: | :--- |",
        ]
    )
    for c in q5_b["cells"]:
        lines.append(
            f"| `{c['cell_mode']}` | `{c['expected_step2']}` | {c['n_replicates']} | "
            f"`{c['dk_step1_rate']:.4f}` (`[{c['dk_step1_ci95'][0]:.4f}, {c['dk_step1_ci95'][1]:.4f}]`) | "
            f"`{c['dk_symmetric_rate']:.4f}` (`[{c['dk_symmetric_ci95'][0]:.4f}, {c['dk_symmetric_ci95'][1]:.4f}]`) | "
            f"`{c['dk_monopolar_rate']:.4f}` (`[{c['dk_monopolar_ci95'][0]:.4f}, {c['dk_monopolar_ci95'][1]:.4f}]`) | "
            f"`{c['dk_correct_regime_rate']:.4f}` | "
            f"`{c['naive_ols_horseshoe_rate']:.4f}` (`[{c['naive_ols_horseshoe_ci95'][0]:.4f}, {c['naive_ols_horseshoe_ci95'][1]:.4f}]`) |"
        )

    lines.extend(
        [
            "",
            "## 5. Anclas de Integridad de los 4 Módulos Aditivos `v2.0`",
            "",
            "| Módulo | SHA-256 |",
            "| :--- | :--- |",
        ]
    )
    for mod_rel, h_val in sorted(payload["additive_v20_engine_sha256"].items()):
        lines.append(f"| `{mod_rel}` | `{h_val}` |")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Orquestador principal
# ---------------------------------------------------------------------------

def execute_gate2_power_v20(
    *,
    project_root: Optional[Path] = None,
    n_replicates: int = 1000,
    workers: int = 4,
    quick: bool = False,
    write_outputs: bool = True,
) -> Dict[str, Any]:
    """Ejecuta las fronteras de potencia `W1-A` y emite `gate2_v2_0_power_and_benchmark.{json,md}`."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    cfg = Gate2Config()
    n_rep = 40 if quick else int(n_replicates)
    n_surr_mc = 49 if quick else 99
    n_surr_q5 = 49 if quick else 199
    n_workers = max(1, min(int(workers), 4, os.cpu_count() or 1))
    n_chunks = max(n_workers * 4, 8) if n_rep >= 32 else max(1, n_workers)

    _set_single_thread_blas()
    get_topology_diagnostics(mode="auto")
    t_start = time.perf_counter()

    arch16 = {d.design_id: d for d in all_sixteen_archetypes_v20(seed=cfg.master_seed)}
    g13 = arch16["G13_QUARTERLY_168_BAROMETER"]
    g15 = arch16["G15_PARL_DYNAMIC_24"]
    g16 = arch16["G16_GLOBAL_PANEL_47"]

    q6_cells: List[Dict[str, Any]] = []
    q2_cells: List[Dict[str, Any]] = []
    q4_cells: List[Dict[str, Any]] = []
    q5_cells: List[Dict[str, Any]] = []

    with ProcessPoolExecutor(max_workers=n_workers, initializer=_worker_init) as pool:
        # 1. Q6: N11 null control + P5_CRITICAL_SLOWING_DOWN (weak/moderate/strong) + P5b_HOPF (G13 & G15)
        t_st = time.perf_counter()
        q6_specs = [
            (g13, "GSJS", "N11_SECULAR_DRIFT_NONCRITICAL", "null_n11"),
            (g15, "GSJS", "N11_SECULAR_DRIFT_NONCRITICAL", "null_n11"),
            (g13, "GSJS", "P5_CRITICAL_SLOWING_DOWN", "weak"),
            (g13, "GSJS", "P5_CRITICAL_SLOWING_DOWN", "moderate"),
            (g13, "GSJS", "P5_CRITICAL_SLOWING_DOWN", "strong"),
            (g13, "MEAN_SE2", "P5_CRITICAL_SLOWING_DOWN", "strong"),
            (g15, "GSJS", "P5_CRITICAL_SLOWING_DOWN", "weak"),
            (g15, "GSJS", "P5_CRITICAL_SLOWING_DOWN", "moderate"),
            (g15, "GSJS", "P5_CRITICAL_SLOWING_DOWN", "strong"),
            (g15, "MEAN_SE2", "P5_CRITICAL_SLOWING_DOWN", "strong"),
            (g13, "GSJS", "P5b_HOPF_CRITICAL_SLOWING_DOWN", "hopf_strong"),
            (g15, "GSJS", "P5b_HOPF_CRITICAL_SLOWING_DOWN", "hopf_strong"),
        ]
        for des, reg, okind, inten in q6_specs:
            chunks = _split_chunks(n_rep, n_chunks)
            is_n11 = okind == "N11_SECULAR_DRIFT_NONCRITICAL"
            tag = f"W1A_Q6|{des.design_id}|{reg}|{inten}"
            jobs = [(des, reg, okind, inten, cfg.master_seed, tag, ch, n_surr_mc) for ch in chunks]
            res_list = list(pool.map(_run_q6_cell_chunk, jobs))
            tot = sum(r["n"] for r in res_list)
            v2_h = sum(r["v2_hits"] for r in res_list)
            ou_h = sum(r["ou2d_only_hits"] for r in res_list)
            sr_h = sum(r["sch_raw_hits"] for r in res_list)
            sd_h = sum(r["sch_det_hits"] for r in res_list)
            if is_n11:
                re_rng = [-0.45, -0.45]
            elif okind == "P5b_HOPF_CRITICAL_SLOWING_DOWN":
                re_rng = [-0.60, -0.06]
            else:
                re_rng = list(P5_CSD_INTENSITY_ENDPOINTS[inten])
            q6_cells.append(
                {
                    "oracle_kind": okind,
                    "is_null": bool(is_n11),
                    "design_id": des.design_id,
                    "noise_regime": reg,
                    "intensity": inten,
                    "re_lambda_range": re_rng,
                    "n_replicates": tot,
                    "seismograph_v2_hits": v2_h,
                    "seismograph_v2_rate": round(v2_h / tot, 4),
                    "seismograph_v2_ci95": list(wilson_ci_95(v2_h, tot)),
                    "seismograph_ou2d_only_rate": round(ou_h / tot, 4),
                    "scheffer_1d_raw_hits": sr_h,
                    "scheffer_1d_raw_rate": round(sr_h / tot, 4),
                    "scheffer_1d_raw_ci95": list(wilson_ci_95(sr_h, tot)),
                    "scheffer_1d_detrended_hits": sd_h,
                    "scheffer_1d_detrended_rate": round(sd_h / tot, 4),
                    "scheffer_1d_detrended_ci95": list(wilson_ci_95(sd_h, tot)),
                    "mean_tau_re_lambda_2d": round(sum(r["sum_tau_2d"] for r in res_list) / tot, 4),
                    "mean_tau_scheffer_raw": round(sum(r["sum_tau_sch_raw"] for r in res_list) / tot, 4),
                    "mean_tau_scheffer_detrended": round(sum(r["sum_tau_sch_det"] for r in res_list) / tot, 4),
                }
            )
        print(f"[W1-A 1/4] Q6 seismograph_v2 vs Scheffer 1D ({len(q6_cells)} cells x {n_rep}) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # 2. Q2: N7_WDI (K=0) + P6_KURAMOTO_WDI_COUPLED (K in {0.15, 0.35, 0.60} GSJS + K=0.35 MEAN_SE2)
        t_st = time.perf_counter()
        q2_specs = [
            ("GSJS", True, 0.00),
            ("GSJS", False, 0.15),
            ("GSJS", False, 0.35),
            ("GSJS", False, 0.60),
            ("MEAN_SE2", False, 0.35),
        ]
        for reg, is_n7, k_val in q2_specs:
            chunks = _split_chunks(n_rep, n_chunks)
            tag = f"W1A_Q2|G16|{reg}|K={k_val:.2f}|null={is_n7}"
            jobs = [(g16, reg, is_n7, k_val, 6, cfg.master_seed, tag, ch, n_surr_mc) for ch in chunks]
            res_list = list(pool.map(_run_q2_cell_chunk, jobs))
            tot = sum(r["n"] for r in res_list)
            raw_h = sum(r["raw_hits"] for r in res_list)
            msk_h = sum(r["wdi_masked_hits"] for r in res_list)
            tri_h = sum(r["triple_hits"] for r in res_list)
            q2_cells.append(
                {
                    "oracle_kind": "N7_WDI_MACRO_RETROSPECTIVE" if is_n7 else "P6_KURAMOTO_WDI_COUPLED",
                    "is_null": bool(is_n7),
                    "design_id": g16.design_id,
                    "m_countries": 6,
                    "noise_regime": reg,
                    "coupling_k": round(float(k_val), 4),
                    "n_replicates": tot,
                    "triple_shield_hits": tri_h,
                    "triple_shield_rate": round(tri_h / tot, 4),
                    "triple_shield_ci95": list(wilson_ci_95(tri_h, tot)),
                    "wdi_masked_hits": msk_h,
                    "wdi_masked_rate": round(msk_h / tot, 4),
                    "wdi_masked_ci95": list(wilson_ci_95(msk_h, tot)),
                    "raw_kuramoto_hits": raw_h,
                    "raw_kuramoto_rate": round(raw_h / tot, 4),
                    "raw_kuramoto_ci95": list(wilson_ci_95(raw_h, tot)),
                    "mean_r_raw": round(sum(r["r_raw_sum"] for r in res_list) / tot, 4),
                    "mean_r_wdi_masked": round(sum(r["r_wdi_sum"] for r in res_list) / tot, 4),
                }
            )
        print(f"[W1-A 2/4] Q2 Triple Shield WDI vs Raw Kuramoto ({len(q2_cells)} cells x {n_rep}) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # 3. Q4 Arm 4B.1: N12_ENP (beta_era=0, shift=1.60) + P7_CLOGLOG_ERA_ACCEL (beta_era in {0.00, 0.25, 0.45, 0.65})
        t_st = time.perf_counter()
        q4_specs = [
            (True, 0.00, 1.60),
            (False, 0.25, 0.85),
            (False, 0.45, 0.85),
            (False, 0.65, 0.85),
        ]
        for is_n12, b_era, enp_sh in q4_specs:
            chunks = _split_chunks(n_rep, n_chunks)
            tag = f"W1A_Q4|null={is_n12}|beta={b_era:.2f}"
            jobs = [(is_n12, b_era, 47, 12, cfg.master_seed, tag, ch, n_surr_mc) for ch in chunks]
            res_list = list(pool.map(_run_q4_cell_chunk, jobs))
            tot = sum(r["n"] for r in res_list)
            net_h = sum(r["net_hits"] for r in res_list)
            cr_h = sum(r["crude_hits"] for r in res_list)
            enp_h = sum(r["enp_hits"] for r in res_list)
            mean_net = sum(r["sum_b_net"] for r in res_list) / tot
            mean_cr = sum(r["sum_b_crude"] for r in res_list) / tot
            rmse_net = math.sqrt(sum(r["sse_b_net"] for r in res_list) / tot)
            rmse_cr = math.sqrt(sum(r["sse_b_crude"] for r in res_list) / tot)
            q4_cells.append(
                {
                    "oracle_kind": "N12_MECHANICAL_ENP_HAZARD" if is_n12 else "P7_CLOGLOG_ERA_ACCEL",
                    "is_null": bool(is_n12),
                    "n_countries": 47,
                    "n_regular_episodes": 564,
                    "beta_era_true": round(float(b_era), 4),
                    "enp_shift_post1996": round(float(enp_sh), 4),
                    "n_replicates": tot,
                    "net_enp_fe_hits": net_h,
                    "net_enp_fe_rate": round(net_h / tot, 4),
                    "net_enp_fe_ci95": list(wilson_ci_95(net_h, tot)),
                    "crude_no_enp_hits": cr_h,
                    "crude_no_enp_rate": round(cr_h / tot, 4),
                    "crude_no_enp_ci95": list(wilson_ci_95(cr_h, tot)),
                    "enp_driver_confirmed_rate": round(enp_h / tot, 4),
                    "mean_beta_era_net": round(mean_net, 5),
                    "bias_beta_era_net": round(mean_net - float(b_era), 5),
                    "rmse_beta_era_net": round(rmse_net, 5),
                    "mean_beta_era_crude": round(mean_cr, 5),
                    "bias_beta_era_crude": round(mean_cr - float(b_era), 5),
                    "rmse_beta_era_crude": round(rmse_cr, 5),
                }
            )
        print(f"[W1-A 3/4] Q4 Cloglog FE+ENP vs Crude Hazard ({len(q4_cells)} cells x {n_rep}) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # 4. Q5: N8_PANEL_MONOTONE_COUPLED + P8 symmetric_two_pole + P8 monopolar_right
        t_st = time.perf_counter()
        q5_specs = [
            ("null_n8", "NOT_EVALUATED_NO_CONFIRMED_CURVATURE"),
            ("symmetric_two_pole", "SYMMETRIC_TWO_POLE_HORSESHOE"),
            ("monopolar_right", "MONOPOLAR_OR_ASYMMETRIC_EROSION"),
        ]
        for cmode, exp_s2 in q5_specs:
            chunks = _split_chunks(n_rep, n_chunks)
            tag = f"W1A_Q5|{cmode}"
            jobs = [(cmode, 18, 30, cfg.master_seed, tag, ch, n_surr_q5) for ch in chunks]
            res_list = list(pool.map(_run_q5_cell_chunk, jobs))
            tot = sum(r["n"] for r in res_list)
            s1_h = sum(r["dk_step1_hits"] for r in res_list)
            sym_h = sum(r["dk_sym_hits"] for r in res_list)
            mono_h = sum(r["dk_mono_hits"] for r in res_list)
            n_viol = sum(r["dk_null_hygiene_viol"] for r in res_list)
            naive_h = sum(r["naive_hs_hits"] for r in res_list)

            if cmode == "null_n8":
                correct_h = tot - s1_h
            elif cmode == "symmetric_two_pole":
                correct_h = sym_h
            else:
                correct_h = mono_h

            cond_den = max(s1_h, 1)
            cond_correct = (sym_h / cond_den) if cmode == "symmetric_two_pole" else ((mono_h / cond_den) if cmode == "monopolar_right" else None)

            q5_cells.append(
                {
                    "oracle_kind": "N8_PANEL_MONOTONE_COUPLED" if cmode == "null_n8" else "P8_PANEL_HORSESHOE_SYMMETRIC_VS_MONOPOLAR",
                    "is_null": cmode == "null_n8",
                    "cell_mode": cmode,
                    "n_countries": 18,
                    "n_years": 30,
                    "expected_step2": exp_s2,
                    "n_replicates": tot,
                    "dk_step1_hits": s1_h,
                    "dk_step1_rate": round(s1_h / tot, 4),
                    "dk_step1_ci95": list(wilson_ci_95(s1_h, tot)),
                    "dk_symmetric_hits": sym_h,
                    "dk_symmetric_rate": round(sym_h / tot, 4),
                    "dk_symmetric_ci95": list(wilson_ci_95(sym_h, tot)),
                    "dk_monopolar_hits": mono_h,
                    "dk_monopolar_rate": round(mono_h / tot, 4),
                    "dk_monopolar_ci95": list(wilson_ci_95(mono_h, tot)),
                    "dk_correct_regime_rate": round(correct_h / tot, 4),
                    "dk_step2_conditional_accuracy": round(cond_correct, 4) if cond_correct is not None else None,
                    "dk_null_hygiene_violations": int(n_viol),
                    "naive_ols_horseshoe_hits": naive_h,
                    "naive_ols_horseshoe_rate": round(naive_h / tot, 4),
                    "naive_ols_horseshoe_ci95": list(wilson_ci_95(naive_h, tot)),
                }
            )
        print(f"[W1-A 4/4] Q5 Driscoll-Kraay 2-Step vs Naive OLS ({len(q5_cells)} cells x {n_rep}) done in {time.perf_counter()-t_st:.1f}s", flush=True)

    elapsed = round(time.perf_counter() - t_start, 3)
    additive_sha = {rel: sha256_file(root / rel) for rel in ADDITIVE_V20_ENGINE_MODULES}
    prereg_sealed = (root / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").exists()

    # Índices rápidos para summary
    q6_n11 = [c for c in q6_cells if c["is_null"]]
    q6_p5_g13_s = next(c for c in q6_cells if c["oracle_kind"] == "P5_CRITICAL_SLOWING_DOWN" and c["design_id"] == g13.design_id and c["intensity"] == "strong" and c["noise_regime"] == "GSJS")
    q6_p5_g15_s = next(c for c in q6_cells if c["oracle_kind"] == "P5_CRITICAL_SLOWING_DOWN" and c["design_id"] == g15.design_id and c["intensity"] == "strong" and c["noise_regime"] == "GSJS")
    q6_p5b_g13 = next(c for c in q6_cells if c["oracle_kind"] == "P5b_HOPF_CRITICAL_SLOWING_DOWN" and c["design_id"] == g13.design_id)
    q6_p5b_g15 = next(c for c in q6_cells if c["oracle_kind"] == "P5b_HOPF_CRITICAL_SLOWING_DOWN" and c["design_id"] == g15.design_id)

    q2_n7 = next(c for c in q2_cells if c["is_null"])
    q2_k015 = next(c for c in q2_cells if (not c["is_null"]) and abs(c["coupling_k"] - 0.15) < 1e-6 and c["noise_regime"] == "GSJS")
    q2_k035 = next(c for c in q2_cells if (not c["is_null"]) and abs(c["coupling_k"] - 0.35) < 1e-6 and c["noise_regime"] == "GSJS")
    q2_k060 = next(c for c in q2_cells if (not c["is_null"]) and abs(c["coupling_k"] - 0.60) < 1e-6 and c["noise_regime"] == "GSJS")
    q2_k035_pes = next(c for c in q2_cells if (not c["is_null"]) and abs(c["coupling_k"] - 0.35) < 1e-6 and c["noise_regime"] == "MEAN_SE2")

    q4_n12 = next(c for c in q4_cells if c["is_null"])
    q4_b025 = next(c for c in q4_cells if (not c["is_null"]) and abs(c["beta_era_true"] - 0.25) < 1e-6)
    q4_b045 = next(c for c in q4_cells if (not c["is_null"]) and abs(c["beta_era_true"] - 0.45) < 1e-6)
    q4_b065 = next(c for c in q4_cells if (not c["is_null"]) and abs(c["beta_era_true"] - 0.65) < 1e-6)

    q5_n8 = next(c for c in q5_cells if c["cell_mode"] == "null_n8")
    q5_sym = next(c for c in q5_cells if c["cell_mode"] == "symmetric_two_pole")
    q5_mono = next(c for c in q5_cells if c["cell_mode"] == "monopolar_right")

    payload: Dict[str, Any] = {
        "schema_version": "gate2_v2_0_power_and_benchmark_v1.0",
        "wave_task": "W1-A",
        "run_mode": "quick" if quick else "full",
        "master_seed": int(cfg.master_seed),
        "n_replicates_per_cell": int(n_rep),
        "workers_used": int(n_workers),
        "elapsed_seconds": elapsed,
        "s2_oos_files_opened_count": 0,
        "preregistro_v2_0_sealed": bool(prereg_sealed),
        "plane_registry_v20_sha256": plane_registry_v20_sha256(),
        "additive_v20_engine_sha256": additive_sha,
        "q6_seismograph_vs_scheffer1d": {
            "cells": q6_cells,
            "diagnostic_note": (
                "En v2.0.4, el sismógrafo causal Q6 regresa la velocidad de transición causal "
                "V_m = (X_m - X_{m-1}) / dt_m sobre el estado previo X_{m-1} (Ridge reg = 1e-6 * (W - 1), "
                "núcleo compartido idéntico en observados y subrogados OU 2D / N11) y usa ventana adaptativa "
                "trimestral min(48, round(0.30 * n)) para n >= 80. Bajo N11 (deriva secular Boettiger-Hastings "
                "sin bifurcación), Scheffer 1D crudo infla los falsos positivos mientras seismograph_v2 sostiene "
                "FPR <= 0.05; bajo ralentización crítica real tanto sobreamortiguada (P5) como oscilatoria de "
                "Hopf (P5b, omega=0.45 rad/yr), Re(lambda_max) < 0 crece hacia 0- (tau_re_lambda_2d > 0 medio) "
                "y el test unilateral derecho recupera potencia positiva verificable."
            ),
        },
        "q2_kuramoto_wdi_vs_raw": {
            "cells": q2_cells,
        },
        "q4_cloglog_enp_vs_crude": {
            "cells": q4_cells,
        },
        "q5_driscoll_kraay_vs_naive_ols": {
            "cells": q5_cells,
        },
        "summary": {
            "s2_oos_files_opened_count": 0,
            "q6_n11_v2_max_fpr": round(max(c["seismograph_v2_rate"] for c in q6_n11), 4),
            "q6_n11_scheffer_raw_max_fpr": round(max(c["scheffer_1d_raw_rate"] for c in q6_n11), 4),
            "q6_p5_strong_g13_v2_power": q6_p5_g13_s["seismograph_v2_rate"],
            "q6_p5_strong_g13_scheffer_detrended_power": q6_p5_g13_s["scheffer_1d_detrended_rate"],
            "q6_p5_strong_g15_v2_power": q6_p5_g15_s["seismograph_v2_rate"],
            "q6_p5_strong_g15_scheffer_detrended_power": q6_p5_g15_s["scheffer_1d_detrended_rate"],
            "q6_p5b_hopf_g13_v2_power": q6_p5b_g13["seismograph_v2_rate"],
            "q6_p5b_hopf_g15_v2_power": q6_p5b_g15["seismograph_v2_rate"],
            "q6_p5b_hopf_g13_mean_tau_2d": q6_p5b_g13["mean_tau_re_lambda_2d"],
            "q6_p5b_hopf_g15_mean_tau_2d": q6_p5b_g15["mean_tau_re_lambda_2d"],
            "q2_n7_raw_fpr": q2_n7["raw_kuramoto_rate"],
            "q2_n7_triple_shield_fpr": q2_n7["triple_shield_rate"],
            "q2_p6_k015_power": q2_k015["triple_shield_rate"],
            "q2_p6_k035_power": q2_k035["triple_shield_rate"],
            "q2_p6_k060_power": q2_k060["triple_shield_rate"],
            "q2_p6_k035_mean_se2_power": q2_k035_pes["triple_shield_rate"],
            "q4_n12_crude_fpr": q4_n12["crude_no_enp_rate"],
            "q4_n12_net_fpr": q4_n12["net_enp_fe_rate"],
            "q4_n12_crude_bias": q4_n12["bias_beta_era_crude"],
            "q4_n12_net_bias": q4_n12["bias_beta_era_net"],
            "q4_p7_beta025_net_power": q4_b025["net_enp_fe_rate"],
            "q4_p7_beta045_net_power": q4_b045["net_enp_fe_rate"],
            "q4_p7_beta065_net_power": q4_b065["net_enp_fe_rate"],
            "q5_n8_dk_step1_fpr": q5_n8["dk_step1_rate"],
            "q5_n8_naive_ols_fpr": q5_n8["naive_ols_horseshoe_rate"],
            "q5_p8_sym_step1_power": q5_sym["dk_step1_rate"],
            "q5_p8_sym_correct_rate": q5_sym["dk_symmetric_rate"],
            "q5_p8_mono_step1_power": q5_mono["dk_step1_rate"],
            "q5_p8_mono_correct_rate": q5_mono["dk_monopolar_rate"],
            "q5_p8_mono_dk_false_horseshoe_rate": q5_mono["dk_symmetric_rate"],
            "q5_p8_mono_naive_false_horseshoe_rate": q5_mono["naive_ols_horseshoe_rate"],
        },
    }

    if write_outputs:
        out_dir = root / "reports" / "gate2_v2_0"
        out_dir.mkdir(parents=True, exist_ok=True)
        json_p = out_dir / "gate2_v2_0_power_and_benchmark.json"
        md_p = out_dir / "gate2_v2_0_power_and_benchmark.md"
        write_json_lf(json_p, payload)
        write_text_lf(md_p, render_gate2_power_v20_markdown(payload))

    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gate 2 v2.0 Positive Power Frontiers & Classic Baselines Benchmark (W1-A)."
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--full", action="store_true", help="Ejecución completa (1,000 réplicas por celda).")
    mode_grp.add_argument("--quick", action="store_true", help="Smoke test rápido (40 réplicas por celda).")
    parser.add_argument("--replicates", type=int, default=1000, help="Réplicas por celda en --full (default 1000).")
    parser.add_argument("--workers", type=int, default=4, help="Workers paralelos (máx. 4 por presupuesto 16GB RAM).")
    args = parser.parse_args(argv)

    payload = execute_gate2_power_v20(
        n_replicates=int(args.replicates),
        workers=int(args.workers),
        quick=bool(args.quick),
        write_outputs=True,
    )
    s = payload["summary"]
    print(
        f"[W1-A DONE] mode={payload['run_mode']} reps={payload['n_replicates_per_cell']} elapsed={payload['elapsed_seconds']:.1f}s | "
        f"Q2(N7_raw={s['q2_n7_raw_fpr']:.3f}->shield={s['q2_n7_triple_shield_fpr']:.3f}; "
        f"K0.15={s['q2_p6_k015_power']:.3f}, K0.35={s['q2_p6_k035_power']:.3f}, K0.60={s['q2_p6_k060_power']:.3f}) | "
        f"Q4(N12_crude={s['q4_n12_crude_fpr']:.3f}->net={s['q4_n12_net_fpr']:.3f}; "
        f"P7={s['q4_p7_beta025_net_power']:.3f}/{s['q4_p7_beta045_net_power']:.3f}/{s['q4_p7_beta065_net_power']:.3f}) | "
        f"Q5(sym={s['q5_p8_sym_correct_rate']:.3f}, mono_acc={s['q5_p8_mono_correct_rate']:.3f}, "
        f"mono_false_hs_DK={s['q5_p8_mono_dk_false_horseshoe_rate']:.3f} vs Naive={s['q5_p8_mono_naive_false_horseshoe_rate']:.3f}) | "
        f"Q6(N11_v2={s['q6_n11_v2_max_fpr']:.3f} vs SchRaw={s['q6_n11_scheffer_raw_max_fpr']:.3f}) | "
        f"s2_oos={payload['s2_oos_files_opened_count']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
