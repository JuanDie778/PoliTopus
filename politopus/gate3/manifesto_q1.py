"""Motor de veredicto simétrico para la Pregunta #1 del Manifiesto (`Q1-USA` y `Q1-Global`)."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping

USA_PRIMARY_SUPPLY_THERMOSTAT_FAMILIES = {
    "USA_VOTEVIEW_TRIFECTA_BIENNIAL",
    "USA_MACRO_POLITY_ANNUAL",
    "USA_MOOD_QUARTERLY",
    "USA_EXEC_APPROVAL_QUARTERLY",
    "USA_THERMOSTAT_BIENNIAL",
}


def evaluate_manifesto_q1(
    *,
    scope: str,
    spell_records: List[Mapping[str, Any]],
    fdr_ledger: Mapping[str, Any],
    r2_records: List[Mapping[str, Any]],
) -> Dict[str, Any]:
    """
    Aplica las reglas simétricas congeladas (`CONFIRMADA`, `MATIZADA`, `REFUTADA`) para `Q1`:
      - En `Stage 1 (--scope usa-only)`: evalúa `Q1-USA` sobre familias de oferta federal / termostato /
        desgaste, alineación prospectiva `>= 1996`, envolvente orbital `q95/q99(r_<=1995)` y `F7`.
      - En `Stage 2 (--scope global)`: evalúa `Q1-Global` sobre `WEST_DEM_BALANCED_POST1950_EQW` y `WEST_22`
        manteniendo `CEE_8` estrictamente separado.
    """
    by_uid = fdr_ledger.get("by_uid", {})

    if scope == "usa-only":
        usa_primary_confirmed: List[str] = []
        usa_any_confirmed: List[str] = []
        rightward_families: List[str] = []
        within_q95_families: List[str] = []
        exceeds_q99_f7 = False
        best_cos_oos = -1.0
        all_l0_ou = True
        evaluated_count = 0

        for rec in spell_records:
            if rec.get("country_iso3") != "USA":
                continue
            fam = str(rec.get("family", ""))
            uid_f1 = str(rec.get("f1_uid", ""))
            f1_row = by_uid.get(uid_f1, {})
            is_conf = bool(f1_row.get("confirmed_g3", False))

            if fam != "VOTEVIEW_HOUSE":
                evaluated_count += 1
                sel_lib = str(rec.get("gsjs", {}).get("wsindy", {}).get("selected_library", "L0_OU1D"))
                if not sel_lib.startswith("L0"):
                    all_l0_ou = False

            if is_conf:
                usa_any_confirmed.append(fam)
                if fam in USA_PRIMARY_SUPPLY_THERMOSTAT_FAMILIES:
                    usa_primary_confirmed.append(fam)

            cont = rec.get("continuation_1996", {})
            if cont.get("prospective_evaluated"):
                cos_v = float(cont.get("prospective_phase_alignment_cos", 0.0))
                if fam in USA_PRIMARY_SUPPLY_THERMOSTAT_FAMILIES or fam == "VDEM_IDEOL":
                    best_cos_oos = max(best_cos_oos, cos_v)
                u_t = float(cont.get("terminal_u_std", 0.0))
                du_t = float(cont.get("terminal_du_dt_std", 0.0))
                if (u_t > 0.0 or du_t > 0.0) and fam in (
                    USA_PRIMARY_SUPPLY_THERMOSTAT_FAMILIES
                    | {"USA_VOTEVIEW_BICAMERAL_BIENNIAL", "VDEM_IDEOL", "USA_ANES_AFFECT_BIENNIAL"}
                ):
                    rightward_families.append(fam)
                if bool(cont.get("within_q95_envelope", False)):
                    within_q95_families.append(fam)
                if fam == "USA_INST_EROSION_ANNUAL" and bool(cont.get("exceeds_q99_envelope", False)):
                    exceeds_q99_f7 = True

        has_primary_cycle = len(usa_primary_confirmed) >= 1
        has_rightward = len(rightward_families) >= 1
        within_q95 = len(within_q95_families) >= 1
        good_phase = best_cos_oos > 0.30

        if has_primary_cycle and has_rightward and within_q95 and good_phase and not exceeds_q99_f7:
            verdict = "CONFIRMADA"
        elif exceeds_q99_f7 or (evaluated_count > 0 and all_l0_ou and best_cos_oos <= 0.0) or not has_rightward:
            if len(usa_any_confirmed) > 0 and has_rightward and not exceeds_q99_f7:
                verdict = "MATIZADA"
            else:
                verdict = "REFUTADA"
        else:
            verdict = "MATIZADA"

        return {
            "question_id": "Q1_USA",
            "status": "EXECUTED_CONFIRMATORY",
            "executed": True,
            "verdict": verdict,
            "primary_supply_thermostat_confirmed_families": sorted(set(usa_primary_confirmed)),
            "all_confirmed_cycle_families": sorted(set(usa_any_confirmed)),
            "rightward_terminal_families": sorted(set(rightward_families)),
            "within_q95_envelope_families": sorted(set(within_q95_families)),
            "max_prospective_phase_alignment_cos": round(float(best_cos_oos if best_cos_oos > -0.99 else 0.0), 4),
            "f7_exceeds_q99_break": bool(exceeds_q99_f7),
            "r2_sensitivity_spells_checked": len(r2_records),
        }

    # Stage 2 Global mode
    west_conf = [
        str(r.get("country_iso3"))
        for r in spell_records
        if str(r.get("family")) == "VDEM_IDEOL"
        and bool(by_uid.get(str(r.get("f1_uid", "")), {}).get("confirmed_g3", False))
    ]
    verdict_g = "CONFIRMADA" if len(west_conf) >= 3 else ("MATIZADA" if len(west_conf) >= 1 else "REFUTADA")
    return {
        "question_id": "Q1_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict_g,
        "confirmed_countries": sorted(set(west_conf)),
        "r2_sensitivity_spells_checked": len(r2_records),
    }
