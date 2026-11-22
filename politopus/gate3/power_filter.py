"""Filtrado *ex-ante* de potencia independiente (`D1 = A`) y confinamiento `SAFEGUARD-3`.

Garantía `SAFEGUARD-3`:
  - El umbral `mean_sensitivity_ref >= 0.85` en `GSJS` enruta diseños bajo frontera
    (`G12_ELECTORAL_42 = 0.8293` [`F9`], `G4_ELECTORAL_16_MOD = 0.7777`, `G5_ELECTORAL_14_HIGH = 0.5468` [`F10b`])
    hacia `underpowered_registry` **única y exclusivamente en la familia `BH-FDR` `F1` (`H1a` / `Arm 4A`)**.
  - `F9` permanece 100% primario y elegible en `F1_Q4` (`Q4 Arm 4B.1` hazard presidencial) y en `F4` (`H1d`).
  - `F10b` permanece 100% elegible y activo en `F3` (`H1c`/`Q5-USA`) y en `F4` (`H1d`).
  - Cero inspección de valores de estado `X`: depende únicamente de `(family, clock_type, t_years)`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import numpy as np


@dataclass(frozen=True)
class PowerEligibility:
    design_id: str
    fdr_family: str
    gsjs_mean_sensitivity_ref: float
    mean_se2_sensitivity_ref: float
    gsjs_h1c_sensitivity: float
    mean_se2_h1c_sensitivity: float
    threshold: float
    eligible_for_fdr: bool
    routed_to_underpowered_registry: bool
    pessimistic_not_robust: bool
    verdict_if_underpowered: str = "INCONCLUSO_BAJO_FRONTERA"


def map_family_to_design_id(family: str, t_years: np.ndarray) -> str:
    """
    Mapeo determinista de `(family, t_years)` a las claves exactas `G1_ANNUAL_51 .. G12_ELECTORAL_42`
    certificadas en `Gate 2A v1.2` (`0` lectura de `X`).
    """
    fam = str(family).strip().upper()
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    dt = np.diff(t) if t.size >= 2 else np.array([1.0], dtype=np.float64)
    cv = float(np.std(dt) / max(float(np.mean(dt)), 1e-9))

    if fam in {"VDEM_IDEOL", "VDEM_INST", "USA_INST_EROSION_ANNUAL"}:
        return "G1_ANNUAL_51"
    if fam == "VOTEVIEW_HOUSE":
        return "G2_BIENNIAL_26"
    if fam == "USA_THERMOSTAT_BIENNIAL":
        return "G3_BIENNIAL_22"
    if fam in {"PARLGOV_COMPETITION", "VPARTY_ELECTION"}:
        return "G5_ELECTORAL_14_HIGH" if cv >= 0.28 else "G4_ELECTORAL_16_MOD"
    if fam in {
        "USA_EXEC_COMPETITION_BIENNIAL",
        "USA_VOTEVIEW_BICAMERAL_BIENNIAL",
        "USA_PARTY_POLES_HOUSE",
        "USA_PARTY_POLES_SENATE",
    }:
        return "G7_BIENNIAL_70"
    if fam in {"USA_VOTEVIEW_TRIFECTA_BIENNIAL", "USA_HOUSE_POPVOTE_BIENNIAL"}:
        return "G8_BIENNIAL_32"
    if fam == "USA_MACRO_POLITY_ANNUAL":
        return "G9_ANNUAL_44"
    if fam == "USA_MOOD_QUARTERLY":
        return "G10_QUARTERLY_149"
    if fam == "USA_EXEC_APPROVAL_QUARTERLY":
        return "G11_QUARTERLY_196_IRR"
    if fam == "USA_PRES_ELECTION_INCUMBENCY":
        return "G12_ELECTORAL_42"
    if fam == "USA_ANES_PARTY_AFFECT_LIKES":
        return "G5_ELECTORAL_14_HIGH"
    if fam == "USA_ANES_AFFECT_BIENNIAL":
        if cv < 0.05 and t.size >= 20:
            return "G3_BIENNIAL_22"
        return "G5_ELECTORAL_14_HIGH" if cv >= 0.28 else "G4_ELECTORAL_16_MOD"
    return "G1_ANNUAL_51"


def evaluate_power_eligibility(
    design_id: str,
    fdr_family: str,
    prereg: Mapping[str, Any],
    *,
    threshold_override: float | None = None,
) -> PowerEligibility:
    """
    Evalúa elegibilidad *ex-ante* bajo `D1 = A` + `SAFEGUARD-3`:
      - Solo cuando `fdr_family == "F1"` se exige `gsjs_mean_sensitivity_ref >= 0.85`; en caso contrario
        se desvía a `underpowered_registry` sin diluir el denominador `m` de `F1`.
      - En `F1_Q4` (Arm 4B), `F2`, `F3` (`H1c`/`Q5`) y `F4` (`H1d`), `routed_to_underpowered_registry = False`
        y `eligible_for_fdr = True`, preservando intactos a `F9` (`G12`) y `F10b` (`G5`).
    """
    f_norm = str(fdr_family).strip().upper()
    thr = (
        float(threshold_override)
        if threshold_override is not None
        else float(
            prereg.get("gate3_analysis_plan", {})
            .get("active_wave_and_pools", {})
            .get("ex_ante_power_filter_d1", {})
            .get("gsjs_sensitivity_min", prereg.get("config", {}).get("sensitivity_min_threshold", 0.85))
        )
    )

    sens_table = prereg.get("oracle_validation_summary", {}).get("sensitivity_by_design_regime", {})
    entry = sens_table.get(design_id, {})
    gsjs_block = entry.get("GSJS", {})
    mse2_block = entry.get("MEAN_SE2", {})

    gsjs_cyc = float(gsjs_block.get("mean_sensitivity_ref", 0.90))
    mse2_cyc = float(mse2_block.get("mean_sensitivity_ref", gsjs_cyc))
    gsjs_h1c = float(gsjs_block.get("h1c_horseshoe_sensitivity", 0.90))
    mse2_h1c = float(mse2_block.get("h1c_horseshoe_sensitivity", gsjs_h1c))

    if f_norm == "F1":
        passes = bool(gsjs_cyc >= thr)
        pess_not_rob = bool(mse2_cyc < thr)
        return PowerEligibility(
            design_id=design_id,
            fdr_family=f_norm,
            gsjs_mean_sensitivity_ref=gsjs_cyc,
            mean_se2_sensitivity_ref=mse2_cyc,
            gsjs_h1c_sensitivity=gsjs_h1c,
            mean_se2_h1c_sensitivity=mse2_h1c,
            threshold=thr,
            eligible_for_fdr=passes,
            routed_to_underpowered_registry=not passes,
            pessimistic_not_robust=pess_not_rob,
        )

    pess_flag = bool(mse2_h1c < thr) if f_norm == "F3" else bool(mse2_cyc < thr)
    return PowerEligibility(
        design_id=design_id,
        fdr_family=f_norm,
        gsjs_mean_sensitivity_ref=gsjs_cyc,
        mean_se2_sensitivity_ref=mse2_cyc,
        gsjs_h1c_sensitivity=gsjs_h1c,
        mean_se2_h1c_sensitivity=mse2_h1c,
        threshold=thr,
        eligible_for_fdr=True,
        routed_to_underpowered_registry=False,
        pessimistic_not_robust=pess_flag,
    )
