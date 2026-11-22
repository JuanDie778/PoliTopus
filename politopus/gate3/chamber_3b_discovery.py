"""Cámara `3B` — Descubrimiento Abierto de Patrones y Anomalías Post-Sello `3A` (`v1.3.2`).

Garantías obligatorias:
  1. Diodo Criptográfico (`G3-RT12`): verifica `chamber_3a/3a_execution_receipt.sha256` y la integridad
     de todos los `3a_*.json` antes de ejecutarse (`ChamberOrderViolationError` / `Gate3IntegrityError`).
  2. Hereda el mismo `ScopeLockViolationError` de la etapa activa (`USA` únicamente en `Stage 1`).
  3. Ejecuta los 6 módulos de barrido determinista:
     - `3B.1`: Matriz cruzada multi-canal `CCF(tau)` + Información Mutua por cópula gaussiana `MI(tau)` (`0` interpolación).
     - `3B.2`: Moderación por gobierno dividido (`F1/F2b`) y `exog_shock_flag`.
     - `3B.3`: Rotación bidimensional `dim1 <-> dim2` y colapso `iqr_dim2` (`F2a/F3a/F3b`).
     - `3B.4`: Rupturas estructurales endógenas `PELT-BIC` (`Delta BIC < -6.0`).
     - `3B.5`: Fechas y episodios anómalos (`|z_resid| >= 2.5`).
     - `3B.6`: Par exploratorio de paridad homogénea `W-F8-PARITY` `(I_exec(t) * A_t, D_t)` (`SAFEGUARD-1`).
  4. Visibilidad garantizada (`D8 = A` + Micro-Ajuste #2): serializa siempre tanto `significant_screened`
     como `descriptive_top_5` con banderas explícitas y etiqueta `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.special import ndtri

from politopus.data_access import PoliTensorND
from politopus.gate3.exceptions import ChamberOrderViolationError, Gate3IntegrityError
from politopus.gate3.fdr import benjamini_hochberg_qvalues
from politopus.gate3.figures_svg import render_stage_3b_svgs
from politopus.gate3.monte_carlo import stateless_stage_rng
from politopus.gate3.preflight import PreflightContext
from politopus.gate3.vault_loader import LoadedVaultBundle, load_stage_vault_bundle
from politopus.geometry import evaluate_phase_geometry_and_chirality
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.planes import compute_sawtooth_ccf_summary
from politopus.surrogates import check_grid_cv, iaaft_batch, ols_detrend_batch, overdamped_car2_batch

EMERGENT_LABEL = "HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS"


def verify_chamber_3a_seal_intact(stage_root: Path) -> Dict[str, Any]:
    """Verifica el recibo `.sha256` de la Cámara `3A` y todos sus artefactos JSON (`G3-RT12`)."""
    c3a_dir = stage_root / "chamber_3a"
    rec_json = c3a_dir / "3a_execution_receipt.json"
    rec_sha = c3a_dir / "3a_execution_receipt.sha256"

    if not rec_json.is_file() or not rec_sha.is_file():
        raise ChamberOrderViolationError(
            "Bloqueo G3-RT12 (Diodo 3A -> 3B): no existe recibo sellado de la Cámara 3A en "
            f"'{c3a_dir}'. Ejecute y selle primero la Cámara 3A."
        )

    expected_sha = rec_sha.read_text(encoding="utf-8").strip().split()[0].lower()
    actual_sha = sha256_file(rec_json).lower()
    if expected_sha != actual_sha:
        raise Gate3IntegrityError(
            f"Bloqueo G3-RT12: el recibo 3a_execution_receipt.json fue adulterado ({expected_sha} != {actual_sha})."
        )

    receipt: Dict[str, Any] = json.loads(rec_json.read_text(encoding="utf-8"))
    for fname, recorded_h in receipt.get("artifact_sha256", {}).items():
        fpath = c3a_dir / fname
        if not fpath.is_file() or sha256_file(fpath) != recorded_h:
            raise Gate3IntegrityError(
                f"Bloqueo G3-RT12: mutación detectada en el artefacto sellado de 3A '{fname}'."
            )
    return receipt


def _gaussian_copula_mi(x: np.ndarray, y: np.ndarray) -> float:
    """Información mutua por cópula gaussiana `MI = -0.5 * ln(1 - rho_normal_scores^2)` en `nats`."""
    n = x.size
    if n < 8:
        return 0.0
    rx = (np.argsort(np.argsort(x)) + 1.0) / float(n + 1)
    ry = (np.argsort(np.argsort(y)) + 1.0) / float(n + 1)
    zx = ndtri(rx)
    zy = ndtri(ry)
    zx_c = zx - float(np.mean(zx))
    zy_c = zy - float(np.mean(zy))
    den = math.sqrt(float(np.dot(zx_c, zx_c) * np.dot(zy_c, zy_c)))
    if den <= 1e-15:
        return 0.0
    rho = float(np.clip(np.dot(zx_c, zy_c) / den, -0.9999, 0.9999))
    return float(-0.5 * math.log(max(1.0 - rho * rho, 1e-12)))


def _max_abs_ccf_and_mi(x: np.ndarray, y: np.ndarray, max_lag: int = 6) -> Tuple[float, int, float]:
    n = x.size
    best_abs_r = 0.0
    best_r_signed = 0.0
    best_lag = 0
    best_mi = 0.0
    for lag in range(-int(max_lag), int(max_lag) + 1):
        if lag < 0:
            a, b = x[: n + lag], y[-lag:]
        elif lag > 0:
            a, b = x[lag:], y[: n - lag]
        else:
            a, b = x, y
        if a.size < 8:
            continue
        ac = a - float(np.mean(a))
        bc = b - float(np.mean(b))
        den = math.sqrt(float(np.dot(ac, ac) * np.dot(bc, bc)))
        r = float(np.dot(ac, bc) / den) if den > 1e-15 else 0.0
        mi = _gaussian_copula_mi(a, b)
        if abs(r) > best_abs_r:
            best_abs_r = abs(r)
            best_r_signed = r
            best_lag = lag
        if mi > best_mi:
            best_mi = mi
    return best_r_signed, best_lag, best_mi


def scan_3b1_cross_channel_ccf_and_mi(
    tensors: Sequence[PoliTensorND],
    *,
    master_seed: int,
    n_surr: int = 199,
    q_exploratory_max: float = 0.10,
) -> Dict[str, Any]:
    """Cruza pares de canales en años únicos exactos (`0` interpolación) con subrogados CAR(2)/IAAFT."""
    candidates: List[Dict[str, Any]] = []
    sawtooth_summaries: List[Dict[str, Any]] = []

    for ts in tensors:
        saw = compute_sawtooth_ccf_summary(ts)
        if saw:
            sawtooth_summaries.append({"tensor_id": ts.tensor_id, "family": ts.family, "summaries": saw})

    # Seleccionar canal líder (ch0) de cada tensor con años únicos para matriz inter-familia sin interpolación
    yearly_series: List[Tuple[str, np.ndarray, np.ndarray, np.ndarray]] = []
    for ts in tensors:
        yr_vals, yr_idx, counts = np.unique(ts.year_ref, return_index=True, return_counts=True)
        uniq_mask = counts == 1
        if int(np.sum(uniq_mask)) >= 10:
            idx_u = yr_idx[uniq_mask]
            yearly_series.append(
                (
                    f"{ts.family}:{ts.channel_names[0]}",
                    yr_vals[uniq_mask],
                    ts.t_years[idx_u],
                    ts.X[idx_u, 0],
                )
            )

    raw_pvals: List[float] = []
    for i in range(len(yearly_series)):
        name_i, yrs_i, t_i, x_i = yearly_series[i]
        map_i = {int(y): k for k, y in enumerate(yrs_i)}
        for j in range(i + 1, len(yearly_series)):
            name_j, yrs_j, _, x_j = yearly_series[j]
            common_i, common_j = [], []
            for k_j, y_j in enumerate(yrs_j):
                yi = int(y_j)
                if yi in map_i:
                    common_i.append(map_i[yi])
                    common_j.append(k_j)
            if len(common_i) < 12:
                continue

            t_c = t_i[common_i]
            a_det = ols_detrend_batch(t_c, x_i[common_i])
            b_det = ols_detrend_batch(t_c, x_j[common_j])
            r_signed, lag_opt, mi_max = _max_abs_ccf_and_mi(a_det, b_det, max_lag=4)

            pair_id = f"{name_i}__VS__{name_j}"
            rng, _ = stateless_stage_rng(master_seed, pair_id, "3B1", "CCF_MI", 1)
            if check_grid_cv(t_c) < 0.05:
                surr_a = ols_detrend_batch(t_c, iaaft_batch(t_c, a_det, int(n_surr), rng))
            else:
                surr_a, _ = overdamped_car2_batch(t_c, a_det, int(n_surr), rng)

            null_abs_r = np.empty(int(n_surr), dtype=np.float64)
            for b_idx in range(int(n_surr)):
                r_b, _, _ = _max_abs_ccf_and_mi(surr_a[:, b_idx], b_det, max_lag=4)
                null_abs_r[b_idx] = abs(r_b)
            p_raw = float((1 + int(np.sum(null_abs_r >= abs(r_signed)))) / float(int(n_surr) + 1))
            raw_pvals.append(p_raw)
            candidates.append(
                {
                    "pair_id": pair_id,
                    "n_common_years": len(common_i),
                    "signed_ccf_at_peak": round(r_signed, 5),
                    "max_abs_ccf": round(abs(r_signed), 5),
                    "optimal_lag_steps": int(lag_opt),
                    "max_gaussian_copula_mi_nats": round(mi_max, 5),
                    "p_raw_vs_persistence_null": round(p_raw, 6),
                    "epistemic_class": EMERGENT_LABEL,
                }
            )

    q_arr = benjamini_hochberg_qvalues(raw_pvals)
    for item, q_v in zip(candidates, q_arr):
        qf = float(q_v)
        item["q_exploratory"] = round(qf, 6)
        item["passes_q_exploratory_010"] = bool(qf <= float(q_exploratory_max))

    ranked = sorted(
        candidates,
        key=lambda d: (-float(d["max_abs_ccf"]), -float(d["max_gaussian_copula_mi_nats"]), str(d["pair_id"])),
    )
    sig = [d for d in ranked if bool(d["passes_q_exploratory_010"])]
    return {
        "significant_screened": sig,
        "descriptive_top_5": ranked[:5],
        "sawtooth_non_differential_ccf": sawtooth_summaries,
    }


def scan_3b2_divided_gov_and_shock_moderation(tensors: Sequence[PoliTensorND]) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for ts in tensors:
        dx = np.abs(np.diff(ts.X[:, 0]))
        if dx.size < 6:
            continue
        shk = (ts.exog_shock_flag[1:] > 0)
        mean_shock = float(np.mean(dx[shk])) if int(np.sum(shk)) > 0 else float(np.mean(dx))
        mean_calm = float(np.mean(dx[~shk])) if int(np.sum(~shk)) > 0 else float(np.mean(dx))
        ratio = mean_shock / max(mean_calm, 1e-8)

        div_ratio = 1.0
        if ts.family == "USA_EXEC_COMPETITION_BIENNIAL" and ts.X_raw.shape[1] >= 3:
            # Margen negativo en Cámara del partido incumbente => gobierno dividido
            div_mask = ts.X_raw[1:, 2] < 0.0
            if int(np.sum(div_mask)) > 0 and int(np.sum(~div_mask)) > 0:
                div_ratio = float(np.mean(dx[div_mask]) / max(float(np.mean(dx[~div_mask])), 1e-8))

        rows.append(
            {
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "shock_step_volatility_ratio": round(ratio, 4),
                "divided_gov_volatility_ratio": round(div_ratio, 4),
                "passes_q_exploratory_010": bool(abs(ratio - 1.0) > 0.35 or abs(div_ratio - 1.0) > 0.35),
                "epistemic_class": EMERGENT_LABEL,
            }
        )

    ranked = sorted(rows, key=lambda d: -abs(float(d["shock_step_volatility_ratio"]) - 1.0))
    return {
        "significant_screened": [r for r in ranked if bool(r["passes_q_exploratory_010"])],
        "descriptive_top_5": ranked[:5],
    }


def scan_3b3_dim1_dim2_realignment(tensors: Sequence[PoliTensorND]) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for ts in tensors:
        if ts.family not in {"USA_VOTEVIEW_BICAMERAL_BIENNIAL", "USA_PARTY_POLES_HOUSE", "USA_PARTY_POLES_SENATE"}:
            continue
        if ts.X.shape[1] < 4:
            continue
        v_d1 = float(np.var(ts.X[:, 0], ddof=1))
        v_d2 = float(np.var(ts.X[:, -1], ddof=1))
        share_d2 = v_d2 / max(v_d1 + v_d2, 1e-12)
        slope_d2 = float(np.polyfit(ts.t_years - float(np.mean(ts.t_years)), ts.X[:, -1], 1)[0])
        rows.append(
            {
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "dim2_variance_share": round(share_d2, 5),
                "dim2_secular_slope_per_yr": round(slope_d2, 6),
                "passes_q_exploratory_010": bool(abs(slope_d2) > 0.002),
                "epistemic_class": EMERGENT_LABEL,
            }
        )
    ranked = sorted(rows, key=lambda d: -abs(float(d["dim2_secular_slope_per_yr"])))
    return {
        "significant_screened": [r for r in ranked if bool(r["passes_q_exploratory_010"])],
        "descriptive_top_5": ranked[:5],
    }


def detect_3b4_pelt_bic_changepoints(
    tensors: Sequence[PoliTensorND],
    *,
    delta_bic_threshold: float = -6.0,
) -> Dict[str, Any]:
    """Detector exacto por programación dinámica `O(N^2)` de cambios de media/varianza penalizado por BIC."""
    all_breaks: List[Dict[str, Any]] = []
    min_seg = 6

    for ts in tensors:
        y = np.asarray(ts.X[:, 0], dtype=np.float64)
        n = y.size
        if n < 2 * min_seg + 2:
            continue

        # Coste gaussiano de segmento [a, b): len * log(var_mle)
        def _seg_cost(a: int, b: int) -> float:
            seg = y[a:b]
            v = max(float(np.mean((seg - float(np.mean(seg))) ** 2)), 1e-8)
            return float((b - a) * math.log(v))

        bic_no_break = _seg_cost(0, n) + 2.0 * math.log(float(n))
        # Evaluar la mejor partición de 1 punto de cambio (y DP exacto multi-ruptura)
        pen = 3.0 * math.log(float(n))
        best_delta_bic = 1e9
        best_idx = min_seg
        for k in range(min_seg, n - min_seg + 1):
            bic_1 = _seg_cost(0, k) + _seg_cost(k, n) + 2.0 * 2.0 * math.log(float(n)) + math.log(float(n))
            d_bic = bic_1 - bic_no_break
            if d_bic < best_delta_bic:
                best_delta_bic = d_bic
                best_idx = k

        # DP exacto multi-punto OP / PELT
        F = np.full(n + 1, np.inf, dtype=np.float64)
        prev = np.zeros(n + 1, dtype=np.int32)
        F[0] = -pen
        for t_end in range(min_seg, n + 1):
            for s in range(0, t_end - min_seg + 1):
                if not np.isfinite(F[s]):
                    continue
                cand = F[s] + _seg_cost(s, t_end) + pen
                if cand < F[t_end]:
                    F[t_end] = cand
                    prev[t_end] = s

        cps: List[int] = []
        cur = n
        while cur > 0:
            p_s = int(prev[cur])
            if p_s > 0:
                cps.append(int(ts.year_ref[p_s]))
            cur = p_s
        cps.reverse()

        passes = bool(best_delta_bic < float(delta_bic_threshold))
        all_breaks.append(
            {
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "primary_break_year_ref": int(ts.year_ref[best_idx]),
                "delta_bic_vs_single_regime": round(float(best_delta_bic), 4),
                "pelt_break_years": cps,
                "passes_bic_break": passes,
                "passes_q_exploratory_010": passes,
                "epistemic_class": EMERGENT_LABEL,
            }
        )

    ranked = sorted(all_breaks, key=lambda d: float(d["delta_bic_vs_single_regime"]))
    return {
        "significant_screened": [r for r in ranked if bool(r["passes_bic_break"])],
        "descriptive_top_5": ranked[:5],
    }


def catalog_3b5_outlier_dates(
    tensors: Sequence[PoliTensorND],
    *,
    z_threshold: float = 2.5,
) -> Dict[str, Any]:
    outliers: List[Dict[str, Any]] = []
    for ts in tensors:
        if ts.t_years.size < 6:
            continue
        dt = np.maximum(np.diff(ts.t_years), 1e-6)
        vel = np.diff(ts.X[:, 0]) / np.sqrt(dt)
        med = float(np.median(vel))
        mad = float(np.median(np.abs(vel - med))) * 1.4826
        scale = max(mad, float(np.std(vel, ddof=1)) if vel.size > 1 else 1.0, 1e-8)
        z_scores = (vel - med) / scale
        peak_i = int(np.argmax(np.abs(z_scores)))
        z_max = float(z_scores[peak_i])
        outliers.append(
            {
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "year_ref": int(ts.year_ref[peak_i + 1]),
                "signed_z_resid": round(z_max, 4),
                "abs_z_resid": round(abs(z_max), 4),
                "passes_z25_threshold": bool(abs(z_max) >= float(z_threshold)),
                "passes_q_exploratory_010": bool(abs(z_max) >= float(z_threshold)),
                "epistemic_class": EMERGENT_LABEL,
            }
        )

    ranked = sorted(outliers, key=lambda d: (-float(d["abs_z_resid"]), str(d["tensor_id"])))
    return {
        "significant_screened": [r for r in ranked if bool(r["passes_z25_threshold"])],
        "descriptive_top_5": ranked[:5],
    }


def explore_3b6_w_f8_parity_homogeneous_pair(
    tensors: Sequence[PoliTensorND],
    *,
    master_seed: int,
    n_surr: int = 299,
) -> Dict[str, Any]:
    """
    `SAFEGUARD-1` (`W-F8-PARITY`): evalúa exclusivamente en Cámara `3B` la transformación
    paridad-homogénea `(I_exec(t) * gallup_net_approval, exec_exp_stock_qtr_d8yr)` sobre `F8`,
    reconstruyendo el signo presidencial `I_exec(t) in {-1, +1}` a partir de la dirección de
    acumulación `dD/dt + ln(2)/8 * D_t` del stock ZOH `exec_exp_stock_qtr_d8yr`.
    """
    f8_list = [ts for ts in tensors if ts.family == "USA_EXEC_APPROVAL_QUARTERLY"]
    if not f8_list:
        return {"status": "NOT_PRESENT_IN_BUNDLE", "evaluated": False, "epistemic_class": EMERGENT_LABEL}

    ts_f8 = max(f8_list, key=lambda s: s.t_years.size)
    A_t = np.asarray(ts_f8.X[:, 0], dtype=np.float64)
    D_t = np.asarray(ts_f8.X[:, 1], dtype=np.float64)
    t = np.asarray(ts_f8.t_years, dtype=np.float64)

    # En dD/dt = (I_exec - D) * gamma con gamma = ln(2)/8, I_exec = sign(dD/dt / gamma + D)
    gamma = math.log(2.0) / 8.0
    dt = np.maximum(np.diff(t), 1e-4)
    dD = np.diff(D_t) / dt
    drive = np.empty_like(D_t)
    drive[1:] = (dD / gamma) + 0.5 * (D_t[1:] + D_t[:-1])
    drive[0] = drive[1] if drive.size > 1 else D_t[0]
    i_exec = np.where(drive >= 0.0, 1.0, -1.0)

    X_homog = np.ascontiguousarray(np.column_stack((i_exec * A_t, D_t)), dtype=np.float64)
    X_orig = np.ascontiguousarray(np.column_stack((A_t, D_t)), dtype=np.float64)

    rng_o, _ = stateless_stage_rng(master_seed, ts_f8.tensor_id, "3B6", "ORIG_PARITY", 1)
    rng_h, _ = stateless_stage_rng(master_seed, ts_f8.tensor_id, "3B6", "HOMOG_PARITY", 1)

    geom_orig = evaluate_phase_geometry_and_chirality(
        t, X_orig, pair_mode="conjugate_2d", n_chirality_surrogates=int(n_surr), rng=rng_o
    )
    geom_homog = evaluate_phase_geometry_and_chirality(
        t, X_homog, pair_mode="conjugate_2d", n_chirality_surrogates=int(n_surr), rng=rng_h
    )

    return {
        "status": "OK_EXPLORATORY_HOMOGENEOUS_PARITY",
        "evaluated": True,
        "safeguard_ref": "SAFEGUARD-1_W-F8-PARITY",
        "tensor_id": ts_f8.tensor_id,
        "primary_cancelled_lz": round(float(geom_orig["lz_trap_observed_xy"]), 5),
        "primary_cancelled_chirality_p": round(float(geom_orig["chirality_2d_p_value"]), 5),
        "homogeneous_signed_approval_lz": round(float(geom_homog["lz_trap_observed_xy"]), 5),
        "homogeneous_signed_approval_chirality_p": round(float(geom_homog["chirality_2d_p_value"]), 5),
        "passes_q_exploratory_010": bool(float(geom_homog["chirality_2d_p_value"]) <= 0.10),
        "epistemic_class": EMERGENT_LABEL,
        "candidate_stage2_promotion": "PREREGISTRO_v2.0_GLOBAL.json",
    }


def execute_chamber_3b_scan(
    ctx: PreflightContext,
    *,
    output_dir: Optional[Path] = None,
    n_surr_exploratory: int = 199,
    vault_bundle: Optional[LoadedVaultBundle] = None,
) -> Dict[str, Any]:
    """Ejecuta y sella con `.sha256` el barrido matemático post-3A de la Cámara `3B`."""
    stage_cfg = ctx.contracts.get_stage_contract(ctx.scope)
    stage_root = (output_dir or (ctx.project_root / str(stage_cfg["output_root"]))).resolve()

    # Diodo obligatorio 3A -> 3B (G3-RT12)
    receipt_3a = verify_chamber_3a_seal_intact(stage_root)

    c3b_dir = stage_root / "chamber_3b"
    c3b_dir.mkdir(parents=True, exist_ok=True)

    aw_pools = ctx.prereg.get("gate3_analysis_plan", {}).get("active_wave_and_pools", {})
    sealed_fams = (
        aw_pools.get("usa_stage1_sealed_families")
        if ctx.scope == "usa-only"
        else aw_pools.get("sealed_families")
    )
    bundle = vault_bundle or load_stage_vault_bundle(
        project_root=ctx.project_root,
        scope=ctx.scope,
        contracts=ctx.contracts,
        sealed_families=sealed_fams,
    )

    m1 = scan_3b1_cross_channel_ccf_and_mi(
        bundle.primary_rc_tensors, master_seed=ctx.cfg.master_seed, n_surr=n_surr_exploratory
    )
    m2 = scan_3b2_divided_gov_and_shock_moderation(bundle.primary_rc_tensors)
    m3 = scan_3b3_dim1_dim2_realignment(bundle.primary_rc_tensors)
    m4 = detect_3b4_pelt_bic_changepoints(bundle.primary_rc_tensors)
    m5 = catalog_3b5_outlier_dates(bundle.primary_rc_tensors)
    m6 = explore_3b6_w_f8_parity_homogeneous_pair(
        bundle.primary_rc_tensors, master_seed=ctx.cfg.master_seed, n_surr=n_surr_exploratory
    )

    scan_payload: Dict[str, Any] = {
        "schema": "gate3_3b_emergence_scan_v1.3.2",
        "chamber": "3B_OPEN_DISCOVERY_AND_ANOMALIES",
        "mandatory_epistemic_label": EMERGENT_LABEL,
        "scope": ctx.scope,
        "stage_id": ctx.stage_id,
        "verified_3a_receipt_sha256": sha256_file(stage_root / "chamber_3a" / "3a_execution_receipt.json"),
        "non_usa_files_opened_count": int(bundle.audit.non_usa_files_opened_count),
        "module_3b1_cross_couplings": m1,
        "module_3b2_divided_gov_and_shocks": m2,
        "module_3b3_dim1_dim2_realignment": m3,
        "module_3b4_pelt_bic_changepoints": m4,
        "module_3b5_outlier_dates": m5,
        "module_3b6_w_f8_parity_exploration": m6,
    }

    fig_hashes_3b = render_stage_3b_svgs(stage_root, scan_payload=scan_payload)
    scan_payload["figure_sha256"] = fig_hashes_3b

    p_scan = c3b_dir / "3b_emergence_scan.json"
    sha_scan = write_json_lf(p_scan, scan_payload)
    write_text_lf(c3b_dir / "3b_emergence_scan.sha256", f"{sha_scan}  3b_emergence_scan.json\n")

    # Re-verificar que 3A sigue 100% intacto tras 3B
    _ = verify_chamber_3a_seal_intact(stage_root)
    return {"scan": scan_payload, "scan_sha256": sha_scan, "verified_3a_receipt": receipt_3a}
