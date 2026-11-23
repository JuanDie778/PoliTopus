"""Cámara `3B` de Descubrimiento Dinámico y Pares Degradados (`Stage 2 Global`, `v2.0.2`).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Cumple estrictamente:
  1. **Diodo Criptográfico `3A -> 3B` (`G3-V2-RT12`)**: verifica `chamber_3a/3a_execution_receipt.sha256`
     y todos los artefactos `3a_*.json` antes de ejecutarse (`ChamberOrderViolationError` /
     `Gate3V2IntegrityError`).
  2. **`3B.2` corregido (`G3-V2-RT17`)**: cruza la fricción institucional competitiva (`minority_cabinet_flag`
     o `coalition_cabinet_flag`, excluyendo `caretaker_flag` y `constitutional_pact_turnover`) de
     `cabinet_episodes_v2_0` por `(country_iso3, year_ref)` hacia todas las familias del país y serializa
     estrictamente `None` (`null` en JSON, jamás `0.0` ni `1.0`) cuando `min(n_friction, n_unified) < 3`.
  3. **`3B.6` pares conjugados degradados (`R-G2-V2-1 AutoDowngradeTo3B`, `v2.0.2`)**: explora
     `EAD_DYAD_APPROVAL_QUARTERLY` usando `v2_ead_dyad_unsmoothed_vs_stock_d8yr` como plano primario
     y `v2_ead_dyad_smoothed_vs_stock_d8yr` como sensibilidad, además de `EXEC_APPROVAL_QUARTERLY`
     (`v2_exec_signed_approval_vs_stock_d8yr`), etiquetando todo como
     `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.special import ndtri

from politopus.data_access import PoliTensorND
from politopus.gate3.fdr import benjamini_hochberg_qvalues
from politopus.gate3.monte_carlo import stateless_stage_rng
from politopus.gate3_v2.contracts_v2 import Gate3V2Contracts
from politopus.gate3_v2.exceptions_v2 import ChamberOrderViolationError, Gate3V2IntegrityError
from politopus.gate3_v2.manifesto_q1_v2 import detect_single_structural_break_bic
from politopus.gate3_v2.preflight_v2 import PreflightV2Context
from politopus.gate3_v2.vault_loader_v2 import (
    LoadedStage2VaultBundle,
    load_stage2_vault_bundle,
    project_ead_smoothed_sensitivity_plane_v2,
    project_primary_plane_v2,
)
from politopus.geometry import evaluate_phase_geometry_and_chirality
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.surrogates import ols_detrend_batch, overdamped_car2_batch
from politopus.wsindy import compute_causal_velocity_1d

EMERGENT_LABEL_V2 = "HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS"


def verify_chamber_3a_v2_seal_intact(stage_root: Path) -> Dict[str, Any]:
    """Verifica el sello `.sha256` del recibo `3A` y todos sus artefactos JSON (`G3-V2-RT12`)."""
    c3a_dir = stage_root / "chamber_3a"
    rec_json = c3a_dir / "3a_execution_receipt.json"
    rec_sha = c3a_dir / "3a_execution_receipt.sha256"

    if not rec_json.is_file() or not rec_sha.is_file():
        raise ChamberOrderViolationError(
            f"Bloqueo G3-V2-RT12 (Diodo 3A -> 3B): no existe recibo sellado de Cámara 3A en '{c3a_dir}'."
        )

    exp_sha = rec_sha.read_text(encoding="utf-8").strip().split()[0].lower()
    act_sha = sha256_file(rec_json).lower()
    if exp_sha != act_sha:
        raise Gate3V2IntegrityError(
            f"Bloqueo G3-V2-RT12: adulteración en 3a_execution_receipt.json ({exp_sha[:12]} != {act_sha[:12]})."
        )

    receipt: Dict[str, Any] = json.loads(rec_json.read_text(encoding="utf-8"))
    for fname, recorded_h in receipt.get("artifact_sha256", {}).items():
        fpath = c3a_dir / fname
        if not fpath.is_file() or sha256_file(fpath) != recorded_h:
            raise Gate3V2IntegrityError(
                f"Bloqueo G3-V2-RT12: mutación detectada en artefacto sellado de 3A '{fname}'."
            )
    return receipt


def _copula_mi(x: np.ndarray, y: np.ndarray) -> float:
    n = x.size
    if n < 8:
        return 0.0
    rx = (np.argsort(np.argsort(x, kind="mergesort"), kind="mergesort") + 1.0) / float(n + 1)
    ry = (np.argsort(np.argsort(y, kind="mergesort"), kind="mergesort") + 1.0) / float(n + 1)
    zx = ndtri(rx)
    zy = ndtri(ry)
    zxc = zx - float(np.mean(zx))
    zyc = zy - float(np.mean(zy))
    den = math.sqrt(float(np.dot(zxc, zxc) * np.dot(zyc, zyc)))
    if den <= 1e-15:
        return 0.0
    rho = float(np.clip(np.dot(zxc, zyc) / den, -0.9999, 0.9999))
    return float(-0.5 * math.log(max(1.0 - rho * rho, 1e-12)))


def scan_3b1_cross_couplings_v2(
    tensors: Sequence[PoliTensorND],
    *,
    master_seed: int,
    n_surr: int = 99,
) -> Dict[str, Any]:
    by_iso: Dict[str, List[PoliTensorND]] = {}
    for ts in tensors:
        if ts.country_iso3 != "USA" and not bool(ts.meta.get("is_aggregate", False)):
            by_iso.setdefault(ts.country_iso3, []).append(ts)

    candidates: List[Dict[str, Any]] = []
    for iso in sorted(by_iso.keys()):
        series_map: List[Tuple[str, Dict[int, float]]] = []
        for ts in by_iso[iso]:
            yr_vals, yr_idx, counts = np.unique(ts.year_ref, return_index=True, return_counts=True)
            uniq_mask = counts == 1
            if int(np.sum(uniq_mask)) >= 10:
                idx_u = yr_idx[uniq_mask]
                yd = {int(yr_vals[uniq_mask][k]): float(ts.X[idx_u[k], 0]) for k in range(idx_u.size)}
                series_map.append((f"{iso}:{ts.family}", yd))

        for i in range(len(series_map)):
            for j in range(i + 1, len(series_map)):
                id_a, map_a = series_map[i]
                id_b, map_b = series_map[j]
                common_yrs = sorted(set(map_a.keys()).intersection(map_b.keys()))
                if len(common_yrs) < 10:
                    continue
                t_arr = np.asarray(common_yrs, dtype=np.float64)
                xa = ols_detrend_batch(t_arr, np.asarray([map_a[y] for y in common_yrs], dtype=np.float64))
                xb = ols_detrend_batch(t_arr, np.asarray([map_b[y] for y in common_yrs], dtype=np.float64))
                den = math.sqrt(float(np.dot(xa, xa) * np.dot(xb, xb)))
                r_obs = abs(float(np.dot(xa, xb) / den)) if den > 1e-15 else 0.0
                mi_obs = _copula_mi(xa, xb)

                rng, _ = stateless_stage_rng(master_seed, f"{id_a}__{id_b}", "GSJS", "3B1_V2", 1)
                sa, _ = overdamped_car2_batch(t_arr, xa, n_surr, rng)
                sb, _ = overdamped_car2_batch(t_arr, xb, n_surr, rng)
                hits = 0
                for b_i in range(n_surr):
                    ca = sa[:, b_i] - float(np.mean(sa[:, b_i]))
                    cb = sb[:, b_i] - float(np.mean(sb[:, b_i]))
                    d_b = math.sqrt(float(np.dot(ca, ca) * np.dot(cb, cb)))
                    rb = abs(float(np.dot(ca, cb) / d_b)) if d_b > 1e-15 else 0.0
                    if rb >= r_obs:
                        hits += 1
                p_exp = float((1 + hits) / float(n_surr + 1))
                candidates.append(
                    {
                        "pair_id": f"{id_a}__X__{id_b}",
                        "country_iso3": iso,
                        "n_common_years": len(common_yrs),
                        "max_abs_ccf": round(r_obs, 5),
                        "max_gaussian_copula_mi_nats": round(mi_obs, 5),
                        "p_exploratory": round(p_exp, 6),
                        "epistemic_label": EMERGENT_LABEL_V2,
                    }
                )

    if candidates:
        qs = benjamini_hochberg_qvalues([float(c["p_exploratory"]) for c in candidates])
        for c, qv in zip(candidates, qs):
            c["q_exploratory"] = round(float(qv), 6)
            c["passes_q_exploratory_010"] = bool(float(qv) <= 0.10)

    ranked = sorted(candidates, key=lambda d: (-float(d["max_abs_ccf"]), float(d["p_exploratory"])))
    return {
        "n_pairs_evaluated": len(candidates),
        "descriptive_top_5": ranked[:5],
        "significant_screened": [c for c in ranked if bool(c.get("passes_q_exploratory_010"))],
    }


def scan_3b2_institutional_friction_v2(
    tensors: Sequence[PoliTensorND],
    cabinet_episodes: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """
    Módulo `3B.2` corregido (`G3-V2-RT17`):
      - Propaga el indicador anual de fricción competitiva (`minority_cabinet_flag` o `coalition_cabinet_flag`,
        excluyendo `caretaker_flag` y `constitutional_pact_turnover`) por `(country_iso3, year_ref)` a todas
        las familias del país.
      - Cuando `min(n_friction, n_unified) < 3`, serializa estrictamente `None` (`null` en JSON),
        jamás `0.0` ni `1.0`.
    """
    friction_by_iso_yr: Dict[Tuple[str, int], bool] = {}
    for ep in cabinet_episodes:
        iso = str(ep.get("country_iso3", ""))
        if iso == "USA" or bool(ep.get("caretaker_flag", False)) or bool(ep.get("constitutional_pact_turnover", False)):
            continue
        sy = int(ep.get("start_year", 0) or 0)
        ey = int(ep.get("end_year", sy) or sy)
        is_fric = bool(ep.get("minority_cabinet_flag", False) or ep.get("coalition_cabinet_flag", False))
        for y in range(sy, max(sy, ey) + 1):
            prev = friction_by_iso_yr.get((iso, y), False)
            friction_by_iso_yr[(iso, y)] = bool(prev or is_fric)

    records: List[Dict[str, Any]] = []
    for ts in tensors:
        if ts.country_iso3 == "USA" or bool(ts.meta.get("is_aggregate", False)) or ts.t_years.size < 8:
            continue
        vel = np.abs(compute_causal_velocity_1d(ts.t_years, ols_detrend_batch(ts.t_years, ts.X[:, 0])))
        fric_speeds: List[float] = []
        unif_speeds: List[float] = []
        for idx_y, yr in enumerate(ts.year_ref):
            key = (ts.country_iso3, int(yr))
            if key not in friction_by_iso_yr:
                continue
            if friction_by_iso_yr[key]:
                fric_speeds.append(float(vel[idx_y]))
            else:
                unif_speeds.append(float(vel[idx_y]))

        n_f = len(fric_speeds)
        n_u = len(unif_speeds)
        if min(n_f, n_u) < 3:
            records.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    "status": "INSUFFICIENT_REGIME_SPLIT",
                    "n_friction_obs": n_f,
                    "n_unified_obs": n_u,
                    "mean_speed_friction": None,
                    "mean_speed_unified": None,
                    "speed_ratio_friction_over_unified": None,
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )
            continue

        mf = float(np.mean(fric_speeds))
        mu = float(np.mean(unif_speeds))
        ratio = mf / max(mu, 1e-9)
        records.append(
            {
                "country_iso3": ts.country_iso3,
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "status": "OK",
                "n_friction_obs": n_f,
                "n_unified_obs": n_u,
                "mean_speed_friction": round(mf, 5),
                "mean_speed_unified": round(mu, 5),
                "speed_ratio_friction_over_unified": round(ratio, 5),
                "epistemic_label": EMERGENT_LABEL_V2,
            }
        )

    return {
        "n_series_checked": len(records),
        "records": records,
    }


def scan_3b4_and_3b5_breaks_and_anomalies_v2(
    tensors: Sequence[PoliTensorND],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    breaks: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    for ts in tensors:
        if ts.country_iso3 == "USA" or bool(ts.meta.get("is_aggregate", False)) or ts.t_years.size < 12:
            continue
        b_res = detect_single_structural_break_bic(ts.t_years, ts.X[:, 0])
        if b_res.get("break_detected"):
            breaks.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    "break_year": b_res["break_year"],
                    "delta_bic": b_res["delta_bic"],
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )
        y_det = ols_detrend_batch(ts.t_years, ts.X[:, 0])
        sd = max(float(np.std(y_det, ddof=1)), 1e-9)
        z = y_det / sd
        extreme_idx = np.where(np.abs(z) >= 2.5)[0]
        for k in extreme_idx[:3]:
            anomalies.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    "year_ref": int(ts.year_ref[int(k)]),
                    "z_score": round(float(z[int(k)]), 4),
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )
    return breaks, anomalies


def scan_3b6_downgraded_approval_conjugate_pairs_v2(
    tensors: Sequence[PoliTensorND],
    *,
    contracts: Gate3V2Contracts,
    master_seed: int,
    n_surr: int = 199,
) -> Dict[str, Any]:
    """
    Módulo `3B.6` (`R-G2-V2-1 AutoDowngradeTo3B` + ajuste `EAD 3.0 v2.0.2`):
      - Evalúa `EAD_DYAD_APPROVAL_QUARTERLY` sobre el plano primario sin suavizar
        `v2_ead_dyad_unsmoothed_vs_stock_d8yr` y reporta `v2_ead_dyad_smoothed_vs_stock_d8yr` como sensibilidad.
      - Evalúa `EXEC_APPROVAL_QUARTERLY` sobre `v2_exec_signed_approval_vs_stock_d8yr`.
    """
    ead_records: List[Dict[str, Any]] = []
    exec_records: List[Dict[str, Any]] = []

    for ts in tensors:
        if ts.country_iso3 == "USA" or bool(ts.meta.get("is_aggregate", False)) or ts.t_years.size < 16:
            continue
        if ts.family == "EAD_DYAD_APPROVAL_QUARTERLY":
            ps_u = project_primary_plane_v2(ts, contracts=contracts)
            rng_u, _ = stateless_stage_rng(master_seed, ts.tensor_id, "GSJS", "3B6_EAD_UNSMOOTHED", 1)
            gm_u = evaluate_phase_geometry_and_chirality(
                ps_u.t_years,
                ps_u.X,
                pair_mode="conjugate_2d",
                n_chirality_surrogates=n_surr,
                rng=rng_u,
            )
            ps_s = project_ead_smoothed_sensitivity_plane_v2(ts, contracts=contracts)
            rng_s, _ = stateless_stage_rng(master_seed, ts.tensor_id, "GSJS", "3B6_EAD_SMOOTHED", 1)
            gm_s = evaluate_phase_geometry_and_chirality(
                ps_s.t_years,
                ps_s.X,
                pair_mode="conjugate_2d",
                n_chirality_surrogates=n_surr,
                rng=rng_s,
            )
            ead_records.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "primary_plane_id": ps_u.plane_id,
                    "lz_unsmoothed": round(float(gm_u["lz_trap_observed_xy"]), 5),
                    "p_chirality_unsmoothed": round(float(gm_u["chirality_2d_p_value"]), 6),
                    "sensitivity_plane_id": ps_s.plane_id,
                    "lz_smoothed_sensitivity": round(float(gm_s["lz_trap_observed_xy"]), 5),
                    "p_chirality_smoothed_sensitivity": round(float(gm_s["chirality_2d_p_value"]), 6),
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )
        elif ts.family == "EXEC_APPROVAL_QUARTERLY":
            ps_x = project_primary_plane_v2(ts, contracts=contracts)
            rng_x, _ = stateless_stage_rng(master_seed, ts.tensor_id, "GSJS", "3B6_EXEC_APPROVAL", 1)
            gm_x = evaluate_phase_geometry_and_chirality(
                ps_x.t_years,
                ps_x.X,
                pair_mode="conjugate_2d",
                n_chirality_surrogates=n_surr,
                rng=rng_x,
            )
            exec_records.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "plane_id": ps_x.plane_id,
                    "lz_signed_approval": round(float(gm_x["lz_trap_observed_xy"]), 5),
                    "p_chirality_exploratory": round(float(gm_x["chirality_2d_p_value"]), 6),
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )

    return {
        "auto_downgrade_reason": "R-G2-V2-1_N10_V2_CHIRALITY_FPR_0052_GT_0050",
        "ead_primary_plane": contracts.ead_primary_plane_id,
        "ead_smoothed_sensitivity_plane": contracts.ead_smoothed_sensitivity_plane_id,
        "ead_dyad_records": ead_records,
        "exec_approval_records": exec_records,
        "epistemic_label": EMERGENT_LABEL_V2,
    }


def run_chamber_3b_v2_scan(
    ctx: PreflightV2Context,
    *,
    stage_root: Path,
    vault_bundle_override: Optional[LoadedStage2VaultBundle] = None,
    n_surr_exploratory: int = 99,
) -> Dict[str, Any]:
    """Verifica el diodo `3A -> 3B` y ejecuta el escaneo exploratorio `3B.1..3B.6` sellando `.sha256`."""
    receipt_3a = verify_chamber_3a_v2_seal_intact(stage_root)
    bundle = (
        vault_bundle_override
        if vault_bundle_override is not None
        else load_stage2_vault_bundle(
            project_root=ctx.project_root,
            mode="stage2_global",
            contracts=ctx.contracts,
        )
    )

    m_3b1 = scan_3b1_cross_couplings_v2(
        bundle.virgin_47_rc_tensors,
        master_seed=ctx.cfg.master_seed,
        n_surr=n_surr_exploratory,
    )
    m_3b2 = scan_3b2_institutional_friction_v2(
        bundle.virgin_47_rc_tensors,
        bundle.cabinet_episodes_records,
    )
    m_3b4, m_3b5 = scan_3b4_and_3b5_breaks_and_anomalies_v2(bundle.virgin_47_rc_tensors)
    m_3b6 = scan_3b6_downgraded_approval_conjugate_pairs_v2(
        bundle.virgin_47_rc_tensors,
        contracts=ctx.contracts,
        master_seed=ctx.cfg.master_seed,
        n_surr=n_surr_exploratory,
    )

    payload_3b = {
        "stage_id": "STAGE2_GLOBAL_47",
        "verified_3a_receipt_sha256": sha256_file(stage_root / "chamber_3a" / "3a_execution_receipt.json"),
        "prereg_sha256": receipt_3a.get("prereg_sha256"),
        "mandatory_epistemic_label": EMERGENT_LABEL_V2,
        "module_3b1_cross_couplings": m_3b1,
        "module_3b2_institutional_friction": m_3b2,
        "module_3b4_pelt_bic_breaks": m_3b4,
        "module_3b5_z25_anomalies": m_3b5,
        "module_3b6_downgraded_approval_pairs": m_3b6,
    }

    c3b_dir = stage_root / "chamber_3b"
    c3b_dir.mkdir(parents=True, exist_ok=True)
    scan_path = c3b_dir / "3b_emergence_scan.json"
    scan_digest = write_json_lf(scan_path, payload_3b)
    write_text_lf(c3b_dir / "3b_emergence_scan.sha256", f"{scan_digest}  {scan_path.name}\n")

    return {
        "status": "SEALED_CHAMBER_3B_V2_SCAN",
        "scan_path": str(scan_path),
        "scan_sha256": scan_digest,
    }
