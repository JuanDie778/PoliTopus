"""
Auditoría Independiente Nivel 1 (48 países) y Pre-Auditoría de Fuentes Manuales (`Gate 1 v1.1`)
=============================================================================================
Proyecto: PoliTopus — Data Steward Independiente
Reglas estrictas:
  - Solo lectura sobre `data/`, `docs/`, `reports/gate1_audit/`.
  - Cero importaciones desde `etl/` (independencia metodológica y aislamiento).
  - Cuarentena sagrada: en `S2_OOS`, `S3_ERA` (<1945 o >=1996) y agregados regionales
    solo se computan propiedades estructurales y de calidad (cobertura, códigos válidos,
    `M1-M6`, varianzas, gaps, cortes `RC/R2` y convergencia ya publicada).
    Únicas inspecciones de signo/calendario permitidas: `USA` dentro de `S1_DEV` (`1945-1995`).
"""

from __future__ import annotations

import datetime as dt_mod
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import openpyxl
import pandas as pd
import pyreadr

# =============================================================================
# Constantes del Universo y Partición (DATA_QUALITY_SPEC.md §4.4 & §5)
# =============================================================================
WEST_22: Tuple[str, ...] = (
    "AUS", "AUT", "BEL", "CAN", "CHE", "DEU", "DNK", "ESP", "FIN", "FRA", "GBR",
    "GRC", "IRL", "ISL", "ITA", "LUX", "NLD", "NOR", "NZL", "PRT", "SWE", "USA",
)
LATAM_18: Tuple[str, ...] = (
    "ARG", "BOL", "BRA", "CHL", "COL", "CRI", "DOM", "ECU", "GTM", "HND", "MEX",
    "NIC", "PAN", "PER", "PRY", "SLV", "URY", "VEN",
)
CEE_8: Tuple[str, ...] = ("CZE", "EST", "HUN", "LTU", "LVA", "POL", "SVK", "SVN")
ALL_48: Tuple[str, ...] = WEST_22 + LATAM_18 + CEE_8
ALL_48_SET = set(ALL_48)

BLOCK_BY_ISO: Dict[str, str] = {
    **{c: "WEST_22" for c in WEST_22},
    **{c: "LATAM_18" for c in LATAM_18},
    **{c: "CEE_8" for c in CEE_8},
}

S1_DEV_COUNTRIES: Tuple[str, ...] = ("USA", "GBR", "CRI", "SWE", "NLD", "DEU")
S1_DEV_SET = set(S1_DEV_COUNTRIES)
S1_DEV_YEAR_MIN = 1945
S1_DEV_YEAR_MAX = 1995

GAP_LIMIT_BY_CLOCK: Dict[str, float] = {
    "annual": 3.0,
    "biennial": 6.0,
    "electoral": 8.0,
}


# =============================================================================
# Utilidades Generales y Métricas Independientes M1-M6
# =============================================================================
def sha256_file(path: Path) -> str:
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
            return None
        return v
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, Path):
        return obj.as_posix()
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_sanitize_json(v) for v in obj.tolist()]
    return str(obj)


def write_strict_json(path: Path, payload: Dict[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = _sanitize_json(payload)
    text = json.dumps(clean, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")
    return sha256_file(path)


def flatline_ratio(x: np.ndarray, tol: float = 1e-12) -> float:
    arr = np.asarray(x, dtype=np.float64)
    if len(arr) < 2:
        return 0.0
    return float(np.mean(np.abs(np.diff(arr)) <= tol))


def linear_artifact_ratio(
    t: np.ndarray,
    x: np.ndarray,
    flat_tol: float = 1e-12,
    slope_tol: float = 1e-10,
) -> float:
    t_arr = np.asarray(t, dtype=np.float64)
    x_arr = np.asarray(x, dtype=np.float64)
    if len(t_arr) < 3:
        return 0.0
    dt_l = t_arr[1:-1] - t_arr[:-2]
    dt_r = t_arr[2:] - t_arr[1:-1]
    dx_l = x_arr[1:-1] - x_arr[:-2]
    dx_r = x_arr[2:] - x_arr[1:-1]
    both_flat = (np.abs(dx_l) <= flat_tol) & (np.abs(dx_r) <= flat_tol)
    s_l = dx_l / np.maximum(dt_l, 1e-12)
    s_r = dx_r / np.maximum(dt_r, 1e-12)
    return float(np.mean((~both_flat) & (np.abs(s_r - s_l) <= slope_tol)))


def boundary_mass(
    x: np.ndarray,
    lo: float,
    hi: float,
    edge_frac: float = 0.10,
) -> float:
    arr = np.asarray(x, dtype=np.float64)
    if len(arr) == 0:
        return 0.0
    span = float(hi - lo)
    low_cut = float(lo) + float(edge_frac) * span
    high_cut = float(hi) - float(edge_frac) * span
    return float(np.mean((arr <= low_cut) | (arr >= high_cut)))


def gsjs_var_noise(t: np.ndarray, x: np.ndarray) -> Optional[float]:
    t_arr = np.asarray(t, dtype=np.float64)
    x_arr = np.asarray(x, dtype=np.float64)
    if len(t_arr) < 4:
        return None
    span_2 = np.maximum(t_arr[2:] - t_arr[:-2], 1e-12)
    a_w = (t_arr[2:] - t_arr[1:-1]) / span_2
    b_w = (t_arr[1:-1] - t_arr[:-2]) / span_2
    pseudo_res = a_w * x_arr[:-2] + b_w * x_arr[2:] - x_arr[1:-1]
    norm_denom = a_w * a_w + b_w * b_w + 1.0
    return float(np.mean((pseudo_res * pseudo_res) / norm_denom))


def ols_detrend_neff(t: np.ndarray, x: np.ndarray, floor: float = 2.0) -> Dict[str, Any]:
    t_arr = np.asarray(t, dtype=np.float64)
    x_arr = np.asarray(x, dtype=np.float64)
    n = len(x_arr)
    if n < 3:
        used = max(float(n), float(floor))
        return {
            "rho1_detrended": 0.0,
            "n_eff_raw": float(n),
            "n_eff_used": used,
            "neff_floor_applied": bool(float(n) < float(floor)),
        }
    t_c = t_arr - float(np.mean(t_arr))
    x_c = x_arr - float(np.mean(x_arr))
    denom_t = float(np.dot(t_c, t_c))
    beta = float(np.dot(t_c, x_c) / denom_t) if denom_t > 1e-15 else 0.0
    x_det = x_c - beta * t_c
    x_prev = x_det[:-1] - float(np.mean(x_det[:-1]))
    x_next = x_det[1:] - float(np.mean(x_det[1:]))
    denom_r = math.sqrt(float(np.dot(x_prev, x_prev) * np.dot(x_next, x_next)))
    raw_rho1 = float(np.dot(x_prev, x_next) / denom_r) if denom_r > 1e-15 else 0.0
    rho1_eff = float(np.clip(raw_rho1, 0.0, 0.98))
    n_eff_raw = float(n) * (1.0 - rho1_eff) / (1.0 + rho1_eff)
    floor_applied = bool(n_eff_raw < float(floor))
    n_eff_used = max(n_eff_raw, float(floor))
    return {
        "rho1_detrended": round(raw_rho1, 4),
        "n_eff_raw": round(n_eff_raw, 3),
        "n_eff_used": round(n_eff_used, 3),
        "neff_floor_applied": floor_applied,
    }


def m1_tier(n_obs: int, span_yr: float, clock: str) -> str:
    min_top_n = 45 if clock == "annual" else 14
    if span_yr >= 45.0 and n_obs >= min_top_n:
        return "ESPECTRAL"
    if span_yr >= 25.0 and n_obs >= 10:
        return "PANEL"
    return "RECHAZADO"


def _summarize_quantiles(vals: Sequence[float]) -> Dict[str, Any]:
    arr = np.asarray([v for v in vals if v is not None and math.isfinite(v)], dtype=np.float64)
    if len(arr) == 0:
        return {"n": 0}
    qs = np.quantile(arr, [0.0, 0.10, 0.25, 0.50, 0.75, 0.90, 1.0])
    return {
        "n": int(len(arr)),
        "mean": round(float(np.mean(arr)), 4),
        "min": round(float(qs[0]), 4),
        "p10": round(float(qs[1]), 4),
        "p25": round(float(qs[2]), 4),
        "median": round(float(qs[3]), 4),
        "p75": round(float(qs[4]), 4),
        "p90": round(float(qs[5]), 4),
        "max": round(float(qs[6]), 4),
    }


def _congress_start_year_frac(congress_num: int) -> Tuple[float, int]:
    start_yr = 1789 + 2 * (int(congress_num) - 1)
    d_obj = dt_mod.date(start_yr, 3, 4) if int(congress_num) <= 73 else dt_mod.date(start_yr, 1, 3)
    days_in_yr = 366.0 if ((start_yr % 4 == 0 and start_yr % 100 != 0) or (start_yr % 400 == 0)) else 365.0
    doy = float(d_obj.timetuple().tm_yday)
    return float(start_yr) + (doy - 0.5) / days_in_yr, start_yr


# =============================================================================
# Módulo A: Pre-Auditoría de DPI2023.csv
# =============================================================================
def _classify_dpi_token(raw_val: Any) -> str:
    if raw_val is None or (isinstance(raw_val, float) and math.isnan(raw_val)):
        return "NaN"
    txt = str(raw_val).strip()
    low = txt.lower()
    if low in {"", "na", "nan", "none"}:
        return "NaN"
    if low in {"0", "0.0"}:
        return "0"
    if low in {"-999", "-999.0"}:
        return "-999"
    if low == "left":
        return "Left"
    if low == "center":
        return "Center"
    if low == "right":
        return "Right"
    if txt in {"1", "2", "3", "1.0", "2.0", "3.0"}:
        return f"numeric_{txt}"
    return f"other_{txt}"


def _dpi_val_to_float(tok: str) -> float:
    if tok == "Left":
        return -1.0
    if tok == "Center":
        return 0.0
    if tok == "Right":
        return 1.0
    return math.nan


def audit_dpi2023(root: Path, rc_map: Dict[Tuple[str, int], bool]) -> Dict[str, Any]:
    dpi_path = root / "data" / "raw" / "manual" / "DPI2023.csv"
    df = pd.read_csv(dpi_path, low_memory=False)
    raw_shape = {"rows": int(df.shape[0]), "cols": int(df.shape[1])}
    df["ifs_clean"] = df["ifs"].astype(str).str.strip()

    companion_cols = [
        "execrlc", "gov1rlc", "gov2rlc", "gov3rlc", "opp1rlc",
        "polariz", "checks", "checks_lax", "frac", "govfrac", "oppfrac",
        "maj", "stabs", "stabs_strict", "partyage", "herfgov", "herfopp", "herftot",
        "yrsoffc", "execme", "dateexec",
    ]
    present_companion = [c for c in companion_cols if c in df.columns]

    yr_str = df["year"].astype(str).str.strip()
    regex_match_mask = yr_str.str.match(r"^\d{4}-01-01$")
    parsed_years = pd.to_numeric(yr_str.str.slice(0, 4), errors="coerce")
    parse_failures = int(parsed_years.isna().sum())
    df["year_int"] = parsed_years.fillna(-1).astype(int)

    present_48 = sorted(ALL_48_SET.intersection(set(df["ifs_clean"])))
    missing_48 = sorted(ALL_48_SET - ALL_48_SET.intersection(set(df["ifs_clean"])))

    sub48 = df[df["ifs_clean"].isin(ALL_48_SET)].copy()
    dups_48 = int(sub48.duplicated(subset=["ifs_clean", "year_int"]).sum())

    # Verificar países presentes en staging DPI_EXEC_1D (47/48 en v1.1)
    df_st_dpi = pd.read_parquet(
        root / "data" / "staging" / "gate1_long.parquet",
        columns=["country_iso3", "tensor_family", "year_ref"],
    )
    df_st_dpi = df_st_dpi[df_st_dpi["tensor_family"] == "DPI_EXEC_1D"]
    staging_dpi_countries = sorted(df_st_dpi["country_iso3"].unique().tolist())
    staging_dpi_missing = sorted(ALL_48_SET - set(staging_dpi_countries))
    staging_dpi_counts = df_st_dpi["country_iso3"].value_counts().to_dict()

    special_codes_info: Dict[str, Any] = {}
    for code in ("CSK", "CZE", "SVK", "DDR", "DEU"):
        s_code = df[df["ifs_clean"] == code]
        if not s_code.empty:
            s_toks = Counter(_classify_dpi_token(v) for v in s_code["execrlc"])
            special_codes_info[code] = {
                "n_rows": int(len(s_code)),
                "year_min": int(s_code["year_int"].min()),
                "year_max": int(s_code["year_int"].max()),
                "countrynames": sorted(set(s_code["countryname"].astype(str).tolist())),
                "execrlc_validity_summary": {
                    "n_valid_lcr": int(sum(s_toks[k] for k in ("Left", "Center", "Right"))),
                    "n_zero": int(s_toks["0"]),
                    "n_neg999": int(s_toks["-999"]),
                    "n_nan": int(s_toks["NaN"]),
                },
            }

    global_csv_tokens = Counter(_classify_dpi_token(v) for v in df["execrlc"])
    tokens_48_agg = Counter(_classify_dpi_token(v) for v in sub48["execrlc"])
    numeric_123_count = sum(v for k, v in global_csv_tokens.items() if k.startswith("numeric_"))

    by_block_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    per_country_structural: List[Dict[str, Any]] = []

    for iso in sorted(ALL_48):
        grp = sub48[sub48["ifs_clean"] == iso].sort_values("year_int")
        block = BLOCK_BY_ISO[iso]
        toks = [_classify_dpi_token(v) for v in grp["execrlc"]]
        c_tok = Counter(toks)
        n_rows = len(grp)
        n_valid_lcr = int(c_tok["Left"] + c_tok["Center"] + c_tok["Right"])
        n_zero = int(c_tok["0"])
        n_neg999 = int(c_tok["-999"])
        n_nan = int(c_tok["NaN"])
        valid_pct = round(100.0 * n_valid_lcr / n_rows, 2) if n_rows > 0 else 0.0

        by_block_counts[block]["n_rows"] += n_rows
        by_block_counts[block]["n_valid_lcr"] += n_valid_lcr
        by_block_counts[block]["n_zero"] += n_zero
        by_block_counts[block]["n_neg999"] += n_neg999
        by_block_counts[block]["n_nan"] += n_nan

        valid_pairs = [
            (int(yr), _dpi_val_to_float(tok))
            for yr, tok in zip(grp["year_int"], toks)
            if tok in {"Left", "Center", "Right"} and yr >= 1900
        ]
        vals = np.asarray([p[1] for p in valid_pairs], dtype=np.float64)

        collapsed_events = 0
        prev_v: Optional[float] = None
        prev_y: Optional[int] = None
        for yr, v in valid_pairs:
            is_repeat = (prev_v is not None) and (prev_y is not None) and ((yr - prev_y) == 1) and (abs(v - prev_v) <= 1e-12)
            if not is_repeat:
                collapsed_events += 1
            prev_v = v
            prev_y = yr

        flat_v = flatline_ratio(vals)
        has_nonzero_var = bool(len(vals) >= 2 and float(np.std(vals)) > 1e-8)

        rc_vals = np.asarray(
            [v for yr, v in valid_pairs if rc_map.get((iso, int(yr)), False)],
            dtype=np.float64,
        )
        has_nonzero_var_rc = bool(len(rc_vals) >= 2 and float(np.std(rc_vals)) > 1e-8)

        per_country_structural.append(
            {
                "country_iso3": iso,
                "block": block,
                "n_rows": int(n_rows),
                "year_min": int(grp["year_int"].min()) if n_rows else None,
                "year_max": int(grp["year_int"].max()) if n_rows else None,
                "n_valid_lcr": n_valid_lcr,
                "n_zero": n_zero,
                "n_neg999": n_neg999,
                "n_nan": n_nan,
                "valid_pct": valid_pct,
                "flatline_ratio_valid": round(flat_v, 4),
                "m3_collapsed_events": int(collapsed_events),
                "staging_dpi_rows_v1_1": int(staging_dpi_counts.get(iso, 0)),
                "has_nonzero_var": has_nonzero_var,
                "meets_n4_std_gt_0": bool(len(vals) >= 4 and has_nonzero_var),
                "meets_n8_std_gt_0": bool(len(vals) >= 8 and has_nonzero_var),
                "rc_valid_rows": int(len(rc_vals)),
                "rc_meets_n4_std_gt_0": bool(len(rc_vals) >= 4 and has_nonzero_var_rc),
                "rc_meets_n8_std_gt_0": bool(len(rc_vals) >= 8 and has_nonzero_var_rc),
            }
        )

    low_coverage_countries = [r for r in per_country_structural if r["valid_pct"] < 50.0]
    zero_var_countries = [r for r in per_country_structural if not r["has_nonzero_var"]]
    dropped_rc_peer_countries = [r for r in per_country_structural if not r["rc_meets_n4_std_gt_0"]]
    below_n8_rc_countries = [r for r in per_country_structural if not r["rc_meets_n8_std_gt_0"]]

    companion_availability: Dict[str, Any] = {}
    for col in present_companion:
        s = sub48[col]
        if col in {"execrlc", "gov1rlc", "gov2rlc", "gov3rlc", "opp1rlc"}:
            toks_c = [_classify_dpi_token(v) for v in s]
            n_val = sum(1 for t in toks_c if t in {"Left", "Center", "Right"})
            n_z = sum(1 for t in toks_c if t == "0")
            n_999 = sum(1 for t in toks_c if t == "-999")
            n_na = sum(1 for t in toks_c if t == "NaN")
            companion_availability[col] = {
                "kind": "categorical_rlc",
                "total_rows_48": int(len(s)),
                "valid_lcr_n": int(n_val),
                "valid_pct": round(100.0 * n_val / len(s), 2),
                "zero_pct": round(100.0 * n_z / len(s), 2),
                "neg999_pct": round(100.0 * n_999 / len(s), 2),
                "nan_pct": round(100.0 * n_na / len(s), 2),
            }
        else:
            s_str = s.astype(str).str.strip().str.lower()
            is_na_or_999 = s.isna() | s_str.isin({"", "na", "nan", "none", "-999", "-999.0"})
            num_vals = pd.to_numeric(s, errors="coerce")
            is_valid = (~is_na_or_999) & (num_vals.notna() | s_str.isin({"true", "false"}))
            if col == "dateexec":
                is_valid = (~is_na_or_999) & (~s_str.isin({"0", "0.0"}))
            n_val = int(is_valid.sum())
            n_999 = int(s_str.isin({"-999", "-999.0"}).sum())
            companion_availability[col] = {
                "kind": "numeric_or_date",
                "total_rows_48": int(len(s)),
                "valid_non_sentinel_n": n_val,
                "valid_pct": round(100.0 * n_val / len(s), 2),
                "neg999_pct": round(100.0 * n_999 / len(s), 2),
            }

    # Verificación empírica de ancla de calendario ESTRICTAMENTE dentro de S1_DEV: USA 1975-1995
    usa_s1 = sub48[
        (sub48["ifs_clean"] == "USA")
        & (sub48["year_int"] >= 1975)
        & (sub48["year_int"] <= 1995)
    ].sort_values("year_int")
    usa_s1_timeline = [
        {
            "year": int(r.year_int),
            "execrlc_raw": str(r.execrlc),
            "execme_raw": str(getattr(r, "execme", "")),
            "yrsoffc_raw": str(getattr(r, "yrsoffc", "")),
        }
        for r in usa_s1.itertuples(index=False)
    ]

    code_audit_findings = [
        {
            "severity": "P1_ELECTION_VS_INAUGURATION_LAG",
            "location": "etl/connectors/dpi.py:104 & etl/core/convergence.py:410",
            "finding": (
                "En DPI2023.csv para USA (S1_DEV), execrlc cambia exactamente en el año de toma de posesión "
                "presidencial (1977 Carter Left, 1981 Reagan Right, 1989 Bush Right, 1993 Clinton Left, "
                "todos con yrsoffc=1.0). Esto coincide con V-Dem (31-dic, donde el nuevo gobierno ya rige ese año), "
                "pero desfasa +1 año frente a elecciones presidenciales de noviembre (1976, 1980, 1992) cuando "
                "convergence.py:410 empareja V-Party vs DPI por year_ref calendario exacto."
            ),
        },
        {
            "severity": "P1_METADATA_DRIFT",
            "location": "etl/core/registry.py:434-449 & docs/DATA_CATALOG.md:244-253",
            "finding": (
                "El archivo manual en disco es DPI2023.csv (1975-2023, 8,731 x 127), pero registry.py "
                "conserva source_id='dpi_2020' y url='.../database-political-institutions-2020-dpi2020'. "
                "Conviene alinear source_id/URL o documentar el alias explícitamente."
            ),
        },
        {
            "severity": "P2_DEAD_CODE",
            "location": "etl/connectors/dpi.py:14-21 & 48-53",
            "finding": (
                "EXECRLC_MAP define claves numéricas '1','2','3', pero la línea 51 filtra "
                "`if txt in {'left', 'center', 'right'}:`, haciendo inalcanzables '1'/'2'/'3'. "
                "En DPI2023.csv hay 0 registros numéricos 1/2/3 (benigno hoy, latente si entra .dta)."
            ),
        },
        {
            "severity": "P2_CSK_HISTORY",
            "location": "data/raw/manual/DPI2023.csv (ifs='CSK' vs 'CZE')",
            "finding": (
                "CZE inicia en 1991 en DPI2023.csv; 1975-1990 están bajo ifs='CSK'. "
                "De 1975-1989 queda fuera de RC, pero 1990 (primer año post-comunista en RC) se omite en CZE."
            ),
        },
    ]

    return {
        "file_relpath": "data/raw/manual/DPI2023.csv",
        "bytes": int(dpi_path.stat().st_size),
        "sha256": sha256_file(dpi_path),
        "shape": raw_shape,
        "year_column_audit": {
            "raw_format_regex_yyyy_01_01_pct": round(100.0 * float(regex_match_mask.mean()), 4),
            "year_min": int(df["year_int"].min()),
            "year_max": int(df["year_int"].max()),
            "parse_failures": parse_failures,
        },
        "universe_48_coverage": {
            "exact_iso3_matches": len(present_48),
            "missing_iso3": missing_48,
            "duplicate_country_year_rows_48": dups_48,
            "staging_dpi_exec_1d_countries_n": len(staging_dpi_countries),
            "staging_dpi_exec_1d_missing_countries": staging_dpi_missing,
            "partial_year_coverage_48": [
                {"country_iso3": r["country_iso3"], "year_min": r["year_min"], "year_max": r["year_max"], "n_rows": r["n_rows"]}
                for r in per_country_structural
                if (r["year_min"] or 9999) > 1975 or (r["year_max"] or 0) < 2023 or r["n_rows"] != 49
            ],
            "related_predecessor_codes": special_codes_info,
        },
        "execrlc_token_distribution_global_csv": dict(global_csv_tokens),
        "execrlc_token_distribution_48_countries_agg": dict(tokens_48_agg),
        "execrlc_numeric_123_count_global_csv": int(numeric_123_count),
        "execrlc_by_block_structural": {k: dict(v) for k, v in by_block_counts.items()},
        "execrlc_per_country_structural_48": per_country_structural,
        "execrlc_anomalies": {
            "low_coverage_lt_50pct": [r["country_iso3"] for r in low_coverage_countries],
            "low_coverage_details": low_coverage_countries,
            "zero_variance_all_years": [r["country_iso3"] for r in zero_var_countries],
            "dropped_from_rc_corroboration_n4_std0": [r["country_iso3"] for r in dropped_rc_peer_countries],
            "below_n8_under_rc": [r["country_iso3"] for r in below_n8_rc_countries],
            "total_m3_collapsed_events_48": int(sum(r["m3_collapsed_events"] for r in per_country_structural)),
            "total_valid_lcr_rows_48": int(sum(r["n_valid_lcr"] for r in per_country_structural)),
        },
        "companion_columns_availability_48": companion_availability,
        "s1_dev_usa_calendar_anchor_1975_1995": {
            "scope_note": "Strictly S1_DEV (USA, 1975-1995) calendar convention check.",
            "timeline": usa_s1_timeline,
            "empirical_conclusion": (
                "In DPI2023.csv USA (1975-1995), transitions occur in the Jan-20 inauguration / governing year "
                "(1977 Carter Left, 1981 Reagan Right, 1989 Bush Right, 1993 Clinton Left, all yrsoffc=1.0). "
                "This aligns with V-Dem year-end coding (Dec 31) but lags November election years (1976, 1980, 1992) by +1 year."
            ),
        },
        "code_inspection_findings": code_audit_findings,
    }


# =============================================================================
# Módulo B: Pre-Auditoría de Mood5224.xlsx
# =============================================================================
def _strict_int_year(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, np.integer)):
        iv = int(val)
        return iv if 1900 <= iv <= 2100 else None
    if isinstance(val, (float, np.floating)):
        if math.isfinite(float(val)) and float(val).is_integer():
            iv = int(val)
            return iv if 1900 <= iv <= 2100 else None
        return None
    txt = str(val).strip()
    if txt.isdigit():
        iv = int(txt)
        return iv if 1900 <= iv <= 2100 else None
    return None


def audit_mood5224(root: Path) -> Dict[str, Any]:
    xlsx_path = root / "data" / "raw" / "manual" / "Mood5224.xlsx"
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    sheet_inventory = [
        {"name": name, "sheet_class": type(wb[name]).__name__}
        for name in wb.sheetnames
    ]

    ws = wb["Data"]
    max_row = ws.max_row
    max_col = ws.max_column

    header_row_1 = [ws.cell(1, c).value for c in range(1, max_col + 1)]
    header_row_2 = [ws.cell(2, c).value for c in range(1, max_col + 1)]

    non_numeric_rows: List[Dict[str, Any]] = []
    ann_pairs: List[Tuple[int, float]] = []
    bi_rows: List[Tuple[int, int, float]] = []
    q_rows: List[Tuple[int, int, float]] = []

    for r in range(1, max_row + 1):
        c1, c2 = ws.cell(r, 1).value, ws.cell(r, 2).value
        c4, c5, c6 = ws.cell(r, 4).value, ws.cell(r, 5).value, ws.cell(r, 6).value
        c8, c9, c10 = ws.cell(r, 8).value, ws.cell(r, 9).value, ws.cell(r, 10).value

        yr_a = _strict_int_year(c1)
        if yr_a is not None and isinstance(c2, (int, float)) and math.isfinite(float(c2)):
            ann_pairs.append((yr_a, float(c2)))
        elif c1 is not None and r > 2:
            non_numeric_rows.append({"row_1based": r, "block": "Annual", "label": str(c1), "has_numeric_value": isinstance(c2, (int, float))})

        fy = _strict_int_year(c4)
        ly = _strict_int_year(c5)
        if fy is not None and ly is not None and isinstance(c6, (int, float)) and math.isfinite(float(c6)):
            bi_rows.append((fy, ly, float(c6)))
        elif c4 is not None and r > 2:
            non_numeric_rows.append({"row_1based": r, "block": "Biennial", "label": str(c4), "has_numeric_value": isinstance(c6, (int, float))})

        yq = _strict_int_year(c8)
        qq: Optional[int] = None
        if isinstance(c9, (int, float)) and not isinstance(c9, bool) and math.isfinite(float(c9)) and float(c9).is_integer():
            iv_q = int(c9)
            if 1 <= iv_q <= 4:
                qq = iv_q
        elif c9 is not None and str(c9).strip().isdigit():
            iv_q = int(str(c9).strip())
            if 1 <= iv_q <= 4:
                qq = iv_q
        if yq is not None and qq is not None and isinstance(c10, (int, float)) and math.isfinite(float(c10)):
            q_rows.append((yq, int(qq), float(c10)))
        elif c8 is not None and r > 2:
            non_numeric_rows.append({"row_1based": r, "block": "Quarterly", "label": str(c8), "has_numeric_value": isinstance(c10, (int, float))})

    wb.close()

    ann_yrs = np.asarray([p[0] for p in ann_pairs], dtype=np.float64)
    ann_vals = np.asarray([p[1] for p in ann_pairs], dtype=np.float64)
    ann_expected = set(range(int(ann_yrs.min()), int(ann_yrs.max()) + 1))
    ann_missing = sorted(ann_expected - set(int(y) for y in ann_yrs))
    ann_gsjs_noise = gsjs_var_noise(ann_yrs, ann_vals)
    ann_var_tot = float(np.var(ann_vals, ddof=1))
    ann_snr = (
        round(10.0 * math.log10(max(ann_var_tot - ann_gsjs_noise, 1e-12) / max(ann_gsjs_noise, 1e-12)), 3)
        if ann_gsjs_noise is not None
        else None
    )
    ann_neff = ols_detrend_neff(ann_yrs, ann_vals)

    incomplete_bi = [(fy, ly) for (fy, ly, _) in bi_rows if fy < 1953]
    bi_1953 = [(fy, ly, v) for (fy, ly, v) in bi_rows if fy >= 1953]
    ly_eq_fy1 = all(ly == fy + 1 for (fy, ly, _) in bi_1953)
    congress_parity_ok = all((fy - 1789) % 2 == 0 for (fy, _, _) in bi_1953)
    congress_nums = [(fy - 1789) // 2 + 1 for (fy, _, _) in bi_1953]
    bi_t = np.asarray([_congress_start_year_frac(c)[0] for c in congress_nums], dtype=np.float64)
    bi_v = np.asarray([v for (_, _, v) in bi_1953], dtype=np.float64)
    bi_span_total = float(bi_t[-1] - bi_t[0]) if len(bi_t) >= 2 else 0.0
    bi_gsjs = gsjs_var_noise(bi_t, bi_v)
    bi_var_tot = float(np.var(bi_v, ddof=1))
    bi_snr = (
        round(10.0 * math.log10(max(bi_var_tot - bi_gsjs, 1e-12) / max(bi_gsjs, 1e-12)), 3)
        if bi_gsjs is not None
        else None
    )
    bi_neff = ols_detrend_neff(bi_t, bi_v)

    bi_s1_mask = np.asarray([1945 <= fy <= 1995 for (fy, _, _) in bi_1953], dtype=bool)
    bi_s1_t = bi_t[bi_s1_mask]
    bi_s1_v = bi_v[bi_s1_mask]
    bi_s1_c = [c for c, m in zip(congress_nums, bi_s1_mask) if m]
    bi_s1_span = float(bi_s1_t[-1] - bi_s1_t[0]) if len(bi_s1_t) >= 2 else 0.0
    bi_s1_neff = ols_detrend_neff(bi_s1_t, bi_s1_v)

    ann_map = {yr: val for yr, val in ann_pairs}
    diffs_bi_vs_ann_avg = [
        v - 0.5 * (ann_map[fy] + ann_map[ly])
        for (fy, ly, v) in bi_1953
        if fy in ann_map and ly in ann_map
    ]
    d_arr = np.asarray(diffs_bi_vs_ann_avg, dtype=np.float64)
    bi_vs_ann_structural = {
        "n_compared": int(len(d_arr)),
        "max_abs_diff": round(float(np.max(np.abs(d_arr))), 6) if len(d_arr) else None,
        "mean_abs_diff": round(float(np.mean(np.abs(d_arr))), 6) if len(d_arr) else None,
        "rmse": round(float(np.sqrt(np.mean(d_arr * d_arr))), 6) if len(d_arr) else None,
        "is_independent_from_2yr_avg": bool(len(d_arr) > 0 and float(np.max(np.abs(d_arr))) > 1e-3),
    }

    q_t = np.asarray([float(y) + (float(q) - 0.5) / 4.0 for (y, q, _) in q_rows], dtype=np.float64)
    q_v = np.asarray([v for (_, _, v) in q_rows], dtype=np.float64)
    q_idx = [y * 4 + (q - 1) for (y, q, _) in q_rows]
    q_internal_gaps = sum(1 for a, b in zip(q_idx[:-1], q_idx[1:]) if (b - a) != 1)
    q_gsjs = gsjs_var_noise(q_t, q_v)
    q_var_tot = float(np.var(q_v, ddof=1))
    q_snr = (
        round(10.0 * math.log10(max(q_var_tot - q_gsjs, 1e-12) / max(q_gsjs, 1e-12)), 3)
        if q_gsjs is not None
        else None
    )
    q_neff = ols_detrend_neff(q_t, q_v)

    df_st = pd.read_parquet(
        root / "data" / "staging" / "gate1_long.parquet",
        columns=["country_iso3", "tensor_family", "variable", "year_ref", "t_years"],
    )
    vv_yrs = sorted(
        set(
            int(y)
            for y in df_st[
                (df_st["country_iso3"] == "USA")
                & (df_st["tensor_family"] == "VOTEVIEW_HOUSE")
                & (df_st["variable"] == "house_lr_center")
            ]["year_ref"].tolist()
        )
    )
    bi_fys = {fy for (fy, _, _) in bi_1953}
    matched_fys = sorted(bi_fys.intersection(set(vv_yrs)))
    vv_post_1953_unmatched = [y for y in vv_yrs if y >= 1953 and y not in bi_fys]

    # Polaridad ESTRICTAMENTE en S1_DEV (USA 1953-1995)
    bi_s1_lr = 50.0 - bi_s1_v
    s1_polarity_check = {
        "scope_note": "Strictly S1_DEV (USA, FirstYear 1953-1995, Congresses 83-104).",
        "n_congresses": int(len(bi_s1_v)),
        "raw_mood_min": round(float(np.min(bi_s1_v)), 4),
        "raw_mood_max": round(float(np.max(bi_s1_v)), 4),
        "inverted_50_minus_mood_min": round(float(np.min(bi_s1_lr)), 4),
        "inverted_50_minus_mood_max": round(float(np.max(bi_s1_lr)), 4),
        "liberal_years_gt_50_map_negative": bool(np.all((bi_s1_v > 50.0) == (bi_s1_lr < 0.0))),
        "conservative_years_lt_50_map_positive": bool(np.all((bi_s1_v < 50.0) == (bi_s1_lr > 0.0))),
    }

    return {
        "file_relpath": "data/raw/manual/Mood5224.xlsx",
        "bytes": int(xlsx_path.stat().st_size),
        "sha256": sha256_file(xlsx_path),
        "workbook_sheets": sheet_inventory,
        "chartsheet_warning": "Sheet 'Annual' is an openpyxl Chartsheet (not a Worksheet); readers must target sheet 'Data'.",
        "data_sheet_layout": {
            "max_row": int(max_row),
            "max_col": int(max_col),
            "header_row_1": [str(x) if x is not None else None for x in header_row_1],
            "header_row_2": [str(x) if x is not None else None for x in header_row_2],
            "non_numeric_or_footer_rows": non_numeric_rows,
        },
        "annual_series_structural": {
            "n_obs": int(len(ann_pairs)),
            "year_min": int(ann_yrs.min()),
            "year_max": int(ann_yrs.max()),
            "missing_years": ann_missing,
            "strictly_increasing": bool(np.all(np.diff(ann_yrs) > 0)),
            "flatline_ratio": round(flatline_ratio(ann_vals), 4),
            "linear_artifact_ratio": round(linear_artifact_ratio(ann_yrs, ann_vals), 6),
            "boundary_mass_0_100": round(boundary_mass(ann_vals, 0.0, 100.0), 4),
            "var_total": round(ann_var_tot, 6),
            "var_noise_gsjs": round(ann_gsjs_noise, 6) if ann_gsjs_noise is not None else None,
            "snr_gsjs_db": ann_snr,
            **ann_neff,
            "m1_tier_full": m1_tier(len(ann_pairs), float(ann_yrs[-1] - ann_yrs[0]), "annual"),
        },
        "biennial_series_structural": {
            "total_rows_raw": int(len(bi_rows)),
            "incomplete_pre1953_rows": [{"first_year": fy, "last_year": ly} for (fy, ly) in incomplete_bi],
            "eligible_first_year_ge_1953_n": int(len(bi_1953)),
            "first_year_min": int(bi_1953[0][0]),
            "last_year_max": int(bi_1953[-1][1]),
            "congress_min": int(min(congress_nums)),
            "congress_max": int(max(congress_nums)),
            "all_last_eq_first_plus_1": bool(ly_eq_fy1),
            "all_congress_parity_valid": bool(congress_parity_ok),
            "span_yr_total": round(bi_span_total, 4),
            "m1_tier_total": m1_tier(len(bi_1953), bi_span_total, "biennial"),
            "flatline_ratio": round(flatline_ratio(bi_v), 4),
            "linear_artifact_ratio": round(linear_artifact_ratio(bi_t, bi_v), 6),
            "boundary_mass_0_100": round(boundary_mass(bi_v, 0.0, 100.0), 4),
            "var_total": round(bi_var_tot, 6),
            "var_noise_gsjs": round(bi_gsjs, 6) if bi_gsjs is not None else None,
            "snr_gsjs_db": bi_snr,
            **bi_neff,
            "s1_dev_slice_1953_1995": {
                "n_obs": int(len(bi_s1_t)),
                "congress_min": int(min(bi_s1_c)),
                "congress_max": int(max(bi_s1_c)),
                "first_year_min": int(min(fy for (fy, _, _) in bi_1953 if 1945 <= fy <= 1995)),
                "first_year_max": int(max(fy for (fy, _, _) in bi_1953 if 1945 <= fy <= 1995)),
                "span_yr": round(bi_s1_span, 4),
                "m1_tier_s1_dev": m1_tier(len(bi_s1_t), bi_s1_span, "biennial"),
                "m1_tier_note": "span_yr = 42.0 < 45.0 -> PANEL in S1_DEV (ESPECTRAL over full 1953-2023).",
                **bi_s1_neff,
            },
            "biennial_vs_annual_2yr_avg_structural": bi_vs_ann_structural,
        },
        "quarterly_series_structural": {
            "n_obs": int(len(q_rows)),
            "first_year_q": [int(q_rows[0][0]), int(q_rows[0][1])],
            "last_year_q": [int(q_rows[-1][0]), int(q_rows[-1][1])],
            "internal_missing_quarter_gaps": int(q_internal_gaps),
            "flatline_ratio": round(flatline_ratio(q_v), 4),
            "linear_artifact_ratio": round(linear_artifact_ratio(q_t, q_v), 6),
            "boundary_mass_0_100": round(boundary_mass(q_v, 0.0, 100.0), 4),
            "var_total": round(q_var_tot, 6),
            "var_noise_gsjs": round(q_gsjs, 6) if q_gsjs is not None else None,
            "snr_gsjs_db": q_snr,
            **q_neff,
        },
        "voteview_congress_alignment": {
            "voteview_min_year": int(min(vv_yrs)),
            "voteview_max_year": int(max(vv_yrs)),
            "matched_biennia_ge_1953_n": int(len(matched_fys)),
            "matched_first_year_min": int(min(matched_fys)),
            "matched_first_year_max": int(max(matched_fys)),
            "voteview_ge_1953_unmatched_years": vv_post_1953_unmatched,
        },
        "s1_dev_sign_polarity_check": s1_polarity_check,
        "code_inspection_findings": [
            {
                "severity": "P2_SPEC_CLARITY",
                "location": "etl/connectors/stimson.py:134-137 & etl/core/registry.py:522",
                "finding": (
                    "Mood5224.xlsx no trae SE por año/bienio (`se = NaN` para stimson_mood_lr); "
                    "channel_se_semantics=('none', 'sampling_error') evalúa SNR sobre house_lr_center."
                ),
            },
            {
                "severity": "P2_NAMING_QUIRK",
                "location": "etl/run_gate1.py:543 & 630",
                "finding": (
                    "Como el `spell_id` se forma como `{iso}_{fam_id}_{rule}_S{s_idx}`, la familia "
                    "`USA_THERMOSTAT_BIENNIAL` genera prefijo doble `USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1` "
                    "y `USA_USA_THERMOSTAT_BIENNIAL_RC_S1`."
                ),
            },
        ],
    }


# =============================================================================
# Módulo C: Auditoría Estructural Nivel 1 (Gate 1 v1.1 en disco, 48 países)
# =============================================================================
def _extract_contiguous_true_runs(years: Sequence[int], mask: Sequence[bool]) -> List[Tuple[int, int, int]]:
    runs: List[Tuple[int, int, int]] = []
    start: Optional[int] = None
    prev: Optional[int] = None
    cnt = 0
    for yr, ok in zip(years, mask):
        if ok:
            if start is None:
                start = yr
                prev = yr
                cnt = 1
            elif yr == prev + 1:
                prev = yr
                cnt += 1
            else:
                runs.append((start, prev, cnt))
                start = yr
                prev = yr
                cnt = 1
        else:
            if start is not None and prev is not None:
                runs.append((start, prev, cnt))
                start = None
                prev = None
                cnt = 0
    if start is not None and prev is not None:
        runs.append((start, prev, cnt))
    return runs


def audit_gate1_v1_1_level1(root: Path) -> Tuple[Dict[str, Any], Dict[Tuple[str, int], bool]]:
    # 1. Sincronía de especificación y manifiestos v1.1
    spec_live_sha = sha256_file(root / "docs" / "DATA_QUALITY_SPEC.md")
    spec_v10_sha_file = (root / "docs" / "DATA_QUALITY_SPEC_v1.0.sha256").read_text(encoding="utf-8").strip().split()[0]
    spec_v11_sha_file = (root / "docs" / "DATA_QUALITY_SPEC_v1.1.sha256").read_text(encoding="utf-8").strip().split()[0]

    raw_manifest = json.loads((root / "data" / "raw" / "gate1_raw_manifest.json").read_text(encoding="utf-8"))
    staging_manifest = json.loads((root / "data" / "staging" / "gate1_staging_manifest.json").read_text(encoding="utf-8"))
    splits_manifest = json.loads((root / "data" / "canonical" / "splits_manifest.json").read_text(encoding="utf-8"))
    splits_sha_file = (root / "data" / "canonical" / "splits_manifest.sha256").read_text(encoding="utf-8").strip().split()[0]
    audit_v11 = json.loads((root / "reports" / "gate1_audit" / "gate1_data_audit.json").read_text(encoding="utf-8"))
    spell_metrics = json.loads((root / "reports" / "gate1_audit" / "gate1_spell_metrics.json").read_text(encoding="utf-8"))

    splits_live_sha = sha256_file(root / "data" / "canonical" / "splits_manifest.json")

    sync_status = {
        "spec_md_live_sha256": spec_live_sha,
        "spec_v1_0_sha256_file": spec_v10_sha_file,
        "spec_v1_1_sha256_file": spec_v11_sha_file,
        "live_spec_matches_v1_1": bool(spec_live_sha == spec_v11_sha_file),
        "gate1_data_audit_spec_sha256": audit_v11.get("spec_sha256"),
        "gate1_audit_matches_v1_1_spec": bool(audit_v11.get("spec_sha256") == spec_v11_sha_file),
        "gate1_audit_version": audit_v11.get("audit_version"),
        "raw_manifest_version": raw_manifest.get("manifest_version"),
        "staging_manifest_version": staging_manifest.get("manifest_version"),
        "splits_manifest_version": splits_manifest.get("manifest_version"),
        "splits_manifest_version_lag_flag": bool(splits_manifest.get("manifest_version") != "gate1_splits_v1.1"),
        "splits_manifest_live_sha256": splits_live_sha,
        "splits_manifest_sha256_file": splits_sha_file,
        "splits_manifest_sha256_matches": bool(splits_live_sha == splits_sha_file),
    }

    # 2. Censo de metadata_json en tensores canónicos .npz (sin leer arrays direccionales)
    tensor_metas: List[Dict[str, Any]] = []
    missing_npz_paths: List[str] = []
    s1_dev_details: List[Dict[str, Any]] = []

    for t_entry in splits_manifest.get("tensors", []):
        rel = t_entry["relpath"]
        if not rel.endswith(".npz"):
            continue
        npz_path = root / rel
        if not npz_path.exists():
            missing_npz_paths.append(rel)
            continue
        with np.load(npz_path, allow_pickle=False) as z:
            meta = json.loads(str(z["metadata_json"].item()))
        meta["_relpath"] = rel
        tensor_metas.append(meta)

        if meta.get("split_visibility") == "S1_DEV":
            q = meta["quality"]
            m5 = q["m5"]
            m6 = q["m6"]["by_channel"]
            s1_dev_details.append(
                {
                    "spell_id": meta.get("spell_id"),
                    "relpath": rel,
                    "country_iso3": meta.get("country_iso3"),
                    "tensor_family": meta.get("tensor_family"),
                    "clock_type": meta.get("clock_type"),
                    "causal_class": meta.get("causal_class"),
                    "is_ideology_primary": meta.get("is_ideology_primary"),
                    "convergence_status": meta.get("convergence_status"),
                    "year_start": meta.get("year_start"),
                    "year_end": meta.get("year_end"),
                    "n_obs": q["m1"]["n_obs"],
                    "span_yr": q["m1"]["span_yr"],
                    "verdict": q.get("verdict"),
                    "min_snr_db": m5.get("min_snr_db"),
                    "channel_snr_methods": {ch: m5["by_channel"][ch]["snr_method"] for ch in meta["channel_names"]},
                    "flatline_ratio_raw_by_ch": q["m3"].get("flatline_ratio_raw_by_ch"),
                    "boundary_mass_by_ch": {ch: m6[ch]["boundary_mass"] for ch in meta["channel_names"]},
                    "logit_applied_by_ch": {ch: m6[ch]["logit_applied"] for ch in meta["channel_names"]},
                    "min_n_eff_raw": m5.get("min_n_eff_raw"),
                    "min_n_eff_used": m5.get("min_n_eff_used"),
                    "se_finite_pct_by_ch": q.get("uncertainty", {}).get("se_finite_pct_by_ch"),
                }
            )

    census_by_group: Dict[str, int] = Counter()
    rc_country_metas = [
        m for m in tensor_metas
        if m.get("regime_rule") == "RC" and not m.get("is_aggregate") and m.get("split_visibility") != "S1_DEV"
    ]
    for m in tensor_metas:
        key = f"{m.get('regime_rule')}|{m.get('tensor_family')}|agg={m.get('is_aggregate')}|split={m.get('split_visibility')}|{m.get('quality',{}).get('verdict')}"
        census_by_group[key] += 1

    # Distribuciones estructurales M1-M6 sobre tensores RC por país emitidos en v1.1
    m_dist_by_fam: Dict[str, Any] = {}
    rc_by_fam: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for m in rc_country_metas:
        rc_by_fam[str(m["tensor_family"])].append(m)

    for fam, mlist in sorted(rc_by_fam.items()):
        max_flats = []
        max_lins = []
        max_bmasses = []
        min_neffs_raw = []
        step_warn_cnt = 0
        logit_cnt = 0
        neff_floor_cnt = 0
        se_fin_ch0 = []
        se_fin_ch1 = []
        for m in mlist:
            q = m["quality"]
            m3 = q["m3"]
            m5 = q["m5"]
            m6 = q["m6"]["by_channel"]
            flats = m3.get("flatline_ratio_raw_by_ch", [])
            if flats:
                max_flats.append(max(flats))
            lins = m3.get("linear_artifact_ratio_by_ch", [])
            if lins:
                max_lins.append(max(lins))
            if m3.get("channel_step_warning"):
                step_warn_cnt += 1
            bm = [v["boundary_mass"] for v in m6.values() if v.get("boundary_mass") is not None]
            if bm:
                max_bmasses.append(max(bm))
            if any(v.get("logit_applied") for v in m6.values()):
                logit_cnt += 1
            if m5.get("min_n_eff_raw") is not None:
                min_neffs_raw.append(float(m5["min_n_eff_raw"]))
            if m5.get("any_neff_floor_applied"):
                neff_floor_cnt += 1
            se_p = q.get("uncertainty", {}).get("se_finite_pct_by_ch", [])
            if len(se_p) >= 2:
                se_fin_ch0.append(se_p[0])
                se_fin_ch1.append(se_p[1])

        flat_bands = {
            "[0.00, 0.25)": sum(1 for v in max_flats if v < 0.25),
            "[0.25, 0.50)": sum(1 for v in max_flats if 0.25 <= v < 0.50),
            "[0.50, 0.75)": sum(1 for v in max_flats if 0.50 <= v < 0.75),
            "[0.75, 0.95)": sum(1 for v in max_flats if 0.75 <= v < 0.95),
            "[0.95, 1.00]": sum(1 for v in max_flats if v >= 0.95),
        }
        m_dist_by_fam[fam] = {
            "emitted_rc_country_tensors_n": len(mlist),
            "max_channel_flatline_quantiles": _summarize_quantiles(max_flats),
            "max_channel_flatline_bands": flat_bands,
            "channel_step_warning_count": step_warn_cnt,
            "max_linear_artifact_ratio_quantiles": _summarize_quantiles(max_lins),
            "linear_artifact_gt_0_05_count": sum(1 for v in max_lins if v > 0.05),
            "max_boundary_mass_quantiles": _summarize_quantiles(max_bmasses),
            "logit_applied_count": logit_cnt,
            "min_n_eff_raw_quantiles": _summarize_quantiles(min_neffs_raw),
            "neff_floor_applied_count": neff_floor_cnt,
            "se_finite_pct_ch0_mean": round(float(np.mean(se_fin_ch0)), 2) if se_fin_ch0 else None,
            "se_finite_pct_ch1_mean": round(float(np.mean(se_fin_ch1)), 2) if se_fin_ch1 else None,
        }

    # 3. Chequeo forense #1: Fuga de `irt_level_se_only` en series anuales (quality.py:328 mean_dt > 1.0 + 1e-6)
    df_st = pd.read_parquet(root / "data" / "staging" / "gate1_long.parquet")
    non_vparty_irt_only_leaks: List[Dict[str, Any]] = []
    all_vdem_mean_dt_gt1: List[Dict[str, Any]] = []

    ch_map = {
        "VDEM_IDEOL": ("vdem_econ_lr", "v2cacamps"),
        "VDEM_INST": ("v2x_polyarchy", "v2cacamps"),
    }

    for sp in spell_metrics:
        fam = sp["tensor_family"]
        if fam in {"VDEM_IDEOL", "VDEM_INST"}:
            iso = sp["country_iso3"]
            y0, y1 = int(sp["year_start"]), int(sp["year_end"])
            ch0, ch1 = ch_map[fam]
            sub = df_st[
                (df_st["country_iso3"] == iso)
                & (df_st["tensor_family"] == fam)
                & (df_st["year_ref"] >= y0)
                & (df_st["year_ref"] <= y1)
            ]
            piv_v = sub.pivot_table(index=["t_years", "year_ref"], columns="variable", values="value", aggfunc="first").dropna(subset=[ch0, ch1]).sort_index()
            t_arr = np.asarray([float(idx[0]) for idx in piv_v.index], dtype=np.float64)
            dt = np.diff(t_arr) if len(t_arr) >= 2 else np.array([], dtype=np.float64)
            mean_dt = float(np.mean(dt)) if len(dt) else 0.0
            max_gap = float(np.max(dt)) if len(dt) else 0.0
            if len(t_arr) >= 4 and mean_dt > 1.0 + 1e-6:
                all_vdem_mean_dt_gt1.append(
                    {
                        "spell_id": sp["spell_id"],
                        "regime_rule": sp["regime_rule"],
                        "country_iso3": iso,
                        "tensor_family": fam,
                        "years": f"{y0}-{y1}",
                        "n_obs": int(len(t_arr)),
                        "mean_dt": round(mean_dt, 8),
                        "max_gap_yr": round(max_gap, 4),
                        "verdict": sp["verdict"],
                        "channel_snr_methods": sp.get("channel_snr_methods"),
                        "cause": "leap_year_366_drift" if max_gap < 1.5 else "internal_gap_gt_1yr",
                    }
                )
        if sp.get("irt_level_se_only_flag") and fam != "VPARTY_ELECTION":
            non_vparty_irt_only_leaks.append(
                {
                    "spell_id": sp["spell_id"],
                    "regime_rule": sp["regime_rule"],
                    "country_iso3": sp["country_iso3"],
                    "tensor_family": fam,
                    "years": f"{sp['year_start']}-{sp['year_end']}",
                    "n_obs": sp["n_obs"],
                    "verdict": sp["verdict"],
                    "channel_snr_methods": sp.get("channel_snr_methods"),
                }
            )

    # 4. Microscopía de "mesetas zombi" y brecha optimista GSJS vs mean(se^2) en VDEM RC
    vdem_rc_spells = [
        s for s in spell_metrics
        if s["regime_rule"] == "RC" and s["tensor_family"] in {"VDEM_IDEOL", "VDEM_INST"}
    ]
    zombie_records: List[Dict[str, Any]] = []
    optimism_gaps_db: List[float] = []

    for sp in vdem_rc_spells:
        iso = sp["country_iso3"]
        fam = sp["tensor_family"]
        y0, y1 = int(sp["year_start"]), int(sp["year_end"])
        ch0, ch1 = ch_map[fam]
        sub = df_st[
            (df_st["country_iso3"] == iso)
            & (df_st["tensor_family"] == fam)
            & (df_st["year_ref"] >= y0)
            & (df_st["year_ref"] <= y1)
        ]
        piv_v = sub.pivot_table(index=["t_years", "year_ref"], columns="variable", values="value", aggfunc="first").dropna(subset=[ch0, ch1]).sort_index()
        piv_se = sub.pivot_table(index=["t_years", "year_ref"], columns="variable", values="se", aggfunc="first").reindex(piv_v.index)
        t_arr = np.asarray([float(idx[0]) for idx in piv_v.index], dtype=np.float64)
        n = len(t_arr)
        span_yr = float(t_arr[-1] - t_arr[0]) if n >= 2 else 0.0
        tier_m1 = m1_tier(n, span_yr, "annual")
        if tier_m1 == "RECHAZADO":
            continue

        ch_stats: Dict[str, Any] = {}
        max_flat_sp = 0.0
        any_deg = False
        for ch in (ch0, ch1):
            x = piv_v[ch].to_numpy(dtype=np.float64)
            se = piv_se[ch].to_numpy(dtype=np.float64)
            fl = flatline_ratio(x)
            max_flat_sp = max(max_flat_sp, fl)
            var_tot = float(np.var(x, ddof=1))
            mean_se_sq = float(np.mean(se * se))
            var_gsjs = gsjs_var_noise(t_arr, x)
            snr_gsjs = (
                round(10.0 * math.log10(max(var_tot - var_gsjs, 1e-12) / max(var_gsjs, 1e-12)), 3)
                if var_gsjs is not None and var_tot > 1e-12 and not (fl >= 0.95)
                else None
            )
            snr_se = (
                round(10.0 * math.log10(max(var_tot, 1e-12) / max(mean_se_sq, 1e-12)), 3)
                if var_tot > 1e-12 and mean_se_sq > 0
                else None
            )
            gap_db = round(snr_gsjs - snr_se, 3) if (snr_gsjs is not None and snr_se is not None) else None
            if gap_db is not None:
                optimism_gaps_db.append(gap_db)
            is_deg = bool(var_tot <= 1e-12 or fl >= 0.95)
            any_deg = any_deg or is_deg
            ch_stats[ch] = {
                "flatline_ratio": round(fl, 4),
                "var_total": round(var_tot, 6),
                "var_gsjs": round(var_gsjs, 6) if var_gsjs is not None else None,
                "mean_se_sq": round(mean_se_sq, 6),
                "snr_gsjs_db": snr_gsjs,
                "snr_se_db": snr_se,
                "optimism_gap_db": gap_db,
                "is_zombie_plateau_050_095": bool(0.50 <= fl < 0.95),
                "is_degenerate": is_deg,
            }

        if 0.50 <= max_flat_sp < 0.95 or any_deg:
            zombie_records.append(
                {
                    "spell_id": sp["spell_id"],
                    "country_iso3": iso,
                    "tensor_family": fam,
                    "years": f"{y0}-{y1}",
                    "n_obs": n,
                    "live_v11_verdict": sp["verdict"],
                    "max_flatline_ratio": round(max_flat_sp, 4),
                    "channels": ch_stats,
                }
            )

    # 5. Auditoría de truncamiento pre-1900 en V-Dem raw (SOLO banderas de presencia/RC; cero valores direccionales)
    vdem_raw_path = root / "data" / "raw" / "vdem" / "vdem.RData"
    vd_full = list(pyreadr.read_r(str(vdem_raw_path)).values())[0]
    cols_keep = ["country_text_id", "year", "v2x_regime", "v2x_polyarchy", "e_lexical_index", "v2clstown", "v2dlunivl", "v2cacamps"]
    vd_sub = vd_full[vd_full["country_text_id"].isin(ALL_48_SET)][cols_keep].copy()
    del vd_full

    vd_sub["year_int"] = vd_sub["year"].astype(int)
    vd_sub["has_v2clstown"] = vd_sub["v2clstown"].notna()
    vd_sub["has_v2dlunivl"] = vd_sub["v2dlunivl"].notna()
    vd_sub["has_v2cacamps"] = vd_sub["v2cacamps"].notna()
    vd_sub["rc_ok"] = False
    ge1900 = vd_sub["year_int"] >= 1900
    lt1900 = vd_sub["year_int"] < 1900
    vd_sub.loc[ge1900, "rc_ok"] = (vd_sub.loc[ge1900, "v2x_regime"] >= 1.0) & (vd_sub.loc[ge1900, "v2x_polyarchy"] >= 0.25)
    vd_sub.loc[lt1900, "rc_ok"] = (vd_sub.loc[lt1900, "e_lexical_index"] >= 3.0) & (vd_sub.loc[lt1900, "v2x_polyarchy"] >= 0.25)
    vd_sub["rc_ok"] = vd_sub["rc_ok"].fillna(False)

    rc_map: Dict[Tuple[str, int], bool] = {
        (str(r.country_text_id), int(r.year_int)): bool(r.rc_ok)
        for r in vd_sub[["country_text_id", "year_int", "rc_ok"]].itertuples(index=False)
    }

    pre1900 = vd_sub[vd_sub["year_int"] < 1900].sort_values(["country_text_id", "year_int"])
    pre1900_rc = pre1900[pre1900["rc_ok"]]
    pre1900_rc_spells_ge25: List[Dict[str, Any]] = []
    for iso, grp in pre1900.groupby("country_text_id"):
        yrs_g = grp["year_int"].tolist()
        oks_g = grp["rc_ok"].tolist()
        for s_y, e_y, cnt in _extract_contiguous_true_runs(yrs_g, oks_g):
            if (e_y - s_y) >= 25 and cnt >= 10:
                sub_run = grp[(grp["year_int"] >= s_y) & (grp["year_int"] <= e_y)]
                pre1900_rc_spells_ge25.append(
                    {
                        "country_iso3": str(iso),
                        "year_start": int(s_y),
                        "year_end": int(e_y),
                        "n_obs": int(cnt),
                        "span_yr": int(e_y - s_y),
                        "has_v2clstown_n": int(sub_run["has_v2clstown"].sum()),
                        "has_v2dlunivl_n": int(sub_run["has_v2dlunivl"].sum()),
                        "has_v2cacamps_n": int(sub_run["has_v2cacamps"].sum()),
                    }
                )

    pre1900_audit = {
        "total_country_years_lt1900_48": int(len(pre1900)),
        "rc_eligible_country_years_lt1900": int(len(pre1900_rc)),
        "rc_eligible_with_v2clstown": int(pre1900_rc["has_v2clstown"].sum()),
        "rc_eligible_with_v2dlunivl": int(pre1900_rc["has_v2dlunivl"].sum()),
        "rc_eligible_with_v2cacamps": int(pre1900_rc["has_v2cacamps"].sum()),
        "rc_eligible_with_all_three_vdem_ideol": int(
            (pre1900_rc["has_v2clstown"] & pre1900_rc["has_v2dlunivl"] & pre1900_rc["has_v2cacamps"]).sum()
        ),
        "countries_with_rc_spell_ge25yr_pre1900": sorted({r["country_iso3"] for r in pre1900_rc_spells_ge25}),
        "rc_spells_ge25yr_pre1900_details": pre1900_rc_spells_ge25,
    }
    del vd_sub

    # 6. Auditoría historiográfica de cortes RC vs R2 en los 48 países
    spells_by_iso_fam: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
    for sp in spell_metrics:
        spells_by_iso_fam[(sp["country_iso3"], sp["tensor_family"], sp["regime_rule"])].append(sp)

    country_spell_inventory_48: Dict[str, Any] = {}
    for iso in sorted(ALL_48):
        rc_inst = sorted(spells_by_iso_fam[(iso, "VDEM_INST", "RC")], key=lambda x: x["year_start"])
        r2_inst = sorted(spells_by_iso_fam[(iso, "VDEM_INST", "R2")], key=lambda x: x["year_start"])
        rc_ideol = sorted(spells_by_iso_fam[(iso, "VDEM_IDEOL", "RC")], key=lambda x: x["year_start"])
        rc_pg = sorted(spells_by_iso_fam[(iso, "PARLGOV_COMPETITION", "RC")], key=lambda x: x["year_start"])
        country_spell_inventory_48[iso] = {
            "block": BLOCK_BY_ISO[iso],
            "vdem_inst_rc": [
                {"spell_id": x["spell_id"], "years": f"{x['year_start']}-{x['year_end']}", "n": x["n_obs"], "verdict": x["verdict"]}
                for x in rc_inst
            ],
            "vdem_inst_r2": [
                {"spell_id": x["spell_id"], "years": f"{x['year_start']}-{x['year_end']}", "n": x["n_obs"], "verdict": x["verdict"]}
                for x in r2_inst
            ],
            "vdem_ideol_rc": [
                {"spell_id": x["spell_id"], "years": f"{x['year_start']}-{x['year_end']}", "n": x["n_obs"], "verdict": x["verdict"]}
                for x in rc_ideol
            ],
            "parlgov_rc": [
                {"spell_id": x["spell_id"], "years": f"{x['year_start']}-{x['year_end']}", "n": x["n_obs"], "verdict": x["verdict"]}
                for x in rc_pg
            ],
        }

    benchmarks = [
        ("ESP", "Guerra Civil y Franquismo (1939-1976)", 1939, 1976),
        ("COL", "Violencia/Rojas Pinilla (1949-1957)", 1949, 1957),
        ("COL", "Frente Nacional (1958-1974)", 1958, 1974),
        ("CHL", "Dictadura militar Pinochet (1973-1989)", 1973, 1989),
        ("ARG", "Proceso de Reorganización Nacional (1976-1982)", 1976, 1982),
        ("URY", "Dictadura cívico-militar (1973-1984)", 1973, 1984),
        ("BRA", "Régimen militar (1964-1984)", 1964, 1984),
        ("PER", "Velasco/Morales Bermúdez (1968-1979)", 1968, 1979),
        ("PER", "Autogolpe Fujimori (1992-2000)", 1992, 2000),
        ("VEN", "Pérez Jiménez (1948-1957)", 1948, 1957),
        ("VEN", "Erosión autocrática siglo XXI (>=2016)", 2016, 2025),
        ("CRI", "Guerra Civil 1948-1949", 1948, 1949),
        ("DEU", "Régimen Nazi y ocupación aliada (1933-1948)", 1933, 1948),
        ("ITA", "Régimen Fascista y WWII (1922-1945)", 1922, 1945),
        ("GRC", "Dictadura de los Coroneles (1967-1973)", 1967, 1973),
        ("PRT", "Estado Novo Salazar-Caetano (1926-1974)", 1926, 1974),
        ("NLD", "Ocupación alemana WWII (1940-1944)", 1940, 1944),
        ("POL", "República Popular Comunista (1948-1988)", 1948, 1988),
        ("HUN", "Era comunista y deriva reciente (1949-1989)", 1949, 1989),
        ("MEX", "Hegemonía PRI pre-transición (1930-1993)", 1930, 1993),
    ]
    hist_checks: List[Dict[str, Any]] = []
    for iso, label, b_start, b_end in benchmarks:
        rc_list = country_spell_inventory_48[iso]["vdem_inst_rc"]
        r2_list = country_spell_inventory_48[iso]["vdem_inst_r2"]
        rc_in_gap = 0
        for s in rc_list:
            y0, y1 = map(int, s["years"].split("-"))
            ov0, ov1 = max(y0, b_start), min(y1, b_end)
            if ov1 >= ov0:
                rc_in_gap += ov1 - ov0 + 1
        r2_in_gap = 0
        for s in r2_list:
            y0, y1 = map(int, s["years"].split("-"))
            ov0, ov1 = max(y0, b_start), min(y1, b_end)
            if ov1 >= ov0:
                r2_in_gap += ov1 - ov0 + 1
        hist_checks.append(
            {
                "country_iso3": iso,
                "historical_event": label,
                "window": f"{b_start}-{b_end}",
                "window_years": b_end - b_start + 1,
                "rc_years_admitted_inside_window": int(rc_in_gap),
                "r2_years_admitted_inside_window": int(r2_in_gap),
                "rc_cut_clean": bool(rc_in_gap == 0),
                "rc_spells_all": [s["years"] for s in rc_list],
                "r2_spells_all": [s["years"] for s in r2_list],
            }
        )

    # 7. Chequeo forense #2: Validez Convergente y Auditoría de Override DPI (`CORROBORATED_ORDINAL_DPI`)
    conv_rows = audit_v11["convergence_summary"]["all_rows"]
    conv_modes = Counter(
        f"{r['source_id']}|{r.get('matched_peer_id')}|{r['convergence_status']}|{r['validation_mode']}"
        for r in conv_rows
    )
    dpi_corrob_rows = [r for r in conv_rows if r.get("validation_mode") == "CORROBORATED_ORDINAL_DPI"]
    dpi_subthresh_rows = [r for r in conv_rows if r.get("validation_mode") == "ORDINAL_CORROBORATION_SUBTHRESHOLD"]

    # Detectar si algún país con conflicto severo continuo (r <= -0.35 entre V-Dem y V-Party) fue elevado por DPI
    by_iso_source = {(r["country_iso3"], r["source_id"]): r for r in conv_rows}
    dpi_override_conflicts: List[Dict[str, Any]] = []
    for r in dpi_corrob_rows:
        iso = r["country_iso3"]
        counterpart_src = "vdem_annual" if r["source_id"] == "vparty_election" else "vparty_election"
        cp_row = by_iso_source.get((iso, counterpart_src))
        is_severe_override = bool(
            cp_row is not None
            and cp_row.get("convergence_status") == "CONSTRUCT_FAILED"
            and cp_row.get("pearson_r") is not None
            and float(cp_row["pearson_r"]) <= -0.35
        )
        dpi_override_conflicts.append(
            {
                "country_iso3": iso,
                "target_source": r["source_id"],
                "dpi_n_overlap": r["n_overlap"],
                "dpi_pearson_r": r["pearson_r"],
                "counterpart_source": counterpart_src,
                "counterpart_status": cp_row.get("convergence_status") if cp_row else None,
                "counterpart_matched_peer": cp_row.get("matched_peer_id") if cp_row else None,
                "counterpart_pearson_r": cp_row.get("pearson_r") if cp_row else None,
                "counterpart_n_overlap": cp_row.get("n_overlap") if cp_row else None,
                "overrides_continuous_severe_inversion": is_severe_override,
            }
        )

    # Unir todos los pares únicos por país donde vdem_annual y vparty_election fueron contrastados
    vd_vp_by_iso: Dict[str, Tuple[int, float]] = {}
    for r in conv_rows:
        if r["source_id"] == "vdem_annual" and r.get("matched_peer_id") == "vparty_election" and r.get("pearson_r") is not None:
            vd_vp_by_iso[r["country_iso3"]] = (int(r["n_overlap"]), float(r["pearson_r"]))
    for r in conv_rows:
        if r["source_id"] == "vparty_election" and r.get("matched_peer_id") == "vdem_annual" and r.get("pearson_r") is not None:
            vd_vp_by_iso.setdefault(r["country_iso3"], (int(r["n_overlap"]), float(r["pearson_r"])))
    vd_vp_r = [val[1] for val in vd_vp_by_iso.values()]
    construct_failed_non_static = [
        {
            "country_iso3": r["country_iso3"],
            "source_id": r["source_id"],
            "matched_peer_id": r["matched_peer_id"],
            "n_overlap": r["n_overlap"],
            "pearson_r": r["pearson_r"],
            "electoral_peer_status": r["electoral_peer_status"],
        }
        for r in conv_rows
        if r["convergence_status"] == "CONSTRUCT_FAILED" and r["validation_mode"] != "STATIC_PARTY_PROHIBITED"
    ]
    low_conv_non_failed = [
        {
            "country_iso3": iso,
            "n_overlap": n_ov,
            "pearson_r": r_val,
            "block": BLOCK_BY_ISO.get(iso),
            "vdem_annual_status": by_iso_source.get((iso, "vdem_annual"), {}).get("convergence_status"),
            "vdem_annual_mode": by_iso_source.get((iso, "vdem_annual"), {}).get("validation_mode"),
        }
        for iso, (n_ov, r_val) in vd_vp_by_iso.items()
        if -0.35 < r_val < 0.25
    ]

    license_counts = Counter()
    for src in raw_manifest.get("sources", []):
        license_counts[f"{src['status']}:{src.get('group_id')}"] += 1

    payload = {
        "sync_status": sync_status,
        "canonical_census_v1_1": {
            "total_npz_tensors_loaded": len(tensor_metas),
            "missing_npz_paths_count": len(missing_npz_paths),
            "missing_npz_paths": missing_npz_paths,
            "s1_dev_tensors_n": len(s1_dev_details),
            "s1_dev_tensors_metadata": sorted(s1_dev_details, key=lambda x: str(x["spell_id"])),
            "counts_by_rule_family_agg_split_verdict": dict(sorted(census_by_group.items())),
            "m1_m6_structural_distributions_rc_by_family": m_dist_by_fam,
        },
        "irt_level_se_only_leak_audit": {
            "total_spells_with_irt_level_se_only_flag_rc": sum(
                1 for s in spell_metrics if s["regime_rule"] == "RC" and s.get("irt_level_se_only_flag")
            ),
            "total_spells_with_irt_level_se_only_flag_all_rules": sum(
                1 for s in spell_metrics if s.get("irt_level_se_only_flag")
            ),
            "non_vparty_spells_leaked_to_irt_level_se_only": non_vparty_irt_only_leaks,
            "all_vdem_spells_with_mean_dt_gt_1_plus_1e6": all_vdem_mean_dt_gt1,
        },
        "zombie_plateaus_and_gsjs_audit_vdem_rc": {
            "total_rc_spells_evaluated": len(vdem_rc_spells),
            "zombie_plateau_or_degenerate_full_spells_count": len(zombie_records),
            "zombie_plateau_or_degenerate_full_spells": zombie_records,
            "gsjs_vs_se_optimism_gap_db_quantiles": _summarize_quantiles(optimism_gaps_db),
            "m5_v11_summary_from_gate1": audit_v11.get("m5_v11_summary"),
        },
        "pre1900_vdem_truncation": pre1900_audit,
        "historiographical_rc_vs_r2_audit": {
            "canonical_benchmarks": hist_checks,
            "country_spell_inventory_48": country_spell_inventory_48,
        },
        "convergence_audit_v1_1": {
            "total_rows": len(conv_rows),
            "status_counts": {
                "CONVERGENT_VALIDATED": audit_v11["convergence_summary"]["CONVERGENT_VALIDATED"],
                "SINGLE_ELECTORAL_SOURCE": audit_v11["convergence_summary"]["SINGLE_ELECTORAL_SOURCE"],
                "CONSTRUCT_FAILED": audit_v11["convergence_summary"]["CONSTRUCT_FAILED"],
            },
            "electoral_peer_mode_count": sum(1 for r in conv_rows if r.get("validation_mode") == "ELECTORAL_PEER"),
            "breakdown_by_source_peer_status_mode": dict(sorted(conv_modes.items())),
            "corroborated_ordinal_dpi_audit": dpi_override_conflicts,
            "ordinal_corroboration_subthreshold": [
                {
                    "country_iso3": r["country_iso3"],
                    "source_id": r["source_id"],
                    "matched_peer_id": r["matched_peer_id"],
                    "n_overlap": r["n_overlap"],
                    "pearson_r": r["pearson_r"],
                }
                for r in dpi_subthresh_rows
            ],
            "vparty_vs_vdem_r_quantiles_40": _summarize_quantiles(vd_vp_r),
            "vparty_vs_vdem_ge_0_50_count": sum(1 for r in vd_vp_r if r >= 0.50),
            "vparty_vs_vdem_lt_0_count": sum(1 for r in vd_vp_r if r < 0.0),
            "construct_failed_non_static": construct_failed_non_static,
            "low_convergence_vparty_vdem_lt_0_25": sorted(low_conv_non_failed, key=lambda x: x["pearson_r"]),
        },
        "raw_source_status_summary": dict(license_counts),
    }
    return payload, rc_map


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    out_dir = root / "reports" / "data_steward" / "artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)

    level1_payload, rc_map = audit_gate1_v1_1_level1(root)
    dpi_payload = audit_dpi2023(root, rc_map)
    mood_payload = audit_mood5224(root)

    sha_l1 = write_strict_json(out_dir / "level1_structural_audit_v1_1.json", level1_payload)
    sha_dpi = write_strict_json(out_dir / "preaudit_dpi2023.json", dpi_payload)
    sha_mood = write_strict_json(out_dir / "preaudit_mood5224.json", mood_payload)

    manifest = {
        "generated_at_utc": dt_mod.datetime.now(dt_mod.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script_relpath": "reports/data_steward/scripts/run_level1_audit.py",
        "script_sha256": sha256_file(Path(__file__).resolve()),
        "gate1_audited_version": "v1.1",
        "quarantine_policy": "STRICT_LEVEL1_STRUCTURAL_ONLY_EXCEPT_USA_S1_DEV_SANITY_CHECKS",
        "artifacts": {
            "level1_structural_audit_v1_1.json": sha_l1,
            "preaudit_dpi2023.json": sha_dpi,
            "preaudit_mood5224.json": sha_mood,
        },
    }
    write_strict_json(out_dir / "audit_run_manifest.json", manifest)
    print("OK: Gate 1 v1.1 Level 1 audit & manual pre-audits written to", out_dir.as_posix())


if __name__ == "__main__":
    main()
