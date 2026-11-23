"""Motor confirmatorio de `Q6_GLOBAL` (`Stage 2 Global`: Sismógrafo Causal Walk-Forward Tipo A + Nulo N11, `v2.0.2`).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Cumple estrictamente:
  1. **Candado estricto `Tipo A` (`G3-V2-RT14`, `CausalClassViolationError`)**:
     - Aunque `EAD_DYAD_APPROVAL_QUARTERLY` (`5` canales) fue habilitado en `Q4 Arm 4B.2` (`v2.0.2`),
       permanece **físicamente bloqueado en `Q6`**, igual que `GBR_POLICY_MOOD_ANNUAL`, `INST_EROSION_ANNUAL`,
       `VDEM_*` y `VPARTY_*`.
  2. Invoca `evaluate_causal_seismograph_v2` (`politopus.seismograph_v2`) con detrending OLS intra-ventana
     causal `W_k`, margen pre-quiebre `t < target_break_year - 0.25 yr` y nulo compuesto
     `p_composite = max(p_ou2d_stationary, p_n11_secular_drift)`.
  3. Calcula `AUROC` prospectivo agrupado (`tau_re_lambda_2d` prediciendo rupturas estructurales `PELT-BIC`
     independientes en `INST_EROSION_ANNUAL`).
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliTensorND
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.gate3_v2.contracts_v2 import Gate3V2Contracts
from politopus.gate3_v2.exceptions_v2 import CausalClassViolationError
from politopus.gate3_v2.fdr_v2 import (
    HypothesisEntryV2,
    evaluate_power_eligibility_v2,
    map_family_to_design_id_v2,
    pool_for_country_v2,
)
from politopus.gate3_v2.manifesto_q1_v2 import evaluate_orthogonal_erosion_guard_for_country
from politopus.gate3_v2.vault_loader_v2 import extract_strict_tipo_a_2d_for_q6_v2
from politopus.seismograph_v2 import (
    ALLOWED_Q6_SMOOTHING_CAUSALITY,
    assert_strict_tipo_a_seismograph_eligible,
    evaluate_causal_seismograph_v2,
)

Q6_SENSOR_PRIORITY_V2: Tuple[str, ...] = (
    "EXEC_APPROVAL_QUARTERLY",
    "ESP_CIS_SYMPATHY_QUARTERLY",
    "MARPOR_CABINET_SUPPLY",
    "COL_ELECTORAL_COMPETITION",
    "GARZIA_AFFECT_ELECTION",
    "PARLGOV_COMPETITION",
)


def evaluate_single_tensor_q6_v2(
    ts: PoliTensorND,
    *,
    contracts: Optional[Gate3V2Contracts] = None,
    target_break_year: Optional[float] = None,
    cfg: Optional[Gate2Config] = None,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Dict[str, Any]:
    """
    Evalúa el sismógrafo causal `Q6` sobre un único tensor, lanzando `CausalClassViolationError` (`RT14`)
    al instante si el tensor o su suavizado viola `Tipo A` puro (ej. `EAD_DYAD_APPROVAL_QUARTERLY` o `GBR_POLICY_MOOD_ANNUAL`).
    """
    conf = cfg or Gate2Config()
    sm_causality = ALLOWED_Q6_SMOOTHING_CAUSALITY
    if contracts is not None:
        fc = contracts.get_family_contract(ts.family)
        if fc is not None and fc.get("smoothing_causality"):
            sm_causality = str(fc["smoothing_causality"])

    # Validación explícita al milisegundo cero (antes de proyectar ni tocar subrogados)
    assert_strict_tipo_a_seismograph_eligible(
        family=ts.family,
        causal_class=ts.causal_class,
        channel_causal_classes=ts.channel_causal_classes,
        smoothing_causality=sm_causality,
        wsindy_derivative_allowed=(True, True),
    )
    ps_a, chans_a = extract_strict_tipo_a_2d_for_q6_v2(ts, contracts=contracts)

    def _seis_bc(n_surr: int, rng: np.random.Generator) -> Tuple[float, Dict[str, Any]]:
        out = evaluate_causal_seismograph_v2(
            ps_a.t_years,
            ps_a.X,
            family=ts.family,
            causal_class=ps_a.causal_class,
            channel_causal_classes=("A", "A"),
            smoothing_causality=sm_causality,
            wsindy_derivative_allowed=(True, True),
            exog_shock_flag=ps_a.exog_shock_flag,
            target_break_year=target_break_year,
            lead_safety_margin_yr=0.25,
            min_prefix_obs=conf.seismograph_min_prefix_obs,
            window_obs=conf.seismograph_window_obs,
            n_surrogates=n_surr,
            alpha=conf.alpha_level,
            rng=rng,
        )
        return float(out.get("p_value_composite", 1.0)), out

    bc = run_besag_clifford_two_stage(
        master_seed=conf.master_seed,
        spell_id=ts.tensor_id,
        noise_regime="GSJS",
        test_id="Q6_SEISMOGRAPH_V2_COMPOSITE_N11",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
        eval_fn=_seis_bc,
    )
    inner = dict(bc.payload)
    evaluated = bool(inner.get("status") == "OK")
    alert = bool(
        evaluated
        and float(inner.get("tau_re_lambda_2d", 0.0)) > 0.0
        and bc.p_bc <= float(conf.alpha_level)
    )
    return {
        "country_iso3": ts.country_iso3,
        "tensor_id": ts.tensor_id,
        "family": ts.family,
        "channels": list(chans_a),
        "evaluated": evaluated,
        "p_bc_composite": bc.p_bc,
        "csd_alert_confirmed_local": alert,
        **inner,
    }


def _compute_walkforward_auroc(scores: Sequence[float], labels: Sequence[bool]) -> Optional[float]:
    pos = [float(s) for s, lb in zip(scores, labels) if lb]
    neg = [float(s) for s, lb in zip(scores, labels) if not lb]
    if not pos or not neg:
        return None
    wins = 0.0
    for sp in pos:
        for sn in neg:
            if sp > sn + 1e-12:
                wins += 1.0
            elif abs(sp - sn) <= 1e-12:
                wins += 0.5
    return round(wins / float(len(pos) * len(neg)), 5)


def build_q6_v2_hypothesis_entries_and_outputs(
    *,
    tensors: Sequence[PoliTensorND],
    inst_erosion_by_country: Mapping[str, PoliTensorND],
    contracts: Optional[Gate3V2Contracts],
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    reject_non_tipo_a_in_input: bool = False,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Tuple[List[HypothesisEntryV2], Dict[str, Any]]:
    if reject_non_tipo_a_in_input:
        for ts in tensors:
            if ts.causal_class != "A":
                raise CausalClassViolationError(
                    f"Bloqueo G3-V2-RT14: '{ts.family}' ('{ts.tensor_id}') prohibido en Q6."
                )

    by_iso_fam: Dict[Tuple[str, str], PoliTensorND] = {}
    all_isos: set[str] = set()
    blocked_skipped: List[str] = []

    for ts in tensors:
        if ts.country_iso3 == "USA" or bool(ts.meta.get("is_aggregate", False)):
            continue
        if ts.family not in Q6_SENSOR_PRIORITY_V2 or ts.causal_class != "A":
            blocked_skipped.append(f"{ts.country_iso3}:{ts.family}")
            continue
        all_isos.add(ts.country_iso3)
        key = (ts.country_iso3, ts.family)
        if key not in by_iso_fam or ts.t_years.size > by_iso_fam[key].t_years.size:
            by_iso_fam[key] = ts

    fdr_entries: List[HypothesisEntryV2] = []
    sensor_records: List[Dict[str, Any]] = []
    auroc_scores: List[float] = []
    auroc_labels: List[bool] = []

    for iso in sorted(all_isos):
        chosen: Optional[PoliTensorND] = None
        for fam in Q6_SENSOR_PRIORITY_V2:
            if (iso, fam) in by_iso_fam:
                chosen = by_iso_fam[(iso, fam)]
                break
        if chosen is None:
            continue

        ero_info = evaluate_orthogonal_erosion_guard_for_country(inst_erosion_by_country.get(iso))
        brk_yr = ero_info.get("pelt_break_year")
        target_yr = float(brk_yr) if brk_yr is not None else None

        res_q6 = evaluate_single_tensor_q6_v2(
            chosen,
            contracts=contracts,
            target_break_year=target_yr,
            cfg=cfg,
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
        )
        if not bool(res_q6.get("evaluated")):
            sensor_records.append(res_q6)
            continue

        pool = pool_for_country_v2(iso)
        uid = f"F4::{pool}::{iso}::Q6_SEISMOGRAPH_{chosen.family}"
        des_id = map_family_to_design_id_v2(chosen.family, chosen.t_years)
        pow_el = evaluate_power_eligibility_v2(des_id, "F4", prereg)
        gates_ok = bool(res_q6["csd_alert_confirmed_local"])

        fdr_entries.append(
            HypothesisEntryV2(
                hypothesis_uid=uid,
                country_iso3=iso,
                pool=pool,
                fdr_family="F4",
                spell_id=chosen.tensor_id,
                family_name=chosen.family,
                test_label="Q6_WALKFORWARD_CAUSAL_SEISMOGRAPH_N11",
                p_value_gsjs=float(res_q6["p_bc_composite"]),
                structural_gates_passed_gsjs=gates_ok,
                confirmed_mean_se2=gates_ok,
                power=pow_el,
                extra={
                    "tau_re_lambda_2d": res_q6.get("tau_re_lambda_2d"),
                    "target_pre_crisis_year": res_q6.get("target_pre_crisis_year"),
                },
            )
        )
        res_q6["uid"] = uid
        res_q6["has_independent_erosion_break"] = bool(ero_info.get("pelt_erosion_break", False))
        sensor_records.append(res_q6)

        if ero_info.get("available"):
            auroc_scores.append(float(res_q6.get("tau_re_lambda_2d", 0.0)))
            auroc_labels.append(bool(ero_info.get("pelt_erosion_break", False)))

    auroc_val = _compute_walkforward_auroc(auroc_scores, auroc_labels)
    return fdr_entries, {
        "sensor_records": sensor_records,
        "walkforward_auroc_vs_erosion_breaks": auroc_val,
        "n_tipo_b_or_ineligible_skipped": len(blocked_skipped),
        "ead_dyad_strictly_blocked_in_q6": True,
    }


def resolve_manifesto_q6_v2_verdict(
    *,
    q6_outputs: Mapping[str, Any],
    fdr_ledger: Mapping[str, Any],
) -> Dict[str, Any]:
    by_uid = fdr_ledger.get("by_uid", {})
    recs = q6_outputs.get("sensor_records", [])
    conf_alerts = [
        r for r in recs
        if r.get("uid") and bool(by_uid.get(str(r["uid"]), {}).get("confirmed_g3", False))
    ]
    pre_crisis_hits = [r for r in conf_alerts if bool(r.get("has_independent_erosion_break"))]
    auroc_v = q6_outputs.get("walkforward_auroc_vs_erosion_breaks")

    if len(pre_crisis_hits) >= 2 and (auroc_v is None or float(auroc_v) >= 0.65):
        verdict = "CONFIRMADA"
    elif len(conf_alerts) >= 1 or (auroc_v is not None and float(auroc_v) >= 0.65):
        verdict = "MATIZADA"
    else:
        verdict = "REFUTADA"

    return {
        "question_id": "Q6_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "confirmed_csd_alerts_count": len(conf_alerts),
        "confirmed_pre_erosion_break_hits": len(pre_crisis_hits),
        "walkforward_auroc_vs_erosion_breaks": auroc_v,
        "ead_dyad_strictly_blocked_in_q6": True,
        "details": dict(q6_outputs),
    }
