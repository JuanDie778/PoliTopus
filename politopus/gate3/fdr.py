"""Control de multiplicidad Benjamini-Hochberg (`D4 = A`), `SAFEGUARD-3` (`D1 = A`) y taxonomía dual.

Estratifica las pruebas en dos pools epistémicos disjuntos:
  - `PRIMARY_BLIND` (`0` exposición previa en Gate 2)
  - `CONTINUATION_S1_FULL` (trayectorias completas `[t_0..2026]` de países `S1`)
y dentro de cada pool ajusta independientemente las 5 familias `F1`, `F1_Q4`, `F2`, `F3`, `F4`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Sequence

import numpy as np

from politopus.gate3.power_filter import PowerEligibility

FDR_FAMILIES: tuple[str, ...] = ("F1", "F1_Q4", "F2", "F3", "F4")
EPISTEMIC_POOLS: tuple[str, ...] = ("PRIMARY_BLIND", "CONTINUATION_S1_FULL")


@dataclass(frozen=True)
class HypothesisEntry:
    hypothesis_uid: str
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


def benjamini_hochberg_qvalues(p_values: Sequence[float]) -> np.ndarray:
    """Calcula q-valores exactos monótonos de Benjamini-Hochberg (1995) en `float64`."""
    m = len(p_values)
    if m == 0:
        return np.zeros(0, dtype=np.float64)
    p = np.clip(np.asarray(p_values, dtype=np.float64), 0.0, 1.0)
    order = np.argsort(p, kind="mergesort")
    ranked_p = p[order]
    ranks = np.arange(1, m + 1, dtype=np.float64)
    raw_q = (float(m) / ranks) * ranked_p
    # Monotonía hacia atrás desde m hasta 1
    monotone_q = np.minimum.accumulate(raw_q[::-1])[::-1]
    monotone_q = np.clip(monotone_q, 0.0, 1.0)
    out = np.empty(m, dtype=np.float64)
    out[order] = monotone_q
    return out


def classify_dual_epistemic_status(
    *,
    eligible_for_fdr: bool,
    rejected_gsjs_fdr: bool,
    structural_gates_passed_gsjs: bool,
    confirmed_mean_se2: bool,
    pessimistic_not_robust: bool,
) -> str:
    """Asigna uno de los 5 estados epistémicos canónicos (`GSJS x MEAN_SE2`)."""
    if not eligible_for_fdr:
        return "INCONCLUSO_BAJO_FRONTERA"
    if rejected_gsjs_fdr and structural_gates_passed_gsjs:
        if confirmed_mean_se2:
            return "CONFIRMADO_ROBUSTO_DUAL"
        return "CONFIRMADO_GSJS_SENSIBLE_PESIMISTA"
    if pessimistic_not_robust:
        return "INCONCLUSO_NO_ROBUSTO_PESIMISTA"
    return "NO_DETECTADO_SOBRE_FRONTERA"


def build_fdr_ledger(
    entries: Sequence[HypothesisEntry],
    *,
    q_threshold: float = 0.05,
) -> Dict[str, Any]:
    """
    Construye el libro mayor `BH-FDR` completo separando:
      1. `underpowered_registry`: entradas con `routed_to_underpowered_registry == True`
         (**exclusivamente en `F1` bajo `SAFEGUARD-3`**, jamás en `F1_Q4`, `F2`, `F3`, `F4`).
      2. `pools[pool][fdr_family]`: ajuste `BH-FDR` exacto sobre todas las entradas elegibles.
    """
    underpowered_registry: List[Dict[str, Any]] = []
    eligible_by_cell: Dict[tuple[str, str], List[HypothesisEntry]] = {
        (pool, fam): [] for pool in EPISTEMIC_POOLS for fam in FDR_FAMILIES
    }

    for ent in sorted(entries, key=lambda e: e.hypothesis_uid):
        if not ent.power.eligible_for_fdr or ent.power.routed_to_underpowered_registry:
            if ent.fdr_family != "F1":
                raise RuntimeError(
                    f"Violación SAFEGUARD-3: '{ent.hypothesis_uid}' intentó enrutar '{ent.fdr_family}' "
                    "a underpowered_registry (permitido exclusivamente en F1)."
                )
            underpowered_registry.append(
                {
                    "hypothesis_uid": ent.hypothesis_uid,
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
            raise ValueError(f"Celda FDR desconocida: {key}")
        eligible_by_cell[key].append(ent)

    pools_out: Dict[str, Dict[str, Any]] = {pool: {} for pool in EPISTEMIC_POOLS}
    by_uid: Dict[str, Dict[str, Any]] = {}

    for pool in EPISTEMIC_POOLS:
        for fam in FDR_FAMILIES:
            cell_list = eligible_by_cell[(pool, fam)]
            p_vals = [float(e.p_value_gsjs) for e in cell_list]
            q_vals = benjamini_hochberg_qvalues(p_vals)
            rows: List[Dict[str, Any]] = []
            n_confirmed = 0

            for ent, q_v in zip(cell_list, q_vals):
                q_float = float(q_v)
                fdr_pass = bool(q_float <= float(q_threshold) and ent.structural_gates_passed_gsjs)
                ep_status = classify_dual_epistemic_status(
                    eligible_for_fdr=True,
                    rejected_gsjs_fdr=bool(q_float <= float(q_threshold)),
                    structural_gates_passed_gsjs=ent.structural_gates_passed_gsjs,
                    confirmed_mean_se2=ent.confirmed_mean_se2,
                    pessimistic_not_robust=ent.power.pessimistic_not_robust,
                )
                if fdr_pass:
                    n_confirmed += 1
                row = {
                    "hypothesis_uid": ent.hypothesis_uid,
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
                "tests": rows,
            }

    for up_row in underpowered_registry:
        by_uid[up_row["hypothesis_uid"]] = up_row

    return {
        "method": "Benjamini-Hochberg",
        "q_threshold": float(q_threshold),
        "safeguard3_f1_only_enforced": True,
        "underpowered_count": len(underpowered_registry),
        "underpowered_registry": underpowered_registry,
        "pools": pools_out,
        "by_uid": by_uid,
    }
