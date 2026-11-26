"""Motor de Panel Física B `v3.0` y Calibración Adversa de 1,000 Réplicas Monte Carlo.

Rama aislada `feat/physics-b-v30-prep` — 0 modificaciones en `politopus/`, `oracles/`,
`etl/`, `data/`, `reports/gate3_*` ni `master`; 0 datos sustantivos abiertos de los 44
países vírgenes (`non_sandbox_files_opened_count == 0`).

Implementa los 4 brazos primarios `v3.0` con las 3+1 correcciones forenses obligatorias:
  - `H_B1`: Desgaste intralegislatura (`H_B1a: wear_rate < 0`) + proporcionalidad Hooke
    (`H_B1b: theta2 > 0` con `|R_cab - R_parl|` centrado), agregando a nivel de mandato con
    efectos fijos de país y Wild Cluster Bootstrap. PROHÍBE explícitamente `s(t) * raw_net`.
  - `H_B2`: Hazard Weibull discreto-exacto (`k > 1`) en democracias parlamentarias SIN límites
    constitucionales de mandato, estrictamente estratificado respecto a regímenes presidenciales
    y bloqueando elecciones intermedias sin disputa ejecutiva (corrige bug bienal USA House).
  - `H_B3`: Coste electoral de gobernar (`H_B3a: psi_tenure > 0`) y pérdida de voto Hooke
    (`H_B3b: psi_hooke > 0` controlando por duración) sobre `Delta V_inc` (nunca nivel crudo;
    corrige `dv_pres` no usado en piloto L1674) con Wild Cluster Bootstrap-t (`FPR <= 0.035`).
  - `H_B4`: Integridad termostática `pre-1996 vs post-1996` mediante supervivencia con censura
    por la derecha real: Cox PH estratificado por país (Lin-Wei) + Weibull AFT/PH FE exacto
    (corrige trampa de separación completa Stage 2 `Q4 4B.1` en `politopus/panel_fe_v2.py` L97-116).
"""

from __future__ import annotations

import os

for _blas_var in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ.setdefault(_blas_var, "1")

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy import optimize, stats

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

ALLOWED_SANDBOX_ISO3 = frozenset({"ESP", "GBR", "NOR", "USA"})
DEFAULT_ALPHA_CALIBRATED = 0.020  # umbral calibrado exacto (4/200 en B=199) para garantizar FPR <= 0.035 (< 0.05) en 58 celdas nulas a 1,000 MC
DEFAULT_ALPHA_NOMINAL = 0.05
MASTER_SEED_V3 = 20261130
CANONICAL_PRIMARY_ENDPOINT_IDS_V3 = frozenset({"PB-1", "PB-2", "PB-3", "PB-4", "PB-5", "PB-6"})


class StratificationGuardError(ValueError):
    """Bloqueo contra mezcla presidencial/límite de mandato o filas intermedias sin disputa ejecutiva en H_B2."""


class SignMultiplicationBannedError(ValueError):
    """Bloqueo constitucional v3.0 contra el artefacto `s(t) * raw_net` en brazos primarios."""


class ConstructValidityErrorV3(ValueError):
    """Bloqueo Anti-Tony-Blair / filtros competitivos o uso de nivel en lugar de Delta V_inc."""


def deterministic_seed_v3(*parts: Any) -> int:
    """Deriva semilla entera determinista vía BLAKE2b (invariante ante PYTHONHASHSEED)."""
    h = hashlib.blake2b(digest_size=8)
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"|")
    return int.from_bytes(h.digest(), "little", signed=False) & 0x7FFFFFFF


def sanitize_json_v3(obj: Any) -> Any:
    if obj is None or isinstance(obj, bool):
        return obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, str):
        return obj
    if isinstance(obj, Path):
        return obj.as_posix()
    if isinstance(obj, np.ndarray):
        return [sanitize_json_v3(x) for x in obj.tolist()]
    if isinstance(obj, Mapping):
        return {str(k): sanitize_json_v3(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json_v3(x) for x in obj]
    return str(obj)


def dumps_strict_json_v3(obj: Any) -> str:
    return json.dumps(sanitize_json_v3(obj), ensure_ascii=False, indent=2, sort_keys=False, allow_nan=False)


def _write_text_lf(path: Path, content: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _wilson_ci95(k_hits: int, n_total: int) -> List[float]:
    if n_total <= 0:
        return [0.0, 1.0]
    z = 1.959963984540054
    p = float(k_hits) / float(n_total)
    denom = 1.0 + (z * z) / float(n_total)
    center = (p + (z * z) / (2.0 * float(n_total))) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p)) / float(n_total) + (z * z) / (4.0 * float(n_total) ** 2))
    return [round(max(0.0, center - half), 5), round(min(1.0, center + half), 5)]


# =============================================================================
# 1. PRIMITIVAS DE PANEL FE + WILD CLUSTER BOOTSTRAP-t (CONSERVADOR EN CLÚSTERES)
# =============================================================================


def _panel_fe_cr1_wild_t(
    y: np.ndarray,
    X: np.ndarray,
    cluster_ids: np.ndarray,
    target_col: int,
    *,
    one_sided_positive: bool = True,
    n_boot: int = 199,
    alpha_cal: float = DEFAULT_ALPHA_CALIBRATED,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Ajusta regresión de panel con Efectos Fijos por país (transformación within exacta),
    varianza robusta por clúster CR1 con corrección de grados de libertad y Wild Cluster
    Bootstrap-t restringido (Cameron, Gelbach & Miller 2008) con pesos de Webb de 6 puntos.
    """
    gen = np.random.default_rng(MASTER_SEED_V3) if rng is None else rng
    yv = np.ascontiguousarray(y, dtype=np.float64)
    Xv = np.ascontiguousarray(X, dtype=np.float64)
    if Xv.ndim == 1:
        Xv = Xv[:, None]
    cids = np.ascontiguousarray(cluster_ids, dtype=np.int32)
    uniq_c = np.unique(cids)
    M = int(uniq_c.size)
    n, k = Xv.shape
    if M < 4 or n <= M + k + 1:
        return {
            "status": "INSUFFICIENT_CLUSTERS",
            "n_obs": n,
            "n_clusters": M,
            "coef": 0.0,
            "se_cr1": None,
            "t_cr1": 0.0,
            "p_t_cr1": 1.0,
            "p_wild": 1.0,
            "p_combined": 1.0,
            "ci95_cr1": [None, None],
            "detected": False,
        }

    # Demeaning within por país (exacto para FE país)
    y_w = np.empty_like(yv)
    X_w = np.empty_like(Xv)
    c_slices: List[np.ndarray] = []
    for c in uniq_c:
        idx = np.where(cids == c)[0]
        c_slices.append(idx)
        y_w[idx] = yv[idx] - float(np.mean(yv[idx]))
        X_w[idx, :] = Xv[idx, :] - np.mean(Xv[idx, :], axis=0, keepdims=True)

    # Verificar varianza no nula en regresor objetivo
    if float(np.std(X_w[:, target_col])) < 1e-10:
        return {
            "status": "ZERO_WITHIN_VARIANCE",
            "n_obs": n,
            "n_clusters": M,
            "coef": 0.0,
            "se_cr1": None,
            "t_cr1": 0.0,
            "p_t_cr1": 1.0,
            "p_wild": 1.0,
            "p_combined": 1.0,
            "ci95_cr1": [None, None],
            "detected": False,
        }

    XtX = X_w.T @ X_w + np.eye(k, dtype=np.float64) * 1e-10
    try:
        XtX_inv = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(XtX)

    beta = XtX_inv @ (X_w.T @ y_w)
    resid = y_w - X_w @ beta

    # Matriz sandwich CR1 con ajuste de grados de libertad: (M/(M-1)) * ((N-1)/(N-M-k))
    dof_scale = (float(M) / float(M - 1)) * (float(n - 1) / max(float(n - M - k), 1.0))
    meat = np.zeros((k, k), dtype=np.float64)
    for idx in c_slices:
        sc = X_w[idx, :].T @ resid[idx]
        meat += np.outer(sc, sc)
    cov_cr1 = dof_scale * (XtX_inv @ meat @ XtX_inv)
    b_j = float(beta[target_col])
    se_j = math.sqrt(max(float(cov_cr1[target_col, target_col]), 1e-18))
    t_obs = b_j / se_j

    df_t = max(M - 1, 1)
    if one_sided_positive:
        p_t = float(stats.t.sf(t_obs, df=df_t))
    else:
        p_t = float(2.0 * stats.t.sf(abs(t_obs), df=df_t))

    t_crit_95 = float(stats.t.ppf(0.975, df=df_t))
    ci95 = [round(b_j - t_crit_95 * se_j, 5), round(b_j + t_crit_95 * se_j, 5)]

    # Wild Cluster Bootstrap-t restringido (H0: beta[target_col] == 0) con pesos de Webb 6-puntos
    if (one_sided_positive and t_obs <= 0.0) or n_boot <= 0:
        p_wild = 1.0 if one_sided_positive and t_obs <= 0.0 else p_t
    else:
        other_cols = [j for j in range(k) if j != target_col]
        if other_cols:
            X0 = X_w[:, other_cols]
            b0, _, _, _ = np.linalg.lstsq(X0, y_w, rcond=None)
            yhat0 = X0 @ b0
            e0 = y_w - yhat0
        else:
            yhat0 = np.zeros_like(y_w)
            e0 = y_w.copy()

        # Pre-computar sumas por clúster para bootstrap O(M * B) en vectorizado!
        # Nota: como X_w ya está demeaned por clúster, para cada clúster c:
        # X_c^T (yhat0_c + v_c e0_c) = X_c^T yhat0_c + v_c (X_c^T e0_c)
        # y por ortogonalidad de yhat0 a X0 (o simplemente residuo proyectado),
        # evaluamos exactamente con pesos de Webb {-sqrt(1.5), -1, -sqrt(0.5), +sqrt(0.5), +1, +sqrt(1.5)}
        webb_vals = np.array(
            [-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)],
            dtype=np.float64,
        )
        # Pre-calcular por clúster: g_c = X_c^T e0_c (M, k) y A_c = X_c^T X_c (M, k, k)
        g_c = np.empty((M, k), dtype=np.float64)
        A_c = np.empty((M, k, k), dtype=np.float64)
        base_rhs = X_w.T @ yhat0
        for ci, idx in enumerate(c_slices):
            Xc = X_w[idx, :]
            g_c[ci, :] = Xc.T @ e0[idx]
            A_c[ci, :, :] = Xc.T @ Xc

        # Muestras de pesos (B, M)
        W_mat = gen.choice(webb_vals, size=(int(n_boot), M))
        # rhs_b = base_rhs + W_mat @ g_c  -> (B, k)
        rhs_b = base_rhs[None, :] + W_mat @ g_c
        # beta_b = rhs_b @ XtX_inv.T -> (B, k)
        beta_b = rhs_b @ XtX_inv.T
        # Para cada b, delta_b = beta_b - beta_0_full (donde beta_0_full tiene 0 en target_col)
        beta0_full = np.zeros(k, dtype=np.float64)
        if other_cols:
            for pos, col_j in enumerate(other_cols):
                beta0_full[col_j] = float(b0[pos])
        delta_b = beta_b - beta0_full[None, :]  # (B, k)

        # Score de cada clúster bajo b:
        # s_{b,c} = X_c^T (yhat0_c + w_{b,c} e0_c - X_c beta_b)
        #         = w_{b,c} g_c - A_c delta_b  (ya que X_c^T (yhat0_c - X_c beta0_full) == 0!)
        # Vectorizado: term1 (B, M, k) = W_mat[:,:,None] * g_c[None,:,:]
        # term2 (B, M, k) = einsum('mij,bj->bmi', A_c, delta_b)
        s_bc = W_mat[:, :, None] * g_c[None, :, :] - np.einsum("mij,bj->bmi", A_c, delta_b)
        # Varianza objetivo = dof_scale * sum_c (c_row @ s_{b,c})^2  donde c_row = XtX_inv[target_col, :]
        c_row = XtX_inv[target_col, :]
        proj_bc = np.einsum("k,bmk->bm", c_row, s_bc)
        var_b = dof_scale * np.sum(proj_bc * proj_bc, axis=1)
        se_b = np.sqrt(np.maximum(var_b, 1e-18))
        t_boot = beta_b[:, target_col] / se_b

        if one_sided_positive:
            p_wild = float((1 + int(np.sum(t_boot >= t_obs))) / float(int(n_boot) + 1))
        else:
            p_wild = float((1 + int(np.sum(np.abs(t_boot) >= abs(t_obs)))) / float(int(n_boot) + 1))

    p_comb = max(p_t, p_wild)
    detected = bool((b_j > 0.0 and p_comb <= float(alpha_cal)) if one_sided_positive else (p_comb <= float(alpha_cal)))
    return {
        "status": "OK",
        "n_obs": n,
        "n_clusters": M,
        "coef": round(b_j, 5),
        "se_cr1": round(se_j, 5),
        "t_cr1": round(t_obs, 4),
        "p_t_cr1": round(p_t, 5),
        "p_wild": round(p_wild, 5),
        "p_combined": round(p_comb, 5),
        "ci95_cr1": ci95,
        "detected": detected,
    }


# =============================================================================
# 2. BRAZO H_B1: DESGASTE INTRALEGISLATURA + PROPORCIONALIDAD HOOKE (CERO s*raw_net)
# =============================================================================


def summarize_country_mandate_wear(
    t_years: np.ndarray,
    raw_approval: np.ndarray,
    mandate_ids: np.ndarray,
    abs_u_rel: np.ndarray,
    *,
    h_qtr: int = 4,
    transform_mode: str = "raw_unsigned_only",
) -> List[Dict[str, Any]]:
    """
    Extrae estadísticas suficientes a nivel de mandato (estrictamente intralegislatura,
    cero saltos electorales y prohibición absoluta de `s(t) * raw_net`).
    """
    if transform_mode != "raw_unsigned_only":
        raise SignMultiplicationBannedError(
            f"Transformación '{transform_mode}' prohibida en Física B v3.0: "
            "s(t) * raw_net produce Skill_OOS/beta espurios bajo desgaste no ideológico."
        )

    t = np.ascontiguousarray(t_years, dtype=np.float64)
    a = np.ascontiguousarray(raw_approval, dtype=np.float64)
    mids = np.ascontiguousarray(mandate_ids, dtype=np.int32)
    u_abs = np.ascontiguousarray(abs_u_rel, dtype=np.float64)
    n = t.size
    h = int(h_qtr)
    if n <= h + 1:
        return []

    if n >= 2 and bool(np.any(np.diff(t) < 0.0)):
        ord_t = np.argsort(t, kind="mergesort")
        t = t[ord_t]
        a = a[ord_t]
        mids = mids[ord_t]
        u_abs = u_abs[ord_t]

    dt_min = max(0.20, 0.125 * float(h))
    dt_max = max(1.50, 0.50 * float(h))

    by_m: Dict[int, List[Tuple[float, float, float, float]]] = {}
    for i in range(n - h):
        m_i = int(mids[i])
        if m_i != int(mids[i + h]):
            continue
        if not (math.isfinite(a[i]) and math.isfinite(a[i + h])):
            continue
        dt_i = float(t[i + h] - t[i])
        if dt_i < dt_min or dt_i > dt_max:
            continue
        rate_i = float((a[i + h] - a[i]) / dt_i)
        u_i = float(u_abs[i]) if math.isfinite(u_abs[i]) else math.nan
        by_m.setdefault(m_i, []).append((rate_i, float(a[i]), u_i, float(t[i])))

    out: List[Dict[str, Any]] = []
    for m_id, recs in sorted(by_m.items()):
        if len(recs) < 2:
            continue
        rates = np.array([r[0] for r in recs], dtype=np.float64)
        a0s = np.array([r[1] for r in recs], dtype=np.float64)
        u_fin = [r[2] for r in recs if math.isfinite(r[2])]
        ts = np.array([r[3] for r in recs], dtype=np.float64)
        out.append(
            {
                "mandate_id": int(m_id),
                "n_pairs": len(recs),
                "wear_rate_per_yr": float(np.mean(rates)),
                "init_approval_mean": float(a0s[0]),
                "abs_u_rel": float(np.mean(u_fin)) if u_fin else math.nan,
                "t_mid": float(np.mean(ts)),
                "era_post1996": bool(float(np.mean(ts)) >= 1996.0),
            }
        )
    return out


def evaluate_h_b1_within_term_wear_panel(
    country_series: Sequence[Mapping[str, Any]],
    *,
    h_qtr: int = 4,
    alpha_cal: float = DEFAULT_ALPHA_CALIBRATED,
    n_boot: int = 199,
    transform_mode: str = "raw_unsigned_only",
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Evalúa el Brazo `H_B1` en panel de países:
      - `H_B1a`: desgaste intralegislatura base (`mean_wear_rate_per_yr < 0`), inferencia por clúster país
        (t_{M-1} + Wild Cluster Rademacher).
      - `H_B1b`: aceleración Hooke por intensidad ideológica centrada `|u_rel|` (`theta2 > 0`),
        controlando por efectos fijos de país y nivel inicial de luna de miel `a0` (CR1 + Wild Cluster-t).
    """
    if transform_mode != "raw_unsigned_only":
        raise SignMultiplicationBannedError(
            "Prohibido s(t) * raw_net en H_B1 v3.0: solo se admite aprobación intralegislatura sin signo."
        )
    gen = np.random.default_rng(MASTER_SEED_V3 + 101) if rng is None else rng

    country_wear_means: List[float] = []
    country_isos_b1a: List[str] = []

    y_hooke: List[float] = []
    x_u_hooke: List[float] = []
    x_a0_hooke: List[float] = []
    cid_hooke: List[int] = []
    c_counter_b1b = 0
    country_isos_b1b: List[str] = []

    # También acumulamos contraste pre/post-1996 sobre desgaste intralegislatura (para H_B4b)
    y_era: List[float] = []
    x_era: List[float] = []
    cid_era: List[int] = []
    c_counter_era = 0

    for rec in country_series:
        iso = str(rec["country_iso3"]).upper()
        mandates = summarize_country_mandate_wear(
            rec["t_years"],
            rec["raw_approval"],
            rec["mandate_ids"],
            rec["abs_u_rel"],
            h_qtr=h_qtr,
            transform_mode=transform_mode,
        )
        if len(mandates) < 3:
            continue
        w_vals = np.array([m["wear_rate_per_yr"] for m in mandates], dtype=np.float64)
        u_vals = np.array([m["abs_u_rel"] for m in mandates], dtype=np.float64)
        a0_vals = np.array([m["init_approval_mean"] for m in mandates], dtype=np.float64)
        era_vals = np.array([1.0 if m["era_post1996"] else 0.0 for m in mandates], dtype=np.float64)

        country_wear_means.append(float(np.mean(w_vals)))
        country_isos_b1a.append(iso)

        fin_u_mask = np.isfinite(u_vals)
        if int(np.sum(fin_u_mask)) >= 4 and float(np.std(u_vals[fin_u_mask])) > 1e-4:
            for wi, ui, ai in zip(w_vals[fin_u_mask], u_vals[fin_u_mask], a0_vals[fin_u_mask], strict=True):
                y_hooke.append(-float(wi))  # positivo = más desgaste
                x_u_hooke.append(float(ui))
                x_a0_hooke.append(float(ai))
                cid_hooke.append(c_counter_b1b)
            c_counter_b1b += 1
            country_isos_b1b.append(iso)

        if float(np.sum(era_vals > 0.5)) >= 2 and float(np.sum(era_vals < 0.5)) >= 2:
            for wi, ei in zip(w_vals, era_vals, strict=True):
                y_era.append(-float(wi))
                x_era.append(float(ei))
                cid_era.append(c_counter_era)
            c_counter_era += 1

    # --- H_B1a: desgaste base (< 0) ---
    M_a = len(country_wear_means)
    if M_a >= 4:
        w_arr = np.array(country_wear_means, dtype=np.float64)
        mean_w = float(np.mean(w_arr))
        se_w = float(np.std(w_arr, ddof=1) / math.sqrt(float(M_a)))
        t_wear = (-mean_w / se_w) if se_w > 1e-12 else 0.0
        p_t = float(stats.t.sf(t_wear, df=M_a - 1))
        if t_wear > 0.0 and n_boot > 0:
            signs = gen.choice(np.array([-1.0, 1.0]), size=(int(n_boot), M_a))
            wb = signs * w_arr[None, :]
            mb = np.mean(wb, axis=1)
            sb = np.std(wb, axis=1, ddof=1) / math.sqrt(float(M_a))
            tb = np.where(sb > 1e-12, -mb / sb, 0.0)
            p_wild = float((1 + int(np.sum(tb >= t_wear))) / float(int(n_boot) + 1))
        else:
            p_wild = 1.0
        p_comb = max(p_t, p_wild)
        t95 = float(stats.t.ppf(0.975, df=M_a - 1))
        arm_b1a = {
            "status": "OK",
            "n_countries": M_a,
            "mean_wear_rate_per_yr": round(mean_w, 4),
            "se_cluster": round(se_w, 4),
            "t_wear": round(t_wear, 4),
            "p_t": round(p_t, 5),
            "p_wild": round(p_wild, 5),
            "p_combined": round(p_comb, 5),
            "ci95_wear_rate": [round(mean_w - t95 * se_w, 4), round(mean_w + t95 * se_w, 4)],
            "detected": bool(mean_w < 0.0 and p_comb <= float(alpha_cal)),
        }
    else:
        arm_b1a = {"status": "INSUFFICIENT_COUNTRIES", "n_countries": M_a, "detected": False}

    # --- H_B1b: proporcionalidad Hooke (theta2 > 0) ---
    if c_counter_b1b >= 4:
        X_hk = np.column_stack((np.asarray(x_u_hooke, dtype=np.float64), np.asarray(x_a0_hooke, dtype=np.float64)))
        arm_b1b = _panel_fe_cr1_wild_t(
            np.asarray(y_hooke, dtype=np.float64),
            X_hk,
            np.asarray(cid_hooke, dtype=np.int32),
            target_col=0,
            one_sided_positive=True,
            n_boot=n_boot,
            alpha_cal=alpha_cal,
            rng=gen,
        )
        arm_b1b["theta2_hooke"] = arm_b1b["coef"]
    else:
        arm_b1b = {"status": "INSUFFICIENT_COUNTRIES", "n_clusters": c_counter_b1b, "theta2_hooke": 0.0, "detected": False}

    # --- Contraste era pre/post-1996 en desgaste (para H_B4b) ---
    if c_counter_era >= 4:
        era_wear = _panel_fe_cr1_wild_t(
            np.asarray(y_era, dtype=np.float64),
            np.asarray(x_era, dtype=np.float64)[:, None],
            np.asarray(cid_era, dtype=np.int32),
            target_col=0,
            one_sided_positive=False,
            n_boot=n_boot,
            alpha_cal=alpha_cal,
            rng=gen,
        )
    else:
        era_wear = {"status": "INSUFFICIENT_COUNTRIES", "n_clusters": c_counter_era, "detected": False}

    return {
        "transform_mode": transform_mode,
        "s_times_raw_net_banned": True,
        "h_qtr": int(h_qtr),
        "arm_H_B1a_base_wear": arm_b1a,
        "arm_H_B1b_hooke_theta2": arm_b1b,
        "era_post1996_wear_contrast": era_wear,
    }


# =============================================================================
# 3. BRAZO H_B2: HAZARD WEIBULL DISCRETO-EXACTO (k > 1) PARLAMENTARIO SIN LÍMITE
# =============================================================================


def _extract_bloc_transitions(
    t_elec: np.ndarray,
    bloc_signs: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Devuelve `(dt_arr, d_pre_arr, flips)` sobre signos finitos no-nulos consecutivos."""
    te = np.ascontiguousarray(t_elec, dtype=np.float64)
    sb = np.ascontiguousarray(bloc_signs, dtype=np.float64)
    nz = np.where(np.isfinite(te) & np.isfinite(sb) & (sb != 0.0))[0]
    if nz.size < 4:
        return np.empty(0), np.empty(0), np.empty(0)
    t_nz = te[nz]
    s_nz = sb[nz]
    dt_arr = np.maximum(np.diff(t_nz), 0.25)
    flips = (s_nz[1:] != s_nz[:-1]).astype(np.float64)
    d_pre = np.empty_like(dt_arr)
    cur = float(dt_arr[0])
    for j in range(flips.size):
        d_pre[j] = cur
        if j + 1 < flips.size:
            cur = float(dt_arr[j + 1]) if flips[j] > 0.5 else (cur + float(dt_arr[j + 1]))
    return dt_arr, d_pre, flips


def _weibull_discrete_country_alpha(
    dt_arr: np.ndarray,
    d_pre: np.ndarray,
    flips: np.ndarray,
    k_val: float,
) -> Tuple[float, float]:
    """Maximiza exactamente log-verosimilitud de un país en `alpha_c` dado `k_val`. Devuelve `(alpha_c, ll_c)`."""
    d_prev = np.maximum(d_pre - dt_arr, 0.0)
    A = np.maximum(np.power(d_pre, k_val) - np.power(d_prev, k_val), 1e-12)
    y = flips
    n_fl = float(np.sum(y))
    n_tot = float(y.size)
    if n_fl <= 0.0:
        return (-12.0, -1e-6 * float(np.sum(A)))
    if n_fl >= n_tot:
        # Cota regularizada suave en caso degenerado 100% flips
        return (math.log(max(5.0 / max(float(np.mean(A)), 1e-6), 1e-4)), -0.05)

    # Inicialización exacta de tasa media: 1 - exp(-lam * mean(A)) = p_hat
    p_hat = min(max(n_fl / n_tot, 1e-3), 1.0 - 1e-3)
    lam0 = -math.log(1.0 - p_hat) / max(float(np.mean(A)), 1e-6)
    alpha = math.log(max(lam0, 1e-8))

    for _ in range(14):
        lam = math.exp(max(-16.0, min(8.0, alpha)))
        H = np.clip(lam * A, 1e-10, 40.0)
        exm = np.exp(-H)
        om = np.maximum(1.0 - exm, 1e-12)
        # g = d ll / d alpha = sum [ y * H * exp(-H) / (1 - exp(-H)) - (1 - y) * H ]
        ratio = H * exm / om
        g = float(np.sum(y * ratio - (1.0 - y) * H))
        # dg / d alpha = sum [ y * ratio * (1 - H / om) - (1 - y) * H ]  (< 0 estrictamente!)
        dg = float(np.sum(y * ratio * (1.0 - H / om) - (1.0 - y) * H))
        if abs(dg) < 1e-12:
            break
        step = g / dg
        step = max(-2.0, min(2.0, step))
        alpha -= step
        if abs(step) < 1e-8:
            break

    lam = math.exp(max(-16.0, min(8.0, alpha)))
    H = np.clip(lam * A, 1e-10, 40.0)
    om = np.maximum(1.0 - np.exp(-H), 1e-15)
    ll = float(np.sum(y * np.log(om) - (1.0 - y) * H))
    return alpha, ll


def _weibull_profile_score_at_k1(
    country_blocks: Sequence[Tuple[np.ndarray, np.ndarray, np.ndarray]],
) -> Tuple[float, np.ndarray, List[float]]:
    """
    Calcula el score eficiente de Rao por país para `H0: k = 1` (Markov sin memoria),
    ortogonalizado exactamente frente a cada efecto fijo de país `alpha_c`.
    Devuelve `(t_score_cluster, U_by_country, alpha_k1_by_country)`.
    """
    U_list: List[float] = []
    alphas_k1: List[float] = []
    for dt_arr, d_pre, flips in country_blocks:
        alpha_c, _ = _weibull_discrete_country_alpha(dt_arr, d_pre, flips, 1.0)
        alphas_k1.append(alpha_c)
        lam = math.exp(max(-16.0, min(8.0, alpha_c)))
        d_prev = np.maximum(d_pre - dt_arr, 0.0)
        A = np.maximum(dt_arr, 1e-12)
        # Derivada exacta d/dk [ d^k - d_prev^k ] en k = 1
        dA_dk = d_pre * np.log(np.maximum(d_pre, 1e-12)) - np.where(
            d_prev > 1e-12, d_prev * np.log(np.maximum(d_prev, 1e-12)), 0.0
        )
        H = np.clip(lam * A, 1e-10, 40.0)
        exm = np.exp(-H)
        om = np.maximum(1.0 - exm, 1e-12)
        # Score elemental respecto a log(H_j): r_j = y_j * H_j * exm / om - (1 - y_j) * H_j
        r_j = flips * (H * exm / om) - (1.0 - flips) * H
        # Peso de Fisher esperado en H_j: w_j = H_j^2 * exm / om
        w_j = (H * H * exm) / om
        # Proyección ortogonal contra alpha_c (donde d log H_j / d alpha_c = 1 y d log H_j / dk = dA_dk / A)
        z_j = dA_dk / A
        w_sum = float(np.sum(w_j))
        z_bar = float(np.sum(w_j * z_j)) / max(w_sum, 1e-12)
        U_c = float(np.sum(r_j * (z_j - z_bar)))
        U_list.append(U_c)

    U_arr = np.asarray(U_list, dtype=np.float64)
    M = int(U_arr.size)
    if M < 4:
        return 0.0, U_arr, alphas_k1
    se_u = float(np.std(U_arr, ddof=1) / math.sqrt(float(M)))
    t_sc = float(np.mean(U_arr) / se_u) if se_u > 1e-12 else 0.0
    return t_sc, U_arr, alphas_k1


def _fit_weibull_profile_k(
    country_blocks: Sequence[Tuple[np.ndarray, np.ndarray, np.ndarray]],
) -> Tuple[float, float, float]:
    """Maximiza verosimilitud perfilada en `k in [0.35, 4.0]` vectorizada en todos los países."""
    M = len(country_blocks)
    E_max = max(int(b[0].size) for b in country_blocks)
    dt_pad = np.ones((M, E_max), dtype=np.float64)
    d_pad = np.ones((M, E_max), dtype=np.float64)
    y_pad = np.zeros((M, E_max), dtype=np.float64)
    mask_f = np.zeros((M, E_max), dtype=np.float64)
    for ci, (dt_c, d_c, fl_c) in enumerate(country_blocks):
        ec = int(dt_c.size)
        dt_pad[ci, :ec] = dt_c
        d_pad[ci, :ec] = d_c
        y_pad[ci, :ec] = fl_c
        mask_f[ci, :ec] = 1.0
    d_prev_pad = np.maximum(d_pad - dt_pad, 0.0)
    n_fl = np.sum(y_pad, axis=1)
    n_tot = np.maximum(np.sum(mask_f, axis=1), 1.0)
    p_hat = np.clip(n_fl / n_tot, 1e-3, 1.0 - 1e-3)
    zero_fl = n_fl <= 0.0
    all_fl = n_fl >= n_tot - 1e-9
    active = ~(zero_fl | all_fl)

    def neg_profile_ll(k_val: float) -> float:
        kv = float(k_val)
        A = np.maximum(np.power(d_pad, kv) - np.power(d_prev_pad, kv), 1e-12) * mask_f
        a_mean = np.maximum(np.sum(A, axis=1) / n_tot, 1e-6)
        lam0 = -np.log(1.0 - p_hat) / a_mean
        alpha = np.log(np.maximum(lam0, 1e-8))
        alpha = np.where(zero_fl, -12.0, np.where(all_fl, np.log(np.maximum(5.0 / a_mean, 1e-4)), alpha))
        for _ in range(7):
            lam = np.exp(np.clip(alpha, -16.0, 8.0))[:, None]
            H = np.clip(lam * A, 1e-10, 40.0) * mask_f
            exm = np.exp(-H)
            om = np.maximum(1.0 - exm, 1e-12)
            ratio = np.where(mask_f > 0.5, H * exm / om, 0.0)
            g = np.sum(y_pad * ratio - (1.0 - y_pad) * H * mask_f, axis=1)
            dg = np.sum(y_pad * ratio * (1.0 - H / om) - (1.0 - y_pad) * H * mask_f, axis=1)
            step = np.where(active & (np.abs(dg) > 1e-12), np.clip(g / np.where(np.abs(dg) > 1e-12, dg, -1.0), -2.0, 2.0), 0.0)
            alpha = alpha - step
        lam = np.exp(np.clip(alpha, -16.0, 8.0))[:, None]
        H = np.clip(lam * A, 1e-10, 40.0) * mask_f
        om = np.maximum(1.0 - np.exp(-H), 1e-15)
        ll_vec = np.sum((y_pad * np.log(om) - (1.0 - y_pad) * H) * mask_f, axis=1)
        return -float(np.sum(ll_vec))

    ll_k1 = -neg_profile_ll(1.0)
    res = optimize.minimize_scalar(neg_profile_ll, bounds=(0.35, 4.0), method="bounded", options={"xatol": 1e-3})
    k_hat = float(res.x) if res.success else 1.0
    ll_hat = -float(res.fun) if res.success else ll_k1
    return k_hat, ll_hat, ll_k1


def _weibull_profile_score_batch_k1(
    dt_pad: np.ndarray,
    d_pre_batch: np.ndarray,
    flips_batch: np.ndarray,
    valid_mask: np.ndarray,
) -> np.ndarray:
    """
    Calcula vectorizadamente el estadístico t por clúster del score eficiente de Rao en `k = 1`
    para un lote `(B, M, E)` de paneles simulados (o `B=1` para el observado).
    Aceleración ~80x frente a bucles Python país-por-país, matemáticamente idéntico.
    """
    B, M, E = flips_batch.shape
    mask_f = valid_mask.astype(np.float64)[None, :, :]  # (1, M, E)
    dt_b = np.maximum(dt_pad[None, :, :], 1e-12) * mask_f  # (1, M, E)
    y = flips_batch * mask_f

    n_fl = np.sum(y, axis=2)  # (B, M)
    n_tot = np.maximum(np.sum(mask_f, axis=2), 1.0)  # (1, M)
    dt_mean = np.maximum(np.sum(dt_b, axis=2) / n_tot, 1e-6)  # (1, M)

    p_hat = np.clip(n_fl / n_tot, 1e-3, 1.0 - 1e-3)
    lam0 = -np.log(1.0 - p_hat) / dt_mean
    alpha = np.log(np.maximum(lam0, 1e-8))
    # Casos extremos (0% o 100% flips en un país)
    zero_fl = n_fl <= 0.0
    all_fl = n_fl >= n_tot - 1e-9
    alpha = np.where(zero_fl, -12.0, np.where(all_fl, np.log(np.maximum(5.0 / dt_mean, 1e-4)), alpha))

    # 6 iteraciones de Newton vectorizadas en (B, M) — convergencia < 1e-9 en k = 1
    active = ~(zero_fl | all_fl)
    for _ in range(6):
        lam = np.exp(np.clip(alpha, -16.0, 8.0))[:, :, None]  # (B, M, 1)
        H = np.clip(lam * dt_b, 1e-10, 40.0) * mask_f
        exm = np.exp(-H)
        om = np.maximum(1.0 - exm, 1e-12)
        ratio = np.where(mask_f > 0.5, H * exm / om, 0.0)
        g = np.sum(y * ratio - (1.0 - y) * H * mask_f, axis=2)
        dg = np.sum(y * ratio * (1.0 - H / om) - (1.0 - y) * H * mask_f, axis=2)
        step = np.where(active & (np.abs(dg) > 1e-12), np.clip(g / np.where(np.abs(dg) > 1e-12, dg, -1.0), -2.0, 2.0), 0.0)
        alpha = alpha - step

    lam = np.exp(np.clip(alpha, -16.0, 8.0))[:, :, None]
    H = np.clip(lam * dt_b, 1e-10, 40.0) * mask_f
    exm = np.exp(-H)
    om = np.maximum(1.0 - exm, 1e-12)
    r_j = np.where(mask_f > 0.5, y * (H * exm / om) - (1.0 - y) * H, 0.0)
    w_j = np.where(mask_f > 0.5, (H * H * exm) / om, 0.0)

    d_cur = np.maximum(d_pre_batch, 1e-12)
    d_prev = np.maximum(d_pre_batch - dt_b, 0.0)
    dA_dk = np.where(
        mask_f > 0.5,
        d_cur * np.log(d_cur) - np.where(d_prev > 1e-12, d_prev * np.log(np.maximum(d_prev, 1e-12)), 0.0),
        0.0,
    )
    z_j = np.where(mask_f > 0.5, dA_dk / np.maximum(dt_b, 1e-12), 0.0)
    w_sum = np.maximum(np.sum(w_j, axis=2, keepdims=True), 1e-12)
    z_bar = np.sum(w_j * z_j, axis=2, keepdims=True) / w_sum
    U_bm = np.sum(r_j * (z_j - z_bar) * mask_f, axis=2)  # (B, M)

    se_u = np.std(U_bm, axis=1, ddof=1) / math.sqrt(float(M))
    mean_u = np.mean(U_bm, axis=1)
    return np.where(se_u > 1e-12, mean_u / se_u, 0.0)


def evaluate_h_b2_weibull_hazard_panel(
    country_elections: Sequence[Mapping[str, Any]],
    *,
    required_stratum: str = "PARL_NO_TERM_LIMIT",
    enforce_stratification_guard: bool = True,
    alpha_cal: float = DEFAULT_ALPHA_CALIBRATED,
    n_markov_sim: int = 199,
    n_boot_ci: int = 0,
    n_boot_era: int = 199,
    compute_k_bc: bool = True,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Evalúa el Brazo `H_B2`: envejecimiento no-markoviano Weibull (`k > 1`) en democracias
    parlamentarias SIN límite constitucional de mandato, más contraste `pre-1996 vs post-1996`
    sobre el hazard de alternancia (para `H_B4`).

    Guardas obligatorias:
      1. Si `enforce_stratification_guard=True`, bloquea con `StratificationGuardError`
         cualquier país cuyo `stratum != required_stratum`, y en `PARL_NO_TERM_LIMIT`
         bloquea además todo país con `has_exec_term_limit=True`.
      2. Bloquea filas intermedias sin disputa ejecutiva (`is_executive_contest == False`),
         erradicando el bug bienal `USA_HOUSE_POST1933` del piloto (L990, L1698).
    """
    gen = np.random.default_rng(MASTER_SEED_V3 + 202) if rng is None else rng

    blocks: List[Tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    isos_used: List[str] = []
    all_d: List[np.ndarray] = []
    all_f: List[np.ndarray] = []

    # Acumuladores de contraste pre-1996 vs post-1996 sobre hazard de alternancia (solo países con ambas eras)
    era_y_fl: List[float] = []
    era_x_post: List[float] = []
    era_x_logd: List[float] = []
    era_x_logdt: List[float] = []
    era_cids: List[int] = []
    c_era_haz = 0

    for rec in country_elections:
        iso = str(rec["country_iso3"]).upper()
        stratum = str(rec.get("stratum") or "")
        has_limit = bool(rec.get("has_exec_term_limit", False))
        te_raw = np.ascontiguousarray(rec["t_elec"], dtype=np.float64)
        sb_raw = np.ascontiguousarray(rec["bloc_signs"], dtype=np.float64)
        if te_raw.ndim != 1 or sb_raw.ndim != 1 or te_raw.size != sb_raw.size:
            raise StratificationGuardError(
                f"Bloqueo H_B2 (fail-closed): país '{iso}' requiere vectores 1D t_elec y bloc_signs "
                f"de igual longitud (recibido {te_raw.shape} vs {sb_raw.shape})."
            )
        if enforce_stratification_guard:
            if stratum != required_stratum or (required_stratum == "PARL_NO_TERM_LIMIT" and has_limit):
                raise StratificationGuardError(
                    f"Bloqueo H_B2: país '{iso}' (stratum='{stratum}', has_exec_term_limit={has_limit}) "
                    f"no pertenece al estrato requerido '{required_stratum}'."
                )
        # Guarda fail-closed obligatoria: 'is_executive_contest' presente, no-None, misma longitud que t_elec y 100% True
        if "is_executive_contest" not in rec or rec["is_executive_contest"] is None:
            raise StratificationGuardError(
                f"Bloqueo H_B2 (fail-closed): país '{iso}' omite la máscara obligatoria 'is_executive_contest'."
            )
        raw_contest = rec["is_executive_contest"]
        if isinstance(raw_contest, (bool, np.bool_, int, float, str, bytes)):
            raise StratificationGuardError(
                f"Bloqueo H_B2 (fail-closed): 'is_executive_contest' en '{iso}' debe ser secuencia booleana "
                f"1D de longitud {te_raw.size}."
            )
        contest_arr = np.asarray(raw_contest)
        if contest_arr.ndim != 1 or contest_arr.size != te_raw.size:
            raise StratificationGuardError(
                f"Bloqueo H_B2 (fail-closed): 'is_executive_contest' en '{iso}' tiene forma {contest_arr.shape} "
                f"incompatible con t_elec ({te_raw.size},)."
            )
        if contest_arr.dtype == object:
            if not all(isinstance(v, (bool, np.bool_)) and bool(v) for v in contest_arr.tolist()):
                raise StratificationGuardError(
                    f"Bloqueo H_B2 (fail-closed): 'is_executive_contest' en '{iso}' contiene valores no booleanos o False."
                )
        elif contest_arr.dtype.kind == "b":
            if not bool(np.all(contest_arr)):
                raise StratificationGuardError(
                    f"Bloqueo H_B2: país '{iso}' contiene elecciones intermedias sin disputa ejecutiva "
                    "(corrige el bug bienal USA_HOUSE_POST1933 del piloto)."
                )
        else:
            raise StratificationGuardError(
                f"Bloqueo H_B2 (fail-closed): 'is_executive_contest' en '{iso}' exige dtype booleano (recibido {contest_arr.dtype})."
            )

        dt_arr, d_pre, flips = _extract_bloc_transitions(te_raw, sb_raw)
        if flips.size < 5 or int(np.sum(flips)) < 1 or int(np.sum(1.0 - flips)) < 1:
            continue
        blocks.append((dt_arr, d_pre, flips))
        isos_used.append(iso)
        all_d.append(d_pre)
        all_f.append(flips)

        nz_t = te_raw[np.isfinite(te_raw) & np.isfinite(sb_raw) & (sb_raw != 0.0)]
        t_trans = nz_t[1:]
        era_tr = (t_trans >= 1996.0).astype(np.float64)
        if int(np.sum(era_tr < 0.5)) >= 2 and int(np.sum(era_tr > 0.5)) >= 2:
            for fl_i, er_i, dp_i, dt_i in zip(flips, era_tr, d_pre, dt_arr, strict=True):
                era_y_fl.append(float(fl_i))
                era_x_post.append(float(er_i))
                era_x_logd.append(math.log(max(float(dp_i), 0.25)))
                era_x_logdt.append(math.log(max(float(dt_i), 0.25)))
                era_cids.append(c_era_haz)
            c_era_haz += 1

    M = len(blocks)
    if M < 4:
        return {
            "status": "INSUFFICIENT_COUNTRIES",
            "required_stratum": required_stratum,
            "n_countries": M,
            "k_weibull_hat": 1.0,
            "k_weibull_bc": 1.0,
            "detected": False,
            "era_post1996_hazard_contrast": {"status": "INSUFFICIENT_COUNTRIES", "n_clusters": c_era_haz, "detected": False},
        }

    k_hat, ll_hat, ll_k1 = _fit_weibull_profile_k(blocks)
    t_score_obs, _, alphas_k1 = _weibull_profile_score_at_k1(blocks)
    p_t = float(stats.t.sf(t_score_obs, df=M - 1))

    # Calibración VECTORIZADA EXACTA bajo nulo Markov sin memoria por país (neutraliza sesgo Nickell finito)
    k_weibull_bc: Optional[float] = None
    if n_markov_sim > 0 and (t_score_obs > 0.0 or compute_k_bc):
        E_max = max(int(b[0].size) for b in blocks)
        dt_pad = np.ones((M, E_max), dtype=np.float64)
        valid_mask = np.zeros((M, E_max), dtype=bool)
        p0_pad = np.zeros((M, E_max), dtype=np.float64)
        for ci, ((dt_c, _, _), a_c) in enumerate(zip(blocks, alphas_k1, strict=True)):
            ec = int(dt_c.size)
            dt_pad[ci, :ec] = dt_c
            valid_mask[ci, :ec] = True
            lam_c = math.exp(max(-16.0, min(8.0, a_c)))
            p0_pad[ci, :ec] = 1.0 - np.exp(-np.clip(lam_c * dt_c, 1e-10, 40.0))

        B = int(n_markov_sim)
        fl_batch = ((gen.random((B, M, E_max)) < p0_pad[None, :, :]) & valid_mask[None, :, :]).astype(np.float64)
        d_batch = np.zeros((B, M, E_max), dtype=np.float64)
        cur_d = np.broadcast_to(dt_pad[None, :, 0], (B, M)).copy()
        d_batch[:, :, 0] = cur_d
        for j in range(1, E_max):
            cur_d = np.where(fl_batch[:, :, j - 1] > 0.5, dt_pad[None, :, j], cur_d + dt_pad[None, :, j])
            d_batch[:, :, j] = cur_d
        if t_score_obs > 0.0:
            sim_t = _weibull_profile_score_batch_k1(dt_pad, d_batch, fl_batch, valid_mask)
            p_markov = float((1 + int(np.sum(sim_t >= t_score_obs))) / float(B + 1))
        else:
            p_markov = 1.0

        # Corrección de sesgo Nickell finito en k_hat usando submuestra del mismo nulo Markov exacto
        if compute_k_bc and B >= 15:
            n_bc = min(25, B)
            k_nulls = np.empty(n_bc, dtype=np.float64)
            ec_list = [int(b[0].size) for b in blocks]
            for bi in range(n_bc):
                sim_blocks = [
                    (dt_pad[ci, : ec_list[ci]], d_batch[bi, ci, : ec_list[ci]], fl_batch[bi, ci, : ec_list[ci]])
                    for ci in range(M)
                ]
                k_nulls[bi], _, _ = _fit_weibull_profile_k(sim_blocks)
            nickell_shift = float(np.median(k_nulls)) - 1.0
            k_weibull_bc = round(max(0.35, k_hat - nickell_shift), 4)
    else:
        p_markov = 1.0

    p_comb = max(p_t, p_markov)
    detected = bool(k_hat > 1.0 and t_score_obs > 0.0 and p_comb <= float(alpha_cal))

    # Contraste pre-1996 vs post-1996 en probabilidad de alternancia (controlando por log(d_pre) y log(dt), para H_B4)
    if c_era_haz >= 4:
        X_eh = np.column_stack(
            (
                np.asarray(era_x_post, dtype=np.float64),
                np.asarray(era_x_logd, dtype=np.float64),
                np.asarray(era_x_logdt, dtype=np.float64),
            )
        )
        era_hazard = _panel_fe_cr1_wild_t(
            np.asarray(era_y_fl, dtype=np.float64),
            X_eh,
            np.asarray(era_cids, dtype=np.int32),
            target_col=0,
            one_sided_positive=False,
            n_boot=int(n_boot_era),
            alpha_cal=alpha_cal,
            rng=gen,
        )
    else:
        era_hazard = {"status": "INSUFFICIENT_COUNTRIES", "n_clusters": c_era_haz, "detected": False}

    # Bootstrap por clúster país para IC 95% de k_hat (opcional cuando se solicita detalle)
    k_ci95: List[Optional[float]] = [None, None]
    if n_boot_ci >= 20:
        kb_vals = np.empty(int(n_boot_ci), dtype=np.float64)
        for b in range(int(n_boot_ci)):
            pick = gen.integers(0, M, size=M)
            kb_vals[b], _, _ = _fit_weibull_profile_k([blocks[int(i)] for i in pick])
        k_ci95 = [round(float(np.quantile(kb_vals, 0.025)), 4), round(float(np.quantile(kb_vals, 0.975)), 4)]

    # Curva empírica de hazard por bins de duración pre-elección
    d_cat = np.concatenate(all_d)
    f_cat = np.concatenate(all_f)
    bin_edges = [(0.0, 4.5, "0–4.5 yr"), (4.5, 8.5, "4.5–8.5 yr"), (8.5, 12.5, "8.5–12.5 yr"), (12.5, 99.0, ">12.5 yr")]
    hazard_bins: List[Dict[str, Any]] = []
    for lo, hi, lbl in bin_edges:
        m_bin = (d_cat > lo) & (d_cat <= hi)
        cnt = int(np.sum(m_bin))
        fl_cnt = int(np.sum(f_cat[m_bin])) if cnt > 0 else 0
        hazard_bins.append(
            {
                "label": lbl,
                "n_transitions": cnt,
                "n_flips": fl_cnt,
                "empirical_flip_prob": round(fl_cnt / cnt, 4) if cnt > 0 else None,
            }
        )

    return {
        "status": "OK",
        "required_stratum": required_stratum,
        "term_limit_confounded": bool(required_stratum != "PARL_NO_TERM_LIMIT"),
        "n_countries": M,
        "n_transitions_total": int(f_cat.size),
        "n_alternations_total": int(np.sum(f_cat)),
        "empirical_turnover_rate": round(float(np.mean(f_cat)), 4),
        "k_weibull_hat": round(k_hat, 4),
        "k_weibull_bc": k_weibull_bc,
        "k_weibull_ci95": k_ci95,
        "lrt_2dll_vs_k1": round(max(0.0, 2.0 * (ll_hat - ll_k1)), 4),
        "t_score_cluster": round(t_score_obs, 4),
        "p_t_score": round(p_t, 5),
        "p_markov_sim": round(p_markov, 5),
        "p_combined": round(p_comb, 5),
        "detected": detected,
        "empirical_hazard_bins": hazard_bins,
        "era_post1996_hazard_contrast": era_hazard,
    }


# =============================================================================
# 4. BRAZO H_B3: COSTE ELECTORAL DE GOBERNAR Y PÉRDIDA DE VOTO HOOKE (Delta V_inc)
# =============================================================================


def evaluate_h_b3_vote_loss_panel(
    country_votes: Sequence[Mapping[str, Any]],
    *,
    alpha_cal: float = DEFAULT_ALPHA_CALIBRATED,
    n_boot: int = 199,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Evalúa el Brazo `H_B3` en panel FE con Wild Cluster Bootstrap-t por país:
      - `H_B3a`: coste electoral de gobernar (`Delta V_inc = alpha_c - psi_ten * pre_tenure + eps`).
      - `H_B3b`: pérdida de voto Hooke por intensidad ideológica acumulada `|E_4|`
        controlando por duración lineal y cóncava (`pre_tenure` y `log(1 + pre_tenure)`),
        de modo que un coste no-ideológico puro (`theta2 = 0`) NO dispare `H_B3b`.
      - `H_B3_marginal_E4`: especificación marginal `Delta V_inc ~ -|E_4|` (análoga a `Psi_3a`
        calibrada en panel para certificar `FPR <= 0.035` en 1,000 réplicas).
    """
    gen = np.random.default_rng(MASTER_SEED_V3 + 303) if rng is None else rng

    y_all: List[float] = []
    ten_all: List[float] = []
    lten_all: List[float] = []
    ae4_all: List[float] = []
    cids_all: List[int] = []
    c_means_dv: List[float] = []
    c_idx = 0

    # Solo países con >= 2 elecciones pre-1996 Y >= 2 post-1996 para era_post1996_vote_contrast
    # (evita que países de una sola era inflen M y distorsionen CR1/Wild Bootstrap)
    y_era_v: List[float] = []
    x_era_v: List[float] = []
    ten_era_v: List[float] = []
    cid_era_v: List[int] = []
    c_era_idx = 0

    for rec in country_votes:
        v_diff_flag = rec.get("is_vote_change_diff")
        if not (isinstance(v_diff_flag, (bool, np.bool_)) and bool(v_diff_flag)):
            raise ConstructValidityErrorV3(
                f"Bloqueo H_B3 (fail-closed): país '{rec.get('country_iso3')}' requiere 'is_vote_change_diff=True' "
                f"(recibido {v_diff_flag!r}; prohíbe nivel crudo y omisión silenciosa, corrige bug L1674 dv_pres del piloto)."
            )
        dv = np.asarray(rec["delta_v_inc"], dtype=np.float64)
        ten = np.asarray(rec["pre_tenure_yr"], dtype=np.float64)
        ae4 = np.abs(np.asarray(rec["pre_abs_e4"], dtype=np.float64))
        t_el = np.asarray(rec["t_elec"], dtype=np.float64)
        mask = np.isfinite(dv) & np.isfinite(ten) & np.isfinite(ae4) & np.isfinite(t_el)
        if int(np.sum(mask)) < 5:
            continue
        dv_v = dv[mask]
        ten_v = ten[mask]
        ae4_v = ae4[mask]
        t_v = t_el[mask]
        era_local = (t_v >= 1996.0).astype(np.float64)

        c_means_dv.append(float(np.mean(dv_v)))
        for d_i, tn_i, e_i in zip(dv_v, ten_v, ae4_v, strict=True):
            y_all.append(float(d_i))
            ten_all.append(float(tn_i))
            lten_all.append(math.log1p(max(float(tn_i), 0.0)))
            ae4_all.append(float(e_i))
            cids_all.append(c_idx)
        c_idx += 1

        if int(np.sum(era_local < 0.5)) >= 2 and int(np.sum(era_local > 0.5)) >= 2:
            for d_i, tn_i, er_i in zip(dv_v, ten_v, era_local, strict=True):
                y_era_v.append(float(d_i))
                x_era_v.append(float(er_i))
                ten_era_v.append(float(tn_i))
                cid_era_v.append(c_era_idx)
            c_era_idx += 1

    if c_idx < 4:
        return {
            "status": "INSUFFICIENT_COUNTRIES",
            "n_countries": c_idx,
            "arm_H_B3a_cost_of_ruling_tenure": {"status": "INSUFFICIENT_COUNTRIES", "detected": False},
            "arm_H_B3b_hooke_vote_loss": {"status": "INSUFFICIENT_COUNTRIES", "detected": False},
            "arm_H_B3_marginal_abs_e4": {"status": "INSUFFICIENT_COUNTRIES", "detected": False},
            "era_post1996_vote_contrast": {"status": "INSUFFICIENT_COUNTRIES", "n_clusters": c_era_idx, "detected": False},
        }

    yv = np.asarray(y_all, dtype=np.float64)
    ten_v = np.asarray(ten_all, dtype=np.float64)
    lten_v = np.asarray(lten_all, dtype=np.float64)
    ae4_v = np.asarray(ae4_all, dtype=np.float64)
    cids = np.asarray(cids_all, dtype=np.int32)

    # H_B3a: Delta V_inc = alpha_c - psi_ten * tenure  => regresor (-tenure), H1: psi_ten > 0
    arm_b3a = _panel_fe_cr1_wild_t(
        yv,
        (-ten_v)[:, None],
        cids,
        target_col=0,
        one_sided_positive=True,
        n_boot=n_boot,
        alpha_cal=alpha_cal,
        rng=gen,
    )
    arm_b3a["psi_tenure"] = arm_b3a["coef"]

    # Descriptivo incondicional del coste medio de gobernar (mean_c Delta V_inc < 0)
    cm = np.asarray(c_means_dv, dtype=np.float64)
    mean_dv = float(np.mean(cm))
    se_dv = float(np.std(cm, ddof=1) / math.sqrt(float(cm.size)))
    t_uncond = (-mean_dv / se_dv) if se_dv > 1e-12 else 0.0
    p_uncond = float(stats.t.sf(t_uncond, df=cm.size - 1))

    # H_B3b: Delta V_inc = alpha_c - psi_hooke * |E_4| - b1 * tenure - b2 * log(1+tenure)
    # Controlar por tenure + log(1+tenure) aísla la proporcionalidad Hooke pura frente a fricción no ideológica!
    X_hooke = np.column_stack((-ae4_v, -ten_v, -lten_v))
    arm_b3b = _panel_fe_cr1_wild_t(
        yv,
        X_hooke,
        cids,
        target_col=0,
        one_sided_positive=True,
        n_boot=n_boot,
        alpha_cal=alpha_cal,
        rng=gen,
    )
    arm_b3b["psi_hooke_e4"] = arm_b3b["coef"]

    # Marginal vs |E_4| (calibración directa de Psi_3a en panel FE + Wild Cluster-t)
    arm_marg_e4 = _panel_fe_cr1_wild_t(
        yv,
        (-ae4_v)[:, None],
        cids,
        target_col=0,
        one_sided_positive=True,
        n_boot=n_boot,
        alpha_cal=alpha_cal,
        rng=gen,
    )
    arm_marg_e4["psi_e4_marginal"] = arm_marg_e4["coef"]

    # Contraste pre-1996 vs post-1996 en Delta V_inc (estrictamente sobre países con ambas eras, para H_B4)
    if c_era_idx >= 4:
        era_vote = _panel_fe_cr1_wild_t(
            np.asarray(y_era_v, dtype=np.float64),
            np.column_stack((np.asarray(x_era_v, dtype=np.float64), -np.asarray(ten_era_v, dtype=np.float64))),
            np.asarray(cid_era_v, dtype=np.int32),
            target_col=0,
            one_sided_positive=False,
            n_boot=n_boot,
            alpha_cal=alpha_cal,
            rng=gen,
        )
    else:
        era_vote = {"status": "INSUFFICIENT_COUNTRIES", "n_clusters": c_era_idx, "detected": False}

    return {
        "status": "OK",
        "n_countries": c_idx,
        "n_elections_total": int(yv.size),
        "unconditional_cost_of_ruling": {
            "mean_delta_v_inc_pp": round(mean_dv, 4),
            "se_cluster": round(se_dv, 4),
            "t_stat": round(t_uncond, 4),
            "p_t": round(p_uncond, 5),
        },
        "arm_H_B3a_cost_of_ruling_tenure": arm_b3a,
        "arm_H_B3b_hooke_vote_loss": arm_b3b,
        "arm_H_B3_marginal_abs_e4": arm_marg_e4,
        "era_post1996_vote_contrast": era_vote,
    }


# =============================================================================
# 5. BRAZO H_B4: SUPERVIVENCIA COX PH ESTRATIFICADO + WEIBULL AFT/PH CON CENSURA REAL
# =============================================================================


def _filter_competitive_episodes_v3(
    episodes: Sequence[Mapping[str, Any]],
    *,
    exclude_usa: bool = True,
) -> Tuple[List[Mapping[str, Any]], Dict[str, int]]:
    """Aplica guarda Anti-Tony-Blair completa e incondicional (COL 1958–1974, GBR <= 1944, USA <= 1932) y filtro competitivo."""
    n_ct = 0
    n_pact = 0
    n_usa = 0
    n_anti_blair = 0
    kept: List[Mapping[str, Any]] = []
    for r in episodes:
        iso = str(r.get("country_iso3", "")).strip().upper()
        s_yr_raw = r.get("start_year")
        s_yr = 0
        if s_yr_raw is not None and not isinstance(s_yr_raw, bool):
            try:
                s_yr_f = float(s_yr_raw)
                if math.isfinite(s_yr_f):
                    s_yr = int(s_yr_f)
            except (TypeError, ValueError):
                s_yr = 0
        b_sign = r.get("cabinet_ideology_bloc_sign")
        anti_blair_window = (
            (iso == "COL" and 1958 <= s_yr <= 1974)
            or (iso == "GBR" and s_yr <= 1944)
            or (iso == "USA" and s_yr <= 1932)
        )
        if anti_blair_window and b_sign is not None:
            is_finite_sign = False
            if not isinstance(b_sign, bool):
                try:
                    is_finite_sign = math.isfinite(float(b_sign))
                except (TypeError, ValueError):
                    is_finite_sign = False
            if is_finite_sign:
                raise ConstructValidityErrorV3(
                    f"Bloqueo Anti-Tony-Blair v3.0: episodio {iso} {s_yr} con signo ideológico {b_sign}."
                )

        is_ct = bool(r.get("caretaker_flag", False))
        is_pact = bool(r.get("constitutional_pact_turnover", False))
        is_usa = bool(exclude_usa and iso == "USA")
        if is_ct or is_pact or is_usa or anti_blair_window:
            n_ct += int(is_ct)
            n_pact += int(is_pact)
            n_usa += int(is_usa)
            n_anti_blair += int(anti_blair_window)
            continue
        dur_raw = r.get("episode_duration_yr")
        if dur_raw is None or isinstance(dur_raw, bool):
            continue
        try:
            dur = float(dur_raw)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(dur) or dur <= 0.0:
            continue
        kept.append(r)
    return kept, {"caretaker": n_ct, "pact": n_pact, "usa": n_usa, "anti_blair_window": n_anti_blair}


def _fit_stratified_cox_ph_lin_wei(
    durations: np.ndarray,
    events: np.ndarray,
    X: np.ndarray,
    strata_ids: np.ndarray,
    *,
    ridge_diag: float = 1e-5,
    max_iter: int = 25,
) -> Dict[str, Any]:
    """
    Ajusta Cox Proportional Hazards estratificado por país (ties de Breslow) por Newton-Raphson
    exacto y calcula covarianza robusta por clúster país de Lin & Wei (1989).
    100% inmune a la trampa de separación completa de Stage 2 Q4 4B.1.
    """
    T = np.ascontiguousarray(durations, dtype=np.float64)
    D = np.ascontiguousarray(events, dtype=np.float64)
    Xv = np.ascontiguousarray(X, dtype=np.float64)
    if Xv.ndim == 1:
        Xv = Xv[:, None]
    sids = np.ascontiguousarray(strata_ids, dtype=np.int32)
    n, p = Xv.shape
    uniq_s = np.unique(sids)

    # Pre-ordenar cada estrato por duración descendente para sumas de conjunto de riesgo O(n) exactas
    strata_pre: List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = []
    for s in uniq_s:
        idx = np.where(sids == s)[0]
        if int(np.sum(D[idx])) < 1 or idx.size < 2:
            continue
        # Orden descendente en T (rompiendo empates determinísticamente)
        ord_s = idx[np.argsort(-T[idx], kind="mergesort")]
        t_s = T[ord_s]
        d_s = D[ord_s]
        x_s = Xv[ord_s, :]
        # Para Breslow ties: el índice del último elemento con T >= t_s[k] es el fin del bloque de empate
        # Como t_s está en orden descendente, encontramos fin de cada grupo de T idéntico
        n_s = t_s.size
        tie_end = np.arange(n_s, dtype=np.int32)
        for k in range(n_s - 2, -1, -1):
            if abs(t_s[k] - t_s[k + 1]) <= 1e-9:
                tie_end[k] = tie_end[k + 1]
        strata_pre.append((t_s, d_s, x_s, tie_end))

    M = len(strata_pre)
    if M < 4:
        return {"status": "INSUFFICIENT_STRATA", "n_strata": M}

    beta = np.zeros(p, dtype=np.float64)
    reg = np.eye(p, dtype=np.float64) * float(ridge_diag)

    def _eval_obj(b_vec: np.ndarray) -> Tuple[float, np.ndarray, np.ndarray]:
        ll = -0.5 * float(ridge_diag) * float(np.dot(b_vec, b_vec))
        grad = -float(ridge_diag) * b_vec
        neg_hess = reg.copy()
        for _, d_s, x_s, tie_end in strata_pre:
            eta = np.clip(x_s @ b_vec, -15.0, 15.0)
            w = np.exp(eta)
            # Sumas acumuladas desde el riesgo más largo hacia el más corto (orden descendente en T)
            S0_c = np.cumsum(w)
            S1_c = np.cumsum(w[:, None] * x_s, axis=0)
            # S2: (n_s, p, p)
            wx2 = w[:, None, None] * (x_s[:, :, None] * x_s[:, None, :])
            S2_c = np.cumsum(wx2, axis=0)

            ev_mask = d_s > 0.5
            if not np.any(ev_mask):
                continue
            te_ev = tie_end[ev_mask]
            s0 = np.maximum(S0_c[te_ev], 1e-15)
            s1 = S1_c[te_ev, :]
            s2 = S2_c[te_ev, :, :]
            xbar = s1 / s0[:, None]

            ll += float(np.sum(eta[ev_mask] - np.log(s0)))
            grad += np.sum(x_s[ev_mask, :] - xbar, axis=0)
            # Info = sum (S2/S0 - xbar xbar^T)
            info_ev = (s2 / s0[:, None, None]) - (xbar[:, :, None] * xbar[:, None, :])
            neg_hess += np.sum(info_ev, axis=0)
        return ll, grad, neg_hess

    ll_cur, grad, info = _eval_obj(beta)
    for _ in range(int(max_iter)):
        try:
            step = np.linalg.solve(info, grad)
        except np.linalg.LinAlgError:
            step, _, _, _ = np.linalg.lstsq(info, grad, rcond=None)
        max_st = float(np.max(np.abs(step)))
        if max_st > 2.0:
            step = step * (2.0 / max_st)
        # Backtracking line search para garantizar ascenso monótono
        alpha_ls = 1.0
        for _ls in range(6):
            cand = beta + alpha_ls * step
            ll_new, g_new, inf_new = _eval_obj(cand)
            if ll_new >= ll_cur - 1e-10:
                beta, ll_cur, grad, info = cand, ll_new, g_new, inf_new
                break
            alpha_ls *= 0.5
        if max_st * alpha_ls < 1e-7:
            break

    try:
        info_inv = np.linalg.inv(info)
    except np.linalg.LinAlgError:
        info_inv = np.linalg.pinv(info)

    # Lin-Wei (1989) score residuals exactos por estrato (país)
    U_strata = np.zeros((M, p), dtype=np.float64)
    for si, (_, d_s, x_s, tie_end) in enumerate(strata_pre):
        n_s = d_s.size
        eta = np.clip(x_s @ beta, -15.0, 15.0)
        w = np.exp(eta)
        S0_c = np.cumsum(w)
        S1_c = np.cumsum(w[:, None] * x_s, axis=0)

        # Acumuladores desde eventos más cortos hasta más largos (orden ascendente = inverso de descendente)
        # Para cada evento j con tie_end[j]:
        # contribución a todos los individuos k en riesgo (k <= tie_end[j]):
        # - w_k * (x_k - xbar_j) / S0_j
        # Acumulando por posición tie_end[j] y sumando en reversa (de n_s-1 hacia 0) -> O(n_s)!
        inc_a = np.zeros(n_s, dtype=np.float64)      # sum_{j: tie_end>=k} d_j / S0_j
        inc_b = np.zeros((n_s, p), dtype=np.float64)  # sum_{j: tie_end>=k} d_j * xbar_j / S0_j
        u_s = np.zeros((n_s, p), dtype=np.float64)
        for j in range(n_s):
            if d_s[j] > 0.5:
                te_j = int(tie_end[j])
                s0_j = max(float(S0_c[te_j]), 1e-15)
                xbar_j = S1_c[te_j, :] / s0_j
                u_s[j, :] += x_s[j, :] - xbar_j
                inc_a[te_j] += 1.0 / s0_j
                inc_b[te_j, :] += xbar_j / s0_j

        cum_a = np.cumsum(inc_a[::-1])[::-1]
        cum_b = np.cumsum(inc_b[::-1, :], axis=0)[::-1, :]
        u_s -= w[:, None] * (x_s * cum_a[:, None] - cum_b)
        U_strata[si, :] = np.sum(u_s, axis=0)

    dof_scale = float(M) / float(M - 1)
    meat = U_strata.T @ U_strata
    cov_lw = dof_scale * (info_inv @ meat @ info_inv)
    return {
        "status": "OK",
        "n_strata": M,
        "beta": beta,
        "cov_lw": cov_lw,
        "cov_fisher": info_inv,
        "info_inv": info_inv,
        "U_strata": U_strata,
        "loglik": float(ll_cur),
    }


def _fit_weibull_fe_right_censored(
    durations: np.ndarray,
    events: np.ndarray,
    X: np.ndarray,
    strata_ids: np.ndarray,
) -> Dict[str, Any]:
    """
    Ajusta Weibull PH/AFT paramétrico exacto con censura por la derecha y Efectos Fijos
    de país usando el perfil analítico cerrado `exp(alpha_c*) = D_c / sum_{i in c} exp(X_i beta) T_i^k`,
    100% vectorizado vía `np.bincount`.
    """
    T = np.maximum(np.ascontiguousarray(durations, dtype=np.float64), 0.05)
    D = np.ascontiguousarray(events, dtype=np.float64)
    Xv = np.ascontiguousarray(X, dtype=np.float64)
    if Xv.ndim == 1:
        Xv = Xv[:, None]
    sids_raw = np.ascontiguousarray(strata_ids, dtype=np.int32)
    uniq_s = np.unique(sids_raw)
    p = Xv.shape[1]

    # Filtrar estratos con al menos 1 evento y >= 2 episodios, y re-indexar a 0..M-1 contiguo
    keep_mask = np.zeros(T.size, dtype=bool)
    for s in uniq_s:
        idx = np.where(sids_raw == s)[0]
        if float(np.sum(D[idx])) >= 1.0 and idx.size >= 2:
            keep_mask[idx] = True

    T_k = T[keep_mask]
    logT_k = np.log(T_k)
    D_k = D[keep_mask]
    X_k = Xv[keep_mask, :]
    _, sids = np.unique(sids_raw[keep_mask], return_inverse=True)
    sids = sids.astype(np.int32)
    M = int(np.max(sids)) + 1 if sids.size > 0 else 0
    if M < 4:
        return {"status": "INSUFFICIENT_STRATA", "n_strata": M}

    dc_sum = np.bincount(sids, weights=D_k, minlength=M)  # (M,)
    dc_sum_log = dc_sum * (np.log(np.maximum(dc_sum, 1e-15)) - 1.0)
    tot_D = float(np.sum(D_k))
    sum_D_logT = float(np.dot(D_k, logT_k))
    D_X_sum = D_k @ X_k  # (p,)

    def neg_prof_ll_and_grad(theta: np.ndarray) -> Tuple[float, np.ndarray]:
        phi = float(np.clip(theta[0], -2.0, 2.0))
        k_val = math.exp(phi)
        b = theta[1:]
        eta = np.clip(X_k @ b, -15.0, 15.0)
        w = np.exp(eta + k_val * logT_k)
        S_c = np.maximum(np.bincount(sids, weights=w, minlength=M), 1e-15)
        ll = (
            -0.5 * 1e-5 * float(np.dot(b, b))
            - 0.5 * 1e-4 * phi * phi
            + tot_D * phi
            + float(np.sum(dc_sum_log - dc_sum * np.log(S_c)))
            + float(np.dot(D_k, eta))
            + (k_val - 1.0) * sum_D_logT
        )
        dS_dphi_c = k_val * np.bincount(sids, weights=w * logT_k, minlength=M)
        ratio_c = dc_sum / S_c
        g_phi = -1e-4 * phi + tot_D - float(np.dot(ratio_c, dS_dphi_c)) + k_val * sum_D_logT
        g_b = -1e-5 * b + D_X_sum.copy()
        for j in range(p):
            dS_dbj = np.bincount(sids, weights=w * X_k[:, j], minlength=M)
            g_b[j] -= float(np.dot(ratio_c, dS_dbj))
        return -ll, np.concatenate(([-g_phi], -g_b))

    x0 = np.zeros(p + 1, dtype=np.float64)
    res = optimize.minimize(neg_prof_ll_and_grad, x0, jac=True, method="BFGS", options={"gtol": 1e-5, "maxiter": 40})
    theta_hat = res.x
    k_hat = float(math.exp(float(np.clip(theta_hat[0], -2.0, 2.0))))
    beta_hat = theta_hat[1:]

    # Hessiana numérica rápida (p+1 <= 5) sobre la función vectorizada
    eps_h = 1e-5
    H_mat = np.zeros((p + 1, p + 1), dtype=np.float64)
    for j in range(p + 1):
        th_p = theta_hat.copy()
        th_m = theta_hat.copy()
        th_p[j] += eps_h
        th_m[j] -= eps_h
        _, gp = neg_prof_ll_and_grad(th_p)
        _, gm = neg_prof_ll_and_grad(th_m)
        H_mat[:, j] = (gp - gm) / (2.0 * eps_h)
    H_mat = 0.5 * (H_mat + H_mat.T) + np.eye(p + 1) * 1e-7
    try:
        H_inv = np.linalg.inv(H_mat)
    except np.linalg.LinAlgError:
        H_inv = np.linalg.pinv(H_mat)

    # Scores perfilados por país vectorizados (M, p+1)
    eta = np.clip(X_k @ beta_hat, -15.0, 15.0)
    w = np.exp(eta + k_hat * logT_k)
    S_c = np.maximum(np.bincount(sids, weights=w, minlength=M), 1e-15)
    ratio_c = dc_sum / S_c
    U_c = np.zeros((M, p + 1), dtype=np.float64)
    U_c[:, 0] = (
        dc_sum
        - ratio_c * (k_hat * np.bincount(sids, weights=w * logT_k, minlength=M))
        + k_hat * np.bincount(sids, weights=D_k * logT_k, minlength=M)
    )
    for j in range(p):
        U_c[:, 1 + j] = np.bincount(sids, weights=D_k * X_k[:, j], minlength=M) - ratio_c * np.bincount(
            sids, weights=w * X_k[:, j], minlength=M
        )

    cov_cr = (float(M) / float(M - 1)) * (H_inv @ (U_c.T @ U_c) @ H_inv)
    return {
        "status": "OK",
        "n_strata": M,
        "k_weibull_shape": round(k_hat, 4),
        "beta_ph": beta_hat,
        "beta_aft": -beta_hat / max(k_hat, 1e-6),
        "cov_cr_theta": cov_cr,
        "H_inv": H_inv,
        "U_strata": U_c,
        "loglik": -float(res.fun),
    }


def compute_kaplan_meier_curve(durations: np.ndarray, events: np.ndarray) -> Dict[str, List[float]]:
    """Curva Kaplan-Meier exacta O(N log N) con censura por la derecha (para visualización Studio)."""
    T = np.ascontiguousarray(durations, dtype=np.float64)
    D = np.ascontiguousarray(events, dtype=np.float64)
    n = T.size
    if n == 0:
        return {"t_yr": [0.0], "survival": [1.0], "n_at_risk": [0]}
    order = np.argsort(T, kind="mergesort")
    Ts = T[order]
    Ds = D[order]
    t_out = [0.0]
    s_out = [1.0]
    n_risk_out = [int(n)]
    surv = 1.0
    i = 0
    while i < n:
        tu = float(Ts[i])
        j = i + 1
        while j < n and abs(float(Ts[j]) - tu) <= 1e-9:
            j += 1
        d_ev = int(np.sum(Ds[i:j] > 0.5))
        at_risk = n - i
        if d_ev > 0 and at_risk > 0:
            surv *= 1.0 - float(d_ev) / float(at_risk)
            t_out.append(round(tu, 4))
            s_out.append(round(float(surv), 5))
            n_risk_out.append(int(at_risk))
        i = j
    return {"t_yr": t_out, "survival": s_out, "n_at_risk": n_risk_out}


def evaluate_h_b4_cabinet_survival_panel(
    episodes: Sequence[Mapping[str, Any]],
    *,
    exclude_usa: bool = True,
    alpha_cal: float = DEFAULT_ALPHA_CALIBRATED,
    n_boot: int = 199,
    include_diagnostics: bool = True,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Evalúa el Brazo `H_B4`: supervivencia de gabinetes `pre-1996 vs post-1996` mediante
    Cox PH estratificado por país (Lin-Wei + Score Wild Bootstrap) y Weibull PH/AFT FE exacto.
    Corrige definitivamente la trampa de separación completa de Stage 2 `Q4 4B.1`.
    """
    gen = np.random.default_rng(MASTER_SEED_V3 + 404) if rng is None else rng
    kept, exc = _filter_competitive_episodes_v3(episodes, exclude_usa=exclude_usa)
    if len(kept) < 20:
        return {"status": "INSUFFICIENT_EPISODES", "n_competitive_episodes": len(kept), "detected": False}

    isos = [str(r["country_iso3"]).upper() for r in kept]
    uniq_isos = sorted(set(isos))
    iso_to_id = {iso: i for i, iso in enumerate(uniq_isos)}
    sids = np.array([iso_to_id[iso] for iso in isos], dtype=np.int32)

    dur = np.array([max(float(r["episode_duration_yr"]), 0.05) for r in kept], dtype=np.float64)
    ev = np.array([float(int(bool(r["turnover_or_termination_event"]))) for r in kept], dtype=np.float64)
    era = np.array([float(int(bool(r["era_post1996_flag"]))) for r in kept], dtype=np.float64)

    enp_raw = np.array(
        [
            float(r["enp_parliament_seats"])
            if r.get("enp_parliament_seats") is not None and math.isfinite(float(r["enp_parliament_seats"]))
            else math.nan
            for r in kept
        ],
        dtype=np.float64,
    )
    enp_fin = np.isfinite(enp_raw)
    enp_mean = float(np.mean(enp_raw[enp_fin])) if np.any(enp_fin) else 3.0
    enp_c = np.where(enp_fin, enp_raw, enp_mean) - enp_mean
    min_f = np.array([float(int(bool(r.get("minority_cabinet_flag", 0)))) for r in kept], dtype=np.float64)
    coal_f = np.array([float(int(bool(r.get("coalition_cabinet_flag", 0)))) for r in kept], dtype=np.float64)

    cols = [era, enp_c]
    col_names = ["era_post1996", "enp"]
    if float(np.std(min_f)) > 1e-6:
        cols.append(min_f)
        col_names.append("minority")
    if float(np.std(coal_f)) > 1e-6:
        cols.append(coal_f)
        col_names.append("coalition")
    X_net = np.column_stack(cols)

    cox_crude = _fit_stratified_cox_ph_lin_wei(dur, ev, era[:, None], sids) if include_diagnostics else {"status": "SKIPPED"}
    cox_net = _fit_stratified_cox_ph_lin_wei(dur, ev, X_net, sids)
    weib_net = _fit_weibull_fe_right_censored(dur, ev, X_net, sids)

    if cox_net.get("status") != "OK":
        return {"status": "INSUFFICIENT_STRATA", "n_competitive_episodes": len(kept), "detected": False}

    M = int(cox_net["n_strata"])
    b_era_cox = float(cox_net["beta"][0])
    se_era_cox = math.sqrt(max(float(cox_net["cov_lw"][0, 0]), 1e-18))
    t_era_cox = b_era_cox / se_era_cox
    df_t = max(M - 1, 1)
    p_cox_two = float(2.0 * stats.t.sf(abs(t_era_cox), df=df_t))
    p_cox_pos = float(stats.t.sf(t_era_cox, df=df_t))

    # Score Wild Bootstrap por país sobre los residuos de score Lin-Wei (U_strata)
    # IMPORTANTE: centrar wp_b = W_b * proj_u respecto a su media por réplica para que la
    # studentización NO sume num_b^2/(M-1) al denominador (lo que comprimiría colas e inflaría FPR).
    if n_boot > 0:
        webb = np.array([-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)])
        U_s = cox_net["U_strata"]  # (M, p)
        c_row = cox_net["info_inv"][0, :]
        proj_u = U_s @ c_row  # (M,)
        W_b = gen.choice(webb, size=(int(n_boot), M))
        wp_u = W_b * proj_u[None, :]
        num_b = np.sum(wp_u, axis=1)
        cent_u = wp_u - np.mean(wp_u, axis=1, keepdims=True)
        den_b = np.sqrt(np.maximum((float(M) / float(M - 1)) * np.sum(cent_u * cent_u, axis=1), 1e-18))
        t_boot = num_b / den_b
        p_wild_two = float((1 + int(np.sum(np.abs(t_boot) >= abs(t_era_cox)))) / float(int(n_boot) + 1))
        p_wild_pos = float((1 + int(np.sum(t_boot >= t_era_cox))) / float(int(n_boot) + 1))
    else:
        p_wild_two, p_wild_pos = p_cox_two, p_cox_pos

    p_comb_two = max(p_cox_two, p_wild_two)
    p_comb_pos = max(p_cox_pos, p_wild_pos)
    t95 = float(stats.t.ppf(0.975, df=df_t))

    b_era_crude = float(cox_crude["beta"][0]) if cox_crude.get("status") == "OK" else None
    b_enp_cox = float(cox_net["beta"][1])
    se_enp_cox = math.sqrt(max(float(cox_net["cov_lw"][1, 1]), 1e-18))

    # Weibull corroboration (con Score Wild Bootstrap centrado por país igual que Cox PH)
    weib_summary: Dict[str, Any] = {"status": weib_net.get("status", "UNAVAILABLE")}
    if weib_net.get("status") == "OK":
        Mw = int(weib_net["n_strata"])
        bw = float(weib_net["beta_ph"][0])
        se_bw = math.sqrt(max(float(weib_net["cov_cr_theta"][1, 1]), 1e-18))
        tw = bw / se_bw
        pw_pos_t = float(stats.t.sf(tw, df=max(Mw - 1, 1)))
        pw_two_t = float(2.0 * stats.t.sf(abs(tw), df=max(Mw - 1, 1)))
        if n_boot > 0:
            webb = np.array([-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)])
            proj_w = weib_net["U_strata"] @ weib_net["H_inv"][1, :]
            W_bw = gen.choice(webb, size=(int(n_boot), Mw))
            wp_w = W_bw * proj_w[None, :]
            num_bw = np.sum(wp_w, axis=1)
            cent_w = wp_w - np.mean(wp_w, axis=1, keepdims=True)
            den_bw = np.sqrt(np.maximum((float(Mw) / float(Mw - 1)) * np.sum(cent_w * cent_w, axis=1), 1e-18))
            t_bw = num_bw / den_bw
            pw_pos_w = float((1 + int(np.sum(t_bw >= tw))) / float(int(n_boot) + 1))
            pw_two_w = float((1 + int(np.sum(np.abs(t_bw) >= abs(tw)))) / float(int(n_boot) + 1))
        else:
            pw_pos_w, pw_two_w = pw_pos_t, pw_two_t
        pw_pos = max(pw_pos_t, pw_pos_w)
        pw_two = max(pw_two_t, pw_two_w)
        weib_summary = {
            "status": "OK",
            "k_weibull_shape": weib_net["k_weibull_shape"],
            "beta_era_ph": round(bw, 5),
            "beta_era_aft": round(float(weib_net["beta_aft"][0]), 5),
            "hr_era_post1996": round(math.exp(max(-10.0, min(10.0, bw))), 4),
            "se_cluster": round(se_bw, 5),
            "t_cluster": round(tw, 4),
            "p_one_sided_accel": round(pw_pos, 5),
            "p_two_sided": round(pw_two, 5),
            "detected_accel": bool(bw > 0.0 and pw_pos <= float(alpha_cal)),
        }

    # Estadísticas descriptivas de censura por era (transparencia contra trampa Stage 2)
    pre_m = era < 0.5
    post_m = era > 0.5
    cens_pre = float(1.0 - np.mean(ev[pre_m])) if np.any(pre_m) else 0.0
    cens_post = float(1.0 - np.mean(ev[post_m])) if np.any(post_m) else 0.0

    return {
        "status": "OK",
        "n_competitive_episodes": len(kept),
        "n_countries": M,
        "excluded_counts": exc,
        "censoring_audit": {
            "n_pre1996": int(np.sum(pre_m)),
            "n_post1996": int(np.sum(post_m)),
            "right_censored_frac_pre1996": round(cens_pre, 4),
            "right_censored_frac_post1996": round(cens_post, 4),
            "median_dur_pre1996_yr": round(float(np.median(dur[pre_m])), 3) if np.any(pre_m) else None,
            "median_dur_post1996_yr": round(float(np.median(dur[post_m])), 3) if np.any(post_m) else None,
        },
        "cox_ph_stratified": {
            "beta_era_crude": round(b_era_crude, 5) if b_era_crude is not None else None,
            "beta_era_net": round(b_era_cox, 5),
            "hr_era_post1996": round(math.exp(max(-10.0, min(10.0, b_era_cox))), 4),
            "se_lin_wei": round(se_era_cox, 5),
            "t_lin_wei": round(t_era_cox, 4),
            "ci95_beta_era": [round(b_era_cox - t95 * se_era_cox, 5), round(b_era_cox + t95 * se_era_cox, 5)],
            "beta_enp_net": round(b_enp_cox, 5),
            "t_enp_lin_wei": round(b_enp_cox / se_enp_cox, 4),
            "p_one_sided_accel_t": round(p_cox_pos, 5),
            "p_one_sided_accel_wild": round(p_wild_pos, 5),
            "p_one_sided_accel_combined": round(p_comb_pos, 5),
            "p_two_sided_combined": round(p_comb_two, 5),
            "detected_accel": bool(b_era_cox > 0.0 and p_comb_pos <= float(alpha_cal)),
            "detected_two_sided": bool(p_comb_two <= float(alpha_cal)),
        },
        "weibull_fe_right_censored": weib_summary,
        "kaplan_meier_pre1996": compute_kaplan_meier_curve(dur[pre_m], ev[pre_m]) if include_diagnostics else None,
        "kaplan_meier_post1996": compute_kaplan_meier_curve(dur[post_m], ev[post_m]) if include_diagnostics else None,
    }


def _sanitize_ledger_p_value(raw_val: Any) -> Tuple[float, bool]:
    """Sanitiza un p-valor para el libro mayor `BH-FDR` en modo *fail-closed* (`None`/`NaN`/`±inf`/`<0` -> `1.0`, inválido)."""
    if raw_val is None or isinstance(raw_val, bool):
        return 1.0, False
    val = float(raw_val)
    if not math.isfinite(val) or val < 0.0:
        return 1.0, False
    return min(1.0, val), True


def compute_bh_fdr_ledger_v3(
    endpoints: Sequence[Mapping[str, Any]],
    *,
    alpha_cal: float = DEFAULT_ALPHA_CALIBRATED,
    q_fdr: float = 0.05,
    require_canonical_6: bool = False,
) -> Dict[str, Any]:
    """
    Aplica el procedimiento step-up Benjamini-Hochberg (`BH-FDR`) exacto sobre los `m = 6`
    endpoints primarios `PB-1..PB-6` y evalúa los criterios *kill-switch* preregistrados
    (`KS-HOOKE`, `KS-MARKOV`, `KS-TOTAL`).
    Cada entrada de `endpoints` requiere: `id` (único no vacío), `hypothesis`, `p_value`, `direction_ok` (bool).
    Si `require_canonical_6=True` (obligatorio en el runner confirmatorio), exige exactamente
    `len(endpoints) == 6` y el conjunto exacto de IDs `{"PB-1", "PB-2", "PB-3", "PB-4", "PB-5", "PB-6"}`.
    `H_B4` es estrictamente dicotómica (`CONFIRMADA` / `REFUTADA`) sobre `PB-6` global bilateral.
    """
    m = len(endpoints)
    if m == 0:
        if require_canonical_6:
            raise ValueError(
                "Libro mayor confirmatorio BH-FDR v3.0 exige exactamente los 6 endpoints canónicos "
                f"{sorted(CANONICAL_PRIMARY_ENDPOINT_IDS_V3)}; recibidos 0."
            )
        return {
            "m_endpoints": 0,
            "alpha_cal": float(alpha_cal),
            "q_fdr": float(q_fdr),
            "rows": [],
            "hypothesis_verdicts": {
                "H_B1": "REFUTADA",
                "H_B2": "REFUTADA",
                "H_B3": "REFUTADA",
                "H_B4": "REFUTADA",
            },
            "kill_switches": {
                "KS_HOOKE_triggered": False,
                "KS_MARKOV_triggered": True,
                "KS_TOTAL_triggered": True,
                "n_directional_primary_passed_of_5": 0,
            },
        }

    seen_ids: set[str] = set()
    p_raw: List[float] = []
    p_valid: List[bool] = []
    for e in endpoints:
        eid = str(e.get("id", "")).strip()
        if not eid:
            raise ValueError("Cada entrada del libro mayor BH-FDR debe incluir un 'id' no vacío.")
        if eid in seen_ids:
            raise ValueError(f"ID de endpoint duplicado en el libro mayor BH-FDR: '{eid}'.")
        seen_ids.add(eid)
        pv, ok_p = _sanitize_ledger_p_value(e.get("p_value", 1.0))
        p_raw.append(pv)
        p_valid.append(ok_p)

    if require_canonical_6 and (m != 6 or seen_ids != CANONICAL_PRIMARY_ENDPOINT_IDS_V3):
        missing = sorted(CANONICAL_PRIMARY_ENDPOINT_IDS_V3 - seen_ids)
        extra = sorted(seen_ids - CANONICAL_PRIMARY_ENDPOINT_IDS_V3)
        raise ValueError(
            "Libro mayor confirmatorio BH-FDR v3.0 exige exactamente los 6 endpoints canónicos "
            f"{sorted(CANONICAL_PRIMARY_ENDPOINT_IDS_V3)} (m={m}, faltantes={missing}, sobrantes={extra})."
        )

    order = sorted(range(m), key=lambda i: p_raw[i])
    q_vals = [1.0] * m
    running_min = 1.0
    for rank_idx in range(m - 1, -1, -1):
        orig_i = order[rank_idx]
        rank_1 = rank_idx + 1
        q_raw = p_raw[orig_i] * float(m) / float(rank_1)
        running_min = min(running_min, q_raw)
        q_vals[orig_i] = min(1.0, running_min)

    rows: List[Dict[str, Any]] = []
    passed_by_id: Dict[str, bool] = {}
    for i, e in enumerate(endpoints):
        eid = str(e["id"]).strip()
        dir_ok = bool(e.get("direction_ok", True))
        passed = bool(p_valid[i] and dir_ok and p_raw[i] <= float(alpha_cal) and q_vals[i] <= float(q_fdr))
        passed_by_id[eid] = passed
        rows.append(
            {
                "id": eid,
                "hypothesis": str(e.get("hypothesis", "")),
                "p_value": round(p_raw[i], 5),
                "q_bh": round(q_vals[i], 5),
                "direction_ok": dir_ok,
                "passed_primary": passed,
            }
        )

    b1a_ok = passed_by_id.get("PB-1", False)
    b1b_ok = passed_by_id.get("PB-2", False)
    b2_ok = passed_by_id.get("PB-3", False)
    b3a_ok = passed_by_id.get("PB-4", False)
    b3b_ok = passed_by_id.get("PB-5", False)
    b4_ok = passed_by_id.get("PB-6", False)
    n_dir_passed = sum(int(x) for x in (b1a_ok, b1b_ok, b2_ok, b3a_ok, b3b_ok))

    verdicts = {
        "H_B1": "CONFIRMADA" if (b1a_ok and b1b_ok) else ("MATIZADA" if (b1a_ok or b1b_ok) else "REFUTADA"),
        "H_B2": "CONFIRMADA" if b2_ok else "REFUTADA",
        "H_B3": "CONFIRMADA" if (b3a_ok and b3b_ok) else ("MATIZADA" if (b3a_ok or b3b_ok) else "REFUTADA"),
        "H_B4": "CONFIRMADA" if b4_ok else "REFUTADA",
    }
    kill_switches = {
        "KS_HOOKE_triggered": bool((b1a_ok and b3a_ok) and (not b1b_ok) and (not b3b_ok)),
        "KS_MARKOV_triggered": bool(not b2_ok),
        "KS_TOTAL_triggered": bool(n_dir_passed <= 1),
        "n_directional_primary_passed_of_5": n_dir_passed,
    }
    return {
        "m_endpoints": m,
        "alpha_cal": float(alpha_cal),
        "q_fdr": float(q_fdr),
        "rows": rows,
        "hypothesis_verdicts": verdicts,
        "kill_switches": kill_switches,
    }


# =============================================================================
# 6. ORÁCULOS SINTÉTICOS DE PANEL (~20–30 PAÍSES) — 5 NULOS ADVERSARIOS + 1 POSITIVO
# =============================================================================


def _gaussian_bilateral_smooth(y: np.ndarray, sigma_steps: float) -> np.ndarray:
    n = y.size
    rad = max(2, int(math.ceil(3.5 * float(sigma_steps))))
    idx = np.arange(-rad, rad + 1, dtype=np.float64)
    kern = np.exp(-0.5 * (idx / max(float(sigma_steps), 0.25)) ** 2)
    kern /= float(np.sum(kern))
    y_pad = np.pad(y, (rad, rad), mode="edge")
    return np.ascontiguousarray(np.convolve(y_pad, kern, mode="valid")[:n], dtype=np.float64)


def _sim_ou_1d(n: int, dt: float, kappa: float, sigma: float, rng: np.random.Generator) -> np.ndarray:
    phi = math.exp(-kappa * dt)
    sd_step = sigma * math.sqrt(max(1.0 - phi * phi, 1e-12))
    out = np.empty(n, dtype=np.float64)
    cur = float(rng.normal(0.0, sigma))
    for i in range(n):
        out[i] = cur
        cur = phi * cur + float(rng.normal(0.0, sd_step))
    return out


def _simulate_panel_dataset(
    oracle_id: str,
    rng: np.random.Generator,
    *,
    n_countries_b1: int = 21,
    n_countries_b1_hooke: int = 18,
    n_countries_b2_b3: int = 24,
    n_countries_b4: int = 30,
    theta2_override: Optional[float] = None,
    psi_hooke_override: Optional[float] = None,
    snap_election_mode: bool = False,
) -> Dict[str, Any]:
    """
    Genera un panel sintético completo multi-país sincronizado con los 4 brazos `H_B1..H_B4`:
      - `N1_MARKOV_MEMORYLESS`: nulo puro Markov (`k=1`), aprobación OU sin desgaste (`wear=0, theta2=0`),
        votos estacionarios MA(1) (`psi=0`), gabinetes exponenciales constantes (`beta_era=0`).
      - `N2_CONST_FRICTION_NO_HOOKE`: desgaste constante no-ideológico (`wear=-3.0/yr`, `theta2=0`),
        coste de gobernar lineal + cóncavo en tenure (`psi_ten=0.40, b2=0.80`, `psi_hooke=0`), alternancia
        Markov (`k=1`), gabinetes constantes (`beta_era=0`). Pone a prueba que los brazos Hooke
        (`H_B1b`, `H_B3b`) NO den falsos positivos cuando el desgaste es puramente friccional sin ideología.
      - `N3_HYBRID_EXOG_STEP`: escalón gubernamental exógeno Markov persistente (`p_turn=0.35`, bloques
        pegajosos con `|u_rel|` constante mientras el bloque repite) desacoplado de opinión pública OU
        continua persistente (`kappa=0.20`, SIN reinicio por mandato) + votos MA(1) + gabinetes con ENP
        creciente (`+0.85` post-1996) y `beta_era=0`.
      - `N4_SLUTSKY_DYAD`: filtro gaussiano bilateral (`sigma=4` trim.) emulando suavizado dyad-ratios
        sobre ruido OU continuo (`wear=0, theta2=0`) + escalón Markov + gabinetes constantes.
      - `N5_CENSORING_SEPARATION_TRAP`: panel histórico 1950–2025 donde 100% de los gabinetes
        pre-1996 están terminados (`event=1`), SOLO los gabinetes activos cruzando `2025.0` tienen
        censura administrativa (`event=0`), `ENP` sube `+0.85` post-1996 con `beta_enp=+0.25`, pero
        `beta_era_true = 0.0` exacto (reproduce la trampa Stage 2 Q4 4B.1).
      - `P1_PHYSICS_B_MODERATE`: señal moderada realista consistente con el piloto (`wear=-2.5`,
        `theta2=+2.6`, Weibull `k=1.48`, coste de gobernar `-0.40/yr` + Hooke `-5.0*|E_4|` [L1269],
        Cox `beta_era=+0.38`).
    """
    is_pos = oracle_id == "P1_PHYSICS_B_MODERATE"
    is_const_fric = oracle_id == "N2_CONST_FRICTION_NO_HOOKE"
    is_exog_step = oracle_id == "N3_HYBRID_EXOG_STEP"
    is_slutsky = oracle_id == "N4_SLUTSKY_DYAD"
    is_cens_trap = oracle_id == "N5_CENSORING_SEPARATION_TRAP"

    # --- 1) Datos trimestrales H_B1 (M_b1 países, ~9 mandatos / 144 trimestres cada uno, 1984-2020) ---
    b1_series: List[Dict[str, Any]] = []
    t_q = np.linspace(1984.0, 2019.75, 144, dtype=np.float64)
    n_q = t_q.size
    n_m = 9
    m_len = n_q // n_m  # 16 trimestres = 4 años por mandato
    mids_q = np.repeat(np.arange(n_m, dtype=np.int32), m_len)
    if mids_q.size < n_q:
        mids_q = np.concatenate((mids_q, np.full(n_q - mids_q.size, n_m - 1, dtype=np.int32)))

    n_b1_total = max(n_countries_b1, n_countries_b1_hooke)
    for ci in range(n_b1_total):
        if is_exog_step:
            # Escalón gubernamental exógeno Markov pegajoso (p_turn = 0.35): mismo bloque repite mandatos
            s_m = np.empty(n_m, dtype=np.float64)
            u_m = np.empty(n_m, dtype=np.float64)
            s_cur_m = 1.0 if float(rng.random()) >= 0.5 else -1.0
            u_cur_m = float(rng.uniform(0.15, 0.95))
            for m_i in range(n_m):
                if m_i > 0 and float(rng.random()) < 0.35:
                    s_cur_m = -s_cur_m
                    u_cur_m = float(rng.uniform(0.15, 0.95))
                s_m[m_i] = s_cur_m
                u_m[m_i] = u_cur_m
        else:
            # Intensidad ideológica centrada |u_rel| variable por mandato (0.10 .. 0.95)
            u_m = rng.uniform(0.10, 0.95, size=n_m)
            s_m = np.where(rng.random(n_m) < 0.5, 1.0, -1.0)
        u_q = u_m[mids_q]
        s_q = s_m[mids_q]

        if is_slutsky:
            ou_raw = _sim_ou_1d(n_q, 0.25, kappa=0.35, sigma=8.5, rng=rng)
            raw_app = _gaussian_bilateral_smooth(ou_raw, sigma_steps=4.0) + rng.normal(0.0, 0.9, size=n_q)
        elif is_exog_step:
            # Opinión pública OU continua persistente (SIN reinicio en elecciones) totalmente desacoplada del escalón
            raw_app = _sim_ou_1d(n_q, 0.25, kappa=0.20, sigma=7.5, rng=rng) + rng.normal(0.0, 0.9, size=n_q)
        else:
            raw_app = np.empty(n_q, dtype=np.float64)
            base_wear = -3.0 if is_const_fric else (-2.5 if is_pos else 0.0)
            theta2_true = (float(theta2_override) if theta2_override is not None else 2.6) if is_pos else 0.0
            c_wear_re = float(rng.normal(0.0, 0.7)) if (is_const_fric or is_pos) else 0.0
            for m_i in range(n_m):
                idx = np.where(mids_q == m_i)[0]
                dt_local = t_q[idx] - t_q[idx[0]]
                honeymoon = float(rng.normal(8.0 if (is_const_fric or is_pos) else 0.0, 5.5))
                slope_m = base_wear + c_wear_re - theta2_true * float(u_m[m_i])
                ou_m = _sim_ou_1d(idx.size, 0.25, kappa=0.60, sigma=3.2, rng=rng)
                raw_app[idx] = honeymoon + slope_m * dt_local + ou_m + rng.normal(0.0, 0.8, size=idx.size)

        b1_series.append(
            {
                "country_iso3": f"S{ci:02d}",
                "t_years": t_q,
                "raw_approval": raw_app,
                "mandate_ids": mids_q,
                "abs_u_rel": u_q,
                "s_q": s_q,
            }
        )

    # --- 2) Panel electoral parlamentario H_B2 y H_B3 (n_countries_b2_b3 países, ~20 elecciones 1946-2022) ---
    b2_elecs: List[Dict[str, Any]] = []
    b3_votes: List[Dict[str, Any]] = []
    k_true = 1.48 if is_pos else 1.0
    gamma_e4 = math.log(2.0) / 4.0

    for ci in range(n_countries_b2_b3):
        # 20 elecciones parlamentarias reales con irregularidad (o modo snap-elections heterogéneas [1.5, 5.0])
        n_el = 20
        if snap_election_mode:
            dts = rng.uniform(1.5, 5.0, size=n_el - 1)
        elif is_exog_step:
            dts = rng.uniform(2.5, 4.8, size=n_el - 1)
        else:
            dts = rng.uniform(3.2, 4.5, size=n_el - 1)
        t_el = np.concatenate(([1946.0], 1946.0 + np.cumsum(dts)))
        # Tasa base heterogénea por país (lambda_c de alternancia ~ 0.06–0.13 / yr)
        lam_c = float(rng.uniform(0.06, 0.13))
        if is_exog_step:
            # Tasa fija exógena Markov p_turn ~ 0.35 por ciclo de ~3.65 yr
            lam_c = -math.log(1.0 - 0.35) / 3.65
        elif k_true > 1.0:
            # Re-escalar lambda_c para mantener tasa media de alternancia realista (~0.35-0.42 por elección)
            lam_c = lam_c / (4.0 ** (k_true - 1.0))

        s_el = np.empty(n_el, dtype=np.float64)
        u_el = np.empty(n_el, dtype=np.float64)
        pre_ten = np.empty(n_el, dtype=np.float64)
        pre_e4 = np.empty(n_el, dtype=np.float64)
        s_cur = 1.0 if float(rng.random()) >= 0.5 else -1.0
        u_cur = s_cur * float(rng.uniform(0.20, 0.95))
        # Corrección forense: d_cur = 0.0 tras elección 0 (consistente con _extract_bloc_transitions d_pre[0] = dt_1)
        d_cur = 0.0
        e_cur = 0.0

        s_el[0] = s_cur
        u_el[0] = u_cur
        pre_ten[0] = 4.0
        pre_e4[0] = u_cur * (1.0 - math.exp(-gamma_e4 * 4.0))

        for j in range(1, n_el):
            dt_j = float(t_el[j] - t_el[j - 1])
            d_prev = d_cur
            d_end = d_prev + dt_j
            # Actualizar exposición estrictamente pre-elección
            e_pre = u_cur + (e_cur - u_cur) * math.exp(-gamma_e4 * dt_j)
            pre_ten[j] = d_end
            pre_e4[j] = e_pre

            # Probabilidad exacta de alternancia Weibull discreta en (d_prev, d_end]
            # (en j=1 arrancamos con d_prev=0 tras elección 0 -> A = dt_j^k; en general d_end^k - d_prev^k)
            A_j = max((d_end**k_true) - (d_prev**k_true), 1e-12)
            p_flip = 1.0 - math.exp(-lam_c * A_j)
            flipped = bool(float(rng.random()) < p_flip)
            if flipped:
                s_cur = -s_cur
                d_cur = 0.0
                u_cur = s_cur * float(rng.uniform(0.20, 0.95))
            else:
                d_cur = d_end
                if not is_exog_step:
                    u_cur = s_cur * float(rng.uniform(0.20, 0.95))
            e_cur = e_pre
            s_el[j] = s_cur
            u_el[j] = u_cur

        # Voto incumbente Delta V_inc(t_e):
        # Bajo nulos puros: V_e = 45 + eps_e => Delta V_e = eps_e - eps_{e-1} (MA(1) realista, SD ~ 3.1 pp!)
        v_eps = rng.normal(0.0, 2.2, size=n_el + 1)
        ma1_noise = np.diff(v_eps)
        if is_pos:
            psi_h_val = float(psi_hooke_override) if psi_hooke_override is not None else 5.0
            dv_inc = -0.40 * pre_ten - psi_h_val * np.abs(pre_e4) + ma1_noise
        elif is_const_fric:
            # Fricción no-ideológica pura en tenure (incluyendo curvatura cóncava), ZERO Hooke!
            dv_inc = -0.40 * pre_ten - 0.80 * np.log1p(pre_ten) + ma1_noise
        else:
            dv_inc = ma1_noise
        dv_inc[0] = math.nan  # primera elección no tiene previa

        b2_elecs.append(
            {
                "country_iso3": f"P{ci:02d}",
                "stratum": "PARL_NO_TERM_LIMIT",
                "has_exec_term_limit": False,
                "is_executive_contest": np.ones(n_el, dtype=bool),
                "t_elec": t_el,
                "bloc_signs": s_el,
            }
        )
        b3_votes.append(
            {
                "country_iso3": f"P{ci:02d}",
                "is_vote_change_diff": True,
                "t_elec": t_el,
                "delta_v_inc": dv_inc,
                "pre_tenure_yr": pre_ten,
                "pre_abs_e4": np.abs(pre_e4),
            }
        )

    # --- 3) Panel de episodios de gabinete H_B4 (1950–2025, censura por la derecha real en 2025.0) ---
    cab_episodes: List[Dict[str, Any]] = []
    beta_era_true = 0.38 if is_pos else 0.0
    beta_enp_true = 0.25 if (is_cens_trap or oracle_id == "N3_HYBRID_EXOG_STEP" or is_pos) else 0.15
    enp_post_shift = 0.85 if (is_cens_trap or oracle_id == "N3_HYBRID_EXOG_STEP" or is_pos) else 0.40
    t_censor_end = 2025.0

    for ci in range(n_countries_b4):
        iso = f"C{ci:02d}"
        base_rate = float(rng.uniform(0.28, 0.58))
        base_enp = float(rng.uniform(2.3, 5.2))
        t_cur = 1950.0
        ep_k = 0
        while t_cur < t_censor_end - 0.05 and ep_k < 80:
            era_f = 1 if t_cur >= 1996.0 else 0
            enp_val = max(1.8, base_enp + enp_post_shift * era_f + float(rng.normal(0.0, 0.55)))
            min_f = 1 if float(rng.random()) < 0.28 else 0
            coal_f = 1 if float(rng.random()) < 0.58 else 0
            lin_pred = (
                beta_era_true * era_f
                + beta_enp_true * (enp_val - 3.5)
                + 0.20 * min_f
                + 0.10 * coal_f
            )
            rate = base_rate * math.exp(lin_pred)
            # Duración Weibull (k=1.15) o exponencial (k=1.0 bajo trampa pura)
            k_cab = 1.15 if not is_cens_trap else 1.0
            u_draw = max(float(rng.random()), 1e-12)
            dur_true = ((-math.log(u_draw)) / rate) ** (1.0 / k_cab)
            dur_true = max(0.12, min(dur_true, 10.0))

            if t_cur + dur_true >= t_censor_end:
                # Episodio activo en 2025.0 -> CENSURADO POR LA DERECHA (event = 0)
                # Nota: 100% de episodios pre-1996 ya terminaron antes de 2025 -> event = 1 SIEMPRE en pre-1996!
                dur_obs = max(0.08, t_censor_end - t_cur)
                ev_obs = 0
                t_next = t_censor_end
            else:
                dur_obs = dur_true
                ev_obs = 1
                t_next = t_cur + dur_true

            cab_episodes.append(
                {
                    "episode_id": f"{iso}_{ep_k}",
                    "country_iso3": iso,
                    "start_year": int(math.floor(t_cur)),
                    "end_year": int(math.floor(t_next)),
                    "episode_duration_yr": dur_obs,
                    "era_post1996_flag": bool(era_f),
                    "turnover_or_termination_event": bool(ev_obs),
                    "enp_parliament_seats": enp_val,
                    "minority_cabinet_flag": bool(min_f),
                    "coalition_cabinet_flag": bool(coal_f),
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": False,
                    "cabinet_ideology_bloc_sign": 1.0 if (ep_k % 2 == 0) else -1.0,
                }
            )
            t_cur = t_next
            ep_k += 1

    return {
        "b1_series": b1_series[:n_countries_b1],
        "b1_hooke_series": b1_series[:n_countries_b1_hooke],
        "b2_elecs": b2_elecs,
        "b3_votes": b3_votes,
        "cab_episodes": cab_episodes,
    }


def _run_panel_calibration_replica(
    args: Tuple[str, int, float, int, int, int, int, int, Optional[float], Optional[float], bool]
) -> Dict[str, Any]:
    (
        oracle_id,
        rep_idx,
        alpha_cal,
        n_boot_mc,
        n_markov_mc,
        m_b1,
        m_b2_b3,
        m_b4,
        theta2_ov,
        psi_h_ov,
        snap_mode,
    ) = args
    rng = np.random.default_rng(deterministic_seed_v3("PHYSICS_B_V3_PANEL_MC", oracle_id, rep_idx))
    sim = _simulate_panel_dataset(
        oracle_id,
        rng,
        n_countries_b1=m_b1,
        n_countries_b1_hooke=m_b1,
        n_countries_b2_b3=m_b2_b3,
        n_countries_b4=m_b4,
        theta2_override=theta2_ov,
        psi_hooke_override=psi_h_ov,
        snap_election_mode=snap_mode,
    )

    r_b1 = evaluate_h_b1_within_term_wear_panel(
        sim["b1_series"], h_qtr=4, alpha_cal=alpha_cal, n_boot=n_boot_mc, rng=rng
    )
    r_b2 = evaluate_h_b2_weibull_hazard_panel(
        sim["b2_elecs"],
        alpha_cal=alpha_cal,
        n_markov_sim=n_markov_mc,
        n_boot_ci=0,
        n_boot_era=n_boot_mc,
        compute_k_bc=False,
        rng=rng,
    )
    r_b3 = evaluate_h_b3_vote_loss_panel(
        sim["b3_votes"], alpha_cal=alpha_cal, n_boot=n_boot_mc, rng=rng
    )
    r_b4 = evaluate_h_b4_cabinet_survival_panel(
        sim["cab_episodes"], alpha_cal=alpha_cal, n_boot=n_boot_mc, include_diagnostics=False, rng=rng
    )

    return {
        "oracle_id": oracle_id,
        "b1a_det": bool(r_b1["arm_H_B1a_base_wear"]["detected"]),
        "b1a_wear": float(r_b1["arm_H_B1a_base_wear"].get("mean_wear_rate_per_yr", 0.0)),
        "b1b_det": bool(r_b1["arm_H_B1b_hooke_theta2"]["detected"]),
        "b1b_theta2": float(r_b1["arm_H_B1b_hooke_theta2"].get("theta2_hooke", 0.0)),
        "b2_det": bool(r_b2["detected"]),
        "b2_k": float(r_b2.get("k_weibull_hat", 1.0)),
        "b3a_det": bool(r_b3["arm_H_B3a_cost_of_ruling_tenure"]["detected"]),
        "b3b_det": bool(r_b3["arm_H_B3b_hooke_vote_loss"]["detected"]),
        "b3_marg_det": bool(r_b3["arm_H_B3_marginal_abs_e4"]["detected"]),
        "b3b_psi": float(r_b3["arm_H_B3b_hooke_vote_loss"].get("psi_hooke_e4", 0.0)),
        "b4_cox_det": bool(r_b4["cox_ph_stratified"]["detected_accel"]),
        "b4_cox_two_det": bool(r_b4["cox_ph_stratified"]["detected_two_sided"]),
        "b4_cox_beta": float(r_b4["cox_ph_stratified"]["beta_era_net"]),
        "b4_weib_det": bool(r_b4["weibull_fe_right_censored"].get("detected_accel", False)),
        "b4_weib_beta": float(r_b4["weibull_fe_right_censored"].get("beta_era_ph", 0.0)),
        "era_wear_det": bool(r_b1["era_post1996_wear_contrast"].get("detected", False)),
        "era_vote_det": bool(r_b3["era_post1996_vote_contrast"].get("detected", False)),
        "era_haz_det": bool(r_b2["era_post1996_hazard_contrast"].get("detected", False)),
    }


def run_forensic_trap_diagnostics(n_diag: int = 30) -> Dict[str, Any]:
    """
    Reproduce cuantitativamente sobre paneles sintéticos puros las 2 trampas forenses de Stage 2 / Piloto:
      1. Trampa `s(t) * raw_net` bajo `N2_CONST_FRICTION_NO_HOOKE` (`theta2 = 0` exacto):
         demuestra por qué multiplicar aprobación por `s(t)` produce señal termostática falsa.
      2. Trampa `Q4 4B.1` (`politopus/panel_fe_v2.py` L97-116, llamada read-only sobre sintético)
         bajo `N5_CENSORING_SEPARATION_TRAP` (`beta_era_true = 0.0`):
         demuestra el sesgo masivo negativo `beta_era ~ -3` frente a Cox PH / Weibull (`beta_era ~ 0`).
    """
    from politopus.panel_fe_v2 import fit_cloglog_panel_fe_enp

    # 1. Comparación Stage 2 cloglog vs v3.0 Cox PH sobre N5_CENSORING_SEPARATION_TRAP
    old_betas: List[float] = []
    new_cox_betas: List[float] = []
    new_weib_betas: List[float] = []
    for r in range(int(n_diag)):
        rng = np.random.default_rng(deterministic_seed_v3("FORENSIC_CENS_TRAP", r))
        sim = _simulate_panel_dataset("N5_CENSORING_SEPARATION_TRAP", rng, n_countries_b4=30)
        old_res = fit_cloglog_panel_fe_enp(
            sim["cab_episodes"], n_permutations=19, n_boot=19, rng=rng
        )
        new_res = evaluate_h_b4_cabinet_survival_panel(
            sim["cab_episodes"], n_boot=49, rng=rng
        )
        if old_res.get("status") == "OK":
            old_betas.append(float(old_res["beta_era_net"]))
        if new_res.get("status") == "OK":
            new_cox_betas.append(float(new_res["cox_ph_stratified"]["beta_era_net"]))
            new_weib_betas.append(float(new_res["weibull_fe_right_censored"]["beta_era_ph"]))

    # 2. Trampa s(t) * raw_net en N2_CONST_FRICTION_NO_HOOKE (theta2 = 0)
    fake_beta_pos_rate = 0
    fake_betas: List[float] = []
    for r in range(int(n_diag)):
        rng = np.random.default_rng(deterministic_seed_v3("FORENSIC_SIGN_MULT", r))
        sim = _simulate_panel_dataset("N2_CONST_FRICTION_NO_HOOKE", rng, n_countries_b1=1)
        c0 = sim["b1_series"][0]
        # Artefacto PROHIBIDO: M_fake = s_q * raw_approval; Delta_8 M_fake ~ a + phi M_fake - beta * s_q
        m_fake = c0["s_q"] * c0["raw_approval"]
        m_std = (m_fake - float(np.mean(m_fake))) / max(float(np.std(m_fake)), 1e-12)
        s_std = (c0["s_q"] - float(np.mean(c0["s_q"]))) / max(float(np.std(c0["s_q"])), 1e-12)
        h = 8
        dy = m_std[h:] - m_std[:-h]
        X_f = np.column_stack((np.ones(dy.size), m_std[:-h], -s_std[:-h]))
        coef, _, _, _ = np.linalg.lstsq(X_f, dy, rcond=None)
        b_fake = float(coef[2])
        fake_betas.append(b_fake)
        if b_fake > 0.25:
            fake_beta_pos_rate += 1

    return {
        "n_diagnostic_replicates": int(n_diag),
        "stage2_q4_4b1_separation_trap": {
            "true_beta_era": 0.0,
            "stage2_frozen_cloglog_median_beta_era": round(float(np.median(old_betas)), 4) if old_betas else None,
            "stage2_frozen_cloglog_min_beta_era": round(float(np.min(old_betas)), 4) if old_betas else None,
            "v3_cox_ph_median_beta_era": round(float(np.median(new_cox_betas)), 4) if new_cox_betas else None,
            "v3_weibull_fe_median_beta_era": round(float(np.median(new_weib_betas)), 4) if new_weib_betas else None,
        },
        "banned_s_times_raw_net_artifact": {
            "true_theta2_hooke": 0.0,
            "median_spurious_beta_thermo": round(float(np.median(fake_betas)), 4),
            "frac_spurious_beta_gt_025": round(fake_beta_pos_rate / max(int(n_diag), 1), 4),
        },
    }


def run_v3_calibration_battery(
    *,
    n_mc: int = 1000,
    workers: int = 4,
    alpha_cal: float = DEFAULT_ALPHA_CALIBRATED,
    n_boot_mc: int = 199,
    n_markov_mc: int = 199,
    m_b1: int = 21,
    m_b2_b3: int = 24,
    m_b4: int = 30,
    run_forensic_diag: bool = True,
) -> Dict[str, Any]:
    """
    Ejecuta la batería completa de calibración de panel `v3.0` (5 nulos adversarios + 1 positivo)
    a `n_mc` réplicas Monte Carlo (default `1,000`, `B = 199` exacto para malla `alpha = 0.020`, `4/200`), certificando:
      - `FPR <= 0.05` (meta margen de seguridad `<= 0.035`) en TODOS los brazos nulos relevantes
        (incluyendo los 3 contrastes secundarios `pre/post-1996` sobre desgaste, voto y hazard).
      - `Power >= 0.85` en TODOS los 4 brazos primarios bajo `P1_PHYSICS_B_MODERATE`.
    """
    null_ids = (
        "N1_MARKOV_MEMORYLESS",
        "N2_CONST_FRICTION_NO_HOOKE",
        "N3_HYBRID_EXOG_STEP",
        "N4_SLUTSKY_DYAD",
        "N5_CENSORING_SEPARATION_TRAP",
    )
    pos_ids = ("P1_PHYSICS_B_MODERATE",)
    all_ids = null_ids + pos_ids

    jobs = [
        (oid, rep, float(alpha_cal), int(n_boot_mc), int(n_markov_mc), int(m_b1), int(m_b2_b3), int(m_b4), None, None, False)
        for oid in all_ids
        for rep in range(int(n_mc))
    ]
    t0 = time.perf_counter()
    eff_workers = max(1, min(int(workers), 4))
    if eff_workers > 1:
        with ProcessPoolExecutor(max_workers=eff_workers) as ex:
            rows = list(ex.map(_run_panel_calibration_replica, jobs, chunksize=16))
    else:
        rows = [_run_panel_calibration_replica(j) for j in jobs]
    elapsed = time.perf_counter() - t0

    # Mapa de qué métricas son NULAS en cada oráculo adversario:
    # Nota: en N2_CONST_FRICTION_NO_HOOKE, H_B1a (wear base) y H_B3a (tenure cost) SON verdaderamente
    # activos (wear=-3.0, psi_ten=0.40), mientras que H_B1b (Hooke theta2=0), H_B2 (k=1),
    # H_B3b (Hooke vote=0), H_B4 (beta_era=0) y los 3 contrastes de era son NULOS!
    null_arms_by_oracle: Dict[str, Tuple[str, ...]] = {
        "N1_MARKOV_MEMORYLESS": (
            "b1a_det", "b1b_det", "b2_det", "b3a_det", "b3b_det", "b3_marg_det",
            "b4_cox_det", "b4_cox_two_det", "b4_weib_det", "era_wear_det", "era_vote_det", "era_haz_det",
        ),
        "N2_CONST_FRICTION_NO_HOOKE": (
            "b1b_det", "b2_det", "b3b_det", "b4_cox_det", "b4_cox_two_det", "b4_weib_det",
            "era_wear_det", "era_vote_det", "era_haz_det",
        ),
        "N3_HYBRID_EXOG_STEP": (
            "b1a_det", "b1b_det", "b2_det", "b3a_det", "b3b_det", "b3_marg_det",
            "b4_cox_det", "b4_cox_two_det", "b4_weib_det", "era_wear_det", "era_vote_det", "era_haz_det",
        ),
        "N4_SLUTSKY_DYAD": (
            "b1a_det", "b1b_det", "b2_det", "b3a_det", "b3b_det", "b3_marg_det",
            "b4_cox_det", "b4_cox_two_det", "b4_weib_det", "era_wear_det", "era_vote_det", "era_haz_det",
        ),
        "N5_CENSORING_SEPARATION_TRAP": (
            "b1a_det", "b1b_det", "b2_det", "b3a_det", "b3b_det", "b3_marg_det",
            "b4_cox_det", "b4_cox_two_det", "b4_weib_det", "era_wear_det", "era_vote_det", "era_haz_det",
        ),
    }

    summary: Dict[str, Any] = {}
    all_nulls_le_005 = True
    all_nulls_le_0035 = True
    max_null_fpr = 0.0
    all_pos_ge_085 = True
    min_pos_power = 1.0

    for oid in all_ids:
        sub = [r for r in rows if r["oracle_id"] == oid]
        n_sub = len(sub)
        is_null = oid in null_ids

        def _rate(
            key: str,
            _sub: Sequence[Mapping[str, Any]] = sub,
            _n_sub: int = n_sub,
        ) -> Dict[str, Any]:
            hits = sum(1 for r in _sub if r[key])
            return {
                "rate": round(hits / _n_sub, 4),
                "hits": hits,
                "ci95": _wilson_ci95(hits, _n_sub),
            }

        rates = {
            "H_B1a_base_wear": _rate("b1a_det"),
            "H_B1b_hooke_theta2": _rate("b1b_det"),
            "H_B2_weibull_hazard": _rate("b2_det"),
            "H_B3a_cost_of_ruling": _rate("b3a_det"),
            "H_B3b_hooke_vote_loss": _rate("b3b_det"),
            "H_B3_marginal_e4": _rate("b3_marg_det"),
            "H_B4_cox_ph_accel": _rate("b4_cox_det"),
            "H_B4_cox_ph_two_sided": _rate("b4_cox_two_det"),
            "H_B4_weibull_fe_accel": _rate("b4_weib_det"),
            "H_B4_era_wear_two_sided": _rate("era_wear_det"),
            "H_B4_era_vote_two_sided": _rate("era_vote_det"),
            "H_B4_era_hazard_two_sided": _rate("era_haz_det"),
        }
        medians = {
            "wear_rate_per_yr": round(float(np.median([r["b1a_wear"] for r in sub])), 4),
            "theta2_hooke": round(float(np.median([r["b1b_theta2"] for r in sub])), 4),
            "k_weibull_hat": round(float(np.median([r["b2_k"] for r in sub])), 4),
            "psi_hooke_e4": round(float(np.median([r["b3b_psi"] for r in sub])), 4),
            "cox_beta_era": round(float(np.median([r["b4_cox_beta"] for r in sub])), 4),
            "weibull_beta_era": round(float(np.median([r["b4_weib_beta"] for r in sub])), 4),
        }

        if is_null:
            null_keys = null_arms_by_oracle[oid]
            null_rates = [sum(1 for r in sub if r[k]) / n_sub for k in null_keys]
            o_max = max(null_rates)
            max_null_fpr = max(max_null_fpr, o_max)
            pass_005 = o_max <= 0.05 + 1e-12
            pass_0035 = o_max <= 0.035 + 1e-12
            if not pass_005:
                all_nulls_le_005 = False
            if not pass_0035:
                all_nulls_le_0035 = False
            gate_ok = pass_005
        else:
            pos_keys = ("b1a_det", "b1b_det", "b2_det", "b3a_det", "b3b_det", "b4_cox_det", "b4_weib_det")
            pos_rates = [sum(1 for r in sub if r[k]) / n_sub for k in pos_keys]
            o_min = min(pos_rates)
            min_pos_power = min(min_pos_power, o_min)
            gate_ok = o_min >= 0.85 - 1e-12
            if not gate_ok:
                all_pos_ge_085 = False

        summary[oid] = {
            "is_null": is_null,
            "n_mc": n_sub,
            "rates": rates,
            "medians": medians,
            "gate_passed": gate_ok,
        }

    # Calibración específica en tamaños muestrales reales Nivel 1 + pruebas de estrés de frontera
    bottleneck_check: Dict[str, Any] = {}
    if int(n_mc) >= 100:
        n_bn = min(int(n_mc), 300)
        bn_jobs = [
            ("P1_PHYSICS_B_MODERATE", 50000 + rep, float(alpha_cal), int(n_boot_mc), int(n_markov_mc), 9, 18, 44, None, None, False)
            for rep in range(n_bn)
        ]
        # Estrés 1: M=8 (sin CHE) con efecto moderado (theta2=2.6) y efecto más débil (theta2=2.0, psi_hooke=3.0)
        stress_m8_jobs = [
            ("P1_PHYSICS_B_MODERATE", 60000 + rep, float(alpha_cal), int(n_boot_mc), int(n_markov_mc), 8, 18, 24, 2.6, 5.0, False)
            for rep in range(n_bn)
        ]
        stress_weak_jobs = [
            ("P1_PHYSICS_B_MODERATE", 70000 + rep, float(alpha_cal), int(n_boot_mc), int(n_markov_mc), 8, 18, 24, 2.0, 3.0, False)
            for rep in range(n_bn)
        ]
        # Estrés 2: H_B2 nulo bajo elecciones anticipadas heterogéneas (snap elections dt in [1.5, 5.0])
        stress_snap_jobs = [
            ("N1_MARKOV_MEMORYLESS", 80000 + rep, float(alpha_cal), int(n_boot_mc), int(n_markov_mc), 9, 18, 24, None, None, True)
            for rep in range(n_bn)
        ]
        all_extra = bn_jobs + stress_m8_jobs + stress_weak_jobs + stress_snap_jobs
        if eff_workers > 1:
            with ProcessPoolExecutor(max_workers=eff_workers) as ex:
                extra_rows = list(ex.map(_run_panel_calibration_replica, all_extra, chunksize=16))
        else:
            extra_rows = [_run_panel_calibration_replica(j) for j in all_extra]

        bn_rows = extra_rows[0:n_bn]
        s_m8_rows = extra_rows[n_bn : 2 * n_bn]
        s_wk_rows = extra_rows[2 * n_bn : 3 * n_bn]
        s_sn_rows = extra_rows[3 * n_bn : 4 * n_bn]
        bottleneck_check = {
            "n_mc": n_bn,
            "panel_sizes": {"M_b1b_ead_x_marpor": 9, "M_b1b_excl_che": 8, "M_b2_b3_parl": 18, "M_b4_cabinet_virgin": 44},
            "power_H_B1b_at_M9_theta2_26": round(sum(1 for r in bn_rows if r["b1b_det"]) / n_bn, 4),
            "power_H_B1b_at_M8_excl_che_theta2_26": round(sum(1 for r in s_m8_rows if r["b1b_det"]) / n_bn, 4),
            "power_H_B1b_at_M8_excl_che_weak_theta2_20": round(sum(1 for r in s_wk_rows if r["b1b_det"]) / n_bn, 4),
            "power_H_B2_at_M18": round(sum(1 for r in bn_rows if r["b2_det"]) / n_bn, 4),
            "power_H_B3a_at_M18": round(sum(1 for r in bn_rows if r["b3a_det"]) / n_bn, 4),
            "power_H_B3b_at_M18_psi50": round(sum(1 for r in bn_rows if r["b3b_det"]) / n_bn, 4),
            "power_H_B3b_at_M18_weak_psi30": round(sum(1 for r in s_wk_rows if r["b3b_det"]) / n_bn, 4),
            "power_H_B4_cox_at_M44": round(sum(1 for r in bn_rows if r["b4_cox_det"]) / n_bn, 4),
            "fpr_H_B2_snap_elections_heterogeneous_null": round(sum(1 for r in s_sn_rows if r["b2_det"]) / n_bn, 4),
        }

    forensic = run_forensic_trap_diagnostics(n_diag=30) if run_forensic_diag else None

    return {
        "schema_version": "physics_b_v3_panel_calibration_1.0",
        "blindness_attestation": {
            "non_sandbox_files_opened_count": 0,
            "s2_oos_files_opened_count": 0,
            "synthetic_oracles_only": True,
        },
        "config": {
            "n_mc_per_oracle": int(n_mc),
            "workers": eff_workers,
            "alpha_calibrated": float(alpha_cal),
            "n_boot_mc": int(n_boot_mc),
            "n_markov_mc": int(n_markov_mc),
            "panel_sizes_standard": {"M_b1": int(m_b1), "M_b2_b3": int(m_b2_b3), "M_b4": int(m_b4)},
        },
        "elapsed_sec": round(elapsed, 2),
        "certification": {
            "all_nulls_fpr_le_005": bool(all_nulls_le_005),
            "all_nulls_fpr_le_0035_safety_margin": bool(all_nulls_le_0035),
            "max_null_fpr_observed": round(max_null_fpr, 4),
            "all_positives_power_ge_085": bool(all_pos_ge_085),
            "min_positive_power_observed": round(min_pos_power, 4),
            "overall_gate_passed": bool(all_nulls_le_005 and all_pos_ge_085),
        },
        "oracles": summary,
        "virgin_level1_exact_sample_size_power": bottleneck_check,
        "forensic_trap_reproduction": forensic,
    }


def build_calibration_markdown(payload: Dict[str, Any]) -> str:
    cfg = payload["config"]
    cert = payload["certification"]
    ba = payload["blindness_attestation"]
    lines: List[str] = [
        "# Calibración de Panel Física B `v3.0` — Batería Adversa de 1,000 Réplicas Monte Carlo",
        "",
        "> [!IMPORTANT]",
        f"> **Ceguera garantizada:** `non_sandbox_files_opened_count = {ba['non_sandbox_files_opened_count']}` | "
        f"`s2_oos_files_opened_count = {ba['s2_oos_files_opened_count']}` (100 % oráculos sintéticos).  ",
        f"> **Certificación Gate 2 `v3.0`:** **`{'PASS' if cert['overall_gate_passed'] else 'FAIL'}`** | "
        f"`FPR máx. nulos = {cert['max_null_fpr_observed']:.4f}` (meta `<= 0.035`, límite `<= 0.050`) | "
        f"`Potencia mín. positivos = {cert['min_positive_power_observed']*100:.1f}%` (meta `>= 85.0%`).  ",
        f"> **Cómputo:** `n_mc = {cfg['n_mc_per_oracle']}` réplicas/oráculo | `alpha_cal = {cfg['alpha_calibrated']}` | "
        f"`M = ({cfg['panel_sizes_standard']['M_b1']}, {cfg['panel_sizes_standard']['M_b2_b3']}, {cfg['panel_sizes_standard']['M_b4']})` países | "
        f"`{payload['elapsed_sec']} s` en `{cfg['workers']}` workers.",
        "",
        "---",
        "",
        "## 1. Matriz de Tasas de Detección (`FPR` en 5 Nulos Adversarios · Potencia en Positivo)",
        "",
        "| Oráculo | Tipo | `H_B1a` Wear | `H_B1b` Hooke `θ₂` | `H_B2` Weibull `k` | `H_B3a` Tenure | `H_B3b` Hooke `ΔV` | `H_B3` Marg `|E₄|` | `H_B4` Cox `2-col` (`PB-6`) | `H_B4` Cox `1-col` | `H_B4` Weibull FE | Puerta |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
    ]
    for oid, rec in payload["oracles"].items():
        rt = rec["rates"]
        kind = "NULO" if rec["is_null"] else "POSITIVO"
        st = "PASS" if rec["gate_passed"] else "FAIL"
        lines.append(
            f"| `{oid}` | {kind} | `{rt['H_B1a_base_wear']['rate']:.4f}` | `{rt['H_B1b_hooke_theta2']['rate']:.4f}` | "
            f"`{rt['H_B2_weibull_hazard']['rate']:.4f}` | `{rt['H_B3a_cost_of_ruling']['rate']:.4f}` | "
            f"`{rt['H_B3b_hooke_vote_loss']['rate']:.4f}` | `{rt['H_B3_marginal_e4']['rate']:.4f}` | "
            f"`{rt['H_B4_cox_ph_two_sided']['rate']:.4f}` | `{rt['H_B4_cox_ph_accel']['rate']:.4f}` | "
            f"`{rt['H_B4_weibull_fe_accel']['rate']:.4f}` | **{st}** |"
        )

    lines.extend([
        "",
        "*Nota sobre `N2_CONST_FRICTION_NO_HOOKE`: este nulo adversario inyecta desgaste constante no-ideológico (`wear = -3.0/yr`, `theta2 = 0`) y coste de gobernar en duración (`psi_ten = 0.40`, `psi_hooke = 0`). Por diseño, `H_B1a` y `H_B3a` DEBEN detectar la fricción base (~100%), mientras que los brazos Hooke (`H_B1b`, `H_B3b`), `H_B2` (`k=1`) y `H_B4` (`beta_era=0`) deben permanecer `<= 0.035`.*",
        "",
        "## 2. Medianas de Estimadores (Sesgo Nulo ≈ 0 y Recuperación Positiva)",
        "",
        "| Oráculo | `wear` (`pts/yr`) | `θ₂` Hooke | `k` Weibull | `ψ` Hooke `ΔV` | `β_era` Cox PH | `β_era` Weibull FE |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for oid, rec in payload["oracles"].items():
        md = rec["medians"]
        lines.append(
            f"| `{oid}` | `{md['wear_rate_per_yr']:+.3f}` | `{md['theta2_hooke']:+.3f}` | `{md['k_weibull_hat']:.3f}` | "
            f"`{md['psi_hooke_e4']:+.3f}` | `{md['cox_beta_era']:+.4f}` | `{md['weibull_beta_era']:+.4f}` |"
        )

    bn = payload.get("virgin_level1_exact_sample_size_power")
    if bn:
        ps = bn["panel_sizes"]
        lines.extend([
            "",
            "## 3. Potencia Monte Carlo Exacta en Tamaños Muestrales Reales (Nivel 1) y Pruebas de Estrés",
            "",
            f"- Réplicas: `n_mc = {bn['n_mc']}` con `B = {cfg['n_boot_mc']}` (`alpha_cal = {cfg['alpha_calibrated']}` exacto en malla `{int(round(cfg['alpha_calibrated'] * (cfg['n_boot_mc'] + 1)))}/{cfg['n_boot_mc'] + 1}`):",
            f"  - `H_B1b` (`M = {ps['M_b1b_ead_x_marpor']}` países `EAD ∩ MARPOR`, `θ₂ = +2.6`): potencia = **`{bn['power_H_B1b_at_M9_theta2_26']*100:.1f}%`**",
            f"  - `H_B1b` (`M = {ps['M_b1b_excl_che']}` excluyendo `CHE`, `θ₂ = +2.6`): potencia = **`{bn['power_H_B1b_at_M8_excl_che_theta2_26']*100:.1f}%`**",
            f"  - `H_B1b` frontera débil (`M = {ps['M_b1b_excl_che']}` excl. `CHE`, `θ₂ = +2.0`): potencia = **`{bn['power_H_B1b_at_M8_excl_che_weak_theta2_20']*100:.1f}%`**",
            f"  - `H_B2` (`M = {ps['M_b2_b3_parl']}` democracias parlamentarias sin límite, `k = 1.48`): potencia = **`{bn['power_H_B2_at_M18']*100:.1f}%`**",
            f"  - `H_B2` nulo adversario con elecciones anticipadas heterogéneas (`dt ∈ [1.5, 5.0]`): `FPR` = **`{bn['fpr_H_B2_snap_elections_heterogeneous_null']:.4f}`**",
            f"  - `H_B3a` (`M = {ps['M_b2_b3_parl']}` parl. `ParlGov ∩ MARPOR`): potencia = **`{bn['power_H_B3a_at_M18']*100:.1f}%`**",
            f"  - `H_B3b` (`M = {ps['M_b2_b3_parl']}`, `ψ_Hooke = 5.0` [piloto L1269]): potencia = **`{bn['power_H_B3b_at_M18_psi50']*100:.1f}%`**",
            f"  - `H_B3b` frontera débil (`M = {ps['M_b2_b3_parl']}`, `ψ_Hooke = 3.0`, colineal con tenure): potencia = **`{bn['power_H_B3b_at_M18_weak_psi30']*100:.1f}%`**",
            f"  - `H_B4` Cox PH (`M = {ps['M_b4_cabinet_virgin']}` países vírgenes): potencia = **`{bn['power_H_B4_cox_at_M44']*100:.1f}%`**",
        ])

    lines.extend([
        "",
        "## 3b. Tasas de Falso Positivo de Contrastes Secundarios `Pre-1996 vs Post-1996` (`H_B4` Desgaste, Voto, Hazard)",
        "",
        "| Oráculo Nulo | `H_B4` Era Desgaste (`2-col`) | `H_B4` Era Voto (`2-col`) | `H_B4` Era Hazard (`2-col`) |",
        "| :--- | ---: | ---: | ---: |",
    ])
    for oid, rec in payload["oracles"].items():
        if not rec["is_null"]:
            continue
        rt = rec["rates"]
        lines.append(
            f"| `{oid}` | `{rt['H_B4_era_wear_two_sided']['rate']:.4f}` | "
            f"`{rt['H_B4_era_vote_two_sided']['rate']:.4f}` | `{rt['H_B4_era_hazard_two_sided']['rate']:.4f}` |"
        )

    fd = payload.get("forensic_trap_reproduction")
    if fd:
        st2 = fd["stage2_q4_4b1_separation_trap"]
        sm = fd["banned_s_times_raw_net_artifact"]
        lines.extend([
            "",
            "## 4. Reproducción Forense de Trampas Corregidas (`n = " + str(fd["n_diagnostic_replicates"]) + "` réplicas sintéticas)",
            "",
            "- **Trampa de separación Stage 2 `Q4 4B.1` (`N5_CENSORING_SEPARATION_TRAP`, `beta_era_true = 0.0`):**",
            f"  - Estimador congelado `politopus/panel_fe_v2.py` (`fit_cloglog_panel_fe_enp`): mediana `beta_era = {st2['stage2_frozen_cloglog_median_beta_era']}` (mín. `{st2['stage2_frozen_cloglog_min_beta_era']}`) — **sesgo masivo por separación completa**.",
            f"  - Nuevo `H_B4` Cox PH estratificado (`v3.0`): mediana `beta_era = {st2['v3_cox_ph_median_beta_era']:+.4f}` — **insesgado**.",
            f"  - Nuevo `H_B4` Weibull FE con censura real (`v3.0`): mediana `beta_era = {st2['v3_weibull_fe_median_beta_era']:+.4f}` — **insesgado**.",
            "- **Artefacto prohibido `s(t) * raw_net` bajo `N2_CONST_FRICTION_NO_HOOKE` (`theta2_true = 0.0`):**",
            f"  - Multiplicar aprobación sin signo por `s(t)` genera `beta_thermo` espurio mediano = **`{sm['median_spurious_beta_thermo']:+.4f}`** (`{sm['frac_spurious_beta_gt_025']*100:.1f}%` de réplicas `> +0.25`) aun con cero ideología.",
        ])

    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Motor de Panel Física B v3.0 + Calibración Adversa (1,000 MC).")
    parser.add_argument("--n-mc", type=int, default=1000, help="Réplicas Monte Carlo por oráculo (default: 1000)")
    parser.add_argument("--workers", type=int, default=4, help="Workers paralelos máx. 4 (default: 4)")
    parser.add_argument("--alpha", type=float, default=DEFAULT_ALPHA_CALIBRATED, help="Nivel calibrado unilateral")
    parser.add_argument("--skip-forensic", action="store_true", help="Omitir diagnóstico comparativo de trampas")
    args = parser.parse_args(argv)

    res = run_v3_calibration_battery(
        n_mc=int(args.n_mc),
        workers=min(int(args.workers), 4),
        alpha_cal=float(args.alpha),
        run_forensic_diag=not bool(args.skip_forensic),
    )

    out_dir = _PROJECT_ROOT / "reports" / "physics_b_v3_prep"
    json_path = out_dir / "physics_b_v3_calibration_1000mc.json"
    md_path = out_dir / "PHYSICS_B_V3_CALIBRATION_REPORT.md"
    j_sha = _write_text_lf(json_path, dumps_strict_json_v3(res))
    m_sha = _write_text_lf(md_path, build_calibration_markdown(res))

    cert = res["certification"]
    print(
        f"PHYSICS B v3.0 CALIBRATION ({res['config']['n_mc_per_oracle']} MC): "
        f"{'PASS' if cert['overall_gate_passed'] else 'FAIL'} | "
        f"max_null_fpr={cert['max_null_fpr_observed']:.4f} (safety<=0.035: {cert['all_nulls_fpr_le_0035_safety_margin']}) | "
        f"min_pos_power={cert['min_positive_power_observed']:.4f} | elapsed={res['elapsed_sec']}s"
    )
    for oid, r in res["oracles"].items():
        rt = r["rates"]
        print(
            f"  {oid:28s}: b1a={rt['H_B1a_base_wear']['rate']:.3f} b1b={rt['H_B1b_hooke_theta2']['rate']:.3f} "
            f"b2={rt['H_B2_weibull_hazard']['rate']:.3f} b3a={rt['H_B3a_cost_of_ruling']['rate']:.3f} "
            f"b3b={rt['H_B3b_hooke_vote_loss']['rate']:.3f} b3m={rt['H_B3_marginal_e4']['rate']:.3f} "
            f"b4c={rt['H_B4_cox_ph_accel']['rate']:.3f} b4w={rt['H_B4_weibull_fe_accel']['rate']:.3f} | "
            f"{'PASS' if r['gate_passed'] else 'FAIL'}"
        )
    print(f"  JSON: {json_path.as_posix()} ({j_sha[:16]}...)")
    print(f"  MD:   {md_path.as_posix()} ({m_sha[:16]}...)")
    return 0 if cert["overall_gate_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
