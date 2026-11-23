"""Motor confirmatorio de `Q5_GLOBAL` (`Stage 2 Global`: Curvatura y Simetría de Extremos en 2 Pasos, `v2.0.2`).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Cumple estrictamente:
  1. Higiene `F3` (`G3-V2-RT11`): máximo `1` contraste de polarización/afecto y `1` contraste de erosión
     institucional por país virgen no-USA (`0` `USA`), más los contrastes agrupados de panel en 2 pasos
     (`Driscoll-Kraay` + bisagras `+-0.75 SD` de `politopus.panel_fe_v2.evaluate_q5_driscoll_kraay_two_step`).
  2. Cruce exacto por entero `year_ref` (`0` interpolación) sobre `INST_EROSION_ANNUAL` preservando
     `-v2x_horacc` en `R` sin logit y sensibilidad en `-v2x_libdem`.
  3. **Higiene `null` estricta (`G3-V2-RT17`)**: cuando `0` tests confirman curvatura (`Paso 1` rechazado /
     `confirmed_total_count == 0`), serializa explícitamente `symmetry_holds = None`,
     `symmetry_holds_within_035_or_ci = None` y
     `symmetry_evaluation_status = 'NOT_EVALUATED_NO_CONFIRMED_CURVATURE'`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliSeries, PoliTensorND
from politopus.extremes import evaluate_extremes_curvature
from politopus.gate3.manifesto_q5 import compute_signed_pole_asymmetry_with_ci
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.gate3_v2.contracts_v2 import Gate3V2Contracts
from politopus.gate3_v2.fdr_v2 import (
    HypothesisEntryV2,
    evaluate_power_eligibility_v2,
    map_family_to_design_id_v2,
    pool_for_country_v2,
)
from politopus.gate3_v2.vault_loader_v2 import (
    build_exact_year_ref_join_v2,
    project_primary_plane_v2,
    resolve_country_region_v2,
)
from politopus.panel_fe_v2 import evaluate_q5_driscoll_kraay_two_step

POLARIZATION_OR_AFFECT_PRIORITY_V2: Tuple[str, ...] = (
    "GARZIA_AFFECT_ELECTION",
    "ESP_CIS_SYMPATHY_QUARTERLY",
    "PARTY_POLES_MARPOR",
    "VDEM_IDEOL",
    "VPARTY_POLES",
    "VPARTY_ELECTION",
)

IDEOLOGY_CHANNEL_FOR_EROSION_JOIN_V2: Tuple[Tuple[str, str], ...] = (
    ("MARPOR_CABINET_SUPPLY", "composite_supply_rile"),
    ("PARTY_POLES_MARPOR", "rile_pole_midpoint"),
    ("GARZIA_AFFECT_ELECTION", "system_ideol_center_lr"),
    ("VDEM_IDEOL", "vdem_econ_lr"),
    ("VPARTY_POLES", "vparty_lr_center"),
)


def _run_country_h1c_bc_v2(
    ps: PoliSeries,
    *,
    outcome_domain: str,
    base_family_for_power: str,
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    b_base: int,
    b_max: int,
    escalation_p_threshold: float,
) -> Tuple[HypothesisEntryV2, Dict[str, Any]]:
    iso = str(ps.country_iso3)
    pool = pool_for_country_v2(iso)

    def _eval_ext(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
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
        test_id=f"H1C_V2_{outcome_domain}",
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
    des_id = map_family_to_design_id_v2(base_family_for_power, ps.t_years)
    pow_el = evaluate_power_eligibility_v2(des_id, "F3", prereg)

    uid = f"F3::{pool}::{iso}::{outcome_domain}"
    entry = HypothesisEntryV2(
        hypothesis_uid=uid,
        country_iso3=iso,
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
    rec = {
        "uid": uid,
        "country_iso3": iso,
        "tensor_id": ps.tensor_id,
        "family": base_family_for_power,
        "channels": list(ps.channel_names),
        "outcome_domain": outcome_domain,
        "p_bc": bc.p_bc,
        **bc.payload,
        **asym,
    }
    return entry, rec


def build_q5_v2_hypothesis_entries_and_outputs(
    *,
    tensors: Sequence[PoliTensorND],
    contracts: Optional[Gate3V2Contracts],
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Tuple[List[HypothesisEntryV2], Dict[str, Any]]:
    fdr_entries: List[HypothesisEntryV2] = []
    country_records: List[Dict[str, Any]] = []

    by_iso_fam: Dict[Tuple[str, str], PoliTensorND] = {}
    all_isos: set[str] = set()
    for ts in tensors:
        if ts.country_iso3 == "USA" or bool(ts.meta.get("is_aggregate", False)):
            continue
        all_isos.add(ts.country_iso3)
        key = (ts.country_iso3, ts.family)
        if key not in by_iso_fam or ts.t_years.size > by_iso_fam[key].t_years.size:
            by_iso_fam[key] = ts

    pooled_pol_obs: List[Dict[str, Any]] = []
    pooled_horacc_obs: List[Dict[str, Any]] = []
    pooled_libdem_obs: List[Dict[str, Any]] = []

    for iso in sorted(all_isos):
        reg = resolve_country_region_v2(iso)

        # 1. Máximo 1 contraste de polarización / afecto por país
        chosen_pol: Optional[PoliTensorND] = None
        for fam in POLARIZATION_OR_AFFECT_PRIORITY_V2:
            if (iso, fam) in by_iso_fam:
                chosen_pol = by_iso_fam[(iso, fam)]
                break
        if chosen_pol is not None and chosen_pol.t_years.size >= 10:
            ps_pol = project_primary_plane_v2(chosen_pol, contracts=contracts)
            ent_p, rec_p = _run_country_h1c_bc_v2(
                ps_pol,
                outcome_domain="POLARIZATION_OR_AFFECT",
                base_family_for_power=chosen_pol.family,
                prereg=prereg,
                cfg=cfg,
                b_base=b_base,
                b_max=b_max,
                escalation_p_threshold=escalation_p_threshold,
            )
            fdr_entries.append(ent_p)
            country_records.append(rec_p)
            for idx_y in range(ps_pol.year_ref.size):
                pooled_pol_obs.append(
                    {
                        "country_iso3": iso,
                        "region": reg,
                        "year_ref": int(ps_pol.year_ref[idx_y]),
                        "i_val": float(ps_pol.X[idx_y, 0]),
                        "y_val": float(ps_pol.X[idx_y, 1]),
                    }
                )

        # 2. Máximo 1 contraste de erosión institucional (-v2x_horacc en R sin logit) por país
        ts_ero = by_iso_fam.get((iso, "INST_EROSION_ANNUAL"))
        if ts_ero is not None:
            joined_horacc: Optional[PoliSeries] = None
            joined_libdem: Optional[PoliSeries] = None
            left_fam_used = ""
            for l_fam, l_ch in IDEOLOGY_CHANNEL_FOR_EROSION_JOIN_V2:
                ts_l = by_iso_fam.get((iso, l_fam))
                if ts_l is None:
                    continue
                j_h = build_exact_year_ref_join_v2(
                    ts_l,
                    l_ch,
                    ts_ero,
                    "v2x_horacc",
                    invert_right_sign=True,
                    pair_mode="ideology_polarization",
                    join_id=f"Q5_{iso}_{l_fam}_X_NEG_v2x_horacc",
                )
                if j_h is not None:
                    joined_horacc = j_h
                    left_fam_used = l_fam
                    joined_libdem = build_exact_year_ref_join_v2(
                        ts_l,
                        l_ch,
                        ts_ero,
                        "v2x_libdem",
                        invert_right_sign=True,
                        pair_mode="ideology_polarization",
                        join_id=f"Q5_{iso}_{l_fam}_X_NEG_v2x_libdem",
                    )
                    break

            if joined_horacc is not None:
                ent_e, rec_e = _run_country_h1c_bc_v2(
                    joined_horacc,
                    outcome_domain="INSTITUTIONAL_EROSION",
                    base_family_for_power=left_fam_used,
                    prereg=prereg,
                    cfg=cfg,
                    b_base=b_base,
                    b_max=b_max,
                    escalation_p_threshold=escalation_p_threshold,
                )
                fdr_entries.append(ent_e)
                country_records.append(rec_e)
                for idx_y in range(joined_horacc.year_ref.size):
                    pooled_horacc_obs.append(
                        {
                            "country_iso3": iso,
                            "region": reg,
                            "year_ref": int(joined_horacc.year_ref[idx_y]),
                            "i_val": float(joined_horacc.X[idx_y, 0]),
                            "y_val": float(joined_horacc.X[idx_y, 1]),
                        }
                    )
            if joined_libdem is not None:
                for idx_y in range(joined_libdem.year_ref.size):
                    pooled_libdem_obs.append(
                        {
                            "country_iso3": iso,
                            "region": reg,
                            "year_ref": int(joined_libdem.year_ref[idx_y]),
                            "i_val": float(joined_libdem.X[idx_y, 0]),
                            "y_val": float(joined_libdem.X[idx_y, 1]),
                        }
                    )

    # 3. Estimador de panel en 2 pasos Driscoll-Kraay (Paso 1 no lineal + Paso 2 Lind-Mehlum / asimetría)
    pooled_panels: Dict[str, Any] = {}
    for panel_key, obs_list, pseudo_iso, dom_lbl in (
        ("polarization_affect_panel", pooled_pol_obs, "GLOBAL_POOLED", "POLARIZATION_OR_AFFECT"),
        ("inst_erosion_neg_horacc_panel", pooled_horacc_obs, "PANEL_EROSION", "INSTITUTIONAL_EROSION"),
    ):
        uniq_c = {r["country_iso3"] for r in obs_list}
        if len(uniq_c) < 3 or len(obs_list) < 30:
            pooled_panels[panel_key] = {"status": "INSUFFICIENT_PANEL_OBS", "evaluated": False}
            continue

        def _eval_dk_bc(
            n_surr: int,
            rng: np.random.Generator,
            _obs: Sequence[Mapping[str, Any]] = obs_list,
        ) -> Tuple[float, Dict[str, Any]]:
            dk = evaluate_q5_driscoll_kraay_two_step(
                _obs,
                knot_sd=0.75,
                n_surrogates=n_surr,
                alpha=cfg.extremes_alpha,
                asym_threshold=0.35,
                rng=rng,
            )
            return float(dk.get("p_step1", 1.0)), dk

        bc_dk = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=f"Q5_DK_TWO_STEP_{panel_key}",
            noise_regime="GSJS",
            test_id="Q5_DRISCOLL_KRAAY_STEP1",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
            eval_fn=_eval_dk_bc,
        )
        dk_pay = dict(bc_dk.payload)
        step1_ok = bool(float(dk_pay.get("t_step1", 0.0)) > 0.0 and bc_dk.p_bc <= float(cfg.extremes_alpha))
        uid_dk = f"F3::PRIMARY_BLIND::POOLED_DK_{panel_key.upper()}"
        pow_el = evaluate_power_eligibility_v2("G1_ANNUAL_51", "F3", prereg)
        fdr_entries.append(
            HypothesisEntryV2(
                hypothesis_uid=uid_dk,
                country_iso3=pseudo_iso,
                pool="PRIMARY_BLIND",
                fdr_family="F3",
                spell_id=f"Q5_DK_{panel_key}",
                family_name="POOLED_DRISCOLL_KRAAY_PANEL",
                test_label=f"Q5_TWO_STEP_DK_{panel_key.upper()}",
                p_value_gsjs=bc_dk.p_bc,
                structural_gates_passed_gsjs=step1_ok,
                confirmed_mean_se2=step1_ok,
                power=pow_el,
                extra={"outcome_domain": dom_lbl, "panel_key": panel_key},
            )
        )
        pooled_panels[panel_key] = {"uid": uid_dk, "evaluated": True, "p_bc": bc_dk.p_bc, **dk_pay}

    # Sensibilidad descriptiva sobre -v2x_libdem (fuera de F3 para no duplicar erosión)
    if len({r["country_iso3"] for r in pooled_libdem_obs}) >= 3 and len(pooled_libdem_obs) >= 30:
        rng_ld = np.random.default_rng(cfg.master_seed + 505)
        pooled_panels["inst_erosion_neg_libdem_sensitivity"] = evaluate_q5_driscoll_kraay_two_step(
            pooled_libdem_obs,
            knot_sd=0.75,
            n_surrogates=min(b_base, 399),
            alpha=cfg.extremes_alpha,
            asym_threshold=0.35,
            rng=rng_ld,
        )

    return fdr_entries, {
        "country_records": country_records,
        "pooled_driscoll_kraay_panels": pooled_panels,
    }


def resolve_manifesto_q5_v2_verdict(
    *,
    q5_outputs: Mapping[str, Any],
    fdr_ledger: Mapping[str, Any],
    symmetry_threshold_abs: float = 0.35,
) -> Dict[str, Any]:
    """
    Resuelve `Q5_GLOBAL` respetando la higiene `null` (`G3-V2-RT17`):
    si `0` contrastes confirman curvatura, `symmetry_holds` y `symmetry_holds_within_035_or_ci`
    son estrictamente `None` (`null` en JSON), jamás `False` ni `True`.
    """
    by_uid = fdr_ledger.get("by_uid", {})
    c_recs = q5_outputs.get("country_records", [])
    panels = q5_outputs.get("pooled_driscoll_kraay_panels", {})

    conf_pol = [
        r for r in c_recs
        if r.get("outcome_domain") == "POLARIZATION_OR_AFFECT"
        and bool(by_uid.get(str(r["uid"]), {}).get("confirmed_g3", False))
    ]
    conf_ero = [
        r for r in c_recs
        if r.get("outcome_domain") == "INSTITUTIONAL_EROSION"
        and bool(by_uid.get(str(r["uid"]), {}).get("confirmed_g3", False))
    ]

    p_pol = panels.get("polarization_affect_panel", {})
    p_ero = panels.get("inst_erosion_neg_horacc_panel", {})
    pol_panel_conf = bool(
        p_pol.get("uid")
        and by_uid.get(str(p_pol["uid"]), {}).get("confirmed_g3", False)
        and p_pol.get("step1_confirmed", False)
    )
    ero_panel_conf = bool(
        p_ero.get("uid")
        and by_uid.get(str(p_ero["uid"]), {}).get("confirmed_g3", False)
        and p_ero.get("step1_confirmed", False)
    )

    total_conf_pol = len(conf_pol) + int(pol_panel_conf)
    total_conf_ero = len(conf_ero) + int(ero_panel_conf)
    total_confirmed = total_conf_pol + total_conf_ero

    if total_confirmed == 0:
        return {
            "question_id": "Q5_GLOBAL",
            "status": "EXECUTED_CONFIRMATORY",
            "executed": True,
            "verdict": "REFUTADA",
            "confirmed_polarization_affect_count": 0,
            "confirmed_institutional_erosion_count": 0,
            "symmetry_holds": None,
            "symmetry_holds_within_035_or_ci": None,
            "symmetry_evaluation_status": "NOT_EVALUATED_NO_CONFIRMED_CURVATURE",
            "country_tests_count": len(c_recs),
            "details": dict(q5_outputs),
        }

    sym_flags: List[bool] = []
    for r in conf_pol + conf_ero:
        sym_flags.append(
            abs(float(r.get("signed_asymmetry", 0.0))) <= float(symmetry_threshold_abs)
            or bool(r.get("ci95_includes_zero", False))
        )
    if pol_panel_conf and p_pol.get("symmetry_holds") is not None:
        sym_flags.append(bool(p_pol["symmetry_holds"]))
    if ero_panel_conf and p_ero.get("symmetry_holds") is not None:
        sym_flags.append(bool(p_ero["symmetry_holds"]))

    sym_holds = all(sym_flags) if sym_flags else False
    if total_conf_pol >= 1 and total_conf_ero >= 1 and sym_holds:
        verdict = "CONFIRMADA"
    else:
        verdict = "MATIZADA"

    return {
        "question_id": "Q5_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "confirmed_polarization_affect_count": total_conf_pol,
        "confirmed_institutional_erosion_count": total_conf_ero,
        "symmetry_holds": bool(sym_holds),
        "symmetry_holds_within_035_or_ci": bool(sym_holds),
        "symmetry_evaluation_status": "EVALUATED_ON_CONFIRMED_CURVATURE",
        "country_tests_count": len(c_recs),
        "details": dict(q5_outputs),
    }
