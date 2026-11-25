"""Piloto exploratorio aislado de Física B (Termostato Forzado Híbrido Continuo–Discreto).

Rama aislada `feat/politopus-studio` — 0 modificaciones en `politopus/`, `oracles/`, `etl/`,
`data/`, `docs/`, `reports/gate3_*` ni `master`.

Incorpora los 4 blindajes metodológicos acordados:
  1. Nulo anidado `H0_OU` en `Skill_OOS(h)`: compara `H1_THERMO` (OU + forzamiento) contra
     `H0_OU` ajustado sin forzamiento en walk-forward causal estricto (`h = 4, 8, 12` trimestres;
     `1, 2, 3` años en anual), usando Clark–West (2007) HAC + permutación circular.
  2. `Psi_loop` sin sesgo mecánico (prohibido `corr(Delta u_rel, E_tau)`):
       (a) pérdida de voto incumbente `Delta V_inc(t_e)` en función de tenure / `|E_tau(t_e^-)|`,
       (b) hazard creciente de alternancia vs. nulo Markov sin memoria exacto.
  3. Batería de 4 nulos adversarios (`FPR <= 0.05` OOS): `N2_OU1D`, `N5_OU2D_REV`,
     `N_HYBRID_EXOG_STEP` y `N_SLUTSKY_DYAD`, más 2 positivos (`P_HYBRID_THERMO_MOD`, `P2_THERMOSTAT`).
  4. Cortafuegos Sandbox estricto: acceso exclusivo a `{ESP, USA, GBR, NOR}` (`44` países
     restantes 100 % intocados, `non_sandbox_files_opened_count == 0`), con reporte separado
     de `Tipo A` puro vs `Tipo B` exploratorio y ablación `MARPOR RILE` crudo vs centrado
     parlamentariamente (`R_cab - R_parl`).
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
import datetime as dt_mod
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from etl.connectors.exec_calendar import integrate_wh_exp_stock_zoh, wh_status_at_date
from etl.connectors.parlgov import extract_parlgov_cabinet_episodes_v2, load_parlgov_election_shares
from oracles.nulls import (
    generate_n4_ou1d,
    generate_n5_ou2d_rev,
    simulate_ou_1d_exact,
)
from oracles.positives import generate_p2_thermostat
from oracles.truth import GridDesign, ensure_f64_c
from politopus.surrogates import overdamped_car2_batch

ALLOWED_SANDBOX_ISO3 = frozenset({"ESP", "USA", "GBR", "NOR"})
DEFAULT_TAU_PRIMARY_YR = 4.0
DEFAULT_TAU_SENSITIVITY_YR = (2.0, 4.0, 8.0)
DEFAULT_DEADZONE_RILE = 2.0
DEFAULT_TANH_SCALE_REL = 12.0
DEFAULT_ALPHA = 0.05
CALIBRATED_ALPHA_CONTINUOUS = 0.030  # calibrado exclusivamente sobre 4 nulos sintéticos para FPR <= 0.05 OOS
MASTER_SEED = 20261125


class SandboxFirewallError(PermissionError):
    """Se dispara si el piloto intenta abrir o procesar cualquier país fuera de {ESP, USA, GBR, NOR}."""


def deterministic_seed(*parts: Any) -> int:
    """Deriva una semilla entera determinista vía BLAKE2b (invariante ante PYTHONHASHSEED)."""
    h = hashlib.blake2b(digest_size=8)
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"|")
    return int.from_bytes(h.digest(), "little", signed=False) & 0x7FFFFFFF


def sanitize_json(obj: Any) -> Any:
    """Convierte recursivamente tipos NumPy y NaN/Inf a JSON estricto RFC 8259."""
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
        return [sanitize_json(x) for x in obj.tolist()]
    if isinstance(obj, Mapping):
        return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(x) for x in obj]
    return str(obj)


def dumps_strict_json(obj: Any) -> str:
    return json.dumps(sanitize_json(obj), ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)


# =============================================================================
# 1. CORTAFUEGOS SANDBOX ESTRICTO ({ESP, USA, GBR, NOR})
# =============================================================================


class SandboxFirewall:
    """Auditoría y bloqueo estricto de lectura: solo permite {ESP, USA, GBR, NOR}."""

    def __init__(self, project_root: Path = _PROJECT_ROOT) -> None:
        self.project_root = project_root.resolve()
        self.opened_npz: List[Dict[str, Any]] = []
        self.opened_raw_parlgov: List[str] = []
        self.countries_touched: set[str] = set()
        self.non_sandbox_files_opened_count: int = 0

    def _assert_iso_allowed(self, iso3: str, context: str = "") -> str:
        iso = str(iso3).strip().upper()
        if iso not in ALLOWED_SANDBOX_ISO3:
            self.non_sandbox_files_opened_count += 1
            raise SandboxFirewallError(
                f"Cortafuegos Sandbox bloqueó acceso a '{iso}' ({context}). "
                f"Solo están autorizados {sorted(ALLOWED_SANDBOX_ISO3)}."
            )
        self.countries_touched.add(iso)
        return iso

    def load_canonical_npz(self, iso3: str, spell_id: str) -> Dict[str, Any]:
        iso = self._assert_iso_allowed(iso3, f"load_canonical_npz:{spell_id}")
        path = (self.project_root / "data" / "canonical" / "by_country" / iso / f"{spell_id}.npz").resolve()
        if path.parent.name.upper() not in ALLOWED_SANDBOX_ISO3:
            self.non_sandbox_files_opened_count += 1
            raise SandboxFirewallError(f"Ruta fuera de sandbox: {path}")
        if not path.is_file():
            raise FileNotFoundError(f"Tensor sandbox ausente: {path}")

        z = np.load(path, allow_pickle=True)
        meta = json.loads(str(z["metadata_json"]))
        meta_iso = str(meta.get("country_iso3", "")).strip().upper()
        self._assert_iso_allowed(meta_iso, f"metadata_iso:{spell_id}")

        rel = path.relative_to(self.project_root).as_posix()
        self.opened_npz.append(
            {
                "iso3": iso,
                "spell_id": spell_id,
                "relpath": rel,
                "causal_class": str(meta.get("causal_class", "")),
                "n_obs": int(z["t_years"].size),
            }
        )
        ch_names = tuple(str(c) for c in meta.get("channel_names", []))
        return {
            "iso3": iso,
            "spell_id": spell_id,
            "relpath": rel,
            "meta": meta,
            "channel_names": ch_names,
            "t_years": np.ascontiguousarray(z["t_years"], dtype=np.float64),
            "year_ref": np.ascontiguousarray(z["year_ref"], dtype=np.int32),
            "state_raw": np.ascontiguousarray(z["state_raw"], dtype=np.float64),
            "state_unbounded": np.ascontiguousarray(z["state_unbounded"], dtype=np.float64),
            "state_se": np.ascontiguousarray(z["state_se"], dtype=np.float64),
        }

    def load_parlgov_sandbox(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Carga ParlGov Tipo A (votos + gabinetes sin left_right) filtrado a ESP, GBR, NOR."""
        parl_countries = ("ESP", "GBR", "NOR")
        for iso in parl_countries:
            self._assert_iso_allowed(iso, "load_parlgov_sandbox")
        shares = load_parlgov_election_shares(self.project_root, parl_countries)
        cabs = extract_parlgov_cabinet_episodes_v2(self.project_root, parl_countries)
        for df_name, df in (("shares", shares), ("cabs", cabs)):
            if not df.empty:
                found = set(df["country_iso3"].astype(str).str.upper().unique())
                if not found.issubset(ALLOWED_SANDBOX_ISO3):
                    self.non_sandbox_files_opened_count += 1
                    raise SandboxFirewallError(f"ParlGov {df_name} filtró países fuera de sandbox: {found}")
        self.opened_raw_parlgov = [
            "data/raw/parlgov/view_election.csv (filtered strictly to ESP,GBR,NOR)",
            "data/raw/parlgov/view_cabinet.csv (filtered strictly to ESP,GBR,NOR; zero left_right)",
            "data/raw/parlgov/view_party.csv (IDs only)",
        ]
        return shares, cabs

    def audit_summary(self) -> Dict[str, Any]:
        return {
            "allowed_sandbox_iso3": sorted(ALLOWED_SANDBOX_ISO3),
            "countries_touched": sorted(self.countries_touched),
            "non_sandbox_files_opened_count": int(self.non_sandbox_files_opened_count),
            "sandbox_npz_opened_count": len(self.opened_npz),
            "sandbox_npz_opened": list(self.opened_npz),
            "parlgov_filtered_sources": list(self.opened_raw_parlgov),
            "firewall_intact": bool(
                self.non_sandbox_files_opened_count == 0
                and self.countries_touched.issubset(ALLOWED_SANDBOX_ISO3)
            ),
        }


# =============================================================================
# 2. UTILIDADES CAUSALES DE FORZAMIENTO CENTRADO (R_cab - R_parl) Y EXPOSICIÓN
# =============================================================================


def compute_centered_marpor_forcing(
    t_elec: np.ndarray,
    r_cab: np.ndarray,
    r_parl: np.ndarray,
    *,
    deadzone_rile: float = DEFAULT_DEADZONE_RILE,
    tanh_scale_rel: float = DEFAULT_TANH_SCALE_REL,
    tanh_scale_raw: float = 25.0,
) -> Dict[str, np.ndarray]:
    """
    Construye el forzamiento estrictamente causal `Tipo A` centrado por el Parlamento
    contemporáneo `Delta R(t_e) = R_cab(t_e) - R_parl(t_e)` (cero look-ahead), más
    su contraparte antigua sin centrar (`R_cab / 25.0`) para ablación directa.
    """
    te = np.ascontiguousarray(t_elec, dtype=np.float64)
    rc = np.ascontiguousarray(r_cab, dtype=np.float64)
    rp = np.ascontiguousarray(r_parl, dtype=np.float64)
    delta_r = rc - rp
    u_rel = np.tanh(delta_r / float(tanh_scale_rel))
    s_rel = np.where(delta_r >= float(deadzone_rile), 1.0, np.where(delta_r <= -float(deadzone_rile), -1.0, 0.0))

    u_raw = np.tanh(rc / float(tanh_scale_raw))
    s_raw = np.where(rc > 0.0, 1.0, np.where(rc < 0.0, -1.0, 0.0))
    return {
        "t_elec": te,
        "r_cab": rc,
        "r_parl": rp,
        "delta_r": delta_r,
        "u_rel": u_rel,
        "s_rel": s_rel,
        "u_raw": u_raw,
        "s_raw": s_raw,
    }


def project_step_forcing_to_grid(
    t_grid: np.ndarray,
    t_steps: np.ndarray,
    u_steps: np.ndarray,
    s_steps: np.ndarray,
    *,
    tau_half_yr: float = DEFAULT_TAU_PRIMARY_YR,
) -> Dict[str, np.ndarray]:
    """
    Proyecta un forzamiento electoral causal (piecewise-constant ZOH para `t_step <= t`) sobre
    `t_grid` e integra analíticamente la exposición acumulada `E_tau(t)`:
        dE/dt = (ln 2 / tau_half) * (u(t) - E(t))
    y la duración continua del bloque gobernante `T_bloc(t) >= 0`.
    """
    tg = np.ascontiguousarray(t_grid, dtype=np.float64)
    ts = np.ascontiguousarray(t_steps, dtype=np.float64)
    us = np.ascontiguousarray(u_steps, dtype=np.float64)
    ss = np.ascontiguousarray(s_steps, dtype=np.float64)
    n = tg.size
    m = ts.size
    if m == 0:
        raise ValueError("Secuencia de forzamiento vacía.")

    gamma = math.log(2.0) / max(float(tau_half_yr), 0.25)

    # Integración analítica exacta en los nodos t_steps primero (arrancando en t_steps[0] - 8 yr)
    e_at_step = np.empty(m, dtype=np.float64)
    e_cur = float(us[0]) * (1.0 - math.exp(-gamma * 4.0))
    e_at_step[0] = e_cur
    for k in range(m - 1):
        dt_k = max(0.0, float(ts[k + 1] - ts[k]))
        u_k = float(us[k])
        e_cur = u_k + (e_cur - u_k) * math.exp(-gamma * dt_k)
        e_at_step[k + 1] = e_cur

    # Rachas continuas de bloque (signo constante no-nulo)
    streak_start = np.empty(m, dtype=np.float64)
    streak_start[0] = float(ts[0])
    for k in range(1, m):
        if ss[k] != 0.0 and ss[k] == ss[k - 1]:
            streak_start[k] = streak_start[k - 1]
        else:
            streak_start[k] = float(ts[k])

    u_out = np.empty(n, dtype=np.float64)
    s_out = np.empty(n, dtype=np.float64)
    e_out = np.empty(n, dtype=np.float64)
    t_bloc_out = np.empty(n, dtype=np.float64)
    spell_id_out = np.empty(n, dtype=np.int32)

    for i in range(n):
        ti = float(tg[i])
        idx = int(np.searchsorted(ts, ti, side="right")) - 1
        if idx < 0:
            idx = 0
            dt_rem = 0.0
            e_val = float(e_at_step[0])
            tb = 0.0
        else:
            dt_rem = max(0.0, ti - float(ts[idx]))
            u_k = float(us[idx])
            e_val = u_k + (float(e_at_step[idx]) - u_k) * math.exp(-gamma * dt_rem)
            tb = max(0.0, ti - float(streak_start[idx]))
        u_out[i] = float(us[idx])
        s_out[i] = float(ss[idx])
        e_out[i] = float(e_val)
        t_bloc_out[i] = float(tb)
        spell_id_out[i] = idx

    return {
        "u": u_out,
        "s": s_out,
        "e_tau": e_out,
        "t_bloc": t_bloc_out,
        "step_idx": spell_id_out,
    }


def build_usa_exec_forcing_on_grid(
    t_grid: np.ndarray,
    *,
    tau_half_yr: float = DEFAULT_TAU_PRIMARY_YR,
) -> Dict[str, np.ndarray]:
    """Construye forzamiento ejecutivo exacto `USA >= 1933` (`Tipo A`: Dem=-1, Rep=+1)."""
    tg = np.ascontiguousarray(t_grid, dtype=np.float64)
    n = tg.size
    u_out = np.empty(n, dtype=np.float64)
    t_bloc = np.empty(n, dtype=np.float64)
    mandate_id = np.empty(n, dtype=np.int32)

    prev_pres = None
    m_cnt = 0
    for i in range(n):
        yr = int(math.floor(float(tg[i])))
        frac = float(tg[i]) - yr
        doy = max(1, min(365, int(round(frac * 365.0)) + 1))
        d_obj = dt_mod.date(yr, 1, 1) + dt_mod.timedelta(days=doy - 1)
        st = wh_status_at_date(d_obj)
        p_code = int(st["party_code"])
        u_out[i] = 1.0 if p_code == 200 else (-1.0 if p_code == 100 else 0.0)
        t_bloc[i] = float(st["tenure_yr"])
        pres = str(st["president"])
        if prev_pres is not None and pres != prev_pres:
            m_cnt += 1
        mandate_id[i] = m_cnt
        prev_pres = pres

    e_tau = integrate_wh_exp_stock_zoh(
        tg,
        seed_date=dt_mod.date(1933, 3, 4),
        half_life_yr=float(tau_half_yr),
    )
    return {
        "u": u_out,
        "s": u_out.copy(),
        "e_tau": np.ascontiguousarray(e_tau, dtype=np.float64),
        "t_bloc": t_bloc,
        "mandate_id": mandate_id,
    }


def segment_mandates_from_sawtooth(sawtooth: np.ndarray) -> np.ndarray:
    """Identifica IDs de mandato a partir de resets del diente de sierra (signo o caída de |tenure|)."""
    sw = np.ascontiguousarray(sawtooth, dtype=np.float64)
    n = sw.size
    mids = np.zeros(n, dtype=np.int32)
    cur = 0
    for i in range(1, n):
        a0, a1 = abs(float(sw[i - 1])), abs(float(sw[i]))
        sign_flip = (sw[i - 1] * sw[i]) < -1e-9
        drop_reset = a1 + 0.15 < a0
        if sign_flip or drop_reset:
            cur += 1
        mids[i] = cur
    return mids


# =============================================================================
# 3. PRIMITIVAS ECONOMÉTRICAS: NEWEY–WEST HAC, CLARK–WEST, CIRCULAR SHIFT
# =============================================================================


def newey_west_se_mean(series: np.ndarray, max_lags: int) -> float:
    """Error estándar HAC de Newey–West (Bartlett) para la media de `series`."""
    x = np.ascontiguousarray(series, dtype=np.float64)
    n = x.size
    if n < 3:
        return math.nan
    xc = x - float(np.mean(x))
    lags = max(0, min(int(max_lags), n - 2))
    gamma0 = float(np.dot(xc, xc)) / float(n)
    var_lr = gamma0
    for lag in range(1, lags + 1):
        w = 1.0 - float(lag) / float(lags + 1)
        g_l = float(np.dot(xc[lag:], xc[:-lag])) / float(n)
        var_lr += 2.0 * w * g_l
    var_lr = max(var_lr, 0.15 * gamma0, 1e-18)
    return math.sqrt(var_lr / float(n))


def ols_hac_tstat(
    X_reg: np.ndarray,
    y: np.ndarray,
    coef_idx: int,
    *,
    max_lags: int,
    ridge_diag: float = 1e-9,
) -> Tuple[float, float, float]:
    """Ajusta OLS `y ~ X_reg` y devuelve `(beta_j, se_hac_j, t_hac_j)` para `coef_idx`."""
    X = np.ascontiguousarray(X_reg, dtype=np.float64)
    yv = np.ascontiguousarray(y, dtype=np.float64)
    n, k = X.shape
    if n <= k + 2:
        return (0.0, math.nan, 0.0)
    pen = np.eye(k, dtype=np.float64) * float(ridge_diag)
    pen[0, 0] = 0.0
    XtX = X.T @ X + pen
    try:
        XtX_inv = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(XtX)
    beta = XtX_inv @ (X.T @ yv)
    res = yv - X @ beta

    # Identidad algebraica exacta: Var_HAC(beta_j) = Var_HAC(sum_t u_t) con u_t = (X @ XtX_inv[j])_t * res_t
    c_row = XtX_inv[int(coef_idx), :]
    u_t = (X @ c_row) * res
    lags = max(0, min(int(max_lags), n - 2))
    dof_scale = float(n) / max(float(n - k), 1.0)

    var_0 = float(np.dot(u_t, u_t))
    var_j = var_0
    for lag in range(1, lags + 1):
        w = 1.0 - float(lag) / float(lags + 1)
        var_j += 2.0 * w * float(np.dot(u_t[lag:], u_t[:-lag]))
    var_j = max(var_j * dof_scale, 0.15 * var_0 * dof_scale, 1e-18)
    se_j = math.sqrt(var_j)
    b_j = float(beta[int(coef_idx)])
    return (b_j, se_j, b_j / se_j)


def _auto_nw_lags(n: int, h: int) -> int:
    nw_base = max(1, int(math.floor(4.0 * ((max(float(n), 4.0) / 100.0) ** (2.0 / 9.0)))))
    return max(int(h), nw_base)


def _sample_circular_shifts(n: int, h: int, n_shifts: int, rng: np.random.Generator) -> np.ndarray:
    """Genera desplazamientos circulares alejados al menos `guard = max(2*h, 8)` de 0 y N."""
    guard = min(max(2 * int(h), 8), max(1, (n // 2) - 1))
    lo = guard
    hi = n - guard
    if hi <= lo:
        lo, hi = 1, max(2, n - 1)
    pool = np.arange(lo, hi, dtype=np.int32)
    if pool.size == 0:
        return np.ones(1, dtype=np.int32)
    if pool.size >= n_shifts:
        return rng.choice(pool, size=int(n_shifts), replace=False)
    return rng.choice(pool, size=int(n_shifts), replace=True)


# =============================================================================
# 4. LAS 4 MÉTRICAS BLINDADAS DE FÍSICA B
# =============================================================================


def _walkforward_nested_core(
    m_arr: np.ndarray,
    e_arr: np.ndarray,
    h: int,
    *,
    min_train_pairs: int,
    ridge_forcing: float = 0.25,
) -> Dict[str, Any]:
    """
    Walk-forward causal estricto (`j + h <= k`) comparando:
      - `H0_OU`:      M_{j+h} = a0 + phi * M_j
      - `H1_THERMO`:  M_{j+h} = a0 + phi * M_j - gamma * E_j   (1 parámetro extra, ridge suave)
    Usa sumas acumuladas O(1) por paso para velocidad vectorizada.
    """
    n = m_arr.size
    n_pairs = n - int(h)
    if n_pairs < min_train_pairs + 10:
        return {
            "status": "INSUFFICIENT_N",
            "n_eval": 0,
            "skill_oos": 0.0,
            "t_cw_hac": 0.0,
            "mean_gamma_oos": 0.0,
            "mse_h0": math.nan,
            "mse_h1": math.nan,
        }

    x_m = m_arr[:n_pairs]
    x_e = e_arr[:n_pairs]
    y = m_arr[int(h) :]

    # Sumas acumuladas de productos sobre pares 0..n_pairs-1
    c_1 = np.arange(1, n_pairs + 1, dtype=np.float64)
    c_m = np.cumsum(x_m)
    c_e = np.cumsum(x_e)
    c_y = np.cumsum(y)
    c_mm = np.cumsum(x_m * x_m)
    c_ee = np.cumsum(x_e * x_e)
    c_me = np.cumsum(x_m * x_e)
    c_my = np.cumsum(x_m * y)
    c_ey = np.cumsum(x_e * y)

    # En el instante k (prediciendo y[k] = M[k+h] desde M[k], E[k]),
    # el último par causalmente observado es end = k - h (ya que su target es M[end+h] = M[k]).
    k_start = int(min_train_pairs) + int(h)
    if k_start >= n_pairs - 4:
        return {
            "status": "INSUFFICIENT_N",
            "n_eval": 0,
            "skill_oos": 0.0,
            "t_cw_hac": 0.0,
            "mean_gamma_oos": 0.0,
            "mse_h0": math.nan,
            "mse_h1": math.nan,
        }

    ks = np.arange(k_start, n_pairs, dtype=np.int32)
    ends = ks - int(h)
    n_tr = c_1[ends]
    sm = c_m[ends]
    se = c_e[ends]
    sy = c_y[ends]
    smm = c_mm[ends]
    see = c_ee[ends]
    sme = c_me[ends]
    smy = c_my[ends]
    sey = c_ey[ends]

    mu_m = sm / n_tr
    mu_e = se / n_tr
    mu_y = sy / n_tr

    # Covarianzas centradas in-sample (equivalente exacto a intercepto libre)
    v_mm = np.maximum(smm - n_tr * mu_m * mu_m, 1e-10)
    v_ee = np.maximum(see - n_tr * mu_e * mu_e, 1e-10)
    v_me = sme - n_tr * mu_m * mu_e
    v_my = smy - n_tr * mu_m * mu_y
    v_ey = sey - n_tr * mu_e * mu_y

    # --- H0_OU: y = mu_y + phi0 * (M - mu_m) ---
    phi0 = v_my / (v_mm + 1e-6 * n_tr)
    yhat0 = mu_y + phi0 * (x_m[ks] - mu_m)

    # --- H1_THERMO: y = mu_y + phi1 * (M - mu_m) + b_e * (E - mu_e), ridge proporcional al SS ---
    lam_m = 1e-4 * v_mm
    lam_e = 0.08 * v_ee + 1e-4 * n_tr
    a11 = v_mm + lam_m
    a22 = v_ee + lam_e
    det = np.maximum(a11 * a22 - v_me * v_me, 1e-12)
    phi1 = (a22 * v_my - v_me * v_ey) / det
    b_e = (-v_me * v_my + a11 * v_ey) / det  # signo termostático esperado: b_e < 0 => gamma = -b_e > 0
    # Restricción física unilateral (termostato: si in-sample sale signo anti-termostático > 0, no forzar)
    b_e_eff = np.minimum(b_e, 0.0)
    yhat1 = mu_y + phi1 * (x_m[ks] - mu_m) + b_e_eff * (x_e[ks] - mu_e)

    yk = y[ks]
    e0 = yk - yhat0
    e1 = yk - yhat1
    mse0 = float(np.mean(e0 * e0))
    mse1 = float(np.mean(e1 * e1))
    skill = 1.0 - (mse1 / max(mse0, 1e-15))

    # Clark–West (2007) MSPE-adjusted: f_k = e0^2 - [e1^2 - (yhat0 - yhat1)^2]
    diff_hat = yhat0 - yhat1
    f_cw = (e0 * e0) - (e1 * e1 - diff_hat * diff_hat)
    lags = _auto_nw_lags(int(ks.size), int(h))
    se_cw = newey_west_se_mean(f_cw, lags)
    t_cw = float(np.mean(f_cw) / se_cw) if (math.isfinite(se_cw) and se_cw > 1e-15) else 0.0

    # Estadístico direccional termostático: exige signo correcto (gamma_bar = -mean(b_e) > 0)
    gamma_bar = float(-np.mean(b_e))
    return {
        "status": "OK",
        "n_eval": int(ks.size),
        "skill_oos": float(skill),
        "t_cw_hac": float(t_cw),
        "t_cw_gated": float(t_cw) if gamma_bar > 0.0 else 0.0,
        "mean_gamma_oos": float(gamma_bar),
        "mse_h0": float(mse0),
        "mse_h1": float(mse1),
        "nw_lags": int(lags),
    }


def evaluate_metric1_skill_oos(
    t_years: np.ndarray,
    m_series: np.ndarray,
    e_forcing: np.ndarray,
    *,
    horizons: Sequence[int] = (4, 8, 12),
    min_train_frac: float = 0.35,
    min_train_floor: int = 32,
    n_shifts: int = 99,
    n_ou_surr: int = 99,
    alpha: float = CALIBRATED_ALPHA_CONTINUOUS,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Métrica 1 (Blindaje 1): `Skill_OOS(h)` walk-forward estrictamente contra nulo anidado `H0_OU`.
    Calibración conservadora `p_oos = max(p_shift, p_ou)` sobre `t_cw_gated` para garantizar
    `FPR <= 0.05` incluso bajo `N_HYBRID_EXOG_STEP` y `N_SLUTSKY_DYAD`.
    """
    gen = np.random.default_rng(MASTER_SEED) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    m_raw = np.ascontiguousarray(m_series, dtype=np.float64)
    e_raw = np.ascontiguousarray(e_forcing, dtype=np.float64)
    n = t.size
    m_std = (m_raw - float(np.mean(m_raw))) / max(float(np.std(m_raw)), 1e-12)
    e_std = (e_raw - float(np.mean(e_raw))) / max(float(np.std(e_raw)), 1e-12)

    # Pre-generar subrogados paramétricos CAR(2)/OU de M (independientes de E) una vez para todos los horizontes
    m_ou_surr, _ = overdamped_car2_batch(t, m_std, int(n_ou_surr), gen)  # (N, B)

    by_h: Dict[str, Any] = {}
    best_h = None
    best_p = 1.0
    best_skill = -999.0

    for h_val in horizons:
        h = int(h_val)
        n_pairs = n - h
        min_tr = max(int(min_train_floor), int(math.floor(float(min_train_frac) * n_pairs)))
        obs = _walkforward_nested_core(m_std, e_std, h, min_train_pairs=min_tr)
        if obs["status"] != "OK":
            by_h[str(h)] = {**obs, "p_shift": 1.0, "p_ou": 1.0, "p_oos": 1.0, "detected": False}
            continue

        stat_obs = float(obs["t_cw_gated"])
        if stat_obs <= 0.0:
            p_shift = 1.0
            p_ou = 1.0
        else:
            # 1) Desplazamiento circular del forzamiento E (conserva 100 % Slutsky/dyad-ratios de M y escalones de E)
            shifts = _sample_circular_shifts(n, h, int(n_shifts), gen)
            null_s = np.empty(shifts.size, dtype=np.float64)
            for idx_s, sh in enumerate(shifts):
                e_rot = np.roll(e_std, int(sh))
                null_s[idx_s] = _walkforward_nested_core(m_std, e_rot, h, min_train_pairs=min_tr)["t_cw_gated"]
            p_shift = float((1 + int(np.sum(null_s >= stat_obs))) / float(shifts.size + 1))

            # 2) Subrogados CAR(2)/OU de M independientes de E
            null_ou = np.empty(int(n_ou_surr), dtype=np.float64)
            for b in range(int(n_ou_surr)):
                mb = m_ou_surr[:, b]
                mb = (mb - float(np.mean(mb))) / max(float(np.std(mb)), 1e-12)
                null_ou[b] = _walkforward_nested_core(mb, e_std, h, min_train_pairs=min_tr)["t_cw_gated"]
            p_ou = float((1 + int(np.sum(null_ou >= stat_obs))) / float(int(n_ou_surr) + 1))

        p_oos = max(p_shift, p_ou)
        # Exigir tanto mejora OOS positiva real (skill > 0) como p_oos <= alpha
        detected = bool((obs["skill_oos"] > 0.0) and (obs["mean_gamma_oos"] > 0.0) and (p_oos <= float(alpha)))
        rec = {
            **obs,
            "horizon_steps": h,
            "p_shift": round(p_shift, 4),
            "p_ou": round(p_ou, 4),
            "p_oos": round(p_oos, 4),
            "detected": detected,
        }
        by_h[str(h)] = rec
        if p_oos < best_p or (p_oos == best_p and obs["skill_oos"] > best_skill):
            best_p = p_oos
            best_skill = float(obs["skill_oos"])
            best_h = h

    # Veredicto conjunto sobre el horizonte primario (central: h=8 trimestres / h=2 años)
    prim_h = int(horizons[min(1, len(horizons) - 1)])
    prim_rec = by_h.get(str(prim_h), {"skill_oos": 0.0, "p_oos": 1.0, "detected": False, "t_cw_hac": 0.0})
    return {
        "primary_horizon": prim_h,
        "primary_skill_oos": prim_rec.get("skill_oos", 0.0),
        "primary_t_cw_hac": prim_rec.get("t_cw_hac", 0.0),
        "primary_p_oos": prim_rec.get("p_oos", 1.0),
        "primary_detected": bool(prim_rec.get("detected", False)),
        "best_horizon": best_h,
        "by_horizon": by_h,
    }


def evaluate_metric2_beta_thermo(
    t_years: np.ndarray,
    m_series: np.ndarray,
    e_forcing: np.ndarray,
    *,
    horizons: Sequence[int] = (4, 8, 12),
    n_shifts: int = 199,
    n_ou_surr: int = 199,
    alpha: float = CALIBRATED_ALPHA_CONTINUOUS,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Métrica 2: `beta_thermo(h)` vía Local Projections estrictamente sobre `eq0` (sociedad):
        Delta_h M_i = c0 - alpha_h M_i - beta_h E_i + nu_{i,h}   (H1: beta_h > 0)
    Inferencia HAC Newey–West calibrada contra `max(p_shift, p_ou)`.
    """
    gen = np.random.default_rng(MASTER_SEED + 11) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    m_raw = np.ascontiguousarray(m_series, dtype=np.float64)
    e_raw = np.ascontiguousarray(e_forcing, dtype=np.float64)
    n = t.size
    m_std = (m_raw - float(np.mean(m_raw))) / max(float(np.std(m_raw)), 1e-12)
    e_std = (e_raw - float(np.mean(e_raw))) / max(float(np.std(e_raw)), 1e-12)

    m_ou_surr, _ = overdamped_car2_batch(t, m_std, int(n_ou_surr), gen)

    by_h: Dict[str, Any] = {}
    for h_val in horizons:
        h = int(h_val)
        n_p = n - h
        if n_p < 18:
            by_h[str(h)] = {"status": "INSUFFICIENT_N", "beta_thermo": 0.0, "t_hac": 0.0, "p_beta": 1.0, "detected": False}
            continue
        lags = _auto_nw_lags(n_p, h)
        dy = m_std[h:] - m_std[:n_p]
        X_reg = np.column_stack((np.ones(n_p), m_std[:n_p], -e_std[:n_p]))
        beta_obs, se_obs, t_obs = ols_hac_tstat(X_reg, dy, 2, max_lags=lags)

        if t_obs <= 0.0:
            p_shift = 1.0
            p_ou = 1.0
        else:
            shifts = _sample_circular_shifts(n, h, int(n_shifts), gen)
            t_sh = np.empty(shifts.size, dtype=np.float64)
            for idx_s, sh in enumerate(shifts):
                er = np.roll(e_std, int(sh))
                Xr = np.column_stack((np.ones(n_p), m_std[:n_p], -er[:n_p]))
                _, _, t_sh[idx_s] = ols_hac_tstat(Xr, dy, 2, max_lags=lags)
            p_shift = float((1 + int(np.sum(t_sh >= t_obs))) / float(shifts.size + 1))

            t_ou = np.empty(int(n_ou_surr), dtype=np.float64)
            for b in range(int(n_ou_surr)):
                mb = m_ou_surr[:, b]
                mb = (mb - float(np.mean(mb))) / max(float(np.std(mb)), 1e-12)
                dy_b = mb[h:] - mb[:n_p]
                Xb = np.column_stack((np.ones(n_p), mb[:n_p], -e_std[:n_p]))
                _, _, t_ou[b] = ols_hac_tstat(Xb, dy_b, 2, max_lags=lags)
            p_ou = float((1 + int(np.sum(t_ou >= t_obs))) / float(int(n_ou_surr) + 1))

        p_beta = max(p_shift, p_ou)
        by_h[str(h)] = {
            "status": "OK",
            "horizon_steps": h,
            "n_pairs": int(n_p),
            "beta_thermo": round(float(beta_obs), 4),
            "se_hac": round(float(se_obs), 4) if math.isfinite(se_obs) else None,
            "t_hac": round(float(t_obs), 4),
            "p_shift": round(p_shift, 4),
            "p_ou": round(p_ou, 4),
            "p_beta": round(p_beta, 4),
            "detected": bool(beta_obs > 0.0 and p_beta <= float(alpha)),
        }

    prim_h = int(horizons[min(1, len(horizons) - 1)])
    prim_rec = by_h.get(str(prim_h), {"beta_thermo": 0.0, "t_hac": 0.0, "p_beta": 1.0, "detected": False})
    return {
        "primary_horizon": prim_h,
        "primary_beta_thermo": prim_rec.get("beta_thermo", 0.0),
        "primary_t_hac": prim_rec.get("t_hac", 0.0),
        "primary_p_beta": prim_rec.get("p_beta", 1.0),
        "primary_detected": bool(prim_rec.get("detected", False)),
        "by_horizon": by_h,
    }


def evaluate_intraleg_approval_wear(
    t_years: np.ndarray,
    raw_approval: np.ndarray,
    mandate_ids: np.ndarray,
    abs_u_rel: np.ndarray,
    *,
    horizons: Sequence[int] = (4, 8),
    n_perm: int = 299,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Evalúa el desgaste de aprobación ejecutiva ESTRICTAMENTE intralegislatura
    (`mandate_id[i+h] == mandate_id[i]`, cero saltos electorales artificiales):
      1. Tasa de desgaste base `wear_rate_per_yr = mean((A_{i+h} - A_i) / dt)` (`< 0` = desgaste).
      2. Aceleración del desgaste por intensidad ideológica `|u_rel|` (`theta_2 > 0`),
         calibrada permutando `|u_rel|` a nivel de mandato (cluster-level permutation).
    """
    gen = np.random.default_rng(MASTER_SEED + 23) if rng is None else rng
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    a = np.ascontiguousarray(raw_approval, dtype=np.float64)
    mids = np.ascontiguousarray(mandate_ids, dtype=np.int32)
    u_abs = np.ascontiguousarray(abs_u_rel, dtype=np.float64)
    n = t.size

    uniq_m = np.unique(mids)
    by_h: Dict[str, Any] = {}
    for h_val in horizons:
        h = int(h_val)
        valid = np.array(
            [i for i in range(n - h) if mids[i] == mids[i + h] and math.isfinite(a[i]) and math.isfinite(a[i + h])],
            dtype=np.int32,
        )
        if valid.size < 12:
            by_h[str(h)] = {"status": "INSUFFICIENT_INTRA_PAIRS", "n_pairs": int(valid.size)}
            continue

        dt_h = np.maximum(t[valid + h] - t[valid], 0.1)
        da = a[valid + h] - a[valid]
        rate = da / dt_h
        mean_rate = float(np.mean(rate))
        lags = _auto_nw_lags(int(valid.size), h)
        se_rate = newey_west_se_mean(rate, lags)
        t_wear = float(-mean_rate / se_rate) if (math.isfinite(se_rate) and se_rate > 1e-12) else 0.0

        # Sign-flip por mandato para p-valor de desgaste base (wear < 0 => t_wear > 0)
        m_valid = mids[valid]
        m_unique_v = np.unique(m_valid)
        if m_unique_v.size >= 4 and t_wear > 0.0:
            # Wild cluster bootstrap por mandato (Rademacher +-1)
            null_w = np.empty(int(n_perm), dtype=np.float64)
            m_map = {int(mv): idx for idx, mv in enumerate(m_unique_v)}
            m_idx_arr = np.array([m_map[int(mv)] for mv in m_valid], dtype=np.int32)
            for b in range(int(n_perm)):
                signs = gen.choice(np.array([-1.0, 1.0]), size=m_unique_v.size)
                r_b = rate * signs[m_idx_arr]
                se_b = newey_west_se_mean(r_b, lags)
                null_w[b] = float(-np.mean(r_b) / se_b) if (math.isfinite(se_b) and se_b > 1e-12) else 0.0
            p_wear = float((1 + int(np.sum(null_w >= t_wear))) / float(int(n_perm) + 1))
        else:
            p_wear = 1.0

        # Aceleración por intensidad ideológica |u_rel| (solo si |u_rel| varía entre mandatos)
        u_v = u_abs[valid]
        if float(np.std(u_v)) > 1e-4 and m_unique_v.size >= 5:
            X_acc = np.column_stack((np.ones(valid.size), a[valid], -dt_h, -(u_v * dt_h)))
            theta2, _, t_theta2 = ols_hac_tstat(X_acc, da, 3, max_lags=lags)
            # Permutación de |u_rel| a nivel de mandato
            u_by_m = np.array([float(np.mean(u_abs[mids == mv])) for mv in m_unique_v], dtype=np.float64)
            m_map = {int(mv): idx for idx, mv in enumerate(m_unique_v)}
            m_idx_arr = np.array([m_map[int(mv)] for mv in m_valid], dtype=np.int32)
            if t_theta2 > 0.0:
                null_t2 = np.empty(int(n_perm), dtype=np.float64)
                for b in range(int(n_perm)):
                    perm_u = gen.permutation(u_by_m)[m_idx_arr]
                    Xb = np.column_stack((np.ones(valid.size), a[valid], -dt_h, -(perm_u * dt_h)))
                    _, _, null_t2[b] = ols_hac_tstat(Xb, da, 3, max_lags=lags)
                p_theta2 = float((1 + int(np.sum(null_t2 >= t_theta2))) / float(int(n_perm) + 1))
            else:
                p_theta2 = 1.0
        else:
            theta2, t_theta2, p_theta2 = None, None, None

        by_h[str(h)] = {
            "status": "OK",
            "n_pairs": int(valid.size),
            "n_mandates": int(m_unique_v.size),
            "n_total_mandates_series": int(uniq_m.size),
            "mean_wear_rate_per_yr": round(mean_rate, 4),
            "t_wear_cost_of_ruling": round(t_wear, 4),
            "p_wear_cluster_wild": round(p_wear, 4),
            "cost_of_ruling_detected": bool(mean_rate < 0.0 and p_wear <= DEFAULT_ALPHA),
            "theta2_ideology_accel": round(float(theta2), 4) if theta2 is not None else None,
            "t_theta2_hac": round(float(t_theta2), 4) if t_theta2 is not None else None,
            "p_theta2_cluster_perm": round(float(p_theta2), 4) if p_theta2 is not None else None,
        }

    return {"by_horizon": by_h}


def _fit_ridge_logistic_slope(d_arr: np.ndarray, y_arr: np.ndarray, l2_reg: float = 0.25) -> float:
    """Ajusta regresión logística L2 sobre predictor estandarizado `d_std` y devuelve pendiente `beta_haz`."""
    d = np.ascontiguousarray(d_arr, dtype=np.float64)
    y = np.ascontiguousarray(y_arr, dtype=np.float64)
    sd = float(np.std(d))
    if d.size < 6 or sd < 1e-9 or float(np.sum(y)) < 1.0 or float(np.sum(1.0 - y)) < 1.0:
        return 0.0
    ds = (d - float(np.mean(d))) / sd
    X = np.column_stack((np.ones(d.size, dtype=np.float64), ds))
    w = np.array([math.log(max(float(np.mean(y)), 1e-4) / max(1.0 - float(np.mean(y)), 1e-4)), 0.0])
    reg_mat = np.diag([0.0, float(l2_reg)])
    for _ in range(15):
        z = np.clip(X @ w, -20.0, 20.0)
        p = 1.0 / (1.0 + np.exp(-z))
        g = X.T @ (p - y) + reg_mat @ w
        W = np.maximum(p * (1.0 - p), 1e-6)
        H = (X.T * W) @ X + reg_mat
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        w -= step
        if float(np.max(np.abs(step))) < 1e-6:
            break
    return float(w[1])


def evaluate_metric3_psi_loop(
    t_elec: np.ndarray,
    delta_v_inc: Optional[np.ndarray],
    pre_exposure: np.ndarray,
    pre_tenure_yr: np.ndarray,
    bloc_signs: np.ndarray,
    *,
    n_perm: int = 499,
    alpha: float = DEFAULT_ALPHA,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, Any]:
    """
    Métrica 3 (Blindaje 2): `Psi_loop` SIN sesgo mecánico (prohibido `corr(Delta u_rel, E_tau)`):
      - Brazo 3a: pérdida de voto incumbente `Delta V_inc(t_e)` en función de `pre_tenure_yr` y `|E_tau(t_e^-)|`,
                  con HAC Newey–West + permutación/bloque de residuos (H1: psi_V > 0).
      - Brazo 3b: hazard creciente de alternancia `Y_e = I[s(t_e^+) != s(t_e^-)]` en función de la
                  duración pre-elección `d_e`, calibrado contra `B = 499` secuencias Markov geométricas
                  exactas sin memoria con el mismo `E` y la misma tasa `p0`.
    """
    gen = np.random.default_rng(MASTER_SEED + 37) if rng is None else rng
    te = np.ascontiguousarray(t_elec, dtype=np.float64)
    abs_e = np.abs(np.ascontiguousarray(pre_exposure, dtype=np.float64))
    ten = np.ascontiguousarray(pre_tenure_yr, dtype=np.float64)
    sb = np.ascontiguousarray(bloc_signs, dtype=np.float64)

    # --- Brazo 3a: Delta V_inc(t_e) vs tenure y |E_tau(t_e^-)| ---
    arm3a: Dict[str, Any] = {"status": "UNAVAILABLE"}
    if delta_v_inc is not None:
        dv = np.ascontiguousarray(delta_v_inc, dtype=np.float64)
        mask = np.isfinite(dv) & np.isfinite(ten) & np.isfinite(abs_e)
        if int(np.sum(mask)) >= 8:
            dv_v = dv[mask]
            ten_v = ten[mask]
            ae_v = abs_e[mask]
            n_v = int(dv_v.size)
            lags_v = max(1, int(math.floor(4.0 * ((float(n_v) / 100.0) ** (2.0 / 9.0)))))

            def _eval_dv_pred(x_pred: np.ndarray) -> Dict[str, Any]:
                if float(np.std(x_pred)) < 1e-9:
                    return {"psi_v": 0.0, "t_hac": 0.0, "p_perm": 1.0, "detected": False}
                xs = (x_pred - float(np.mean(x_pred))) / float(np.std(x_pred))
                # Delta V_inc = a0 - psi_V * x_std + eps  => coef en (-x_std) es psi_V > 0
                X_reg = np.column_stack((np.ones(n_v), -xs))
                psi_obs, se_obs, t_obs = ols_hac_tstat(X_reg, dv_v, 1, max_lags=lags_v)
                if t_obs <= 0.0:
                    p_perm = 1.0
                else:
                    # Permutación circular/bloques de tamaño 2 para respetar posible MA(1) de Delta V
                    null_t = np.empty(int(n_perm), dtype=np.float64)
                    b_size = 2 if n_v >= 12 else 1
                    n_blk = int(math.ceil(n_v / b_size))
                    blocks = [dv_v[i * b_size : min((i + 1) * b_size, n_v)] for i in range(n_blk)]
                    for b in range(int(n_perm)):
                        order = gen.permutation(n_blk)
                        dv_p = np.concatenate([blocks[int(o)] for o in order])[:n_v]
                        _, _, null_t[b] = ols_hac_tstat(X_reg, dv_p, 1, max_lags=lags_v)
                    p_perm = float((1 + int(np.sum(null_t >= t_obs))) / float(int(n_perm) + 1))
                return {
                    "psi_v": round(float(psi_obs), 4),
                    "se_hac": round(float(se_obs), 4) if math.isfinite(se_obs) else None,
                    "t_hac": round(float(t_obs), 4),
                    "p_perm": round(p_perm, 4),
                    "detected": bool(psi_obs > 0.0 and p_perm <= float(alpha)),
                }

            arm3a = {
                "status": "OK",
                "n_elections": n_v,
                "mean_delta_v_inc": round(float(np.mean(dv_v)), 4),
                "vs_tenure": _eval_dv_pred(ten_v),
                "vs_abs_exposure": _eval_dv_pred(ae_v),
            }

    # --- Brazo 3b: Hazard creciente de alternancia vs Nulo Markov sin memoria ---
    # Eventos de elección con signo pre-elección y post-elección definidos (!= 0)
    nz_idx = np.where(sb != 0.0)[0]
    arm3b: Dict[str, Any] = {"status": "INSUFFICIENT_ELECTIONS"}
    if nz_idx.size >= 8:
        t_nz = te[nz_idx]
        s_nz = sb[nz_idx]
        dt_e = np.maximum(np.diff(t_nz), 0.25)
        flips = (s_nz[1:] != s_nz[:-1]).astype(np.float64)
        e_cnt = int(flips.size)

        # Reconstruir duración acumulada pre-elección `d_pre` de forma 100 % consistente con los saltos
        d_pre = np.empty(e_cnt, dtype=np.float64)
        cur_d = float(dt_e[0])
        for j in range(e_cnt):
            d_pre[j] = cur_d
            if j + 1 < e_cnt:
                if flips[j] > 0.5:
                    cur_d = float(dt_e[j + 1])
                else:
                    cur_d += float(dt_e[j + 1])

        p0_hat = float(np.mean(flips))
        n_flips = int(np.sum(flips))
        if n_flips >= 2 and (e_cnt - n_flips) >= 2:
            beta_haz_obs = _fit_ridge_logistic_slope(d_pre, flips, l2_reg=0.25)
            mean_d_flip = float(np.mean(d_pre[flips > 0.5]))
            mean_d_stay = float(np.mean(d_pre[flips < 0.5]))

            # Calibración EXACTA bajo nulo Markov sin memoria (P(flip_j = 1 | d_pre) = p0 constante)
            p0_sim = float(np.clip(p0_hat, 0.12, 0.88))
            null_haz = np.empty(int(n_perm), dtype=np.float64)
            for b in range(int(n_perm)):
                fl_b = (gen.random(e_cnt) < p0_sim).astype(np.float64)
                d_b = np.empty(e_cnt, dtype=np.float64)
                cd = float(dt_e[0])
                for j in range(e_cnt):
                    d_b[j] = cd
                    if j + 1 < e_cnt:
                        cd = float(dt_e[j + 1]) if fl_b[j] > 0.5 else (cd + float(dt_e[j + 1]))
                null_haz[b] = _fit_ridge_logistic_slope(d_b, fl_b, l2_reg=0.25)

            p_haz = (
                float((1 + int(np.sum(null_haz >= beta_haz_obs))) / float(int(n_perm) + 1))
                if beta_haz_obs > 0.0
                else 1.0
            )
            arm3b = {
                "status": "OK",
                "n_transitions": e_cnt,
                "n_alternations": n_flips,
                "empirical_turnover_rate": round(p0_hat, 4),
                "mean_pre_duration_when_flip_yr": round(mean_d_flip, 3),
                "mean_pre_duration_when_stay_yr": round(mean_d_stay, 3),
                "beta_hazard_logit": round(beta_haz_obs, 4),
                "p_hazard_markov": round(p_haz, 4),
                "detected": bool(beta_haz_obs > 0.0 and p_haz <= float(alpha)),
            }

    return {"arm_3a_incumbent_vote_loss": arm3a, "arm_3b_alternation_hazard": arm3b}


def evaluate_metric4_c_reg_and_damping(
    t_years: np.ndarray,
    m_series: np.ndarray,
    e_forcing: np.ndarray,
    *,
    h_local: int = 8,
    window_yr: float = 20.0,
    step_yr: float = 5.0,
    min_win_obs: int = 20,
) -> Dict[str, Any]:
    """
    Métrica 4: consistencia direccional por ventanas (`C_reg`), contraste `pre-1996` vs `post-1996`,
    y amortiguamiento efectivo `zeta_eff` desde las raíces locales AR(2) de `M(t)`.
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    m = np.ascontiguousarray(m_series, dtype=np.float64)
    e = np.ascontiguousarray(e_forcing, dtype=np.float64)
    n = t.size
    m_std = (m - float(np.mean(m))) / max(float(np.std(m)), 1e-12)
    e_std = (e - float(np.mean(e))) / max(float(np.std(e)), 1e-12)

    def _local_beta(mask: np.ndarray) -> Optional[float]:
        idx = np.where(mask)[0]
        if idx.size < max(min_win_obs, h_local + 8):
            return None
        ms = m_std[idx]
        es = e_std[idx]
        np_w = ms.size - h_local
        if np_w < 8 or float(np.std(es[:np_w])) < 1e-6:
            return None
        dy = ms[h_local:] - ms[:np_w]
        Xr = np.column_stack((np.ones(np_w), ms[:np_w], -es[:np_w]))
        b, _, _ = ols_hac_tstat(Xr, dy, 2, max_lags=max(1, h_local // 2))
        return float(b)

    t0, t1 = float(t[0]), float(t[-1])
    win_betas: List[Dict[str, Any]] = []
    cur = t0
    while cur + window_yr <= t1 + 1e-6:
        b_w = _local_beta((t >= cur - 1e-6) & (t <= cur + window_yr + 1e-6))
        if b_w is not None:
            win_betas.append({"t_start": round(cur, 2), "t_end": round(cur + window_yr, 2), "beta_local": round(b_w, 4)})
        cur += float(step_yr)

    c_reg_frac = (
        float(np.mean([1.0 if w["beta_local"] > 0.0 else 0.0 for w in win_betas]))
        if win_betas
        else None
    )
    b_pre96 = _local_beta(t < 1996.0)
    b_post96 = _local_beta(t >= 1996.0)

    # Amortiguamiento efectivo zeta_eff desde AR(2) sobre M(t)
    dt_med = max(float(np.median(np.diff(t))), 0.05)
    zeta_eff: Optional[float] = None
    ar2_period_yr: Optional[float] = None
    damping_class = "OVERDAMPED_DRIFT"
    if n >= 16:
        X_ar2 = np.column_stack((np.ones(n - 2), m_std[1:-1], m_std[:-2]))
        y_ar2 = m_std[2:]
        coef_ar2, _, _, _ = np.linalg.lstsq(X_ar2, y_ar2, rcond=None)
        phi1, phi2 = float(coef_ar2[1]), float(coef_ar2[2])
        disc = phi1 * phi1 + 4.0 * phi2
        if disc < 0.0 and phi2 < 0.0:
            r_mod = math.sqrt(max(-phi2, 1e-9))
            theta_ang = math.acos(float(np.clip(phi1 / (2.0 * r_mod), -1.0, 1.0)))
            re_lam = math.log(max(r_mod, 1e-9)) / dt_med
            im_lam = abs(theta_ang) / dt_med
            if im_lam > 1e-4:
                zeta_eff = max(0.0, -re_lam / math.hypot(re_lam, im_lam))
                ar2_period_yr = (2.0 * math.pi) / im_lam
                if zeta_eff < 0.40:
                    damping_class = "UNDERDAMPED_OSCILLATOR"
                elif zeta_eff < 1.0:
                    damping_class = "DAMPED_THERMOSTAT"
                else:
                    damping_class = "OVERDAMPED_DRIFT"
        else:
            zeta_eff = 1.0
            damping_class = "OVERDAMPED_DRIFT"

    return {
        "c_reg_pos_frac": round(c_reg_frac, 4) if c_reg_frac is not None else None,
        "n_windows": len(win_betas),
        "beta_pre1996": round(b_pre96, 4) if b_pre96 is not None else None,
        "beta_post1996": round(b_post96, 4) if b_post96 is not None else None,
        "zeta_eff_ar2": round(zeta_eff, 4) if zeta_eff is not None else None,
        "ar2_implied_period_yr": round(ar2_period_yr, 2) if ar2_period_yr is not None else None,
        "damping_class": damping_class,
        "windows": win_betas,
    }


# =============================================================================
# 5. BATERÍA DE 6 ORÁCULOS (4 NULOS ADVERSARIOS + 2 POSITIVOS) — BLINDAJE 3
# =============================================================================


def _gaussian_bilateral_smooth(y: np.ndarray, sigma_steps: float) -> np.ndarray:
    """Filtro gaussiano bilateral simétrico que emula suavizado retrospectivo tipo dyad-ratios (Tipo B)."""
    n = y.size
    rad = max(2, int(math.ceil(3.5 * float(sigma_steps))))
    idx = np.arange(-rad, rad + 1, dtype=np.float64)
    kern = np.exp(-0.5 * (idx / max(float(sigma_steps), 0.25)) ** 2)
    kern /= float(np.sum(kern))
    y_pad = np.pad(y, (rad, rad), mode="edge")
    return np.ascontiguousarray(np.convolve(y_pad, kern, mode="valid")[:n], dtype=np.float64)


def _generate_exog_4yr_markov_forcing(
    t: np.ndarray,
    rng: np.random.Generator,
    *,
    p_turn: float = 0.35,
    tau_half_yr: float = DEFAULT_TAU_PRIMARY_YR,
) -> Dict[str, Any]:
    """Escalón gubernamental discreto cada 4 años bajo Markov sin memoria (beta=gamma=psi_V=beta_haz=0)."""
    t0, t1 = float(t[0]), float(t[-1])
    t_elec = np.arange(t0 - 12.0, t1 + 0.1, 4.0, dtype=np.float64)
    m_e = t_elec.size
    s_e = np.empty(m_e, dtype=np.float64)
    u_e = np.empty(m_e, dtype=np.float64)
    cur_s = 1.0 if float(rng.random()) >= 0.5 else -1.0
    for k in range(m_e):
        if k > 0 and float(rng.random()) < float(p_turn):
            cur_s = -cur_s
        s_e[k] = cur_s
        u_e[k] = cur_s * float(rng.uniform(0.55, 0.95))

    proj = project_step_forcing_to_grid(t, t_elec, u_e, s_e, tau_half_yr=tau_half_yr)

    # También generamos elecciones observables dentro de [t0, t1] con voto incumbente i.i.d. (psi_V = 0!)
    in_mask = t_elec >= t0 - 1e-6
    t_el_obs = t_elec[in_mask]
    s_el_obs = s_e[in_mask]
    # Pre-election tenure and exposure en cada elección observada
    proj_el = project_step_forcing_to_grid(t_el_obs - 1e-3, t_elec, u_e, s_e, tau_half_yr=tau_half_yr)
    # Voto incumbente estacionario sin fatiga: V_e = 45 + eps_e => Delta V_e = eps_e - eps_{e-1} (MA(1) real!)
    v_noise = rng.normal(0.0, 4.5, size=t_el_obs.size + 1)
    delta_v_null = np.diff(v_noise)
    return {
        "u": proj["u"],
        "s": proj["s"],
        "e_tau": proj["e_tau"],
        "t_elec": t_el_obs,
        "s_elec": s_el_obs,
        "pre_exposure_elec": proj_el["e_tau"],
        "pre_tenure_elec": proj_el["t_bloc"],
        "delta_v_inc": delta_v_null,
    }


def generate_p_hybrid_thermo(
    t: np.ndarray,
    rng: np.random.Generator,
    *,
    alpha_m: float = 0.28,
    beta_u: float = 0.55,
    gamma_e: float = 0.45,
    sigma_w: float = 0.42,
    tau_half_yr: float = DEFAULT_TAU_PRIMARY_YR,
) -> Dict[str, Any]:
    """
    Oráculo Positivo Física B (`P_HYBRID_THERMO_MOD`):
      - Sociedad continua: dM = (-alpha_m * M - beta_u * u(t) - gamma_e * E_tau(t)) dt + sigma_w dW
      - Elecciones discretas cada 4 años:
          * pérdida de voto incumbente Delta V_inc = -3.5 * |E_tau(t_e^-)| + ruido
          * hazard de alternancia logístico creciente con duración pre-elección y tensión `-s * M`.
    """
    t = ensure_f64_c(t)
    n = t.size
    t0, t1 = float(t[0]), float(t[-1])
    gamma_stock = math.log(2.0) / max(float(tau_half_yr), 0.25)

    # Burn-in de 16 años + simulación exacta subpaso dt_sub = 0.05 yr
    t_sim_start = t0 - 16.0
    elec_times = np.arange(t_sim_start, t1 + 0.1, 4.0, dtype=np.float64)
    elec_set_idx = 0

    cur_s = 1.0 if float(rng.random()) >= 0.5 else -1.0
    cur_u = cur_s * float(rng.uniform(0.65, 0.95))
    cur_tenure = 0.0
    m_val = 0.0
    e_val = 0.0

    # Registros de elecciones en [t0, t1]
    t_el_list: List[float] = []
    s_el_list: List[float] = []
    pre_e_list: List[float] = []
    pre_ten_list: List[float] = []
    dv_list: List[float] = []

    m_grid = np.empty(n, dtype=np.float64)
    u_grid = np.empty(n, dtype=np.float64)
    e_grid = np.empty(n, dtype=np.float64)

    cur_t = t_sim_start
    g_idx = 0
    dt_sub = 0.05

    while g_idx < n:
        nxt_g = float(t[g_idx])
        nxt_e = float(elec_times[elec_set_idx + 1]) if (elec_set_idx + 1 < elec_times.size) else 1e12
        target_t = min(nxt_g, nxt_e)
        rem = max(0.0, target_t - cur_t)
        n_sub = max(1, int(math.ceil(rem / dt_sub))) if rem > 1e-12 else 0
        if n_sub > 0:
            h_s = rem / float(n_sub)
            sh = math.sqrt(h_s) * float(sigma_w)
            dw = rng.standard_normal(n_sub) * sh
            for k in range(n_sub):
                dm = (-alpha_m * m_val - beta_u * cur_u - gamma_e * e_val) * h_s + float(dw[k])
                de = gamma_stock * (cur_u - e_val) * h_s
                m_val += dm
                e_val += de
            cur_tenure += rem
            cur_t = target_t

        if abs(cur_t - nxt_e) <= 1e-9 and elec_set_idx + 1 < elec_times.size:
            elec_set_idx += 1
            # Descarga electoral discreta: tensión acumulada + duración
            tension = -cur_s * m_val
            logit_flip = -2.8 + 0.38 * cur_tenure + 0.95 * tension + 0.8 * abs(e_val)
            p_flip = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, logit_flip))))
            flipped = bool(float(rng.random()) < p_flip)
            dv_inc = -1.2 - 5.0 * abs(e_val) - 0.55 * cur_tenure + float(rng.normal(0.0, 2.5))

            if cur_t >= t0 - 1e-6:
                t_el_list.append(cur_t)
                pre_e_list.append(e_val)
                pre_ten_list.append(cur_tenure)
                dv_list.append(dv_inc)

            if flipped:
                cur_s = -cur_s
                cur_tenure = 0.0
            cur_u = cur_s * float(rng.uniform(0.65, 0.95))
            if cur_t >= t0 - 1e-6:
                s_el_list.append(cur_s)

        if abs(cur_t - nxt_g) <= 1e-9:
            m_grid[g_idx] = m_val + float(rng.normal(0.0, 0.12))
            u_grid[g_idx] = cur_u
            e_grid[g_idx] = e_val
            g_idx += 1

    return {
        "m": m_grid,
        "u": u_grid,
        "e_tau": e_grid,
        "t_elec": np.array(t_el_list, dtype=np.float64),
        "s_elec": np.array(s_el_list, dtype=np.float64),
        "pre_exposure_elec": np.array(pre_e_list, dtype=np.float64),
        "pre_tenure_elec": np.array(pre_ten_list, dtype=np.float64),
        "delta_v_inc": np.array(dv_list, dtype=np.float64),
    }


def _run_oracle_replica(args: Tuple[str, int, int, int]) -> Dict[str, Any]:
    """Ejecuta una réplica determinista de un oráculo (para `ProcessPoolExecutor`)."""
    oracle_id, rep_idx, n_shifts_mc, n_perm_mc = args
    rng = np.random.default_rng(deterministic_seed("PHYSICS_B_ORACLE", oracle_id, rep_idx))
    # Malla trimestral realista comparable a ESP_CIS/ESP_EAD (N=160, 40 yr) y 20 elecciones (80 yr) para Psi_loop
    t_q = np.linspace(1980.0, 2019.75, 160, dtype=np.float64)
    design = GridDesign(
        design_id="G_PILOT_QTR_160",
        family_archetype="PHYSICS_B_QUARTERLY",
        clock_type="quarterly",
        t_years=t_q,
        eta_opt_by_ch=(0.10, 0.10),
        eta_pes_by_ch=(0.35, 0.35),
        pair_mode="conjugate_2d",
    )

    psi_res = None
    if oracle_id == "N2_OU1D":
        s_ou = generate_n4_ou1d(design, "GSJS", rng)
        ex = _generate_exog_4yr_markov_forcing(t_q, rng, p_turn=0.35)
        m_ser = s_ou.X_obs[:, 0]
        e_ser = ex["u"]
    elif oracle_id == "N5_OU2D_REV":
        s_2d = generate_n5_ou2d_rev(design, "GSJS", rng)
        m_ser = s_2d.X_obs[:, 0]
        e_ser = s_2d.X_obs[:, 1]
    elif oracle_id == "N_HYBRID_EXOG_STEP":
        m_ser = simulate_ou_1d_exact(t_q, 0.30, 1.0, rng) + rng.normal(0.0, 0.12, size=t_q.size)
        ex = _generate_exog_4yr_markov_forcing(t_q, rng, p_turn=0.35)
        e_ser = ex["u"]
        # Para Psi_loop usamos horizonte realista de 80 yr (21 elecciones, como GBR/NOR/USA)
        t_long = np.linspace(1945.0, 2024.75, 320, dtype=np.float64)
        ex_l = _generate_exog_4yr_markov_forcing(t_long, rng, p_turn=0.35)
        psi_res = evaluate_metric3_psi_loop(
            ex_l["t_elec"],
            ex_l["delta_v_inc"],
            ex_l["pre_exposure_elec"],
            ex_l["pre_tenure_elec"],
            ex_l["s_elec"],
            n_perm=n_perm_mc,
            rng=rng,
        )
    elif oracle_id == "N_SLUTSKY_DYAD":
        m_raw = simulate_ou_1d_exact(t_q, 0.30, 1.0, rng)
        m_ser = _gaussian_bilateral_smooth(m_raw, sigma_steps=4.0) + rng.normal(0.0, 0.08, size=t_q.size)
        ex = _generate_exog_4yr_markov_forcing(t_q, rng, p_turn=0.35)
        e_ser = ex["u"]
    elif oracle_id == "P_HYBRID_THERMO_MOD":
        sim = generate_p_hybrid_thermo(t_q, rng)
        m_ser = sim["m"]
        e_ser = sim["u"]
        t_long = np.linspace(1945.0, 2024.75, 320, dtype=np.float64)
        sim_l = generate_p_hybrid_thermo(t_long, rng)
        psi_res = evaluate_metric3_psi_loop(
            sim_l["t_elec"],
            sim_l["delta_v_inc"],
            sim_l["pre_exposure_elec"],
            sim_l["pre_tenure_elec"],
            sim_l["s_elec"],
            n_perm=n_perm_mc,
            rng=rng,
        )
    elif oracle_id == "P2_THERMOSTAT":
        # En P2_THERMOSTAT: X0=Mood, X1=Policy, dM = -a_M*M - b_MP*P => Policy(X1) empuja negativamente a Mood(X0)!
        s_p2 = generate_p2_thermostat(design, "GSJS", rng, r_cycles=2.5)
        m_ser = s_p2.X_obs[:, 0]
        e_ser = s_p2.X_obs[:, 1]
    else:
        raise ValueError(f"Oráculo desconocido: {oracle_id}")

    m1 = evaluate_metric1_skill_oos(
        t_q,
        m_ser,
        e_ser,
        horizons=(8,),
        n_shifts=n_shifts_mc,
        n_ou_surr=n_shifts_mc,
        rng=rng,
    )
    m2 = evaluate_metric2_beta_thermo(
        t_q,
        m_ser,
        e_ser,
        horizons=(8,),
        n_shifts=n_shifts_mc,
        n_ou_surr=n_shifts_mc,
        rng=rng,
    )

    out: Dict[str, Any] = {
        "oracle_id": oracle_id,
        "skill_detected": bool(m1["primary_detected"]),
        "skill_oos": float(m1["primary_skill_oos"]),
        "beta_detected": bool(m2["primary_detected"]),
        "beta_thermo": float(m2["primary_beta_thermo"]),
        "psi_3a_detected": None,
        "psi_3b_detected": None,
    }
    if psi_res is not None:
        a3a = psi_res["arm_3a_incumbent_vote_loss"]
        a3b = psi_res["arm_3b_alternation_hazard"]
        out["psi_3a_detected"] = bool(a3a.get("vs_abs_exposure", {}).get("detected", False))
        out["psi_3b_detected"] = bool(a3b.get("detected", False))
    return out


def run_oracle_calibration_battery(
    *,
    n_mc: int = 200,
    workers: int = 4,
    n_shifts_mc: int = 119,
    n_perm_mc: int = 199,
) -> Dict[str, Any]:
    """Ejecuta los 4 nulos adversarios + 2 positivos y certifica la puerta `FPR <= 0.05` OOS."""
    null_ids = ("N2_OU1D", "N5_OU2D_REV", "N_HYBRID_EXOG_STEP", "N_SLUTSKY_DYAD")
    pos_ids = ("P_HYBRID_THERMO_MOD", "P2_THERMOSTAT")
    all_ids = null_ids + pos_ids

    jobs: List[Tuple[str, int, int, int]] = [
        (oid, rep, int(n_shifts_mc), int(n_perm_mc))
        for oid in all_ids
        for rep in range(int(n_mc))
    ]
    t0 = time.perf_counter()
    if int(workers) > 1:
        with ProcessPoolExecutor(max_workers=min(int(workers), 4)) as ex:
            rows = list(ex.map(_run_oracle_replica, jobs, chunksize=8))
    else:
        rows = [_run_oracle_replica(j) for j in jobs]
    elapsed = time.perf_counter() - t0

    summary: Dict[str, Any] = {}
    all_nulls_pass = True
    max_null_fpr = 0.0
    for oid in all_ids:
        sub = [r for r in rows if r["oracle_id"] == oid]
        is_null = oid in null_ids
        rate_skill = float(np.mean([1.0 if r["skill_detected"] else 0.0 for r in sub]))
        rate_beta = float(np.mean([1.0 if r["beta_detected"] else 0.0 for r in sub]))
        med_skill = float(np.median([r["skill_oos"] for r in sub]))
        med_beta = float(np.median([r["beta_thermo"] for r in sub]))

        p3a_vals = [1.0 if r["psi_3a_detected"] else 0.0 for r in sub if r["psi_3a_detected"] is not None]
        p3b_vals = [1.0 if r["psi_3b_detected"] else 0.0 for r in sub if r["psi_3b_detected"] is not None]
        rate_3a = float(np.mean(p3a_vals)) if p3a_vals else None
        rate_3b = float(np.mean(p3b_vals)) if p3b_vals else None

        rates_here = [rate_skill, rate_beta] + ([rate_3a] if rate_3a is not None else []) + ([rate_3b] if rate_3b is not None else [])
        cell_max = max(rates_here)
        passed = bool(cell_max <= DEFAULT_ALPHA + 1e-12) if is_null else bool(max(rate_skill, rate_beta) >= 0.70)
        if is_null:
            max_null_fpr = max(max_null_fpr, cell_max)
            if not passed:
                all_nulls_pass = False

        summary[oid] = {
            "is_null": is_null,
            "n_mc": len(sub),
            "rate_skill_oos": round(rate_skill, 4),
            "rate_beta_thermo": round(rate_beta, 4),
            "rate_psi_3a_vote_loss": round(rate_3a, 4) if rate_3a is not None else None,
            "rate_psi_3b_hazard": round(rate_3b, 4) if rate_3b is not None else None,
            "median_skill_oos": round(med_skill, 4),
            "median_beta_thermo": round(med_beta, 4),
            "gate_passed": passed,
        }

    return {
        "n_mc_per_oracle": int(n_mc),
        "elapsed_sec": round(elapsed, 2),
        "all_4_nulls_fpr_le_005": bool(all_nulls_pass),
        "max_null_fpr_observed": round(max_null_fpr, 4),
        "oracles": summary,
    }


# =============================================================================
# 6. EXTRACCIÓN DE VOTO INCUMBENTE TIPO A EN {ESP, GBR, NOR, USA}
# =============================================================================


def build_parlgov_incumbent_vote_loss_for_iso(
    iso: str,
    shares_df: pd.DataFrame,
    cabs_df: pd.DataFrame,
    marpor_forcing: Dict[str, np.ndarray],
) -> Dict[str, Any]:
    """
    Reconstruye para `ESP`, `GBR` o `NOR` la serie discreta `Tipo A` de elecciones parlamentarias:
      - `Delta V_inc(t_e)`: cambio en cuota conjunta de voto de los partidos del gabinete saliente
        (`cabinet_party == 1`, no caretaker) entre la elección previa `t_{e-1}` y la elección `t_e`.
      - Emparejado causalmente con `pre_exposure` `E_4(t_e^-)`, `pre_tenure` `T_bloc(t_e^-)`,
        y signos centrados `s_rel(t_e)` desde `MARPOR_CABINET_SUPPLY`.
    """
    sh = shares_df[shares_df["country_iso3"] == iso].copy()
    cb = cabs_df[(cabs_df["country_iso3"] == iso) & (~cabs_df["caretaker_flag"].astype(bool))].copy()
    cb = cb.sort_values("start_t_years").reset_index(drop=True)

    # Mapa election_id -> (t_years, {parlgov_party_id: eff_vote_share})
    elec_map: Dict[int, Tuple[float, Dict[int, float]]] = {}
    for eid, grp in sh.groupby("election_id"):
        t_yr = float(grp["t_years"].iloc[0])
        p_map = {int(r.parlgov_party_id): float(r.eff_vote_share) for r in grp.itertuples(index=False)}
        elec_map[int(eid)] = (t_yr, p_map)

    sorted_elecs = sorted(elec_map.items(), key=lambda kv: kv[1][0])
    # Alinear con las elecciones MARPOR centradas (rango post-1945 o transición ESP 1977+)
    t_mp = marpor_forcing["t_elec"]
    u_mp = marpor_forcing["u_rel"]
    s_mp = marpor_forcing["s_rel"]

    # Para cada elección MARPOR t_e, localizar la elección ParlGov más cercana (<= 0.6 yr) y su previa
    dv_out = np.full(t_mp.size, math.nan, dtype=np.float64)
    for k, te in enumerate(t_mp):
        best_idx = None
        best_diff = 0.65
        for idx_e, (_, (t_pg, _)) in enumerate(sorted_elecs):
            diff = abs(t_pg - float(te))
            if diff < best_diff:
                best_diff = diff
                best_idx = idx_e
        if best_idx is None or best_idx == 0:
            continue
        _, (t_cur, map_cur) = sorted_elecs[best_idx]
        _, (t_prev, map_prev) = sorted_elecs[best_idx - 1]

        # Gabinete no-caretaker saliente inmediatamente anterior a t_cur
        prev_cabs = cb[cb["start_t_years"] < t_cur - 0.05]
        if prev_cabs.empty:
            continue
        inc_row = prev_cabs.iloc[-1]
        inc_party_ids = [int(spec[0]) for spec in inc_row["cabinet_party_specs"]]
        if not inc_party_ids:
            continue

        v_prev = sum(map_prev.get(pid, 0.0) for pid in inc_party_ids)
        v_cur = sum(map_cur.get(pid, 0.0) for pid in inc_party_ids)
        if v_prev > 1.0:
            dv_out[k] = float(v_cur - v_prev)

    # Exposición y tenure estrictamente pre-elección (en t_mp - 0.01 yr)
    proj_pre = project_step_forcing_to_grid(t_mp - 0.01, t_mp, u_mp, s_mp, tau_half_yr=DEFAULT_TAU_PRIMARY_YR)
    return {
        "t_elec": t_mp,
        "delta_v_inc": dv_out,
        "pre_exposure": proj_pre["e_tau"],
        "pre_tenure_yr": proj_pre["t_bloc"],
        "bloc_signs": s_mp,
    }


# =============================================================================
# 7. CONTRASTE EMPÍRICO SANDBOX ({ESP, USA, GBR, NOR}) — TIPO A vs TIPO B
# =============================================================================


def run_empirical_sandbox_4p(
    fw: SandboxFirewall,
    *,
    tau_primary: float = DEFAULT_TAU_PRIMARY_YR,
) -> Dict[str, Any]:
    """Ejecuta el contraste empírico exclusivamente sobre {ESP, USA, GBR, NOR}, segregado Tipo A vs Tipo B."""
    shares_df, cabs_df = fw.load_parlgov_sandbox()

    # 1) Cargar MARPOR centrado para los 4 países + auditoría de sesgo RILE crudo vs centrado
    marpor_by_iso: Dict[str, Dict[str, np.ndarray]] = {}
    rile_ablation_summary: Dict[str, Any] = {}
    for iso in ("ESP", "GBR", "NOR", "USA"):
        mp = fw.load_canonical_npz(iso, f"{iso}_MARPOR_CABINET_SUPPLY_RC_S1")
        ch = {name: mp["state_raw"][:, i] for i, name in enumerate(mp["channel_names"])}
        fc = compute_centered_marpor_forcing(
            mp["t_years"],
            ch["cab_rile_weighted"],
            ch["parl_rile_weighted"],
        )
        marpor_by_iso[iso] = fc
        rile_ablation_summary[iso] = {
            "n_elections": int(mp["t_years"].size),
            "year_range": [round(float(mp["t_years"][0]), 2), round(float(mp["t_years"][-1]), 2)],
            "raw_pct_negative": round(float(np.mean(fc["r_cab"] < 0.0) * 100.0), 1),
            "centered_pct_negative": round(float(np.mean(fc["delta_r"] < 0.0) * 100.0), 1),
            "raw_sign_flips": int(np.sum(np.diff(fc["s_raw"]) != 0)),
            "centered_sign_flips": int(np.sum(np.diff(fc["s_rel"][fc["s_rel"] != 0.0]) != 0)),
        }

    # =========================================================================
    # BLOQUE A · TIPO A PURO (Cero suavizado dyad-ratios / IRT)
    # =========================================================================
    tipo_a_results: Dict[str, Any] = {}

    # A1. ESP_ESP_CIS_SYMPATHY_QUARTERLY (Tipo A puro, N=131) — centrado vs crudo
    esp_cis = fw.load_canonical_npz("ESP", "ESP_ESP_CIS_SYMPATHY_QUARTERLY_RC_S1")
    esp_cis_m = esp_cis["state_unbounded"][:, 0]  # net_bloc_sympathy_right_minus_left (P-odd nativo!)
    esp_fc = marpor_by_iso["ESP"]
    esp_cis_centered = project_step_forcing_to_grid(
        esp_cis["t_years"], esp_fc["t_elec"], esp_fc["u_rel"], esp_fc["s_rel"], tau_half_yr=tau_primary
    )
    esp_cis_raw = project_step_forcing_to_grid(
        esp_cis["t_years"], esp_fc["t_elec"], esp_fc["u_raw"], esp_fc["s_raw"], tau_half_yr=tau_primary
    )
    rng_a1 = np.random.default_rng(deterministic_seed("EMP_TIPO_A", "ESP_CIS"))
    tipo_a_results["ESP_CIS_SYMPATHY_QUARTERLY"] = {
        "iso3": "ESP",
        "causal_class": "A",
        "n_obs": int(esp_cis["t_years"].size),
        "span_yr": round(float(esp_cis["t_years"][-1] - esp_cis["t_years"][0]), 2),
        "centered_marpor": {
            "metric1_skill_oos": evaluate_metric1_skill_oos(esp_cis["t_years"], esp_cis_m, esp_cis_centered["u"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_a1),
            "metric2_beta_thermo": evaluate_metric2_beta_thermo(esp_cis["t_years"], esp_cis_m, esp_cis_centered["u"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_a1),
            "metric4_c_reg": evaluate_metric4_c_reg_and_damping(esp_cis["t_years"], esp_cis_m, esp_cis_centered["u"], h_local=8),
        },
        "sensitivity_exposure_e4": {
            "metric1_skill_oos": evaluate_metric1_skill_oos(esp_cis["t_years"], esp_cis_m, esp_cis_centered["e_tau"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_a1),
            "metric2_beta_thermo": evaluate_metric2_beta_thermo(esp_cis["t_years"], esp_cis_m, esp_cis_centered["e_tau"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_a1),
        },
        "ablation_uncentered_rile": {
            "metric1_skill_oos": evaluate_metric1_skill_oos(esp_cis["t_years"], esp_cis_m, esp_cis_raw["u"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_a1),
            "metric2_beta_thermo": evaluate_metric2_beta_thermo(esp_cis["t_years"], esp_cis_m, esp_cis_raw["u"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_a1),
        },
    }

    # A2. USA_USA_EXEC_APPROVAL_QUARTERLY (Tipo A puro, N=313) — desgaste intralegislatura sin saltos
    usa_app = fw.load_canonical_npz("USA", "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2")
    usa_app_raw = usa_app["state_raw"][:, 0]  # gallup_net_approval
    usa_app_sw = usa_app["state_raw"][:, 2]  # exec_signed_tenure_qtr_sawtooth
    usa_app_mids = segment_mandates_from_sawtooth(usa_app_sw)
    usa_mp_fc = marpor_by_iso["USA"]
    usa_app_mp = project_step_forcing_to_grid(
        usa_app["t_years"], usa_mp_fc["t_elec"], usa_mp_fc["u_rel"], usa_mp_fc["s_rel"], tau_half_yr=tau_primary
    )
    rng_a2 = np.random.default_rng(deterministic_seed("EMP_TIPO_A", "USA_EXEC_APPROVAL"))
    tipo_a_results["USA_EXEC_APPROVAL_INTRALEG"] = {
        "iso3": "USA",
        "causal_class": "A",
        "n_obs": int(usa_app["t_years"].size),
        "span_yr": round(float(usa_app["t_years"][-1] - usa_app["t_years"][0]), 2),
        "intraleg_wear": evaluate_intraleg_approval_wear(
            usa_app["t_years"],
            usa_app_raw,
            usa_app_mids,
            np.abs(usa_app_mp["u"]),
            horizons=(4, 8),
            rng=rng_a2,
        ),
    }

    # A3. Psi_loop electoral discreto (Tipo A puro) en ESP, GBR, NOR y USA
    psi_loop_by_country: Dict[str, Any] = {}
    for iso in ("ESP", "GBR", "NOR"):
        rng_p = np.random.default_rng(deterministic_seed("EMP_PSI_LOOP", iso))
        el_data = build_parlgov_incumbent_vote_loss_for_iso(iso, shares_df, cabs_df, marpor_by_iso[iso])
        psi_loop_by_country[iso] = evaluate_metric3_psi_loop(
            el_data["t_elec"],
            el_data["delta_v_inc"],
            el_data["pre_exposure"],
            el_data["pre_tenure_yr"],
            el_data["bloc_signs"],
            n_perm=499,
            rng=rng_p,
        )

    # USA Psi_loop: USA_PRES_ELECTION_INCUMBENCY (post-1933 Anti-Blair y completo 1856+) + USA_HOUSE_POPVOTE
    usa_pres = fw.load_canonical_npz("USA", "USA_USA_PRES_ELECTION_INCUMBENCY_RC_S1")
    tp_u = usa_pres["t_years"]
    mask_u33 = tp_u >= 1933.0
    # Margen 2-partidos del partido incumbente como proxy directo de rendimiento incumbente (Delta respecto al previo)
    v_pres = usa_pres["state_raw"][mask_u33, 0]
    ten_pres = usa_pres["state_raw"][mask_u33, 2]
    tp_u33 = tp_u[mask_u33]
    usa_f_el = build_usa_exec_forcing_on_grid(tp_u33 + 0.30, tau_half_yr=tau_primary)  # signo post-inauguración
    usa_f_pre = build_usa_exec_forcing_on_grid(tp_u33 - 0.10, tau_half_yr=tau_primary)
    # Cambio de voto incumbente vs elección previa (donde margen > 0 = ganancia, < 0 = pérdida; también probamos nivel directo!)
    dv_pres = np.full(v_pres.size, math.nan, dtype=np.float64)
    dv_pres[1:] = np.diff(v_pres)
    rng_pu = np.random.default_rng(deterministic_seed("EMP_PSI_LOOP", "USA_PRES"))
    psi_loop_by_country["USA_PRES_POST1933"] = evaluate_metric3_psi_loop(
        tp_u33,
        v_pres,  # margen neto 2-partidos del partido en Casa Blanca (0 = empate, <0 = derrota del incumbente)
        usa_f_pre["e_tau"],
        ten_pres,
        usa_f_el["s"],
        n_perm=499,
        rng=rng_pu,
    )
    psi_loop_by_country["USA_PRES_POST1933"]["note_arm3a_target"] = (
        "incumbent_party_pop_vote_margin_2p (margen popular del partido incumbente en Casa Blanca, Tipo A)"
    )

    # USA House PopVote (bienal, 1934-2018, N=43)
    usa_hp = fw.load_canonical_npz("USA", "USA_USA_HOUSE_POPVOTE_BIENNIAL_RC_S1")
    m_hp = usa_hp["t_years"] >= 1933.0
    thp = usa_hp["t_years"][m_hp]
    vhp = usa_hp["state_raw"][m_hp, 0]  # incumbent_wh_house_vote_margin_2p
    hp_pre = build_usa_exec_forcing_on_grid(thp - 0.10, tau_half_yr=tau_primary)
    hp_post = build_usa_exec_forcing_on_grid(thp + 0.30, tau_half_yr=tau_primary)
    rng_ph = np.random.default_rng(deterministic_seed("EMP_PSI_LOOP", "USA_HOUSE"))
    psi_loop_by_country["USA_HOUSE_POST1933"] = evaluate_metric3_psi_loop(
        thp,
        vhp,
        hp_pre["e_tau"],
        hp_pre["t_bloc"],
        hp_post["s"],
        n_perm=499,
        rng=rng_ph,
    )
    psi_loop_by_country["USA_HOUSE_POST1933"]["note_arm3a_target"] = (
        "incumbent_wh_house_vote_margin_2p (margen bienal de la Cámara para el partido en Casa Blanca, Tipo A)"
    )
    tipo_a_results["PSI_LOOP_DISCRETE_ELECTIONS"] = psi_loop_by_country

    # =========================================================================
    # BLOQUE B · TIPO B CORROBORACIÓN EXPLORATORIA (Dyad-Ratios)
    # =========================================================================
    tipo_b_results: Dict[str, Any] = {}

    # B1. USA_USA_MOOD_QUARTERLY (Tipo B, N=265) con u_rel instantáneo primario + sensibilidad E_tau (2, 4, 8 yr)
    usa_mood = fw.load_canonical_npz("USA", "USA_USA_MOOD_QUARTERLY_RC_S1")
    um_t = usa_mood["t_years"]
    um_m = usa_mood["state_unbounded"][:, 0]  # stimson_mood_qtr_lr (P-odd nativo!)
    rng_b1 = np.random.default_rng(deterministic_seed("EMP_TIPO_B", "USA_MOOD"))
    uf_prim = build_usa_exec_forcing_on_grid(um_t, tau_half_yr=tau_primary)
    um_primary_u = {
        "metric1_skill_oos": evaluate_metric1_skill_oos(um_t, um_m, uf_prim["u"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_b1),
        "metric2_beta_thermo": evaluate_metric2_beta_thermo(um_t, um_m, uf_prim["u"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_b1),
        "metric4_c_reg": evaluate_metric4_c_reg_and_damping(um_t, um_m, uf_prim["u"], h_local=8),
    }
    um_by_tau: Dict[str, Any] = {}
    for tau_v in DEFAULT_TAU_SENSITIVITY_YR:
        uf = build_usa_exec_forcing_on_grid(um_t, tau_half_yr=tau_v)
        m1_t = evaluate_metric1_skill_oos(um_t, um_m, uf["e_tau"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_b1)
        m2_t = evaluate_metric2_beta_thermo(um_t, um_m, uf["e_tau"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_b1)
        um_by_tau[f"e_tau_{tau_v:.0f}yr"] = {
            "skill_h8": m1_t["primary_skill_oos"],
            "p_oos_h8": m1_t["primary_p_oos"],
            "beta_h8": m2_t["primary_beta_thermo"],
            "p_beta_h8": m2_t["primary_p_beta"],
        }
    tipo_b_results["USA_MOOD_QUARTERLY"] = {
        "iso3": "USA",
        "causal_class": "B",
        "n_obs": int(um_t.size),
        "span_yr": round(float(um_t[-1] - um_t[0]), 2),
        "primary_tau_4yr": um_primary_u,
        "sensitivity_by_tau": um_by_tau,
    }

    # B2 & B3. ESP_EAD y GBR_EAD (Tipo B): intralegislatura + ablación signed_ead crudo vs centrado
    for iso, spell in (
        ("ESP", "ESP_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1"),
        ("GBR", "GBR_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1"),
    ):
        ead = fw.load_canonical_npz(iso, spell)
        te_q = ead["t_years"]
        ch_e = {name: ead["state_raw"][:, i] for i, name in enumerate(ead["channel_names"])}
        raw_net = ch_e["raw_net_ead_unsmoothed_qtr"]
        old_signed = ch_e["signed_ead_unsmoothed_qtr"]
        old_stock = ch_e["exec_exp_stock_qtr_d8yr"]
        sw_u = ch_e["exec_unsigned_tenure_qtr_sawtooth"]
        mids_e = segment_mandates_from_sawtooth(sw_u)

        fc_iso = marpor_by_iso[iso]
        proj_c = project_step_forcing_to_grid(te_q, fc_iso["t_elec"], fc_iso["u_rel"], fc_iso["s_rel"], tau_half_yr=tau_primary)
        # Reconstrucción orientada con signo puro s_rel (sin atenuación 0.14 de Rajoy) para ablación
        new_signed_pure = proj_c["s"] * raw_net

        rng_e = np.random.default_rng(deterministic_seed("EMP_TIPO_B", spell))
        tipo_b_results[f"{iso}_EAD_DYAD_APPROVAL"] = {
            "iso3": iso,
            "causal_class": "B",
            "n_obs": int(te_q.size),
            "span_yr": round(float(te_q[-1] - te_q[0]), 2),
            "intraleg_wear_no_cliffs": evaluate_intraleg_approval_wear(
                te_q, raw_net, mids_e, np.abs(proj_c["u"]), horizons=(4, 8), rng=rng_e
            ),
            "ablation_signed_old_uncentered_d8yr": {
                "metric1_skill_oos": evaluate_metric1_skill_oos(te_q, old_signed, old_stock, horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_e),
                "metric2_beta_thermo": evaluate_metric2_beta_thermo(te_q, old_signed, old_stock, horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_e),
            },
            "ablation_signed_centered_pure_sign_d4yr": {
                "metric1_skill_oos": evaluate_metric1_skill_oos(te_q, new_signed_pure, proj_c["u"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_e),
                "metric2_beta_thermo": evaluate_metric2_beta_thermo(te_q, new_signed_pure, proj_c["u"], horizons=(4, 8, 12), n_shifts=199, n_ou_surr=199, rng=rng_e),
                "metric4_c_reg": evaluate_metric4_c_reg_and_damping(te_q, new_signed_pure, proj_c["u"], h_local=8),
            },
        }

    # B4. GBR_GBR_POLICY_MOOD_ANNUAL (Tipo B, N=71, anual h = 1, 2, 3 yr) — centrado vs crudo
    gbr_m = fw.load_canonical_npz("GBR", "GBR_GBR_POLICY_MOOD_ANNUAL_RC_S1")
    tgm = gbr_m["t_years"]
    gm_val = gbr_m["state_unbounded"][:, 0]  # gbr_mood_right_50_minus_mood180u (P-odd nativo!)
    fc_gbr = marpor_by_iso["GBR"]
    gm_cent = project_step_forcing_to_grid(tgm, fc_gbr["t_elec"], fc_gbr["u_rel"], fc_gbr["s_rel"], tau_half_yr=tau_primary)
    gm_raw = project_step_forcing_to_grid(tgm, fc_gbr["t_elec"], fc_gbr["u_raw"], fc_gbr["s_raw"], tau_half_yr=tau_primary)
    rng_b4 = np.random.default_rng(deterministic_seed("EMP_TIPO_B", "GBR_POLICY_MOOD"))
    tipo_b_results["GBR_POLICY_MOOD_ANNUAL"] = {
        "iso3": "GBR",
        "causal_class": "B",
        "n_obs": int(tgm.size),
        "span_yr": round(float(tgm[-1] - tgm[0]), 2),
        "centered_marpor": {
            "metric1_skill_oos": evaluate_metric1_skill_oos(tgm, gm_val, gm_cent["u"], horizons=(1, 2, 3), min_train_floor=20, n_shifts=199, n_ou_surr=199, rng=rng_b4),
            "metric2_beta_thermo": evaluate_metric2_beta_thermo(tgm, gm_val, gm_cent["u"], horizons=(1, 2, 3), n_shifts=199, n_ou_surr=199, rng=rng_b4),
            "metric4_c_reg": evaluate_metric4_c_reg_and_damping(tgm, gm_val, gm_cent["u"], h_local=2, window_yr=25.0, step_yr=5.0, min_win_obs=14),
        },
        "ablation_uncentered_rile": {
            "metric1_skill_oos": evaluate_metric1_skill_oos(tgm, gm_val, gm_raw["u"], horizons=(1, 2, 3), min_train_floor=20, n_shifts=199, n_ou_surr=199, rng=rng_b4),
            "metric2_beta_thermo": evaluate_metric2_beta_thermo(tgm, gm_val, gm_raw["u"], horizons=(1, 2, 3), n_shifts=199, n_ou_surr=199, rng=rng_b4),
        },
    }

    return {
        "epistemic_label": "PILOTO_EXPLORATORIO_SANDBOX_4P",
        "tau_primary_yr": float(tau_primary),
        "marpor_rile_centering_ablation": rile_ablation_summary,
        "bloque_a_tipo_a_puro": tipo_a_results,
        "bloque_b_tipo_b_exploratorio": tipo_b_results,
    }


# =============================================================================
# 8. GENERACIÓN DEL INFORME MARKDOWN Y CLI
# =============================================================================


def build_markdown_report(payload: Dict[str, Any]) -> str:
    fw = payload["sandbox_firewall_audit"]
    oc = payload["oracle_calibration"]
    emp = payload.get("empirical_sandbox_4p")

    lines: List[str] = [
        "# Piloto Exploratorio Aislado — Física B (Termostato Forzado Híbrido Continuo–Discreto)",
        "",
        "> [!IMPORTANT]",
        "> **Etiqueta Epistémica:** `PILOTO_EXPLORATORIO_SANDBOX_4P` (rama `feat/politopus-studio`, `0` cambios en `politopus/`, `data/` ni `master`).  ",
        f"> **Cortafuegos Sandbox:** `non_sandbox_files_opened_count = {fw['non_sandbox_files_opened_count']}` | Países abiertos: `{fw['countries_touched']}` (`44` países restantes 100 % vírgenes).",
        "",
        "---",
        "",
        "## 1. Puerta de Calibración de Oráculos (`FPR <= 0.05` OOS en 4 Nulos Adversarios + 2 Positivos)",
        "",
        f"- **Réplicas Monte Carlo por oráculo:** `{oc['n_mc_per_oracle']}` | **Tiempo:** `{oc['elapsed_sec']} s`",
        f"- **Puerta `4/4` Nulos `FPR <= 0.05`:** **`{'PASS' if oc['all_4_nulls_fpr_le_005'] else 'FAIL'}`** (FPR máximo observado en nulos = `{oc['max_null_fpr_observed']:.4f}`)",
        "",
        "| Oráculo | Tipo | `Skill_OOS` vs `H0_OU` | `β_thermo` (`eq0`) | `Ψ_3a` (`ΔV_inc`) | `Ψ_3b` (Hazard) | Mediana `Skill_OOS` | Mediana `β` | Puerta |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
    ]
    for oid, r in oc["oracles"].items():
        p3a = f"{r['rate_psi_3a_vote_loss']:.3f}" if r["rate_psi_3a_vote_loss"] is not None else "—"
        p3b = f"{r['rate_psi_3b_hazard']:.3f}" if r["rate_psi_3b_hazard"] is not None else "—"
        kind = "NULO" if r["is_null"] else "POSITIVO"
        st = "PASS" if r["gate_passed"] else "FAIL"
        lines.append(
            f"| `{oid}` | {kind} | `{r['rate_skill_oos']:.3f}` | `{r['rate_beta_thermo']:.3f}` | `{p3a}` | `{p3b}` | `{r['median_skill_oos']:+.3f}` | `{r['median_beta_thermo']:+.3f}` | **{st}** |"
        )

    if emp is None:
        lines.extend(["", "> [!CAUTION]", "> Contraste empírico detenido porque la puerta `FPR <= 0.05` no pasó."])
        return "\n".join(lines) + "\n"

    lines.extend([
        "",
        "---",
        "",
        "## 2. Corrección Causal `MARPOR RILE` Centrado (`R_cab - R_parl`, `Tipo A` cero *look-ahead*)",
        "",
        "| País | Elecciones (`MARPOR`) | Crudo `% Negativo` (giros) | Centrado `R_cab - R_parl` `% Negativo` (giros) |",
        "| :--- | :--- | :--- | :--- |",
    ])
    for iso, ra in emp["marpor_rile_centering_ablation"].items():
        lines.append(
            f"| `{iso}` | `N={ra['n_elections']}` (`{ra['year_range'][0]:.0f}–{ra['year_range'][1]:.0f}`) | `{ra['raw_pct_negative']:.1f}%` (`{ra['raw_sign_flips']}` giros) | **`{ra['centered_pct_negative']:.1f}%`** (`{ra['centered_sign_flips']}` giros) |"
        )

    # Bloque A: Tipo A Puro
    ba = emp["bloque_a_tipo_a_puro"]
    cis_c = ba["ESP_CIS_SYMPATHY_QUARTERLY"]["centered_marpor"]
    cis_r = ba["ESP_CIS_SYMPATHY_QUARTERLY"]["ablation_uncentered_rile"]
    u_wear = ba["USA_EXEC_APPROVAL_INTRALEG"]["intraleg_wear"]["by_horizon"]

    lines.extend([
        "",
        "---",
        "",
        "## 3. Bloque Empírico A — `Tipo A` Puro (`ESP`, `USA`, `GBR`, `NOR`)",
        "",
        "### 3.1 Series Continuas / Intralegislatura `Tipo A`",
        "",
        "| Serie `Tipo A` | Variación | `Skill_OOS` (`h=8` vs `H0_OU`) | `p_OOS` | `β_thermo` (`h=8`) | `p_β` | `C_reg` (`>0`) | `ζ_eff` (`AR2`) |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |",
        f"| `ESP_CIS_SYMPATHY` (`N=131`) | Centrado `R_cab - R_parl` (`τ=4y`) | `{cis_c['metric1_skill_oos']['primary_skill_oos']:+.4f}` | `{cis_c['metric1_skill_oos']['primary_p_oos']:.4f}` | `{cis_c['metric2_beta_thermo']['primary_beta_thermo']:+.4f}` | `{cis_c['metric2_beta_thermo']['primary_p_beta']:.4f}` | `{cis_c['metric4_c_reg']['c_reg_pos_frac']}` | `{cis_c['metric4_c_reg']['zeta_eff_ar2']}` (`{cis_c['metric4_c_reg']['damping_class']}`) |",
        f"| `ESP_CIS_SYMPATHY` (`N=131`) | Ablación `RILE` sin centrar | `{cis_r['metric1_skill_oos']['primary_skill_oos']:+.4f}` | `{cis_r['metric1_skill_oos']['primary_p_oos']:.4f}` | `{cis_r['metric2_beta_thermo']['primary_beta_thermo']:+.4f}` | `{cis_r['metric2_beta_thermo']['primary_p_beta']:.4f}` | — | — |",
        "",
        "**Desgaste intralegislatura `USA_EXEC_APPROVAL_QUARTERLY` (`Tipo A`, `N=313`, cero saltos electorales):**",
    ])
    for h_k, wr in u_wear.items():
        if wr.get("status") == "OK":
            lines.append(
                f"- Horizonte `h={h_k}` trim. (`{wr['n_pairs']}` pares en `{wr['n_mandates']}` mandatos): tasa desgaste = **`{wr['mean_wear_rate_per_yr']:+.2f}` pts/año** (`t_wear={wr['t_wear_cost_of_ruling']:.2f}`, `p_wild={wr['p_wear_cluster_wild']:.4f}`); aceleración por `|u_rel|` `θ₂={wr['theta2_ideology_accel']}` (`p={wr['p_theta2_cluster_perm']}`)."
            )

    lines.extend([
        "",
        "### 3.2 Bucle Electoral Discreto `Ψ_loop` (`Tipo A` Puro — Sin Sesgo Mecánico)",
        "",
        "| País / Serie | `N` elec. | Brazo 3a: `ψ_V` vs `Tenure` (`p`) | Brazo 3a: `ψ_V` vs `|E_4|` (`p`) | Brazo 3b: Alternancias | Dur. media `Flip` vs `Stay` (yr) | `β_hazard` (`p_Markov`) |",
        "| :--- | ---: | :--- | :--- | :---: | :---: | :--- |",
    ])
    for key_p, pr in ba["PSI_LOOP_DISCRETE_ELECTIONS"].items():
        a3a = pr["arm_3a_incumbent_vote_loss"]
        a3b = pr["arm_3b_alternation_hazard"]
        n_el = a3a.get("n_elections", a3b.get("n_transitions", "—"))
        s_ten = f"`{a3a['vs_tenure']['psi_v']:+.3f}` (`p={a3a['vs_tenure']['p_perm']:.3f}`)" if a3a.get("status") == "OK" else "—"
        s_exp = f"`{a3a['vs_abs_exposure']['psi_v']:+.3f}` (`p={a3a['vs_abs_exposure']['p_perm']:.3f}`)" if a3a.get("status") == "OK" else "—"
        if a3b.get("status") == "OK":
            s_alt = f"`{a3b['n_alternations']}/{a3b['n_transitions']}`"
            s_dur = f"`{a3b['mean_pre_duration_when_flip_yr']:.1f}` vs `{a3b['mean_pre_duration_when_stay_yr']:.1f}`"
            s_haz = f"`{a3b['beta_hazard_logit']:+.3f}` (`p={a3b['p_hazard_markov']:.3f}`)"
        else:
            s_alt, s_dur, s_haz = "—", "—", "—"
        lines.append(f"| `{key_p}` | {n_el} | {s_ten} | {s_exp} | {s_alt} | {s_dur} | {s_haz} |")

    # Bloque B: Tipo B Corroboración Exploratoria
    bb = emp["bloque_b_tipo_b_exploratorio"]
    um_p = bb["USA_MOOD_QUARTERLY"]["primary_tau_4yr"]
    gm_c = bb["GBR_POLICY_MOOD_ANNUAL"]["centered_marpor"]
    gm_r = bb["GBR_POLICY_MOOD_ANNUAL"]["ablation_uncentered_rile"]
    esp_e = bb["ESP_EAD_DYAD_APPROVAL"]
    gbr_e = bb["GBR_EAD_DYAD_APPROVAL"]

    lines.extend([
        "",
        "---",
        "",
        "## 4. Bloque Empírico B — `Tipo B` Corroboración Exploratoria (*Dyad-Ratios*)",
        "",
        "| Serie `Tipo B` | Especificación | `Skill_OOS` vs `H0_OU` | `p_OOS` | `β_thermo` (`eq0`) | `p_β` | `C_reg` (`>0`) | `ζ_eff` |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |",
        f"| `USA_MOOD_QUARTERLY` (`N=265`) | `exec_calendar` (`τ=4y`, `h=8`) | **`{um_p['metric1_skill_oos']['primary_skill_oos']:+.4f}`** | **`{um_p['metric1_skill_oos']['primary_p_oos']:.4f}`** | **`{um_p['metric2_beta_thermo']['primary_beta_thermo']:+.4f}`** | **`{um_p['metric2_beta_thermo']['primary_p_beta']:.4f}`** | `{um_p['metric4_c_reg']['c_reg_pos_frac']}` | `{um_p['metric4_c_reg']['zeta_eff_ar2']}` (`{um_p['metric4_c_reg']['damping_class']}`) |",
        f"| `GBR_POLICY_MOOD_ANNUAL` (`N=71`) | Centrado `R_cab - R_parl` (`τ=4y`, `h=2y`) | `{gm_c['metric1_skill_oos']['primary_skill_oos']:+.4f}` | `{gm_c['metric1_skill_oos']['primary_p_oos']:.4f}` | `{gm_c['metric2_beta_thermo']['primary_beta_thermo']:+.4f}` | `{gm_c['metric2_beta_thermo']['primary_p_beta']:.4f}` | `{gm_c['metric4_c_reg']['c_reg_pos_frac']}` | `{gm_c['metric4_c_reg']['zeta_eff_ar2']}` (`{gm_c['metric4_c_reg']['damping_class']}`) |",
        f"| `GBR_POLICY_MOOD_ANNUAL` (`N=71`) | Ablación `RILE` sin centrar | `{gm_r['metric1_skill_oos']['primary_skill_oos']:+.4f}` | `{gm_r['metric1_skill_oos']['primary_p_oos']:.4f}` | `{gm_r['metric2_beta_thermo']['primary_beta_thermo']:+.4f}` | `{gm_r['metric2_beta_thermo']['primary_p_beta']:.4f}` | — | — |",
        f"| `ESP_EAD` (`N=142`, orientado) | Centrado signo puro (`τ=4y`, `h=8`) | `{esp_e['ablation_signed_centered_pure_sign_d4yr']['metric1_skill_oos']['primary_skill_oos']:+.4f}` | `{esp_e['ablation_signed_centered_pure_sign_d4yr']['metric1_skill_oos']['primary_p_oos']:.4f}` | `{esp_e['ablation_signed_centered_pure_sign_d4yr']['metric2_beta_thermo']['primary_beta_thermo']:+.4f}` | `{esp_e['ablation_signed_centered_pure_sign_d4yr']['metric2_beta_thermo']['primary_p_beta']:.4f}` | `{esp_e['ablation_signed_centered_pure_sign_d4yr']['metric4_c_reg']['c_reg_pos_frac']}` | `{esp_e['ablation_signed_centered_pure_sign_d4yr']['metric4_c_reg']['zeta_eff_ar2']}` |",
        f"| `ESP_EAD` (`N=142`, antiguo) | Ablación `RILE` crudo (`d8yr`, `h=8`) | `{esp_e['ablation_signed_old_uncentered_d8yr']['metric1_skill_oos']['primary_skill_oos']:+.4f}` | `{esp_e['ablation_signed_old_uncentered_d8yr']['metric1_skill_oos']['primary_p_oos']:.4f}` | `{esp_e['ablation_signed_old_uncentered_d8yr']['metric2_beta_thermo']['primary_beta_thermo']:+.4f}` | `{esp_e['ablation_signed_old_uncentered_d8yr']['metric2_beta_thermo']['primary_p_beta']:.4f}` | — | — |",
        f"| `GBR_EAD` (`N=295`, orientado) | Centrado signo puro (`τ=4y`, `h=8`) | `{gbr_e['ablation_signed_centered_pure_sign_d4yr']['metric1_skill_oos']['primary_skill_oos']:+.4f}` | `{gbr_e['ablation_signed_centered_pure_sign_d4yr']['metric1_skill_oos']['primary_p_oos']:.4f}` | `{gbr_e['ablation_signed_centered_pure_sign_d4yr']['metric2_beta_thermo']['primary_beta_thermo']:+.4f}` | `{gbr_e['ablation_signed_centered_pure_sign_d4yr']['metric2_beta_thermo']['primary_p_beta']:.4f}` | `{gbr_e['ablation_signed_centered_pure_sign_d4yr']['metric4_c_reg']['c_reg_pos_frac']}` | `{gbr_e['ablation_signed_centered_pure_sign_d4yr']['metric4_c_reg']['zeta_eff_ar2']}` |",
        f"| `GBR_EAD` (`N=295`, antiguo) | Ablación `RILE` crudo (`d8yr`, `h=8`) | `{gbr_e['ablation_signed_old_uncentered_d8yr']['metric1_skill_oos']['primary_skill_oos']:+.4f}` | `{gbr_e['ablation_signed_old_uncentered_d8yr']['metric1_skill_oos']['primary_p_oos']:.4f}` | `{gbr_e['ablation_signed_old_uncentered_d8yr']['metric2_beta_thermo']['primary_beta_thermo']:+.4f}` | `{gbr_e['ablation_signed_old_uncentered_d8yr']['metric2_beta_thermo']['primary_p_beta']:.4f}` | — | — |",
        "",
        "**Desgaste intralegislatura `EAD` (sin saltos electorales, `raw_net_ead_unsmoothed_qtr`):**",
    ])
    for lbl, eobj in (("ESP_EAD", esp_e), ("GBR_EAD", gbr_e)):
        for h_k, wr in eobj["intraleg_wear_no_cliffs"]["by_horizon"].items():
            if wr.get("status") == "OK":
                lines.append(
                    f"- `{lbl}` `h={h_k}` trim. (`{wr['n_pairs']}` pares, `{wr['n_mandates']}` mandatos): tasa = **`{wr['mean_wear_rate_per_yr']:+.2f}` pts/año** (`t_wear={wr['t_wear_cost_of_ruling']:.2f}`, `p_wild={wr['p_wear_cluster_wild']:.4f}`); aceleración `|u_rel|` `θ₂={wr['theta2_ideology_accel']}` (`p={wr['p_theta2_cluster_perm']}`)."
                )

    return "\n".join(lines) + "\n"


def run_pilot(
    *,
    n_mc: int = 200,
    workers: int = 4,
    tau_primary: float = DEFAULT_TAU_PRIMARY_YR,
    out_dir: Optional[Path] = None,
    force_empirical: bool = False,
) -> Dict[str, Any]:
    out_root = (out_dir or (_PROJECT_ROOT / "reports" / "sandbox_physics_b")).resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    oracle_res = run_oracle_calibration_battery(n_mc=int(n_mc), workers=int(workers))
    fw = SandboxFirewall(project_root=_PROJECT_ROOT)
    emp_res = None
    if oracle_res["all_4_nulls_fpr_le_005"] or force_empirical:
        emp_res = run_empirical_sandbox_4p(fw, tau_primary=float(tau_primary))

    payload: Dict[str, Any] = {
        "pilot_version": "physics_b_sandbox_v1.0",
        "epistemic_label": "PILOTO_EXPLORATORIO_SANDBOX_4P",
        "oracle_calibration": oracle_res,
        "sandbox_firewall_audit": fw.audit_summary(),
        "empirical_sandbox_4p": emp_res,
    }

    json_path = out_root / "pilot_physics_b_results.json"
    md_path = out_root / "PILOT_PHYSICS_B_REPORT.md"
    json_path.write_text(dumps_strict_json(payload) + "\n", encoding="utf-8", newline="\n")
    md_path.write_text(build_markdown_report(payload), encoding="utf-8", newline="\n")
    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Piloto exploratorio aislado de Física B (Sandbox 4 países).")
    parser.add_argument("--n-mc", type=int, default=200, help="Réplicas Monte Carlo por oráculo (default: 200)")
    parser.add_argument("--workers", type=int, default=4, help="Workers paralelos máx. 4 (default: 4)")
    parser.add_argument("--tau", type=float, default=DEFAULT_TAU_PRIMARY_YR, help="Semivida primaria E_tau en años (default: 4.0)")
    parser.add_argument("--force-empirical", action="store_true", help="Ejecutar bloque empírico aun si algún nulo excede 0.05 (solo diagnóstico).")
    args = parser.parse_args(argv)

    res = run_pilot(
        n_mc=int(args.n_mc),
        workers=min(int(args.workers), 4),
        tau_primary=float(args.tau),
        force_empirical=bool(args.force_empirical),
    )
    oc = res["oracle_calibration"]
    fw = res["sandbox_firewall_audit"]
    print(f"ORACLE GATE (4/4 nulls <= 0.05): {'PASS' if oc['all_4_nulls_fpr_le_005'] else 'FAIL'} | max_null_fpr={oc['max_null_fpr_observed']} | elapsed={oc['elapsed_sec']}s")
    for oid, r in oc["oracles"].items():
        print(f"  {oid:20s} ({'NULL' if r['is_null'] else 'POS '}): skill={r['rate_skill_oos']:.3f} beta={r['rate_beta_thermo']:.3f} p3a={r['rate_psi_3a_vote_loss']} p3b={r['rate_psi_3b_hazard']} | med_skill={r['median_skill_oos']:+.3f} med_beta={r['median_beta_thermo']:+.3f} | {'PASS' if r['gate_passed'] else 'FAIL'}")
    print(f"SANDBOX FIREWALL: intact={fw['firewall_intact']} | non_sandbox_opened={fw['non_sandbox_files_opened_count']} | countries={fw['countries_touched']}")
    return 0 if oc["all_4_nulls_fpr_le_005"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
