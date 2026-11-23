"""Motor confirmatorio de `Q1_GLOBAL` (`Stage 2 Global`: Ciclo vs Ruptura y Ubicación Actual, `v2.0.3`).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Cumple estrictamente:
  1. Un único reloj primario en `F1` por país virgen (`MARPOR_CABINET_SUPPLY` primario universal;
     `COL_ELECTORAL_COMPETITION` prohibido en `F1` por `HYG-V2A-1` y restringido a `Q3/Q4/Q6`).
  2. Respeta `R-G2-V2-1 AutoDowngradeTo3B` (`signed_approval_promoted_to_3a == False` en `44ee564`):
     los pares conjugados de `EAD_DYAD_APPROVAL_QUARTERLY` (plano primario `v2_ead_dyad_unsmoothed_vs_stock_d8yr`
     + sensibilidad suavizada `v2_ead_dyad_smoothed_vs_stock_d8yr`), `EXEC_APPROVAL_QUARTERLY` y
     `GBR_POLICY_MOOD_ANNUAL` se enrutan a `secondary_corroboration_registry` / Cámara `3B.6` sin diluir `F1`.
  3. Competición directa frente a ruptura estructural `PELT-BIC` (`delta_bic < -6.0`) y guarda ortogonal
     de erosión institucional (`INST_EROSION_ANNUAL`: `-v2x_horacc` en `R` sin logit y `-v2x_libdem` vs `q99_le1995`).
  4. Continuación prospectiva `1996–2026` con cero *look-ahead* (`G3-V2-RT7`, `IsolatedHoldoutSliceError`).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliTensorND
from politopus.gate3.continuation import (
    assert_not_isolated_modern_holdout_slice,
    evaluate_prospective_continuation_1996,
)
from politopus.gate3.monte_carlo import stateless_stage_rng
from politopus.gate3_v2.contracts_v2 import Gate3V2Contracts
from politopus.gate3_v2.vault_loader_v2 import (
    project_ead_smoothed_sensitivity_plane_v2,
    project_primary_plane_v2,
)
from politopus.pipeline import analyze_single_spell
from politopus.surrogates import ols_detrend_batch


def detect_single_structural_break_bic(
    t_years: np.ndarray,
    x_1d: np.ndarray,
    *,
    min_seg_obs: int = 5,
    bic_threshold: float = -6.0,
) -> Dict[str, Any]:
    """
    Detector determinista `PELT-BIC` de cambio estructural en media/varianza frente al modelo estacionario
    único:
        delta_BIC = BIC(1 ruptura en k*) - BIC(0 rupturas)
    Declara ruptura estructural cuando `delta_BIC < bic_threshold` (`-6.0`).
    """
    y = ols_detrend_batch(np.ascontiguousarray(t_years, dtype=np.float64), np.ascontiguousarray(x_1d, dtype=np.float64))
    n = y.size
    m_seg = max(int(min_seg_obs), int(round(0.15 * n)))
    if n < 2 * m_seg + 1:
        return {
            "evaluated": False,
            "break_detected": False,
            "delta_bic": 0.0,
            "break_year": None,
            "break_index": None,
        }

    def _seg_nll(seg: np.ndarray) -> float:
        m = seg.size
        var = max(float(np.var(seg, ddof=0)), 1e-8)
        return float(m) * (math.log(2.0 * math.pi * var) + 1.0)

    # 2 parámetros libres bajo 0 rupturas (media, varianza); 5 parámetros bajo 1 ruptura (2 medias, 2 var, punto de corte)
    bic_0 = _seg_nll(y) + 2.0 * math.log(float(n))
    best_delta = 0.0
    best_k: Optional[int] = None

    for k in range(m_seg, n - m_seg + 1):
        bic_1 = _seg_nll(y[:k]) + _seg_nll(y[k:]) + 5.0 * math.log(float(n))
        d_bic = float(bic_1 - bic_0)
        if best_k is None or d_bic < best_delta:
            best_delta = d_bic
            best_k = k

    brk = bool(best_k is not None and best_delta < float(bic_threshold))
    return {
        "evaluated": True,
        "break_detected": brk,
        "delta_bic": round(float(best_delta), 4),
        "break_year": round(float(t_years[best_k]), 3) if (brk and best_k is not None) else None,
        "break_index": int(best_k) if (brk and best_k is not None) else None,
    }


def evaluate_orthogonal_erosion_guard_for_country(
    inst_erosion_ts: Optional[PoliTensorND],
) -> Dict[str, Any]:
    """
    Evalúa la guarda ortogonal institucional (`INST_EROSION_ANNUAL`) comparando el nivel terminal
    (`year_ref >= 2020` o cola moderna) de `-v2x_horacc` y `-v2x_libdem` contra su envolvente `q99` `<= 1995`.
    """
    if inst_erosion_ts is None or inst_erosion_ts.t_years.size < 12:
        return {
            "available": False,
            "exceeds_q99_erosion": False,
            "pelt_erosion_break": False,
            "pelt_break_year": None,
        }

    pre = inst_erosion_ts.year_ref <= 1995
    post_term = inst_erosion_ts.year_ref >= 2020
    if int(np.sum(pre)) < 8:
        pre = np.arange(inst_erosion_ts.t_years.size) < max(8, inst_erosion_ts.t_years.size // 2)
    if int(np.sum(post_term)) < 1:
        post_term = np.arange(inst_erosion_ts.t_years.size) >= max(0, inst_erosion_ts.t_years.size - 3)

    # Erosión = caída de accountability horizontal y democracia liberal => signo invertido (-X)
    erosion_2d = -np.ascontiguousarray(inst_erosion_ts.X[:, :2], dtype=np.float64)
    q99_pre = np.quantile(erosion_2d[pre], 0.99, axis=0)
    term_max = np.max(erosion_2d[post_term], axis=0)
    exceeds = bool(np.any(term_max > q99_pre))

    brk0 = detect_single_structural_break_bic(inst_erosion_ts.t_years, erosion_2d[:, 0])
    brk1 = detect_single_structural_break_bic(inst_erosion_ts.t_years, erosion_2d[:, 1])
    brk_any = bool(brk0["break_detected"] or brk1["break_detected"])
    brk_yr = brk0["break_year"] if brk0["break_detected"] else brk1["break_year"]

    return {
        "available": True,
        "tensor_id": inst_erosion_ts.tensor_id,
        "exceeds_q99_erosion": exceeds,
        "pelt_erosion_break": brk_any,
        "pelt_break_year": brk_yr,
        "delta_bic_horacc": brk0["delta_bic"],
        "delta_bic_libdem": brk1["delta_bic"],
    }


def build_secondary_corroboration_summary_v2(
    *,
    tensors: Sequence[PoliTensorND],
    contracts: Gate3V2Contracts,
    cfg: Gate2Config,
    signed_approval_promoted_to_3a: bool,
) -> List[Dict[str, Any]]:
    """
    Construye el registro secundario/corroborativo (`0` entrada en `F1` `BH-FDR`) para:
      - `EAD_DYAD_APPROVAL_QUARTERLY` (primario `v2_ead_dyad_unsmoothed_vs_stock_d8yr` + sensibilidad suavizada)
      - `EXEC_APPROVAL_QUARTERLY` (cuando `signed_approval_promoted_to_3a == False`)
      - `GBR_POLICY_MOOD_ANNUAL` (`tau_half = 3.0 yr`)
    """
    target_fams = {"EAD_DYAD_APPROVAL_QUARTERLY", "GBR_POLICY_MOOD_ANNUAL"}
    if not signed_approval_promoted_to_3a:
        target_fams.add("EXEC_APPROVAL_QUARTERLY")

    out: List[Dict[str, Any]] = []
    for ts in tensors:
        if ts.country_iso3 == "USA" or bool(ts.meta.get("is_aggregate", False)):
            continue
        if ts.family not in target_fams or ts.t_years.size < 12:
            continue

        assert_not_isolated_modern_holdout_slice(ts.year_ref, ts.t_years, tensor_id=ts.tensor_id)
        ps = project_primary_plane_v2(ts, contracts=contracts)
        rng, _ = stateless_stage_rng(cfg.master_seed, ts.tensor_id, "GSJS", "SECONDARY_CORROB_V2", 1)
        res = analyze_single_spell(
            ps.t_years,
            ps.X,
            ps.se,
            pair_mode=ps.pair_mode,
            noise_regime="GSJS",
            cfg=cfg,
            compute_wwz=False,
            plane_meta=ps.meta,
            rng=rng,
        )
        row: Dict[str, Any] = {
            "country_iso3": ts.country_iso3,
            "tensor_id": ts.tensor_id,
            "family": ts.family,
            "primary_plane_id": ps.plane_id,
            "epistemic_role": "SECONDARY_CORROBORATION_DOWNGRADED_FROM_F1"
            if ts.family in {"EAD_DYAD_APPROVAL_QUARTERLY", "EXEC_APPROVAL_QUARTERLY"}
            else "SECONDARY_CORROBORATION_GBR_CLASS_II",
            "estimated_period_yr": res.get("estimated_period_yr"),
            "gls_p_descriptive": round(float(res["gls"]["p_value"]), 6),
            "chirality_p_descriptive": round(float(res["geometry"]["chirality_2d_p_value"]), 6),
            "lz_trap_xy": round(float(res["geometry"]["lz_trap_observed_xy"]), 5),
        }
        if ts.family == "EAD_DYAD_APPROVAL_QUARTERLY":
            ps_sm = project_ead_smoothed_sensitivity_plane_v2(ts, contracts=contracts)
            rng_s, _ = stateless_stage_rng(cfg.master_seed, ts.tensor_id, "GSJS", "SECONDARY_CORROB_V2_SM", 1)
            res_sm = analyze_single_spell(
                ps_sm.t_years,
                ps_sm.X,
                ps_sm.se,
                pair_mode=ps_sm.pair_mode,
                noise_regime="GSJS",
                cfg=cfg,
                compute_wwz=False,
                plane_meta=ps_sm.meta,
                rng=rng_s,
            )
            row["ead_smoothed_sensitivity"] = {
                "plane_id": ps_sm.plane_id,
                "gls_p_descriptive": round(float(res_sm["gls"]["p_value"]), 6),
                "chirality_p_descriptive": round(float(res_sm["geometry"]["chirality_2d_p_value"]), 6),
                "concordant_chiral_sign": bool(
                    math.copysign(1.0, float(res["geometry"]["lz_trap_observed_xy"]))
                    == math.copysign(1.0, float(res_sm["geometry"]["lz_trap_observed_xy"]))
                ),
            }
        out.append(row)
    return out


def resolve_manifesto_q1_v2_verdict(
    *,
    primary_f1_records: Sequence[Mapping[str, Any]],
    fdr_ledger: Mapping[str, Any],
    inst_erosion_by_country: Mapping[str, PoliTensorND],
    secondary_corroboration: Sequence[Mapping[str, Any]],
    signed_approval_promoted_to_3a: bool,
) -> Dict[str, Any]:
    by_uid = fdr_ledger.get("by_uid", {})

    confirmed_countries: List[str] = []
    local_unconfirmed_fdr_countries: List[str] = []
    rupture_countries: List[str] = []
    erosion_alert_countries: List[str] = []
    prospective_aligned_countries: List[str] = []
    country_diagnostics: List[Dict[str, Any]] = []

    for rec in primary_f1_records:
        iso = str(rec["country_iso3"])
        uid = str(rec["f1_uid"])
        fdr_row = by_uid.get(uid, {})
        conf = bool(fdr_row.get("confirmed_g3", False))
        ep_st = str(fdr_row.get("epistemic_status", "NO_DETECTADO_SOBRE_FRONTERA"))

        ps = rec["projected_ps"]
        pelt = detect_single_structural_break_bic(ps.t_years, ps.X[:, 0])
        ero = evaluate_orthogonal_erosion_guard_for_country(inst_erosion_by_country.get(iso))
        cont = rec.get("continuation_1996", {})
        oos_ok = bool(
            cont.get("prospective_evaluated")
            and float(cont.get("prospective_phase_alignment_cos", 0.0)) > 0.0
            and float(cont.get("p_value_bc", 1.0)) <= 0.10
        )

        if conf:
            confirmed_countries.append(iso)
        elif ep_st == "CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL":
            local_unconfirmed_fdr_countries.append(iso)
        if pelt["break_detected"]:
            rupture_countries.append(iso)
        if ero["exceeds_q99_erosion"] or ero["pelt_erosion_break"]:
            erosion_alert_countries.append(iso)
        if oos_ok:
            prospective_aligned_countries.append(iso)

        country_diagnostics.append(
            {
                "country_iso3": iso,
                "tensor_id": rec["tensor_id"],
                "family": rec["family"],
                "f1_uid": uid,
                "confirmed_g3": conf,
                "epistemic_status": ep_st,
                "estimated_period_yr": rec.get("estimated_period_yr"),
                "pelt_bic": pelt,
                "orthogonal_erosion_guard": ero,
                "prospective_1996_aligned": oos_ok,
                "continuation_summary": {
                    k: v
                    for k, v in cont.items()
                    if k
                    in {
                        "status",
                        "prospective_phase_alignment_cos",
                        "p_value_bc",
                        "within_q95_envelope",
                        "exceeds_q99_envelope",
                        "pre1995_fit_sha256",
                    }
                },
            }
        )

    if len(confirmed_countries) >= 3 and len(prospective_aligned_countries) >= 1:
        verdict = "CONFIRMADA"
    elif len(confirmed_countries) >= 1 or len(local_unconfirmed_fdr_countries) >= 2:
        verdict = "MATIZADA"
    else:
        verdict = "REFUTADA"

    return {
        "question_id": "Q1_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "signed_approval_promoted_to_3a": bool(signed_approval_promoted_to_3a),
        "f1_primary_family_contract": "MARPOR_CABINET_SUPPLY",
        "n_countries_evaluated_f1": len(primary_f1_records),
        "confirmed_cycle_countries": sorted(confirmed_countries),
        "local_cycle_unconfirmed_fdr_countries": sorted(local_unconfirmed_fdr_countries),
        "pelt_rupture_countries": sorted(rupture_countries),
        "orthogonal_erosion_alert_countries": sorted(erosion_alert_countries),
        "prospective_1996_aligned_countries": sorted(prospective_aligned_countries),
        "country_diagnostics": country_diagnostics,
        "secondary_corroboration_registry": list(secondary_corroboration),
    }


__all__ = [
    "assert_not_isolated_modern_holdout_slice",
    "build_secondary_corroboration_summary_v2",
    "detect_single_structural_break_bic",
    "evaluate_orthogonal_erosion_guard_for_country",
    "evaluate_prospective_continuation_1996",
    "resolve_manifesto_q1_v2_verdict",
]
