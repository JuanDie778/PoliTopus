"""Motor para la Pregunta #2 del Manifiesto (`Q2`: Sincronización Global en la Era Digital).

En `Stage 1 (--scope usa-only)`, emite estado formal `DEFERRED_STAGE2_GLOBAL` (`executed = False`)
sin error ni penalización `BH-FDR`. En `Stage 2 (--scope global)`, ejecuta Kuramoto `R(t)` y `Delta R`
con triple escudo anti-`N7_COMMON_DRIVER` y auditoría `LOCO`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import PoliSeries
from politopus.gate3.monte_carlo import run_besag_clifford_two_stage
from politopus.sync import evaluate_kuramoto_synchronization


def evaluate_manifesto_q2(
    *,
    scope: str,
    projected_series: List[PoliSeries],
    cfg: Gate2Config,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
) -> Dict[str, Any]:
    if scope == "usa-only":
        return {
            "question_id": "Q2_GLOBAL",
            "status": "DEFERRED_STAGE2_GLOBAL",
            "executed": False,
            "verdict": "DEFERRED_STAGE2_GLOBAL",
            "reason": "Stage 1 (--scope usa-only) mantiene sellados los 47 países no-USA y agregados regionales.",
        }

    vdem_panel = [ps for ps in projected_series if ps.family == "VDEM_IDEOL" and not ps.meta.get("is_aggregate", False)]
    if len({ps.country_iso3 for ps in vdem_panel}) < int(cfg.kuramoto_min_countries):
        return {
            "question_id": "Q2_GLOBAL",
            "status": "INSUFFICIENT_PANEL_COUNTRIES",
            "executed": False,
            "verdict": "INCONCLUSO_BAJO_FRONTERA",
        }

    entries: List[Mapping[str, Any]] = []
    for ps in vdem_panel:
        # Escudo Capa 1 + Capa 2: enmascarar años con bit 0 y +2 años posteriores
        shk = (ps.exog_shock_flag & 1) > 0
        buf = shk.copy()
        for shift in (1, 2):
            if buf.size > shift:
                buf[shift:] |= shk[:-shift]
        keep = ~buf & (ps.year_ref >= 1996)
        if int(np.sum(keep)) >= 10:
            entries.append(
                {
                    "country_iso3": ps.country_iso3,
                    "t_years": ps.t_years[keep],
                    "year_ref": ps.year_ref[keep],
                    "X": ps.X[keep],
                    "pair_mode": ps.pair_mode,
                    "exog_shock_flag": np.zeros(int(np.sum(keep)), dtype=np.uint8),
                }
            )

    if len(entries) < int(cfg.kuramoto_min_countries):
        return {
            "question_id": "Q2_GLOBAL",
            "status": "INSUFFICIENT_MASKED_DIGITAL_YEARS",
            "executed": True,
            "verdict": "REFUTADA",
        }

    def _eval_sync(n_surr: int, rng: np.random.Generator) -> tuple[float, Dict[str, Any]]:
        out = evaluate_kuramoto_synchronization(
            entries,
            n_surrogates=n_surr,
            min_countries=cfg.kuramoto_min_countries,
            alpha=cfg.kuramoto_alpha,
            rng=rng,
        )
        return float(out.get("p_value", 1.0)), {
            "r_mean_digital_masked": round(float(out.get("r_mean", 0.0)), 5),
            "sync_excess": bool(out.get("sync_excess", False)),
        }

    bc = run_besag_clifford_two_stage(
        master_seed=cfg.master_seed,
        spell_id="GLOBAL_VDEM_DIGITAL_BASKET",
        noise_regime="GSJS",
        test_id="Q2_KURAMOTO_DIGITAL_MASKED",
        b_base=b_base,
        b_max=b_max,
        escalation_p_threshold=escalation_p_threshold,
        eval_fn=_eval_sync,
    )
    verdict = "CONFIRMADA" if bc.p_bc <= float(cfg.kuramoto_alpha) else "REFUTADA"
    return {
        "question_id": "Q2_GLOBAL",
        "status": "EXECUTED_CONFIRMATORY",
        "executed": True,
        "verdict": verdict,
        "p_value_bc": round(bc.p_bc, 6),
        **bc.payload,
    }
