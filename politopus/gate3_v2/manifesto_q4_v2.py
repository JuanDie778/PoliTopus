"""Motor confirmatorio de `Q4_GLOBAL` (`Stage 2 Global`: Aceleración Histórica y Desgaste Intra-Mandato, `v2.0.2`).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Cumple estrictamente:
  1. `Arm 4B.1` (`GLOBAL_CABINET_SURVIVAL_PANEL`): invoca `fit_cloglog_panel_fe_enp` (`politopus.panel_fe_v2`)
     separando el efecto mecánico de fragmentación `ENP` (`beta_enp`) del salto post-1996 neto (`beta_era_net`),
     y propagando `ConstructValidityViolationError` (`G3-V2-RT16`) ante violaciones Anti-Tony-Blair (`COL 1958–1974`)
     o inclusión ilegal de `caretaker_flag` / `constitutional_pact_turnover` / `USA`.
  2. `Arm 4B.2` (**ajuste `v2.0.2` EAD 3.0 habilitado**): acepta tanto `EXEC_APPROVAL_QUARTERLY`
     (`raw_net_approval_qtr`, `exec_unsigned_tenure_qtr_sawtooth`, prioridad 1) como
     `EAD_DYAD_APPROVAL_QUARTERLY` (`5` canales: `raw_net_ead_unsmoothed_qtr`,
     `exec_unsigned_tenure_qtr_sawtooth`, prioridad 2), máximo `1` serie por país no-USA, ejecutando:
       - `4B.2a`: pendiente de desgaste `tenure * era_1996` con `t_HAC` Newey-West + *moving-block bootstrap*.
       - `4B.2b`: `evaluate_intra_term_iqr_compression` (`delta_IQR < 0`) con permutación intra-país.
  3. `Arm 4A`: deriva secular `WWZ` (`slope < -0.035`) únicamente cuando `Span >= 75.0 yr` y `confirmed_g3` en `F1`.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliTensorND
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.gate3_v2.exceptions_v2 import ConstructValidityViolationError
from politopus.gate3_v2.fdr_v2 import (
    HypothesisEntryV2,
    evaluate_power_eligibility_v2,
    map_family_to_design_id_v2,
    pool_for_country_v2,
)
from politopus.noise import compute_dual_observation_weights
from politopus.panel_fe_v2 import (
    evaluate_intra_term_iqr_compression,
    fit_cloglog_panel_fe_enp,
)
from politopus.spectral import compute_wwz_morlet
from politopus.surrogates import ols_detrend_batch

ARM_4B2_ELIGIBLE_SPECS: Tuple[Tuple[str, str, str], ...] = (
    ("EXEC_APPROVAL_QUARTERLY", "raw_net_approval_qtr", "exec_unsigned_tenure_qtr_sawtooth"),
    ("USA_EXEC_APPROVAL_QUARTERLY", "gallup_net_approval", "exec_unsigned_tenure_qtr_sawtooth"),
    ("USA_EXEC_APPROVAL_QUARTERLY", "gallup_net_approval", "exec_signed_tenure_qtr_sawtooth"),
    ("USA_EXEC_APPROVAL_QUARTERLY", "raw_net_approval_qtr", "exec_unsigned_tenure_qtr_sawtooth"),
    ("EAD_DYAD_APPROVAL_QUARTERLY", "raw_net_ead_unsmoothed_qtr", "exec_unsigned_tenure_qtr_sawtooth"),
)


def _is_sensitivity_r2_tensor_q4(ts: PoliTensorND) -> bool:
    rel_norm = f"/{str(ts.relpath).replace(chr(92), '/')}".lower()
    if "/sensitivity_r2/" in rel_norm:
        return True
    if str(ts.split_visibility) == "SENSITIVITY_R2_QUARANTINED":
        return True
    if str(ts.meta.get("split_visibility", "")) == "SENSITIVITY_R2_QUARANTINED":
        return True
    if str(ts.meta.get("regime_rule", "")).upper() == "R2":
        return True
    return False


def extract_arm_4b2_country_series_v2(
    tensors: Sequence[PoliTensorND],
    *,
    allow_usa_benchmark_only: bool = False,
) -> List[Dict[str, Any]]:
    """
    Extrae como máximo `1` serie trimestral de aprobación cruda + contador `sawtooth` sin signo por país:
      - `allow_usa_benchmark_only=False` (default): países no-USA (`EXEC_APPROVAL_QUARTERLY`,
        `EAD_DYAD_APPROVAL_QUARTERLY`).
      - `allow_usa_benchmark_only=True`: exclusivamente `USA` (sin agregados ni `sensitivity_R2`),
        admitiendo también `USA_EXEC_APPROVAL_QUARTERLY` si sus canales de aprobación cruda y `sawtooth`
        están presentes.
    Mapea la aprobación cruda a la clave canónica `'raw_net_approval_qtr'` exigida por `panel_fe_v2`.
    """
    active_specs = (
        ARM_4B2_ELIGIBLE_SPECS
        if allow_usa_benchmark_only
        else tuple(spec for spec in ARM_4B2_ELIGIBLE_SPECS if spec[0] != "USA_EXEC_APPROVAL_QUARTERLY")
    )
    eligible_fams = {spec[0] for spec in active_specs}

    by_iso_fam: Dict[Tuple[str, str], List[PoliTensorND]] = {}
    all_isos: set[str] = set()
    sorted_tensors = sorted(
        tensors,
        key=lambda s: (str(s.country_iso3), str(s.family), -int(s.t_years.size), str(s.tensor_id)),
    )
    for ts in sorted_tensors:
        if bool(ts.meta.get("is_aggregate", False)):
            continue
        if allow_usa_benchmark_only:
            if ts.country_iso3 != "USA" or _is_sensitivity_r2_tensor_q4(ts):
                continue
        else:
            if ts.country_iso3 == "USA":
                continue
        if ts.family in eligible_fams:
            all_isos.add(ts.country_iso3)
            by_iso_fam.setdefault((ts.country_iso3, ts.family), []).append(ts)

    out: List[Dict[str, Any]] = []
    for iso in sorted(all_isos):
        picked: Optional[Dict[str, Any]] = None
        for fam_id, raw_ch, ten_ch in active_specs:
            cands = by_iso_fam.get((iso, fam_id), [])
            for ts in cands:
                cmap = {n: i for i, n in enumerate(ts.channel_names)}
                if raw_ch not in cmap or ten_ch not in cmap:
                    continue
                ri = cmap[raw_ch]
                ti = cmap[ten_ch]
                ten_arr = np.asarray(ts.X_raw[:, ti], dtype=np.float64)
                if bool(np.any(ten_arr < -1e-6)):
                    raise ConstructValidityViolationError(
                        f"Bloqueo Arm 4B.2: '{ten_ch}' contiene valores negativos en '{ts.tensor_id}'."
                    )
                picked = {
                    "country_iso3": iso,
                    "tensor_id": ts.tensor_id,
                    "family": fam_id,
                    "raw_channel_name": raw_ch,
                    "t_years": np.ascontiguousarray(ts.t_years, dtype=np.float64),
                    "year_ref": np.ascontiguousarray(ts.year_ref, dtype=np.int32),
                    "raw_net_approval_qtr": np.ascontiguousarray(ts.X[:, ri], dtype=np.float64),
                    "exec_unsigned_tenure_qtr_sawtooth": np.ascontiguousarray(ten_arr, dtype=np.float64),
                }
                break
            if picked is not None:
                out.append(picked)
                break
    return out


def _pooled_wear_hac_tstat(
    entries: Sequence[Mapping[str, Any]],
) -> Tuple[float, float, int]:
    """
    Estima la interacción agrupada con efectos fijos de país:
        y_{c,t} = mu_c + b1 * tenure_{c,t} + b2 * era_{c,t} + b3 * (tenure_{c,t} * era_{c,t}) + e_{c,t}
    donde `b3 < 0` indica desgaste intra-mandato más pronunciado tras 1996 (`t_oriented = -b3 / se_HAC`).
    """
    y_parts: List[np.ndarray] = []
    t_parts: List[np.ndarray] = []
    e_parts: List[np.ndarray] = []
    it_parts: List[np.ndarray] = []

    for ent in entries:
        yr = np.asarray(ent["year_ref"], dtype=np.int32)
        t_yr = np.asarray(ent["t_years"], dtype=np.float64)
        app = ols_detrend_batch(t_yr, np.asarray(ent["raw_net_approval_qtr"], dtype=np.float64))
        ten = np.maximum(np.asarray(ent["exec_unsigned_tenure_qtr_sawtooth"], dtype=np.float64), 0.0)
        era = (yr >= 1996).astype(np.float64)
        if int(np.sum(era > 0.5)) < 4 or int(np.sum(era < 0.5)) < 4:
            continue
        tc = ten - float(np.mean(ten))
        inter = tc * era
        # Demeaning intra-país (absorbe FE exactos de país)
        y_parts.append(app - float(np.mean(app)))
        t_parts.append(tc)
        e_parts.append(era - float(np.mean(era)))
        it_parts.append(inter - float(np.mean(inter)))

    if not y_parts:
        return 0.0, 0.0, 0

    y_all = np.concatenate(y_parts)
    X_all = np.column_stack((np.concatenate(t_parts), np.concatenate(e_parts), np.concatenate(it_parts)))
    n = y_all.size
    XtX_inv = np.linalg.inv(X_all.T @ X_all + 1e-8 * np.eye(3, dtype=np.float64))
    beta = (XtX_inv @ X_all.T) @ y_all
    res = y_all - X_all @ beta
    u = (X_all @ XtX_inv[2, :]) * res
    lags = max(1, int(math.floor(4.0 * ((float(n) / 100.0) ** (2.0 / 9.0)))))
    var_b3 = float(np.dot(u, u))
    for l_i in range(1, lags + 1):
        w_l = 1.0 - float(l_i) / float(lags + 1)
        var_b3 += 2.0 * w_l * float(np.dot(u[l_i:], u[:-l_i]))
    se_b3 = math.sqrt(max(var_b3 * (float(n) / max(float(n - 3), 1.0)), 1e-16))
    slope = float(beta[2])
    t_oriented = -slope / se_b3
    return slope, t_oriented, len(y_parts)


def evaluate_arm_4b2_wear_and_iqr_v2(
    tensors: Sequence[PoliTensorND],
    *,
    cfg: Gate2Config,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
    allow_usa_benchmark_only: bool = False,
) -> Dict[str, Any]:
    """Ejecuta `4B.2a` (pendiente de desgaste) y `4B.2b` (`delta_IQR < 0`) sobre `EXEC_APPROVAL` + `EAD_DYAD`."""
    c_entries = extract_arm_4b2_country_series_v2(
        tensors,
        allow_usa_benchmark_only=allow_usa_benchmark_only,
    )
    fams_report: Tuple[str, ...] = (
        ("EXEC_APPROVAL_QUARTERLY", "EAD_DYAD_APPROVAL_QUARTERLY", "USA_EXEC_APPROVAL_QUARTERLY")
        if allow_usa_benchmark_only
        else ("EXEC_APPROVAL_QUARTERLY", "EAD_DYAD_APPROVAL_QUARTERLY")
    )
    countries_by_family = {
        fam: sorted(e["country_iso3"] for e in c_entries if e["family"] == fam)
        for fam in fams_report
    }
    if not c_entries:
        return {
            "status": "NO_ELIGIBLE_SERIES",
            "n_countries": 0,
            "families_used": [],
            "countries_by_family": countries_by_family,
            "arm_4b2a_wear_slope": {"evaluated": False, "p_bc": 1.0},
            "arm_4b2b_iqr_compression": {"evaluated": False, "p_bc": 1.0},
        }

    # 4B.2a: Pendiente de desgaste intra-mandato con moving-block bootstrap por país
    slope_obs, t_obs, n_valid_era_c = _pooled_wear_hac_tstat(c_entries)
    arm_4b2a_res: Dict[str, Any] = {"evaluated": False, "p_bc": 1.0, "delta_wear_slope": 0.0}
    if n_valid_era_c >= 1:
        # Precalcular ajuste nulo (b3 = 0) por país
        null_parts: List[Dict[str, Any]] = []
        for ent in c_entries:
            yr = np.asarray(ent["year_ref"], dtype=np.int32)
            t_yr = np.asarray(ent["t_years"], dtype=np.float64)
            era = (yr >= 1996).astype(np.float64)
            if int(np.sum(era > 0.5)) < 4 or int(np.sum(era < 0.5)) < 4:
                continue
            app = ols_detrend_batch(t_yr, np.asarray(ent["raw_net_approval_qtr"], dtype=np.float64))
            ten = np.maximum(np.asarray(ent["exec_unsigned_tenure_qtr_sawtooth"], dtype=np.float64), 0.0)
            X0 = np.column_stack((np.ones(app.size), ten - float(np.mean(ten)), era))
            b0, _, _, _ = np.linalg.lstsq(X0, app, rcond=None)
            yhat0 = X0 @ b0
            null_parts.append(
                {
                    **ent,
                    "yhat0": yhat0,
                    "res0": app - yhat0,
                    "blk": max(4, int(round(math.sqrt(float(app.size))))),
                }
            )

        def _eval_4b2a_bc(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
            t_boot = np.empty(n_surr, dtype=np.float64)
            for b_i in range(n_surr):
                sim_ents: List[Dict[str, Any]] = []
                for np_ent in null_parts:
                    m_n = np_ent["yhat0"].size
                    blk = int(np_ent["blk"])
                    n_b = int(math.ceil(float(m_n) / float(blk)))
                    max_s = max(1, m_n - blk + 1)
                    starts = rng.integers(0, max_s, size=n_b)
                    idx_b = np.concatenate([np.arange(s, s + blk) for s in starts])[:m_n]
                    sim_ents.append(
                        {
                            **np_ent,
                            "raw_net_approval_qtr": np_ent["yhat0"] + np_ent["res0"][idx_b],
                        }
                    )
                _, t_boot[b_i], _ = _pooled_wear_hac_tstat(sim_ents)
            p_v = 1.0 if t_obs <= 0.0 else float((1 + int(np.sum(t_boot >= t_obs))) / float(n_surr + 1))
            return p_v, {
                "delta_wear_slope": round(slope_obs, 6),
                "oriented_t_hac": round(t_obs, 4),
                "n_countries_with_both_eras": len(null_parts),
            }

        spell_id_4b2a = "USA_BENCH_Q4_ARM4B2A_WEAR" if allow_usa_benchmark_only else "Q4_ARM4B2A_POOLED_WEAR"
        bc_4b2a = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=spell_id_4b2a,
            noise_regime="GSJS",
            test_id="Q4_ARM4B2A_WEAR_SLOPE",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
            eval_fn=_eval_4b2a_bc,
        )
        arm_4b2a_res = {
            "evaluated": True,
            "p_bc": bc_4b2a.p_bc,
            "accelerates_directionally": bool(t_obs > 0.0),
            **bc_4b2a.payload,
        }

    # 4B.2b: Compresión de rango intercuartílico intra-mandato (delta_IQR < 0)
    def _eval_4b2b_bc(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
        iqr_out = evaluate_intra_term_iqr_compression(
            c_entries,
            min_quarters_per_term=6,
            n_permutations=n_surr,
            alpha=cfg.alpha_level,
            rng=rng,
        )
        return float(iqr_out.get("p_value", 1.0)), iqr_out

    spell_id_4b2b = "USA_BENCH_Q4_ARM4B2B_IQR" if allow_usa_benchmark_only else "Q4_ARM4B2B_POOLED_IQR"
    bc_4b2b = run_besag_clifford_two_stage(
        master_seed=cfg.master_seed,
        spell_id=spell_id_4b2b,
        noise_regime="GSJS",
        test_id="Q4_ARM4B2B_IQR_COMPRESSION",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
        eval_fn=_eval_4b2b_bc,
    )
    iqr_payload = dict(bc_4b2b.payload)
    arm_4b2b_res = {
        "evaluated": bool(iqr_payload.get("status") == "OK"),
        "p_bc": bc_4b2b.p_bc,
        "compresses_directionally": bool(float(iqr_payload.get("delta_iqr", 0.0)) < 0.0),
        **iqr_payload,
    }

    return {
        "status": "OK",
        "n_countries": len(c_entries),
        "countries_by_family": countries_by_family,
        "arm_4b2a_wear_slope": arm_4b2a_res,
        "arm_4b2b_iqr_compression": arm_4b2b_res,
    }


def build_q4_v2_hypothesis_entries_and_outputs(
    *,
    tensors: Sequence[PoliTensorND],
    cabinet_episodes: Sequence[Mapping[str, Any]],
    primary_f1_records: Sequence[Mapping[str, Any]],
    f1_confirmed_uids: set[str],
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    enforce_competitive_filter: bool = True,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Tuple[List[HypothesisEntryV2], Dict[str, Any]]:
    fdr_entries: List[HypothesisEntryV2] = []
    arm_4a_results: List[Dict[str, Any]] = []

    # 1. Arm 4A: WWZ dT/dt únicamente cuando Span >= 75.0y y F1 confirmado
    for rec in primary_f1_records:
        iso = str(rec["country_iso3"])
        if iso == "USA":
            continue
        span_yr = float(rec.get("span_yr", 0.0))
        f1_uid = str(rec.get("f1_uid", ""))
        if span_yr < 75.0 or f1_uid not in f1_confirmed_uids:
            continue
        ps = rec["projected_ps"]
        dom_f = float(rec["gsjs"]["gls"]["peak_freq_cpy"])

        def _eval_wwz_bc(
            n_surr: int,
            rng: np.random.Generator,
            _ps: Any = ps,
            _dom_f: float = dom_f,
        ) -> Tuple[float, Dict[str, Any]]:
            w_gsjs, _ = compute_dual_observation_weights(
                _ps.t_years,
                _ps.X,
                _ps.se,
                regime="GSJS",
                conventional_eta_opt=cfg.conventional_eta_opt,
                conventional_eta_pes=cfg.conventional_eta_pes,
            )
            wwz = compute_wwz_morlet(
                _ps.t_years,
                _ps.X[:, 0],
                w_gsjs[:, 0],
                decay_c=cfg.wwz_decay_c,
                n_freqs=cfg.wwz_n_freqs,
                n_drift_surrogates=n_surr,
                run_drift_test=True,
                dominant_freq_hint=_dom_f,
                rng=rng,
            )
            return float(wwz["period_drift_p_value"]), {
                "period_drift_slope_yr_per_yr": round(float(wwz["period_drift_slope_yr_per_yr"]), 5)
            }

        bc_4a = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=str(rec["tensor_id"]),
            noise_regime="GSJS",
            test_id="Q4_ARM4A_WWZ_DRIFT_V2",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
            eval_fn=_eval_wwz_bc,
        )
        slope_4a = float(bc_4a.payload["period_drift_slope_yr_per_yr"])
        short_ok = bool(slope_4a < -0.035 and bc_4a.p_bc <= float(cfg.wwz_drift_alpha))
        pool = pool_for_country_v2(iso)
        uid_4a = f"F1_Q4::{pool}::ARM4A::{rec['tensor_id']}"
        des_id = map_family_to_design_id_v2(ps.family, ps.t_years)
        pow_el = evaluate_power_eligibility_v2(des_id, "F1_Q4", prereg)
        fdr_entries.append(
            HypothesisEntryV2(
                hypothesis_uid=uid_4a,
                country_iso3=iso,
                pool=pool,
                fdr_family="F1_Q4",
                spell_id=str(rec["tensor_id"]),
                family_name=ps.family,
                test_label="Q4_ARM4A_WWZ_PERIOD_SHORTENING",
                p_value_gsjs=bc_4a.p_bc,
                structural_gates_passed_gsjs=short_ok,
                confirmed_mean_se2=short_ok,
                power=pow_el,
                extra={"slope_yr_per_yr": slope_4a, "arm": "4A"},
            )
        )
        arm_4a_results.append(
            {
                "uid": uid_4a,
                "country_iso3": iso,
                "tensor_id": rec["tensor_id"],
                "slope_yr_per_yr": slope_4a,
                "p_bc": bc_4a.p_bc,
            }
        )

    # 2. Arm 4B.1: Hazard discreto cloglog FE + ENP sobre cabinet_episodes_v2_0
    arm_4b1_res: Dict[str, Any] = {"status": "NO_CABINET_PANEL", "evaluated": False}
    if cabinet_episodes:
        def _eval_4b1_bc(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
            out_h = fit_cloglog_panel_fe_enp(
                cabinet_episodes,
                n_permutations=n_surr,
                n_boot=min(n_surr, 199),
                alpha=cfg.alpha_level,
                enforce_competitive_filter=enforce_competitive_filter,
                rng=rng,
            )
            return float(out_h.get("p_era_net", 1.0)), out_h

        bc_4b1 = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id="Q4_ARM4B1_GLOBAL_CABINET_PANEL",
            noise_regime="GSJS",
            test_id="Q4_ARM4B1_CLOGLOG_FE_ENP",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
            eval_fn=_eval_4b1_bc,
        )
        h_payload = dict(bc_4b1.payload)
        if h_payload.get("status") == "OK":
            uid_4b1 = "F1_Q4::PRIMARY_BLIND::ARM4B1_GLOBAL_CABINET_FE_ENP"
            ci_era = h_payload.get("ci95_era_net", [-1.0, 1.0])
            net_ok = bool(
                float(h_payload.get("beta_era_net", 0.0)) > 0.0
                and bc_4b1.p_bc <= float(cfg.alpha_level)
                and float(ci_era[0]) > 0.0
            )
            pow_el = evaluate_power_eligibility_v2("G1_ANNUAL_51", "F1_Q4", prereg)
            fdr_entries.append(
                HypothesisEntryV2(
                    hypothesis_uid=uid_4b1,
                    country_iso3="GLOBAL",
                    pool="PRIMARY_BLIND",
                    fdr_family="F1_Q4",
                    spell_id="GLOBAL_CABINET_SURVIVAL_PANEL",
                    family_name="GLOBAL_CABINET_SURVIVAL_PANEL",
                    test_label="Q4_ARM4B1_CLOGLOG_FE_NET_ENP",
                    p_value_gsjs=bc_4b1.p_bc,
                    structural_gates_passed_gsjs=net_ok,
                    confirmed_mean_se2=net_ok,
                    power=pow_el,
                    extra={
                        "beta_era_net": h_payload.get("beta_era_net"),
                        "beta_enp": h_payload.get("beta_enp"),
                        "arm": "4B.1",
                    },
                )
            )
            arm_4b1_res = {"uid": uid_4b1, "evaluated": True, "p_bc": bc_4b1.p_bc, **h_payload}
        else:
            arm_4b1_res = {"evaluated": False, **h_payload}

    # 3. Arm 4B.2: EXEC_APPROVAL_QUARTERLY + EAD_DYAD_APPROVAL_QUARTERLY (4B.2a + 4B.2b)
    arm_4b2_out = evaluate_arm_4b2_wear_and_iqr_v2(
        tensors,
        cfg=cfg,
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
    )
    w_res = arm_4b2_out["arm_4b2a_wear_slope"]
    if bool(w_res.get("evaluated")):
        uid_w = "F1_Q4::PRIMARY_BLIND::ARM4B2A_POOLED_WEAR_SLOPE"
        pow_el = evaluate_power_eligibility_v2("G13_QUARTERLY_168_BAROMETER", "F1_Q4", prereg)
        w_ok = bool(w_res.get("accelerates_directionally") and float(w_res["p_bc"]) <= float(cfg.alpha_level))
        fdr_entries.append(
            HypothesisEntryV2(
                hypothesis_uid=uid_w,
                country_iso3="GLOBAL",
                pool="PRIMARY_BLIND",
                fdr_family="F1_Q4",
                spell_id="POOLED_APPROVAL_AND_EAD_WEAR",
                family_name="EXEC_AND_EAD_APPROVAL_QUARTERLY",
                test_label="Q4_ARM4B2A_POOLED_WEAR_SLOPE",
                p_value_gsjs=float(w_res["p_bc"]),
                structural_gates_passed_gsjs=w_ok,
                confirmed_mean_se2=w_ok,
                power=pow_el,
                extra={"delta_wear_slope": w_res.get("delta_wear_slope"), "arm": "4B.2a"},
            )
        )
        w_res["uid"] = uid_w

    iqr_res = arm_4b2_out["arm_4b2b_iqr_compression"]
    if bool(iqr_res.get("evaluated")):
        uid_i = "F1_Q4::PRIMARY_BLIND::ARM4B2B_POOLED_IQR_COMPRESSION"
        pow_el = evaluate_power_eligibility_v2("G13_QUARTERLY_168_BAROMETER", "F1_Q4", prereg)
        iqr_ok = bool(iqr_res.get("compresses_directionally") and float(iqr_res["p_bc"]) <= float(cfg.alpha_level))
        fdr_entries.append(
            HypothesisEntryV2(
                hypothesis_uid=uid_i,
                country_iso3="GLOBAL",
                pool="PRIMARY_BLIND",
                fdr_family="F1_Q4",
                spell_id="POOLED_APPROVAL_AND_EAD_IQR",
                family_name="EXEC_AND_EAD_APPROVAL_QUARTERLY",
                test_label="Q4_ARM4B2B_INTRA_TERM_IQR_COMPRESSION",
                p_value_gsjs=float(iqr_res["p_bc"]),
                structural_gates_passed_gsjs=iqr_ok,
                confirmed_mean_se2=iqr_ok,
                power=pow_el,
                extra={"delta_iqr": iqr_res.get("delta_iqr"), "arm": "4B.2b"},
            )
        )
        iqr_res["uid"] = uid_i

    return fdr_entries, {
        "arm_4a": arm_4a_results,
        "arm_4b1_cabinet_hazard_fe_enp": arm_4b1_res,
        "arm_4b2_intra_term_wear_and_iqr": arm_4b2_out,
    }


def resolve_manifesto_q4_v2_verdict(
    *,
    q4_outputs: Mapping[str, Any],
    fdr_ledger: Mapping[str, Any],
) -> Dict[str, Any]:
    by_uid = fdr_ledger.get("by_uid", {})

    arm4a_conf = [
        r for r in q4_outputs.get("arm_4a", [])
        if bool(by_uid.get(str(r.get("uid", "")), {}).get("confirmed_g3", False))
    ]
    b1 = q4_outputs.get("arm_4b1_cabinet_hazard_fe_enp", {})
    b1_conf = bool(b1.get("uid") and by_uid.get(str(b1["uid"]), {}).get("confirmed_g3", False))
    b1_enp_only = bool(
        not b1_conf
        and b1.get("evaluated")
        and b1.get("enp_mechanical_driver_confirmed", False)
    )

    b2 = q4_outputs.get("arm_4b2_intra_term_wear_and_iqr", {})
    w_uid = b2.get("arm_4b2a_wear_slope", {}).get("uid")
    i_uid = b2.get("arm_4b2b_iqr_compression", {}).get("uid")
    b2a_conf = bool(w_uid and by_uid.get(str(w_uid), {}).get("confirmed_g3", False))
    b2b_conf = bool(i_uid and by_uid.get(str(i_uid), {}).get("confirmed_g3", False))

    if b1_conf and (b2a_conf or b2b_conf or len(arm4a_conf) >= 1):
        verdict = "CONFIRMADA"
    elif b1_conf or b2a_conf or b2b_conf or len(arm4a_conf) >= 1:
        verdict = "MATIZADA"
    else:
        verdict = "REFUTADA"

    return {
        "question_id": "Q4_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "arm_4a_confirmed_count": len(arm4a_conf),
        "arm_4b1_net_era_confirmed": b1_conf,
        "arm_4b1_mechanical_enp_explains_turnover": b1_enp_only,
        "arm_4b2a_wear_slope_confirmed": b2a_conf,
        "arm_4b2b_iqr_compression_confirmed": b2b_conf,
        "ead_dyad_enabled_in_arm_4b2": True,
        "details": dict(q4_outputs),
    }
