"""Motor jerárquico para la Pregunta #5 (`Q5` / `H1c`: Curvatura y Simetría de Extremos, `D3 = A`).

Integra en `Stage 1 (Q5-USA)`:
  1. Polarización afectiva ciudadana sellada (`v1.2b_anes`):
     - `F10` (`USA_ANES_AFFECT_BIENNIAL`, `1978–2024`, incl. era digital)
     - `F10b` (`USA_ANES_PARTY_AFFECT_LIKES`, `1952–2004`, contraste histórico post-II GM,
       100% elegible en `F3` bajo `SAFEGUARD-3`)
  2. Polos partidistas legislativos (`F3a` Cámara / `F3b` Senado):
     - Plano primario `PLANE_REGISTRY_V12` (`pole_midpoint_dim1` vs `pole_spread_p90_minus_p10`)
     - Colapso de pluralismo interno `dim2` (`pole_midpoint_dim1` vs `-(dem_iqr_dim2 + rep_iqr_dim2)`)
  3. Erosión institucional por cruce exacto `year_ref` (`0` interpolación):
     - `F3a/F3b × F7` y `VDEM_IDEOL × F7` sobre `-v2x_horacc` (en `R` sin logit) y `-state_unbounded(v2x_libdem)`
     - `USA_VDEM_IDEOL` (`v2cacamps`)
  4. Índice con signo de asimetría de extremos `signed_asymmetry in [-1, +1]` + IC95% por *block bootstrap*.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any, Dict, List, Mapping, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliSeries, PoliTensorND
from politopus.extremes import evaluate_extremes_curvature
from politopus.gate3.fdr import HypothesisEntry
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.gate3.power_filter import evaluate_power_eligibility, map_family_to_design_id
from politopus.gate3.vault_loader import build_exact_year_ref_join, project_primary_2d_plane
from politopus.surrogates import ols_detrend_batch


def compute_signed_pole_asymmetry_with_ci(
    t_years: np.ndarray,
    X_2d: np.ndarray,
    *,
    master_seed: int,
    spell_id: str,
    n_boot: int = 399,
) -> Dict[str, Any]:
    """
    Calcula el índice con signo de asimetría derecha vs izquierda en `[q10(I), q90(I)]`:
        A_signed = (|slope_q90| - |slope_q10|) / (|slope_q90| + |slope_q10| + 1e-8) in [-1, +1]
      - `A_signed > +0.35`: asimetría dominada por el polo derecho.
      - `A_signed < -0.35`: asimetría dominada por el polo izquierdo.
      - `|A_signed| <= 0.35` (o `0` dentro del IC95%): convergencia geométrica simétrica (Manifiesto §4).
    """
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    n = t.size
    if n < 10:
        return {"signed_asymmetry": 0.0, "ci95_low": -1.0, "ci95_high": 1.0, "ci95_includes_zero": True}

    def _calc_asym(idx: np.ndarray) -> float:
        ti = t[idx]
        xi = X_2d[idx, 0]
        pi = X_2d[idx, 1]
        i_det = ols_detrend_batch(ti, xi)
        si = max(float(np.std(i_det, ddof=1)), 1e-8)
        sp = max(float(np.std(ols_detrend_batch(ti, pi), ddof=1)), 1e-8)
        ic = i_det / si
        ps = (pi - float(np.mean(pi))) / sp
        tc = (ti - float(np.mean(ti))) / max(float(np.std(ti)), 1e-8)
        X_reg = np.column_stack((np.ones(n, dtype=np.float64), tc, ic, 0.5 * ic * ic))
        beta, _, _, _ = np.linalg.lstsq(X_reg, ps, rcond=None)
        b1, gam = float(beta[2]), float(beta[3])
        q10 = float(np.quantile(ic, 0.10))
        q90 = float(np.quantile(ic, 0.90))
        s_left = abs(b1 + gam * q10)
        s_right = abs(b1 + gam * q90)
        return float((s_right - s_left) / max(s_right + s_left, 1e-8))

    base_idx = np.arange(n, dtype=np.intp)
    a_obs = _calc_asym(base_idx)

    blk = max(3, int(round(math.sqrt(float(n)))))
    n_blk = int(math.ceil(float(n) / float(blk)))
    max_s = max(1, n - blk + 1)
    u64 = int.from_bytes(hashlib.blake2b(f"{spell_id}|Q5_ASYM".encode("utf-8"), digest_size=8).digest(), "little")
    rng = np.random.default_rng(np.random.SeedSequence([int(master_seed), u64]))

    boots = np.empty(int(n_boot), dtype=np.float64)
    for b_i in range(int(n_boot)):
        starts = rng.integers(0, max_s, size=n_blk)
        idx_b = np.concatenate([np.arange(s, s + blk) for s in starts])[:n]
        boots[b_i] = _calc_asym(idx_b)

    lo = float(np.quantile(boots, 0.025))
    hi = float(np.quantile(boots, 0.975))
    return {
        "signed_asymmetry": round(a_obs, 5),
        "ci95_low": round(lo, 5),
        "ci95_high": round(hi, 5),
        "ci95_includes_zero": bool(lo <= 0.0 <= hi),
    }


def _run_h1c_series_bc(
    ps: PoliSeries,
    *,
    outcome_domain: str,
    pool: str,
    base_family_for_power: str,
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    b_base: int,
    b_max: int,
    escalation_p_threshold: float,
) -> Tuple[HypothesisEntry, Dict[str, Any]]:
    def _eval_ext(n_surr: int, rng: np.random.Generator) -> tuple[float, Dict[str, Any]]:
        res = evaluate_extremes_curvature(
            ps.t_years,
            ps.X,
            hac_max_lags=cfg.extremes_hac_max_lags,
            vertex_quantiles=cfg.extremes_vertex_quantile_bounds,
            n_surrogates=n_surr,
            alpha=cfg.extremes_alpha,
            rng=rng,
        )
        return float(res["p_value"]), {
            "gamma_d2p_di2": round(float(res["gamma_d2p_di2"]), 5),
            "t_hac": round(float(res["t_hac"]), 4),
            "lind_mehlum_two_poles": bool(res["lind_mehlum_two_poles"]),
            "vertex_ic": res.get("vertex_ic"),
        }

    bc = run_besag_clifford_two_stage(
        master_seed=cfg.master_seed,
        spell_id=ps.tensor_id,
        noise_regime="GSJS",
        test_id="H1C_EXTREMES_CURVATURE",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
        eval_fn=_eval_ext,
    )
    asym = compute_signed_pole_asymmetry_with_ci(
        ps.t_years, ps.X, master_seed=cfg.master_seed, spell_id=ps.tensor_id
    )
    lm_ok = bool(bc.payload["lind_mehlum_two_poles"] and float(bc.payload["gamma_d2p_di2"]) > 0.0)
    ext_gate_ok = bool(lm_ok and bc.p_bc <= float(cfg.extremes_alpha))
    des_id = map_family_to_design_id(base_family_for_power, ps.t_years)
    # SAFEGUARD-3: en F3 (H1c), evaluate_power_eligibility mantiene elegibles a F10b (G5) y F9 (G12)
    pow_el = evaluate_power_eligibility(des_id, "F3", prereg)

    uid = f"F3::{pool}::{ps.tensor_id}"
    entry = HypothesisEntry(
        hypothesis_uid=uid,
        pool=pool,
        fdr_family="F3",
        spell_id=ps.tensor_id,
        family_name=base_family_for_power,
        test_label=f"Q5_H1C_{outcome_domain}",
        p_value_gsjs=bc.p_bc,
        structural_gates_passed_gsjs=ext_gate_ok,
        confirmed_mean_se2=bool(ext_gate_ok and not pow_el.pessimistic_not_robust),
        power=pow_el,
        extra={
            "outcome_domain": outcome_domain,
            "signed_asymmetry": asym["signed_asymmetry"],
            "ci95_includes_zero": asym["ci95_includes_zero"],
        },
    )
    rec_out = {
        "uid": uid,
        "tensor_id": ps.tensor_id,
        "family": base_family_for_power,
        "channels": list(ps.channel_names),
        "outcome_domain": outcome_domain,
        "p_bc": bc.p_bc,
        **bc.payload,
        **asym,
    }
    return entry, rec_out


def build_q5_hypothesis_entries_and_outputs(
    *,
    scope: str,
    tensors: Sequence[PoliTensorND],
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Tuple[List[HypothesisEntry], List[Dict[str, Any]]]:
    entries: List[HypothesisEntry] = []
    q5_records: List[Dict[str, Any]] = []

    h1c_primary_families = {
        "VDEM_IDEOL",
        "VPARTY_ELECTION",
        "USA_PARTY_POLES_HOUSE",
        "USA_PARTY_POLES_SENATE",
        "USA_ANES_AFFECT_BIENNIAL",
        "USA_ANES_PARTY_AFFECT_LIKES",
    }
    s1_countries = {"USA", "GBR", "CRI", "SWE", "NLD", "DEU"}

    by_fam_usa: Dict[str, List[PoliTensorND]] = {}
    for ts in tensors:
        if ts.country_iso3 == "USA":
            by_fam_usa.setdefault(ts.family, []).append(ts)

    for ts in tensors:
        if ts.family not in h1c_primary_families:
            continue
        ps = project_primary_2d_plane(ts)
        pool = "CONTINUATION_S1_FULL" if ts.country_iso3 in s1_countries else "PRIMARY_BLIND"
        ent, rec = _run_h1c_series_bc(
            ps,
            outcome_domain="POLARIZATION_OR_AFFECT",
            pool=pool,
            base_family_for_power=ts.family,
            prereg=prereg,
            cfg=cfg,
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
        )
        entries.append(ent)
        q5_records.append(rec)

        # Sub-proyección dedicada en F3a/F3b: colapso de pluralismo interno -(dem_iqr_dim2 + rep_iqr_dim2)
        if ts.family in {"USA_PARTY_POLES_HOUSE", "USA_PARTY_POLES_SENATE"}:
            cmap = {n: i for i, n in enumerate(ts.channel_names)}
            if {"dem_median_dim1", "rep_median_dim1", "dem_iqr_dim2", "rep_iqr_dim2"}.issubset(cmap):
                mid_i = 0.5 * (ts.X[:, cmap["dem_median_dim1"]] + ts.X[:, cmap["rep_median_dim1"]])
                collapse_d2 = -0.5 * (ts.X[:, cmap["dem_iqr_dim2"]] + ts.X[:, cmap["rep_iqr_dim2"]])
                ps_d2 = PoliSeries(
                    tensor_id=f"{ts.tensor_id}__DIM2_PLURALISM_COLLAPSE",
                    relpath=ts.relpath,
                    country_iso3=ts.country_iso3,
                    family=ts.family,
                    clock_type=ts.clock_type,
                    causal_class="B",
                    se_semantics=ts.se_semantics,
                    pair_mode="ideology_polarization",
                    channel_names=("pole_midpoint_dim1", "neg_mean_iqr_dim2"),
                    t_years=ts.t_years,
                    year_ref=ts.year_ref,
                    X=np.ascontiguousarray(np.column_stack((mid_i, collapse_d2)), dtype=np.float64),
                    X_raw=np.ascontiguousarray(np.column_stack((mid_i, collapse_d2)), dtype=np.float64),
                    se=np.full((ts.t_years.size, 2), np.nan, dtype=np.float64),
                    exog_shock_flag=ts.exog_shock_flag,
                    meta={"projected_plane_id": "dim2_pluralism_collapse", "derivative_guard_passed": True},
                    derivative_guard_passed=True,
                    plane_id="dim2_pluralism_collapse",
                )
                ent_d2, rec_d2 = _run_h1c_series_bc(
                    ps_d2,
                    outcome_domain="POLARIZATION_OR_AFFECT",
                    pool="CONTINUATION_S1_FULL",
                    base_family_for_power=ts.family,
                    prereg=prereg,
                    cfg=cfg,
                    b_base=b_base,
                    b_max=b_max,
                    escalation_p_threshold=escalation_p_threshold,
                )
                entries.append(ent_d2)
                q5_records.append(rec_d2)

    # Cruces exactos year_ref en USA con F7 (USA_INST_EROSION_ANNUAL: -v2x_horacc en R sin logit, -v2x_libdem)
    f7_list = by_fam_usa.get("USA_INST_EROSION_ANNUAL", [])
    if f7_list:
        ts_f7 = max(f7_list, key=lambda s: s.t_years.size)
        for left_fam, left_ch in (
            ("VDEM_IDEOL", "vdem_econ_lr"),
            ("USA_PARTY_POLES_HOUSE", "rep_p90_dim1"),
            ("USA_PARTY_POLES_HOUSE", "dem_p10_dim1"),
            ("USA_PARTY_POLES_SENATE", "rep_p90_dim1"),
        ):
            for ts_l in by_fam_usa.get(left_fam, []):
                for r_ch in ("v2x_horacc", "v2x_libdem"):
                    joined = build_exact_year_ref_join(
                        ts_l,
                        left_ch,
                        ts_f7,
                        r_ch,
                        invert_right_sign=True,
                        pair_mode="ideology_polarization",
                        join_id=f"Q5_{left_fam}_{left_ch}_X_NEG_{r_ch}",
                    )
                    if joined is not None:
                        ent_j, rec_j = _run_h1c_series_bc(
                            joined,
                            outcome_domain="INSTITUTIONAL_EROSION",
                            pool="CONTINUATION_S1_FULL",
                            base_family_for_power=left_fam,
                            prereg=prereg,
                            cfg=cfg,
                            b_base=b_base,
                            b_max=b_max,
                            escalation_p_threshold=escalation_p_threshold,
                        )
                        entries.append(ent_j)
                        q5_records.append(rec_j)

    return entries, q5_records


def resolve_manifesto_q5_verdict(
    *,
    scope: str,
    q5_records: Sequence[Mapping[str, Any]],
    fdr_ledger: Mapping[str, Any],
    symmetry_threshold_abs: float = 0.35,
) -> Dict[str, Any]:
    by_uid = fdr_ledger.get("by_uid", {})

    conf_pol = [
        r for r in q5_records
        if r.get("outcome_domain") == "POLARIZATION_OR_AFFECT"
        and bool(by_uid.get(str(r["uid"]), {}).get("confirmed_g3", False))
    ]
    conf_ero = [
        r for r in q5_records
        if r.get("outcome_domain") == "INSTITUTIONAL_EROSION"
        and bool(by_uid.get(str(r["uid"]), {}).get("confirmed_g3", False))
    ]
    all_conf = conf_pol + conf_ero

    symmetric_confirmed = all(
        abs(float(r.get("signed_asymmetry", 0.0))) <= float(symmetry_threshold_abs)
        or bool(r.get("ci95_includes_zero", False))
        for r in all_conf
    ) if all_conf else False

    if len(conf_pol) >= 1 and len(conf_ero) >= 1 and symmetric_confirmed:
        verdict = "CONFIRMADA"
    elif len(all_conf) >= 1:
        verdict = "MATIZADA"
    else:
        verdict = "REFUTADA"

    f10_summary = [r for r in q5_records if r.get("family") == "USA_ANES_AFFECT_BIENNIAL"]
    f10b_summary = [r for r in q5_records if r.get("family") == "USA_ANES_PARTY_AFFECT_LIKES"]

    return {
        "question_id": "Q5_USA" if scope == "usa-only" else "Q5_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "confirmed_polarization_affect_count": len(conf_pol),
        "confirmed_institutional_erosion_count": len(conf_ero),
        "symmetry_holds_within_035_or_ci": bool(symmetric_confirmed),
        "f10_digital_era_1978_2024_records": f10_summary,
        "f10b_historical_1952_2004_records": f10b_summary,
        "all_q5_tests_count": len(q5_records),
    }
