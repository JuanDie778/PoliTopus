"""Motor confirmatorio de `Q2_GLOBAL` (`Stage 2 Global`: Sincronización Internacional Kuramoto + Triple Escudo WDI).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Cumple estrictamente:
  1. Invoca `evaluate_kuramoto_wdi_triple_shield_v2` (`politopus.sync_v2`) por separado en las 3 cestas
     regionales (`WEST_22_BALANCED` excluyendo `USA`, `LATAM_18_BALANCED`, `CEE_8_POST1990`).
  2. Propaga y valida al milisegundo cero `UnempRegimeConcatenationError` (`G3-V2-RT15`) si cualquier
     registro de `wdi_macro_controls_v2_0` contiene `wdi_unemp_ilo_pct` finito en `year_ref < 1991`.
  3. Cero interpolación inter-anual: usa series anuales nativas (`VDEM_IDEOL` / `GBR_POLICY_MOOD_ANNUAL`)
     o colapso exacto intra-año `year_ref` de series trimestrales cuando no exista malla anual.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliTensorND
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.gate3_v2.contracts_v2 import Gate3V2Contracts
from politopus.gate3_v2.exceptions_v2 import UnempRegimeConcatenationError
from politopus.gate3_v2.fdr_v2 import HypothesisEntryV2, evaluate_power_eligibility_v2
from politopus.gate3_v2.vault_loader_v2 import (
    CEE_8_ISO3,
    LATAM_18_ISO3,
    WEST_22_ISO3,
    project_primary_plane_v2,
)
from politopus.sync_v2 import evaluate_kuramoto_wdi_triple_shield_v2

REGIONAL_BASKETS_V2: Dict[str, Tuple[str, ...]] = {
    "WEST_22_BALANCED": tuple(c for c in WEST_22_ISO3 if c != "USA"),
    "LATAM_18_BALANCED": LATAM_18_ISO3,
    "CEE_8_POST1990": CEE_8_ISO3,
}

Q2_ANNUAL_SYNC_PREFERRED_ORDER: Tuple[str, ...] = (
    "EXEC_APPROVAL_QUARTERLY",
    "EAD_DYAD_APPROVAL_QUARTERLY",
    "GBR_POLICY_MOOD_ANNUAL",
    "VDEM_IDEOL",
)


def assert_wdi_unemp_regime_hygiene_v2(
    wdi_controls_by_country: Mapping[str, Mapping[int, Mapping[str, float]]],
) -> None:
    """Bloqueo inmediato `G3-V2-RT15` (`UnempRegimeConcatenationError`) ante OIT `wdi_unemp_ilo_pct` en `< 1991`."""
    for iso, by_yr in wdi_controls_by_country.items():
        for yr, vals in by_yr.items():
            if int(yr) < 1991:
                u_ilo = vals.get("wdi_unemp_ilo_pct", math.nan)
                if u_ilo is not None and math.isfinite(float(u_ilo)):
                    raise UnempRegimeConcatenationError(
                        f"Bloqueo G3-V2-RT15: '{iso}' contiene wdi_unemp_ilo_pct={u_ilo} finito en year_ref={yr} < 1991."
                    )


def _collapse_to_exact_annual_entry(
    ts: PoliTensorND,
    contracts: Optional[Gate3V2Contracts] = None,
    *,
    min_year: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    ps = project_primary_plane_v2(ts, contracts=contracts)
    yrs = np.asarray(ps.year_ref, dtype=np.int32)
    if min_year is not None:
        mask = yrs >= int(min_year)
        if int(np.sum(mask)) < 10:
            return None
        yrs = yrs[mask]
        t_sub = ps.t_years[mask]
        X_sub = ps.X[mask]
        shk_sub = ps.exog_shock_flag[mask]
    else:
        t_sub = ps.t_years
        X_sub = ps.X
        shk_sub = ps.exog_shock_flag

    uniq_yrs = sorted(set(int(y) for y in yrs))
    if len(uniq_yrs) < 10:
        return None

    if len(uniq_yrs) == yrs.size:
        return {
            "country_iso3": ts.country_iso3,
            "t_years": np.ascontiguousarray(t_sub, dtype=np.float64),
            "year_ref": np.ascontiguousarray(yrs, dtype=np.int32),
            "X": np.ascontiguousarray(X_sub, dtype=np.float64),
            "pair_mode": ps.pair_mode,
            "exog_shock_flag": np.ascontiguousarray(shk_sub, dtype=np.uint8),
        }

    X_ann = np.empty((len(uniq_yrs), 2), dtype=np.float64)
    shk_ann = np.zeros(len(uniq_yrs), dtype=np.uint8)
    for idx_u, y_u in enumerate(uniq_yrs):
        sel = yrs == y_u
        X_ann[idx_u, :] = np.mean(X_sub[sel], axis=0)
        shk_ann[idx_u] = np.uint8(np.bitwise_or.reduce(shk_sub[sel]))

    return {
        "country_iso3": ts.country_iso3,
        "t_years": np.asarray(uniq_yrs, dtype=np.float64),
        "year_ref": np.asarray(uniq_yrs, dtype=np.int32),
        "X": np.ascontiguousarray(X_ann, dtype=np.float64),
        "pair_mode": ps.pair_mode,
        "exog_shock_flag": shk_ann,
    }


def _select_annual_sync_entries_for_basket(
    basket_id: str,
    basket_isos: Sequence[str],
    tensors: Sequence[PoliTensorND],
    contracts: Optional[Gate3V2Contracts],
) -> List[Dict[str, Any]]:
    by_iso_fam: Dict[Tuple[str, str], PoliTensorND] = {}
    for ts in tensors:
        if ts.country_iso3 == "USA" or bool(ts.meta.get("is_aggregate", False)):
            continue
        key = (ts.country_iso3, ts.family)
        if key not in by_iso_fam or ts.t_years.size > by_iso_fam[key].t_years.size:
            by_iso_fam[key] = ts

    min_yr = 1990 if basket_id == "CEE_8_POST1990" else None
    preferred_order = Q2_ANNUAL_SYNC_PREFERRED_ORDER

    out: List[Dict[str, Any]] = []
    for iso in basket_isos:
        chosen_ts: Optional[PoliTensorND] = None
        for fam in preferred_order:
            if (iso, fam) in by_iso_fam:
                chosen_ts = by_iso_fam[(iso, fam)]
                break
        if chosen_ts is None:
            continue
        ent = _collapse_to_exact_annual_entry(chosen_ts, contracts=contracts, min_year=min_yr)
        if ent is not None:
            out.append(ent)
    return out


def build_q2_v2_hypothesis_entries_and_outputs(
    *,
    tensors: Sequence[PoliTensorND],
    wdi_controls_by_country: Mapping[str, Mapping[int, Mapping[str, float]]],
    contracts: Optional[Gate3V2Contracts],
    prereg: Mapping[str, Any],
    cfg: Gate2Config,
    explicit_entries_by_basket: Optional[Mapping[str, Sequence[Mapping[str, Any]]]] = None,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Tuple[List[HypothesisEntryV2], Dict[str, Any]]:
    """Evalúa `Q2_GLOBAL` con Triple Escudo WDI sobre las 3 cestas regionales (`F2`, `PRIMARY_BLIND`)."""
    assert_wdi_unemp_regime_hygiene_v2(wdi_controls_by_country)

    fdr_entries: List[HypothesisEntryV2] = []
    basket_results: Dict[str, Any] = {}

    for basket_id, isos in REGIONAL_BASKETS_V2.items():
        if explicit_entries_by_basket is not None and basket_id in explicit_entries_by_basket:
            b_entries = [dict(e) for e in explicit_entries_by_basket[basket_id] if str(e.get("country_iso3")) != "USA"]
        else:
            b_entries = _select_annual_sync_entries_for_basket(basket_id, isos, tensors, contracts)

        if len(b_entries) < 3:
            basket_results[basket_id] = {
                "basket_id": basket_id,
                "status": "INSUFFICIENT_COUNTRIES",
                "m_countries": len(b_entries),
                "evaluated": False,
            }
            continue

        def _eval_sync_bc(
            n_surr: int,
            rng: np.random.Generator,
            _ents: Sequence[Mapping[str, Any]] = b_entries,
        ) -> Tuple[float, Dict[str, Any]]:
            res = evaluate_kuramoto_wdi_triple_shield_v2(
                _ents,
                wdi_controls_by_country,
                shock_buffer_years=2,
                n_surrogates=n_surr,
                min_countries=3,
                alpha=cfg.alpha_level,
                digital_split_year=1996,
                rng=rng,
            )
            p_wdi = float(res.get("p_wdi_masked", 1.0))
            return p_wdi, res

        bc = run_besag_clifford_two_stage(
            master_seed=cfg.master_seed,
            spell_id=f"Q2_KURAMOTO_{basket_id}",
            noise_regime="GSJS",
            test_id="Q2_TRIPLE_SHIELD_WDI",
            b_base=b_base,
            b_max=b_max,
            escalation_p_threshold=escalation_p_threshold,
            eval_fn=_eval_sync_bc,
        )
        inner = dict(bc.payload)
        triple_ok = bool(
            inner.get("status") == "OK"
            and bc.p_bc <= float(cfg.alpha_level)
            and float(inner.get("max_p_loco_wdi_masked", 1.0)) <= 0.10
        )
        uid = f"F2::PRIMARY_BLIND::Q2_SYNC_{basket_id}"
        pow_el = evaluate_power_eligibility_v2("G1_ANNUAL_51", "F2", prereg)

        fdr_entries.append(
            HypothesisEntryV2(
                hypothesis_uid=uid,
                country_iso3=basket_id,
                pool="PRIMARY_BLIND",
                fdr_family="F2",
                spell_id=f"Q2_SYNC_{basket_id}",
                family_name="KURAMOTO_WDI_TRIPLE_SHIELD",
                test_label=f"Q2_KURAMOTO_TRIPLE_SHIELD_{basket_id}",
                p_value_gsjs=bc.p_bc,
                structural_gates_passed_gsjs=triple_ok,
                confirmed_mean_se2=triple_ok,
                power=pow_el,
                extra={
                    "basket_id": basket_id,
                    "r_raw": inner.get("r_raw"),
                    "r_wdi_masked": inner.get("r_wdi_masked"),
                    "max_p_loco_wdi_masked": inner.get("max_p_loco_wdi_masked"),
                    "collapsed_under_wdi_shield": inner.get("collapsed_under_wdi_shield"),
                },
            )
        )
        basket_results[basket_id] = {
            "basket_id": basket_id,
            "uid": uid,
            "evaluated": True,
            "p_bc": bc.p_bc,
            "triple_shield_gates_ok": triple_ok,
            **inner,
        }

    return fdr_entries, basket_results


def resolve_manifesto_q2_v2_verdict(
    *,
    basket_results: Mapping[str, Any],
    fdr_ledger: Mapping[str, Any],
) -> Dict[str, Any]:
    by_uid = fdr_ledger.get("by_uid", {})
    confirmed_baskets: List[str] = []
    collapsed_macro_illusion_baskets: List[str] = []
    evaluated_count = 0

    for b_id, res in basket_results.items():
        if not bool(res.get("evaluated")):
            continue
        evaluated_count += 1
        uid = str(res.get("uid", ""))
        if bool(by_uid.get(uid, {}).get("confirmed_g3", False)):
            confirmed_baskets.append(b_id)
        elif bool(res.get("collapsed_under_wdi_shield", False)):
            collapsed_macro_illusion_baskets.append(b_id)

    if evaluated_count == 0:
        return {
            "question_id": "Q2_GLOBAL",
            "status": "NOT_EVALUATED_INSUFFICIENT_BASKETS",
            "executed": False,
            "verdict": "INCONCLUSA",
            "baskets": dict(basket_results),
        }

    if len(confirmed_baskets) >= 2:
        verdict = "CONFIRMADA"
    elif len(confirmed_baskets) == 1:
        verdict = "MATIZADA"
    else:
        verdict = "REFUTADA"

    return {
        "question_id": "Q2_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "confirmed_baskets": sorted(confirmed_baskets),
        "collapsed_macro_illusion_baskets": sorted(collapsed_macro_illusion_baskets),
        "baskets": dict(basket_results),
    }
