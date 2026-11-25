"""Deterministic zero-dependency Stage 2 Global SVG & HTML figure builder.

Reads EXCLUSIVELY sealed Stage 2 Global JSON artifacts (Chamber 3A + Chamber 3B +
PREREGISTRO_v2.0_GLOBAL) plus the existing untouched fig01-fig06 SVGs and pre-Stage 2
JSON summaries when updating the unified offline dashboard `index.html` in
`reports/figures_v2_preview/`.

Strict guarantees:
- 100% Python standard library + `scripts.figures.svg_primitives`.
- Single-threaded deterministic execution (--workers 1).
- Preserves fig01-fig06 byte-for-byte untouched.
- UTF-8 encoding with LF (\n) line endings, Okabe-Ito palette, and zero NaN/Infinity tokens.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from scripts.figures.svg_primitives import (
    OKABE_ITO,
    LegendItem,
    PlotBox,
    SvgCanvas,
    fmt,
    rate_wilson_ci95,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "figures_v2_preview"

PRE_STAGE2_SVG_FILENAMES: tuple[str, ...] = (
    "fig01_stage1_usa_fdr_vs_local.svg",
    "fig02_stage1_usa_parity_chirality_3b6.svg",
    "fig03_gate2_null_shields_fpr.svg",
    "fig04_gate2_power_and_classic_benchmarks.svg",
    "fig05_s1dev_tau_and_n10_sensitivity.svg",
    "fig06_ex_ante_47countries_readiness.svg",
)

STAGE2_SVG_FILENAMES: tuple[str, ...] = (
    "fig07_stage2_global_verdicts_and_f1_map.svg",
    "fig08_wsindy_hooke_laws_and_usa_mirror.svg",
    "fig09_global_panels_q2_q4_q5_q6.svg",
    "fig10_chamber3b_breaks_tipoA_vs_tipoB_and_rotation.svg",
)

ALL_SVG_FILENAMES: tuple[str, ...] = PRE_STAGE2_SVG_FILENAMES + STAGE2_SVG_FILENAMES

STAGE2_INPUT_RELPATHS: dict[str, str] = {
    "s2_receipt": "reports/gate3_stage2_global/chamber_3a/3a_execution_receipt.json",
    "s2_spells": "reports/gate3_stage2_global/chamber_3a/3a_spell_results.json",
    "s2_fdr": "reports/gate3_stage2_global/chamber_3a/3a_fdr_ledger.json",
    "s2_verdicts": "reports/gate3_stage2_global/chamber_3a/3a_manifesto_verdicts.json",
    "s2_usa": "reports/gate3_stage2_global/chamber_3a/3a_usa_post_stage1_benchmark.json",
    "s2_3b": "reports/gate3_stage2_global/chamber_3b/3b_emergence_scan.json",
    "s1_verdicts": "reports/gate3_stage1_usa/chamber_3a/3a_manifesto_verdicts.json",
    "s1_fdr": "reports/gate3_stage1_usa/chamber_3a/3a_fdr_ledger.json",
    "s1_3b": "reports/gate3_stage1_usa/chamber_3b/3b_emergent_hypotheses.json",
    "g2_cal": "reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json",
    "g2_power": "reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.json",
    "g2_sens": "reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.json",
    "w1b_cov": "reports/overnight/level1_coverage_readiness.json",
}


def write_utf8_lf(path: Path, content: str) -> None:
    """Write text deterministically as UTF-8 with strict LF (\n) line endings."""
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(normalized.encode("utf-8"))


def load_stage2_inputs(repo_root: Path = REPO_ROOT) -> tuple[dict[str, Any], dict[str, str]]:
    """Load and SHA-256 hash sealed Stage 2 + Stage 1/Gate 2 JSON artifacts."""
    payloads: dict[str, Any] = {}
    hashes: dict[str, str] = {}
    for key, relpath in STAGE2_INPUT_RELPATHS.items():
        full_path = (repo_root / relpath).resolve()
        if not full_path.is_file():
            raise FileNotFoundError(f"Required JSON artifact missing: {full_path}")
        raw_bytes = full_path.read_bytes()
        hashes[relpath] = hashlib.sha256(raw_bytes).hexdigest()
        payloads[key] = json.loads(raw_bytes.decode("utf-8"))
    return payloads, hashes


def _fam_abbrev(family: str) -> str:
    mapping = {
        "MARPOR_CABINET_SUPPLY": "MAR",
        "VPARTY_CABINET_SUPPLY": "VPA",
        "PARLGOV_COMPETITION": "PAR",
        "VDEM_IDEOL": "VDE",
        "VDEM_INST": "VDI",
        "INST_EROSION_ANNUAL": "F7",
        "PARTY_POLES_MARPOR": "POL",
        "COL_ELECTORAL_COMPETITION": "COL",
        "ESP_CIS_SYMPATHY_QUARTERLY": "CIS",
    }
    return mapping.get(family, family[:3])


def _strip_xml_decl(svg_text: str) -> str:
    lines = svg_text.splitlines()
    if lines and lines[0].startswith("<?xml"):
        return "\n".join(lines[1:])
    return svg_text


# ---------------------------------------------------------------------------
# Figure 7: Stage 2 Global Verdicts (Q1..Q6) + 33 Primary F1 Clocks + USA Callout
# ---------------------------------------------------------------------------
def build_fig07_stage2_verdicts_and_f1_map(
    s2_receipt: dict[str, Any],
    s2_spells: dict[str, Any],
    s2_fdr: dict[str, Any],
    s2_verdicts: dict[str, Any],
    s2_usa: dict[str, Any],
) -> str:
    """Build fig07_stage2_global_verdicts_and_f1_map.svg."""
    qs = s2_verdicts["questions"]
    spells = sorted(
        s2_spells["spells"],
        key=lambda sp: (float(sp["p_gls_bc"]), str(sp["country_iso3"])),
    )
    prereg_sha = str(s2_receipt["prereg_sha256"])
    n_f1 = int(s2_spells["n_primary_f1_countries"])
    n_under = int(s2_fdr["underpowered_count"])

    canvas = SvgCanvas(
        1260,
        868,
        "Stage 2 Global: Veredictos Confirmatorios Q1-Q6 y Mapa de los 33 Relojes F1",
        "Seis veredictos simétricos Q1-Q6, 33 relojes primarios F1 ordenados por p_GLS(BC) y benchmark USA aislado (0 entradas en BH-FDR).",
    )
    canvas.add_header(
        f"STAGE 2 GLOBAL (47 PAÍSES VÍRGENES) · CÁMARA 3A SELLADA (PREREG: {prereg_sha[:12]}…)",
        "Veredictos Confirmatorios Q1–Q6 y Mapa de los 33 Relojes Primarios F1",
        f"Q1=MATIZADA (NOR q_BH=0.027), Q3=MATIZADA (invarianza p=0.276), Q2/Q4/Q5/Q6=REFUTADA · 0 USA en BH-FDR · {n_under} bajo frontera",
    )

    canvas.add_legend(
        [
            LegendItem("CONFIRMADO_ROBUSTO_DUAL (NOR)", OKABE_ITO["bluish_green"], kind="marker", marker="diamond"),
            LegendItem("NO_DETECTADO_SOBRE_FRONTERA (10)", OKABE_ITO["blue"], kind="marker", marker="circle"),
            LegendItem("INCONCLUSO_BAJO_FRONTERA (22)", OKABE_ITO["slate"], kind="marker", marker="circle"),
            LegendItem("q_BH ajustado F1 (11 activos)", OKABE_ITO["vermilion"], kind="marker", marker="square"),
        ],
        x=28,
        y=90,
        cols=4,
        col_width=296.0,
    )

    # Panel A: 6 Confirmatory Verdict Cards (top-left)
    grp_a = canvas.group()
    canvas.add_text(28.0, 146.0, "A. Seis Veredictos Simétricos (Cámara 3A Global)", cls="panel-title", parent=grp_a)
    canvas.add_text(
        28.0,
        162.0,
        "47 países vírgenes (42 PRIMARY_BLIND + 5 CONTINUATION_S1_FULL)",
        cls="panel-subtitle",
        parent=grp_a,
    )

    q2_latam = qs["Q2_GLOBAL"]["baskets"]["LATAM_18_BALANCED"]
    q2_cee = qs["Q2_GLOBAL"]["baskets"]["CEE_8_POST1990"]
    q3a_0 = qs["Q3_GLOBAL"]["q3a_esp_col_dyad"][0]
    q3b = qs["Q3_GLOBAL"]["q3b_constitutional_regimes"]
    q4_b1 = qs["Q4_GLOBAL"]["details"]["arm_4b1_cabinet_hazard_fe_enp"]
    q4_b2b = qs["Q4_GLOBAL"]["details"]["arm_4b2_intra_term_wear_and_iqr"]["arm_4b2b_iqr_compression"]
    q5_dk = qs["Q5_GLOBAL"]["details"]["pooled_driscoll_kraay_panels"]["inst_erosion_neg_horacc_panel"]
    q6_recs = qs["Q6_GLOBAL"]["details"]["sensor_records"]
    q6_ok = sum(1 for r in q6_recs if r.get("status") == "OK")

    verdict_cards = [
        (
            "Q1_GLOBAL",
            str(qs["Q1_GLOBAL"]["verdict"]),
            "Termostato vs. Equilibrios Puntuados",
            f"NOR confirmado (q=0.027); {len(qs['Q1_GLOBAL']['orthogonal_erosion_alert_countries'])}/{n_f1} alertas F7 q99",
        ),
        (
            "Q2_GLOBAL",
            str(qs["Q2_GLOBAL"]["verdict"]),
            "Sincronía Kuramoto + Escudo WDI",
            f"0/3 cestas (CEE p={float(q2_cee['p_wdi_masked']):.3f}; LATAM p={float(q2_latam['p_bc']):.4f}, LOCO=0.066)",
        ),
        (
            "Q3_GLOBAL",
            str(qs["Q3_GLOBAL"]["verdict"]),
            "Espejo ESP–COL (Q3A) y Regímenes (Q3B)",
            f"Q3A nulo (p={float(q3a_0['p_bc']):.3f}); Q3B invarianza (H={float(q3b['kruskal_wallis_h']):.2f}, p={float(q3b['p_bc_regime_difference']):.3f})",
        ),
        (
            "Q4_GLOBAL",
            str(qs["Q4_GLOBAL"]["verdict"]),
            "Paradoja Calcificación–Rotación",
            f"4B.1 β_era={float(q4_b1['beta_era_net']):+.2f} (p=1.0); 4B.2b ΔIQR={float(q4_b2b['delta_iqr']):+.2f} (p={float(q4_b2b['p_bc']):.3f})",
        ),
        (
            "Q5_GLOBAL",
            str(qs["Q5_GLOBAL"]["verdict"]),
            "Herradura vs. Erosión Monopolar",
            f"0/85 países BH-FDR; panel DK γ={float(q5_dk['gamma_quad']):+.4f} (p={float(q5_dk['p_step1']):.3f})",
        ),
        (
            "Q6_GLOBAL",
            str(qs["Q6_GLOBAL"]["verdict"]),
            "Sismógrafo Walk-Forward Tipo A",
            f"0/{len(q6_recs)} alertas ({q6_ok} OK, {int(qs['Q6_GLOBAL']['details']['n_tipo_b_or_ineligible_skipped'])} Tipo B bloqueados, AUROC=N/A)",
        ),
    ]

    for idx, (qk, verd, title_q, metric_q) in enumerate(verdict_cards):
        cy = 172.0 + idx * 65.0
        is_mat = verd == "MATIZADA"
        bg = OKABE_ITO["soft_amber_bg"] if is_mat else OKABE_ITO["soft_red_bg"]
        bdr = OKABE_ITO["orange"] if is_mat else OKABE_ITO["soft_red_border"]
        fg = OKABE_ITO["orange"] if is_mat else OKABE_ITO["vermilion"]

        canvas.add_rect(28.0, cy, 488.0, 56.0, fill=OKABE_ITO["panel_bg"], stroke=OKABE_ITO["border"], rx=6.0, parent=grp_a)
        canvas.add_rect(38.0, cy + 15.0, 84.0, 26.0, fill=bg, stroke=bdr, stroke_width=1.2, rx=4.0, parent=grp_a)
        canvas.add_text(
            80.0,
            cy + 31.8,
            verd,
            cls="annot",
            anchor="middle",
            fill=fg,
            font_size=10.0,
            font_weight="700",
            parent=grp_a,
        )
        canvas.add_text(
            134.0,
            cy + 22.0,
            f"{qk.split('_')[0]} · {title_q}",
            cls="annot",
            font_size=11.0,
            font_weight="700",
            fill=OKABE_ITO["black"],
            parent=grp_a,
        )
        canvas.add_text(
            134.0,
            cy + 41.0,
            metric_q,
            cls="annot-muted",
            font_size=9.8,
            fill=OKABE_ITO["slate"],
            parent=grp_a,
        )

    # Panel B: Isolated USA Benchmark Callout (bottom-left)
    grp_b = canvas.group()
    by_top = 582.0
    canvas.add_text(28.0, by_top - 4.0, "B. Benchmark USA Aislado (0 Entradas en BH-FDR)", cls="panel-title", parent=grp_b)
    canvas.add_rect(28.0, by_top + 6.0, 488.0, 198.0, fill=OKABE_ITO["soft_blue_bg"], stroke=OKABE_ITO["blue"], stroke_width=1.2, rx=6.0, parent=grp_b)

    pf1 = s2_usa["primary_f1_mirror"]
    pf1_c = pf1["continuation_1996"]
    uq4 = s2_usa["q4_arm_4b2_mirror"]["arm_4b2b_iqr_compression"]
    uq6 = s2_usa["q6_v204_seismograph_mirror"]
    uq6_ok = [r for r in uq6["sensor_records"] if r.get("status") == "OK"]
    min_uq6_p = min(float(r["p_bc_composite"]) for r in uq6_ok)

    usa_lines = [
        f"Rol: {s2_usa['epistemic_role']} (included_in_stage2_fdr = {s2_usa['included_in_stage2_fdr']})",
        f"Tensores auditados: {int(s2_usa['n_tensors_evaluated'])} RC (+{int(s2_usa['n_sensitivity_r2_excluded'])} R2 excluidos)",
        f"Espejo F1 MARPOR (N={int(pf1['n_obs'])}): p_GLS={float(pf1['p_gls_bc']):.3f}, ley={pf1['wsindy_physics']['selected_library']}",
        f"Continuación 1996 USA: R_term={float(pf1_c['orbital_radius_terminal']):.2f} > q99={float(pf1_c['pre1995_frozen_fit']['q99_radius_le1995']):.2f}, cos={float(pf1_c['prospective_phase_alignment_cos']):+.3f}",
        f"Espejo Q4 4B.2b (Gallup): ΔIQR={float(uq4['delta_iqr']):+.2f} (p={float(uq4['p_bc']):.3f}) vs. 47p {float(q4_b2b['delta_iqr']):+.2f}",
        f"Espejo Q6 v2.0.4 (t={float(uq6['target_break_year_used']):.1f}): 0/{int(uq6['n_sensors_evaluated'])} alertas ({len(uq6_ok)} OK, min p={min_uq6_p:.3f})",
    ]
    for l_idx, l_txt in enumerate(usa_lines):
        canvas.add_text(
            42.0,
            by_top + 31.0 + l_idx * 27.5,
            l_txt,
            cls="annot" if l_idx == 0 else "annot-muted",
            font_size=10.0,
            fill=OKABE_ITO["blue"] if l_idx == 0 else OKABE_ITO["charcoal"],
            parent=grp_b,
        )

    # Panel C: All 33 Primary F1 Clocks ranked by p_GLS(BC) (right column)
    box_c = PlotBox(canvas, 652, 168, 474, 616, 0.0, 1.05, 0.0, float(len(spells)))
    box_c.draw_frame(
        f"C. Los {len(spells)} Relojes Primarios F1 (Ordenados por p_GLS BC)",
        "25 MARPOR + 5 V-Party + 3 ParlGov · Barras = IC 95 % Wilson MC",
    )
    canvas.add_rect(
        box_c.sx(0.0),
        box_c.y,
        box_c.sx(0.05) - box_c.sx(0.0),
        box_c.height,
        fill=OKABE_ITO["soft_green_bg"],
        parent=box_c.layer_bg,
    )
    box_c.draw_x_axis(
        [(0.0, "0.00"), (0.25, "0.25"), (0.50, "0.50"), (0.75, "0.75"), (1.0, "1.00")],
        "p_GLS(BC) empírico y q_BH Benjamini-Hochberg (adimensional)",
        label_offset=34.0,
    )
    box_c.draw_y_axis([], "")
    box_c.draw_vline(
        0.05,
        OKABE_ITO["reddish_purple"],
        dash="5,3",
        width=1.4,
        label="q* = 0.05",
        label_y_frac=0.97,
        label_dx=5.0,
    )

    n_sp = len(spells)
    for idx, sp in enumerate(spells):
        vy = float(n_sp - idx) - 0.5
        py = box_c.sy(vy)
        iso = str(sp["country_iso3"])
        fam_s = _fam_abbrev(str(sp["family"]))
        n_obs = int(sp["n_obs"])
        p_val = float(sp["p_gls_bc"])
        q_val = sp.get("f1_q_value_bh")
        status = str(sp["f1_epistemic_status"])
        mc_b = int(sp.get("mc_b_used_gls") or 999)

        if idx % 2 == 1:
            canvas.add_rect(
                box_c.x + 1.0,
                py - 9.0,
                box_c.width - 2.0,
                18.0,
                fill=OKABE_ITO["white"],
                opacity=0.65,
                parent=box_c.layer_bg,
            )

        is_conf = status == "CONFIRMADO_ROBUSTO_DUAL"
        is_pow = status == "NO_DETECTADO_SOBRE_FRONTERA"
        p_col = OKABE_ITO["bluish_green"] if is_conf else (OKABE_ITO["blue"] if is_pow else OKABE_ITO["slate"])
        shape = "diamond" if is_conf else "circle"

        canvas.add_text(
            box_c.x - 8.0,
            py + 3.4,
            f"{iso} ({fam_s}, N={n_obs})",
            cls="annot" if is_conf else "annot-muted",
            anchor="end",
            font_size=9.3,
            font_weight="700" if is_conf else ("600" if is_pow else "400"),
            fill=OKABE_ITO["bluish_green"] if is_conf else (OKABE_ITO["charcoal"] if is_pow else OKABE_ITO["slate"]),
            parent=box_c.layer_annot,
        )

        if q_val is not None:
            qf = float(q_val)
            canvas.add_line(
                box_c.sx(p_val),
                py,
                box_c.sx(qf),
                py,
                stroke=OKABE_ITO["light_slate"],
                stroke_width=1.6,
                parent=box_c.layer_data,
            )
            box_c.draw_point(qf, vy, shape="square", size=3.6, fill=OKABE_ITO["vermilion"], stroke_width=0.9)

        if p_val <= 0.25 or q_val is not None:
            lo_p, hi_p = rate_wilson_ci95(p_val, mc_b)
            box_c.draw_error_bar_h(py, lo_p, hi_p, color=p_col, cap_px=2.4, stroke_width=1.1)

        box_c.draw_point(p_val, vy, shape=shape, size=4.6 if is_conf else 3.6, fill=p_col, stroke_width=0.9)

        val_txt = f"{p_val:.3f} → {float(q_val):.3f}" if q_val is not None else f"{p_val:.3f} (S-3)"
        canvas.add_text(
            box_c.x + box_c.width + 8.0,
            py + 3.4,
            val_txt,
            cls="annot" if is_conf else "annot-muted",
            anchor="start",
            font_size=9.3,
            font_weight="700" if is_conf else "400",
            fill=OKABE_ITO["bluish_green"] if is_conf else (OKABE_ITO["charcoal"] if q_val is not None else OKABE_ITO["muted"]),
            parent=box_c.layer_annot,
        )

    canvas.add_footer(
        "Fuente: 3a_manifesto_verdicts.json + 3a_spell_results.json + 3a_fdr_ledger.json + 3a_usa_post_stage1_benchmark.json (Stage 2 sellado).",
        "Paleta Okabe-Ito · 0 USA en BH-FDR",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Figure 8: WSINDy / Hooke Physical Laws (3A + 3B.6) & USA Mirror Comparison
# ---------------------------------------------------------------------------
def build_fig08_wsindy_hooke_and_usa_mirror(
    s2_spells: dict[str, Any],
    s2_usa: dict[str, Any],
    s2_3b: dict[str, Any],
    s1_verdicts: dict[str, Any],
    s1_fdr: dict[str, Any],
) -> str:
    """Build fig08_wsindy_hooke_laws_and_usa_mirror.svg."""
    law_f1 = s2_spells["wsindy_law_counts_f1"]
    law_3b6 = s2_3b["module_3b6_downgraded_approval_pairs"]["wsindy_law_counts_3b6"]
    usa_recs = s2_usa["records"]
    law_usa: dict[str, int] = {
        "OVERDAMPED_MARKOV_DRIFT_L0": 0,
        "HOOKE_DAMPED_OR_COUPLED_2D": 0,
        "NONLINEAR_DUFFING_OR_HOPF": 0,
        "SUBTHRESHOLD_N": 0,
    }
    for rec in usa_recs:
        reg = str((rec.get("wsindy_physics") or {}).get("physical_law_regime", "SUBTHRESHOLD_N"))
        law_usa[reg] = law_usa.get(reg, 0) + 1

    canvas = SvgCanvas(
        1260,
        790,
        "Stage 2 Global: Leyes Físicas WSINDy/Hooke y Comparativa Espejo USA",
        "Distribución de leyes WSINDy en 3A F1 (33), 3B.6 EAD 2D (23) y USA (24), sistemas no-L0 y espejo Stage 1 v1.2 vs Stage 2 v2.0.4.",
    )
    canvas.add_header(
        "STAGE 2 GLOBAL · FÍSICA DIFERENCIAL WSINDy (3A + 3B.6) Y BENCHMARK ESPEJO USA (v1.2 vs. v2.0.4)",
        "Distribución de Leyes Físicas (Markov L0 vs. Hooke L1 / Duffing L2) y Auditoría USA",
        "Dominio del régimen sobreamortiguado L0 (64–92 %); 5 relojes F1 y 7 pares 3B.6 (incl. CHE Duffing/Hopf) exhiben estructura 2D",
    )

    canvas.add_legend(
        [
            LegendItem("OVERDAMPED_MARKOV_DRIFT (L0)", OKABE_ITO["slate"], kind="bar"),
            LegendItem("HOOKE_DAMPED_OR_COUPLED_2D (L1)", OKABE_ITO["blue"], kind="bar"),
            LegendItem("NONLINEAR_DUFFING_OR_HOPF (L2)", OKABE_ITO["vermilion"], kind="bar"),
            LegendItem("SUBTHRESHOLD_N (NONE)", OKABE_ITO["light_slate"], kind="bar"),
        ],
        x=28,
        y=90,
        cols=4,
        col_width=296.0,
    )

    # Panel A1 (top-left): 100% stacked bars across 3 domains
    box_a1 = PlotBox(canvas, 174, 170, 426, 198, 0.0, 100.0, 0.0, 3.0)
    box_a1.draw_frame(
        "A1. Distribución de Leyes WSINDy por Dominio (%)",
        "3A F1 Global (33) · 3B.6 EAD 2D (23) · Espejo USA RC (24)",
    )
    box_a1.draw_x_axis(
        [(0.0, "0%"), (25.0, "25%"), (50.0, "50%"), (75.0, "75%"), (100.0, "100%")],
        "Proporción de series clasificadas (%)",
        label_offset=32.0,
    )
    box_a1.draw_y_axis([], "")

    domains = [
        ("3A F1 Global (N=33)", law_f1),
        ("3B.6 EAD 2D (N=23)", law_3b6),
        ("USA Espejo RC (N=24)", law_usa),
    ]
    law_order = [
        ("OVERDAMPED_MARKOV_DRIFT_L0", OKABE_ITO["slate"], "L0"),
        ("HOOKE_DAMPED_OR_COUPLED_2D", OKABE_ITO["blue"], "L1"),
        ("NONLINEAR_DUFFING_OR_HOPF", OKABE_ITO["vermilion"], "L2"),
        ("SUBTHRESHOLD_N", OKABE_ITO["light_slate"], "SubN"),
    ]
    for d_idx, (d_lbl, counts) in enumerate(domains):
        vy = 2.5 - float(d_idx)
        py = box_a1.sy(vy)
        tot = sum(int(counts.get(k, 0)) for k, _, _ in law_order)
        canvas.add_text(box_a1.x - 10.0, py + 4.0, d_lbl, cls="tick-label", anchor="end", parent=box_a1.layer_annot)

        acc_pct = 0.0
        narrow_idx = 0
        for k_law, col, short_k in law_order:
            cnt = int(counts.get(k_law, 0))
            if cnt <= 0:
                continue
            pct = 100.0 * cnt / float(tot)
            x0 = box_a1.sx(acc_pct)
            x1 = box_a1.sx(acc_pct + pct)
            canvas.add_rect(x0, py - 15.0, max(2.0, x1 - x0), 30.0, fill=col, stroke=OKABE_ITO["white"], stroke_width=1.0, rx=2.0, parent=box_a1.layer_data)
            if pct >= 14.0:
                canvas.add_text(
                    (x0 + x1) / 2.0,
                    py + 3.8,
                    f"{short_k}:{cnt} ({pct:.0f}%)",
                    cls="annot",
                    anchor="middle",
                    font_size=9.5,
                    fill=OKABE_ITO["white"] if col != OKABE_ITO["light_slate"] else OKABE_ITO["black"],
                    parent=box_a1.layer_annot,
                )
            else:
                ly = py - 19.0 if (narrow_idx % 2 == 0) else py + 25.0
                narrow_idx += 1
                canvas.add_text(
                    min(box_a1.x + box_a1.width - 2.0, (x0 + x1) / 2.0),
                    ly,
                    f"{short_k}:{cnt}",
                    cls="annot",
                    anchor="middle",
                    font_size=9.2,
                    fill=col if col != OKABE_ITO["light_slate"] else OKABE_ITO["slate"],
                    parent=box_a1.layer_annot,
                )
            acc_pct += pct

    # Panel A2 (bottom-left): 7 Non-L0 3B.6 Quarterly 2D Approval Pairs (L_z)
    ead_non_l0 = [
        r
        for r in s2_3b["module_3b6_downgraded_approval_pairs"]["ead_dyad_records"]
        if (r.get("wsindy_physics") or {}).get("physical_law_regime") != "OVERDAMPED_MARKOV_DRIFT_L0"
    ]
    ead_non_l0.sort(key=lambda r: float(r["lz_unsmoothed"]), reverse=True)

    box_a2 = PlotBox(canvas, 174, 456, 426, 266, -0.58, 0.86, 0.0, float(len(ead_non_l0)))
    box_a2.draw_frame(
        f"A2. Pares 3B.6 Trimestrales con Ley L1/L2 ({len(ead_non_l0)}/23)",
        "Momento angular L_z (no suavizado) · Etiqueta: p_chir y ley WSINDy",
    )
    box_a2.draw_x_axis(
        [(-0.4, "−0.4"), (-0.2, "−0.2"), (0.0, "0.0"), (0.2, "+0.2"), (0.4, "+0.4"), (0.6, "+0.6")],
        "Momento angular L_z (plano EAD no suavizado × stock d8yr)",
        label_offset=34.0,
    )
    box_a2.draw_y_axis([], "")
    box_a2.draw_vline(0.0, OKABE_ITO["slate"], dash=None, width=1.1)

    for idx, rec in enumerate(ead_non_l0):
        vy = float(len(ead_non_l0) - idx) - 0.5
        py = box_a2.sy(vy)
        iso = str(rec["country_iso3"])
        lz_u = float(rec["lz_unsmoothed"])
        p_u = float(rec["p_chirality_unsmoothed"])
        reg = str((rec.get("wsindy_physics") or {}).get("physical_law_regime", ""))
        is_l2 = reg == "NONLINEAR_DUFFING_OR_HOPF"
        col = OKABE_ITO["vermilion"] if is_l2 else OKABE_ITO["blue"]
        law_tag = "L2" if is_l2 else "L1"

        canvas.add_text(
            box_a2.x - 10.0,
            py + 3.8,
            f"{iso} ({law_tag})",
            cls="annot" if is_l2 else "tick-label",
            anchor="end",
            fill=col if is_l2 else OKABE_ITO["charcoal"],
            parent=box_a2.layer_annot,
        )
        x0 = box_a2.sx(0.0)
        xz = box_a2.sx(lz_u)
        canvas.add_line(x0, py, xz, py, stroke=col, stroke_width=3.2 if is_l2 else 2.5, parent=box_a2.layer_data)
        box_a2.draw_point(lz_u, vy, shape="diamond" if is_l2 else "circle", size=5.2 if is_l2 else 4.5, fill=col)
        if lz_u >= 0.0:
            canvas.add_text(xz + 8.0, py + 3.6, f"{lz_u:+.3f} (p={p_u:.2f})", cls="annot", anchor="start", font_size=9.5, fill=col, parent=box_a2.layer_annot)
        else:
            canvas.add_text(box_a2.sx(0.03), py + 3.6, f"{lz_u:+.3f} (p={p_u:.2f})", cls="annot", anchor="start", font_size=9.5, fill=col, parent=box_a2.layer_annot)

    # Panel B1 (top-right): 5 F1 Hooke Clocks (T_GLS vs T_ODE)
    hooke_f1 = [
        sp for sp in s2_spells["spells"]
        if (sp.get("wsindy_physics") or {}).get("physical_law_regime") == "HOOKE_DAMPED_OR_COUPLED_2D"
    ]
    hooke_f1.sort(key=lambda sp: float(sp["p_gls_bc"]))

    box_b1 = PlotBox(canvas, 774, 170, 450, 198, 10.0, 29.0, 0.0, float(len(hooke_f1)))
    box_b1.draw_frame(
        f"B1. Los {len(hooke_f1)} Relojes F1 en Régimen Hooke (L1_DAMPED_2ND)",
        "Círculo = T_GLS espectral · Diamante = T_ODE lineal WSINDy (años)",
    )
    box_b1.draw_x_axis(
        [(12.0, "12a"), (16.0, "16a"), (20.0, "20a"), (24.0, "24a"), (28.0, "28a")],
        "Período estimado T_GLS y T_ODE (años)",
        label_offset=32.0,
    )
    box_b1.draw_y_axis([], "")

    for idx, sp in enumerate(hooke_f1):
        vy = float(len(hooke_f1) - idx) - 0.5
        py = box_b1.sy(vy)
        iso = str(sp["country_iso3"])
        t_gls = float(sp["estimated_period_yr"])
        t_ode = float(sp["wsindy_physics"]["linear_period_yr"])
        p_gls = float(sp["p_gls_bc"])
        is_conf = sp["f1_epistemic_status"] == "CONFIRMADO_ROBUSTO_DUAL"
        col = OKABE_ITO["bluish_green"] if is_conf else OKABE_ITO["blue"]

        canvas.add_text(
            box_b1.x - 10.0,
            py + 3.8,
            f"{iso} (p={p_gls:.3f})",
            cls="annot" if is_conf else "tick-label",
            anchor="end",
            fill=col if is_conf else OKABE_ITO["charcoal"],
            parent=box_b1.layer_annot,
        )
        canvas.add_line(box_b1.sx(t_gls), py, box_b1.sx(t_ode), py, stroke=OKABE_ITO["light_slate"], stroke_width=2.2, parent=box_b1.layer_data)
        box_b1.draw_point(t_gls, vy, shape="circle", size=4.6, fill=col)
        box_b1.draw_point(t_ode, vy, shape="diamond", size=4.8, fill=OKABE_ITO["orange"])
        canvas.add_text(
            box_b1.sx(max(t_gls, t_ode)) + 8.0,
            py + 3.6,
            f"{t_gls:.1f} → {t_ode:.1f} a",
            cls="annot-muted",
            anchor="start",
            font_size=9.5,
            fill=col if is_conf else OKABE_ITO["slate"],
            parent=box_b1.layer_annot,
        )

    # Panel B2 (bottom-right): Structured USA Stage 1 v1.2 vs Stage 2 v2.0.4 Mirror Table
    grp_t = canvas.group()
    tx, ty, tw, th = 646.0, 456.0, 586.0, 266.0
    canvas.add_text(tx, ty - 24.0, "B2. Auditoría Espejo USA: Stage 1 (v1.2) vs. Stage 2 (v2.0.4)", cls="panel-title", parent=grp_t)
    canvas.add_text(
        tx,
        ty - 8.0,
        "USA segregado como BENCHMARK_CALIBRADO_POST_STAGE1 (0 entradas en BH-FDR global)",
        cls="panel-subtitle",
        parent=grp_t,
    )
    canvas.add_rect(tx, ty, tw, th, fill=OKABE_ITO["panel_bg"], stroke=OKABE_ITO["border"], rx=6.0, parent=grp_t)

    # Table header
    canvas.add_rect(tx, ty, tw, 30.0, fill=OKABE_ITO["charcoal"], rx=5.0, parent=grp_t)
    canvas.add_text(tx + 10.0, ty + 19.0, "Eje", cls="annot", fill=OKABE_ITO["white"], font_size=10.0, parent=grp_t)
    canvas.add_text(tx + 106.0, ty + 19.0, "Stage 1 USA (v1.2 Sellado)", cls="annot", fill=OKABE_ITO["white"], font_size=10.0, parent=grp_t)
    canvas.add_text(tx + 344.0, ty + 19.0, "Espejo Stage 2 (v2.0.4, 24 RC)", cls="annot", fill=OKABE_ITO["white"], font_size=10.0, parent=grp_t)

    pf1 = s2_usa["primary_f1_mirror"]
    pf1_c = pf1["continuation_1996"]
    uq4a = s2_usa["q4_arm_4b2_mirror"]["arm_4b2a_wear_slope"]
    uq4b = s2_usa["q4_arm_4b2_mirror"]["arm_4b2b_iqr_compression"]
    uq5_sen = next(
        r for r in s2_usa["q5_curvature_and_erosion_mirror"]["institutional_erosion_records"]
        if r["family"] == "USA_PARTY_POLES_SENATE"
    )
    uq6 = s2_usa["q6_v204_seismograph_mirror"]
    uq6_pp = next(r for r in uq6["sensor_records"] if r["family"] == "PARTY_POLES_MARPOR")
    s1_f2b = s1_fdr["by_uid"]["F1::CONTINUATION_S1_FULL::USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_RC_S1"]
    s1_f10b = s1_fdr["by_uid"]["F4::CONTINUATION_S1_FULL::CSD_FULL::USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1"]
    s1_f3b = s1_fdr["by_uid"][
        "F3::CONTINUATION_S1_FULL::USA_USA_PARTY_POLES_SENATE_RC_S1__X__USA_USA_INST_EROSION_ANNUAL_RC_S1__Q5_USA_PARTY_POLES_SENATE_rep_p90_dim1_X_NEG_v2x_libdem"
    ]
    usa_vp = next(r for r in usa_recs if r["family"] == "VPARTY_CABINET_SUPPLY")

    mirror_rows = [
        (
            "Q1 · F1",
            f"REFUTADA (0/13); F2b p={float(s1_f2b['p_value_gsjs']):.3f}",
            f"MARPOR p={float(pf1['p_gls_bc']):.3f}; R={float(pf1_c['orbital_radius_terminal']):.2f}>q99",
        ),
        (
            "Q1 · Otros",
            f"F5 Mood p=0.023; q_BH=0.174",
            f"V-Party Cab p={float(usa_vp['gls_p_benchmark']):.3f}; F2b p=0.050",
        ),
        (
            "Q4 · 4B.2",
            "REFUTADA (0/5); Δslope=+0.377",
            f"Δslope={float(uq4a['delta_wear_slope']):+.3f}; ΔIQR={float(uq4b['delta_iqr']):+.2f}",
        ),
        (
            "Q5 · Curv.",
            f"REFUTADA (0/16); F3b p={float(s1_f3b['p_value_gsjs']):.3f}",
            f"F3b Sen. p={float(uq5_sen['p_bc']):.3f} (t={float(uq5_sen['t_hac']):.2f}); MAR p=1.0",
        ),
        (
            "Q6 · CSD",
            f"0/9 BH; F10b τ=+0.744, p={float(s1_f10b['p_value_gsjs']):.3f}",
            f"v2.0.4: 0/4; POL τ={float(uq6_pp['tau_re_lambda_2d']):+.2f}, p={float(uq6_pp['p_bc_composite']):.3f}",
        ),
        (
            "WSINDy",
            f"F7>q99={s1_verdicts['questions']['Q1']['f7_exceeds_q99_break']}; F2b T_ODE=18.4a",
            f"{law_usa['OVERDAMPED_MARKOV_DRIFT_L0']} L0 / {law_usa['HOOKE_DAMPED_OR_COUPLED_2D']} L1 (F10b) / {law_usa['SUBTHRESHOLD_N']} SubN",
        ),
    ]
    for r_idx, (c0, c1, c2) in enumerate(mirror_rows):
        ry = ty + 32.0 + r_idx * 38.5
        if r_idx % 2 == 1:
            canvas.add_rect(tx + 1.0, ry, tw - 2.0, 38.0, fill=OKABE_ITO["white"], parent=grp_t)
        canvas.add_line(tx, ry, tx + tw, ry, stroke=OKABE_ITO["grid"], stroke_width=0.9, parent=grp_t)
        canvas.add_text(tx + 10.0, ry + 23.0, c0, cls="annot", font_size=9.8, fill=OKABE_ITO["blue"], parent=grp_t)
        canvas.add_text(tx + 106.0, ry + 23.0, c1, cls="annot-muted", font_size=9.5, fill=OKABE_ITO["charcoal"], parent=grp_t)
        canvas.add_text(tx + 344.0, ry + 23.0, c2, cls="annot-muted", font_size=9.5, fill=OKABE_ITO["charcoal"], parent=grp_t)

    canvas.add_footer(
        "Fuente: 3a_spell_results.json + 3a_usa_post_stage1_benchmark.json + 3b_emergence_scan.json (3B.6) + Stage 1 3A sellado.",
        "Paleta Okabe-Ito · 0 USA en BH-FDR",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Figure 9: Global Empirical Summary of Q2, Q3, Q4, Q5, and Q6 v2.0.4
# ---------------------------------------------------------------------------
def build_fig09_global_panels_q2_q4_q5_q6(s2_verdicts: dict[str, Any]) -> str:
    """Build fig09_global_panels_q2_q4_q5_q6.svg."""
    qs = s2_verdicts["questions"]
    q2b = qs["Q2_GLOBAL"]["baskets"]
    q3a = qs["Q3_GLOBAL"]["q3a_esp_col_dyad"][0]
    q3b = qs["Q3_GLOBAL"]["q3b_constitutional_regimes"]
    q4_b1 = qs["Q4_GLOBAL"]["details"]["arm_4b1_cabinet_hazard_fe_enp"]
    q4_b2a = qs["Q4_GLOBAL"]["details"]["arm_4b2_intra_term_wear_and_iqr"]["arm_4b2a_wear_slope"]
    q4_b2b = qs["Q4_GLOBAL"]["details"]["arm_4b2_intra_term_wear_and_iqr"]["arm_4b2b_iqr_compression"]
    q5_dk = qs["Q5_GLOBAL"]["details"]["pooled_driscoll_kraay_panels"]
    q5_recs = sorted(qs["Q5_GLOBAL"]["details"]["country_records"], key=lambda x: float(x.get("p_bc", 1.0)))
    q6_ok = sorted(
        [r for r in qs["Q6_GLOBAL"]["details"]["sensor_records"] if r.get("status") == "OK"],
        key=lambda x: float(x["tau_re_lambda_2d"]),
        reverse=True,
    )

    canvas = SvgCanvas(
        1280,
        850,
        "Stage 2 Global: Síntesis Empírica de Paneles Q2, Q3, Q4, Q5 y Q6 v2.0.4",
        "Resultados confirmatorios de Kuramoto+WDI (Q2), regímenes y ESP-COL (Q3), gabinetes e IQR (Q4), Driscoll-Kraay (Q5) y sismógrafo Tipo A (Q6).",
    )
    canvas.add_header(
        "STAGE 2 GLOBAL (47 PAÍSES VÍRGENES) · PANELES CONFIRMATORIOS Q2, Q3, Q4, Q5 Y Q6 v2.0.4",
        "Evidencia Global: Escudo WDI, Regímenes Constitucionales, Gabinetes, Extremos y Sismógrafo",
        "Q3=MATIZADA (invarianza constitucional no rechazada); Q2, Q4, Q5 y Q6=REFUTADA (0 confirmaciones BH-FDR, 285 Tipo B bloqueados en Q6)",
    )

    # Panel A (top-left): Q2 Kuramoto + WDI
    box_a = PlotBox(canvas, 74, 144, 342, 244, 0.0, 3.0, 0.0, 0.85)
    box_a.draw_frame("A. Q2: Kuramoto Crudo vs. Escudo WDI", "CEE colapsa; LATAM q_BH=0.064 (LOCO=0.066)")
    box_a.draw_x_axis([(0.5, "CEE_8 (7p)"), (1.5, "LATAM_18 (17p)"), (2.5, "WEST_22 (19p)")], "", label_offset=30.0)
    box_a.draw_y_axis([(0.0, "0.0"), (0.2, "0.2"), (0.4, "0.4"), (0.6, "0.6"), (0.8, "0.8")], "Sincronía R(t)", label_offset=44.0)

    b_specs = [("CEE_8_POST1990", 0.5), ("LATAM_18_BALANCED", 1.5)]
    for b_key, cx in b_specs:
        bd = q2b[b_key]
        r_raw = float(bd["r_raw_mean"])
        r_wdi = float(bd["r_wdi_masked"])
        q95_n = float(bd["r_wdi_masked_q95_null"])
        bw = 32.0
        px = box_a.sx(cx)
        y0 = box_a.sy(0.0)
        canvas.add_rect(px - bw - 3.0, box_a.sy(r_raw), bw, y0 - box_a.sy(r_raw), fill=OKABE_ITO["vermilion"], rx=2.5, parent=box_a.layer_data)
        canvas.add_rect(px + 3.0, box_a.sy(r_wdi), bw, y0 - box_a.sy(r_wdi), fill=OKABE_ITO["blue"], rx=2.5, parent=box_a.layer_data)
        # Null q95 marker line over WDI bar
        canvas.add_line(px + 1.0, box_a.sy(q95_n), px + bw + 5.0, box_a.sy(q95_n), stroke=OKABE_ITO["black"], stroke_width=2.0, dash="3,2", parent=box_a.layer_data)
        canvas.add_text(px - bw / 2.0 - 3.0, box_a.sy(r_raw) - 6.0, f"{r_raw:.2f}", cls="annot", anchor="middle", font_size=9.5, fill=OKABE_ITO["vermilion"], parent=box_a.layer_annot)
        canvas.add_text(px + bw / 2.0 + 3.0, box_a.sy(max(r_wdi, q95_n)) - 6.0, f"{r_wdi:.2f}", cls="annot", anchor="middle", font_size=9.5, fill=OKABE_ITO["blue"], parent=box_a.layer_annot)

    # WEST_22 insufficient common years note
    px_w = box_a.sx(2.5)
    canvas.add_rect(px_w - 42.0, box_a.sy(0.36), 84.0, 56.0, fill=OKABE_ITO["white"], stroke=OKABE_ITO["border"], rx=4.0, parent=box_a.layer_annot)
    canvas.add_text(px_w, box_a.sy(0.29), "7 años", cls="annot", anchor="middle", font_size=9.8, fill=OKABE_ITO["slate"], parent=box_a.layer_annot)
    canvas.add_text(px_w, box_a.sy(0.21), "comunes", cls="annot-muted", anchor="middle", font_size=9.2, parent=box_a.layer_annot)
    canvas.add_text(px_w, box_a.sy(0.14), "(insuf.)", cls="annot-muted", anchor="middle", font_size=9.0, parent=box_a.layer_annot)
    # Mini inline legend top-right of Panel A
    canvas.add_rect(box_a.sx(1.65), box_a.y + 8.0, 10.0, 10.0, fill=OKABE_ITO["vermilion"], rx=2.0, parent=box_a.layer_annot)
    canvas.add_text(box_a.sx(1.65) + 14.0, box_a.y + 17.0, "R crudo", cls="annot-muted", font_size=9.2, parent=box_a.layer_annot)
    canvas.add_rect(box_a.sx(1.65), box_a.y + 24.0, 10.0, 10.0, fill=OKABE_ITO["blue"], rx=2.0, parent=box_a.layer_annot)
    canvas.add_text(box_a.sx(1.65) + 14.0, box_a.y + 33.0, "R WDI (— q95 nulo)", cls="annot-muted", font_size=9.2, parent=box_a.layer_annot)

    # Panel B (top-middle): Q3 Constitutional Regimes (Q3B) + ESP-COL (Q3A)
    box_b = PlotBox(canvas, 496, 144, 324, 244, 0.0, 3.0, 0.0, 30.0)
    box_b.draw_frame("B. Q3: Regímenes (Q3B) y ESP–COL (Q3A)", f"KW H={float(q3b['kruskal_wallis_h']):.2f}, p={float(q3b['p_bc_regime_difference']):.3f} → MATIZADA")
    box_b.draw_x_axis([(0.5, "Mayorit. (4)"), (1.5, "Presid. (7)"), (2.5, "Proporc. (22)")], "", label_offset=30.0)
    box_b.draw_y_axis([(0.0, "0"), (10.0, "10"), (20.0, "20"), (30.0, "30")], "Mediana T_GLS (a)", label_offset=42.0)

    meds = q3b["medians_by_regime_yr"]
    reg_bars = [
        (0.5, float(meds["PARL_MAJORITARIAN"]), OKABE_ITO["blue"]),
        (1.5, float(meds["PRESIDENTIAL"]), OKABE_ITO["orange"]),
        (2.5, float(meds["PARL_PROPORTIONAL"]), OKABE_ITO["bluish_green"]),
    ]
    for cx, mv, col in reg_bars:
        px = box_b.sx(cx)
        y0 = box_b.sy(0.0)
        canvas.add_rect(px - 28.0, box_b.sy(mv), 56.0, y0 - box_b.sy(mv), fill=col, rx=3.0, parent=box_b.layer_data)
        canvas.add_text(px, box_b.sy(mv) - 6.0, f"{mv:.2f} a", cls="annot", anchor="middle", font_size=9.8, fill=col, parent=box_b.layer_annot)

    # Q3A ESP-COL box in upper right empty region of Panel B
    canvas.add_rect(box_b.x + 114.0, box_b.y + 8.0, 202.0, 56.0, fill=OKABE_ITO["white"], stroke=OKABE_ITO["border"], rx=5.0, parent=box_b.layer_annot)
    canvas.add_text(box_b.x + 122.0, box_b.y + 23.0, "Q3A Díada ESP–COL (EAD, n=55):", cls="annot", font_size=9.3, parent=box_b.layer_annot)
    canvas.add_text(
        box_b.x + 122.0,
        box_b.y + 39.0,
        f"|CCF|={float(q3a['max_abs_ccf']):.3f} < q95={float(q3a['null_q95_max_abs_ccf']):.3f}",
        cls="annot-muted",
        font_size=9.1,
        parent=box_b.layer_annot,
    )
    canvas.add_text(
        box_b.x + 122.0,
        box_b.y + 54.0,
        f"p={float(q3a['p_bc']):.3f} · MI={float(q3a['mi_gaussian_copula']):.3f} · PLV={float(q3a['plv']):.3f}",
        cls="annot-muted",
        font_size=9.1,
        parent=box_b.layer_annot,
    )

    # Panel C (top-right): Q4 Cabinet Hazard (4B.1) & Approval Wear/IQR (4B.2)
    box_c = PlotBox(canvas, 924, 144, 326, 244, -4.6, 1.2, 0.0, 5.0)
    box_c.draw_frame("C. Q4: Gabinetes (4B.1) y Desgaste (4B.2)", "1,446 ep. competitivos (47p) · 0 brazos confirmados")
    box_c.draw_x_axis([(-4.0, "−4"), (-2.0, "−2"), (0.0, "0"), (1.0, "+1")], "Coeficiente β (cloglog 4B.1)", label_offset=30.0)
    box_c.draw_y_axis([], "")
    box_c.draw_vline(0.0, OKABE_ITO["slate"], dash="3,3", width=1.1)

    q4_items = [
        ("β_era Neto (47p)", float(q4_b1["beta_era_net"]), float(q4_b1["ci95_era_net"][0]), float(q4_b1["ci95_era_net"][1]), OKABE_ITO["blue"]),
        ("β_era ParlGov", float(q4_b1["by_source_kind"]["PARLGOV"]["beta_era_net"]), None, None, OKABE_ITO["sky_blue"]),
        ("β_era DPI (215)", float(q4_b1["by_source_kind"]["DPI"]["beta_era_net"]), None, None, OKABE_ITO["sky_blue"]),
        ("β_ENP (47p)", float(q4_b1["beta_enp"]), float(q4_b1["ci95_enp"][0]), float(q4_b1["ci95_enp"][1]), OKABE_ITO["orange"]),
    ]
    for idx, (lbl, val, lo, hi, col) in enumerate(q4_items):
        vy = 4.45 - float(idx) * 0.92
        py = box_c.sy(vy)
        canvas.add_text(box_c.x - 8.0, py + 3.6, lbl, cls="annot-muted", anchor="end", font_size=9.5, fill=OKABE_ITO["charcoal"], parent=box_c.layer_annot)
        canvas.add_line(box_c.sx(0.0), py, box_c.sx(val), py, stroke=col, stroke_width=2.6, parent=box_c.layer_data)
        if lo is not None and hi is not None:
            box_c.draw_error_bar_h(py, lo, hi, color=OKABE_ITO["black"], cap_px=3.0, stroke_width=1.2)
        box_c.draw_point(val, vy, shape="circle", size=4.4, fill=col)
        canvas.add_text(box_c.sx(0.14), py + 3.6, f"{val:+.2f}", cls="annot", anchor="start", font_size=9.3, fill=col, parent=box_c.layer_annot)

    # Bottom inside Panel C: 4B.2 summary strip
    canvas.add_rect(box_c.x + 8.0, box_c.y + 188.0, 310.0, 48.0, fill=OKABE_ITO["white"], stroke=OKABE_ITO["border"], rx=5.0, parent=box_c.layer_annot)
    canvas.add_text(
        box_c.x + 16.0,
        box_c.y + 206.0,
        f"4B.2a Pendiente (23p): Δ={float(q4_b2a['delta_wear_slope']):+.3f} (p={float(q4_b2a['p_bc']):.2f})",
        cls="annot-muted",
        font_size=9.4,
        fill=OKABE_ITO["charcoal"],
        parent=box_c.layer_annot,
    )
    canvas.add_text(
        box_c.x + 16.0,
        box_c.y + 225.0,
        f"4B.2b IQR (124 mand.): Δ={float(q4_b2b['delta_iqr']):+.2f} (p={float(q4_b2b['p_bc']):.3f}, USA −15.13)",
        cls="annot-muted",
        font_size=9.4,
        fill=OKABE_ITO["charcoal"],
        parent=box_c.layer_annot,
    )

    # Panel D (bottom-left): Q5 Pooled Driscoll-Kraay + Top 4 Nominal Country Tests
    q5_top4 = q5_recs[:4]
    q5_rows = [
        ("DK Panel: −horacc (40p)", float(q5_dk["inst_erosion_neg_horacc_panel"]["t_dk_gamma"]), float(q5_dk["inst_erosion_neg_horacc_panel"]["p_step1"]), True),
        ("DK Panel: −libdem (40p)", float(q5_dk["inst_erosion_neg_libdem_sensitivity"]["t_dk_gamma"]), float(q5_dk["inst_erosion_neg_libdem_sensitivity"]["p_step1"]), True),
        ("DK Panel: Polariz. (45p)", float(q5_dk["polarization_affect_panel"]["t_dk_gamma"]), float(q5_dk["polarization_affect_panel"]["p_step1"]), True),
    ] + [
        (
            f"{r['country_iso3']} · {'Eros.' if r['outcome_domain']=='INSTITUTIONAL_EROSION' else 'Pol.'} ({_fam_abbrev(r['family'])})",
            float(r["t_hac"]),
            float(r["p_bc"]),
            False,
        )
        for r in q5_top4
    ]

    box_d = PlotBox(canvas, 186, 488, 424, 294, -1.6, 5.2, 0.0, float(len(q5_rows)))
    box_d.draw_frame("D. Q5: Paneles Driscoll-Kraay y Top 4 Países (p≤0.05)", "0/85 países y 0/2 paneles confirman herradura tras BH-FDR (q=0.607)")
    box_d.draw_x_axis([(-1.0, "−1"), (0.0, "0"), (1.0, "+1"), (2.0, "+2"), (3.0, "+3"), (4.0, "+4")], "Estadístico t (DK en paneles / HAC en países)", label_offset=34.0)
    box_d.draw_y_axis([], "")
    box_d.draw_vline(0.0, OKABE_ITO["slate"], dash=None, width=1.1)

    # Divider between pooled panels (top 3) and country records (bottom 4)
    div_y = box_d.sy(4.0)
    canvas.add_line(box_d.x, div_y, box_d.x + box_d.width, div_y, stroke=OKABE_ITO["border"], stroke_width=1.2, dash="4,3", parent=box_d.layer_grid)

    for idx, (lbl, tv, pv, is_panel) in enumerate(q5_rows):
        vy = float(len(q5_rows) - idx) - 0.5
        py = box_d.sy(vy)
        col = OKABE_ITO["blue"] if is_panel else OKABE_ITO["orange"]
        canvas.add_text(box_d.x - 10.0, py + 3.8, lbl, cls="annot" if is_panel else "tick-label", anchor="end", font_size=9.8, fill=OKABE_ITO["charcoal"], parent=box_d.layer_annot)
        canvas.add_line(box_d.sx(0.0), py, box_d.sx(tv), py, stroke=col, stroke_width=2.8, parent=box_d.layer_data)
        box_d.draw_point(tv, vy, shape="diamond" if is_panel else "circle", size=4.8, fill=col)
        tx_p = box_d.sx(max(tv, 0.0)) + 8.0
        tag_q = f"p={pv:.3f}" if is_panel else f"p={pv:.3f} (q=0.61)"
        canvas.add_text(tx_p, py + 3.6, tag_q, cls="annot-muted", anchor="start", font_size=9.4, fill=col, parent=box_d.layer_annot)

    # Panel E (bottom-right): Q6 v2.0.4 Strict Tipo A Seismograph (9 OK sensors)
    box_e = PlotBox(canvas, 780, 488, 470, 294, -1.0, 1.38, 0.0, float(len(q6_ok)))
    box_e.draw_frame(
        f"E. Q6 v2.0.4: Sismógrafo Estricto Tipo A ({len(q6_ok)}/29 Evaluados)",
        "0 alertas CSD · 20 prefijos insuficientes · 285 Tipo B bloqueados · AUROC = N/A",
    )
    box_e.draw_x_axis([(-0.8, "−0.8"), (-0.4, "−0.4"), (0.0, "0.0"), (0.4, "+0.4"), (0.8, "+0.8"), (1.0, "+1.0")], "Tendencia Kendall τ_Re(λ_max, 2D) previa a ruptura", label_offset=34.0)
    box_e.draw_y_axis([], "")
    box_e.draw_vline(0.0, OKABE_ITO["slate"], dash=None, width=1.1)

    for idx, rec in enumerate(q6_ok):
        vy = float(len(q6_ok) - idx) - 0.5
        py = box_e.sy(vy)
        iso = str(rec["country_iso3"])
        fam_s = _fam_abbrev(str(rec["family"]))
        tau = float(rec["tau_re_lambda_2d"])
        p_c = float(rec["p_bc_composite"])
        col = OKABE_ITO["bluish_green"] if tau > 0.2 else (OKABE_ITO["vermilion"] if tau < -0.2 else OKABE_ITO["slate"])

        canvas.add_text(box_e.x - 10.0, py + 3.6, f"{iso} ({fam_s})", cls="tick-label", anchor="end", font_size=9.8, parent=box_e.layer_annot)
        canvas.add_line(box_e.sx(0.0), py, box_e.sx(tau), py, stroke=col, stroke_width=2.6, parent=box_e.layer_data)
        box_e.draw_point(tau, vy, shape="circle", size=4.5, fill=col)
        if tau >= 0.0:
            canvas.add_text(box_e.sx(tau) + 8.0, py + 3.6, f"{tau:+.2f} (p={p_c:.3f})", cls="annot-muted", anchor="start", font_size=9.2, fill=col, parent=box_e.layer_annot)
        else:
            canvas.add_text(box_e.sx(0.04), py + 3.6, f"{tau:+.2f} (p={p_c:.3f})", cls="annot-muted", anchor="start", font_size=9.2, fill=col, parent=box_e.layer_annot)

    canvas.add_footer(
        "Fuente: 3a_manifesto_verdicts.json (Stage 2 sellado, 47p, 0 USA en FDR). AUROC Q6 no definible (9/9 evaluados con ruptura; 0 controles negativos).",
        "Paleta Okabe-Ito · Cierre Confirmatorio 3A",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Figure 10: Chamber 3B Breaks (Tipo A vs B), Cultural Rotation (3B.3), Shocks (3B.5)
# ---------------------------------------------------------------------------
def build_fig10_chamber3b_breaks_rotation_shocks(s2_3b: dict[str, Any]) -> str:
    """Build fig10_chamber3b_breaks_tipoA_vs_tipoB_and_rotation.svg."""
    waves = s2_3b["module_3b4_wave_summary"]
    m3b3 = s2_3b["module_3b3_subspace_rotation_and_local_cycles"]
    rot_recs = sorted(m3b3["subspace_rotation_records"], key=lambda r: float(r["post_2008_mean_galtan_share"]), reverse=True)
    lvl_top = sorted(s2_3b["module_3b5_z25_anomalies"], key=lambda r: abs(float(r["z_score"])), reverse=True)[:5]
    vel_top = sorted(s2_3b["module_3b5_velocity_mad_shocks"], key=lambda r: abs(float(r["z_vel_mad"])), reverse=True)[:5]

    tot_a = sum(int(v) for v in waves["tipo_a_counts"].values())
    tot_b = sum(int(v) for v in waves["tipo_b_counts"].values())
    tot_all = int(waves["n_total_break_events"])
    ratio_ba = float(tot_b) / max(1.0, float(tot_a))
    pos_slopes = sum(1 for r in rot_recs if float(r["galtan_share_slope_per_yr"]) > 0.0)

    canvas = SvgCanvas(
        1280,
        840,
        "Stage 2 Global Cámara 3B: Rupturas Tipo A vs Tipo B, Rotación Cultural y Choques 3B.5",
        "Olas de rupturas PELT-BIC (3B.4), rotación rile vs galtan en 23 países MARPOR (3B.3) y mayores choques de nivel y velocidad (3B.5).",
    )
    canvas.add_header(
        "STAGE 2 GLOBAL · CÁMARA 3B EXPLORATORIA (HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS)",
        "Rupturas Tipo A vs. Tipo B (3B.4), Rotación Cultural (3B.3) y Choques Extremos (3B.5)",
        f"{tot_all} rupturas PELT-BIC ({tot_b} Tipo B = {100.0*tot_b/tot_all:.1f}% vs. {tot_a} Tipo A = {100.0*tot_a/tot_all:.1f}%) · Pendiente cultural >0 en {pos_slopes}/{len(rot_recs)} países",
    )

    # Panel A (top-left): 3B.4 Break Waves Tipo A vs Tipo B
    box_a = PlotBox(canvas, 78, 146, 526, 256, 0.0, 5.0, 0.0, 380.0)
    box_a.draw_frame(
        f"A. Olas de Rupturas PELT-BIC (3B.4: {waves['n_series_with_breaks']} Series)",
        f"Asimetría bruta B/A = {ratio_ba:.2f}× (cadencia + codificación IRT/dyad-ratios)",
    )
    win_specs = [
        ("pre_1989", "≤1988"),
        ("1989_1995", "89–95"),
        ("1996_2007", "96–07"),
        ("2008_2015", "08–15"),
        ("2016_2026", "16–26"),
    ]
    box_a.draw_x_axis([(i + 0.5, lbl) for i, (_, lbl) in enumerate(win_specs)], "Ventana histórica de ruptura estructural", label_offset=32.0)
    box_a.draw_y_axis([(0.0, "0"), (100.0, "100"), (200.0, "200"), (300.0, "300")], "Eventos PELT-BIC", label_offset=46.0)

    for i, (wk, _) in enumerate(win_specs):
        cx = float(i) + 0.5
        px = box_a.sx(cx)
        ca = int(waves["tipo_a_counts"][wk])
        cb = int(waves["tipo_b_counts"][wk])
        y0 = box_a.sy(0.0)
        bw = 28.0
        canvas.add_rect(px - bw - 2.0, box_a.sy(float(cb)), bw, y0 - box_a.sy(float(cb)), fill=OKABE_ITO["orange"], rx=2.5, parent=box_a.layer_data)
        canvas.add_rect(px + 2.0, box_a.sy(float(ca)), bw, max(2.5, y0 - box_a.sy(float(ca))), fill=OKABE_ITO["blue"], rx=2.5, parent=box_a.layer_data)
        canvas.add_text(px - bw / 2.0 - 2.0, box_a.sy(float(cb)) - 6.0, str(cb), cls="annot", anchor="middle", font_size=9.5, fill=OKABE_ITO["vermilion"], parent=box_a.layer_annot)
        canvas.add_text(px + bw / 2.0 + 2.0, box_a.sy(float(ca)) - 6.0, str(ca), cls="annot", anchor="middle", font_size=9.5, fill=OKABE_ITO["blue"], parent=box_a.layer_annot)

    # Inline legend inside top-right of Panel A
    canvas.add_rect(box_a.x + 286.0, box_a.y + 10.0, 228.0, 52.0, fill=OKABE_ITO["white"], stroke=OKABE_ITO["border"], rx=5.0, parent=box_a.layer_annot)
    canvas.add_rect(box_a.x + 298.0, box_a.y + 20.0, 11.0, 11.0, fill=OKABE_ITO["orange"], rx=2.0, parent=box_a.layer_annot)
    canvas.add_text(box_a.x + 315.0, box_a.y + 29.0, f"Tipo B latente/IRT ({tot_b}, {100.0*tot_b/tot_all:.1f}%)", cls="annot-muted", font_size=9.5, parent=box_a.layer_annot)
    canvas.add_rect(box_a.x + 298.0, box_a.y + 40.0, 11.0, 11.0, fill=OKABE_ITO["blue"], rx=2.0, parent=box_a.layer_annot)
    canvas.add_text(box_a.x + 315.0, box_a.y + 49.0, f"Tipo A causal puro ({tot_a}, {100.0*tot_a/tot_all:.1f}%)", cls="annot-muted", font_size=9.5, parent=box_a.layer_annot)

    # Panel B (bottom-left): 3B.5 Top Level & Velocity MAD Shocks
    shock_rows = [
        (f"{r['country_iso3']} {int(r['year_ref'])} ({_fam_abbrev(r['family'])})", float(r["z_score"]), True)
        for r in lvl_top
    ] + [
        (f"{r['country_iso3']} {int(r['year_ref'])} ({_fam_abbrev(r['family'])})", float(r["z_vel_mad"]), False)
        for r in vel_top
    ]

    box_b = PlotBox(canvas, 174, 488, 430, 294, -10.8, 14.5, 0.0, float(len(shock_rows)))
    box_b.draw_frame(
        f"B. Top Choques 3B.5 ({len(s2_3b['module_3b5_z25_anomalies'])} Nivel / {len(s2_3b['module_3b5_velocity_mad_shocks'])} Vel.)",
        "Arriba: Nivel |z|≥2.5 (azul) · Abajo: Velocidad |z_MAD|≥3.0 (rojo)",
    )
    box_b.draw_x_axis([(-10.0, "−10"), (-5.0, "−5"), (0.0, "0"), (5.0, "+5"), (10.0, "+10")], "Magnitud estandarizada (z / z_MAD)", label_offset=34.0)
    box_b.draw_y_axis([], "")
    box_b.draw_vline(0.0, OKABE_ITO["slate"], dash=None, width=1.1)
    canvas.add_line(box_b.x, box_b.sy(5.0), box_b.x + box_b.width, box_b.sy(5.0), stroke=OKABE_ITO["border"], stroke_width=1.2, dash="4,3", parent=box_b.layer_grid)

    for idx, (lbl, zv, is_lvl) in enumerate(shock_rows):
        vy = float(len(shock_rows) - idx) - 0.5
        py = box_b.sy(vy)
        col = OKABE_ITO["blue"] if is_lvl else OKABE_ITO["vermilion"]
        canvas.add_text(box_b.x - 10.0, py + 3.6, lbl, cls="tick-label", anchor="end", font_size=9.5, parent=box_b.layer_annot)
        canvas.add_line(box_b.sx(0.0), py, box_b.sx(zv), py, stroke=col, stroke_width=2.5, parent=box_b.layer_data)
        box_b.draw_point(zv, vy, shape="circle" if is_lvl else "diamond", size=4.4, fill=col)
        if zv >= 0.0:
            canvas.add_text(box_b.sx(zv) + 7.0, py + 3.6, f"{zv:+.2f}", cls="annot", anchor="start", font_size=9.3, fill=col, parent=box_b.layer_annot)
        else:
            canvas.add_text(box_b.sx(0.4), py + 3.6, f"{zv:+.2f}", cls="annot", anchor="start", font_size=9.3, fill=col, parent=box_b.layer_annot)

    # Panel C (right column): 3B.3 Subspace Rotation (rile vs galtan) across all 23 PARTY_POLES_MARPOR countries
    box_c = PlotBox(canvas, 704, 146, 446, 636, 0.15, 0.62, 0.0, float(len(rot_recs)))
    box_c.draw_frame(
        f"C. Rotación Cultural rile → galtan (3B.3, {len(rot_recs)} Países)",
        f"Gris = media histórica → Azul/Verde = post-2008 ({int(m3b3['n_cultural_exceeds_economic_post_2008'])} marcados >econ.)",
    )
    box_c.draw_x_axis([(0.20, "20%"), (0.30, "30%"), (0.40, "40%"), (0.50, "50%"), (0.60, "60%")], "Cuota cultural GALTAN sobre dispersión total (%)", label_offset=34.0)
    box_c.draw_y_axis([], "")
    box_c.draw_vline(0.50, OKABE_ITO["reddish_purple"], dash="5,3", width=1.4, label="50 %", label_y_frac=0.97, label_dx=4.0)

    n_rot = len(rot_recs)
    for idx, rec in enumerate(rot_recs):
        vy = float(n_rot - idx) - 0.5
        py = box_c.sy(vy)
        iso = str(rec["country_iso3"])
        m_all = float(rec["mean_galtan_share"])
        m_p08 = float(rec["post_2008_mean_galtan_share"])
        flagged = bool(rec["cultural_exceeds_economic_post_2008"])
        up = m_p08 >= m_all

        if idx % 2 == 1:
            canvas.add_rect(box_c.x + 1.0, py - 12.0, box_c.width - 2.0, 24.0, fill=OKABE_ITO["white"], opacity=0.6, parent=box_c.layer_bg)

        p_col = OKABE_ITO["bluish_green"] if flagged else (OKABE_ITO["blue"] if up else OKABE_ITO["vermilion"])
        canvas.add_text(
            box_c.x - 8.0,
            py + 3.6,
            f"{iso} ★" if flagged else iso,
            cls="annot" if flagged else "tick-label",
            anchor="end",
            font_size=9.8,
            fill=p_col if flagged else OKABE_ITO["charcoal"],
            parent=box_c.layer_annot,
        )
        canvas.add_line(box_c.sx(m_all), py, box_c.sx(m_p08), py, stroke=p_col, stroke_width=2.1, parent=box_c.layer_data)
        box_c.draw_point(m_all, vy, shape="circle", size=3.8, fill=OKABE_ITO["slate"], stroke_width=0.9)
        box_c.draw_point(m_p08, vy, shape="diamond" if flagged else "circle", size=4.6 if flagged else 4.2, fill=p_col, stroke_width=0.9)
        canvas.add_text(
            box_c.x + box_c.width + 8.0,
            py + 3.6,
            f"{m_all*100:.1f}→{m_p08*100:.1f}%",
            cls="annot" if flagged else "annot-muted",
            anchor="start",
            font_size=9.3,
            fill=p_col if flagged else OKABE_ITO["slate"],
            parent=box_c.layer_annot,
        )

    canvas.add_footer(
        "Fuente: 3b_emergence_scan.json (Stage 2 Global sellado). Etiqueta obligatoria: HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS.",
        "Paleta Okabe-Ito · Cámara 3B Exploratoria",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Unified Offline HTML5 Dashboard (fig01-fig10, preserving fig01-fig06 untouched)
# ---------------------------------------------------------------------------
def build_unified_index_html(
    svg_map: dict[str, str],
    payloads: dict[str, Any],
    input_hashes: dict[str, str],
) -> str:
    """Build self-contained offline index.html showcasing fig01-fig10."""
    e = html.escape
    s1_fdr = payloads["s1_fdr"]
    s1_v = payloads["s1_verdicts"]
    s1_3b = payloads["s1_3b"]
    g2_cal = payloads["g2_cal"]
    g2_pow = payloads["g2_power"]
    g2_sens = payloads["g2_sens"]
    w1b = payloads["w1b_cov"]
    s2_rec = payloads["s2_receipt"]
    s2_ver = payloads["s2_verdicts"]
    s2_sp = payloads["s2_spells"]
    s2_3b = payloads["s2_3b"]

    by_h = {h["id"]: h for h in s1_3b["emergent_hypotheses"]}
    h1_m = by_h["H2-EMERG-1_PARITY_HOMOGENEOUS_THERMOSTATIC_CHIRALITY"]["empirical_anchor_metrics"]
    h5_m = by_h["H2-EMERG-5_TAIL_JUMP_INSTITUTIONAL_EROSION_AT_TRANSITIONS"]["empirical_anchor_metrics"]
    pn = g2_cal["panel_nulls_certification"]
    pow_s = g2_pow["summary"]
    sens_s = g2_sens["summary"]
    q_cmp = w1b["questions_q1_to_q6_comparison"]
    qs2 = s2_ver["questions"]
    waves = s2_3b["module_3b4_wave_summary"]

    prov_rows = "\n".join(
        f"          <tr><td><code>{e(rel)}</code></td><td><code>{e(sha)}</code></td></tr>"
        for rel, sha in sorted(input_hashes.items())
    )

    verdict_rows = "\n".join(
        f"            <tr><td><code>{e(qk)}</code></td><td><code>{e(str(qs2[qk]['status']))}</code></td>"
        f"<td><strong>{e(str(qs2[qk]['verdict']))}</strong></td></tr>"
        for qk in ("Q1_GLOBAL", "Q2_GLOBAL", "Q3_GLOBAL", "Q4_GLOBAL", "Q5_GLOBAL", "Q6_GLOBAL")
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PoliTopus v2.0.4 — Catálogo Reproducible de Figuras (fig01–fig10, Stage 1 + Gate 2 + Stage 2 Global)</title>
  <style>
    :root {{
      --bg: #f1f5f9;
      --surface: #ffffff;
      --ink: #0f172a;
      --muted: #475569;
      --border: #cbd5e1;
      --blue: #0072B2;
      --green: #009E73;
      --vermilion: #D55E00;
      --orange: #E69F00;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.5;
    }}
    header {{
      background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
      color: #ffffff;
      padding: 28px 32px 22px;
      border-bottom: 4px solid var(--blue);
    }}
    header .wrap {{ max-width: 1320px; margin: 0 auto; }}
    .kicker {{
      font-size: 12px;
      letter-spacing: 0.9px;
      text-transform: uppercase;
      color: #93c5fd;
      font-weight: 700;
    }}
    h1 {{ margin: 6px 0 8px; font-size: 24px; }}
    .sub {{ margin: 0; color: #cbd5e1; font-size: 14px; }}
    .badges {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; }}
    .badge {{
      font-size: 12px;
      font-weight: 600;
      padding: 4px 10px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.1);
      border: 1px solid rgba(255, 255, 255, 0.22);
    }}
    .badge.ok {{ background: rgba(0, 158, 115, 0.22); border-color: #34d399; color: #ecfdf5; }}
    nav.tabs {{
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 10;
    }}
    .tab-bar {{
      max-width: 1320px;
      margin: 0 auto;
      padding: 10px 32px;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .tab-btn {{
      appearance: none;
      border: 1px solid var(--border);
      background: #f8fafc;
      color: var(--ink);
      font-size: 13.5px;
      font-weight: 600;
      padding: 8px 14px;
      border-radius: 6px;
      cursor: pointer;
    }}
    .tab-btn[aria-selected="true"] {{
      background: var(--blue);
      border-color: var(--blue);
      color: #ffffff;
    }}
    main {{ max-width: 1320px; margin: 24px auto 48px; padding: 0 32px; }}
    .tab-panel {{ display: none; }}
    .tab-panel.active {{ display: block; }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 20px;
      margin-bottom: 24px;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }}
    .card-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 12px;
    }}
    .card-head h2 {{ margin: 0; font-size: 17px; }}
    .dl-link {{
      font-size: 12.5px;
      font-weight: 600;
      color: var(--blue);
      text-decoration: none;
      padding: 5px 11px;
      border: 1px solid var(--blue);
      border-radius: 5px;
    }}
    .dl-link:hover {{ background: #eff6ff; }}
    .svg-frame {{ width: 100%; overflow-x: auto; }}
    .svg-frame svg {{ width: 100%; height: auto; display: block; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
      margin-top: 8px;
    }}
    th, td {{
      text-align: left;
      padding: 9px 12px;
      border-bottom: 1px solid #e2e8f0;
    }}
    th {{ background: #f8fafc; font-weight: 700; color: #1e293b; }}
    code {{
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-size: 12px;
      background: #f1f5f9;
      padding: 2px 5px;
      border-radius: 4px;
    }}
    footer {{
      max-width: 1320px;
      margin: 0 auto 40px;
      padding: 0 32px;
      font-size: 12px;
      color: var(--muted);
    }}
  </style>
</head>
<body>
  <header>
    <div class="wrap">
      <div class="kicker">PoliTopus v2.0.4 · Ola v2.0b_marpor · Atlas Vectorial Completo fig01–fig10 (Stdlib Python Puro)</div>
      <h1>Catálogo Reproducible de Figuras Vectoriales (Stage 1 USA + Gate 2 v2.0.4 + Stage 2 Global 47p)</h1>
      <p class="sub">Trazado determinísticamente desde los artefactos JSON sellados · Paleta Okabe-Ito · IC 95 % Wilson · 100 % Offline</p>
      <div class="badges">
        <span class="badge ok">Stage 2 Global EJECUTADO Y SELLADO (PREREG: {e(str(s2_rec['prereg_sha256'])[:12])}…)</span>
        <span class="badge ok">USA en BH-FDR Stage 2 = 0 (aislado)</span>
        <span class="badge">Q1={e(str(qs2['Q1_GLOBAL']['verdict']))} · Q3={e(str(qs2['Q3_GLOBAL']['verdict']))} · Q2/Q4/Q5/Q6=REFUTADA</span>
        <span class="badge">Stage 1 USA: {e(s1_v['questions']['Q1']['verdict'])} (0/64) · 10 Figuras SVG</span>
      </div>
    </div>
  </header>

  <nav class="tabs" aria-label="Bloques de figuras">
    <div class="tab-bar" role="tablist">
      <button class="tab-btn" role="tab" id="btn-stage2v" aria-controls="panel-stage2v" aria-selected="true" data-target="stage2v">Stage 2 Veredictos</button>
      <button class="tab-btn" role="tab" id="btn-stage2p" aria-controls="panel-stage2p" aria-selected="false" data-target="stage2p">Stage 2 Paneles &amp; 3B</button>
      <button class="tab-btn" role="tab" id="btn-stage1" aria-controls="panel-stage1" aria-selected="false" data-target="stage1">Stage 1</button>
      <button class="tab-btn" role="tab" id="btn-oraculos" aria-controls="panel-oraculos" aria-selected="false" data-target="oraculos">Oráculos</button>
      <button class="tab-btn" role="tab" id="btn-sensibilidad" aria-controls="panel-sensibilidad" aria-selected="false" data-target="sensibilidad">Sensibilidad</button>
      <button class="tab-btn" role="tab" id="btn-prep47" aria-controls="panel-prep47" aria-selected="false" data-target="prep47">Preparación 47p</button>
      <button class="tab-btn" role="tab" id="btn-all" aria-controls="panel-all" aria-selected="false" data-target="all">Ver las 10 Figuras</button>
    </div>
  </nav>

  <main>
    <!-- TAB S2-1: STAGE 2 VEREDICTOS & WSINDY/USA -->
    <section class="tab-panel active" id="panel-stage2v" role="tabpanel" aria-labelledby="btn-stage2v">
      <div class="card">
        <div class="card-head">
          <h2>Figura 7 · Stage 2 Global: Veredictos Confirmatorios Q1–Q6 y Mapa de los 33 Relojes F1</h2>
          <a class="dl-link" href="fig07_stage2_global_verdicts_and_f1_map.svg" target="_blank" rel="noopener">Abrir fig07 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig07_stage2_global_verdicts_and_f1_map.svg'])}</div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Figura 8 · Stage 2 Global: Leyes Físicas WSINDy/Hooke y Auditoría Espejo USA (v1.2 vs. v2.0.4)</h2>
          <a class="dl-link" href="fig08_wsindy_hooke_laws_and_usa_mirror.svg" target="_blank" rel="noopener">Abrir fig08 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig08_wsindy_hooke_laws_and_usa_mirror.svg'])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Veredictos Confirmatorios Stage 2 Global (47 Países, 0 USA en FDR)</h2>
        <table>
          <thead><tr><th>Pregunta</th><th>Estado</th><th>Veredicto Confirmatorio 3A</th></tr></thead>
          <tbody>
{verdict_rows}
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB S2-2: STAGE 2 PANELS & CHAMBER 3B -->
    <section class="tab-panel" id="panel-stage2p" role="tabpanel" aria-labelledby="btn-stage2p">
      <div class="card">
        <div class="card-head">
          <h2>Figura 9 · Stage 2 Global: Paneles Empíricos Q2, Q3, Q4, Q5 y Sismógrafo Tipo A Q6 v2.0.4</h2>
          <a class="dl-link" href="fig09_global_panels_q2_q4_q5_q6.svg" target="_blank" rel="noopener">Abrir fig09 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig09_global_panels_q2_q4_q5_q6.svg'])}</div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Figura 10 · Stage 2 Cámara 3B: Rupturas Tipo A vs. Tipo B (3B.4), Rotación Cultural (3B.3) y Choques (3B.5)</h2>
          <a class="dl-link" href="fig10_chamber3b_breaks_tipoA_vs_tipoB_and_rotation.svg" target="_blank" rel="noopener">Abrir fig10 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig10_chamber3b_breaks_tipoA_vs_tipoB_and_rotation.svg'])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Cámara 3B Exploratoria (HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS)</h2>
        <table>
          <thead><tr><th>Módulo 3B</th><th>Métrica Sellada</th><th>Interpretación Descriptiva</th></tr></thead>
          <tbody>
            <tr><td><code>3B.3</code> Rotación Cultural</td><td>23 países MARPOR · 21/23 pendiente positiva · 2/23 &gt;econ. post-2008</td><td>NLD (54.5 %) y MEX (48.1 %) marcados; ascenso secular de GALTAN en Europa Occidental</td></tr>
            <tr><td><code>3B.4</code> Rupturas PELT-BIC</td><td>{int(waves['n_total_break_events'])} eventos en {int(waves['n_series_with_breaks'])} series (841 Tipo B vs. 20 Tipo A)</td><td>Asimetría bruta 42.05× (cadencia anual + codificación IRT/dyad-ratios Tipo B frente a Tipo A)</td></tr>
            <tr><td><code>3B.5</code> Choques Extremos</td><td>{len(s2_3b['module_3b5_z25_anomalies'])} nivel (|z|&ge;2.5) · {len(s2_3b['module_3b5_velocity_mad_shocks'])} velocidad (|z_MAD|&ge;3.0)</td><td>Máximos históricos en transiciones bélicas/democráticas (1921–1947, ESP 1977, CHE 1972)</td></tr>
            <tr><td><code>3B.6</code> Pares EAD 2D</td><td>23 países · {int(s2_sp['wsindy_law_counts_f1']['HOOKE_DAMPED_OR_COUPLED_2D'])} F1 Hooke · 6 EAD Hooke + 1 Duffing/Hopf (CHE)</td><td>CHE exhibe L_z=+0.612 (p=0.020) bajo ley no lineal L2_QUAD</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB 1: STAGE 1 (UNMODIFIED fig01-fig02) -->
    <section class="tab-panel" id="panel-stage1" role="tabpanel" aria-labelledby="btn-stage1">
      <div class="card">
        <div class="card-head">
          <h2>Figura 1 · Stage 1 USA: Contraste Local p_BC vs Benjamini-Hochberg q_BH</h2>
          <a class="dl-link" href="fig01_stage1_usa_fdr_vs_local.svg" target="_blank" rel="noopener">Abrir fig01 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig01_stage1_usa_fdr_vs_local.svg'])}</div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Figura 2 · Stage 1 USA (3B.6 &amp; 3B.5): Salto 23× en Quiralidad L_z y Ruptura F7 2025</h2>
          <a class="dl-link" href="fig02_stage1_usa_parity_chirality_3b6.svg" target="_blank" rel="noopener">Abrir fig02 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig02_stage1_usa_parity_chirality_3b6.svg'])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Stage 1 USA (Cámaras 3A y 3B)</h2>
        <table>
          <thead><tr><th>Indicador / Señal</th><th>Cámara</th><th>Métrica Primaria</th><th>Ajuste / Contexto</th><th>Estado Epistémico</th></tr></thead>
          <tbody>
            <tr><td>F10b ANES Likes (CSD H1d)</td><td>3A (F4, m=6)</td><td>p_BC = {float(s1_fdr['by_uid']['F4::CONTINUATION_S1_FULL::CSD_FULL::USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1']['p_value_gsjs']):.3f}</td><td>q_BH = {float(s1_fdr['by_uid']['F4::CONTINUATION_S1_FULL::CSD_FULL::USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1']['q_value_bh']):.3f}</td><td>Diluida por BH (MEAN_SE2 = True)</td></tr>
            <tr><td>F2b Voteview Trifecta (Ciclo H1a)</td><td>3A (F1, m=13)</td><td>p_BC = {float(s1_fdr['by_uid']['F1::CONTINUATION_S1_FULL::USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_RC_S1']['p_value_gsjs']):.4f}</td><td>q_BH = {float(s1_fdr['by_uid']['F1::CONTINUATION_S1_FULL::USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_RC_S1']['q_value_bh']):.4f}</td><td>Diluida en m=13 familias USA</td></tr>
            <tr><td>W-F8-PARITY (Gallup I_exec · A_t)</td><td>3B.6</td><td>L_z = {float(h1_m['primary_cancelled_lz']):+.4f} &rarr; {float(h1_m['homogeneous_signed_approval_lz']):+.4f}</td><td>p_MC = {float(h1_m['primary_cancelled_chirality_p']):.3f} &rarr; {float(h1_m['homogeneous_signed_approval_chirality_p']):.3f}</td><td>HALLAZGO_EMERGENTE (23.0× |L_z|)</td></tr>
            <tr><td>Ruptura F7 Erosión Inst. 2025</td><td>3A Q1 + 3B.5</td><td>z_resid = {float(h5_m['USA_INST_EROSION_ANNUAL_2025_z']):+.2f}&sigma;</td><td>f7_exceeds_q99_break = {e(str(s1_v['questions']['Q1']['f7_exceeds_q99_break']))}</td><td>Mayor salto negativo del registro</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB 2: ORACULOS (UNMODIFIED fig03-fig04) -->
    <section class="tab-panel" id="panel-oraculos" role="tabpanel" aria-labelledby="btn-oraculos">
      <div class="card">
        <div class="card-head">
          <h2>Figura 3 · Gate 2 v2.0: Supresión de Falsos Positivos y Frontera N10_v2</h2>
          <a class="dl-link" href="fig03_gate2_null_shields_fpr.svg" target="_blank" rel="noopener">Abrir fig03 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig03_gate2_null_shields_fpr.svg'])}</div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Figura 4 · Olas 1–2 (W1-A + W2-A): Potencia Positiva frente a Baselines Clásicos</h2>
          <a class="dl-link" href="fig04_gate2_power_and_classic_benchmarks.svg" target="_blank" rel="noopener">Abrir fig04 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig04_gate2_power_and_classic_benchmarks.svg'])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Oráculos Nulos y Fronteras de Potencia (n = 1,000 réplicas/celda)</h2>
        <table>
          <thead><tr><th>Pregunta / Oráculo</th><th>Baseline sin Escudo</th><th>Motor PoliTopus v2.0.4</th><th>Potencia Positiva Verificada</th></tr></thead>
          <tbody>
            <tr><td>Q2 · N7_WDI / P6 Kuramoto</td><td>FPR crudo = {float(pn['n7_wdi_macro_retrospective']['fpr_raw_unshielded']) * 100:.1f}%</td><td>FPR Triple Escudo = {float(pn['n7_wdi_macro_retrospective']['fpr_wdi_triple_shield']) * 100:.1f}%</td><td>K=0.35: {float(pow_s['q2_p6_k035_power']) * 100:.1f}% GSJS / {float(sens_s['b1_q2_k035_mean_se2']) * 100:.1f}% MEAN_SE2</td></tr>
            <tr><td>Q4 · N12_ENP / P7 cloglog</td><td>FPR sin ENP = {float(pn['n12_mechanical_enp_hazard']['fpr_crude_without_enp']) * 100:.1f}%</td><td>FPR Neto ENP+FE = {float(pn['n12_mechanical_enp_hazard']['fpr_net_enp_controlled']) * 100:.1f}%</td><td>&beta;=0.65: {float(pow_s['q4_p7_beta065_net_power']) * 100:.1f}%</td></tr>
            <tr><td>Q5 · N8 / P8 Driscoll-Kraay</td><td>OLS FPR = {float(pow_s['q5_n8_naive_ols_fpr']) * 100:.1f}%; Falsa herradura = {float(pow_s['q5_p8_mono_naive_false_horseshoe_rate']) * 100:.1f}%</td><td>DK Paso 1 FPR = {float(pn['n8_panel_monotone_coupled']['fpr_step1']) * 100:.1f}%; Falsa herradura = {float(pow_s['q5_p8_mono_dk_false_horseshoe_rate']) * 100:.1f}%</td><td>Simétrico = {float(pow_s['q5_p8_sym_correct_rate']) * 100:.1f}%; Monopolar = {float(pow_s['q5_p8_mono_correct_rate']) * 100:.1f}%</td></tr>
            <tr><td>Q6 · N11 / P5 / P5b Hopf</td><td>Scheffer 1D crudo máx FPR = {float(pow_s['q6_n11_scheffer_raw_max_fpr']) * 100:.1f}%</td><td>Q6 Compuesto máx FPR = {float(g2_cal['n11_secular_drift_certification']['max_fpr_q6_alert']) * 100:.1f}%</td><td>P5b Hopf G13 = {float(pow_s['q6_p5b_hopf_g13_v2_power']) * 100:.1f}% (&tau;_2D &gt; 0)</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB 3: SENSIBILIDAD (UNMODIFIED fig05) -->
    <section class="tab-panel" id="panel-sensibilidad" role="tabpanel" aria-labelledby="btn-sensibilidad">
      <div class="card">
        <div class="card-head">
          <h2>Figura 5 · Ola 2 (W2-A): Barrido &tau;_1/2 en S1_DEV &le; 1995 y Mapa Paramétrico N10_v2</h2>
          <a class="dl-link" href="fig05_s1dev_tau_and_n10_sensitivity.svg" target="_blank" rel="noopener">Abrir fig05 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig05_s1dev_tau_and_n10_sensitivity.svg'])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Sensibilidad W2-A (Bloques 1–4)</h2>
        <table>
          <thead><tr><th>Bloque W2-A</th><th>Dominio Evaluado</th><th>Resultado Empírico / Monte Carlo</th></tr></thead>
          <tbody>
            <tr><td>Bloque 1 (MEAN_SE2)</td><td>Q2 P6 + Q6 P5 (1,000 reps)</td><td>K=0.35: GSJS {float(sens_s['b1_q2_k035_gsjs']) * 100:.1f}% vs MEAN_SE2 {float(sens_s['b1_q2_k035_mean_se2']) * 100:.1f}%</td></tr>
            <tr><td>Bloque 2 (&tau;_1/2 S1_DEV)</td><td>GBR/USA &le; 1995</td><td>GBR Mood |log(T_ODE/T_GLS)| = {float(sens_s['b2_gbr_mood_tau3_abs_log_ratio']):.4f} (3a) vs {float(sens_s['b2_gbr_mood_tau8_abs_log_ratio']):.4f} (8a)</td></tr>
            <tr><td>Bloque 3 (Ventana Q6 W)</td><td>W &isin; {{6,8,10,12,16}}</td><td>0/9 falsas alertas en W=8 canónica</td></tr>
            <tr><td>Bloque 4 (Mapa N10_v2)</td><td>9 regímenes &times; 500 reps</td><td>Exceso medio G9&minus;G13 = {float(sens_s['b4_mean_excess_chir_fpr_g9_minus_g13']) * 100:+.2f} pp (máx {float(sens_s['b4_max_g9_chir_fpr']) * 100:.1f}%)</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB 4: PREPARACION 47P (UNMODIFIED fig06) -->
    <section class="tab-panel" id="panel-prep47" role="tabpanel" aria-labelledby="btn-prep47">
      <div class="card">
        <div class="card-head">
          <h2>Figura 6 · Ola 1 (W1-B): Cobertura Ex-Ante Nivel 1 de los 47 Países (v2.0a vs v2.0b_marpor)</h2>
          <a class="dl-link" href="fig06_ex_ante_47countries_readiness.svg" target="_blank" rel="noopener">Abrir fig06 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map['fig06_ex_ante_47countries_readiness.svg'])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Cobertura Nivel 1 Pre-Apertura (47 Países Vírgenes)</h2>
        <table>
          <thead><tr><th>Pregunta / Brazo</th><th>v2.0a_open</th><th>v2.0b Real Observado</th><th>Techo Nominal 41p</th></tr></thead>
          <tbody>
            <tr><td>Q1 · Reloj Primario F1</td><td>{int(q_cmp['Q1_GLOBAL_PRIMARY_F1_CLOCK']['v2_0a_open']['count_total_47'])}/47</td><td>{int(q_cmp['Q1_GLOBAL_PRIMARY_F1_CLOCK']['v2_0b_marpor_observed_real']['count_total_47'])}/47</td><td>{int(q_cmp['Q1_GLOBAL_PRIMARY_F1_CLOCK']['v2_0b_marpor_nominal_ceiling']['count_total_47'])}/47</td></tr>
            <tr><td>Q2 · Sincronía Kuramoto WDI</td><td>{int(q_cmp['Q2_GLOBAL_KURAMOTO_WDI_SYNC']['v2_0a_open']['count_total_47'])}/47</td><td>{int(q_cmp['Q2_GLOBAL_KURAMOTO_WDI_SYNC']['v2_0b_marpor']['count_total_47'])}/47</td><td>{int(q_cmp['Q2_GLOBAL_KURAMOTO_WDI_SYNC']['v2_0b_marpor']['count_total_47'])}/47</td></tr>
            <tr><td>Q6 · Sismógrafo Estricto Tipo A</td><td>{int(q_cmp['Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH']['v2_0a_open_qualifying_prefix_ge_11']['count_total_47'])}/47</td><td>{int(q_cmp['Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH']['v2_0b_marpor_observed_real']['count_total_47'])}/47</td><td>{int(q_cmp['Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH']['v2_0b_marpor_nominal_tipo_a_ceiling']['count_total_47'])}/47</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <div class="card">
      <h2>Trazabilidad Criptográfica SHA-256 de las Fuentes JSON Selladas</h2>
      <table>
        <thead><tr><th>Ruta Relativa del Artefacto</th><th>SHA-256 Verificado</th></tr></thead>
        <tbody>
{prov_rows}
        </tbody>
      </table>
    </div>
  </main>

  <footer>
    Generado por <code>scripts.figures.build_stage2_figures</code> (Python stdlib pura, 1 hilo, UTF-8 LF). Preserva <code>fig01–fig06</code> intactos bit a bit.
  </footer>

  <script>
    (function () {{
      var buttons = Array.prototype.slice.call(document.querySelectorAll(".tab-btn"));
      var panels = {{
        stage2v: document.getElementById("panel-stage2v"),
        stage2p: document.getElementById("panel-stage2p"),
        stage1: document.getElementById("panel-stage1"),
        oraculos: document.getElementById("panel-oraculos"),
        sensibilidad: document.getElementById("panel-sensibilidad"),
        prep47: document.getElementById("panel-prep47")
      }};
      function activate(target) {{
        buttons.forEach(function (btn) {{
          btn.setAttribute("aria-selected", btn.getAttribute("data-target") === target ? "true" : "false");
        }});
        Object.keys(panels).forEach(function (key) {{
          if (target === "all" || key === target) {{
            panels[key].classList.add("active");
          }} else {{
            panels[key].classList.remove("active");
          }}
        }});
      }}
      buttons.forEach(function (btn, idx) {{
        btn.addEventListener("click", function () {{
          activate(btn.getAttribute("data-target"));
        }});
        btn.addEventListener("keydown", function (ev) {{
          if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {{
            ev.preventDefault();
            var nextIdx = ev.key === "ArrowRight" ? (idx + 1) % buttons.length : (idx - 1 + buttons.length) % buttons.length;
            buttons[nextIdx].focus();
            activate(buttons[nextIdx].getAttribute("data-target"));
          }}
        }});
      }});
    }})();
  </script>
</body>
</html>
"""


def build_stage2_figures(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    repo_root: Path = REPO_ROOT,
    workers: int = 1,
    update_index: bool = True,
) -> dict[str, Any]:
    """Generate fig07-fig10 SVGs and update index.html deterministically in 1 thread."""
    if workers != 1:
        raise ValueError(f"Stage 2 figure builder requires single-threaded execution (--workers 1), got {workers}")

    payloads, input_hashes = load_stage2_inputs(repo_root=repo_root)

    svg_builders = [
        (
            "fig07_stage2_global_verdicts_and_f1_map.svg",
            lambda: build_fig07_stage2_verdicts_and_f1_map(
                payloads["s2_receipt"],
                payloads["s2_spells"],
                payloads["s2_fdr"],
                payloads["s2_verdicts"],
                payloads["s2_usa"],
            ),
        ),
        (
            "fig08_wsindy_hooke_laws_and_usa_mirror.svg",
            lambda: build_fig08_wsindy_hooke_and_usa_mirror(
                payloads["s2_spells"],
                payloads["s2_usa"],
                payloads["s2_3b"],
                payloads["s1_verdicts"],
                payloads["s1_fdr"],
            ),
        ),
        (
            "fig09_global_panels_q2_q4_q5_q6.svg",
            lambda: build_fig09_global_panels_q2_q4_q5_q6(payloads["s2_verdicts"]),
        ),
        (
            "fig10_chamber3b_breaks_tipoA_vs_tipoB_and_rotation.svg",
            lambda: build_fig10_chamber3b_breaks_rotation_shocks(payloads["s2_3b"]),
        ),
    ]

    svg_map: dict[str, str] = {}
    written_files: dict[str, dict[str, Any]] = {}

    for filename, fn in svg_builders:
        svg_text = fn()
        ET.fromstring(svg_text)
        out_path = output_dir / filename
        write_utf8_lf(out_path, svg_text)
        raw = out_path.read_bytes()
        svg_map[filename] = svg_text
        written_files[filename] = {
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }

    if update_index:
        pre_dir = repo_root / "reports" / "figures_v2_preview"
        for pre_name in PRE_STAGE2_SVG_FILENAMES:
            pre_path = pre_dir / pre_name
            if not pre_path.is_file():
                raise FileNotFoundError(f"Expected untouched pre-Stage 2 SVG missing: {pre_path}")
            svg_map[pre_name] = pre_path.read_text(encoding="utf-8")

        html_text = build_unified_index_html(svg_map, payloads, input_hashes)
        html_path = output_dir / "index.html"
        write_utf8_lf(html_path, html_text)
        html_raw = html_path.read_bytes()
        written_files["index.html"] = {
            "bytes": len(html_raw),
            "sha256": hashlib.sha256(html_raw).hexdigest(),
        }

    return {
        "output_dir": str(output_dir),
        "workers": 1,
        "inputs_count": len(STAGE2_INPUT_RELPATHS),
        "files": written_files,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for `.venv\\Scripts\\python.exe -m scripts.figures.build_stage2_figures`."""
    parser = argparse.ArgumentParser(
        description="Build zero-dependency Stage 2 Global SVG figures (fig07-fig10) and unified index.html."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Target directory for generated .svg and index.html files.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Worker count (strictly 1).",
    )
    args = parser.parse_args(argv)
    summary = build_stage2_figures(output_dir=args.output_dir, workers=args.workers)
    print(
        json.dumps(
            {
                "status": "OK",
                "files_written": {k: v["bytes"] for k, v in summary["files"].items()},
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
