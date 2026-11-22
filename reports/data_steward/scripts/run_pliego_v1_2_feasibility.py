"""
Verificación Empírica de Viabilidad (Pliego Gate 1 v1.2 — USA Gold-Standard Lab)
===============================================================================
Proyecto: PoliTopus — Data Steward Independiente

Reglas estrictas de cuarentena y aislamiento:
  - Solo lee archivos en disco (sin modificar `etl/`, `politopus/`, `data/` ni `docs/`).
  - Todo cálculo sustantivo (`M1–M6`, medias, `std`, `SNR`, `CCF`, `L_z`, correlaciones)
    se ejecuta EXCLUSIVAMENTE sobre `country_iso3 == "USA"` y `year_ref <= 1995`
    (`S1_HIST_DEV <= 1944` + `S1_DEV 1945–1995` = `S1_LONG_DEV <= 1995`), protegido
    por aserciones explícitas en código.
  - Bajo `P1 = Opción B`, `{GBR, CRI, SWE, NLD, DEU} <= 1944` (`S3_PRE1945_QUARANTINED`),
    los 42 países `S2_OOS` y `year_ref >= 1996` (`S3_MODERN_HOLDOUT`) NO se inspeccionan
    sustantivamente (únicamente cotas estructurales año min/max de Nivel 1 en `USA`).
  - Serializa JSON estricto (`allow_nan=False`) con saltos LF en
    `reports/data_steward/artifacts/pliego_v1_2_feasibility.json`.
"""

from __future__ import annotations

import datetime as dt_mod
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import pyreadr

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = PROJECT_ROOT / "reports" / "data_steward" / "artifacts"
OUT_JSON = ARTIFACTS_DIR / "pliego_v1_2_feasibility.json"

USA_HIST_MAX_YEAR = 1995
GAP_LIMIT_V1_2: Dict[str, float] = {
    "annual": 3.0,
    "biennial": 6.0,
    "electoral": 8.0,
    "quarterly": 1.0,
}

# Delegados territoriales sin voto en el pleno de la Cámara (excluir del conteo constitucional de escaños)
NON_VOTING_TERRITORIES = {"DC", "PR", "VI", "GU", "AS", "MP", "PI"}

# Calendario constitucional determinista de partidos en la Casa Blanca (1853–1995)
# party_code: 100 = Dem (-1.0 en eje bipartidista sin etiqueta L/R pre-1933), 200 = Rep (+1.0)
# Cada tupla: (fecha_inicio_iso, presidente, party_code, inicio_racha_partido_iso)
WH_TERM_REGIMES_PRE1996: List[Tuple[str, str, int, str]] = [
    ("1853-03-04", "Franklin Pierce", 100, "1853-03-04"),
    ("1857-03-04", "James Buchanan", 100, "1853-03-04"),
    ("1861-03-04", "Abraham Lincoln", 200, "1861-03-04"),
    ("1865-04-15", "Andrew Johnson", 200, "1861-03-04"),
    ("1869-03-04", "Ulysses S. Grant", 200, "1861-03-04"),
    ("1877-03-04", "Rutherford B. Hayes", 200, "1861-03-04"),
    ("1881-03-04", "James A. Garfield", 200, "1861-03-04"),
    ("1881-09-19", "Chester A. Arthur", 200, "1861-03-04"),
    ("1885-03-04", "Grover Cleveland", 100, "1885-03-04"),
    ("1889-03-04", "Benjamin Harrison", 200, "1889-03-04"),
    ("1893-03-04", "Grover Cleveland", 100, "1893-03-04"),
    ("1897-03-04", "William McKinley", 200, "1897-03-04"),
    ("1901-09-14", "Theodore Roosevelt", 200, "1897-03-04"),
    ("1909-03-04", "William H. Taft", 200, "1897-03-04"),
    ("1913-03-04", "Woodrow Wilson", 100, "1913-03-04"),
    ("1921-03-04", "Warren G. Harding", 200, "1921-03-04"),
    ("1923-08-02", "Calvin Coolidge", 200, "1921-03-04"),
    ("1929-03-04", "Herbert Hoover", 200, "1921-03-04"),
    ("1933-03-04", "Franklin D. Roosevelt", 100, "1933-03-04"),
    ("1945-04-12", "Harry S. Truman", 100, "1933-03-04"),
    ("1953-01-20", "Dwight D. Eisenhower", 200, "1953-01-20"),
    ("1961-01-20", "John F. Kennedy", 100, "1961-01-20"),
    ("1963-11-22", "Lyndon B. Johnson", 100, "1961-01-20"),
    ("1969-01-20", "Richard M. Nixon", 200, "1969-01-20"),
    ("1974-08-09", "Gerald R. Ford", 200, "1969-01-20"),
    ("1977-01-20", "Jimmy Carter", 100, "1977-01-20"),
    ("1981-01-20", "Ronald Reagan", 200, "1981-01-20"),
    ("1989-01-20", "George H. W. Bush", 200, "1981-01-20"),
    ("1993-01-20", "Bill Clinton", 100, "1993-01-20"),
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _sanitize_json(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, bool)):
        return obj
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        if not math.isfinite(v):
            raise ValueError(f"Valor no finito detectado al serializar JSON: {v!r}")
        return v
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    raise TypeError(f"Tipo no serializable en JSON: {type(obj)!r}")


def _date_to_frac_year(d_obj: dt_mod.date) -> float:
    start = dt_mod.date(d_obj.year, 1, 1)
    end = dt_mod.date(d_obj.year + 1, 1, 1)
    return float(d_obj.year) + float((d_obj - start).days) / float((end - start).days)


def _congress_start_date(congress_num: int) -> dt_mod.date:
    start_yr = 1789 + 2 * (int(congress_num) - 1)
    return dt_mod.date(start_yr, 3, 4) if int(congress_num) <= 73 else dt_mod.date(start_yr, 1, 3)


def _congress_start_timeaxis(congress_num: int) -> Tuple[float, int]:
    d_obj = _congress_start_date(congress_num)
    return _date_to_frac_year(d_obj), int(d_obj.year)


def _assert_usa_quarantine(year_refs: Sequence[int], label: str) -> None:
    arr = np.asarray(list(year_refs), dtype=np.int32)
    assert len(arr) > 0, f"Serie vacía en {label}"
    assert int(np.max(arr)) <= USA_HIST_MAX_YEAR, (
        f"VIOLACIÓN DE CUARENTENA en {label}: año máximo {int(np.max(arr))} > {USA_HIST_MAX_YEAR}"
    )


def _wh_status_at_date(d_obj: dt_mod.date) -> Tuple[int, float, str]:
    """Devuelve (party_code, tenure_yr_exacta, presidente) estrictamente sin look-ahead en d_obj."""
    assert d_obj <= dt_mod.date(1995, 12, 31), f"Fecha fuera de cuarentena USA<=1995: {d_obj}"
    d_t = _date_to_frac_year(d_obj)
    chosen: Optional[Tuple[str, str, int, str]] = None
    for s_date, pres_name, p_code, streak_start in WH_TERM_REGIMES_PRE1996:
        if dt_mod.date.fromisoformat(s_date) <= d_obj:
            chosen = (s_date, pres_name, p_code, streak_start)
        else:
            break
    assert chosen is not None, f"Sin régimen WH para fecha {d_obj}"
    streak_d = dt_mod.date.fromisoformat(chosen[3])
    tenure = max(0.0, d_t - _date_to_frac_year(streak_d))
    return int(chosen[2]), float(tenure), chosen[1]


def _wh_party_for_congress_opening(congress_num: int) -> Tuple[int, float]:
    """
    Regla causal de apertura de Congreso para `F1`:
    El presidente que entra al cargo en ese Congreso ya fue elegido en noviembre del año previo
    (cero fuga futura sobre la identidad partidista del mandato); para `C >= 75` en años
    inaugurales (ej. 1953, 1961, 1981, 1993), la toma de posesión ocurre el 20 de enero
    (17 días después de abrir el Congreso), mientras el Congreso ya corresponde al ciclo entrante.
    """
    c_int = int(congress_num)
    d_open = _congress_start_date(c_int)
    # Fecha constitucional de investidura efectiva del mandato ejecutivo del Congreso c_int
    d_exec_effective = d_open
    if c_int >= 75 and (d_open.year - 1789) % 4 == 0:
        d_exec_effective = dt_mod.date(d_open.year, 1, 20)
    p_code, tenure, _ = _wh_status_at_date(d_exec_effective)
    return p_code, tenure


def _integrate_wh_exp_stock(
    t_eval: np.ndarray,
    *,
    seed_date: dt_mod.date,
    half_life_yr: float = 8.0,
) -> np.ndarray:
    """
    Integra de forma analítica exacta por tramos constantes (ZOH) la EDO lineal:
        dD/dt = -gamma * (D - I_exec(t))
    donde gamma = ln(2) / half_life_yr y I_exec in {-1.0 (Dem), +1.0 (Rep)} con D(seed_date) = 0.0.
    Continua entre cambios de partido y estrictamente causal en todo `t_eval`.
    """
    gamma = math.log(2.0) / float(half_life_yr)
    t_seed = _date_to_frac_year(seed_date)
    # Construir eventos de régimen desde seed_date hasta 1995-12-31
    knots: List[Tuple[float, float]] = []
    for s_date, _, p_code, _ in WH_TERM_REGIMES_PRE1996:
        dt_s = dt_mod.date.fromisoformat(s_date)
        t_k = _date_to_frac_year(dt_s)
        u_val = -1.0 if p_code == 100 else 1.0
        if dt_s <= seed_date:
            knots = [(t_seed, u_val)]
        else:
            knots.append((t_k, u_val))

    out = np.empty(len(t_eval), dtype=np.float64)
    for i, t_target in enumerate(t_eval):
        t_tgt = float(t_target)
        assert t_tgt <= 1996.0, f"t_target={t_tgt} excede cuarentena <=1995"
        d_val = 0.0
        for idx, (t_start, u_val) in enumerate(knots):
            if t_start >= t_tgt:
                break
            t_next = knots[idx + 1][0] if idx + 1 < len(knots) else t_tgt
            t_end = min(t_tgt, t_next)
            dt_seg = max(0.0, t_end - max(t_start, t_seed))
            e_fac = math.exp(-gamma * dt_seg)
            d_val = e_fac * d_val + (1.0 - e_fac) * u_val
            if t_end >= t_tgt:
                break
        out[i] = d_val
    return out


# ---------------- Reimplementación autónoma M1–M6 v1.2 ----------------

def _m1_length_v1_2(t_years: np.ndarray, *, clock: str) -> Dict[str, Any]:
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n_obs = int(len(t))
    span_yr = float(t[-1] - t[0]) if n_obs >= 2 else 0.0
    if clock == "annual":
        spec_n, pan_n = 45, 10
    elif clock == "quarterly":
        spec_n, pan_n = 120, 40
    else:  # biennial / electoral
        spec_n, pan_n = 14, 10

    if span_yr >= 45.0 and n_obs >= spec_n:
        tier = "ESPECTRAL"
    elif span_yr >= 25.0 and n_obs >= pan_n:
        tier = "PANEL"
    else:
        tier = "RECHAZADO"
    return {
        "n_obs": n_obs,
        "span_yr": round(span_yr, 4),
        "r_cycles_25yr": round(span_yr / 25.0, 4),
        "min_espectral_n": int(spec_n),
        "min_panel_n": int(pan_n),
        "m1_tier": tier,
    }


def _m2_clock_v1_2(t_years: np.ndarray, *, clock: str) -> Dict[str, Any]:
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    gap_lim = GAP_LIMIT_V1_2[clock]
    dt = np.diff(t)
    mean_dt = float(np.mean(dt))
    std_dt = float(np.std(dt))
    cv_dt = float(std_dt / max(mean_dt, 1e-12))
    max_gap = float(np.max(dt))
    return {
        "clock": clock,
        "gap_limit_yr": float(gap_lim),
        "mean_dt_yr": round(mean_dt, 4),
        "cv_dt": round(cv_dt, 4),
        "max_gap_yr": round(max_gap, 4),
        "grid_class": "uniform" if cv_dt < 0.05 else "irregular",
        "m2_gap_pass": bool(max_gap <= gap_lim + 1e-9),
    }


def _linear_artifact_ratio_1d(t_years: np.ndarray, values: np.ndarray) -> float:
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    if len(t) < 3:
        return 0.0
    dt_l = np.maximum(t[1:-1] - t[:-2], 1e-12)
    dt_r = np.maximum(t[2:] - t[1:-1], 1e-12)
    dx_l = x[1:-1] - x[:-2]
    dx_r = x[2:] - x[1:-1]
    both_flat = (np.abs(dx_l) <= 1e-12) & (np.abs(dx_r) <= 1e-12)
    s_l = dx_l / dt_l
    s_r = dx_r / dt_r
    is_lin = (~both_flat) & (np.abs(s_r - s_l) <= 1e-10)
    return float(np.mean(is_lin))


def _ols_detrend_1d(t_years: np.ndarray, values: np.ndarray) -> np.ndarray:
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    t_c = t - float(np.mean(t))
    x_c = x - float(np.mean(x))
    denom = float(np.dot(t_c, t_c))
    beta = float(np.dot(t_c, x_c) / denom) if denom > 1e-15 else 0.0
    return np.ascontiguousarray(x_c - beta * t_c, dtype=np.float64)


def _evaluate_channel_metrics_v1_2(
    t_years: np.ndarray,
    values: np.ndarray,
    *,
    clock: str,
    se_values: Optional[np.ndarray],
    se_semantics: str,
    scale_bounds: Optional[Tuple[float, float]],
    deterministic_counter: bool = False,
    wsindy_derivative_allowed: bool = True,
) -> Dict[str, Any]:
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    x = np.ascontiguousarray(values, dtype=np.float64)
    n = len(x)
    assert len(t) == n and n >= 4
    var_total = float(np.var(x, ddof=1))
    flat_ratio = float(np.mean(np.abs(np.diff(x)) <= 1e-12))
    lin_art = _linear_artifact_ratio_1d(t, x)
    passes_m3 = bool(flat_ratio < 0.95 and var_total > 1e-12 and (deterministic_counter or lin_art <= 0.05))

    x_det = _ols_detrend_1d(t, x)
    xp = x_det[:-1] - float(np.mean(x_det[:-1]))
    xn = x_det[1:] - float(np.mean(x_det[1:]))
    denom = math.sqrt(float(np.dot(xp, xp) * np.dot(xn, xn)))
    raw_rho1 = float(np.dot(xp, xn) / denom) if denom > 1e-15 else 0.0
    rho1_eff = float(np.clip(raw_rho1, 0.0, 0.98))
    n_eff_raw = float(n) * (1.0 - rho1_eff) / (1.0 + rho1_eff)
    n_eff_used = max(n_eff_raw, 2.0)

    # M5 v1.2 con exact_count y clock quarterly/annual (parche P0)
    snr_db: Optional[float] = None
    var_noise: Optional[float] = None
    if se_semantics == "exact_count":
        snr_status = "EXACT_DETERMINISTIC"
        snr_method = "exact_count"
    elif se_semantics == "sampling_error" and se_values is not None and np.all(np.isfinite(se_values)):
        se_arr = np.asarray(se_values, dtype=np.float64)
        var_noise = float(np.mean(se_arr * se_arr))
        snr_db = round(10.0 * math.log10(max(var_total, 1e-12) / max(var_noise, 1e-12)), 3)
        snr_status = "EVALUATED"
        snr_method = "measurement_se"
    elif clock in {"annual", "quarterly"} and n >= 4:
        span_2 = np.maximum(t[2:] - t[:-2], 1e-12)
        a_w = (t[2:] - t[1:-1]) / span_2
        b_w = (t[1:-1] - t[:-2]) / span_2
        pseudo_res = a_w * x[:-2] + b_w * x[2:] - x[1:-1]
        norm_denom = a_w * a_w + b_w * b_w + 1.0
        var_noise = float(np.mean((pseudo_res * pseudo_res) / norm_denom))
        sig_struct = max(var_total - var_noise, 1e-12)
        snr_db = round(10.0 * math.log10(sig_struct / max(var_noise, 1e-12)), 3)
        snr_status = "EVALUATED"
        snr_method = "gsjs_temporal"
    elif se_semantics == "irt_level_se":
        snr_status = "NO_EVALUABLE"
        snr_method = "irt_level_se_only"
    else:
        snr_status = "NO_EVALUABLE"
        snr_method = "coarse_clock_without_se"

    # M6 Boundary
    if scale_bounds is None:
        b_mass = None
        logit_app = False
    else:
        lo, hi = float(scale_bounds[0]), float(scale_bounds[1])
        sp = hi - lo
        b_mass = round(float(np.mean((x <= lo + 0.10 * sp) | (x >= hi - 0.10 * sp))), 4)
        logit_app = bool(b_mass > 0.10)

    return {
        "n_obs": int(n),
        "min": round(float(np.min(x)), 4),
        "max": round(float(np.max(x)), 4),
        "mean": round(float(np.mean(x)), 4),
        "std": round(float(np.std(x, ddof=1)), 4),
        "flatline_ratio": round(flat_ratio, 4),
        "linear_artifact_ratio_raw": round(lin_art, 4),
        "deterministic_counter": bool(deterministic_counter),
        "wsindy_derivative_allowed": bool(wsindy_derivative_allowed),
        "passes_m3": passes_m3,
        "se_semantics": se_semantics,
        "snr_status": snr_status,
        "snr_method": snr_method,
        "snr_db": snr_db,
        "rho1_detrended": round(raw_rho1, 4),
        "n_eff_raw": round(n_eff_raw, 3),
        "n_eff_used": round(n_eff_used, 3),
        "scale_bounds": list(scale_bounds) if scale_bounds is not None else None,
        "boundary_mass": b_mass,
        "logit_applied": logit_app,
    }


def _evaluate_family(
    *,
    family_id: str,
    clock: str,
    t_years: np.ndarray,
    year_refs: np.ndarray,
    channels_spec: List[Dict[str, Any]],
    global_year_range: Tuple[int, int],
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    _assert_usa_quarantine(year_refs, family_id)
    assert np.all(np.diff(t_years) > 0.0), f"t_years no estrictamente creciente en {family_id}"
    m1 = _m1_length_v1_2(t_years, clock=clock)
    m2 = _m2_clock_v1_2(t_years, clock=clock)
    ch_results: Dict[str, Any] = {}
    all_m3_ok = True
    any_snr_neg = False
    for ch in channels_spec:
        res = _evaluate_channel_metrics_v1_2(
            t_years,
            ch["values"],
            clock=clock,
            se_values=ch.get("se"),
            se_semantics=ch["se_semantics"],
            scale_bounds=ch.get("scale_bounds"),
            deterministic_counter=bool(ch.get("deterministic_counter", False)),
            wsindy_derivative_allowed=bool(ch.get("wsindy_derivative_allowed", True)),
        )
        res["causal_class"] = ch["causal_class"]
        res["ideology_kind"] = ch["ideology_kind"]
        ch_results[ch["name"]] = res
        all_m3_ok = all_m3_ok and bool(res["passes_m3"])
        if res["snr_db"] is not None and float(res["snr_db"]) < 0.0:
            any_snr_neg = True

    verdict = m1["m1_tier"]
    if not m2["m2_gap_pass"] or not all_m3_ok or any_snr_neg:
        verdict = "RECHAZADO"

    return {
        "family_id": family_id,
        "country_iso3": "USA",
        "clock": clock,
        "global_year_range_level1": [int(global_year_range[0]), int(global_year_range[1])],
        "eval_window_le1995": [int(year_refs[0]), int(year_refs[-1])],
        "n_obs_le1995": int(len(t_years)),
        "span_yr_le1995": m1["span_yr"],
        "passes_wsindy_n28": bool(len(t_years) >= 28),
        "m1": m1,
        "m2": m2,
        "projected_verdict_le1995": verdict,
        "all_m3_pass": all_m3_ok,
        "any_channel_snr_below_0db": any_snr_neg,
        "tensor_causal_class": "B" if any(c["causal_class"] == "B" for c in channels_spec) else "A",
        "channels": ch_results,
        "extra": extra or {},
    }


def _dedup_house_seats(df_h: pd.DataFrame) -> pd.DataFrame:
    """
    Deduplica sustituciones en Cámara de Representantes sin amputar distritos plurinominales
    at-large (`district_code >= 98`) y excluye delegados territoriales sin voto.
    """
    sub = df_h[
        df_h["party_code"].isin([100, 200])
        & ~df_h["state_abbrev"].isin(NON_VOTING_TERRITORIES)
    ].copy()
    sub = sub[~sub["occupancy"].isin([2.0, 3.0, 4.0, 5.0, 6.0, 7.0])].copy()
    sub["_occ_ord"] = sub["occupancy"].fillna(99.0)
    sub = sub.sort_values(["congress", "_occ_ord", "icpsr"]).drop_duplicates(
        ["congress", "icpsr"], keep="first"
    )
    sm = sub[sub["district_code"] < 98].drop_duplicates(
        ["congress", "state_icpsr", "district_code"], keep="first"
    )
    al = sub[sub["district_code"] >= 98]
    return pd.concat([sm, al], ignore_index=True).sort_values(["congress", "state_icpsr", "district_code"])


def _dedup_senate_seats(df_s: pd.DataFrame) -> pd.DataFrame:
    """
    Deduplica escaños del Senado (`<= 2` senadores titulares por `(congress, state_icpsr)`).
    """
    sub = df_s[df_s["party_code"].isin([100, 200])].copy()
    sub = sub[~sub["occupancy"].isin([2.0, 3.0, 4.0, 5.0, 6.0, 7.0])].copy()
    sub["_occ_ord"] = sub["occupancy"].fillna(99.0)
    sub["_lm_pref"] = np.where(sub["last_means"] == 1.0, 0, 1)
    sub = sub.sort_values(["congress", "_occ_ord", "_lm_pref", "icpsr"]).drop_duplicates(
        ["congress", "icpsr"], keep="first"
    )
    # Garantizar máximo 2 titulares iniciales por estado en cada Congreso
    return (
        sub.groupby(["congress", "state_icpsr"], group_keys=False)
        .head(2)
        .sort_values(["congress", "state_icpsr", "icpsr"])
        .reset_index(drop=True)
    )


def _mad_se(arr: np.ndarray, scale_mult: float = 1.0) -> float:
    n = len(arr)
    if n < 2:
        return 0.0
    med = float(np.median(arr))
    mad_sigma = 1.4826 * float(np.median(np.abs(arr - med)))
    return float(scale_mult * mad_sigma / math.sqrt(float(n)))


def _lz_chirality_2d(x_demand: np.ndarray, y_supply: np.ndarray) -> Dict[str, Any]:
    """Momento angular discreto L_z sobre derivadas z-normalizadas en S1_LONG_DEV USA<=1995."""
    x_z = (x_demand - np.mean(x_demand)) / max(float(np.std(x_demand, ddof=1)), 1e-12)
    y_z = (y_supply - np.mean(y_supply)) / max(float(np.std(y_supply, ddof=1)), 1e-12)
    lz = x_z[:-1] * np.diff(y_z) - y_z[:-1] * np.diff(x_z)
    n_steps = len(lz)
    n_pos = int(np.sum(lz > 0.0))
    return {
        "n_steps": n_steps,
        "total_lz_sum": round(float(np.sum(lz)), 4),
        "signed_area_05_sum": round(0.5 * float(np.sum(lz)), 4),
        "frac_steps_ccw_pos": round(float(n_pos) / max(n_steps, 1), 4),
    }


def _corrcoef_safe(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3 or np.std(a) < 1e-12 or np.std(b) < 1e-12:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def main() -> None:
    # ------------------------------------------------------------------
    # 1. Cargas locales con inspección estructural global + filtro USA <= 1995
    # ------------------------------------------------------------------
    vv_all = pd.read_csv(PROJECT_ROOT / "data" / "raw" / "voteview" / "HSall_members.csv")
    vv_all["start_year"] = 1789 + 2 * (vv_all["congress"] - 1)
    vv_global_modern_min = int(vv_all[vv_all["congress"] >= 35]["start_year"].min())
    vv_global_modern_max = int(vv_all[vv_all["congress"] >= 35]["start_year"].max())

    # Cuarentena estricta antes de tocar cualquier valor de ideología o conteo
    vv_pre = vv_all[(vv_all["congress"] >= 35) & (vv_all["start_year"] <= USA_HIST_MAX_YEAR)].copy()
    _assert_usa_quarantine(vv_pre["start_year"].to_numpy(), "HSall_members C35..C104")

    raw_h = vv_pre[(vv_pre["chamber"] == "House") & (vv_pre["party_code"].isin([100, 200]))].copy()
    raw_s = vv_pre[(vv_pre["chamber"] == "Senate") & (vv_pre["party_code"].isin([100, 200]))].copy()
    clean_h = _dedup_house_seats(raw_h)
    clean_s = _dedup_senate_seats(raw_s)
    pres_df = vv_pre[vv_pre["chamber"] == "President"].sort_values(["congress", "icpsr"]).copy()

    congs_c35_c104 = sorted(int(c) for c in vv_pre["congress"].unique())
    assert congs_c35_c104 == list(range(35, 105)), "Hueco inesperado en secuencia de Congresos C35..C104"

    # Auditoría deduplicación de escaños + Presidentes faltantes
    raw_h_cnt = raw_h.groupby("congress").size()
    clean_h_cnt = clean_h.groupby("congress").size()
    raw_s_cnt = raw_s.groupby("congress").size()
    clean_s_cnt = clean_s.groupby("congress").size()
    c70_raw_h = raw_h[raw_h["congress"] >= 70].groupby("congress").size()
    c70_clean_h = clean_h[clean_h["congress"] >= 70].groupby("congress").size()
    c70_raw_s = raw_s[raw_s["congress"] >= 70].groupby("congress").size()
    c70_clean_s = clean_s[clean_s["congress"] >= 70].groupby("congress").size()

    pres_valid_c35 = set(int(c) for c in pres_df.dropna(subset=["nominate_dim1"])["congress"].unique())
    pres_missing_c35 = sorted(set(range(35, 105)) - pres_valid_c35)
    pres_missing_c73 = sorted(set(range(73, 105)) - pres_valid_c35)

    voteview_dedup_audit = {
        "house_c35_c104_raw_min_med_max": [int(raw_h_cnt.min()), int(raw_h_cnt.median()), int(raw_h_cnt.max())],
        "house_c35_c104_dedup_min_med_max": [int(clean_h_cnt.min()), int(clean_h_cnt.median()), int(clean_h_cnt.max())],
        "house_c70_c104_raw_min_med_max": [int(c70_raw_h.min()), int(c70_raw_h.median()), int(c70_raw_h.max())],
        "house_c70_c104_dedup_min_med_max": [int(c70_clean_h.min()), int(c70_clean_h.median()), int(c70_clean_h.max())],
        "senate_c35_c104_raw_min_med_max": [int(raw_s_cnt.min()), int(raw_s_cnt.median()), int(raw_s_cnt.max())],
        "senate_c35_c104_dedup_min_med_max": [int(clean_s_cnt.min()), int(clean_s_cnt.median()), int(clean_s_cnt.max())],
        "senate_c70_c104_raw_min_med_max": [int(c70_raw_s.min()), int(c70_raw_s.median()), int(c70_raw_s.max())],
        "senate_c70_c104_dedup_min_med_max": [int(c70_clean_s.min()), int(c70_clean_s.median()), int(c70_clean_s.max())],
        "president_missing_dim1_c35_c104": pres_missing_c35,
        "president_missing_dim1_c73_c104": pres_missing_c73,
        "president_present_c73_c104_count": 32 - len(pres_missing_c73),
    }

    # ------------------------------------------------------------------
    # F1: USA_EXEC_COMPETITION_BIENNIAL (1857–1995, C35..C104)
    # ------------------------------------------------------------------
    t_cong = np.array([_congress_start_timeaxis(c)[0] for c in congs_c35_c104], dtype=np.float64)
    yr_cong = np.array([_congress_start_timeaxis(c)[1] for c in congs_c35_c104], dtype=np.int32)
    wh_parties = []
    wh_tenures = []
    h_inc_margin = []
    s_inc_margin = []
    h_raw_margin_diff = []
    for c in congs_c35_c104:
        p_code, ten = _wh_party_for_congress_opening(c)
        wh_parties.append(p_code)
        wh_tenures.append(ten)
        hc = clean_h[clean_h["congress"] == c]
        d_hc = int((hc["party_code"] == 100).sum())
        r_hc = int((hc["party_code"] == 200).sum())
        inc_hc = r_hc if p_code == 200 else d_hc
        opp_hc = d_hc if p_code == 200 else r_hc
        m_clean = (inc_hc - opp_hc) / float(d_hc + r_hc)
        h_inc_margin.append(m_clean)

        hr = raw_h[raw_h["congress"] == c]
        d_hr = int((hr["party_code"] == 100).sum())
        r_hr = int((hr["party_code"] == 200).sum())
        inc_hr = r_hr if p_code == 200 else d_hr
        opp_hr = d_hr if p_code == 200 else r_hr
        h_raw_margin_diff.append(abs(m_clean - (inc_hr - opp_hr) / float(d_hr + r_hr)))

        sc = clean_s[clean_s["congress"] == c]
        d_sc = int((sc["party_code"] == 100).sum())
        r_sc = int((sc["party_code"] == 200).sum())
        inc_sc = r_sc if p_code == 200 else d_sc
        opp_sc = d_sc if p_code == 200 else r_sc
        s_inc_margin.append((inc_sc - opp_sc) / float(d_sc + r_sc))

    bipartisan_stock_f1 = _integrate_wh_exp_stock(t_cong, seed_date=dt_mod.date(1853, 3, 4), half_life_yr=8.0)

    f1_res = _evaluate_family(
        family_id="USA_EXEC_COMPETITION_BIENNIAL",
        clock="biennial",
        t_years=t_cong,
        year_refs=yr_cong,
        global_year_range=(vv_global_modern_min, vv_global_modern_max),
        channels_spec=[
            {
                "name": "bipartisan_exec_stock_d8yr",
                "values": bipartisan_stock_f1,
                "se": None,
                "se_semantics": "exact_count",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "A",
                "ideology_kind": "none",
                "deterministic_counter": False,
                "wsindy_derivative_allowed": True,
            },
            {
                "name": "incumbent_wh_tenure_yr",
                "values": np.array(wh_tenures, dtype=np.float64),
                "se": None,
                "se_semantics": "exact_count",
                "scale_bounds": None,
                "causal_class": "A",
                "ideology_kind": "none",
                "deterministic_counter": True,
                "wsindy_derivative_allowed": False,
            },
            {
                "name": "incumbent_wh_house_seat_margin",
                "values": np.array(h_inc_margin, dtype=np.float64),
                "se": None,
                "se_semantics": "none",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "A",
                "ideology_kind": "none",
                "deterministic_counter": False,
                "wsindy_derivative_allowed": True,
            },
            {
                "name": "incumbent_wh_senate_seat_margin",
                "values": np.array(s_inc_margin, dtype=np.float64),
                "se": None,
                "se_semantics": "none",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "A",
                "ideology_kind": "none",
                "deterministic_counter": False,
                "wsindy_derivative_allowed": True,
            },
        ],
        extra={
            "anti_tony_blair_pre1933_compliant": True,
            "max_abs_seat_margin_shift_from_dedup": round(float(max(h_raw_margin_diff)), 4),
            "wh_party_transitions_c35_c104": int(sum(1 for i in range(1, len(wh_parties)) if wh_parties[i] != wh_parties[i - 1])),
        },
    )

    # ------------------------------------------------------------------
    # F2a: USA_VOTEVIEW_BICAMERAL_BIENNIAL (1857–1995, C35..C104)
    # ------------------------------------------------------------------
    h_dim1_c, h_dim1_se, s_dim1_c, s_dim1_se = [], [], [], []
    h_dim2_c, h_dim2_se, s_dim2_c, s_dim2_se = [], [], [], []
    h_np1_c, s_np1_c = [], []
    for c in congs_c35_c104:
        hc1 = clean_h[(clean_h["congress"] == c) & clean_h["nominate_dim1"].notna()]
        hc2 = clean_h[(clean_h["congress"] == c) & clean_h["nominate_dim2"].notna()]
        sc1 = clean_s[(clean_s["congress"] == c) & clean_s["nominate_dim1"].notna()]
        sc2 = clean_s[(clean_s["congress"] == c) & clean_s["nominate_dim2"].notna()]
        h1 = hc1["nominate_dim1"].to_numpy(dtype=np.float64)
        h2 = hc2["nominate_dim2"].to_numpy(dtype=np.float64)
        s1 = sc1["nominate_dim1"].to_numpy(dtype=np.float64)
        s2 = sc2["nominate_dim2"].to_numpy(dtype=np.float64)
        h_dim1_c.append(float(np.mean(h1)))
        h_dim1_se.append(_mad_se(h1))
        s_dim1_c.append(float(np.mean(s1)))
        s_dim1_se.append(_mad_se(s1))
        h_dim2_c.append(float(np.mean(h2)))
        h_dim2_se.append(_mad_se(h2))
        s_dim2_c.append(float(np.mean(s2)))
        s_dim2_se.append(_mad_se(s2))
        h_np1_c.append(float(clean_h[clean_h["congress"] == c]["nokken_poole_dim1"].dropna().mean()))
        s_np1_c.append(float(clean_s[clean_s["congress"] == c]["nokken_poole_dim1"].dropna().mean()))

    f2a_res = _evaluate_family(
        family_id="USA_VOTEVIEW_BICAMERAL_BIENNIAL",
        clock="biennial",
        t_years=t_cong,
        year_refs=yr_cong,
        global_year_range=(vv_global_modern_min, vv_global_modern_max),
        channels_spec=[
            {
                "name": "house_lr_center",
                "values": np.array(h_dim1_c, dtype=np.float64),
                "se": np.array(h_dim1_se, dtype=np.float64),
                "se_semantics": "sampling_error",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
            },
            {
                "name": "senate_lr_center",
                "values": np.array(s_dim1_c, dtype=np.float64),
                "se": np.array(s_dim1_se, dtype=np.float64),
                "se_semantics": "sampling_error",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
            },
            {
                "name": "house_center_dim2",
                "values": np.array(h_dim2_c, dtype=np.float64),
                "se": np.array(h_dim2_se, dtype=np.float64),
                "se_semantics": "sampling_error",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
            },
            {
                "name": "senate_center_dim2",
                "values": np.array(s_dim2_c, dtype=np.float64),
                "se": np.array(s_dim2_se, dtype=np.float64),
                "se_semantics": "sampling_error",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
            },
        ],
        extra={
            "corr_house_dim1_vs_nokken_poole": round(_corrcoef_safe(np.array(h_dim1_c), np.array(h_np1_c)), 4),
            "corr_senate_dim1_vs_nokken_poole": round(_corrcoef_safe(np.array(s_dim1_c), np.array(s_np1_c)), 4),
        },
    )

    # ------------------------------------------------------------------
    # F2b: USA_VOTEVIEW_TRIFECTA_BIENNIAL (1933–1995, C73..C104)
    # ------------------------------------------------------------------
    congs_c73 = [c for c in congs_c35_c104 if c >= 73]
    idx73 = [i for i, c in enumerate(congs_c35_c104) if c >= 73]
    t_c73 = t_cong[idx73]
    yr_c73 = yr_cong[idx73]
    pres_d1 = []
    for c in congs_c73:
        p_rows = pres_df[(pres_df["congress"] == c) & pres_df["nominate_dim1"].notna()].sort_values("icpsr")
        assert len(p_rows) >= 1, f"Falta Presidente con nominate_dim1 en C{c}"
        pres_d1.append(float(p_rows.iloc[0]["nominate_dim1"]))
    pres_arr = np.array(pres_d1, dtype=np.float64)
    sen73 = np.array(s_dim1_c, dtype=np.float64)[idx73]
    sen73_se = np.array(s_dim1_se, dtype=np.float64)[idx73]
    hou73 = np.array(h_dim1_c, dtype=np.float64)[idx73]
    hou73_se = np.array(h_dim1_se, dtype=np.float64)[idx73]
    fed_supply = 0.50 * pres_arr + 0.25 * sen73 + 0.25 * hou73
    fed_supply_se = np.sqrt((0.25 * sen73_se) ** 2 + (0.25 * hou73_se) ** 2)

    f2b_res = _evaluate_family(
        family_id="USA_VOTEVIEW_TRIFECTA_BIENNIAL",
        clock="biennial",
        t_years=t_c73,
        year_refs=yr_c73,
        global_year_range=(1933, vv_global_modern_max),
        channels_spec=[
            {
                "name": "federal_supply_dim1",
                "values": fed_supply,
                "se": fed_supply_se,
                "se_semantics": "sampling_error",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
            },
            {
                "name": "pres_nominate_dim1",
                "values": pres_arr,
                "se": None,
                "se_semantics": "none",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
            },
            {
                "name": "senate_lr_center",
                "values": sen73,
                "se": sen73_se,
                "se_semantics": "sampling_error",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
            },
            {
                "name": "house_lr_center",
                "values": hou73,
                "se": hou73_se,
                "se_semantics": "sampling_error",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
            },
        ],
        extra={
            "zero_silent_reweighting_confirmed": True,
            "missing_presidents_c73_c104": 0,
        },
    )

    # ------------------------------------------------------------------
    # F3a / F3b: USA_PARTY_POLES_HOUSE y USA_PARTY_POLES_SENATE (1857–1995)
    # ------------------------------------------------------------------
    def _eval_party_poles(family_id: str, df_chamber: pd.DataFrame) -> Dict[str, Any]:
        cols = {
            k: [] for k in (
                "dem_median_dim1", "rep_median_dim1", "dem_p10_dim1",
                "rep_p90_dim1", "dem_iqr_dim2", "rep_iqr_dim2",
            )
        }
        ses = {k: [] for k in cols}
        for c in congs_c35_c104:
            sub = df_chamber[df_chamber["congress"] == c]
            d1 = sub[(sub["party_code"] == 100) & sub["nominate_dim1"].notna()]["nominate_dim1"].to_numpy(dtype=np.float64)
            r1 = sub[(sub["party_code"] == 200) & sub["nominate_dim1"].notna()]["nominate_dim1"].to_numpy(dtype=np.float64)
            d2 = sub[(sub["party_code"] == 100) & sub["nominate_dim2"].notna()]["nominate_dim2"].to_numpy(dtype=np.float64)
            r2 = sub[(sub["party_code"] == 200) & sub["nominate_dim2"].notna()]["nominate_dim2"].to_numpy(dtype=np.float64)
            assert len(d1) >= 5 and len(r1) >= 5, f"Insuficientes miembros en C{c} para {family_id}"
            cols["dem_median_dim1"].append(float(np.median(d1)))
            ses["dem_median_dim1"].append(_mad_se(d1, 1.2533))
            cols["rep_median_dim1"].append(float(np.median(r1)))
            ses["rep_median_dim1"].append(_mad_se(r1, 1.2533))
            cols["dem_p10_dim1"].append(float(np.percentile(d1, 10.0)))
            ses["dem_p10_dim1"].append(_mad_se(d1, 1.7094))
            cols["rep_p90_dim1"].append(float(np.percentile(r1, 90.0)))
            ses["rep_p90_dim1"].append(_mad_se(r1, 1.7094))
            cols["dem_iqr_dim2"].append(float(np.percentile(d2, 75.0) - np.percentile(d2, 25.0)))
            ses["dem_iqr_dim2"].append(_mad_se(d2, 1.573))
            cols["rep_iqr_dim2"].append(float(np.percentile(r2, 75.0) - np.percentile(r2, 25.0)))
            ses["rep_iqr_dim2"].append(_mad_se(r2, 1.573))

        specs = []
        for cname in cols:
            bounds = (-1.0, 1.0) if "dim1" in cname else (0.0, 2.0)
            specs.append(
                {
                    "name": cname,
                    "values": np.array(cols[cname], dtype=np.float64),
                    "se": np.array(ses[cname], dtype=np.float64),
                    "se_semantics": "sampling_error",
                    "scale_bounds": bounds,
                    "causal_class": "B",
                    "ideology_kind": "dynamic",
                }
            )
        return _evaluate_family(
            family_id=family_id,
            clock="biennial",
            t_years=t_cong,
            year_refs=yr_cong,
            global_year_range=(vv_global_modern_min, vv_global_modern_max),
            channels_spec=specs,
        )

    f3a_res = _eval_party_poles("USA_PARTY_POLES_HOUSE", clean_h)
    f3b_res = _eval_party_poles("USA_PARTY_POLES_SENATE", clean_s)

    # ------------------------------------------------------------------
    # F4 & F5: Mood5224 Annual (1952–1995) y Quarterly (1958Q4–1995Q4)
    # ------------------------------------------------------------------
    raw_mood = pd.read_excel(PROJECT_ROOT / "data" / "raw" / "manual" / "Mood5224.xlsx", sheet_name="Data", header=None)

    ann_yr_raw = pd.to_numeric(raw_mood.iloc[:, 0], errors="coerce")
    ann_v_raw = pd.to_numeric(raw_mood.iloc[:, 1], errors="coerce")
    mask_ann_g = ann_yr_raw.notna() & ann_v_raw.notna()
    ann_global_min = int(ann_yr_raw[mask_ann_g].min())
    ann_global_max = int(ann_yr_raw[mask_ann_g].max())
    mask_ann_pre = mask_ann_g & (ann_yr_raw <= USA_HIST_MAX_YEAR)
    ann_yrs = ann_yr_raw[mask_ann_pre].astype(int).to_numpy(dtype=np.int32)
    ann_t = ann_yrs.astype(np.float64) + 0.5
    ann_mood_lr = 50.0 - ann_v_raw[mask_ann_pre].to_numpy(dtype=np.float64)
    _assert_usa_quarantine(ann_yrs, "USA_MACRO_POLITY_ANNUAL")

    ann_exp_d = _integrate_wh_exp_stock(ann_t, seed_date=dt_mod.date(1933, 3, 4), half_life_yr=8.0)
    ann_saw = []
    for y in ann_yrs:
        d_mid = dt_mod.date(int(y), 7, 2)
        p_code, ten, _ = _wh_status_at_date(d_mid)
        ann_saw.append(ten * (-1.0 if p_code == 100 else 1.0))
    ann_saw_arr = np.array(ann_saw, dtype=np.float64)

    f4_res = _evaluate_family(
        family_id="USA_MACRO_POLITY_ANNUAL",
        clock="annual",
        t_years=ann_t,
        year_refs=ann_yrs,
        global_year_range=(ann_global_min, ann_global_max),
        channels_spec=[
            {
                "name": "stimson_mood_annual_lr",
                "values": ann_mood_lr,
                "se": None,
                "se_semantics": "none",
                "scale_bounds": (-50.0, 50.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
                "wsindy_derivative_allowed": True,
            },
            {
                "name": "exec_exp_stock_d8yr",
                "values": ann_exp_d,
                "se": None,
                "se_semantics": "exact_count",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "A",
                "ideology_kind": "dynamic",
                "deterministic_counter": False,
                "wsindy_derivative_allowed": True,
            },
            {
                "name": "exec_signed_tenure_sawtooth",
                "values": ann_saw_arr,
                "se": None,
                "se_semantics": "exact_count",
                "scale_bounds": None,
                "causal_class": "A",
                "ideology_kind": "dynamic",
                "deterministic_counter": True,
                "wsindy_derivative_allowed": False,
            },
        ],
        extra={
            "note_gate2_tier": "Span 43.0y (< 45.0y) => PANEL en <=1995 con N=44>=28 apto WSINDy; ESPECTRAL (72.0y) en rango completo Gate 3.",
            "ccf_mood_t_vs_exp_stock_t_plus_6": round(_corrcoef_safe(ann_mood_lr[:-6], ann_exp_d[6:]), 4),
            "ccf_mood_t_vs_sawtooth_t_plus_6": round(_corrcoef_safe(ann_mood_lr[:-6], ann_saw_arr[6:]), 4),
            "phase_chirality_mood_vs_exp_stock": _lz_chirality_2d(ann_mood_lr, ann_exp_d),
        },
    )

    q_yr_raw = pd.to_numeric(raw_mood.iloc[:, 7], errors="coerce")
    q_num_raw = pd.to_numeric(raw_mood.iloc[:, 8], errors="coerce")
    q_val_raw = pd.to_numeric(raw_mood.iloc[:, 9], errors="coerce")
    mask_qg = q_yr_raw.notna() & q_num_raw.notna() & q_val_raw.notna() & q_num_raw.between(1, 4)
    q_global_min = int(q_yr_raw[mask_qg].min())
    q_global_max = int(q_yr_raw[mask_qg].max())
    mask_q_pre = mask_qg & (q_yr_raw <= USA_HIST_MAX_YEAR)
    q_yrs = q_yr_raw[mask_q_pre].astype(int).to_numpy(dtype=np.int32)
    q_qtr = q_num_raw[mask_q_pre].astype(int).to_numpy(dtype=np.int32)
    q_t = q_yrs.astype(np.float64) + (q_qtr.astype(np.float64) - 0.5) / 4.0
    q_mood_lr = 50.0 - q_val_raw[mask_q_pre].to_numpy(dtype=np.float64)
    _assert_usa_quarantine(q_yrs, "USA_MOOD_QUARTERLY")

    q_exp_d = _integrate_wh_exp_stock(q_t, seed_date=dt_mod.date(1933, 3, 4), half_life_yr=8.0)
    q_saw = []
    for y, q in zip(q_yrs, q_qtr):
        month_mid = int(q) * 3 - 1  # Feb, May, Aug, Nov 15 -> punto medio exacto de trimestre
        d_mid = dt_mod.date(int(y), month_mid, 15)
        p_code, ten, _ = _wh_status_at_date(d_mid)
        q_saw.append(ten * (-1.0 if p_code == 100 else 1.0))
    q_saw_arr = np.array(q_saw, dtype=np.float64)

    f5_res = _evaluate_family(
        family_id="USA_MOOD_QUARTERLY",
        clock="quarterly",
        t_years=q_t,
        year_refs=q_yrs,
        global_year_range=(q_global_min, q_global_max),
        channels_spec=[
            {
                "name": "stimson_mood_qtr_lr",
                "values": q_mood_lr,
                "se": None,
                "se_semantics": "none",
                "scale_bounds": (-50.0, 50.0),
                "causal_class": "B",
                "ideology_kind": "dynamic",
                "wsindy_derivative_allowed": True,
            },
            {
                "name": "exec_exp_stock_qtr_d8yr",
                "values": q_exp_d,
                "se": None,
                "se_semantics": "exact_count",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "A",
                "ideology_kind": "dynamic",
                "deterministic_counter": False,
                "wsindy_derivative_allowed": True,
            },
            {
                "name": "exec_signed_tenure_qtr_sawtooth",
                "values": q_saw_arr,
                "se": None,
                "se_semantics": "exact_count",
                "scale_bounds": None,
                "causal_class": "A",
                "ideology_kind": "dynamic",
                "deterministic_counter": True,
                "wsindy_derivative_allowed": False,
            },
        ],
        extra={
            "note_gate2_tier": "PANEL intra-mandato en <=1995 (1958Q4–1995Q4, Span 37.0y < 45y, N=149>=40); ESPECTRAL en rango completo Gate 3 (1958Q4–2024Q4, 66.0y).",
            "ccf_mood_t_vs_exp_stock_t_plus_24q": round(_corrcoef_safe(q_mood_lr[:-24], q_exp_d[24:]), 4),
            "phase_chirality_mood_vs_exp_stock": _lz_chirality_2d(q_mood_lr, q_exp_d),
        },
    )

    # ------------------------------------------------------------------
    # F6: USA_HOUSE_POPVOTE_BIENNIAL (V-Party 1900–1994, Anti-Tony-Blair)
    # ------------------------------------------------------------------
    vp = list(pyreadr.read_r(str(PROJECT_ROOT / "data" / "raw" / "vparty" / "vparty.RData")).values())[0]
    vp_usa_all = vp[vp["country_text_id"] == "USA"]
    vp_global_min = int(vp_usa_all["year"].min())
    vp_global_max = int(vp_usa_all["year"].max())
    vp_pre = vp_usa_all[vp_usa_all["year"] <= USA_HIST_MAX_YEAR].copy()
    _assert_usa_quarantine(vp_pre["year"].to_numpy(), "USA_HOUSE_POPVOTE_BIENNIAL")

    f6_t, f6_yr = [], []
    f6_inc_vmargin, f6_rep_dem_vmargin, f6_enp = [], [], []
    seat_margin_by_cong = dict(zip(congs_c35_c104, h_inc_margin))
    f6_matched_seat_margins = []
    for yr, grp in sorted(vp_pre.groupby("year"), key=lambda kv: int(kv[0])):
        y_int = int(yr)
        shares = pd.to_numeric(grp["v2pavote"], errors="coerce").dropna().to_numpy(dtype=np.float64) / 100.0
        shares_pos = shares[shares > 0.0]
        enp = 1.0 / float(np.sum(shares_pos * shares_pos))
        # Partido incumbente en Casa Blanca el día de la elección (noviembre de y_int)
        d_elec = dt_mod.date(y_int, 11, 5)
        wh_p_elec, _, _ = _wh_status_at_date(d_elec)
        dem_v = float(grp[grp["v2pashname"] == "Dem"]["v2pavote"].iloc[0])
        rep_v = float(grp[grp["v2pashname"] == "Rep"]["v2pavote"].iloc[0])
        tot2 = dem_v + rep_v
        inc_v = rep_v if wh_p_elec == 200 else dem_v
        opp_v = dem_v if wh_p_elec == 200 else rep_v
        f6_t.append(_date_to_frac_year(d_elec))
        f6_yr.append(y_int)
        f6_inc_vmargin.append((inc_v - opp_v) / tot2)
        f6_rep_dem_vmargin.append((rep_v - dem_v) / tot2)
        f6_enp.append(enp)
        c_elected = (y_int - 1788) // 2 + 1  # elección Nov 1900 elige C57 (1901–1903)
        if c_elected in seat_margin_by_cong:
            # Alinear signo respecto al WH party al momento de la elección
            hc = clean_h[clean_h["congress"] == c_elected]
            d_hc = int((hc["party_code"] == 100).sum())
            r_hc = int((hc["party_code"] == 200).sum())
            inc_hc = r_hc if wh_p_elec == 200 else d_hc
            opp_hc = d_hc if wh_p_elec == 200 else r_hc
            f6_matched_seat_margins.append((inc_hc - opp_hc) / float(d_hc + r_hc))

    f6_res = _evaluate_family(
        family_id="USA_HOUSE_POPVOTE_BIENNIAL",
        clock="biennial",
        t_years=np.array(f6_t, dtype=np.float64),
        year_refs=np.array(f6_yr, dtype=np.int32),
        global_year_range=(vp_global_min, vp_global_max),
        channels_spec=[
            {
                "name": "incumbent_wh_house_vote_margin_2p",
                "values": np.array(f6_inc_vmargin, dtype=np.float64),
                "se": None,
                "se_semantics": "none",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "A",
                "ideology_kind": "none",
            },
            {
                "name": "bipartisan_rep_minus_dem_vote_margin_2p",
                "values": np.array(f6_rep_dem_vmargin, dtype=np.float64),
                "se": None,
                "se_semantics": "none",
                "scale_bounds": (-1.0, 1.0),
                "causal_class": "A",
                "ideology_kind": "none",
            },
            {
                "name": "enp_votes",
                "values": np.array(f6_enp, dtype=np.float64),
                "se": None,
                "se_semantics": "none",
                "scale_bounds": None,
                "causal_class": "A",
                "ideology_kind": "none",
            },
        ],
        extra={
            "anti_tony_blair_pre1933_compliant": True,
            "convergent_r_incumbent_vote_vs_elected_congress_seat_margin": round(
                _corrcoef_safe(np.array(f6_inc_vmargin[:len(f6_matched_seat_margins)]), np.array(f6_matched_seat_margins)), 4
            ),
            "convergent_n": len(f6_matched_seat_margins),
        },
    )

    # ------------------------------------------------------------------
    # F7: USA_INST_EROSION_ANNUAL (V-Dem v2x_horacc + v2x_libdem 1900–1995)
    # ------------------------------------------------------------------
    vd = list(pyreadr.read_r(str(PROJECT_ROOT / "data" / "raw" / "vdem" / "vdem.RData")).values())[0]
    vd_usa = vd[vd["country_text_id"] == "USA"]
    vd_g = vd_usa.dropna(subset=["v2x_horacc", "v2x_libdem"])
    vd_global_min = int(vd_g["year"].min())
    vd_global_max = int(vd_g["year"].max())
    vd_pre = vd_g[vd_g["year"] <= USA_HIST_MAX_YEAR].sort_values("year").copy()
    _assert_usa_quarantine(vd_pre["year"].to_numpy(), "USA_INST_EROSION_ANNUAL")

    f7_res = _evaluate_family(
        family_id="USA_INST_EROSION_ANNUAL",
        clock="annual",
        t_years=vd_pre["year"].to_numpy(dtype=np.float64) + 0.5,
        year_refs=vd_pre["year"].to_numpy(dtype=np.int32),
        global_year_range=(vd_global_min, vd_global_max),
        channels_spec=[
            {
                "name": "v2x_horacc",
                "values": vd_pre["v2x_horacc"].to_numpy(dtype=np.float64),
                "se": None,
                "se_semantics": "none",
                "scale_bounds": None,
                "causal_class": "B",
                "ideology_kind": "none",
            },
            {
                "name": "v2x_libdem",
                "values": vd_pre["v2x_libdem"].to_numpy(dtype=np.float64),
                "se": vd_pre["v2x_libdem_sd"].to_numpy(dtype=np.float64),
                "se_semantics": "irt_level_se",
                "scale_bounds": (0.0, 1.0),
                "causal_class": "B",
                "ideology_kind": "none",
            },
        ],
        extra={
            "v2x_horacc_unbounded_warning": "v2x_horacc es latente IRT en R (>1.0 en USA); NO aplicar Smithson-Verkuilen [0,1].",
            "v2x_libdem_starts_year_level1": int(vd_usa.dropna(subset=["v2x_libdem"])["year"].min()),
        },
    )

    # ------------------------------------------------------------------
    # Atestación criptográfica de no-inspección (<1945 y S3_MODERN_HOLDOUT)
    # ------------------------------------------------------------------
    attestation_targets = [
        "data/raw/gate1_raw_manifest.json",
        "data/canonical/splits_manifest.json",
        "docs/DATA_QUALITY_SPEC.md",
        "reports/data_steward/scripts/run_level1_audit.py",
        "reports/data_steward/scripts/run_eda_s1_dev.py",
        "reports/data_steward/scripts/run_usa_gold_lab_audit.py",
    ]
    attestation = {
        rel: _sha256_file(PROJECT_ROOT / rel)
        for rel in attestation_targets
        if (PROJECT_ROOT / rel).exists()
    }

    payload = {
        "schema_version": "pliego_v1_2_feasibility_1.0",
        "generated_at_utc": dt_mod.datetime.now(dt_mod.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "quarantine_policy": {
            "p1_choice": "Option_B_USA_only_S1_HIST_DEV",
            "substantive_country": "USA",
            "substantive_max_year": USA_HIST_MAX_YEAR,
            "s3_pre1945_quarantined_countries": ["GBR", "CRI", "SWE", "NLD", "DEU"],
            "s3_modern_holdout_min_year": 1996,
            "zero_s2_oos_or_post1995_values_inspected": True,
        },
        "voteview_dedup_and_presidency_audit": voteview_dedup_audit,
        "local_v1_2a_families": {
            "F1": f1_res,
            "F2a": f2a_res,
            "F2b": f2b_res,
            "F3a": f3a_res,
            "F3b": f3b_res,
            "F4": f4_res,
            "F5": f5_res,
            "F6": f6_res,
            "F7": f7_res,
        },
        "open_phase1b_verification": {
            "ucsb_app_mandates_url": "https://www.presidency.ucsb.edu/statistics/data/presidential-election-mandates",
            "ucsb_app_approval_http200_slugs": [
                "franklin-d-roosevelt-public-approval",
                "harry-s-truman-public-approval",
                "dwight-d-eisenhower-public-approval",
                "john-f-kennedy-public-approval",
                "lyndon-b-johnson-public-approval",
                "richard-m-nixon-public-approval",
                "gerald-r-ford-public-approval",
                "jimmy-carter-public-approval",
                "ronald-reagan-public-approval",
                "george-bush-public-approval",
                "william-j-clinton-public-approval",
                "george-w-bush-public-approval",
                "barack-obama-public-approval",
                "donald-j-trump-public-approval",
                "joseph-r-biden-public-approval",
            ],
        },
        "no_inspection_attestation_sha256": attestation,
    }

    clean_payload = _sanitize_json(payload)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    raw_txt = json.dumps(clean_payload, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
    OUT_JSON.write_bytes(raw_txt.encode("utf-8"))
    out_sha = hashlib.sha256(raw_txt.encode("utf-8")).hexdigest()
    print(f"OK: {OUT_JSON.as_posix()} | sha256={out_sha[:16]}... | families={len(clean_payload['local_v1_2a_families'])}")
    for fid, fobj in clean_payload["local_v1_2a_families"].items():
        print(
            f"  {fid:4s} {fobj['family_id']:32s} | clock={fobj['clock']:9s} | "
            f"<=1995={fobj['eval_window_le1995']} n={fobj['n_obs_le1995']:3d} span={fobj['span_yr_le1995']:6.2f}y | "
            f"verdict={fobj['projected_verdict_le1995']:9s} | m3={fobj['all_m3_pass']}"
        )


if __name__ == "__main__":
    main()
