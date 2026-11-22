"""
Auditoría Forense y Minería Local para el Laboratorio Insignia EE. UU. (PoliTopus v1.1 -> v1.2)
==================================================================================================
Proyecto: PoliTopus — Data Steward Independiente
Reglas estrictas de cuarentena y aislamiento:
  - Solo escribe en `reports/data_steward/artifacts/usa_gold_lab_audit_v1_1.json`.
  - Análisis sustantivo (correlaciones, medias, IQRs, quiralidad L_z, trayectorias):
    restringido EXCLUSIVAMENTE a `S1_DEV` (`{USA, GBR, CRI, SWE, NLD, DEU}` en `<= 1995`,
    comparativa posguerra `1945–1995`). Guardado por aserciones explícitas en código.
  - Auditoría estructural Nivel 1 (permitida en 48 países y rango completo):
    exclusivamente conteos, años min/max, tasas de valores no nulos, `Flatline_Ratio`
    y lectura de diagnósticos precalculados de `Gate 1`. Prohibido calcular espectros,
    correlaciones direccionales, ciclos ni trayectorias fuera de `S1_DEV`.
"""

from __future__ import annotations

import datetime as dt_mod
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import pyreadr

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = PROJECT_ROOT / "reports" / "data_steward" / "artifacts"
S1_DEV_ISOS = ("USA", "GBR", "CRI", "SWE", "NLD", "DEU")
S1_DEV_SET = set(S1_DEV_ISOS)
S1_DEV_YEAR_MIN = 1945
S1_DEV_YEAR_MAX = 1995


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
        return 0.0 if v == 0.0 else v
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


def _assert_s1_dev_scope(isos: pd.Series | np.ndarray, years: pd.Series | np.ndarray, *, allow_pre1945_usa: bool = False) -> None:
    """Guardarraíl activo: bloquea cualquier cálculo sustantivo fuera de S1_DEV o > 1995."""
    iso_vals = {str(x) for x in isos}
    bad_isos = iso_vals - S1_DEV_SET
    if bad_isos:
        raise RuntimeError(f"QuarantineViolation: ISO fuera de S1_DEV en análisis sustantivo: {sorted(bad_isos)}")
    yr_vals = np.asarray(years, dtype=np.int64)
    if np.any(yr_vals > S1_DEV_YEAR_MAX):
        raise RuntimeError(f"QuarantineViolation: año > {S1_DEV_YEAR_MAX} ({int(yr_vals.max())}) en análisis sustantivo.")
    if not allow_pre1945_usa and np.any(yr_vals < S1_DEV_YEAR_MIN):
        raise RuntimeError(f"QuarantineViolation: año < {S1_DEV_YEAR_MIN} ({int(yr_vals.min())}) fuera de ventana posguerra.")


def _pearson(x: np.ndarray, y: np.ndarray) -> Optional[float]:
    if len(x) < 2 or len(y) != len(x):
        return None
    xc = np.asarray(x, dtype=np.float64) - float(np.mean(x))
    yc = np.asarray(y, dtype=np.float64) - float(np.mean(y))
    den = math.sqrt(float(np.dot(xc, xc) * np.dot(yc, yc)))
    return 0.0 if den <= 1e-15 else float(np.dot(xc, yc) / den)


def _compute_2d_chirality(x_vals: np.ndarray, y_vals: np.ndarray) -> Dict[str, Any]:
    """Calcula L_z estandarizado entre dos canales x(t), y(t) sobre puntos ordenados en tiempo."""
    x = np.asarray(x_vals, dtype=np.float64)
    y = np.asarray(y_vals, dtype=np.float64)
    zx = (x - float(np.mean(x))) / max(float(np.std(x, ddof=1)), 1e-12)
    zy = (y - float(np.mean(y))) / max(float(np.std(y, ddof=1)), 1e-12)
    lz_steps = zx[:-1] * zy[1:] - zy[:-1] * zx[1:]
    pos_n = int(np.sum(lz_steps > 0.0))
    neg_n = int(np.sum(lz_steps < 0.0))
    total_lz = float(np.sum(lz_steps))
    return {
        "n_steps": int(len(lz_steps)),
        "total_lz_sum": round(total_lz, 4),
        "signed_area_05_sum": round(0.5 * total_lz, 4),
        "mean_lz_per_step": round(float(np.mean(lz_steps)), 4),
        "frac_steps_ccw_pos": round(pos_n / max(len(lz_steps), 1), 4),
        "n_steps_ccw_pos": pos_n,
        "n_steps_cw_neg": neg_n,
        "dominant_sense": "Counter-clockwise (+Lz)" if total_lz > 0.0 else "Clockwise (-Lz)",
    }


def build_gate2c_usa_forensics() -> Dict[str, Any]:
    """Extrae diagnóstico forense exacto de Gate 2C sobre USA y las cotas espectrales/H1c."""
    cal_path = PROJECT_ROOT / "reports" / "gate2" / "s1dev_calibration.json"
    eda_path = ARTIFACTS_DIR / "eda_s1_dev_v1_1.json"
    cal = json.loads(cal_path.read_text(encoding="utf-8"))
    eda = json.loads(eda_path.read_text(encoding="utf-8"))

    cfg = cal["config"]
    min_cycles = float(cfg["gls_min_cycles_in_span"])
    min_nobs_wsindy = int(cfg["wsindy_min_nobs"])

    usa_summary: Dict[str, Any] = {}
    for t in cal["tensors"]:
        if t["country_iso3"] != "USA":
            continue
        span = float(t["year_end"] - t["year_start"])
        gls_max_period = span / min_cycles
        g = t["gsjs"]
        m = t["mean_se2"]
        usa_summary[t["tensor_id"]] = {
            "family": t["family"],
            "clock_type": t["clock_type"],
            "years": f"{t['year_start']}–{t['year_end']}",
            "span_yr": span,
            "n_obs": int(t["n_obs"]),
            "gls_max_testable_period_yr": round(gls_max_period, 4),
            "gsjs_primary_verdict": g["primary_verdict"],
            "mean_se2_primary_verdict": m["primary_verdict"],
            "dual_regime_concordant": bool(t["dual_regime_concordant"]),
            "pessimistic_not_robust_flag": bool(m["flags"].get("pessimistic_not_robust", False)),
            "gls_peak_period_yr": round(float(g["gls"]["peak_period_yr"]), 4),
            "gls_p_value": round(float(g["gls"]["p_value"]), 4),
            "wsindy_status": g["wsindy"]["status"],
            "wsindy_selected_library": g["wsindy"]["selected_library"],
            "wsindy_linear_period_yr": round(float(g["wsindy"]["linear_period_yr"]), 4),
            "wsindy_bag_prob_complex": round(float(g["wsindy"]["bag_prob_complex"]), 4),
            "wsindy_complex_recovered": bool(g["wsindy_complex_recovered"]),
            "period_ratio_gls_vs_ode": round(float(g["period_ratio_gls_vs_ode"]), 4),
            "geometry_conic": g["geometry"]["conic_type_conjugate"],
            "geometry_poincare": g["geometry"]["poincare_regime_conjugate"],
            "winding_turns_conjugate": round(float(g["geometry"]["winding_turns_conjugate"]), 4),
            "chirality_spline_p_value": round(float(g["geometry"]["chirality_2d_p_value"]), 4),
            "extremes_h1c": {
                "gamma_d2p_di2": g["extremes"]["gamma_d2p_di2"],
                "t_hac": g["extremes"]["t_hac"],
                "p_value": g["extremes"]["p_value"],
                "vertex_ic": g["extremes"]["vertex_ic"],
                "lind_mehlum_two_poles": g["extremes"]["lind_mehlum_two_poles"],
                "horseshoe_detected": g["extremes"]["horseshoe_detected"],
            },
            "below_wsindy_min_nobs": int(t["n_obs"]) < min_nobs_wsindy,
            "wsindy_exceeds_gls_horizon": float(g["wsindy"]["linear_period_yr"]) > gls_max_period,
        }

    kur = cal["kuramoto_panels"]
    return {
        "gate2_config_thresholds": {
            "gls_min_cycles_in_span": min_cycles,
            "wsindy_min_nobs": min_nobs_wsindy,
            "period_concordance_max_ratio": float(cfg["period_concordance_max_ratio"]),
            "gls_nyquist_factor": float(cfg["gls_nyquist_factor"]),
            "min_r_cycles_for_detection": float(cfg["min_r_cycles_for_detection"]),
            "max_testable_period_42yr_span": round(42.0 / min_cycles, 4),
            "max_testable_period_50yr_span": round(50.0 / min_cycles, 4),
        },
        "usa_tensors_gate2c": usa_summary,
        "usa_thermostat_raw_phase_chirality_from_eda": eda["usa_thermostat_analysis"]["phase_chirality_standardized"],
        "kuramoto_s1dev_warning": {
            "vdem_ideol": {
                "m_countries": kur["VDEM_IDEOL"]["m_countries"],
                "r_geom_hilbert": kur["VDEM_IDEOL"]["r_mean_geometric"],
                "r_null_q95": kur["VDEM_IDEOL"]["r_null_q95"],
                "p_value_hilbert": kur["VDEM_IDEOL"]["p_value"],
                "r_wwz_sensitivity": kur["VDEM_IDEOL"]["r_mean_wwz_sensitivity"],
                "wwz_exceeds_q95": bool(kur["VDEM_IDEOL"]["r_mean_wwz_sensitivity"] > kur["VDEM_IDEOL"]["r_null_q95"]),
            },
            "vdem_inst": {
                "m_countries": kur["VDEM_INST"]["m_countries"],
                "r_geom_hilbert": kur["VDEM_INST"]["r_mean_geometric"],
                "r_null_q95": kur["VDEM_INST"]["r_null_q95"],
                "p_value_hilbert": kur["VDEM_INST"]["p_value"],
                "r_wwz_sensitivity": kur["VDEM_INST"]["r_mean_wwz_sensitivity"],
            },
        },
    }


def build_local_voteview_multidim_usa() -> Dict[str, Any]:
    """Audita cobertura estructural Nivel 1 (<=1995) y riqueza multidimensional S1_DEV de Voteview."""
    vv_path = PROJECT_ROOT / "data" / "raw" / "voteview" / "HSall_members.csv"
    parties_path = PROJECT_ROOT / "data" / "raw" / "voteview" / "HSall_parties.csv"
    vv = pd.read_csv(vv_path)
    vv["year_start"] = 1789 + 2 * (vv["congress"].astype(int) - 1)
    parties = pd.read_csv(parties_path)

    # Nivel 1 estructural (inventarios de cobertura solamente; <=1995 detallado, global solo rango total)
    pre96 = vv[vv["year_start"] <= S1_DEV_YEAR_MAX].copy()
    level1_cov: Dict[str, Any] = {
        "global_congress_range": [int(vv["congress"].min()), int(vv["congress"].max())],
        "global_member_rows": int(len(vv)),
        "global_party_summary_rows": int(len(parties)),
        "pre1996_by_chamber": {},
        "modern_dem_rep_pre1996_c35_c104": {},
    }
    for ch in ("House", "Senate", "President"):
        g = pre96[pre96["chamber"] == ch]
        level1_cov["pre1996_by_chamber"][ch] = {
            "n_congresses": int(g["congress"].nunique()),
            "min_congress": int(g["congress"].min()),
            "max_congress": int(g["congress"].max()),
            "year_start_min": int(g["year_start"].min()),
            "year_start_max": int(g["year_start"].max()),
            "rows": int(len(g)),
            "dim1_valid_congresses": int(g.dropna(subset=["nominate_dim1"])["congress"].nunique()),
            "dim2_valid_congresses": int(g.dropna(subset=["nominate_dim2"])["congress"].nunique()),
            "nokken_poole_dim1_valid_congresses": int(g.dropna(subset=["nokken_poole_dim1"])["congress"].nunique()),
        }
        g_mod = g[(g["congress"] >= 35) & (g["party_code"].isin([100, 200]))]
        if ch in ("House", "Senate"):
            level1_cov["modern_dem_rep_pre1996_c35_c104"][ch] = {
                "year_span": [1857, 1995],
                "n_congresses_with_both_parties": int(
                    sum(
                        1
                        for _, grp in g_mod.groupby("congress")
                        if (grp["party_code"] == 100).sum() >= 5 and (grp["party_code"] == 200).sum() >= 5
                    )
                ),
            }

    # Nivel 2 S1_DEV estricto (1945-1995, Congresos 79..104)
    s1 = pre96[(pre96["year_start"] >= S1_DEV_YEAR_MIN) & (pre96["year_start"] <= S1_DEV_YEAR_MAX)].copy()
    _assert_s1_dev_scope(pd.Series(["USA"] * len(s1)), s1["year_start"])

    # Presidencia en S1_DEV
    pres_df = (
        s1[s1["chamber"] == "President"][["congress", "year_start", "party_code", "bioname", "nominate_dim1", "nominate_dim2"]]
        .dropna(subset=["nominate_dim1"])
        .sort_values(["congress", "year_start"])
        .copy()
    )
    # 1 observación por congreso (en transición intra-congreso 79, 88, 93 tomar último titular vigente al cierre o primer titular — registramos lista completa y conteo por congreso)
    pres_by_c = (
        pres_df.groupby("congress", as_index=False)
        .last()
        .sort_values("congress")
    )
    p_codes = pres_by_c["party_code"].astype(int).to_numpy()
    p_turns = int(np.sum(p_codes[1:] != p_codes[:-1]))
    pres_summary = {
        "n_congresses": int(len(pres_by_c)),
        "dem_congresses_end": int(np.sum(p_codes == 100)),
        "rep_congresses_end": int(np.sum(p_codes == 200)),
        "party_turnovers_between_congresses": p_turns,
        "dim1_min": round(float(pres_df["nominate_dim1"].min()), 4),
        "dim1_max": round(float(pres_df["nominate_dim1"].max()), 4),
        "administrations_count": int(pres_df["bioname"].nunique()),
    }

    chambers_s1: Dict[str, Any] = {}
    for ch in ("House", "Senate"):
        sub = s1[(s1["chamber"] == ch) & (s1["party_code"].isin([100, 200]))].copy()
        recs: List[Dict[str, Any]] = []
        for c_num, grp in sorted(sub.groupby("congress")):
            yr = 1789 + 2 * (int(c_num) - 1)
            assert S1_DEV_YEAR_MIN <= yr <= S1_DEV_YEAR_MAX
            d1_d = grp[grp["party_code"] == 100]["nominate_dim1"].dropna().to_numpy(dtype=np.float64)
            d1_r = grp[grp["party_code"] == 200]["nominate_dim1"].dropna().to_numpy(dtype=np.float64)
            d2_d = grp[grp["party_code"] == 100]["nominate_dim2"].dropna().to_numpy(dtype=np.float64)
            d2_r = grp[grp["party_code"] == 200]["nominate_dim2"].dropna().to_numpy(dtype=np.float64)
            np1_d = grp[grp["party_code"] == 100]["nokken_poole_dim1"].dropna().to_numpy(dtype=np.float64)
            np1_r = grp[grp["party_code"] == 200]["nokken_poole_dim1"].dropna().to_numpy(dtype=np.float64)

            tot = float(len(d1_d) + len(d1_r))
            w_d, w_r = float(len(d1_d)) / tot, float(len(d1_r)) / tot
            center_d1 = float(w_d * np.median(d1_d) + w_r * np.median(d1_r))
            tot_np = float(len(np1_d) + len(np1_r))
            center_np1 = float((len(np1_d) * np.median(np1_d) + len(np1_r) * np.median(np1_r)) / tot_np)

            recs.append(
                {
                    "congress": int(c_num),
                    "year_start": int(yr),
                    "n_dem": int(len(d1_d)),
                    "n_rep": int(len(d1_r)),
                    "seat_margin_rep_minus_dem": round(float(len(d1_r) - len(d1_d)) / tot, 4),
                    "maj_party": "D" if len(d1_d) > len(d1_r) else ("R" if len(d1_r) > len(d1_d) else "TIE"),
                    "center_dim1": round(center_d1, 4),
                    "center_np1": round(center_np1, 4),
                    "center_dim2": round(float(w_d * np.median(d2_d) + w_r * np.median(d2_r)), 4),
                    "dem_median_dim1": round(float(np.median(d1_d)), 4),
                    "rep_median_dim1": round(float(np.median(d1_r)), 4),
                    "dem_p10_dim1": round(float(np.percentile(d1_d, 10)), 4),
                    "rep_p90_dim1": round(float(np.percentile(d1_r, 90)), 4),
                    "dem_iqr_dim1": round(float(np.percentile(d1_d, 75) - np.percentile(d1_d, 25)), 4),
                    "rep_iqr_dim1": round(float(np.percentile(d1_r, 75) - np.percentile(d1_r, 25)), 4),
                    "dem_median_dim2": round(float(np.median(d2_d)), 4),
                    "rep_median_dim2": round(float(np.median(d2_r)), 4),
                    "dem_iqr_dim2": round(float(np.percentile(d2_d, 75) - np.percentile(d2_d, 25)), 4),
                    "rep_iqr_dim2": round(float(np.percentile(d2_r, 75) - np.percentile(d2_r, 25)), 4),
                    "polarization_dim1": round(float(np.median(d1_r) - np.median(d1_d)), 4),
                }
            )
        dfc = pd.DataFrame(recs)
        chambers_s1[ch] = {
            "n_congresses": int(len(dfc)),
            "majority_counts": {str(k): int(v) for k, v in dfc["maj_party"].value_counts().to_dict().items()},
            "center_dim1_conservative_gt0_count": int((dfc["center_dim1"] > 0.0).sum()),
            "center_dim1_min": round(float(dfc["center_dim1"].min()), 4),
            "center_dim1_max": round(float(dfc["center_dim1"].max()), 4),
            "dem_median_dim1_1945_vs_1995": [float(dfc.iloc[0]["dem_median_dim1"]), float(dfc.iloc[-1]["dem_median_dim1"])],
            "rep_median_dim1_1945_vs_1995": [float(dfc.iloc[0]["rep_median_dim1"]), float(dfc.iloc[-1]["rep_median_dim1"])],
            "dem_p10_dim1_1945_vs_1995": [float(dfc.iloc[0]["dem_p10_dim1"]), float(dfc.iloc[-1]["dem_p10_dim1"])],
            "rep_p90_dim1_1945_vs_1995": [float(dfc.iloc[0]["rep_p90_dim1"]), float(dfc.iloc[-1]["rep_p90_dim1"])],
            "dem_iqr_dim2_1945_1965_1995": [
                float(dfc[dfc["year_start"] == 1945]["dem_iqr_dim2"].iloc[0]),
                float(dfc[dfc["year_start"] == 1965]["dem_iqr_dim2"].iloc[0]),
                float(dfc[dfc["year_start"] == 1995]["dem_iqr_dim2"].iloc[0]),
            ],
            "rep_iqr_dim2_1945_1965_1995": [
                float(dfc[dfc["year_start"] == 1945]["rep_iqr_dim2"].iloc[0]),
                float(dfc[dfc["year_start"] == 1965]["rep_iqr_dim2"].iloc[0]),
                float(dfc[dfc["year_start"] == 1995]["rep_iqr_dim2"].iloc[0]),
            ],
            "polarization_dim1_min_year": int(dfc.loc[dfc["polarization_dim1"].idxmin(), "year_start"]),
            "polarization_dim1_min": float(dfc["polarization_dim1"].min()),
            "polarization_dim1_max_year": int(dfc.loc[dfc["polarization_dim1"].idxmax(), "year_start"]),
            "polarization_dim1_max": float(dfc["polarization_dim1"].max()),
            "corr_center_dim1_vs_nokken_poole_dim1": round(float(dfc["center_dim1"].corr(dfc["center_np1"])), 4),
            "step_diff_std_dim1": round(float(dfc["center_dim1"].diff().std()), 4),
            "step_diff_std_np1": round(float(dfc["center_np1"].diff().std()), 4),
            "records_by_congress": recs,
        }

    return {
        "level1_structural_coverage": level1_cov,
        "s1_dev_1945_1995_presidency": pres_summary,
        "s1_dev_1945_1995_chambers": chambers_s1,
    }


def build_local_mood_and_exec_thermostat_s1dev(vv_out: Dict[str, Any]) -> Dict[str, Any]:
    """Evalúa resolución Annual/Quarterly de Mood5224 y el termostato ejecutivo/federal en <=1995."""
    mood_path = PROJECT_ROOT / "data" / "raw" / "manual" / "Mood5224.xlsx"
    raw_m = pd.read_excel(mood_path, sheet_name="Data", header=None)
    dpi_path = PROJECT_ROOT / "data" / "raw" / "manual" / "DPI2023.csv"
    dpi = pd.read_csv(dpi_path, low_memory=False)

    # Extraer series Mood estrictamente <= 1995
    ann_map: Dict[int, float] = {}
    q_rows: List[Tuple[int, int, float]] = []
    for i in range(len(raw_m)):
        ya = pd.to_numeric(raw_m.iat[i, 0], errors="coerce")
        va = pd.to_numeric(raw_m.iat[i, 1], errors="coerce")
        if pd.notna(ya) and 1945 <= int(ya) <= S1_DEV_YEAR_MAX and pd.notna(va):
            ann_map[int(ya)] = 50.0 - float(va)
        if raw_m.shape[1] >= 10:
            yq = pd.to_numeric(raw_m.iat[i, 7], errors="coerce")
            qq = pd.to_numeric(raw_m.iat[i, 8], errors="coerce")
            vq = pd.to_numeric(raw_m.iat[i, 9], errors="coerce")
            if pd.notna(yq) and 1945 <= int(yq) <= S1_DEV_YEAR_MAX and pd.notna(qq) and 1 <= int(qq) <= 4 and pd.notna(vq):
                q_rows.append((int(yq), int(qq), 50.0 - float(vq)))

    yrs_ann = sorted(ann_map.keys())
    _assert_s1_dev_scope(pd.Series(["USA"] * len(yrs_ann)), np.array(yrs_ann))
    q_yrs = np.array([r[0] for r in q_rows], dtype=np.int64)
    _assert_s1_dev_scope(pd.Series(["USA"] * len(q_yrs)), q_yrs)

    ann_arr = np.array([ann_map[y] for y in yrs_ann], dtype=np.float64)
    q_arr = np.array([r[2] for r in q_rows], dtype=np.float64)

    # Calendario Tipo A del Ejecutivo de EE. UU. (1952..1995) — sembrado desde 1933 (FDR):
    # Dem = -1 (1933-1952: años 1..20; 1961-1968; 1977-1980; 1993-1995); Rep = +1 (1953-1960; 1969-1976; 1981-1992)
    pres_party: Dict[int, int] = {}
    signed_tenure: Dict[int, int] = {}
    cur_p = -1
    cur_y = 19  # 1951 fue el año 19 de hegemonía Demócrata desde 1933
    for yr in range(1952, 1996):
        p = -1 if (yr <= 1952 or 1961 <= yr <= 1968 or 1977 <= yr <= 1980 or yr >= 1993) else 1
        if p == cur_p:
            cur_y += 1
        else:
            cur_p = p
            cur_y = 1
        pres_party[yr] = p
        signed_tenure[yr] = p * cur_y

    p_arr = np.array([pres_party[y] for y in yrs_ann], dtype=np.float64)
    st_arr = np.array([signed_tenure[y] for y in yrs_ann], dtype=np.float64)
    dm_fwd = np.diff(ann_arr)

    ccf_exec: List[Dict[str, Any]] = []
    for lag in (-6, -4, -3, -2, -1, 0, 1, 2, 3, 4, 6):
        if lag < 0:
            r_p = _pearson(p_arr[:lag], ann_arr[-lag:])
            r_s = _pearson(st_arr[:lag], ann_arr[-lag:])
            n_p = int(len(p_arr[:lag]))
            interp = "Presidencia lidera a Mood (reacción termostática)"
        elif lag > 0:
            r_p = _pearson(ann_arr[:-lag], p_arr[lag:])
            r_s = _pearson(ann_arr[:-lag], st_arr[lag:])
            n_p = int(len(ann_arr[:-lag]))
            interp = "Mood lidera a Presidencia (representación electoral)"
        else:
            r_p = _pearson(p_arr, ann_arr)
            r_s = _pearson(st_arr, ann_arr)
            n_p = int(len(ann_arr))
            interp = "Contemporáneo"
        ccf_exec.append(
            {
                "lag_years": int(lag),
                "n_pairs": n_p,
                "corr_pres_party_vs_mood": round(float(r_p), 4) if r_p is not None else None,
                "corr_signed_tenure_vs_mood": round(float(r_s), 4) if r_s is not None else None,
                "interpretation": interp,
            }
        )

    # Chequeo DPI2023 USA en S1_DEV (1975-1995)
    dpi["yr"] = dpi["year"].astype(str).str[:4].astype(int)
    dpi_usa = dpi[(dpi["ifs"] == "USA") & (dpi["yr"] >= 1975) & (dpi["yr"] <= S1_DEV_YEAR_MAX)].sort_values("yr")
    _assert_s1_dev_scope(dpi_usa["ifs"], dpi_usa["yr"])

    # Cruce bienal 1953..1995 (22 congresos) con supply federal compuesto Tipo B y margen escaños Tipo A
    vv = pd.read_csv(PROJECT_ROOT / "data" / "raw" / "voteview" / "HSall_members.csv")
    vv["yr_start"] = 1789 + 2 * (vv["congress"].astype(int) - 1)
    vv_s1 = vv[(vv["yr_start"] >= 1953) & (vv["yr_start"] <= 1995)].copy()
    _assert_s1_dev_scope(pd.Series(["USA"] * len(vv_s1)), vv_s1["yr_start"])

    house_recs = {r["congress"]: r for r in vv_out["s1_dev_1945_1995_chambers"]["House"]["records_by_congress"]}
    senate_recs = {r["congress"]: r for r in vv_out["s1_dev_1945_1995_chambers"]["Senate"]["records_by_congress"]}
    pres_first = (
        vv_s1[vv_s1["chamber"] == "President"][["congress", "nominate_dim1"]]
        .dropna()
        .groupby("congress")["nominate_dim1"]
        .mean()
        .to_dict()
    )

    raw_m_bi: Dict[int, float] = {}
    for i in range(len(raw_m)):
        fy = pd.to_numeric(raw_m.iat[i, 3], errors="coerce")
        ly = pd.to_numeric(raw_m.iat[i, 4], errors="coerce")
        vb = pd.to_numeric(raw_m.iat[i, 5], errors="coerce")
        if pd.notna(fy) and pd.notna(ly) and pd.notna(vb):
            fyi, lyi = int(fy), int(ly)
            if lyi == fyi + 1 and 1953 <= fyi <= 1995 and (fyi - 1789) % 2 == 0:
                raw_m_bi[fyi] = 50.0 - float(vb)

    bi_c = []
    bi_mood = []
    bi_fed = []
    bi_margin = []
    bi_ten = []
    for fy in sorted(raw_m_bi.keys()):
        c_num = (fy - 1789) // 2 + 1
        h = house_recs[c_num]
        s = senate_recs[c_num]
        p_d1 = float(pres_first[c_num])
        fed_supply = 0.50 * p_d1 + 0.25 * float(s["center_dim1"]) + 0.25 * float(h["center_dim1"])
        bi_c.append(c_num)
        bi_mood.append(raw_m_bi[fy])
        bi_fed.append(fed_supply)
        bi_margin.append(float(h["seat_margin_rep_minus_dem"]))
        bi_ten.append(float(signed_tenure[fy]))

    bi_mood_arr = np.asarray(bi_mood, dtype=np.float64)
    bi_fed_arr = np.asarray(bi_fed, dtype=np.float64)
    bi_margin_arr = np.asarray(bi_margin, dtype=np.float64)
    bi_ten_arr = np.asarray(bi_ten, dtype=np.float64)

    return {
        "mood_annual_s1dev": {
            "years": [int(yrs_ann[0]), int(yrs_ann[-1])],
            "n_obs": int(len(yrs_ann)),
            "n_unique": int(len({round(float(v), 6) for v in ann_arr})),
            "flatline_ratio": round(float(np.mean(np.abs(np.diff(ann_arr)) <= 1e-12)), 4),
            "passes_wsindy_min_nobs_28": len(yrs_ann) >= 28,
        },
        "mood_quarterly_s1dev": {
            "span": f"{q_rows[0][0]}Q{q_rows[0][1]}–{q_rows[-1][0]}Q{q_rows[-1][1]}",
            "n_obs": int(len(q_rows)),
            "n_unique": int(len({round(float(v), 6) for v in q_arr})),
            "flatline_ratio": round(float(np.mean(np.abs(np.diff(q_arr)) <= 1e-12)), 4),
            "passes_wsindy_min_nobs_28": len(q_rows) >= 28,
        },
        "dpi2023_usa_s1dev": {
            "years": [int(dpi_usa["yr"].min()), int(dpi_usa["yr"].max())],
            "n_rows": int(len(dpi_usa)),
            "allhouse_divided_gov_pct": round(float((dpi_usa["allhouse"] == 0).mean()), 4),
            "yrsoffc_max": int(dpi_usa["yrsoffc"].max()),
        },
        "annual_exec_thermostat_1952_1995": {
            "n_obs": int(len(yrs_ann)),
            "wlezien_corr_pres_party_vs_dmood_next": round(float(_pearson(p_arr[:-1], dm_fwd)), 4),
            "corr_signed_tenure_vs_dmood_next": round(float(_pearson(st_arr[:-1], dm_fwd)), 4),
            "ccf_presidency_vs_mood_lr": ccf_exec,
            "chirality_mood_vs_signed_tenure": _compute_2d_chirality(ann_arr, st_arr),
        },
        "biennial_multibranch_1953_1995": {
            "n_congresses": int(len(bi_c)),
            "chirality_mood_vs_federal_supply_dim1": _compute_2d_chirality(bi_mood_arr, bi_fed_arr),
            "chirality_mood_vs_house_seat_margin": _compute_2d_chirality(bi_mood_arr, bi_margin_arr),
            "chirality_mood_vs_signed_tenure": _compute_2d_chirality(bi_mood_arr, bi_ten_arr),
            "corr_lag0_mood_vs_fed_supply": round(float(_pearson(bi_mood_arr, bi_fed_arr)), 4),
            "corr_lag0_mood_vs_house_seat_margin": round(float(_pearson(bi_mood_arr, bi_margin_arr)), 4),
        },
    }


def build_local_vdem_mining_s1dev() -> Dict[str, Any]:
    """Inspección Nivel 1 de disponibilidad + flatlines en S1_DEV (1945–1995) para variables V-Dem."""
    vd = list(pyreadr.read_r(str(PROJECT_ROOT / "data" / "raw" / "vdem" / "vdem.RData")).values())[0]
    cb = list(pyreadr.read_r(str(PROJECT_ROOT / "data" / "raw" / "vdem" / "codebook.RData")).values())[0]

    vd_s1 = vd[(vd["country_text_id"].isin(S1_DEV_SET)) & (vd["year"] >= S1_DEV_YEAR_MIN) & (vd["year"] <= S1_DEV_YEAR_MAX)].copy()
    vd_s1 = vd_s1.sort_values(["country_text_id", "year"])
    # Solo calculamos tasas de flatline en S1_DEV (permitido estructural/M3) y metadatos de cobertura global Nivel 1
    candidate_tags = [
        # Ideología, polarización y cultura
        "v2clstown", "v2dlunivl", "v2cacamps", "v2smpolsoc", "v2smpolhate", "v2caviol",
        "v2caautmob", "v2cademmob", "v2clrelig", "v2clgencl", "v2clacjstw", "v2clacjstm",
        # Deliberación y exclusión
        "v2dlconslt", "v2dlencmps", "v2dlengage", "v2dlreason", "v2dlcommon", "v2dlcountr",
        "v2xpe_exlsocgr", "v2xpe_exlecon", "v2xpe_exlpol", "v2xpe_exlgender",
        # Controles institucionales y accountability compuestos
        "v2xlg_legcon", "v2x_jucon", "v2x_polyarchy", "v2x_libdem", "v2x_egaldem",
        "v2x_delibdem", "v2x_partipdem", "v2x_civlib", "v2x_cspart", "v2x_gender",
        "v2x_accountability", "v2x_horacc", "v2x_diagacc", "v2x_veracc",
        # Stocks acumulados (para advertir contra uso cinemático)
        "v2x_polyarchy_stock", "v2x_libdem_stock", "v2x_egaldem_stock",
    ]

    results: List[Dict[str, Any]] = []
    for tag in candidate_tags:
        if tag not in vd.columns:
            continue
        nonnull_all = vd.dropna(subset=[tag])
        min_yr = int(nonnull_all["year"].min()) if len(nonnull_all) else None
        max_yr = int(nonnull_all["year"].max()) if len(nonnull_all) else None
        usa_pre1900 = int(vd[(vd["country_text_id"] == "USA") & (vd["year"] < 1900)][tag].notna().sum())

        flats_by_iso: Dict[str, Optional[float]] = {}
        gbr_ok = False
        for iso in S1_DEV_ISOS:
            arr = vd_s1[vd_s1["country_text_id"] == iso][tag].dropna().to_numpy(dtype=np.float64)
            if len(arr) >= 6:
                fl = round(float(np.mean(np.abs(np.diff(arr)) <= 1e-12)), 4)
                sd = float(np.std(arr))
                flats_by_iso[iso] = fl
                if iso == "GBR" and sd > 1e-12 and fl < 0.95:
                    gbr_ok = True
            else:
                flats_by_iso[iso] = None

        valid_flats = [v for v in flats_by_iso.values() if v is not None]
        cb_hit = cb[cb["tag"] == tag]
        label = str(cb_hit["name"].iloc[0]) if len(cb_hit) else ""
        vartype = str(cb_hit["vartype"].iloc[0]) if len(cb_hit) and "vartype" in cb_hit.columns else ""
        results.append(
            {
                "tag": tag,
                "name": label,
                "vartype": vartype,
                "global_min_year": min_yr,
                "global_max_year": max_yr,
                "has_posterior_sd": f"{tag}_sd" in vd.columns,
                "usa_pre1900_n": usa_pre1900,
                "gbr_nondegenerate_s1dev": gbr_ok,
                "s1dev_median_flatline": round(float(np.median(valid_flats)), 4) if valid_flats else None,
                "s1dev_max_flatline": round(float(np.max(valid_flats)), 4) if valid_flats else None,
                "s1dev_flatline_by_iso": flats_by_iso,
            }
        )

    return {
        "vdem_total_rows": int(len(vd)),
        "vdem_total_cols": int(vd.shape[1]),
        "candidates": results,
    }


def build_level1_vparty_audit_and_s1dev_check() -> Dict[str, Any]:
    """Auditoría estructural Nivel 1 (48 países) de VPARTY_ELECTION + chequeo partidista S1_DEV."""
    vp = list(pyreadr.read_r(str(PROJECT_ROOT / "data" / "raw" / "vparty" / "vparty.RData")).values())[0]
    g1 = json.loads((PROJECT_ROOT / "reports" / "gate1_audit" / "gate1_data_audit.json").read_text(encoding="utf-8"))
    spm = json.loads((PROJECT_ROOT / "reports" / "gate1_audit" / "gate1_spell_metrics.json").read_text(encoding="utf-8"))
    stg = pd.read_parquet(PROJECT_ROOT / "data" / "staging" / "gate1_long.parquet")

    isos48 = sorted(stg["country_iso3"].unique())
    vp48 = vp[vp["country_text_id"].isin(isos48)].copy()

    # Cobertura de columnas clave (Nivel 1)
    key_cols = [
        "v2pavote", "v2paseatshare", "v2pariglef", "v2xpa_antiplural", "v2xpa_popul",
        "v2paculsup", "v2parelig", "v2paimmig", "v2palgbt", "v2paminor", "v2paviol",
    ]
    col_cov: Dict[str, Any] = {}
    for c in key_cols:
        sub = vp48.dropna(subset=[c])
        col_cov[c] = {
            "n_rows_48_countries": int(len(sub)),
            "countries_present": int(sub["country_text_id"].nunique()),
            "min_year": int(sub["year"].min()),
            "max_year": int(sub["year"].max()),
            "has_sd": f"{c}_sd" in vp.columns,
        }

    # Diagnósticos oficiales de Gate 1 para VPARTY_ELECTION (Nivel 1 estructural)
    spells = spm["spells"] if isinstance(spm, dict) and "spells" in spm else spm
    vp_rc = [s for s in spells if s.get("tensor_family") == "VPARTY_ELECTION" and s.get("regime_rule") == "RC"]
    by_v: Dict[str, int] = {}
    acc_spans: List[float] = []
    acc_nobs: List[int] = []
    for s in vp_rc:
        by_v[s["verdict"]] = by_v.get(s["verdict"], 0) + 1
        if s["verdict"] != "RECHAZADO":
            acc_spans.append(float(s["span_yr"]))
            acc_nobs.append(int(s["n_obs"]))

    vp_conv_rows = [r for r in g1["convergence_summary"]["all_rows"] if r.get("source_id") == "vparty_election"]
    conv_counts: Dict[str, int] = {}
    mode_counts: Dict[str, int] = {}
    failed_list = []
    for r in vp_conv_rows:
        st = r["convergence_status"]
        md = r["validation_mode"]
        conv_counts[st] = conv_counts.get(st, 0) + 1
        mode_counts[md] = mode_counts.get(md, 0) + 1
        if st == "CONSTRUCT_FAILED":
            failed_list.append({"iso3": r["country_iso3"], "pearson_r": r["pearson_r"], "n": r["n_overlap"], "peer": r["matched_peer_id"]})

    # Razón exacta por la cual VPARTY_ELECTION tiene 0 tensores en S1_DEV
    vp_stg_s1 = stg[
        (stg["tensor_family"] == "VPARTY_ELECTION")
        & (stg["country_iso3"].isin(S1_DEV_SET))
        & (stg["year_ref"] <= S1_DEV_YEAR_MAX)
        & (stg["variable"] == "vparty_lr_center")
    ].copy()
    _assert_s1_dev_scope(vp_stg_s1["country_iso3"], vp_stg_s1["year_ref"])
    s1_trunc_reasons: Dict[str, Any] = {}
    for iso, g in vp_stg_s1.groupby("country_iso3"):
        span = float(g["t_years"].max() - g["t_years"].min())
        s1_trunc_reasons[str(iso)] = {
            "n_obs_pre1996": int(len(g)),
            "span_yr_pre1996": round(span, 2),
            "years": [int(g["year_ref"].min()), int(g["year_ref"].max())],
            "passes_m1_panel_25yr": span >= 25.0 and len(g) >= 10,
        }

    # Nivel 2 S1_DEV (USA <= 1995 únicamente): variación interna de partidos en V-Party
    vp_usa_s1 = vp[(vp["country_text_id"] == "USA") & (vp["year"] <= S1_DEV_YEAR_MAX) & vp["v2pariglef"].notna()].copy()
    _assert_s1_dev_scope(vp_usa_s1["country_text_id"], vp_usa_s1["year"])
    party_diag: Dict[str, Any] = {}
    for pname, g in vp_usa_s1.groupby("v2pashname"):
        g_s = g.sort_values("year")
        cols_check = ["v2pariglef", "v2xpa_antiplural", "v2xpa_popul", "v2paculsup", "v2parelig", "v2paimmig", "v2palgbt"]
        d_party = {}
        for col in cols_check:
            arr = g_s[col].to_numpy(dtype=np.float64)
            d_party[col] = {
                "n_elections": int(len(arr)),
                "n_unique": int(len({round(float(x), 4) for x in arr})),
                "flatline_ratio": round(float(np.mean(np.abs(np.diff(arr)) <= 1e-12)), 4) if len(arr) > 1 else None,
                "min": round(float(np.min(arr)), 3),
                "max": round(float(np.max(arr)), 3),
            }
        party_diag[str(pname)] = d_party

    return {
        "level1_raw_two_speed_coverage": {
            "vparty_total_rows": int(len(vp)),
            "countries_in_48_universe": int(vp48["country_text_id"].nunique()),
            "countries_with_vote_or_seat_pre1970": int((vp48.groupby("country_text_id")["year"].min() < 1970).sum()),
            "by_variable": col_cov,
        },
        "level1_gate1_rc_spells": {
            "total_rc_spells": int(len(vp_rc)),
            "verdicts": by_v,
            "by_family_rc_official": g1["quality_summary"]["by_family_rc"]["VPARTY_ELECTION"],
            "accepted_median_span_yr": round(float(np.median(acc_spans)), 2) if acc_spans else None,
            "accepted_median_n_obs": int(np.median(acc_nobs)) if acc_nobs else None,
            "rejection_note": "Los 17 rechazos son democracias post-1985/1990 (o tramos PER) con Span < 25y o N < 10 al corte 2019.",
            "s1_dev_zero_tensors_cause": s1_trunc_reasons,
        },
        "level1_convergence_48_countries": {
            "total_evaluated_rows": int(len(vp_conv_rows)),
            "statuses": conv_counts,
            "validation_modes": mode_counts,
            "construct_failed": failed_list,
            "known_p0_hun_dpi_override_warning": "HUN vparty_election obtuvo CONVERGENT_VALIDATED vía CORROBORATED_ORDINAL_DPI (r=+0.5386, n=8) pese a mantener r=-0.7155 (n=8) contra vdem_annual.",
        },
        "s1dev_usa_party_level_1970_1994": party_diag,
    }


def main() -> None:
    gate2c = build_gate2c_usa_forensics()
    vv_out = build_local_voteview_multidim_usa()
    mood_exec = build_local_mood_and_exec_thermostat_s1dev(vv_out)
    vdem_mining = build_local_vdem_mining_s1dev()
    vparty_audit = build_level1_vparty_audit_and_s1dev_check()

    payload = {
        "generated_at_utc": dt_mod.datetime.now(dt_mod.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "quarantine_policy": {
            "substantive_scope": "S1_DEV ONLY (<= 1995, {USA, GBR, CRI, SWE, NLD, DEU}); 0 lecturas sustantivas a S2_OOS o 1996-2026.",
            "level1_structural_scope": "48 países: solo conteos, cobertura, Flatline_Ratio y métricas precalculadas de Gate 1.",
        },
        "gate2c_usa_forensics": gate2c,
        "local_voteview_multidim_usa": vv_out,
        "local_mood_and_exec_thermostat_s1dev": mood_exec,
        "local_vdem_mining_s1dev": vdem_mining,
        "level1_vparty_audit_and_s1dev_check": vparty_audit,
    }

    out_path = ARTIFACTS_DIR / "usa_gold_lab_audit_v1_1.json"
    out_sha = write_strict_json(out_path, payload)
    print(f"OK: {out_path.as_posix()} | sha256={out_sha[:16]}...")


if __name__ == "__main__":
    main()
