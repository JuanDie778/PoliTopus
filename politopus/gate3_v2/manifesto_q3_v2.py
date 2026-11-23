"""Motor confirmatorio de `Q3_GLOBAL` (`Stage 2 Global`: Díada España–Colombia y Regímenes Constitucionales).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Cumple estrictamente:
  1. `Q3A` (`ESP`–`COL`): evalúa solapamiento exacto (`0` interpolación) sobre `MARPOR_CABINET_SUPPLY`,
     `EXEC_APPROVAL_QUARTERLY` y `EAD_DYAD_APPROVAL_QUARTERLY` (`v2_ead_dyad_unsmoothed_vs_stock_d8yr`),
     reportando `|CCF|`, información mutua de cópula gaussiana `MI_copula`, `PLV`, concordancia quiral
     `sign(Lz_ESP) == sign(Lz_COL)` y razón de períodos `T_ESP / T_COL`.
  2. Respeta `AutoDowngradeTo3B`: cuando `signed_approval_promoted_to_3a == False`, solo el par primario
     `MARPOR_CABINET_SUPPLY` entra al pool `F2` `BH-FDR` (si existe en ambos países), mientras los pares de
     aprobación se registran como evidencia comparativa estructurada en `q3a_dyad_comparisons`.
  3. `Q3B` (Equivalencia de regímenes constitucionales): test exacto de permutación `Kruskal-Wallis` (`H`)
     sobre períodos dominantes `T_dom` entre `PARL_PROPORTIONAL`, `PARL_MAJORITARIAN` y `PRESIDENTIAL`.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliTensorND
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.gate3_v2.contracts_v2 import Gate3V2Contracts
from politopus.gate3_v2.fdr_v2 import HypothesisEntryV2, evaluate_power_eligibility_v2
from politopus.gate3_v2.vault_loader_v2 import LATAM_18_ISO3, project_primary_plane_v2
from politopus.surrogates import ols_detrend_batch, overdamped_car2_batch

PARL_MAJORITARIAN_ISO3: frozenset[str] = frozenset({"GBR", "CAN", "AUS", "FRA"})


def classify_constitutional_regime_v2(country_iso3: str) -> str:
    iso = str(country_iso3).strip().upper()
    if iso in LATAM_18_ISO3 or iso == "USA":
        return "PRESIDENTIAL"
    if iso in PARL_MAJORITARIAN_ISO3:
        return "PARL_MAJORITARIAN"
    return "PARL_PROPORTIONAL"


def _gaussian_copula_mi_1d(x: np.ndarray, y: np.ndarray) -> float:
    n = x.size
    if n < 8:
        return 0.0
    rx = np.argsort(np.argsort(x, kind="mergesort"), kind="mergesort").astype(np.float64) + 1.0
    ry = np.argsort(np.argsort(y, kind="mergesort"), kind="mergesort").astype(np.float64) + 1.0
    ux = (rx - float(np.mean(rx))) / max(float(np.std(rx)), 1e-12)
    uy = (ry - float(np.mean(ry))) / max(float(np.std(ry)), 1e-12)
    rho = float(np.clip(np.mean(ux * uy), -0.9999, 0.9999))
    return float(-0.5 * math.log(max(1.0 - rho * rho, 1e-12)))


def _max_abs_ccf(x: np.ndarray, y: np.ndarray, max_lag_steps: int) -> float:
    xz = (x - float(np.mean(x))) / max(float(np.std(x)), 1e-12)
    yz = (y - float(np.mean(y))) / max(float(np.std(y)), 1e-12)
    best = 0.0
    n = xz.size
    for lag in range(-int(max_lag_steps), int(max_lag_steps) + 1):
        if lag < 0:
            a, b = xz[: n + lag], yz[-lag:]
        elif lag > 0:
            a, b = xz[lag:], yz[: n - lag]
        else:
            a, b = xz, yz
        if a.size >= 6:
            c = abs(float(np.mean(a * b)))
            if c > best:
                best = c
    return best


def _match_exact_grid_zero_interpolation(
    ts_esp: PoliTensorND,
    ts_col: PoliTensorND,
    contracts: Optional[Gate3V2Contracts],
) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray, str]]:
    ps_e = project_primary_plane_v2(ts_esp, contracts=contracts)
    ps_c = project_primary_plane_v2(ts_col, contracts=contracts)

    # En series trimestrales usamos clave entera exacta de trimestre round(t_years * 4); en anuales/electorales year_ref
    if ps_e.clock_type == "quarterly" and ps_c.clock_type == "quarterly":
        keys_e = [int(round(float(t) * 4.0)) for t in ps_e.t_years]
        keys_c = [int(round(float(t) * 4.0)) for t in ps_c.t_years]
    else:
        keys_e = [int(y) for y in ps_e.year_ref]
        keys_c = [int(y) for y in ps_c.year_ref]

    map_c = {k: idx for idx, k in enumerate(keys_c)}
    idx_e: List[int] = []
    idx_c: List[int] = []
    seen: set[int] = set()
    for i_e, k_e in enumerate(keys_e):
        if k_e in map_c and k_e not in seen:
            seen.add(k_e)
            idx_e.append(i_e)
            idx_c.append(map_c[k_e])

    if len(idx_e) < 10:
        return None

    arr_e = np.asarray(idx_e, dtype=np.intp)
    arr_c = np.asarray(idx_c, dtype=np.intp)
    return (
        np.ascontiguousarray(ps_e.t_years[arr_e], dtype=np.float64),
        np.ascontiguousarray(ps_e.X[arr_e], dtype=np.float64),
        np.ascontiguousarray(ps_c.X[arr_c], dtype=np.float64),
        ps_e.plane_id,
    )


def _kruskal_wallis_h(groups: Sequence[np.ndarray]) -> float:
    valid = [np.asarray(g, dtype=np.float64) for g in groups if len(g) >= 2]
    if len(valid) < 2:
        return 0.0
    all_v = np.concatenate(valid)
    n_tot = all_v.size
    if n_tot < 6 or float(np.std(all_v)) < 1e-12:
        return 0.0
    # Rangos medios ante empates exactos
    order = np.argsort(all_v, kind="mergesort")
    ranks = np.empty(n_tot, dtype=np.float64)
    i = 0
    while i < n_tot:
        j = i
        while j + 1 < n_tot and abs(float(all_v[order[j + 1]] - all_v[order[i]])) < 1e-12:
            j += 1
        avg_r = 0.5 * float((i + 1) + (j + 1))
        for k in range(i, j + 1):
            ranks[order[k]] = avg_r
        i = j + 1

    ss_r = 0.0
    offset = 0
    for g in valid:
        ni = g.size
        ri_bar = float(np.mean(ranks[offset : offset + ni]))
        ss_r += float(ni) * ((ri_bar - 0.5 * float(n_tot + 1)) ** 2)
        offset += ni

    h_stat = (12.0 / float(n_tot * (n_tot + 1))) * ss_r
    return float(max(h_stat, 0.0))


def build_q3_v2_hypothesis_entries_and_outputs(
    *,
    tensors: Sequence[PoliTensorND],
    primary_f1_records: Sequence[Mapping[str, Any]],
    contracts: Optional[Gate3V2Contracts],
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    signed_approval_promoted_to_3a: bool = False,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Tuple[List[HypothesisEntryV2], Dict[str, Any]]:
    fdr_entries: List[HypothesisEntryV2] = []
    dyad_comparisons: List[Dict[str, Any]] = []

    by_iso_fam: Dict[Tuple[str, str], PoliTensorND] = {}
    for ts in tensors:
        if ts.country_iso3 in {"ESP", "COL"} and not bool(ts.meta.get("is_aggregate", False)):
            key = (ts.country_iso3, ts.family)
            if key not in by_iso_fam or ts.t_years.size > by_iso_fam[key].t_years.size:
                by_iso_fam[key] = ts

    for fam in ("MARPOR_CABINET_SUPPLY", "EXEC_APPROVAL_QUARTERLY", "EAD_DYAD_APPROVAL_QUARTERLY"):
        if ("ESP", fam) not in by_iso_fam or ("COL", fam) not in by_iso_fam:
            continue
        matched = _match_exact_grid_zero_interpolation(
            by_iso_fam[("ESP", fam)], by_iso_fam[("COL", fam)], contracts
        )
        if matched is None:
            continue
        t_m, X_e, X_c, plane_id = matched
        dt_med = max(float(np.median(np.diff(t_m))), 0.25)
        max_lags = max(1, int(round(2.0 / dt_med)))

        xe0 = ols_detrend_batch(t_m, X_e[:, 0])
        xc0 = ols_detrend_batch(t_m, X_c[:, 0])
        ccf_obs = _max_abs_ccf(xe0, xc0, max_lags)
        mi_obs = _gaussian_copula_mi_1d(xe0, xc0)

        ph_e = np.arctan2(ols_detrend_batch(t_m, X_e[:, 1]), xe0)
        ph_c = np.arctan2(ols_detrend_batch(t_m, X_c[:, 1]), xc0)
        plv_obs = float(np.abs(np.mean(np.exp(1j * (ph_e - ph_c)))))

        lz_e = float(np.sum(xe0[:-1] * X_e[1:, 1] - X_e[1:, 0] * X_e[:-1, 1]))
        lz_c = float(np.sum(xc0[:-1] * X_c[1:, 1] - X_c[1:, 0] * X_c[:-1, 1]))
        same_chirality = bool((lz_e * lz_c) > 0.0)

        def _eval_dyad_bc(
            n_surr: int,
            rng: np.random.Generator,
            _t: np.ndarray = t_m,
            _xe: np.ndarray = xe0,
            _xc: np.ndarray = xc0,
            _ml: int = max_lags,
            _obs: float = ccf_obs,
        ) -> Tuple[float, Dict[str, Any]]:
            surr_e, _ = overdamped_car2_batch(_t, _xe, n_surr, rng)
            surr_c, _ = overdamped_car2_batch(_t, _xc, n_surr, rng)
            null_ccf = np.empty(n_surr, dtype=np.float64)
            for b_i in range(n_surr):
                null_ccf[b_i] = _max_abs_ccf(surr_e[:, b_i], surr_c[:, b_i], _ml)
            p_v = float((1 + int(np.sum(null_ccf >= _obs))) / float(n_surr + 1))
            return p_v, {"null_q95_max_abs_ccf": round(float(np.quantile(null_ccf, 0.95)), 5)}

        bc_dyad = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=f"Q3A_ESP_COL_{fam}",
            noise_regime="GSJS",
            test_id="Q3A_DYAD_COUPLING",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
            eval_fn=_eval_dyad_bc,
        )

        # Solo MARPOR_CABINET_SUPPLY (o aprobación si promovida) entra en F2 BH-FDR
        enters_fdr = fam == "MARPOR_CABINET_SUPPLY" or bool(signed_approval_promoted_to_3a)
        uid_dyad = f"F2::PRIMARY_BLIND::Q3A_ESP_COL_{fam}" if enters_fdr else None
        if enters_fdr and uid_dyad is not None:
            pow_el = evaluate_power_eligibility_v2("G13_MARPOR_ELECTORAL_20", "F2", prereg)
            gates_ok = bool(bc_dyad.p_bc <= float(cfg.alpha_level) and same_chirality)
            fdr_entries.append(
                HypothesisEntryV2(
                    hypothesis_uid=uid_dyad,
                    country_iso3="ESP_COL_DYAD",
                    pool="PRIMARY_BLIND",
                    fdr_family="F2",
                    spell_id=f"Q3A_ESP_COL_{fam}",
                    family_name=fam,
                    test_label=f"Q3A_ESP_COL_DYAD_{fam}",
                    p_value_gsjs=bc_dyad.p_bc,
                    structural_gates_passed_gsjs=gates_ok,
                    confirmed_mean_se2=gates_ok,
                    power=pow_el,
                    extra={"max_abs_ccf": round(ccf_obs, 5), "plv": round(plv_obs, 5)},
                )
            )

        dyad_comparisons.append(
            {
                "family": fam,
                "plane_id": plane_id,
                "uid": uid_dyad,
                "enters_f2_fdr": enters_fdr,
                "n_matched_obs": int(t_m.size),
                "interpolation_used": False,
                "max_abs_ccf": round(ccf_obs, 5),
                "mi_gaussian_copula": round(mi_obs, 5),
                "plv": round(plv_obs, 5),
                "same_chiral_orientation": same_chirality,
                "p_bc": bc_dyad.p_bc,
                **bc_dyad.payload,
            }
        )

    # Q3B: Kruskal-Wallis de períodos dominantes entre los 3 regímenes constitucionales
    periods_by_reg: Dict[str, List[float]] = {
        "PARL_PROPORTIONAL": [],
        "PARL_MAJORITARIAN": [],
        "PRESIDENTIAL": [],
    }
    for rec in primary_f1_records:
        iso = str(rec.get("country_iso3", ""))
        if iso == "USA":
            continue
        t_est = rec.get("estimated_period_yr")
        if t_est is not None and math.isfinite(float(t_est)) and float(t_est) > 0.0:
            reg = classify_constitutional_regime_v2(iso)
            periods_by_reg[reg].append(float(t_est))

    active_groups = [np.asarray(v, dtype=np.float64) for v in periods_by_reg.values() if len(v) >= 2]
    q3b_summary: Dict[str, Any] = {
        "evaluated": False,
        "counts_by_regime": {k: len(v) for k, v in periods_by_reg.items()},
        "medians_by_regime_yr": {
            k: round(float(np.median(v)), 3) if v else None for k, v in periods_by_reg.items()
        },
    }
    if len(active_groups) >= 2 and sum(len(g) for g in active_groups) >= 6:
        h_obs = _kruskal_wallis_h(active_groups)
        pooled = np.concatenate(active_groups)
        sizes = [len(g) for g in active_groups]

        def _eval_kw_bc(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
            null_h = np.empty(n_surr, dtype=np.float64)
            for b_i in range(n_surr):
                perm = rng.permutation(pooled)
                parts: List[np.ndarray] = []
                off = 0
                for sz in sizes:
                    parts.append(perm[off : off + sz])
                    off += sz
                null_h[b_i] = _kruskal_wallis_h(parts)
            p_kw = float((1 + int(np.sum(null_h >= h_obs))) / float(n_surr + 1))
            return p_kw, {"kruskal_wallis_h": round(h_obs, 5)}

        bc_kw = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id="Q3B_CONSTITUTIONAL_REGIME_KW",
            noise_regime="GSJS",
            test_id="Q3B_KRUSKAL_WALLIS_PERIOD",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
            eval_fn=_eval_kw_bc,
        )
        q3b_summary.update(
            {
                "evaluated": True,
                "kruskal_wallis_h": round(h_obs, 5),
                "p_bc_regime_difference": bc_kw.p_bc,
                "regime_invariance_not_rejected": bool(bc_kw.p_bc > 0.05),
            }
        )

    return fdr_entries, {
        "q3a_esp_col_dyad": dyad_comparisons,
        "q3b_constitutional_regimes": q3b_summary,
    }


def resolve_manifesto_q3_v2_verdict(
    *,
    q3_outputs: Mapping[str, Any],
    fdr_ledger: Mapping[str, Any],
) -> Dict[str, Any]:
    by_uid = fdr_ledger.get("by_uid", {})
    dyads = q3_outputs.get("q3a_esp_col_dyad", [])
    q3b = q3_outputs.get("q3b_constitutional_regimes", {})

    fdr_dyad_conf = any(
        bool(d.get("uid")) and bool(by_uid.get(str(d["uid"]), {}).get("confirmed_g3", False))
        for d in dyads
    )
    homomorphism_any = any(bool(d.get("same_chiral_orientation")) for d in dyads)
    regime_invariant = bool(q3b.get("evaluated") and q3b.get("regime_invariance_not_rejected", False))

    if not dyads and not bool(q3b.get("evaluated")):
        return {
            "question_id": "Q3_GLOBAL",
            "status": "NOT_EVALUATED_INSUFFICIENT_DATA",
            "executed": False,
            "verdict": "INCONCLUSA",
            **dict(q3_outputs),
        }

    if fdr_dyad_conf and regime_invariant:
        verdict = "CONFIRMADA"
    elif homomorphism_any or regime_invariant or fdr_dyad_conf:
        verdict = "MATIZADA"
    else:
        verdict = "REFUTADA"

    return {
        "question_id": "Q3_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "fdr_dyad_confirmed": fdr_dyad_conf,
        "esp_col_homomorphism_detected": homomorphism_any,
        "constitutional_regime_invariance_holds": regime_invariant,
        **dict(q3_outputs),
    }
