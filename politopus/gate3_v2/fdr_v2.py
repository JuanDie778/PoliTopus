"""Gobernanza `BH-FDR` anti-dilución de `Stage 2 Global` (`47` países vírgenes, `v2.0.3`).

Cero `pandas`, cero `pyarrow`, cero `etl`.

Invariantes garantizados:
  1. `G3-V2-RT10` (`PostStage1BenchmarkContaminationError`): prohíbe físicamente que `USA`
     (`BENCHMARK_CALIBRADO_POST_STAGE1`) entre en cualquier familia o pool `BH-FDR` de `Stage 2`.
  2. `G3-V2-RT11` (`FDRHygieneViolationError`):
     - Exactamente `<= 1` reloj primario por `(pool, country_iso3)` en `F1` (`MARPOR_CABINET_SUPPLY`
       primario universal; `COL_ELECTORAL_COMPETITION` prohibido en `F1` por `HYG-V2A-1` y restringido a `Q3/Q4/Q6`).
     - Respeta `R-G2-V2-1 AutoDowngradeTo3B`: cuando `signed_approval_promoted_to_3a == False`
       (`commit 44ee564`), bloquea `EXEC_APPROVAL_QUARTERLY` y `EAD_DYAD_APPROVAL_QUARTERLY` en `F1`
       y en los contrastes unipaís de quiralidad `H1b` de `F2`.
     - Prohibición en `F1` de familias de dispersión/afecto/erosión/competencia sin signo (`PARTY_POLES_MARPOR`,
       `GARZIA_AFFECT_ELECTION`, `INST_EROSION_ANNUAL`, `EAD_DYAD_APPROVAL_QUARTERLY`, `GBR_POLICY_MOOD_ANNUAL`,
       `COL_ELECTORAL_COMPETITION`).
     - En `F3` (`Q5`), máximo `1` contraste de polarización/afecto y `1` contraste de erosión institucional
       por `(pool, country_iso3)`.
  3. `G3-V2-RT17`: clasifica explícitamente los `6` estados epistémicos canónicos de `Manifiesto v2.0 §3`,
     incluyendo `CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL`.
  4. `SAFEGUARD-3`: `underpowered_registry` confinado exclusivamente a `F1`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

from politopus.data_access import PoliTensorND
from politopus.gate3.fdr import benjamini_hochberg_qvalues
from politopus.gate3.power_filter import PowerEligibility
from politopus.gate3_v2.exceptions_v2 import (
    FDRHygieneViolationError,
    PostStage1BenchmarkContaminationError,
)

FDR_FAMILIES_V2: tuple[str, ...] = ("F1", "F1_Q4", "F2", "F3", "F4")
EPISTEMIC_POOLS_V2: tuple[str, ...] = ("PRIMARY_BLIND", "CONTINUATION_S1_FULL")
S1_NON_USA_COUNTRIES: frozenset[str] = frozenset({"GBR", "CRI", "SWE", "NLD", "DEU"})

BANNED_F1_FAMILIES_ALWAYS: frozenset[str] = frozenset(
    {
        "PARTY_POLES_MARPOR",
        "GARZIA_AFFECT_ELECTION",
        "INST_EROSION_ANNUAL",
        "USA_INST_EROSION_ANNUAL",
        "VDEM_INST",
        "VDEM_IDEOL",
        "EAD_DYAD_APPROVAL_QUARTERLY",
        "ESP_CIS_SYMPATHY_QUARTERLY",
        "GBR_POLICY_MOOD_ANNUAL",
        "COL_ELECTORAL_COMPETITION",
        "VPARTY_POLES",
        "VPARTY_ELECTION",
    }
)


@dataclass(frozen=True)
class HypothesisEntryV2:
    hypothesis_uid: str
    country_iso3: str
    pool: str
    fdr_family: str
    spell_id: str
    family_name: str
    test_label: str
    p_value_gsjs: float
    structural_gates_passed_gsjs: bool
    confirmed_mean_se2: bool
    power: PowerEligibility
    extra: Mapping[str, Any]


def pool_for_country_v2(country_iso3: str) -> str:
    iso = str(country_iso3).strip().upper()
    if iso == "USA":
        raise PostStage1BenchmarkContaminationError(
            "Bloqueo G3-V2-RT10: USA tiene rol BENCHMARK_CALIBRADO_POST_STAGE1 y no pertenece a ningún pool FDR de Stage 2."
        )
    if iso in S1_NON_USA_COUNTRIES:
        return "CONTINUATION_S1_FULL"
    return "PRIMARY_BLIND"


def map_family_to_design_id_v2(family: str, t_years: np.ndarray) -> str:
    """Mapeo determinista `(family, t_years) -> G1..G15` exclusivamente a IDs reales de `sampling_v2.py`."""
    fam = str(family).strip().upper()
    t = np.ascontiguousarray(t_years, dtype=np.float64)
    dt = np.diff(t) if t.size >= 2 else np.array([1.0], dtype=np.float64)
    cv = float(np.std(dt) / max(float(np.mean(dt)), 1e-9))

    if fam in {"MARPOR_CABINET_SUPPLY", "PARTY_POLES_MARPOR", "VPARTY_CABINET_SUPPLY", "VPARTY_POLES"}:
        if t.size >= 18 and cv < 0.28:
            return "G15_PARL_DYNAMIC_24"
        return "G5_ELECTORAL_14_HIGH" if cv >= 0.28 else "G4_ELECTORAL_16_MOD"
    if fam in {"COL_ELECTORAL_COMPETITION", "PARLGOV_COMPETITION", "GARZIA_AFFECT_ELECTION"}:
        return "G5_ELECTORAL_14_HIGH" if cv >= 0.28 else "G4_ELECTORAL_16_MOD"
    if fam in {"EXEC_APPROVAL_QUARTERLY", "EAD_DYAD_APPROVAL_QUARTERLY", "ESP_CIS_SYMPATHY_QUARTERLY"}:
        if t.size >= 145:
            return "G13_QUARTERLY_168_BAROMETER"
        if t.size >= 100:
            return "G14_QUARTERLY_124_PRES_POLL"
        return "G10_QUARTERLY_149"
    if fam == "GBR_POLICY_MOOD_ANNUAL":
        return "G1_ANNUAL_51"
    if fam in {"INST_EROSION_ANNUAL", "VDEM_IDEOL", "VDEM_INST"}:
        return "G1_ANNUAL_51"
    return "G1_ANNUAL_51"


def evaluate_power_eligibility_v2(
    design_id: str,
    fdr_family: str,
    prereg: Mapping[str, Any],
    *,
    threshold_override: Optional[float] = None,
) -> PowerEligibility:
    """Evalúa elegibilidad *ex-ante* bajo `SAFEGUARD-3` (enrutamiento a `underpowered_registry` solo en `F1`)."""
    f_norm = str(fdr_family).strip().upper()
    thr = float(threshold_override) if threshold_override is not None else 0.85
    sens_table = prereg.get("oracle_validation_summary", {}).get("sensitivity_by_design_regime", {})
    entry = sens_table.get(design_id, {})
    gsjs_cyc = float(entry.get("GSJS", {}).get("mean_sensitivity_ref", 0.90))
    mse2_cyc = float(entry.get("MEAN_SE2", {}).get("mean_sensitivity_ref", gsjs_cyc))
    gsjs_h1c = float(entry.get("GSJS", {}).get("h1c_horseshoe_sensitivity", 0.90))
    mse2_h1c = float(entry.get("MEAN_SE2", {}).get("h1c_horseshoe_sensitivity", gsjs_h1c))

    if f_norm == "F1":
        passes = bool(gsjs_cyc >= thr)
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
            pessimistic_not_robust=bool(mse2_cyc < thr),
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


def select_primary_f1_clock_for_country(
    country_tensors: Sequence[PoliTensorND],
    *,
    signed_approval_promoted_to_3a: bool = False,
) -> Optional[PoliTensorND]:
    """
    Selecciona como máximo **1** reloj primario `F1` por país no-USA siguiendo la jerarquía `v2.0.3`:
      1. `MARPOR_CABINET_SUPPLY` (primario universal en países con cobertura MARPOR).
      2. `EXEC_APPROVAL_QUARTERLY` (SOLO si `signed_approval_promoted_to_3a == True`, que es `False` en `v2.0.3`).
      3. `PARLGOV_COMPETITION` o `VPARTY_CABINET_SUPPLY` (únicamente en países sin MARPOR / override explícito).
    (`COL_ELECTORAL_COMPETITION` tiene `f1_prohibited = True` bajo `HYG-V2A-1` y queda restringido a `Q3/Q4/Q6`).
    """
    if not country_tensors:
        return None
    non_usa = [ts for ts in country_tensors if ts.country_iso3 != "USA" and not bool(ts.meta.get("is_aggregate", False))]
    if not non_usa:
        return None

    by_fam: Dict[str, List[PoliTensorND]] = {}
    for ts in non_usa:
        by_fam.setdefault(ts.family, []).append(ts)

    priority: List[str] = ["MARPOR_CABINET_SUPPLY"]
    if signed_approval_promoted_to_3a:
        priority.append("EXEC_APPROVAL_QUARTERLY")
    priority.extend(["PARLGOV_COMPETITION", "VPARTY_CABINET_SUPPLY"])

    for fam in priority:
        cands = by_fam.get(fam, [])
        if cands:
            return sorted(cands, key=lambda s: (-int(s.t_years.size), s.tensor_id))[0]
    return None


def classify_six_state_epistemic_status_v2(
    *,
    eligible_for_fdr: bool,
    p_value_gsjs: float,
    q_value_bh: float,
    q_threshold: float,
    local_alpha: float,
    structural_gates_passed_gsjs: bool,
    confirmed_mean_se2: bool,
    pessimistic_not_robust: bool,
) -> str:
    """
    Asigna uno de los `6` estados epistémicos canónicos de `Manifiesto v2.0 §3` (`G3-V2-RT17`):
      - `INCONCLUSO_BAJO_FRONTERA`
      - `CONFIRMADO_ROBUSTO_DUAL`
      - `CONFIRMADO_GSJS_SENSIBLE_PESIMISTA`
      - `CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL`
      - `INCONCLUSO_NO_ROBUSTO_PESIMISTA`
      - `NO_DETECTADO_SOBRE_FRONTERA`
    """
    if not eligible_for_fdr:
        return "INCONCLUSO_BAJO_FRONTERA"
    if q_value_bh <= q_threshold and structural_gates_passed_gsjs:
        if confirmed_mean_se2:
            return "CONFIRMADO_ROBUSTO_DUAL"
        return "CONFIRMADO_GSJS_SENSIBLE_PESIMISTA"
    if structural_gates_passed_gsjs and p_value_gsjs <= local_alpha and confirmed_mean_se2:
        return "CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL"
    if pessimistic_not_robust:
        return "INCONCLUSO_NO_ROBUSTO_PESIMISTA"
    return "NO_DETECTADO_SOBRE_FRONTERA"


def _validate_stage2_fdr_hygiene(
    entries: Sequence[HypothesisEntryV2],
    *,
    signed_approval_promoted_to_3a: bool,
) -> None:
    seen_f1_by_pool_country: Dict[tuple[str, str], str] = {}
    seen_f3_domain_by_pool_country: Dict[tuple[str, str, str], str] = {}

    for ent in entries:
        iso = str(ent.country_iso3).strip().upper()
        if iso == "USA":
            raise PostStage1BenchmarkContaminationError(
                f"Bloqueo G3-V2-RT10: entrada '{ent.hypothesis_uid}' de USA infiltrada en el libro mayor BH-FDR de Stage 2."
            )

        fam_n = str(ent.family_name).strip()
        if ent.fdr_family == "F1":
            if fam_n in BANNED_F1_FAMILIES_ALWAYS:
                raise FDRHygieneViolationError(
                    f"Bloqueo G3-V2-RT11: familia '{fam_n}' ('{ent.hypothesis_uid}') prohibida en F1."
                )
            if not signed_approval_promoted_to_3a and fam_n == "EXEC_APPROVAL_QUARTERLY":
                raise FDRHygieneViolationError(
                    f"Bloqueo G3-V2-RT11 (AutoDowngradeTo3B): EXEC_APPROVAL_QUARTERLY ('{ent.hypothesis_uid}') "
                    "no superó N10_v2 y tiene prohibido entrar en F1 de Cámara 3A."
                )
            if not iso.startswith("AGG_") and iso not in {"GLOBAL", "WEST_22", "LATAM_18", "CEE_8"}:
                key_f1 = (ent.pool, iso)
                if key_f1 in seen_f1_by_pool_country:
                    raise FDRHygieneViolationError(
                        f"Bloqueo G3-V2-RT11 (un reloj primario por país): '{iso}' tiene múltiples entradas en F1 "
                        f"('{seen_f1_by_pool_country[key_f1]}' y '{ent.hypothesis_uid}')."
                    )
                seen_f1_by_pool_country[key_f1] = ent.hypothesis_uid

        elif ent.fdr_family == "F2":
            if not signed_approval_promoted_to_3a and fam_n in {
                "EXEC_APPROVAL_QUARTERLY",
                "EAD_DYAD_APPROVAL_QUARTERLY",
            }:
                if "H1B" in ent.test_label.upper() or "CHIRAL" in ent.test_label.upper():
                    raise FDRHygieneViolationError(
                        f"Bloqueo G3-V2-RT11 (AutoDowngradeTo3B): '{fam_n}' ('{ent.hypothesis_uid}') "
                        "fue degradado a Cámara 3B.6 y no puede entrar en F2 quiralidad."
                    )

        elif ent.fdr_family == "F3":
            dom = str(ent.extra.get("outcome_domain", "POLARIZATION_OR_AFFECT"))
            if iso not in {"GLOBAL_POOLED", "GLOBAL"} and not iso.startswith("PANEL_"):
                key_f3 = (ent.pool, iso, dom)
                if key_f3 in seen_f3_domain_by_pool_country:
                    raise FDRHygieneViolationError(
                        f"Bloqueo G3-V2-RT11: múltiples contrastes F3 para ({iso}, {dom}): "
                        f"'{seen_f3_domain_by_pool_country[key_f3]}' y '{ent.hypothesis_uid}'."
                    )
                seen_f3_domain_by_pool_country[key_f3] = ent.hypothesis_uid


def build_fdr_ledger_v2(
    entries: Sequence[HypothesisEntryV2],
    *,
    signed_approval_promoted_to_3a: bool = False,
    q_threshold: float = 0.05,
    local_alpha: float = 0.05,
) -> Dict[str, Any]:
    """Construye el libro mayor `BH-FDR` de `Stage 2 Global` (`47` países vírgenes, `0` `USA`)."""
    _validate_stage2_fdr_hygiene(entries, signed_approval_promoted_to_3a=signed_approval_promoted_to_3a)

    underpowered_registry: List[Dict[str, Any]] = []
    eligible_by_cell: Dict[tuple[str, str], List[HypothesisEntryV2]] = {
        (pool, fam): [] for pool in EPISTEMIC_POOLS_V2 for fam in FDR_FAMILIES_V2
    }

    for ent in sorted(entries, key=lambda e: e.hypothesis_uid):
        if not ent.power.eligible_for_fdr or ent.power.routed_to_underpowered_registry:
            if ent.fdr_family != "F1":
                raise FDRHygieneViolationError(
                    f"Violación SAFEGUARD-3: '{ent.hypothesis_uid}' intentó enrutar '{ent.fdr_family}' "
                    "a underpowered_registry (permitido exclusivamente en F1)."
                )
            underpowered_registry.append(
                {
                    "hypothesis_uid": ent.hypothesis_uid,
                    "country_iso3": ent.country_iso3,
                    "pool": ent.pool,
                    "fdr_family": ent.fdr_family,
                    "spell_id": ent.spell_id,
                    "family_name": ent.family_name,
                    "design_id": ent.power.design_id,
                    "gsjs_mean_sensitivity_ref": round(ent.power.gsjs_mean_sensitivity_ref, 4),
                    "threshold": ent.power.threshold,
                    "descriptive_p_gsjs": round(float(ent.p_value_gsjs), 6),
                    "epistemic_status": "INCONCLUSO_BAJO_FRONTERA",
                    "safeguard": "SAFEGUARD-3_F1_ONLY",
                }
            )
            continue

        key = (ent.pool, ent.fdr_family)
        if key not in eligible_by_cell:
            raise FDRHygieneViolationError(f"Celda FDR desconocida en Stage 2: {key}")
        eligible_by_cell[key].append(ent)

    pools_out: Dict[str, Dict[str, Any]] = {pool: {} for pool in EPISTEMIC_POOLS_V2}
    by_uid: Dict[str, Dict[str, Any]] = {}

    for pool in EPISTEMIC_POOLS_V2:
        for fam in FDR_FAMILIES_V2:
            cell_list = eligible_by_cell[(pool, fam)]
            p_vals = [float(e.p_value_gsjs) for e in cell_list]
            q_vals = benjamini_hochberg_qvalues(p_vals)
            rows: List[Dict[str, Any]] = []
            n_confirmed = 0
            n_local_unconfirmed_fdr = 0

            for ent, q_v in zip(cell_list, q_vals):
                q_float = float(q_v)
                fdr_pass = bool(q_float <= float(q_threshold) and ent.structural_gates_passed_gsjs)
                ep_status = classify_six_state_epistemic_status_v2(
                    eligible_for_fdr=True,
                    p_value_gsjs=float(ent.p_value_gsjs),
                    q_value_bh=q_float,
                    q_threshold=float(q_threshold),
                    local_alpha=float(local_alpha),
                    structural_gates_passed_gsjs=ent.structural_gates_passed_gsjs,
                    confirmed_mean_se2=ent.confirmed_mean_se2,
                    pessimistic_not_robust=ent.power.pessimistic_not_robust,
                )
                if fdr_pass:
                    n_confirmed += 1
                if ep_status == "CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL":
                    n_local_unconfirmed_fdr += 1
                row = {
                    "hypothesis_uid": ent.hypothesis_uid,
                    "country_iso3": ent.country_iso3,
                    "pool": pool,
                    "fdr_family": fam,
                    "spell_id": ent.spell_id,
                    "family_name": ent.family_name,
                    "test_label": ent.test_label,
                    "design_id": ent.power.design_id,
                    "p_value_gsjs": round(float(ent.p_value_gsjs), 6),
                    "q_value_bh": round(q_float, 6),
                    "structural_gates_passed_gsjs": bool(ent.structural_gates_passed_gsjs),
                    "confirmed_g3": fdr_pass,
                    "confirmed_mean_se2": bool(ent.confirmed_mean_se2),
                    "epistemic_status": ep_status,
                    "extra": dict(ent.extra),
                }
                rows.append(row)
                by_uid[ent.hypothesis_uid] = row

            pools_out[pool][fam] = {
                "m_tests": len(rows),
                "q_threshold": float(q_threshold),
                "n_confirmed": n_confirmed,
                "n_local_cycle_unconfirmed_global_fdr": n_local_unconfirmed_fdr,
                "tests": rows,
            }

    for up_row in underpowered_registry:
        by_uid[up_row["hypothesis_uid"]] = up_row

    return {
        "method": "Benjamini-Hochberg",
        "stage_id": "STAGE2_GLOBAL_47",
        "usa_excluded_from_fdr": True,
        "signed_approval_promoted_to_3a": bool(signed_approval_promoted_to_3a),
        "q_threshold": float(q_threshold),
        "safeguard3_f1_only_enforced": True,
        "underpowered_count": len(underpowered_registry),
        "underpowered_registry": underpowered_registry,
        "pools": pools_out,
        "by_uid": by_uid,
    }
