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

import dataclasses
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.special import ndtri

from politopus.config import Gate2Config
from politopus.data_access import PoliTensorND
from politopus.gate3.fdr import benjamini_hochberg_qvalues
from politopus.gate3.monte_carlo import stateless_stage_rng
from politopus.gate3_v2.chamber_3a_v2 import (
    _count_wsindy_law_regimes,
    _is_sensitivity_r2_tensor,
    _safe_flag_bool,
    _safe_round,
    _sanitize_json_tree,
    _summarize_wsindy_physics,
)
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
from politopus.pipeline import analyze_single_spell
from politopus.surrogates import ols_detrend_batch, overdamped_car2_batch
from politopus.wsindy import compute_causal_velocity_1d

EMERGENT_LABEL_V2 = "HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS"

BREAK_WAVE_WINDOWS_V2: Tuple[str, ...] = (
    "pre_1989",
    "1989_1995",
    "1996_2007",
    "2008_2015",
    "2016_2026",
)


def _select_sorted_3b_tensors(
    tensors: Sequence[PoliTensorND],
    *,
    allow_usa_benchmark_only: bool = False,
) -> List[PoliTensorND]:
    out: List[PoliTensorND] = []
    for ts in tensors:
        if bool(ts.meta.get("is_aggregate", False)):
            continue
        if allow_usa_benchmark_only:
            if ts.country_iso3 != "USA" or _is_sensitivity_r2_tensor(ts):
                continue
        else:
            if ts.country_iso3 == "USA":
                continue
        out.append(ts)
    return sorted(out, key=lambda s: (str(s.country_iso3), str(s.family), str(s.tensor_id)))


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


def _safe_year_int(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(fv):
        return None
    yr = int(round(fv))
    return yr if yr > 0 else None


def scan_3b1_cross_couplings_v2(
    tensors: Sequence[PoliTensorND],
    *,
    master_seed: int,
    n_surr: int = 99,
    allow_usa_benchmark_only: bool = False,
) -> Dict[str, Any]:
    by_iso: Dict[str, List[PoliTensorND]] = {}
    for ts in _select_sorted_3b_tensors(tensors, allow_usa_benchmark_only=allow_usa_benchmark_only):
        by_iso.setdefault(ts.country_iso3, []).append(ts)

    candidates: List[Dict[str, Any]] = []
    for iso in sorted(by_iso.keys()):
        series_map: List[Tuple[str, str, Dict[int, float]]] = []
        for ts in by_iso[iso]:
            yr_vals, yr_idx, counts = np.unique(ts.year_ref, return_index=True, return_counts=True)
            uniq_mask = counts == 1
            if int(np.sum(uniq_mask)) >= 10:
                idx_u = yr_idx[uniq_mask]
                yd = {
                    int(yr_vals[uniq_mask][k]): float(ts.X[idx_u[k], 0])
                    for k in range(idx_u.size)
                    if math.isfinite(float(ts.X[idx_u[k], 0]))
                }
                if len(yd) >= 10:
                    series_map.append((str(ts.family), f"{iso}:{ts.family}:{ts.tensor_id}", yd))

        for i in range(len(series_map)):
            for j in range(i + 1, len(series_map)):
                fam_a, id_a, map_a = series_map[i]
                fam_b, id_b, map_b = series_map[j]
                if fam_a == fam_b:
                    continue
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

    ranked = sorted(
        candidates,
        key=lambda d: (-float(d["max_abs_ccf"]), float(d["p_exploratory"]), str(d["pair_id"])),
    )
    return {
        "n_pairs_evaluated": len(candidates),
        "descriptive_top_5": ranked[:5],
        "significant_screened": [c for c in ranked if bool(c.get("passes_q_exploratory_010"))],
    }


def scan_3b2_institutional_friction_v2(
    tensors: Sequence[PoliTensorND],
    cabinet_episodes: Sequence[Mapping[str, Any]],
    *,
    allow_usa_benchmark_only: bool = False,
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
        iso = str(ep.get("country_iso3", "")).strip().upper()
        if _safe_flag_bool(ep.get("caretaker_flag", False)) or _safe_flag_bool(
            ep.get("constitutional_pact_turnover", False)
        ):
            continue
        if allow_usa_benchmark_only:
            if iso != "USA":
                continue
        else:
            if iso == "USA":
                continue
        sy = _safe_year_int(ep.get("start_year"))
        if sy is None:
            continue
        ey_raw = _safe_year_int(ep.get("end_year"))
        ey = ey_raw if ey_raw is not None else sy
        is_fric = _safe_flag_bool(ep.get("minority_cabinet_flag", False)) or _safe_flag_bool(
            ep.get("coalition_cabinet_flag", False)
        )
        for y in range(sy, max(sy, ey) + 1):
            prev = friction_by_iso_yr.get((iso, y), False)
            friction_by_iso_yr[(iso, y)] = bool(prev or is_fric)

    records: List[Dict[str, Any]] = []
    for ts in _select_sorted_3b_tensors(tensors, allow_usa_benchmark_only=allow_usa_benchmark_only):
        if ts.t_years.size < 8:
            continue
        t_arr = np.asarray(ts.t_years, dtype=np.float64)
        x0 = np.asarray(ts.X[:, 0], dtype=np.float64)
        fin = np.isfinite(t_arr) & np.isfinite(x0)
        if int(np.sum(fin)) < 8:
            continue
        vel = np.abs(compute_causal_velocity_1d(t_arr[fin], ols_detrend_batch(t_arr[fin], x0[fin])))
        yr_fin = np.asarray(ts.year_ref, dtype=np.int32)[fin]
        fric_speeds: List[float] = []
        unif_speeds: List[float] = []
        for idx_y, yr in enumerate(yr_fin):
            vv = float(vel[idx_y])
            if not math.isfinite(vv):
                continue
            key = (ts.country_iso3, int(yr))
            if key not in friction_by_iso_yr:
                continue
            if friction_by_iso_yr[key]:
                fric_speeds.append(vv)
            else:
                unif_speeds.append(vv)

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


def scan_3b3_subspace_rotation_and_local_cycles_v2(
    tensors: Sequence[PoliTensorND],
    *,
    spells_3a_payload: Optional[Mapping[str, Any]] = None,
    usa_bench_3a_payload: Optional[Mapping[str, Any]] = None,
    allow_usa_benchmark_only: bool = False,
) -> Dict[str, Any]:
    """
    Módulo `3B.3`:
      1. Rotación de subespacio `rile` vs `galtan` en `PARTY_POLES_MARPOR` (`n_obs >= 8`), resolviendo
         canales estrictamente por nombre (`marpor_rile_p10`, `marpor_rile_p90`, `marpor_galtan_p10`,
         `marpor_galtan_p90`).
      2. Catálogo desde `3a_spell_results.json` (o `3a_usa_post_stage1_benchmark.json` en modo espejo USA)
         de relojes con `f1_epistemic_status == 'CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL'` y de
         relojes en régimen físico `HOOKE_DAMPED_OR_COUPLED_2D` o `NONLINEAR_DUFFING_OR_HOPF`.
    """
    req_channels = (
        "marpor_rile_p10",
        "marpor_rile_p90",
        "marpor_galtan_p10",
        "marpor_galtan_p90",
    )
    subspace_records: List[Dict[str, Any]] = []
    for ts in _select_sorted_3b_tensors(tensors, allow_usa_benchmark_only=allow_usa_benchmark_only):
        if ts.family != "PARTY_POLES_MARPOR" or ts.t_years.size < 8:
            continue
        cmap = {str(n): i for i, n in enumerate(ts.channel_names)}
        if not all(ch in cmap for ch in req_channels):
            continue

        # Usar X_raw (escala MARPOR [-100, +100] conmensurable) para evitar distorsión por logit M6 canal-a-canal
        rile_p10 = np.asarray(ts.X_raw[:, cmap["marpor_rile_p10"]], dtype=np.float64)
        rile_p90 = np.asarray(ts.X_raw[:, cmap["marpor_rile_p90"]], dtype=np.float64)
        galtan_p10 = np.asarray(ts.X_raw[:, cmap["marpor_galtan_p10"]], dtype=np.float64)
        galtan_p90 = np.asarray(ts.X_raw[:, cmap["marpor_galtan_p90"]], dtype=np.float64)
        t_arr = np.asarray(ts.t_years, dtype=np.float64)
        yr_arr = np.asarray(ts.year_ref, dtype=np.int32)

        fin_mask = (
            np.isfinite(rile_p10)
            & np.isfinite(rile_p90)
            & np.isfinite(galtan_p10)
            & np.isfinite(galtan_p90)
            & np.isfinite(t_arr)
        )
        if int(np.sum(fin_mask)) < 8:
            continue

        t_fin = t_arr[fin_mask]
        yr_fin = yr_arr[fin_mask]
        rile_spread = rile_p90[fin_mask] - rile_p10[fin_mask]
        galtan_spread = galtan_p90[fin_mask] - galtan_p10[fin_mask]

        denom = np.maximum(np.abs(rile_spread) + np.abs(galtan_spread), 1e-12)
        galtan_share = np.abs(galtan_spread) / denom
        mean_share = float(np.mean(galtan_share))

        t_c = t_fin - float(np.mean(t_fin))
        t_den = float(np.dot(t_c, t_c))
        slope_yr = float(np.dot(t_c, galtan_share - mean_share) / t_den) if t_den > 1e-12 else 0.0

        post_mask = yr_fin >= 2008
        n_post = int(np.sum(post_mask))
        if n_post < 2:
            cult_exceeds: Optional[bool] = None
            post_mean_share: Optional[float] = None
        else:
            cult_exceeds = bool(float(np.mean(galtan_spread[post_mask])) > float(np.mean(rile_spread[post_mask])))
            post_mean_share = _safe_round(float(np.mean(galtan_share[post_mask])), 5)

        subspace_records.append(
            {
                "country_iso3": ts.country_iso3,
                "tensor_id": ts.tensor_id,
                "family": ts.family,
                "n_obs": int(t_fin.size),
                "mean_rile_spread": _safe_round(float(np.mean(rile_spread)), 5),
                "mean_galtan_spread": _safe_round(float(np.mean(galtan_spread)), 5),
                "mean_galtan_share": _safe_round(mean_share, 5),
                "galtan_share_slope_per_yr": _safe_round(slope_yr, 6),
                "n_obs_post_2008": n_post,
                "post_2008_mean_galtan_share": post_mean_share,
                "cultural_exceeds_economic_post_2008": cult_exceeds,
                "epistemic_label": EMERGENT_LABEL_V2,
            }
        )

    local_cycles: List[Dict[str, Any]] = []
    hooke_or_nl: List[Dict[str, Any]] = []
    target_law_regimes = {"HOOKE_DAMPED_OR_COUPLED_2D", "NONLINEAR_DUFFING_OR_HOPF"}

    if not allow_usa_benchmark_only and isinstance(spells_3a_payload, Mapping):
        raw_spells = list(spells_3a_payload.get("spells") or [])
        sorted_spells = sorted(
            raw_spells,
            key=lambda sp: (str(sp.get("country_iso3", "")), str(sp.get("tensor_id", ""))),
        )
        for sp in sorted_spells:
            ep_st = str(sp.get("f1_epistemic_status", ""))
            ws_p = sp.get("wsindy_physics") or {}
            law_reg = str(ws_p.get("physical_law_regime", "SUBTHRESHOLD_N"))
            if ep_st == "CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL":
                local_cycles.append(
                    {
                        "country_iso3": sp.get("country_iso3"),
                        "tensor_id": sp.get("tensor_id"),
                        "family": sp.get("family"),
                        "p_gls_bc": sp.get("p_gls_bc"),
                        "f1_q_value_bh": sp.get("f1_q_value_bh"),
                        "estimated_period_yr": sp.get("estimated_period_yr"),
                        "physical_law_regime": law_reg,
                        "epistemic_label": EMERGENT_LABEL_V2,
                    }
                )
            if law_reg in target_law_regimes:
                hooke_or_nl.append(
                    {
                        "country_iso3": sp.get("country_iso3"),
                        "tensor_id": sp.get("tensor_id"),
                        "family": sp.get("family"),
                        "f1_epistemic_status": ep_st,
                        "selected_library": ws_p.get("selected_library"),
                        "physical_law_regime": law_reg,
                        "linear_period_yr": ws_p.get("linear_period_yr"),
                        "bag_prob_complex": ws_p.get("bag_prob_complex"),
                        "epistemic_label": EMERGENT_LABEL_V2,
                    }
                )
    elif allow_usa_benchmark_only and isinstance(usa_bench_3a_payload, Mapping):
        usa_recs = list(usa_bench_3a_payload.get("records") or [])
        sorted_usa_recs = sorted(
            usa_recs,
            key=lambda r: (str(r.get("family", "")), str(r.get("tensor_id", ""))),
        )
        for rec in sorted_usa_recs:
            ws_p = rec.get("wsindy_physics") or {}
            law_reg = str(ws_p.get("physical_law_regime", "SUBTHRESHOLD_N"))
            if law_reg in target_law_regimes:
                hooke_or_nl.append(
                    {
                        "country_iso3": "USA",
                        "tensor_id": rec.get("tensor_id"),
                        "family": rec.get("family"),
                        "selected_library": ws_p.get("selected_library"),
                        "physical_law_regime": law_reg,
                        "linear_period_yr": ws_p.get("linear_period_yr"),
                        "bag_prob_complex": ws_p.get("bag_prob_complex"),
                        "epistemic_label": EMERGENT_LABEL_V2,
                    }
                )

    return {
        "n_party_poles_marpor_evaluated": len(subspace_records),
        "n_cultural_exceeds_economic_post_2008": sum(
            1 for r in subspace_records if r.get("cultural_exceeds_economic_post_2008") is True
        ),
        "subspace_rotation_records": subspace_records,
        "local_cycles_unconfirmed_global_fdr_count": len(local_cycles),
        "local_cycles_unconfirmed_global_fdr": local_cycles,
        "hooke_or_nonlinear_wsindy_clocks_count": len(hooke_or_nl),
        "hooke_or_nonlinear_wsindy_clocks": hooke_or_nl,
        "epistemic_label": EMERGENT_LABEL_V2,
    }


def _detect_pelt_multi_break_years_stage1_style(
    year_ref: np.ndarray,
    x_1d: np.ndarray,
    *,
    fallback_break_year_int: Optional[int],
    min_seg: int = 6,
) -> List[int]:
    """DP exacto multi-ruptura estilo Stage 1 (`min_seg = 6`) cuando `n >= 14`, o `[break_year]` si es más corta."""
    y = np.asarray(x_1d, dtype=np.float64)
    n = int(y.size)
    if n < 14:
        return [int(fallback_break_year_int)] if fallback_break_year_int is not None else []

    # Sumas prefijas sobre serie centrada (varianzas exactas en O(1) por segmento)
    y_c = y - float(np.mean(y))
    cs1 = np.empty(n + 1, dtype=np.float64)
    cs2 = np.empty(n + 1, dtype=np.float64)
    cs1[0] = 0.0
    cs2[0] = 0.0
    np.cumsum(y_c, out=cs1[1:])
    np.cumsum(y_c * y_c, out=cs2[1:])

    pen = 3.0 * math.log(float(n))
    F = np.full(n + 1, np.inf, dtype=np.float64)
    prev = np.zeros(n + 1, dtype=np.int32)
    F[0] = -pen
    for t_end in range(min_seg, n + 1):
        s_arr = np.arange(0, t_end - min_seg + 1, dtype=np.intp)
        valid = np.isfinite(F[s_arr])
        if not bool(np.any(valid)):
            continue
        s_v = s_arr[valid]
        lens = (t_end - s_v).astype(np.float64)
        mean_v = (cs1[t_end] - cs1[s_v]) / lens
        var_v = np.maximum((cs2[t_end] - cs2[s_v]) / lens - mean_v * mean_v, 1e-8)
        cands = F[s_v] + lens * np.log(var_v) + pen
        best_pos = int(np.argmin(cands))
        F[t_end] = float(cands[best_pos])
        prev[t_end] = int(s_v[best_pos])

    cps: List[int] = []
    cur = n
    while cur > 0:
        p_s = int(prev[cur])
        if p_s > 0:
            cps.append(int(year_ref[p_s]))
        cur = p_s
    cps.reverse()
    if not cps and fallback_break_year_int is not None:
        return [int(fallback_break_year_int)]
    return cps


def _break_year_to_wave_window(yr: int) -> str:
    if yr < 1989:
        return "pre_1989"
    if yr <= 1995:
        return "1989_1995"
    if yr <= 2007:
        return "1996_2007"
    if yr <= 2015:
        return "2008_2015"
    return "2016_2026"


def summarize_3b4_break_waves_v2(breaks: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Agrega rupturas `3B.4` por ventana temporal separadas en `tipo_a_counts` y `tipo_b_counts`."""
    tipo_a_counts: Dict[str, int] = {w: 0 for w in BREAK_WAVE_WINDOWS_V2}
    tipo_b_counts: Dict[str, int] = {w: 0 for w in BREAK_WAVE_WINDOWS_V2}
    total_counts: Dict[str, int] = {w: 0 for w in BREAK_WAVE_WINDOWS_V2}
    n_events = 0

    for rec in breaks:
        cc = str(rec.get("causal_class", "B")).strip().upper()
        yrs_raw = rec.get("pelt_multi_break_years")
        if isinstance(yrs_raw, (list, tuple)) and yrs_raw:
            yrs = sorted({int(round(float(y))) for y in yrs_raw if y is not None})
        elif rec.get("break_year") is not None:
            yrs = [int(round(float(rec["break_year"])))]
        else:
            yrs = []
        for y in yrs:
            win = _break_year_to_wave_window(y)
            total_counts[win] += 1
            n_events += 1
            if cc == "A":
                tipo_a_counts[win] += 1
            else:
                tipo_b_counts[win] += 1

    return {
        "windows": list(BREAK_WAVE_WINDOWS_V2),
        "n_series_with_breaks": len(breaks),
        "n_total_break_events": n_events,
        "tipo_a_counts": tipo_a_counts,
        "tipo_b_counts": tipo_b_counts,
        "total_counts": total_counts,
        "epistemic_label": EMERGENT_LABEL_V2,
    }


def scan_3b4_and_3b5_breaks_and_anomalies_v2(
    tensors: Sequence[PoliTensorND],
    *,
    allow_usa_benchmark_only: bool = False,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    breaks: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    for ts in _select_sorted_3b_tensors(tensors, allow_usa_benchmark_only=allow_usa_benchmark_only):
        if ts.t_years.size < 12:
            continue
        t_raw = np.asarray(ts.t_years, dtype=np.float64)
        x_raw = np.asarray(ts.X[:, 0], dtype=np.float64)
        yr_raw = np.asarray(ts.year_ref, dtype=np.int32)
        fin = np.isfinite(t_raw) & np.isfinite(x_raw)
        if int(np.sum(fin)) < 12:
            continue
        t_fin = t_raw[fin]
        x_fin = x_raw[fin]
        yr_fin = yr_raw[fin]
        b_res = detect_single_structural_break_bic(t_fin, x_fin)
        if b_res.get("break_detected"):
            brk_idx = b_res.get("break_index")
            fallback_yr_int: Optional[int] = (
                int(yr_fin[int(brk_idx)])
                if brk_idx is not None
                else (int(round(float(b_res["break_year"]))) if b_res.get("break_year") is not None else None)
            )
            multi_yrs = _detect_pelt_multi_break_years_stage1_style(
                yr_fin,
                x_fin,
                fallback_break_year_int=fallback_yr_int,
                min_seg=6,
            )
            breaks.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    "causal_class": str(ts.causal_class),
                    "break_year": b_res["break_year"],
                    "delta_bic": b_res["delta_bic"],
                    "pelt_multi_break_years": multi_yrs,
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )
        y_det = ols_detrend_batch(t_fin, x_fin)
        sd = max(float(np.std(y_det, ddof=1)), 1e-9)
        z = y_det / sd
        extreme_idx = [int(k) for k in np.where(np.abs(z) >= 2.5)[0]]
        extreme_sorted = sorted(
            extreme_idx,
            key=lambda k: (-abs(float(z[k])), int(yr_fin[k]), k),
        )
        for k in extreme_sorted[:5]:
            anomalies.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    "year_ref": int(yr_fin[k]),
                    "z_score": round(float(z[k]), 4),
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )
    return breaks, anomalies


def scan_3b5_velocity_mad_shocks_v2(
    tensors: Sequence[PoliTensorND],
    *,
    allow_usa_benchmark_only: bool = False,
    z_threshold: float = 3.0,
    top_k_per_series: int = 5,
) -> List[Dict[str, Any]]:
    """Detecta saltos de velocidad normalizados por MAD robusto (`|z_vel_mad| >= 3.0`, top 5 por serie)."""
    shocks: List[Dict[str, Any]] = []
    for ts in _select_sorted_3b_tensors(tensors, allow_usa_benchmark_only=allow_usa_benchmark_only):
        if ts.t_years.size < 8:
            continue
        t_raw = np.asarray(ts.t_years, dtype=np.float64)
        x_raw = np.asarray(ts.X[:, 0], dtype=np.float64)
        yr_raw = np.asarray(ts.year_ref, dtype=np.int32)
        fin = np.isfinite(t_raw) & np.isfinite(x_raw)
        if int(np.sum(fin)) < 8:
            continue
        t_fin = t_raw[fin]
        x_fin = x_raw[fin]
        yr_fin = yr_raw[fin]
        dt = np.maximum(np.diff(t_fin), 1e-6)
        vel = np.diff(x_fin) / np.sqrt(dt)
        med = float(np.median(vel))
        mad = 1.4826 * float(np.median(np.abs(vel - med)))
        std_v = float(np.std(vel))
        scale = max(mad, std_v, 1e-8)
        z_vel = (vel - med) / scale
        cand_idx = [int(k) for k in np.where(np.abs(z_vel) >= float(z_threshold))[0]]
        cand_sorted = sorted(
            cand_idx,
            key=lambda k: (-abs(float(z_vel[k])), int(yr_fin[k + 1]), k),
        )
        for k in cand_sorted[: int(top_k_per_series)]:
            shocks.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    "causal_class": str(ts.causal_class),
                    "year_ref": int(yr_fin[k + 1]),
                    "z_vel_mad": round(float(z_vel[k]), 4),
                    "abs_z_vel_mad": round(abs(float(z_vel[k])), 4),
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )
    return shocks


def scan_3b6_downgraded_approval_conjugate_pairs_v2(
    tensors: Sequence[PoliTensorND],
    *,
    contracts: Gate3V2Contracts,
    master_seed: int,
    n_surr: int = 199,
    cfg: Optional[Gate2Config] = None,
    allow_usa_benchmark_only: bool = False,
) -> Dict[str, Any]:
    """
    Módulo `3B.6` (`R-G2-V2-1 AutoDowngradeTo3B` + ajuste `EAD 3.0 v2.0.2` + `WSINDy` vía `analyze_single_spell`):
      - Evalúa `EAD_DYAD_APPROVAL_QUARTERLY` sobre el plano primario sin suavizar
        `v2_ead_dyad_unsmoothed_vs_stock_d8yr` y reporta `v2_ead_dyad_smoothed_vs_stock_d8yr` como sensibilidad.
      - Evalúa `EXEC_APPROVAL_QUARTERLY` (y `USA_EXEC_APPROVAL_QUARTERLY` si `allow_usa_benchmark_only=True`).
      - Respeta estrictamente `G3-V2-RT18` invocando siempre `analyze_single_spell` para `wsindy_physics`.
    """
    eff_cfg = cfg if cfg is not None else Gate2Config()
    ws_cfg = dataclasses.replace(eff_cfg, gls_n_surrogates=9, chirality_n_surrogates=0)

    def _eval_3b6_wsindy_physics(ps: Any, stage_tag: str) -> Dict[str, Any]:
        if int(ps.t_years.size) < 28:
            return _summarize_wsindy_physics(
                {"status": "WSINDY_SUBUMBRAL_N", "selected_library": "NONE", "identifiable_nonlinear": False}
            )
        rng_ws, _ = stateless_stage_rng(master_seed, ps.tensor_id, "GSJS", stage_tag, 1)
        res_ws = analyze_single_spell(
            ps.t_years,
            ps.X,
            ps.se,
            pair_mode="conjugate_2d",
            noise_regime="GSJS",
            cfg=ws_cfg,
            compute_wwz=False,
            run_wwz_drift=False,
            plane_meta=ps.meta,
            rng=rng_ws,
        )
        return _summarize_wsindy_physics(res_ws.get("wsindy"))

    ead_records: List[Dict[str, Any]] = []
    exec_records: List[Dict[str, Any]] = []
    exec_fams = (
        {"EXEC_APPROVAL_QUARTERLY", "USA_EXEC_APPROVAL_QUARTERLY"}
        if allow_usa_benchmark_only
        else {"EXEC_APPROVAL_QUARTERLY"}
    )

    for ts in _select_sorted_3b_tensors(tensors, allow_usa_benchmark_only=allow_usa_benchmark_only):
        if ts.t_years.size < 16:
            continue
        if ts.family == "EAD_DYAD_APPROVAL_QUARTERLY":
            try:
                ps_u = project_primary_plane_v2(ts, contracts=contracts)
                ps_s = project_ead_smoothed_sensitivity_plane_v2(ts, contracts=contracts)
            except KeyError:
                continue
            rng_u, _ = stateless_stage_rng(master_seed, ts.tensor_id, "GSJS", "3B6_EAD_UNSMOOTHED", 1)
            gm_u = evaluate_phase_geometry_and_chirality(
                ps_u.t_years,
                ps_u.X,
                pair_mode="conjugate_2d",
                n_chirality_surrogates=n_surr,
                rng=rng_u,
            )
            rng_s, _ = stateless_stage_rng(master_seed, ts.tensor_id, "GSJS", "3B6_EAD_SMOOTHED", 1)
            gm_s = evaluate_phase_geometry_and_chirality(
                ps_s.t_years,
                ps_s.X,
                pair_mode="conjugate_2d",
                n_chirality_surrogates=n_surr,
                rng=rng_s,
            )
            ws_u = _eval_3b6_wsindy_physics(ps_u, "3B6_EAD_WSINDY")
            ead_records.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "primary_plane_id": ps_u.plane_id,
                    "lz_unsmoothed": _safe_round(gm_u.get("lz_trap_observed_xy"), 5),
                    "p_chirality_unsmoothed": _safe_round(gm_u.get("chirality_2d_p_value"), 6),
                    "sensitivity_plane_id": ps_s.plane_id,
                    "lz_smoothed_sensitivity": _safe_round(gm_s.get("lz_trap_observed_xy"), 5),
                    "p_chirality_smoothed_sensitivity": _safe_round(gm_s.get("chirality_2d_p_value"), 6),
                    "wsindy_physics": ws_u,
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )
        elif ts.family in exec_fams:
            try:
                ps_x = project_primary_plane_v2(ts, contracts=contracts)
            except KeyError:
                continue
            rng_x, _ = stateless_stage_rng(master_seed, ts.tensor_id, "GSJS", "3B6_EXEC_APPROVAL", 1)
            gm_x = evaluate_phase_geometry_and_chirality(
                ps_x.t_years,
                ps_x.X,
                pair_mode="conjugate_2d",
                n_chirality_surrogates=n_surr,
                rng=rng_x,
            )
            ws_x = _eval_3b6_wsindy_physics(ps_x, "3B6_EXEC_WSINDY")
            exec_records.append(
                {
                    "country_iso3": ts.country_iso3,
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    "plane_id": ps_x.plane_id,
                    "lz_signed_approval": _safe_round(gm_x.get("lz_trap_observed_xy"), 5),
                    "p_chirality_exploratory": _safe_round(gm_x.get("chirality_2d_p_value"), 6),
                    "wsindy_physics": ws_x,
                    "epistemic_label": EMERGENT_LABEL_V2,
                }
            )

    law_regimes_3b6 = [
        str(rec["wsindy_physics"]["physical_law_regime"])
        for rec in (ead_records + exec_records)
        if isinstance(rec.get("wsindy_physics"), Mapping)
    ]
    wsindy_law_counts_3b6 = _count_wsindy_law_regimes(law_regimes_3b6)

    return {
        "auto_downgrade_reason": "R-G2-V2-1_N10_V2_CHIRALITY_FPR_0052_GT_0050",
        "ead_primary_plane": contracts.ead_primary_plane_id,
        "ead_smoothed_sensitivity_plane": contracts.ead_smoothed_sensitivity_plane_id,
        "ead_dyad_records": ead_records,
        "exec_approval_records": exec_records,
        "wsindy_law_counts_3b6": wsindy_law_counts_3b6,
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
    c3a_dir = stage_root / "chamber_3a"
    spells_3a_path = c3a_dir / "3a_spell_results.json"
    spells_3a_payload: Optional[Dict[str, Any]] = (
        json.loads(spells_3a_path.read_text(encoding="utf-8")) if spells_3a_path.is_file() else None
    )
    usa_bench_3a_path = c3a_dir / "3a_usa_post_stage1_benchmark.json"
    usa_bench_3a_payload: Optional[Dict[str, Any]] = (
        json.loads(usa_bench_3a_path.read_text(encoding="utf-8")) if usa_bench_3a_path.is_file() else None
    )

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
        allow_usa_benchmark_only=False,
    )
    m_3b2 = scan_3b2_institutional_friction_v2(
        bundle.virgin_47_rc_tensors,
        bundle.cabinet_episodes_records,
        allow_usa_benchmark_only=False,
    )
    m_3b3 = scan_3b3_subspace_rotation_and_local_cycles_v2(
        bundle.virgin_47_rc_tensors,
        spells_3a_payload=spells_3a_payload,
        allow_usa_benchmark_only=False,
    )
    m_3b4, m_3b5 = scan_3b4_and_3b5_breaks_and_anomalies_v2(
        bundle.virgin_47_rc_tensors,
        allow_usa_benchmark_only=False,
    )
    m_3b4_waves = summarize_3b4_break_waves_v2(m_3b4)
    m_3b5_vel = scan_3b5_velocity_mad_shocks_v2(
        bundle.virgin_47_rc_tensors,
        allow_usa_benchmark_only=False,
    )
    m_3b6 = scan_3b6_downgraded_approval_conjugate_pairs_v2(
        bundle.virgin_47_rc_tensors,
        contracts=ctx.contracts,
        master_seed=ctx.cfg.master_seed,
        n_surr=n_surr_exploratory,
        cfg=ctx.cfg,
        allow_usa_benchmark_only=False,
    )

    usa_rc_tensors = _select_sorted_3b_tensors(
        bundle.usa_benchmark_tensors,
        allow_usa_benchmark_only=True,
    )
    u_3b1 = scan_3b1_cross_couplings_v2(
        usa_rc_tensors,
        master_seed=ctx.cfg.master_seed,
        n_surr=n_surr_exploratory,
        allow_usa_benchmark_only=True,
    )
    u_3b2 = scan_3b2_institutional_friction_v2(
        usa_rc_tensors,
        bundle.cabinet_episodes_records,
        allow_usa_benchmark_only=True,
    )
    u_3b3 = scan_3b3_subspace_rotation_and_local_cycles_v2(
        usa_rc_tensors,
        spells_3a_payload=None,
        usa_bench_3a_payload=usa_bench_3a_payload,
        allow_usa_benchmark_only=True,
    )
    u_3b4, u_3b5 = scan_3b4_and_3b5_breaks_and_anomalies_v2(
        usa_rc_tensors,
        allow_usa_benchmark_only=True,
    )
    u_3b4_waves = summarize_3b4_break_waves_v2(u_3b4)
    u_3b5_vel = scan_3b5_velocity_mad_shocks_v2(
        usa_rc_tensors,
        allow_usa_benchmark_only=True,
    )
    u_3b6 = scan_3b6_downgraded_approval_conjugate_pairs_v2(
        usa_rc_tensors,
        contracts=ctx.contracts,
        master_seed=ctx.cfg.master_seed,
        n_surr=n_surr_exploratory,
        cfg=ctx.cfg,
        allow_usa_benchmark_only=True,
    )

    usa_benchmark_3b_mirror = {
        "country_iso3": "USA",
        "epistemic_role": "BENCHMARK_CALIBRADO_POST_STAGE1",
        "included_in_47_country_q_exploratory": False,
        "n_usa_rc_tensors_scanned": len(usa_rc_tensors),
        "module_3b1_cross_couplings": u_3b1,
        "module_3b2_institutional_friction": u_3b2,
        "module_3b3_subspace_rotation_and_local_cycles": u_3b3,
        "module_3b4_pelt_bic_breaks": u_3b4,
        "module_3b4_wave_summary": u_3b4_waves,
        "module_3b5_z25_anomalies": u_3b5,
        "module_3b5_velocity_mad_shocks": u_3b5_vel,
        "module_3b6_downgraded_approval_pairs": u_3b6,
        "epistemic_label": EMERGENT_LABEL_V2,
    }

    payload_3b = {
        "stage_id": "STAGE2_GLOBAL_47",
        "verified_3a_receipt_sha256": sha256_file(stage_root / "chamber_3a" / "3a_execution_receipt.json"),
        "prereg_sha256": receipt_3a.get("prereg_sha256"),
        "mandatory_epistemic_label": EMERGENT_LABEL_V2,
        "module_3b1_cross_couplings": m_3b1,
        "module_3b2_institutional_friction": m_3b2,
        "module_3b3_subspace_rotation_and_local_cycles": m_3b3,
        "module_3b4_pelt_bic_breaks": m_3b4,
        "module_3b4_wave_summary": m_3b4_waves,
        "module_3b5_z25_anomalies": m_3b5,
        "module_3b5_velocity_mad_shocks": m_3b5_vel,
        "module_3b6_downgraded_approval_pairs": m_3b6,
        "usa_benchmark_3b_mirror": usa_benchmark_3b_mirror,
    }

    c3b_dir = stage_root / "chamber_3b"
    c3b_dir.mkdir(parents=True, exist_ok=True)
    scan_path = c3b_dir / "3b_emergence_scan.json"
    scan_digest = write_json_lf(scan_path, _sanitize_json_tree(payload_3b))
    write_text_lf(c3b_dir / "3b_emergence_scan.sha256", f"{scan_digest}  {scan_path.name}\n")

    return {
        "status": "SEALED_CHAMBER_3B_V2_SCAN",
        "scan_path": str(scan_path),
        "scan_sha256": scan_digest,
    }
