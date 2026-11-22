"""Arquetipos compactados de malla temporal `t_years` y generadores Gamma irregulares."""

from __future__ import annotations

from typing import Any, List, Mapping, Sequence

import numpy as np

from oracles.truth import GridDesign, ensure_f64_c


def synthetic_irregular_grid(
    n_obs: int,
    mean_dt: float,
    cv_dt: float,
    *,
    start_year: float = 1945.5,
    min_dt: float = 0.20,
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """
    Genera una malla `t_years` estrictamente creciente con pasos Gamma(`shape=1/cv^2`)
    reescalados exactamente al `mean_dt` objetivo.
    """
    if n_obs < 6:
        raise ValueError("n_obs debe ser >= 6.")
    if mean_dt <= 0.0:
        raise ValueError("mean_dt debe ser > 0.")
    gen = np.random.default_rng(20261120) if rng is None else rng

    if cv_dt <= 1e-6:
        t = start_year + np.arange(n_obs, dtype=np.float64) * float(mean_dt)
        return ensure_f64_c(t)

    shape = 1.0 / (float(cv_dt) ** 2)
    raw_dt = gen.gamma(shape=shape, scale=float(mean_dt) / shape, size=n_obs - 1)
    raw_dt = np.maximum(raw_dt, float(min_dt))
    target_span = float(n_obs - 1) * float(mean_dt)
    dt = raw_dt * (target_span / float(np.sum(raw_dt)))
    dt = np.maximum(dt, float(min_dt))

    t = np.empty(n_obs, dtype=np.float64)
    t[0] = float(start_year)
    t[1:] = float(start_year) + np.cumsum(dt)
    return ensure_f64_c(t)


def default_six_archetypes(seed: int = 20261120) -> List[GridDesign]:
    """
    Devuelve los 6 arquetipos representativos de malla cuando `oracles/` se ejecuta
    de forma autónoma (ej. tests unitarios sin E/S de datos).
    """
    rng = np.random.default_rng(seed)

    g1_t = 1945.5 + np.arange(51, dtype=np.float64) * 1.0
    g2_t = 1945.5 + np.arange(26, dtype=np.float64) * 2.0
    g3_t = 1953.5 + np.arange(22, dtype=np.float64) * 2.0
    g4_t = synthetic_irregular_grid(16, 3.07, 0.223, start_year=1948.7, rng=rng)
    g5_t = synthetic_irregular_grid(14, 3.60, 0.379, start_year=1945.5, rng=rng)
    g6_t = synthetic_irregular_grid(40, 2.05, 0.350, start_year=1915.5, rng=rng)

    return [
        GridDesign(
            design_id="G1_ANNUAL_51",
            family_archetype="VDEM_ANNUAL",
            clock_type="annual",
            t_years=g1_t,
            eta_opt_by_ch=(0.0315, 0.0630),
            eta_pes_by_ch=(1.5000, 1.5000),
            pair_mode="ideology_polarization",
            source_note="Arquetipo anual uniforme (N=51, Span=50 yr; VDEM_IDEOL / VDEM_INST).",
        ),
        GridDesign(
            design_id="G2_BIENNIAL_26",
            family_archetype="VOTEVIEW_HOUSE",
            clock_type="biennial",
            t_years=g2_t,
            eta_opt_by_ch=(0.0233, 0.0623),
            eta_pes_by_ch=(0.0233, 0.0623),
            pair_mode="ideology_polarization",
            source_note="Arquetipo bienal congresual (N=26, Span=50 yr; VOTEVIEW_HOUSE).",
        ),
        GridDesign(
            design_id="G3_BIENNIAL_22",
            family_archetype="USA_THERMOSTAT_BIENNIAL",
            clock_type="biennial",
            t_years=g3_t,
            eta_opt_by_ch=(0.1000, 0.0298),
            eta_pes_by_ch=(0.5000, 0.0298),
            pair_mode="conjugate_2d",
            source_note="Arquetipo bienal termostático conjugado (N=22, Span=42 yr; Mood vs House).",
        ),
        GridDesign(
            design_id="G4_ELECTORAL_16_MOD",
            family_archetype="PARLGOV_ELECTORAL_MOD",
            clock_type="electoral",
            t_years=g4_t,
            eta_opt_by_ch=(0.1000, 0.1000),
            eta_pes_by_ch=(0.5000, 0.5000),
            pair_mode="competition_2d",
            source_note="Arquetipo electoral irregularidad moderada (N=16, CV_dt~0.22; SWE/DEU).",
        ),
        GridDesign(
            design_id="G5_ELECTORAL_14_HIGH",
            family_archetype="PARLGOV_ELECTORAL_HIGH",
            clock_type="electoral",
            t_years=g5_t,
            eta_opt_by_ch=(0.1000, 0.1000),
            eta_pes_by_ch=(0.5000, 0.5000),
            pair_mode="competition_2d",
            source_note="Arquetipo electoral irregularidad alta (N=14, CV_dt~0.38; GBR/NLD).",
        ),
        GridDesign(
            design_id="G6_SYNTH_IRREG_40",
            family_archetype="SYNTH_LONG_IRREGULAR",
            clock_type="electoral",
            t_years=g6_t,
            eta_opt_by_ch=(0.0500, 0.0800),
            eta_pes_by_ch=(0.5000, 0.5000),
            pair_mode="ideology_polarization",
            source_note="Arquetipo sintético irregular largo (N=40, Span~80 yr, CV_dt~0.35).",
        ),
    ]


def compact_real_profiles_to_six_archetypes(
    profiles: Sequence[Mapping[str, Any]],
    *,
    seed: int = 20261120,
) -> List[GridDesign]:
    """
    Compacta los perfiles reales extraídos de los 16 tensores `S1_DEV` (inyectados como
    diccionarios simples sin E/S en `oracles/`) en los 6 arquetipos canónicos `G1..G6`,
    usando los `t_years` exactos de los tensores representativos y las medianas de ruido
    por familia.
    """
    if not profiles:
        return default_six_archetypes(seed=seed)

    by_id = {str(p["tensor_id"]): p for p in profiles}
    fallback = {d.design_id: d for d in default_six_archetypes(seed=seed)}

    def _median_eta(fams: set[str], key: str, ch_idx: int, default_val: float) -> float:
        vals = [
            float(p[key][ch_idx])
            for p in profiles
            if str(p.get("family")) in fams
            and p.get(key) is not None
            and p[key][ch_idx] is not None
            and np.isfinite(float(p[key][ch_idx]))
        ]
        return float(np.median(vals)) if vals else float(default_val)

    vdem_fams = {"VDEM_IDEOL", "VDEM_INST"}
    g1_src = by_id.get("USA_VDEM_IDEOL_S1DEV_S1")
    g1_t = ensure_f64_c(g1_src["t_years"]) if g1_src else fallback["G1_ANNUAL_51"].t_years
    g1 = GridDesign(
        design_id="G1_ANNUAL_51",
        family_archetype="VDEM_ANNUAL",
        clock_type="annual",
        t_years=g1_t,
        eta_opt_by_ch=(
            _median_eta(vdem_fams, "eta_opt_by_ch", 0, 0.0315),
            _median_eta(vdem_fams, "eta_opt_by_ch", 1, 0.0630),
        ),
        eta_pes_by_ch=(
            _median_eta({"VDEM_IDEOL"}, "eta_pes_by_ch", 0, 2.6228),
            _median_eta(vdem_fams, "eta_pes_by_ch", 1, 1.6415),
        ),
        pair_mode="ideology_polarization",
        source_note="Malla real USA_VDEM_IDEOL_S1DEV_S1 + medianas M5 sobre los 10 tensores anuales V-Dem en S1_DEV.",
    )

    g2_src = by_id.get("USA_VOTEVIEW_HOUSE_S1DEV_S1")
    g2_t = ensure_f64_c(g2_src["t_years"]) if g2_src else fallback["G2_BIENNIAL_26"].t_years
    g2 = GridDesign(
        design_id="G2_BIENNIAL_26",
        family_archetype="VOTEVIEW_HOUSE",
        clock_type="biennial",
        t_years=g2_t,
        eta_opt_by_ch=(
            _median_eta({"VOTEVIEW_HOUSE"}, "eta_opt_by_ch", 0, 0.0233),
            _median_eta({"VOTEVIEW_HOUSE"}, "eta_opt_by_ch", 1, 0.0623),
        ),
        eta_pes_by_ch=(
            _median_eta({"VOTEVIEW_HOUSE"}, "eta_pes_by_ch", 0, 0.0233),
            _median_eta({"VOTEVIEW_HOUSE"}, "eta_pes_by_ch", 1, 0.0623),
        ),
        pair_mode="ideology_polarization",
        source_note="Malla real USA_VOTEVIEW_HOUSE_S1DEV_S1 (error muestral intrapartidista).",
    )

    g3_src = by_id.get("USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1")
    g3_t = ensure_f64_c(g3_src["t_years"]) if g3_src else fallback["G3_BIENNIAL_22"].t_years
    g3 = GridDesign(
        design_id="G3_BIENNIAL_22",
        family_archetype="USA_THERMOSTAT_BIENNIAL",
        clock_type="biennial",
        t_years=g3_t,
        eta_opt_by_ch=(
            0.1000,
            _median_eta({"USA_THERMOSTAT_BIENNIAL"}, "eta_opt_by_ch", 1, 0.0298),
        ),
        eta_pes_by_ch=(
            0.5000,
            _median_eta({"USA_THERMOSTAT_BIENNIAL"}, "eta_pes_by_ch", 1, 0.0298),
        ),
        pair_mode="conjugate_2d",
        source_note="Malla real USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1 (Stimson Mood sin se -> conv. 0.10/0.50).",
    )

    g4_src = by_id.get("SWE_PARLGOV_COMPETITION_S1DEV_S1")
    g4_t = ensure_f64_c(g4_src["t_years"]) if g4_src else fallback["G4_ELECTORAL_16_MOD"].t_years
    g4 = GridDesign(
        design_id="G4_ELECTORAL_16_MOD",
        family_archetype="PARLGOV_ELECTORAL_MOD",
        clock_type="electoral",
        t_years=g4_t,
        eta_opt_by_ch=(0.1000, 0.1000),
        eta_pes_by_ch=(0.5000, 0.5000),
        pair_mode="competition_2d",
        source_note="Malla electoral real SWE_PARLGOV_COMPETITION_S1DEV_S1 (representa SWE/DEU, CV_dt moderado).",
    )

    g5_src = by_id.get("GBR_PARLGOV_COMPETITION_S1DEV_S2")
    g5_t = ensure_f64_c(g5_src["t_years"]) if g5_src else fallback["G5_ELECTORAL_14_HIGH"].t_years
    g5 = GridDesign(
        design_id="G5_ELECTORAL_14_HIGH",
        family_archetype="PARLGOV_ELECTORAL_HIGH",
        clock_type="electoral",
        t_years=g5_t,
        eta_opt_by_ch=(0.1000, 0.1000),
        eta_pes_by_ch=(0.5000, 0.5000),
        pair_mode="competition_2d",
        source_note="Malla electoral real GBR_PARLGOV_COMPETITION_S1DEV_S2 (representa GBR/NLD, CV_dt alto).",
    )

    rng = np.random.default_rng(seed + 600)
    g6 = GridDesign(
        design_id="G6_SYNTH_IRREG_40",
        family_archetype="SYNTH_LONG_IRREGULAR",
        clock_type="electoral",
        t_years=synthetic_irregular_grid(40, 2.05, 0.350, start_year=1915.5, rng=rng),
        eta_opt_by_ch=(0.0500, 0.0800),
        eta_pes_by_ch=(0.5000, 0.5000),
        pair_mode="ideology_polarization",
        source_note="Malla sintética Gamma irregular larga (N=40, Span=80 yr, CV_dt=0.35) para frontera de detectabilidad.",
    )

    return [g1, g2, g3, g4, g5, g6]


def default_twelve_archetypes_v12(seed: int = 20261120) -> List[GridDesign]:
    """
    Devuelve los 12 arquetipos representativos de malla `G1..G12` (`Gate 2 v1.2` §8.4)
    cuando `oracles/` se invoca de forma autónoma sin perfiles inyectados.
    """
    base6 = default_six_archetypes(seed=seed)
    rng = np.random.default_rng(seed + 1200)

    g7_t = 1857.17 + np.arange(70, dtype=np.float64) * 2.0
    g8_t = 1933.17 + np.arange(32, dtype=np.float64) * 2.0
    g9_t = 1952.5 + np.arange(44, dtype=np.float64) * 1.0
    g10_t = 1958.875 + np.arange(149, dtype=np.float64) * 0.25
    g11_t = synthetic_irregular_grid(196, 0.259, 0.2045, start_year=1945.375, min_dt=0.25, rng=rng)
    g12_t = 1828.84 + np.arange(42, dtype=np.float64) * 4.0

    ext6 = [
        GridDesign(
            design_id="G7_BIENNIAL_70",
            family_archetype="USA_CONGRESS_LONG_BIENNIAL",
            clock_type="biennial",
            t_years=g7_t,
            eta_opt_by_ch=(0.0533, 0.1680),
            eta_pes_by_ch=(0.0533, 0.1680),
            pair_mode="ideology_polarization",
            source_note="Arquetipo bienal secular 1857–1995 (N=70, Span=137.8 yr; F1, F2a, F3a, F3b).",
        ),
        GridDesign(
            design_id="G8_BIENNIAL_32",
            family_archetype="USA_TRIFECTA_POPVOTE_BIENNIAL",
            clock_type="biennial",
            t_years=g8_t,
            eta_opt_by_ch=(0.0500, 0.1000),
            eta_pes_by_ch=(0.5000, 0.5000),
            pair_mode="ideology_kinematic",
            source_note="Arquetipo bienal post-New Deal 1933–1995 (N=32, Span=61.8 yr; F2b y mapeo conservador F6).",
        ),
        GridDesign(
            design_id="G9_ANNUAL_44",
            family_archetype="USA_MACRO_POLITY_ANNUAL",
            clock_type="annual",
            t_years=g9_t,
            eta_opt_by_ch=(0.1205, 0.0050),
            eta_pes_by_ch=(0.5000, 0.0050),
            pair_mode="conjugate_2d",
            source_note="Arquetipo anual PANEL 1952–1995 (N=44, Span=43.0 yr; F4 Mood vs stock ZOH).",
        ),
        GridDesign(
            design_id="G10_QUARTERLY_149",
            family_archetype="USA_MOOD_QUARTERLY",
            clock_type="quarterly",
            t_years=g10_t,
            eta_opt_by_ch=(0.0614, 0.0050),
            eta_pes_by_ch=(0.5000, 0.0050),
            pair_mode="conjugate_2d",
            source_note="Arquetipo trimestral uniforme PANEL 1958Q4–1995Q4 (N=149, Span=37.0 yr; F5).",
        ),
        GridDesign(
            design_id="G11_QUARTERLY_196_IRR",
            family_archetype="USA_EXEC_APPROVAL_QUARTERLY",
            clock_type="quarterly",
            t_years=g11_t,
            eta_opt_by_ch=(0.0199, 0.0050),
            eta_pes_by_ch=(0.0199, 0.0050),
            pair_mode="conjugate_2d",
            source_note="Arquetipo trimestral irregular Gallup 1945–1995 (N=196, Span=50.5 yr, CV_dt=0.20; F8).",
        ),
        GridDesign(
            design_id="G12_ELECTORAL_42",
            family_archetype="USA_PRES_ELECTION_INCUMBENCY",
            clock_type="electoral",
            t_years=g12_t,
            eta_opt_by_ch=(0.1000, 0.1000),
            eta_pes_by_ch=(0.5000, 0.5000),
            pair_mode="competition_2d",
            source_note="Arquetipo electoral cuadrienal 1828–1992 (N=42, Span=164.0 yr; F9).",
        ),
    ]
    return base6 + ext6


def compact_real_profiles_to_twelve_archetypes_v12(
    profiles: Sequence[Mapping[str, Any]],
    *,
    seed: int = 20261120,
) -> List[GridDesign]:
    """
    Construye los 12 arquetipos `G1..G12` (`Gate 2 v1.2` §8.4) usando exclusivamente las mallas
    `t_years` y cocientes de ruido `(eta_opt, eta_pes)` extraídos de `S1_DEV + S1_LONG_DEV`.
    """
    if not profiles:
        return default_twelve_archetypes_v12(seed=seed)

    base6 = compact_real_profiles_to_six_archetypes(profiles, seed=seed)
    fallback12 = {d.design_id: d for d in default_twelve_archetypes_v12(seed=seed)}
    by_id = {str(p["tensor_id"]): p for p in profiles}

    def _safe_eta(p_obj: Mapping[str, Any] | None, key: str, idx: int, default_v: float) -> float:
        if p_obj is None:
            return float(default_v)
        seq = p_obj.get(key)
        if seq is None or idx >= len(seq) or seq[idx] is None or not np.isfinite(float(seq[idx])):
            return float(default_v)
        return float(seq[idx])

    p_f2a = by_id.get("USA_USA_VOTEVIEW_BICAMERAL_BIENNIAL_S1LONG_S1")
    p_f3a = by_id.get("USA_USA_PARTY_POLES_HOUSE_S1LONG_S1")
    g7 = GridDesign(
        design_id="G7_BIENNIAL_70",
        family_archetype="USA_CONGRESS_LONG_BIENNIAL",
        clock_type="biennial",
        t_years=ensure_f64_c(p_f2a["t_years"]) if p_f2a else fallback12["G7_BIENNIAL_70"].t_years,
        eta_opt_by_ch=(
            _safe_eta(p_f2a, "eta_opt_by_ch", 0, 0.0533),
            _safe_eta(p_f3a, "eta_opt_by_ch", 2, 0.1680),
        ),
        eta_pes_by_ch=(
            _safe_eta(p_f2a, "eta_pes_by_ch", 0, 0.0533),
            _safe_eta(p_f3a, "eta_pes_by_ch", 2, 0.1680),
        ),
        pair_mode="ideology_polarization",
        source_note="Malla real F2a/F3a 1857–1995 (N=70, Span=137.84 yr; F1, F2a, F3a, F3b).",
    )

    p_f2b = by_id.get("USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_S1LONG_S1")
    g8 = GridDesign(
        design_id="G8_BIENNIAL_32",
        family_archetype="USA_TRIFECTA_POPVOTE_BIENNIAL",
        clock_type="biennial",
        t_years=ensure_f64_c(p_f2b["t_years"]) if p_f2b else fallback12["G8_BIENNIAL_32"].t_years,
        eta_opt_by_ch=(
            _safe_eta(p_f2b, "eta_opt_by_ch", 0, 0.0500),
            0.1000,
        ),
        eta_pes_by_ch=(0.5000, 0.5000),
        pair_mode="ideology_kinematic",
        source_note="Malla real F2b 1933–1995 (N=32, Span=61.84 yr; F2b y mapeo conservador F6).",
    )

    p_f4 = by_id.get("USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1")
    g9 = GridDesign(
        design_id="G9_ANNUAL_44",
        family_archetype="USA_MACRO_POLITY_ANNUAL",
        clock_type="annual",
        t_years=ensure_f64_c(p_f4["t_years"]) if p_f4 else fallback12["G9_ANNUAL_44"].t_years,
        eta_opt_by_ch=(
            _safe_eta(p_f4, "eta_opt_by_ch", 0, 0.1205),
            0.0050,
        ),
        eta_pes_by_ch=(0.5000, 0.0050),
        pair_mode="conjugate_2d",
        source_note="Malla real F4 1952–1995 (N=44, Span=43.0 yr; Mood anual vs stock ejecutivo ZOH).",
    )

    p_f5 = by_id.get("USA_USA_MOOD_QUARTERLY_S1DEV_S1")
    g10 = GridDesign(
        design_id="G10_QUARTERLY_149",
        family_archetype="USA_MOOD_QUARTERLY",
        clock_type="quarterly",
        t_years=ensure_f64_c(p_f5["t_years"]) if p_f5 else fallback12["G10_QUARTERLY_149"].t_years,
        eta_opt_by_ch=(
            _safe_eta(p_f5, "eta_opt_by_ch", 0, 0.0614),
            0.0050,
        ),
        eta_pes_by_ch=(0.5000, 0.0050),
        pair_mode="conjugate_2d",
        source_note="Malla real F5 1958Q4–1995Q4 (N=149, Span=37.0 yr; Mood trimestral vs stock ZOH).",
    )

    p_f8 = by_id.get("USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2")
    g11 = GridDesign(
        design_id="G11_QUARTERLY_196_IRR",
        family_archetype="USA_EXEC_APPROVAL_QUARTERLY",
        clock_type="quarterly",
        t_years=ensure_f64_c(p_f8["t_years"]) if p_f8 else fallback12["G11_QUARTERLY_196_IRR"].t_years,
        eta_opt_by_ch=(
            _safe_eta(p_f8, "eta_opt_by_ch", 0, 0.0199),
            0.0050,
        ),
        eta_pes_by_ch=(
            _safe_eta(p_f8, "eta_pes_by_ch", 0, 0.0199),
            0.0050,
        ),
        pair_mode="conjugate_2d",
        source_note="Malla real F8 Gallup 1945Q3–1995Q4 (N=196, Span=50.5 yr, CV_dt=0.2045; aprobación vs stock ZOH).",
    )

    p_f9 = by_id.get("USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1")
    g12 = GridDesign(
        design_id="G12_ELECTORAL_42",
        family_archetype="USA_PRES_ELECTION_INCUMBENCY",
        clock_type="electoral",
        t_years=ensure_f64_c(p_f9["t_years"]) if p_f9 else fallback12["G12_ELECTORAL_42"].t_years,
        eta_opt_by_ch=(0.1000, 0.1000),
        eta_pes_by_ch=(0.5000, 0.5000),
        pair_mode="competition_2d",
        source_note="Malla real F9 1828–1992 (N=42, Span=164.0 yr; elecciones presidenciales EE. UU.).",
    )

    return base6 + [g7, g8, g9, g10, g11, g12]
