"""Arquetipos de malla temporal `v2.0` (`G13..G16`) aditivos a `oracles/sampling.py`.

Preserva intacto `oracles/sampling.py` (`G1..G12` de Stage 1) y define los 4 nuevos
arquetipos de frontera de potencia exigidos por `R-G2-V2-6`:
  - `G13_QUARTERLY_168_BAROMETER`: trimestral `N=168`, `Span=41.75 a` (`ESP` / `EAD`).
  - `G14_QUARTERLY_124_PRES_POLL`: trimestral `N=124`, `Span=30.75 a` (`COL` / `EAD`).
  - `G15_PARL_DYNAMIC_24`: electoral irregular `N=24`, `Span=78.0 a`, `CV_dt~0.25` (`MARPOR`).
  - `G16_GLOBAL_PANEL_47`: descriptor de panel global de `47` países vírgenes (`Q2`, `Q4`, `Q5`).

Cero E/S de archivos y cero importación de `politopus/` (cumple AST de cuarentena).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import numpy as np

from oracles.sampling import default_twelve_archetypes_v12, synthetic_irregular_grid
from oracles.truth import GridDesign, ensure_f64_c


@dataclass(frozen=True)
class PanelArchetypeSpecV2:
    """Especificación declarativa de un arquetipo de panel global (`G16_GLOBAL_PANEL_47`)."""

    design_id: str
    clock_type: str
    n_countries: int
    n_regular_cabinet_episodes_min: int
    n_years_common: int
    target_questions: Tuple[str, ...]
    source_note: str


G16_PANEL_SPEC = PanelArchetypeSpecV2(
    design_id="G16_GLOBAL_PANEL_47",
    clock_type="annual_or_episode_panel",
    n_countries=47,
    n_regular_cabinet_episodes_min=500,
    n_years_common=30,
    target_questions=("Q2_GLOBAL", "Q4_ARM_4B1", "Q5_DRISCOLL_KRAAY_PANEL"),
    source_note="Panel global de 47 países no-USA (>= 500 episodios regulares no-caretaker) para Q2, Q4 Arm 4B.1 y Q5.",
)


def default_v20_archetypes(seed: int = 20261120) -> List[GridDesign]:
    """Construye los 4 arquetipos `G13..G16` de `Gate 2 v2.0` (`R-G2-V2-6`)."""
    rng = np.random.default_rng(int(seed) + 2026)

    g13_t = ensure_f64_c(1983.125 + np.arange(168, dtype=np.float64) * 0.25)
    g14_t = ensure_f64_c(1994.125 + np.arange(124, dtype=np.float64) * 0.25)
    g15_t = synthetic_irregular_grid(
        24,
        mean_dt=78.0 / 23.0,
        cv_dt=0.25,
        start_year=1945.5,
        min_dt=0.75,
        rng=rng,
    )
    g16_t = ensure_f64_c(1975.5 + np.arange(51, dtype=np.float64) * 1.0)

    return [
        GridDesign(
            design_id="G13_QUARTERLY_168_BAROMETER",
            family_archetype="EXEC_APPROVAL_QUARTERLY",
            clock_type="quarterly",
            t_years=g13_t,
            eta_opt_by_ch=(0.0400, 0.0050),
            eta_pes_by_ch=(0.1500, 0.0050),
            pair_mode="conjugate_2d",
            source_note="Barómetro trimestral 42 años (N=168, Span=41.75 yr; ESP CIS / EAD v3.0).",
        ),
        GridDesign(
            design_id="G14_QUARTERLY_124_PRES_POLL",
            family_archetype="EXEC_APPROVAL_QUARTERLY",
            clock_type="quarterly",
            t_years=g14_t,
            eta_opt_by_ch=(0.0500, 0.0050),
            eta_pes_by_ch=(0.2000, 0.0050),
            pair_mode="conjugate_2d",
            source_note="Encuesta presidencial trimestral 31 años (N=124, Span=30.75 yr; COL / EAD v3.0).",
        ),
        GridDesign(
            design_id="G15_PARL_DYNAMIC_24",
            family_archetype="MARPOR_CABINET_SUPPLY",
            clock_type="electoral",
            t_years=g15_t,
            eta_opt_by_ch=(0.0600, 0.0600),
            eta_pes_by_ch=(0.3500, 0.3500),
            pair_mode="ideology_kinematic",
            source_note="Oferta parlamentaria dinámica irregular (N=24, Span=78.0 yr, CV_dt~0.25; MARPOR).",
        ),
        GridDesign(
            design_id="G16_GLOBAL_PANEL_47",
            family_archetype="GLOBAL_PANEL_47",
            clock_type="annual",
            t_years=g16_t,
            eta_opt_by_ch=(0.0400, 0.0500),
            eta_pes_by_ch=(0.4000, 0.4000),
            pair_mode="ideology_polarization",
            source_note="Panel global anual 47 países (N=51, Span=50 yr; Q2/Q4/Q5).",
        ),
    ]


def all_sixteen_archetypes_v20(seed: int = 20261120) -> List[GridDesign]:
    """Devuelve la colección completa `G1..G16` preservando `G1..G12` intactos."""
    return default_twelve_archetypes_v12(seed=seed) + default_v20_archetypes(seed=seed)


def n10_v2_target_archetypes(seed: int = 20261120) -> List[GridDesign]:
    """Devuelve exactamente los 5 arquetipos objetivo del candado `N10_v2` (`R-G2-V2-1`)."""
    target_ids = (
        "G9_ANNUAL_44",
        "G10_QUARTERLY_149",
        "G11_QUARTERLY_196_IRR",
        "G13_QUARTERLY_168_BAROMETER",
        "G14_QUARTERLY_124_PRES_POLL",
    )
    by_id = {d.design_id: d for d in all_sixteen_archetypes_v20(seed=seed)}
    return [by_id[k] for k in target_ids]
