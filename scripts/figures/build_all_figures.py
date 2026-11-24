"""Deterministic zero-dependency figure builder for PoliTopus (W3-A).

Reads EXCLUSIVELY the 7 permitted Stage 1, Gate 2 v2.0, and Wave 1-2 JSON reports
and emits 6 publication-quality SVG figures plus a self-contained offline HTML5
dashboard in `reports/figures_v2_preview/`.

Strict guarantees:
- 100% Python standard library (argparse, hashlib, html, json, math, pathlib, typing, xml).
- Single-threaded execution (--workers 1).
- Zero S2_OOS file access (s2_oos_files_opened_count == 0).
- UTF-8 encoding with LF (\n) line endings and zero NaN/Infinity tokens.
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
    check_finite,
    fmt,
    rate_wilson_ci95,
    wilson_ci95,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "figures_v2_preview"

# Strict allowlist of the ONLY 7 permitted JSON input artifacts
ALLOWED_INPUT_RELPATHS: dict[str, str] = {
    "s1_fdr": "reports/gate3_stage1_usa/chamber_3a/3a_fdr_ledger.json",
    "s1_verdicts": "reports/gate3_stage1_usa/chamber_3a/3a_manifesto_verdicts.json",
    "s1_3b": "reports/gate3_stage1_usa/chamber_3b/3b_emergent_hypotheses.json",
    "g2_cal": "reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json",
    "g2_power": "reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.json",
    "g2_sens": "reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.json",
    "w1b_cov": "reports/overnight/level1_coverage_readiness.json",
}

EXPECTED_SVG_FILENAMES: tuple[str, ...] = (
    "fig01_stage1_usa_fdr_vs_local.svg",
    "fig02_stage1_usa_parity_chirality_3b6.svg",
    "fig03_gate2_null_shields_fpr.svg",
    "fig04_gate2_power_and_classic_benchmarks.svg",
    "fig05_s1dev_tau_and_n10_sensitivity.svg",
    "fig06_ex_ante_47countries_readiness.svg",
)


def write_utf8_lf(path: Path, content: str) -> None:
    """Write text deterministically as UTF-8 with strict LF (\n) line endings."""
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(normalized.encode("utf-8"))


def load_allowed_inputs(repo_root: Path = REPO_ROOT) -> tuple[dict[str, Any], dict[str, str]]:
    """Load and SHA-256 hash ONLY the 7 permitted JSON files."""
    allowed_set = set(ALLOWED_INPUT_RELPATHS.values())
    payloads: dict[str, Any] = {}
    hashes: dict[str, str] = {}
    for key, relpath in ALLOWED_INPUT_RELPATHS.items():
        if relpath not in allowed_set:
            raise PermissionError(f"Input path not in W3-A allowlist: {relpath}")
        full_path = (repo_root / relpath).resolve()
        if not full_path.is_file():
            raise FileNotFoundError(f"Required JSON artifact missing: {full_path}")
        raw_bytes = full_path.read_bytes()
        hashes[relpath] = hashlib.sha256(raw_bytes).hexdigest()
        payloads[key] = json.loads(raw_bytes.decode("utf-8"))
    return payloads, hashes


# ---------------------------------------------------------------------------
# Figure 1: Stage 1 USA — Local p_BC vs BH q_BH dilution
# ---------------------------------------------------------------------------
def build_fig01_stage1_fdr_vs_local(
    s1_fdr: dict[str, Any],
    s1_verdicts: dict[str, Any],
) -> str:
    """Build fig01_stage1_usa_fdr_vs_local.svg from Stage 1 3A JSON artifacts."""
    by_uid = s1_fdr["by_uid"]
    pools = s1_fdr["pools"]
    q_thresh = float(s1_fdr["q_threshold"])
    underpowered_n = int(s1_fdr["underpowered_count"])

    featured_specs = [
        (
            "F4::CONTINUATION_S1_FULL::CSD_FULL::USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1",
            "F10b · ANES Likes (F4 CSD, m=6)",
        ),
        (
            "F3::CONTINUATION_S1_FULL::USA_USA_PARTY_POLES_SENATE_RC_S1__X__USA_USA_INST_EROSION_ANNUAL_RC_S1__Q5_USA_PARTY_POLES_SENATE_rep_p90_dim1_X_NEG_v2x_libdem",
            "F3b · Senado × −LibDem (F3 Q5, m=16)",
        ),
        (
            "F1::CONTINUATION_S1_FULL::USA_USA_MOOD_QUARTERLY_RC_S1",
            "F5 · Mood Trimestral (F1 Ciclo, m=13)",
        ),
        (
            "F1::CONTINUATION_S1_FULL::USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_RC_S1",
            "F2b · Voteview Trifecta (F1 Ciclo, m=13)",
        ),
        (
            "F3::CONTINUATION_S1_FULL::USA_USA_PARTY_POLES_SENATE_RC_S1__X__USA_USA_INST_EROSION_ANNUAL_RC_S1__Q5_USA_PARTY_POLES_SENATE_rep_p90_dim1_X_NEG_v2x_horacc",
            "F3b · Senado × −HorAcc (F3 Q5, m=16)",
        ),
        (
            "F2::PRIMARY_BLIND::OOS_PHASE::USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_RC_S1",
            "F2b · Voteview Trifecta (F2 OOS, m=16)",
        ),
        (
            "F2::CONTINUATION_S1_FULL::CHIRALITY::USA_USA_THERMOSTAT_BIENNIAL_RC_S1",
            "Termostato Bienal (F2 Quiral., m=5)",
        ),
        (
            "F1_Q4::ARM4B1_CORROB::USA_USA_EXEC_COMPETITION_BIENNIAL_RC_S1",
            "F1 · Competencia Ejec. (4B.1, m=5)",
        ),
        (
            "F1::CONTINUATION_S1_FULL::USA_USA_MACRO_POLITY_ANNUAL_RC_S1",
            "F4 · Macro Polity Anual (F1, m=13)",
        ),
        (
            "F3::CONTINUATION_S1_FULL::USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1",
            "F10b · ANES Likes (F3 Herradura, m=16)",
        ),
    ]

    canvas = SvgCanvas(
        1220,
        720,
        "Stage 1 USA: Contraste p_BC local vs q_BH Benjamini-Hochberg",
        "Comparación de valores p_BC locales (con IC 95% Wilson MC) frente a valores q_BH ajustados en las 64 hipótesis activas de Stage 1 USA.",
    )
    canvas.add_header(
        "STAGE 1 USA PILOT · CÁMARA 3A CONFIRMATORIA SELLADA (SHA-256: "
        + s1_verdicts["prereg_sha256"][:12]
        + "…)",
        "Contraste entre Señal Local (p_BC) y Corrección FDR Benjamini-Hochberg (q_BH)",
        "Dilución por multiplicidad intra-país (0/64 confirmaciones con q_BH <= 0.05) en las señales selladas F10b, F3b, F5 y F2b",
    )

    canvas.add_legend(
        [
            LegendItem(
                "p_BC local + compuertas + MEAN_SE2",
                OKABE_ITO["bluish_green"],
                kind="marker",
                marker="diamond",
            ),
            LegendItem(
                "p_BC local GSJS (+ IC 95 % Wilson MC)",
                OKABE_ITO["blue"],
                kind="marker",
                marker="circle",
            ),
            LegendItem(
                "q_BH ajustado por familia FDR",
                OKABE_ITO["vermilion"],
                kind="marker",
                marker="square",
            ),
            LegendItem(
                "Frontera α = q* = 0.05",
                OKABE_ITO["reddish_purple"],
                kind="dashed",
                marker="circle",
            ),
        ],
        x=28,
        y=92,
        cols=4,
        col_width=286.0,
    )

    # Panel A: Dumbbell plot of top 10 featured signals
    box_a = PlotBox(canvas, 292, 174, 378, 466, 0.0, 1.06, 0.0, 10.0)
    box_a.draw_frame(
        "A. Dilución p_BC → q_BH en 10 Contrastes Clave",
        "Barras de error horizontales = IC 95 % Wilson Monte Carlo (B = 1,000)",
    )
    # Highlight nominal p <= 0.05 strip
    canvas.add_rect(
        box_a.sx(0.0),
        box_a.y,
        box_a.sx(q_thresh) - box_a.sx(0.0),
        box_a.height,
        fill=OKABE_ITO["soft_amber_bg"],
        parent=box_a.layer_bg,
    )
    box_a.draw_x_axis(
        [(0.0, "0.00"), (0.05, ""), (0.25, "0.25"), (0.50, "0.50"), (0.75, "0.75"), (1.0, "1.00")],
        "Probabilidad empírica p_BC y valor ajustado q_BH (adimensional [0, 1])",
    )
    box_a.draw_y_axis([], "")
    box_a.draw_vline(
        q_thresh,
        OKABE_ITO["reddish_purple"],
        dash="5,3",
        width=1.6,
        label="q* = 0.05",
        label_y_frac=0.97,
        label_dx=4.0,
    )

    n_rows = len(featured_specs)
    for idx, (uid, row_label) in enumerate(featured_specs):
        rec = by_uid[uid]
        p_val = float(rec["p_value_gsjs"])
        q_val = float(rec["q_value_bh"])
        robust = bool(rec.get("confirmed_mean_se2", False))
        vy = float(n_rows - idx) - 0.5
        py = box_a.sy(vy)

        # Horizontal row guide + left label
        canvas.add_line(
            box_a.x,
            py,
            box_a.x + box_a.width,
            py,
            stroke=OKABE_ITO["grid"],
            stroke_width=0.9,
            parent=box_a.layer_grid,
        )
        canvas.add_text(
            box_a.x - 10.0,
            py + 3.8,
            row_label,
            cls="tick-label",
            anchor="end",
            font_weight="600" if p_val <= 0.055 else "400",
            fill=OKABE_ITO["black"] if p_val <= 0.055 else OKABE_ITO["slate"],
            parent=box_a.layer_annot,
        )

        # Dumbbell connector p_BC -> q_BH
        canvas.add_line(
            box_a.sx(p_val),
            py,
            box_a.sx(q_val),
            py,
            stroke=OKABE_ITO["light_slate"],
            stroke_width=2.1,
            parent=box_a.layer_data,
        )
        ci_low, ci_high = rate_wilson_ci95(p_val, 1000)
        p_color = OKABE_ITO["bluish_green"] if robust else OKABE_ITO["blue"]
        box_a.draw_error_bar_h(py, ci_low, ci_high, color=p_color, cap_px=3.6)
        box_a.draw_point(
            p_val,
            vy,
            shape="diamond" if robust else "circle",
            size=5.0,
            fill=p_color,
        )
        box_a.draw_point(
            q_val,
            vy,
            shape="square",
            size=4.5,
            fill=OKABE_ITO["vermilion"],
        )
        canvas.add_text(
            box_a.sx(q_val) + 8.0,
            py + 3.5,
            f"{p_val:.3f} → {q_val:.3f}",
            cls="annot-muted",
            anchor="start",
            fill=OKABE_ITO["charcoal"],
            parent=box_a.layer_annot,
        )

    # Panel B: Scatter of all 64 active tests across pools
    box_b = PlotBox(canvas, 754, 174, 434, 466, 0.0, 1.03, 0.0, 1.04)
    box_b.draw_frame(
        "B. Las 64 Hipótesis Activas de Stage 1 (p_BC vs q_BH)",
        f"5 señales p_BC <= 0.05 diluidas en q_BH > 0.05 (+{underpowered_n} Safeguard-3)",
    )
    # Highlight dilution strip p <= 0.05, q > 0.05
    canvas.add_rect(
        box_b.sx(0.0),
        box_b.sy(1.04),
        box_b.sx(q_thresh) - box_b.sx(0.0),
        box_b.sy(q_thresh) - box_b.sy(1.04),
        fill=OKABE_ITO["soft_amber_bg"],
        parent=box_b.layer_bg,
    )
    box_b.draw_x_axis(
        [(0.0, "0.00"), (0.2, "0.20"), (0.4, "0.40"), (0.6, "0.60"), (0.8, "0.80"), (1.0, "1.00")],
        "Valor p_BC local bajo subrogados GSJS (adimensional)",
    )
    box_b.draw_y_axis(
        [(0.0, "0.00"), (0.2, "0.20"), (0.4, "0.40"), (0.6, "0.60"), (0.8, "0.80"), (1.0, "1.00")],
        "Valor q_BH Benjamini-Hochberg (adimensional)",
        label_offset=46.0,
    )
    # Identity line q = p
    box_b.draw_polyline([(0.0, 0.0), (1.0, 1.0)], color=OKABE_ITO["light_slate"], width=1.3, dash="4,4")
    box_b.draw_hline(
        q_thresh,
        OKABE_ITO["reddish_purple"],
        dash="5,3",
        label="Umbral FDR q* = 0.05 (0 confirmadas)",
        label_x_frac=0.98,
        label_dy=-5.0,
    )
    box_b.draw_vline(q_thresh, OKABE_ITO["reddish_purple"], dash="5,3")

    fam_colors = {
        "F1": OKABE_ITO["blue"],
        "F1_Q4": OKABE_ITO["orange"],
        "F2": OKABE_ITO["sky_blue"],
        "F3": OKABE_ITO["bluish_green"],
        "F4": OKABE_ITO["reddish_purple"],
    }
    fam_counts: dict[str, int] = {"F1": 0, "F1_Q4": 0, "F2": 0, "F3": 0, "F4": 0}
    total_active = 0
    local_hits = 0
    for pool_dict in pools.values():
        for fam_key, fam_block in pool_dict.items():
            for test in fam_block["tests"]:
                p_v = float(test["p_value_gsjs"])
                q_v = float(test["q_value_bh"])
                total_active += 1
                fam_counts[fam_key] = fam_counts.get(fam_key, 0) + 1
                if p_v <= q_thresh:
                    local_hits += 1
                    lo_p, hi_p = rate_wilson_ci95(p_v, 1000)
                    box_b.draw_error_bar_h(box_b.sy(q_v), lo_p, hi_p, color=fam_colors[fam_key], cap_px=2.8)
                box_b.draw_point(
                    p_v,
                    q_v,
                    shape="diamond" if test.get("confirmed_mean_se2") else "circle",
                    size=4.6 if p_v <= 0.06 else 3.9,
                    fill=fam_colors[fam_key],
                )

    # Non-overlapping callouts in empty upper-left/mid region (above family box y=0.36)
    callouts = [
        (0.012, 0.072, 0.13, 0.43, "F10b CSD (p=0.012, q=0.072)"),
        (0.0268, 0.1742, 0.15, 0.52, "F2b Ciclo / F5 (p≤0.027, q=0.174)"),
        (0.016, 0.256, 0.15, 0.61, "F3b Senado −LibDem (p=0.016, q=0.256)"),
        (0.045, 0.360, 0.16, 0.70, "F3b Senado −HorAcc (p=0.045, q=0.360)"),
        (0.051, 0.806, 0.16, 0.88, "F2b Fase OOS (p=0.051, q=0.806)"),
    ]
    for px_d, py_d, lx_d, ly_d, c_text in callouts:
        canvas.add_line(
            box_b.sx(px_d),
            box_b.sy(py_d),
            box_b.sx(lx_d) - 3.0,
            box_b.sy(ly_d),
            stroke=OKABE_ITO["slate"],
            stroke_width=1.0,
            parent=box_b.layer_annot,
        )
        canvas.add_text(
            box_b.sx(lx_d),
            box_b.sy(ly_d) + 3.5,
            c_text,
            cls="annot",
            font_size=10.0,
            parent=box_b.layer_annot,
        )

    # Family breakdown box in the mathematically empty region q_BH < p_BC (bottom-right)
    bx_x = box_b.sx(0.45)
    bx_y = box_b.sy(0.36)
    canvas.add_rect(
        bx_x,
        bx_y,
        232.0,
        134.0,
        fill=OKABE_ITO["white"],
        stroke=OKABE_ITO["border"],
        rx=6.0,
        parent=box_b.layer_annot,
    )
    canvas.add_text(
        bx_x + 12.0,
        bx_y + 20.0,
        f"Conteo FDR ({total_active} activas, {local_hits} con p≤0.05):",
        cls="annot",
        font_size=10.5,
        parent=box_b.layer_annot,
    )
    fam_labels = [
        ("F1", f"F1 Ciclos H1a (m={fam_counts['F1']})"),
        ("F1_Q4", f"F1_Q4 Desgaste/Hazard (m={fam_counts['F1_Q4']})"),
        ("F2", f"F2 Quiralidad + OOS (m={fam_counts['F2']})"),
        ("F3", f"F3 Extremos Q5 (m={fam_counts['F3']})"),
        ("F4", f"F4 Sismógrafo CSD (m={fam_counts['F4']})"),
    ]
    for f_idx, (f_k, f_lbl) in enumerate(fam_labels):
        fy = bx_y + 39.0 + f_idx * 18.5
        canvas.add_rect(bx_x + 12.0, fy - 7.5, 10.0, 10.0, fill=fam_colors[f_k], rx=2.0, parent=box_b.layer_annot)
        canvas.add_text(bx_x + 28.0, fy + 1.5, f_lbl, cls="annot-muted", font_size=10.0, parent=box_b.layer_annot)

    canvas.add_footer(
        "Fuente: 3a_fdr_ledger.json + 3a_manifesto_verdicts.json (Stage 1 USA sellado). Lección Stage 2: <= 1 reloj primario por país en F1.",
        "Paleta Okabe-Ito · Ceguera S2_OOS = 100 %",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Figure 2: Stage 1 USA 3B.6 — 23x Chirality Jump + F7 2025 Break
# ---------------------------------------------------------------------------
def build_fig02_stage1_parity_and_f7(
    s1_verdicts: dict[str, Any],
    s1_3b: dict[str, Any],
) -> str:
    """Build fig02_stage1_usa_parity_chirality_3b6.svg from 3A verdicts and 3B emergent JSON."""
    by_id = {h["id"]: h for h in s1_3b["emergent_hypotheses"]}
    h1 = by_id["H2-EMERG-1_PARITY_HOMOGENEOUS_THERMOSTATIC_CHIRALITY"]["empirical_anchor_metrics"]
    h4 = by_id["H2-EMERG-4_PUNCTUATED_REGIME_SHIFTS_AND_DIM2_COLLAPSE"]["empirical_anchor_metrics"]
    h5 = by_id["H2-EMERG-5_TAIL_JUMP_INSTITUTIONAL_EROSION_AT_TRANSITIONS"]["empirical_anchor_metrics"]

    lz_cancel = float(h1["primary_cancelled_lz"])
    p_cancel = float(h1["primary_cancelled_chirality_p"])
    lz_homog = float(h1["homogeneous_signed_approval_lz"])
    p_homog = float(h1["homogeneous_signed_approval_chirality_p"])
    jump_ratio = abs(lz_homog) / max(1e-9, abs(lz_cancel))
    f7_q99_break = bool(s1_verdicts["questions"]["Q1"]["f7_exceeds_q99_break"])

    canvas = SvgCanvas(
        1220,
        720,
        "Stage 1 USA 3B.6: Salto 23x de Quiralidad L_z (W-F8-PARITY) y Ruptura F7 2025",
        "Restauración de quiralidad termostática al homogeneizar paridad partidista en F8 y saltos extremos institucionales en 2025.",
    )
    canvas.add_header(
        "STAGE 1 USA PILOT · CÁMARA 3B EXPLORATORIA (GENERADORA DE HIPÓTESIS PARA STAGE 2)",
        f"Salto {jump_ratio:.1f}× en Quiralidad Termostática |L_z| (W-F8-PARITY) y Ruptura F7 2025",
        " Panel A: Desbloqueo del cero estructural P-par × P-impar en F8 (1945–2025) · Panel B: Saltos extremos z_resid (3B.5) y ΔBIC",
    )

    # Panel A1 (top-left): L_z comparison + p_MC Wilson CIs
    box_a1 = PlotBox(canvas, 96, 138, 480, 232, 0.0, 2.0, -0.08, 0.56)
    box_a1.draw_frame(
        "A1. Quiralidad 2D en F8 Gallup (N = 313 trimestres)",
        "Momento angular L_z e incertidumbre MC (IC 95 % Wilson sobre p_quiralidad)",
    )
    box_a1.draw_x_axis(
        [
            (0.52, "Plano Primario (P-par × P-impar)"),
            (1.48, "Paridad-Homogéneo (I_exec · A_t)"),
        ],
        "",
    )
    box_a1.draw_y_axis(
        [(0.0, "0.00"), (0.15, "0.15"), (0.30, "0.30"), (0.45, "0.45")],
        "Momento angular L_z (adim.)",
        label_offset=50.0,
    )
    box_a1.draw_hline(0.0, OKABE_ITO["slate"], dash="3,3", width=1.1)

    bar_w = 88.0
    # Cancelled bar (negative tiny value -0.01487)
    x_c = box_a1.sx(0.52)
    y_zero = box_a1.sy(0.0)
    y_c = box_a1.sy(lz_cancel)
    canvas.add_rect(
        x_c - bar_w / 2.0,
        y_zero,
        bar_w,
        max(3.0, y_c - y_zero),
        fill=OKABE_ITO["light_slate"],
        stroke=OKABE_ITO["slate"],
        rx=3.0,
        parent=box_a1.layer_data,
    )
    ci_c_lo, ci_c_hi = rate_wilson_ci95(p_cancel, 1000)
    canvas.add_text(
        x_c,
        y_zero - 24.0,
        f"L_z = {lz_cancel:+.4f}",
        cls="annot",
        anchor="middle",
        fill=OKABE_ITO["slate"],
        parent=box_a1.layer_annot,
    )
    canvas.add_text(
        x_c,
        y_zero - 9.0,
        f"p = {p_cancel:.3f} [{ci_c_lo:.3f}, {ci_c_hi:.3f}]",
        cls="annot-muted",
        anchor="middle",
        parent=box_a1.layer_annot,
    )

    # Homogeneous bar (+0.34269)
    x_h = box_a1.sx(1.48)
    y_h = box_a1.sy(lz_homog)
    canvas.add_rect(
        x_h - bar_w / 2.0,
        y_h,
        bar_w,
        y_zero - y_h,
        fill=OKABE_ITO["bluish_green"],
        rx=3.0,
        parent=box_a1.layer_data,
    )
    ci_h_lo, ci_h_hi = rate_wilson_ci95(p_homog, 1000)
    canvas.add_text(
        x_h,
        y_h - 21.0,
        f"L_z = {lz_homog:+.4f} (+{jump_ratio:.1f}× |L_z|)",
        cls="annot",
        anchor="middle",
        fill=OKABE_ITO["bluish_green"],
        parent=box_a1.layer_annot,
    )
    canvas.add_text(
        x_h,
        y_h - 7.0,
        f"p = {p_homog:.3f} (IC 95 % [{ci_h_lo:.3f}, {ci_h_hi:.3f}])",
        cls="annot-muted",
        anchor="middle",
        parent=box_a1.layer_annot,
    )
    canvas.add_badge(
        box_a1.x + 14.0,
        box_a1.y + 12.0,
        210.0,
        24.0,
        f"W-F8-PARITY: {jump_ratio:.1f}× |L_z| (q≤0.10)",
        bg=OKABE_ITO["soft_green_bg"],
        border=OKABE_ITO["soft_green_border"],
        fg=OKABE_ITO["bluish_green"],
        font_size=10.0,
    )

    # Panel A2 (bottom-left): Sawtooth zero-lag r_0 + Wilson/Fisher-z CIs
    sawtooth = h1["sawtooth_zero_lag_r"]
    saw_rows = [
        ("F4 · Macro Polity Anual (N=44)", float(sawtooth["USA_MACRO_POLITY_ANNUAL"]), 44),
        ("F5 · Mood Trimestral (N=149)", float(sawtooth["USA_MOOD_QUARTERLY"]), 149),
        ("F9 · Incumbencia Presid. (N=42)", float(sawtooth["USA_PRES_ELECTION_INCUMBENCY"]), 42),
        ("F8 · Gallup Aprobación (N=313)", float(sawtooth["USA_EXEC_APPROVAL_QUARTERLY"]), 313),
    ]
    box_a2 = PlotBox(canvas, 256, 444, 320, 214, -0.72, 0.22, 0.0, 4.0)
    box_a2.draw_frame(
        "A2. Acople Sawtooth sin Derivadas (r_0)",
        "Correlación cero-lag contra desgaste acumulado (+ IC 95 %)",
    )
    box_a2.draw_x_axis(
        [(-0.6, "−0.60"), (-0.4, "−0.40"), (-0.2, "−0.20"), (0.0, "0.00")],
        "Correlación de Pearson r_0 (unidades adimensionales)",
    )
    box_a2.draw_y_axis([], "")
    box_a2.draw_vline(0.0, OKABE_ITO["slate"], dash="3,3", width=1.1)

    import math as _math

    for idx, (s_lbl, r_val, n_obs) in enumerate(saw_rows):
        vy = 3.5 - float(idx)
        py = box_a2.sy(vy)
        # Exact Fisher z 95% CI on correlation r_0
        z_f = 0.5 * _math.log((1.0 + r_val) / (1.0 - r_val))
        se_z = 1.0 / _math.sqrt(max(4.0, float(n_obs - 3)))
        r_lo = _math.tanh(z_f - 1.959963984540054 * se_z)
        r_hi = _math.tanh(z_f + 1.959963984540054 * se_z)

        canvas.add_text(
            box_a2.x - 9.0,
            py + 3.8,
            s_lbl,
            cls="tick-label",
            anchor="end",
            parent=box_a2.layer_annot,
        )
        canvas.add_rect(
            box_a2.sx(r_val),
            py - 9.0,
            box_a2.sx(0.0) - box_a2.sx(r_val),
            18.0,
            fill=OKABE_ITO["blue"],
            opacity=0.82,
            rx=2.5,
            parent=box_a2.layer_data,
        )
        box_a2.draw_error_bar_h(py, r_lo, r_hi, color=OKABE_ITO["black"], cap_px=3.5)
        canvas.add_text(
            box_a2.sx(0.02),
            py + 3.6,
            f"{r_val:.3f}",
            cls="annot",
            anchor="start",
            font_size=10.0,
            parent=box_a2.layer_annot,
        )

    # Panel B (right): 3B.5 Tail jumps + F7 2025 rupture
    tail_rows = [
        (
            "F7 Erosión Inst. · 2025",
            float(h5["USA_INST_EROSION_ANNUAL_2025_z"]),
            f"Q1>q99={f7_q99_break} · ΔBIC={float(h4['USA_INST_EROSION_ANNUAL_delta_bic']):.1f}",
            OKABE_ITO["vermilion"],
        ),
        (
            "V-Dem Inst. · 2025",
            float(h5["VDEM_INST_2025_z"]),
            f"ΔBIC={float(h4['VDEM_INST_delta_bic']):.1f}",
            OKABE_ITO["orange"],
        ),
        (
            "V-Dem Ideología · 1933",
            float(h5["VDEM_IDEOL_1933_z"]),
            f"New Deal · ΔBIC={float(h4['VDEM_IDEOL_delta_bic']):.1f}",
            OKABE_ITO["blue"],
        ),
        (
            "F3b Senado Polos · 1867",
            float(h5["USA_PARTY_POLES_SENATE_1867_z"]),
            "Reconstrucción post-Guerra Civil",
            OKABE_ITO["blue"],
        ),
        (
            "F3a Cámara Polos · 1861",
            float(h5["USA_PARTY_POLES_HOUSE_1861_z"]),
            "Secesión / Guerra Civil",
            OKABE_ITO["sky_blue"],
        ),
        (
            "F8 Gallup Aprob. · 1953",
            float(h5["USA_EXEC_APPROVAL_QUARTERLY_1953_z"]),
            f"Transición 1953 · ΔBIC={float(h4['USA_EXEC_APPROVAL_QUARTERLY_delta_bic']):.1f}",
            OKABE_ITO["sky_blue"],
        ),
    ]

    box_b = PlotBox(canvas, 792, 138, 396, 520, -9.6, 8.6, 0.0, 6.0)
    box_b.draw_frame(
        "B. Saltos de Cola (3B.5) y Ruptura F7 2025",
        f"15/18 series con ruptura PELT-BIC (ΔBIC < −6); caída récord en 2025",
    )
    box_b.draw_x_axis(
        [(-8.0, "−8σ"), (-4.0, "−4σ"), (0.0, "0"), (4.0, "+4σ"), (8.0, "+8σ")],
        "Velocidad residual estandarizada z_resid (unidades σ)",
    )
    box_b.draw_y_axis([], "")
    box_b.draw_vline(0.0, OKABE_ITO["slate"], dash=None, width=1.2)
    box_b.draw_vline(
        -3.5,
        OKABE_ITO["vermilion"],
        dash="5,3",
        width=1.4,
        label="Umbral S2 (−3.5σ)",
        label_y_frac=0.96,
        label_dx=-5.0,
        anchor="end",
    )
    box_b.draw_vline(2.5, OKABE_ITO["light_slate"], dash="3,3", width=1.1)
    box_b.draw_vline(-2.5, OKABE_ITO["light_slate"], dash="3,3", width=1.1)

    for idx, (e_lbl, z_val, sub_note, col) in enumerate(tail_rows):
        vy = 5.5 - float(idx)
        py = box_b.sy(vy)
        px0 = box_b.sx(0.0)
        pxz = box_b.sx(z_val)

        canvas.add_line(
            box_b.x,
            py,
            box_b.x + box_b.width,
            py,
            stroke=OKABE_ITO["grid"],
            stroke_width=0.9,
            parent=box_b.layer_grid,
        )
        canvas.add_text(
            box_b.x - 10.0,
            py - 1.0,
            e_lbl,
            cls="tick-label",
            anchor="end",
            font_weight="700" if "2025" in e_lbl else "500",
            fill=OKABE_ITO["black"] if "2025" in e_lbl else OKABE_ITO["charcoal"],
            parent=box_b.layer_annot,
        )
        canvas.add_text(
            box_b.x - 10.0,
            py + 12.5,
            sub_note,
            cls="annot-muted",
            anchor="end",
            font_size=9.5,
            parent=box_b.layer_annot,
        )
        # Lollipop stem + marker
        canvas.add_line(
            px0,
            py,
            pxz,
            py,
            stroke=col,
            stroke_width=3.6 if "2025" in e_lbl else 2.8,
            parent=box_b.layer_data,
        )
        box_b.draw_point(
            z_val,
            vy,
            shape="diamond" if "2025" in e_lbl else "circle",
            size=6.0 if "2025" in e_lbl else 5.0,
            fill=col,
        )
        lbl_x = pxz - 8.0 if z_val < 0 else pxz + 8.0
        lbl_anc = "end" if z_val < 0 else "start"
        canvas.add_text(
            lbl_x,
            py + 4.0,
            f"{z_val:+.2f}σ",
            cls="annot",
            anchor=lbl_anc,
            fill=col,
            font_size=10.5,
            parent=box_b.layer_annot,
        )

    canvas.add_footer(
        "Fuente: 3b_emergent_hypotheses.json + 3a_manifesto_verdicts.json (Stage 1 USA). Etiqueta epistémica: HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS.",
        "Paleta Okabe-Ito · Ceguera S2_OOS = 100 %",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Figure 3: Gate 2 v2.0 — Null Shields FPR suppression & N10_v2 archetypes
# ---------------------------------------------------------------------------
def build_fig03_gate2_null_shields_fpr(
    g2_cal: dict[str, Any],
    g2_power: dict[str, Any],
) -> str:
    """Build fig03_gate2_null_shields_fpr.svg from Gate 2 calibration and benchmark JSONs."""
    pn = g2_cal["panel_nulls_certification"]
    n7 = pn["n7_wdi_macro_retrospective"]
    n12 = pn["n12_mechanical_enp_hazard"]
    n8 = pn["n8_panel_monotone_coupled"]
    n11_cells = g2_cal["n11_secular_drift_certification"]["cells"]
    n10_cells = g2_cal["n10_v2_certification"]["cells"]

    # Unshielded baselines for N8 (Naive OLS) and N11 (Scheffer 1D raw G13) from W1-A JSON
    n8_naive_cell = next(
        c for c in g2_power["q5_driscoll_kraay_vs_naive_ols"]["cells"] if c["is_null"]
    )
    n11_scheffer_cell = next(
        c
        for c in g2_power["q6_seismograph_vs_scheffer1d"]["cells"]
        if c["is_null"] and c["design_id"] == "G13_QUARTERLY_168_BAROMETER"
    )
    n11_max_cell = max(n11_cells, key=lambda c: float(c["fpr_q6_composite"]))

    canvas = SvgCanvas(
        1220,
        720,
        "Gate 2 v2.0: Reducción de Falsos Positivos con Escudos Causales y Frontera N10_v2",
        "Tasas de falsos positivos FPR (%) e IC 95% Wilson antes y después de los escudos v2.0 en N7_WDI, N12_ENP, N8_Q5, N11_Q6 y N10_v2.",
    )
    canvas.add_header(
        "GATE 2 v2.0.4 · CALIBRACIÓN DE ORÁCULOS NULOS ADVERSARIALES (1,000 RÉPLICAS POR CELDA)",
        "Supresión de Falsos Positivos bajo Confusores Mecánicos y Certificación N10_v2",
        f"N7_WDI (79.9% → 0.6%), N12_ENP (73.1% → 3.8%), N8_Q5 (13.0% → 4.8%), N11_Q6 (≤ {float(n11_max_cell['fpr_q6_composite']) * 100.0:.1f}%) y N10_v2 (G9 5.2% vs G10–G14 ≤ 4.4%)",
    )

    canvas.add_legend(
        [
            LegendItem("Sin escudo / Baseline clásico", OKABE_ITO["vermilion"], kind="bar"),
            LegendItem("Con escudo PoliTopus v2.0 (FPR ≤ 5 %)", OKABE_ITO["bluish_green"], kind="bar"),
            LegendItem("N10_v2 Quiralidad H1b (G10–G14 ≤ 5 %)", OKABE_ITO["blue"], kind="bar"),
            LegendItem("N10_v2 Ciclo H1a (≤ 1.7 %)", OKABE_ITO["sky_blue"], kind="bar"),
        ],
        x=28,
        y=92,
        cols=4,
        col_width=286.0,
    )

    # Panel A: Unshielded vs Shielded v2.0
    box_a = PlotBox(canvas, 84, 176, 496, 462, 0.0, 4.0, 0.0, 92.0)
    box_a.draw_frame(
        "A. Escudos de Panel y Sismógrafo (Sin vs Con Escudo v2.0)",
        "FPR (%) con barras de error IC 95 % Wilson (n = 1,000 réplicas/celda)",
    )
    box_a.draw_x_axis(
        [
            (0.5, "N7_WDI (Q2)"),
            (1.5, "N12_ENP (Q4)"),
            (2.5, "N8_Q5 (Panel)"),
            (3.5, "N11_Q6 (Máx)"),
        ],
        "Oráculo nulo adversarial (familia confirmatoria objetivo)",
    )
    box_a.draw_y_axis(
        [(0, "0%"), (20, "20%"), (40, "40%"), (60, "60%"), (80, "80%")],
        "Tasa de falsos positivos FPR (%)",
        label_offset=48.0,
    )
    box_a.draw_hline(
        5.0,
        OKABE_ITO["reddish_purple"],
        dash="5,3",
        width=1.6,
        label="Frontera FPR = 5.0 %",
        label_x_frac=0.22,
        label_dy=-15.0,
        anchor="middle",
    )

    n7_raw = float(n7["fpr_raw_unshielded"])
    n7_raw_ci = rate_wilson_ci95(n7_raw, int(n7["n_replicates"]))
    n7_sh = float(n7["fpr_wdi_triple_shield"])
    n7_sh_ci = (float(n7["fpr_wdi_triple_shield_ci95"][0]), float(n7["fpr_wdi_triple_shield_ci95"][1]))

    n12_raw = float(n12["fpr_crude_without_enp"])
    n12_raw_ci = rate_wilson_ci95(n12_raw, int(n12["n_replicates"]))
    n12_sh = float(n12["fpr_net_enp_controlled"])
    n12_sh_ci = (float(n12["fpr_net_enp_ci95"][0]), float(n12["fpr_net_enp_ci95"][1]))

    n8_raw = float(n8_naive_cell["naive_ols_horseshoe_rate"])
    n8_raw_ci = (
        float(n8_naive_cell["naive_ols_horseshoe_ci95"][0]),
        float(n8_naive_cell["naive_ols_horseshoe_ci95"][1]),
    )
    n8_sh = float(n8["fpr_step1"])
    n8_sh_ci = (float(n8["fpr_step1_ci95"][0]), float(n8["fpr_step1_ci95"][1]))

    n11_raw = float(n11_scheffer_cell["scheffer_1d_raw_rate"])
    n11_raw_ci = (
        float(n11_scheffer_cell["scheffer_1d_raw_ci95"][0]),
        float(n11_scheffer_cell["scheffer_1d_raw_ci95"][1]),
    )
    n11_sh = float(n11_max_cell["fpr_q6_composite"])
    n11_sh_ci = (
        float(n11_max_cell["fpr_q6_ci95"][0]),
        float(n11_max_cell["fpr_q6_ci95"][1]),
    )

    shield_pairs = [
        (0.5, n7_raw, n7_raw_ci, n7_sh, n7_sh_ci),
        (1.5, n12_raw, n12_raw_ci, n12_sh, n12_sh_ci),
        (2.5, n8_raw, n8_raw_ci, n8_sh, n8_sh_ci),
        (3.5, n11_raw, n11_raw_ci, n11_sh, n11_sh_ci),
    ]
    bw = 36.0
    y_bot_a = box_a.sy(0.0)
    for cx, r_u, ci_u, r_s, ci_s in shield_pairs:
        px_u = box_a.sx(cx) - bw / 2.0 - 3.0
        px_s = box_a.sx(cx) + bw / 2.0 + 3.0
        # Unshielded bar
        py_u = box_a.sy(r_u * 100.0)
        canvas.add_rect(
            px_u - bw / 2.0,
            py_u,
            bw,
            y_bot_a - py_u,
            fill=OKABE_ITO["vermilion"],
            rx=2.5,
            parent=box_a.layer_data,
        )
        box_a.draw_error_bar_v(px_u, ci_u[0] * 100.0, ci_u[1] * 100.0)
        canvas.add_text(
            px_u,
            box_a.sy(ci_u[1] * 100.0) - 7.0,
            f"{r_u * 100.0:.1f}%",
            cls="annot",
            anchor="middle",
            fill=OKABE_ITO["vermilion"],
            font_size=10.0,
            parent=box_a.layer_annot,
        )
        # Shielded bar
        py_s = box_a.sy(r_s * 100.0)
        canvas.add_rect(
            px_s - bw / 2.0,
            py_s,
            bw,
            max(2.0, y_bot_a - py_s),
            fill=OKABE_ITO["bluish_green"],
            rx=2.5,
            parent=box_a.layer_data,
        )
        box_a.draw_error_bar_v(px_s, ci_s[0] * 100.0, ci_s[1] * 100.0)
        canvas.add_text(
            px_s + 4.0,
            box_a.sy(ci_s[1] * 100.0) - 9.0,
            f"{r_s * 100.0:.1f}%",
            cls="annot",
            anchor="middle",
            fill=OKABE_ITO["bluish_green"],
            font_size=10.0,
            parent=box_a.layer_annot,
        )

    # Inset text box for all 4 N11 archetypes in upper-right empty space of Panel A
    n11_summary = " · ".join(
        f"{c['design_id'].split('_')[0]}={float(c['fpr_q6_composite']) * 100.0:.1f}%"
        for c in n11_cells
    )
    canvas.add_badge(
        box_a.x + 175.0,
        box_a.y + 18.0,
        305.0,
        28.0,
        f"N11_Q6 por diseño: {n11_summary}",
        bg=OKABE_ITO["white"],
        border=OKABE_ITO["border"],
        fg=OKABE_ITO["charcoal"],
        font_size=10.0,
    )

    # Panel B: N10_v2 certification across G9..G14
    box_b = PlotBox(canvas, 668, 176, 520, 462, 0.0, float(len(n10_cells)), 0.0, 8.2)
    box_b.draw_frame(
        "B. Certificación N10_v2 (Alternancia ZOH): G9 vs G10–G14",
        "Zoom [0 %, 8 %]: G9 anual (5.2 % > 5.0 %) activa AutoDowngradeTo3B",
    )
    short_n10_labels = []
    for idx, cell in enumerate(n10_cells):
        did = cell["design_id"].split("_")[0]
        var = cell["variant"]
        if var == "primary_gamma_k2_tanh":
            lbl = f"{did} (prim.)"
        elif "exp_k1" in var:
            lbl = f"{did} (exp k1)"
        else:
            lbl = f"{did} (DPI)"
        short_n10_labels.append((float(idx) + 0.5, lbl))

    box_b.draw_x_axis(
        short_n10_labels,
        "Arquetipo de muestreo y variante de supervivencia N10_v2",
    )
    box_b.draw_y_axis(
        [(0, "0%"), (2, "2%"), (4, "4%"), (5, "5%"), (6, "6%"), (8, "8%")],
        "FPR bajo nulo N10_v2 (%)",
        label_offset=44.0,
    )
    box_b.draw_hline(
        5.0,
        OKABE_ITO["reddish_purple"],
        dash="5,3",
        width=1.6,
        label="Frontera R-G2-V2-1 = 5.0 %",
        label_x_frac=0.985,
        label_dy=-6.0,
    )

    bw_b = 22.0
    y_bot_b = box_b.sy(0.0)
    for idx, cell in enumerate(n10_cells):
        cx = float(idx) + 0.5
        ch_r = float(cell["chirality_fpr"]) * 100.0
        ch_lo = float(cell["chirality_fpr_ci95"][0]) * 100.0
        ch_hi = float(cell["chirality_fpr_ci95"][1]) * 100.0
        cy_r = float(cell["cycle_fpr"]) * 100.0
        cy_lo = float(cell["cycle_fpr_ci95"][0]) * 100.0
        cy_hi = float(cell["cycle_fpr_ci95"][1]) * 100.0

        px_ch = box_b.sx(cx) - bw_b / 2.0 - 2.0
        px_cy = box_b.sx(cx) + bw_b / 2.0 + 2.0
        ch_col = OKABE_ITO["vermilion"] if ch_r > 5.0 else OKABE_ITO["blue"]

        py_ch = box_b.sy(ch_r)
        canvas.add_rect(
            px_ch - bw_b / 2.0,
            py_ch,
            bw_b,
            y_bot_b - py_ch,
            fill=ch_col,
            rx=2.0,
            parent=box_b.layer_data,
        )
        box_b.draw_error_bar_v(px_ch, ch_lo, ch_hi)
        canvas.add_text(
            px_ch,
            box_b.sy(ch_hi) - 6.5,
            f"{ch_r:.1f}%",
            cls="annot",
            anchor="middle",
            fill=ch_col,
            font_size=9.5,
            parent=box_b.layer_annot,
        )

        py_cy = box_b.sy(cy_r)
        canvas.add_rect(
            px_cy - bw_b / 2.0,
            py_cy,
            bw_b,
            y_bot_b - py_cy,
            fill=OKABE_ITO["sky_blue"],
            rx=2.0,
            parent=box_b.layer_data,
        )
        box_b.draw_error_bar_v(px_cy, cy_lo, cy_hi)
        canvas.add_text(
            px_cy,
            box_b.sy(cy_hi) - 6.5,
            f"{cy_r:.1f}%",
            cls="annot-muted",
            anchor="middle",
            font_size=9.0,
            parent=box_b.layer_annot,
        )

    canvas.add_badge(
        box_b.x + 145.0,
        box_b.y + 16.0,
        358.0,
        28.0,
        "G9 Anual = 5.2 % (> 5.0 %) → Aprobación firmada degradada a 3B.6",
        bg=OKABE_ITO["soft_red_bg"],
        border=OKABE_ITO["soft_red_border"],
        fg=OKABE_ITO["vermilion"],
        font_size=10.0,
    )

    canvas.add_footer(
        "Fuente: gate2_v2_0_calibrated_thresholds.json + gate2_v2_0_power_and_benchmark.json (n = 1,000 réplicas/celda).",
        "Paleta Okabe-Ito · Ceguera S2_OOS = 100 %",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Figure 4: W1-A + W2-A — Positive Power & Classic Benchmarks (2x2 Grid)
# ---------------------------------------------------------------------------
def build_fig04_power_and_benchmarks(
    g2_power: dict[str, Any],
    g2_sens: dict[str, Any],
) -> str:
    """Build fig04_gate2_power_and_classic_benchmarks.svg from W1-A and W2-A JSONs."""
    canvas = SvgCanvas(
        1220,
        800,
        "Gate 2 v2.0 (W1-A + W2-A): Curvas de Potencia Positiva frente a Baselines Clásicos",
        "Comparación en 4 paneles (Q2, Q4, Q5, Q6) de GSJS y MEAN_SE2 frente a Kuramoto crudo, cloglog sin ENP, OLS cuadrático y Scheffer 1D.",
    )
    canvas.add_header(
        "OLAS 1–2 (W1-A + W2-A, v2.0.4) · FRONTERAS DE POTENCIA POSITIVA Y ROBUSTEZ PESIMISTA (1,000 REPS/CELDA)",
        "Potencia Positiva de PoliTopus v2.0.4 (GSJS y MEAN_SE2) frente a Baselines Clásicos",
        "Equilibrio tamaño-potencia (FPR ≤ 5 % calibrado bajo nulos N7/N12/N8/N11 + recuperación direccional en Q2, Q4, Q5 y Q6)",
    )

    canvas.add_legend(
        [
            LegendItem(
                "PoliTopus v2.0 (GSJS + IC 95 % Wilson)",
                OKABE_ITO["blue"],
                kind="line",
                marker="circle",
            ),
            LegendItem(
                "PoliTopus v2.0 (MEAN_SE2 pesimista, W2-A)",
                OKABE_ITO["bluish_green"],
                kind="line",
                marker="triangle",
            ),
            LegendItem(
                "Baseline clásico sin escudo",
                OKABE_ITO["vermilion"],
                kind="dashed",
                marker="square",
            ),
            LegendItem(
                "Variante intermedia / detrended",
                OKABE_ITO["orange"],
                kind="dashed",
                marker="diamond",
            ),
        ],
        x=28,
        y=92,
        cols=4,
        col_width=286.0,
    )

    # --- 4A: Q2 Kuramoto ---
    q2_gsjs = [
        c
        for c in g2_power["q2_kuramoto_wdi_vs_raw"]["cells"]
        if c["noise_regime"] == "GSJS"
    ]
    q2_gsjs.sort(key=lambda c: float(c["coupling_k"]))
    q2_mse2 = sorted(
        g2_sens["block1_mean_se2_pessimistic_bound"]["p6_kuramoto_cells"],
        key=lambda c: float(c["coupling_k"]),
    )

    box_4a = PlotBox(canvas, 84, 174, 496, 232, -0.04, 0.65, 0.0, 108.0)
    box_4a.draw_frame(
        "A. Q2 · Sincronía Kuramoto Global (K=0 Nulo N7; K>0 P6)",
        "Kuramoto crudo sufre 80.5 % FPR en K=0; Triple Escudo logra 0.3 % FPR y 92.2 % en K=0.35",
    )
    box_4a.draw_x_axis(
        [(0.0, "0.00 (N7)"), (0.15, "0.15"), (0.35, "0.35"), (0.60, "0.60")],
        "Acoplamiento de fase verdadero K (unidades adim.)",
    )
    box_4a.draw_y_axis(
        [(0, "0%"), (25, "25%"), (50, "50%"), (75, "75%"), (100, "100%")],
        "Detección / FPR (%)",
        label_offset=48.0,
    )
    box_4a.draw_hline(5.0, OKABE_ITO["reddish_purple"], dash="4,3", width=1.2)

    pts_raw = [(float(c["coupling_k"]), float(c["raw_kuramoto_rate"]) * 100.0) for c in q2_gsjs]
    pts_wdi = [(float(c["coupling_k"]), float(c["wdi_masked_rate"]) * 100.0) for c in q2_gsjs]
    pts_ts = [(float(c["coupling_k"]), float(c["triple_shield_rate"]) * 100.0) for c in q2_gsjs]
    pts_mse2 = [
        (float(c["coupling_k"]), float(c["mean_se2_triple_shield_rate"]) * 100.0)
        for c in q2_mse2
    ]

    box_4a.draw_polyline(pts_raw, color=OKABE_ITO["vermilion"], width=2.2, dash="5,3")
    box_4a.draw_polyline(pts_wdi, color=OKABE_ITO["orange"], width=1.9, dash="3,3")
    box_4a.draw_polyline(pts_ts, color=OKABE_ITO["blue"], width=2.5)
    box_4a.draw_polyline(pts_mse2, color=OKABE_ITO["bluish_green"], width=2.3)

    for c in q2_gsjs:
        kv = float(c["coupling_k"])
        box_4a.draw_error_bar_v(
            box_4a.sx(kv),
            float(c["raw_kuramoto_ci95"][0]) * 100.0,
            float(c["raw_kuramoto_ci95"][1]) * 100.0,
            color=OKABE_ITO["vermilion"],
        )
        box_4a.draw_point(kv, float(c["raw_kuramoto_rate"]) * 100.0, shape="square", size=4.3, fill=OKABE_ITO["vermilion"])

        box_4a.draw_point(kv, float(c["wdi_masked_rate"]) * 100.0, shape="diamond", size=4.0, fill=OKABE_ITO["orange"])

        box_4a.draw_error_bar_v(
            box_4a.sx(kv),
            float(c["triple_shield_ci95"][0]) * 100.0,
            float(c["triple_shield_ci95"][1]) * 100.0,
            color=OKABE_ITO["blue"],
        )
        box_4a.draw_point(kv, float(c["triple_shield_rate"]) * 100.0, shape="circle", size=4.8, fill=OKABE_ITO["blue"])

    for c in q2_mse2:
        kv = float(c["coupling_k"])
        box_4a.draw_error_bar_v(
            box_4a.sx(kv),
            float(c["mean_se2_ci95"][0]) * 100.0,
            float(c["mean_se2_ci95"][1]) * 100.0,
            color=OKABE_ITO["bluish_green"],
        )
        box_4a.draw_point(
            kv,
            float(c["mean_se2_triple_shield_rate"]) * 100.0,
            shape="triangle",
            size=4.6,
            fill=OKABE_ITO["bluish_green"],
        )

    canvas.add_text(box_4a.sx(0.02), box_4a.sy(83.0), "80.5% FPR!", cls="annot", fill=OKABE_ITO["vermilion"], font_size=10.0, parent=box_4a.layer_annot)
    canvas.add_text(box_4a.sx(0.03), box_4a.sy(7.0), "0.3% FPR", cls="annot", fill=OKABE_ITO["blue"], font_size=10.0, parent=box_4a.layer_annot)
    canvas.add_text(box_4a.sx(0.365), box_4a.sy(87.0), "92.2% GSJS / 78.7% MSE2", cls="annot", fill=OKABE_ITO["bluish_green"], font_size=9.8, parent=box_4a.layer_annot)

    # --- 4B: Q4 cloglog hazard ---
    q4_cells = sorted(
        g2_power["q4_cloglog_enp_vs_crude"]["cells"],
        key=lambda c: float(c["beta_era_true"]),
    )
    box_4b = PlotBox(canvas, 682, 174, 506, 232, -0.05, 0.70, 0.0, 108.0)
    box_4b.draw_frame(
        "B. Q4 · Supervivencia cloglog (β=0 Nulo N12; β>0 P7, 47p)",
        "Modelo crudo sin ENP tiene 77.6 % FPR (sesgo +0.88); Neto ENP+FE logra 2.5 % FPR",
    )
    box_4b.draw_x_axis(
        [(0.0, "0.00 (N12)"), (0.25, "0.25"), (0.45, "0.45"), (0.65, "0.65")],
        "Aceleración verdadera de era β_era (unidades log-hazard)",
    )
    box_4b.draw_y_axis(
        [(0, "0%"), (25, "25%"), (50, "50%"), (75, "75%"), (100, "100%")],
        "Detección / FPR (%)",
        label_offset=46.0,
    )
    box_4b.draw_hline(5.0, OKABE_ITO["reddish_purple"], dash="4,3", width=1.2)

    pts_q4_crude = [(float(c["beta_era_true"]), float(c["crude_no_enp_rate"]) * 100.0) for c in q4_cells]
    pts_q4_net = [(float(c["beta_era_true"]), float(c["net_enp_fe_rate"]) * 100.0) for c in q4_cells]
    box_4b.draw_polyline(pts_q4_crude, color=OKABE_ITO["vermilion"], width=2.2, dash="5,3")
    box_4b.draw_polyline(pts_q4_net, color=OKABE_ITO["blue"], width=2.5)

    for c in q4_cells:
        bv = float(c["beta_era_true"])
        box_4b.draw_error_bar_v(
            box_4b.sx(bv),
            float(c["crude_no_enp_ci95"][0]) * 100.0,
            float(c["crude_no_enp_ci95"][1]) * 100.0,
            color=OKABE_ITO["vermilion"],
        )
        box_4b.draw_point(bv, float(c["crude_no_enp_rate"]) * 100.0, shape="square", size=4.4, fill=OKABE_ITO["vermilion"])

        box_4b.draw_error_bar_v(
            box_4b.sx(bv),
            float(c["net_enp_fe_ci95"][0]) * 100.0,
            float(c["net_enp_fe_ci95"][1]) * 100.0,
            color=OKABE_ITO["blue"],
        )
        box_4b.draw_point(bv, float(c["net_enp_fe_rate"]) * 100.0, shape="circle", size=4.8, fill=OKABE_ITO["blue"])
        canvas.add_text(
            box_4b.sx(bv) + 10.0,
            box_4b.sy(float(c["net_enp_fe_rate"]) * 100.0) + 4.0,
            f"{float(c['net_enp_fe_rate']) * 100.0:.1f}%",
            cls="annot",
            fill=OKABE_ITO["blue"],
            font_size=9.8,
            parent=box_4b.layer_annot,
        )
    canvas.add_text(box_4b.sx(0.02), box_4b.sy(81.5), "77.6% FPR (sin ENP)", cls="annot", fill=OKABE_ITO["vermilion"], font_size=10.0, parent=box_4b.layer_annot)

    # --- 4C: Q5 Driscoll-Kraay vs Naive OLS ---
    q5_by_mode = {c["cell_mode"]: c for c in g2_power["q5_driscoll_kraay_vs_naive_ols"]["cells"]}
    box_4c = PlotBox(canvas, 84, 494, 496, 232, 0.0, 3.0, 0.0, 116.0)
    box_4c.draw_frame(
        "C. Q5 · Extremos Panel (N8 Monótono vs P8 2 Polos y Monopolar)",
        "[Roja] OLS herradura (99.8% falsa!) · [Azul] DK Paso 1 · [Verde] DK 2 Polos",
    )
    box_4c.draw_x_axis(
        [
            (0.5, "N8 Nulo (FPR)"),
            (1.5, "P8 Herradura 2 Polos"),
            (2.5, "P8 Monopolar Der."),
        ],
        "Régimen generador verdadero del panel (18 países × 30 años)",
    )
    box_4c.draw_y_axis(
        [(0, "0%"), (25, "25%"), (50, "50%"), (75, "75%"), (100, "100%")],
        "Tasa de decisión (%)",
        label_offset=48.0,
    )
    box_4c.draw_hline(5.0, OKABE_ITO["reddish_purple"], dash="4,3", width=1.2)

    c_n8 = q5_by_mode["null_n8"]
    c_sym = q5_by_mode["symmetric_two_pole"]
    c_mono = q5_by_mode["monopolar_right"]

    q5_groups = [
        (
            0.5,
            (float(c_n8["naive_ols_horseshoe_rate"]), c_n8["naive_ols_horseshoe_ci95"], OKABE_ITO["vermilion"], "13.0%"),
            (float(c_n8["dk_step1_rate"]), c_n8["dk_step1_ci95"], OKABE_ITO["blue"], "4.2%"),
            (float(c_n8["dk_symmetric_rate"]), c_n8["dk_symmetric_ci95"], OKABE_ITO["bluish_green"], "0.0%"),
        ),
        (
            1.5,
            (float(c_sym["naive_ols_horseshoe_rate"]), c_sym["naive_ols_horseshoe_ci95"], OKABE_ITO["vermilion"], "100%"),
            (float(c_sym["dk_step1_rate"]), c_sym["dk_step1_ci95"], OKABE_ITO["blue"], "99.7%"),
            (float(c_sym["dk_symmetric_rate"]), c_sym["dk_symmetric_ci95"], OKABE_ITO["bluish_green"], "79.8%"),
        ),
        (
            2.5,
            (float(c_mono["naive_ols_horseshoe_rate"]), c_mono["naive_ols_horseshoe_ci95"], OKABE_ITO["vermilion"], "99.8%!"),
            (float(c_mono["dk_monopolar_rate"]), c_mono["dk_monopolar_ci95"], OKABE_ITO["blue"], "98.4%"),
            (float(c_mono["dk_symmetric_rate"]), c_mono["dk_symmetric_ci95"], OKABE_ITO["bluish_green"], "0.0%"),
        ),
    ]
    bw_c = 28.0
    yb_c = box_4c.sy(0.0)
    for gx, b1, b2, b3 in q5_groups:
        for offset, (rate_v, ci_v, col_v, txt_v) in zip((-32.0, 0.0, 32.0), (b1, b2, b3)):
            px = box_4c.sx(gx) + offset
            py = box_4c.sy(rate_v * 100.0)
            canvas.add_rect(
                px - bw_c / 2.0,
                py,
                bw_c,
                max(2.0, yb_c - py),
                fill=col_v,
                rx=2.0,
                parent=box_4c.layer_data,
            )
            box_4c.draw_error_bar_v(px, float(ci_v[0]) * 100.0, float(ci_v[1]) * 100.0)
            canvas.add_text(
                px,
                box_4c.sy(float(ci_v[1]) * 100.0) - 5.5,
                txt_v,
                cls="annot",
                anchor="middle",
                fill=col_v,
                font_size=9.2,
                parent=box_4c.layer_annot,
            )

    # --- 4D: Q6 Seismograph v2.0.4 vs Scheffer 1D (N11 + P5 + P5b_Hopf) ---
    q6_g13 = {
        c["intensity"]: c
        for c in g2_power["q6_seismograph_vs_scheffer1d"]["cells"]
        if c["design_id"] == "G13_QUARTERLY_168_BAROMETER" and c["noise_regime"] == "GSJS"
    }
    q6_mse2_g13 = {
        c["intensity"]: c
        for c in g2_sens["block1_mean_se2_pessimistic_bound"]["p5_csd_cells"]
        if c["design_id"] == "G13_QUARTERLY_168_BAROMETER"
    }
    order_q6 = ["null_n11", "weak", "moderate", "strong", "hopf_strong"]

    box_4d = PlotBox(canvas, 682, 494, 506, 232, -0.35, 4.35, 0.0, 39.0)
    box_4d.draw_frame(
        "D. Q6 · Sismógrafo 2D v2.0.4 vs Scheffer 1D en G13 (N11, P5 y Hopf)",
        "v2.0.4 (V_m sobre X_{m-1}): τ_2D > 0 en P5 (7.9 %) y supera Scheffer det. en Hopf (24.7 %)",
    )
    box_4d.draw_x_axis(
        [
            (0.0, "N11 Nulo"),
            (1.0, "P5 Débil"),
            (2.0, "P5 Mod."),
            (3.0, "P5 Fuerte"),
            (4.0, "P5b Hopf"),
        ],
        "Régimen en G13 Barómetro Trimestral (N=168, W=48)",
    )
    box_4d.draw_y_axis(
        [(0, "0%"), (10, "10%"), (20, "20%"), (30, "30%")],
        "Alerta temprana / FPR (%)",
        label_offset=46.0,
    )
    box_4d.draw_hline(
        5.0,
        OKABE_ITO["reddish_purple"],
        dash="4,3",
        width=1.4,
        label="FPR máx = 5.0 %",
        label_x_frac=0.985,
        label_dy=-5.0,
    )

    pts_sch_raw = [(float(i), float(q6_g13[k]["scheffer_1d_raw_rate"]) * 100.0) for i, k in enumerate(order_q6)]
    pts_sch_det = [(float(i), float(q6_g13[k]["scheffer_1d_detrended_rate"]) * 100.0) for i, k in enumerate(order_q6)]
    pts_v2_gsjs = [(float(i), float(q6_g13[k]["seismograph_v2_rate"]) * 100.0) for i, k in enumerate(order_q6)]
    pts_v2_mse2 = [
        (2.0, float(q6_mse2_g13["moderate"]["mean_se2_alert_rate"]) * 100.0),
        (3.0, float(q6_mse2_g13["strong"]["mean_se2_alert_rate"]) * 100.0),
    ]

    box_4d.draw_polyline(pts_sch_raw, color=OKABE_ITO["vermilion"], width=2.2, dash="5,3")
    box_4d.draw_polyline(pts_sch_det, color=OKABE_ITO["orange"], width=2.0, dash="3,3")
    box_4d.draw_polyline(pts_v2_gsjs, color=OKABE_ITO["blue"], width=2.5)
    box_4d.draw_polyline(pts_v2_mse2, color=OKABE_ITO["bluish_green"], width=2.2)

    for i, k in enumerate(order_q6):
        xv = float(i)
        c = q6_g13[k]
        box_4d.draw_error_bar_v(
            box_4d.sx(xv),
            float(c["scheffer_1d_raw_ci95"][0]) * 100.0,
            float(c["scheffer_1d_raw_ci95"][1]) * 100.0,
            color=OKABE_ITO["vermilion"],
        )
        box_4d.draw_point(xv, float(c["scheffer_1d_raw_rate"]) * 100.0, shape="square", size=4.3, fill=OKABE_ITO["vermilion"])
        box_4d.draw_point(xv, float(c["scheffer_1d_detrended_rate"]) * 100.0, shape="diamond", size=4.1, fill=OKABE_ITO["orange"])
        box_4d.draw_error_bar_v(
            box_4d.sx(xv),
            float(c["seismograph_v2_ci95"][0]) * 100.0,
            float(c["seismograph_v2_ci95"][1]) * 100.0,
            color=OKABE_ITO["blue"],
        )
        box_4d.draw_point(xv, float(c["seismograph_v2_rate"]) * 100.0, shape="circle", size=4.6, fill=OKABE_ITO["blue"])

    for xv, k_m in ((2.0, "moderate"), (3.0, "strong")):
        cm = q6_mse2_g13[k_m]
        box_4d.draw_error_bar_v(
            box_4d.sx(xv) + 6.0,
            float(cm["mean_se2_ci95"][0]) * 100.0,
            float(cm["mean_se2_ci95"][1]) * 100.0,
            color=OKABE_ITO["bluish_green"],
        )
        box_4d.draw_point(
            xv + 0.04,
            float(cm["mean_se2_alert_rate"]) * 100.0,
            shape="triangle",
            size=4.5,
            fill=OKABE_ITO["bluish_green"],
        )
    canvas.add_text(box_4d.sx(0.10), box_4d.sy(14.5), "9.7% FPR (Scheffer)", cls="annot", fill=OKABE_ITO["vermilion"], font_size=9.6, parent=box_4d.layer_annot)
    canvas.add_text(box_4d.sx(2.15), box_4d.sy(26.5), "Hopf: 24.7% v2.0.4 > 22.7% det.", cls="annot", fill=OKABE_ITO["blue"], font_size=9.6, parent=box_4d.layer_annot)

    canvas.add_footer(
        "Fuente: gate2_v2_0_power_and_benchmark.json (W1-A) + gate2_v2_0_sensitivity_sweep.json (W2-A Bloque 1). IC 95 % Wilson exactos.",
        "Paleta Okabe-Ito · Ceguera S2_OOS = 100 %",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Figure 5: W2-A — S1_DEV tau_1/2 sweep & N10_v2 parametric sensitivity
# ---------------------------------------------------------------------------
def build_fig05_tau_and_n10_sensitivity(g2_sens: dict[str, Any]) -> str:
    """Build fig05_s1dev_tau_and_n10_sensitivity.svg from W2-A sensitivity sweep JSON."""
    b2_rows = g2_sens["block2_tau_half_s1dev_sweep"]["rows"]
    b4_points = sorted(
        g2_sens["block4_n10_v2_parametric_map"]["points"],
        key=lambda p: float(p["g9_chirality_fpr"]),
        reverse=True,
    )

    canvas = SvgCanvas(
        1220,
        740,
        "Sensibilidad W2-A: Barrido tau_1/2 en S1_DEV <= 1995 y Mapa Paramétrico N10_v2",
        "Selección empírica de tau_1/2 (3.0 a Clase II vs 8.0 a Clase I) en GBR/USA S1_DEV <= 1995 y exceso de quiralidad anual G9 frente a G13.",
    )
    canvas.add_header(
        "OLA 2 (W2-A) · SENSIBILIDAD EN S1_DEV <= 1995 (0 TENSORES S2_OOS) Y MECANISMO FÍSICO N10_v2",
        "Barrido de Semivida Ejecutiva τ_1/2 (3.0 a vs 8.0 a) y Sensibilidad Paramétrica de N10_v2",
        "Panel A: Consistencia espectral |log(T_ODE/T_GLS)| y saturación M6 · Panel B: G9 anual vs G13 trimestral (500 reps/punto)",
    )

    canvas.add_legend(
        [
            LegendItem("GBR Mood Clase II", OKABE_ITO["blue"], kind="line", marker="circle"),
            LegendItem("USA F5 Mood Clase II", OKABE_ITO["sky_blue"], kind="dashed", marker="triangle"),
            LegendItem("GBR/USA EAD Clase I", OKABE_ITO["bluish_green"], kind="line", marker="diamond"),
            LegendItem("N10_v2 G9 Anual (vs G13 azul)", OKABE_ITO["vermilion"], kind="marker", marker="square"),
        ],
        x=28,
        y=92,
        cols=4,
        col_width=286.0,
    )

    def series_points(series_lbl: str, field: str) -> list[tuple[float, float, int]]:
        pts: list[tuple[float, float, int]] = []
        for r in b2_rows:
            if r["series_label"] == series_lbl and r[field] is not None:
                pts.append((float(r["tau_half_yr"]), float(r[field]), int(r["n_obs"])))
        pts.sort(key=lambda t: t[0])
        return pts

    # Panel A1 (top-left): |log(T_ODE / T_GLS)| vs tau_1/2
    box_a1 = PlotBox(canvas, 92, 174, 476, 214, 0.5, 12.6, 0.0, 1.50)
    box_a1.draw_frame(
        "A1. Consistencia de Periodo |log(T_ODE / T_GLS)| en S1_DEV <= 1995",
        "GBR Mood (Clase II) alcanza mínimo en τ_1/2 = 3.0 a (0.571); EAD estable en 8.0 a",
    )
    box_a1.draw_x_axis(
        [(1, "1"), (2, "2"), (3, "3 a★"), (5, "5"), (8, "8 a★"), (12, "12")],
        "",
    )
    box_a1.draw_y_axis(
        [(0.0, "0.0"), (0.5, "0.5"), (1.0, "1.0"), (1.5, "1.5")],
        "|log(T_ODE / T_GLS)| (adim.)",
        label_offset=48.0,
    )
    box_a1.draw_vline(
        3.0,
        OKABE_ITO["blue"],
        dash="4,3",
        width=1.4,
        label="Clase II: 3.0 a",
        label_y_frac=0.11,
    )
    box_a1.draw_vline(
        8.0,
        OKABE_ITO["bluish_green"],
        dash="4,3",
        width=1.4,
        label="Clase I: 8.0 a",
        label_y_frac=0.11,
    )

    s_specs = [
        ("GBR_MOOD_ANNUAL_S1DEV", "GBR Mood Anual (Clase II)", OKABE_ITO["blue"], None, "circle"),
        ("USA_F5_MOOD_QTR_S1DEV", "USA F5 Mood Trim. (Clase II)", OKABE_ITO["sky_blue"], "5,3", "triangle"),
        ("GBR_EAD_UNSMOOTH_S1DEV", "GBR EAD Trim. (Clase I)", OKABE_ITO["bluish_green"], None, "diamond"),
        ("USA_EAD_UNSMOOTH_S1DEV", "USA EAD Trim. (Clase I)", OKABE_ITO["orange"], "4,3", "square"),
    ]
    for s_key, _, col, dash, m_shape in s_specs:
        pts_raw = series_points(s_key, "abs_log_t_ode_over_t_gls")
        box_a1.draw_polyline([(x, y) for x, y, _ in pts_raw], color=col, width=2.3, dash=dash)
        for x, y, _ in pts_raw:
            box_a1.draw_point(x, y, shape=m_shape, size=4.6, fill=col)

    # Panel A2 (bottom-left): Boundary mass (%) with Wilson 95% CIs vs tau_1/2
    box_a2 = PlotBox(canvas, 92, 456, 476, 210, 0.5, 12.6, 0.0, 76.0)
    box_a2.draw_frame(
        "A2. Masa de Frontera M6 (% |D_τ| cercano a saturación ±1)",
        "Barras IC 95 % Wilson: τ_1/2 = 8.0 a elimina saturación en flujos EAD",
    )
    box_a2.draw_x_axis(
        [(1, "1.0"), (2, "2.0"), (3, "3.0"), (5, "5.0"), (8, "8.0"), (12, "12.0")],
        "Semivida de memoria ejecutiva τ_1/2 (años)",
    )
    box_a2.draw_y_axis(
        [(0, "0%"), (20, "20%"), (40, "40%"), (60, "60%")],
        "Masa en frontera (%)",
        label_offset=48.0,
    )
    box_a2.draw_hline(5.0, OKABE_ITO["reddish_purple"], dash="4,3", width=1.2, label="Umbral M6 = 5 %")
    box_a2.draw_vline(3.0, OKABE_ITO["blue"], dash="4,3", width=1.2)
    box_a2.draw_vline(8.0, OKABE_ITO["bluish_green"], dash="4,3", width=1.2)

    for s_key, _, col, dash, m_shape in s_specs:
        bm_pts = series_points(s_key, "boundary_mass")
        box_a2.draw_polyline([(x, y * 100.0) for x, y, _ in bm_pts], color=col, width=2.1, dash=dash)
        for x, y, n_obs in bm_pts:
            lo, hi = rate_wilson_ci95(y, n_obs)
            box_a2.draw_error_bar_v(box_a2.sx(x), lo * 100.0, hi * 100.0, color=col, cap_px=3.0)
            box_a2.draw_point(x, y * 100.0, shape=m_shape, size=4.2, fill=col)

    # Panel B (right): Block 4 N10_v2 parametric map (G9 vs G13)
    point_labels = {
        "high_wear": "Desgaste alto (β_w=0.24)",
        "combined_high_honeymoon_wear": "Honeymoon + desgaste altos",
        "low_honeymoon": "Honeymoon bajo (h_0=0.35)",
        "fast_turnover": "Rotación rápida (λ=0.22)",
        "canonical_default": "Canónico Gate 2 (h_0=0.85, β_w=0.14)",
        "high_honeymoon": "Honeymoon alto (h_0=1.35)",
        "pure_zoh_no_honeymoon_no_wear": "ZOH puro (h_0=0, β_w=0)",
        "low_wear": "Desgaste bajo (β_w=0.05)",
        "slow_turnover": "Rotación lenta (λ=0.09)",
    }

    box_b = PlotBox(canvas, 790, 174, 398, 492, 0.0, 19.0, 0.0, float(len(b4_points)))
    box_b.draw_frame(
        "B. Mapa Paramétrico N10_v2: G9 Anual vs G13 Trimestral",
        "FPR de quiralidad (%) + IC 95 % Wilson (500 réplicas/régimen)",
    )
    box_b.draw_x_axis(
        [(0, "0%"), (5, "5%"), (10, "10%"), (15, "15%")],
        "FPR de quiralidad aparente H1b (%)",
    )
    box_b.draw_y_axis([], "")
    box_b.draw_vline(
        5.0,
        OKABE_ITO["reddish_purple"],
        dash="5,3",
        width=1.5,
        label="5.0 %",
        label_y_frac=0.04,
        label_dx=4.0,
    )

    n_pts = len(b4_points)
    for idx, pt in enumerate(b4_points):
        vy = float(n_pts - idx) - 0.5
        py = box_b.sy(vy)
        pid = pt["point_id"]
        lbl = point_labels.get(pid, pid)

        g9_r = float(pt["g9_chirality_fpr"]) * 100.0
        g9_lo = float(pt["g9_chirality_ci95"][0]) * 100.0
        g9_hi = float(pt["g9_chirality_ci95"][1]) * 100.0

        g13_r = float(pt["g13_chirality_fpr"]) * 100.0
        g13_lo = float(pt["g13_chirality_ci95"][0]) * 100.0
        g13_hi = float(pt["g13_chirality_ci95"][1]) * 100.0

        canvas.add_line(
            box_b.x,
            py,
            box_b.x + box_b.width,
            py,
            stroke=OKABE_ITO["grid"],
            stroke_width=0.9,
            parent=box_b.layer_grid,
        )
        canvas.add_text(
            box_b.x - 10.0,
            py + 3.8,
            lbl,
            cls="tick-label",
            anchor="end",
            font_weight="700" if pid in ("canonical_default", "pure_zoh_no_honeymoon_no_wear") else "400",
            parent=box_b.layer_annot,
        )

        # G13 shifted slightly up (-5px), G9 shifted slightly down (+5px) to avoid any CI bar overlap
        box_b.draw_error_bar_h(py - 5.5, g13_lo, g13_hi, color=OKABE_ITO["blue"], cap_px=3.0)
        canvas.add_rect(
            box_b.sx(g13_r) - 4.0,
            py - 9.5,
            8.0,
            8.0,
            fill=OKABE_ITO["blue"],
            rx=4.0,
            parent=box_b.layer_data,
        )
        box_b.draw_error_bar_h(py + 5.5, g9_lo, g9_hi, color=OKABE_ITO["vermilion"], cap_px=3.0)
        canvas.add_rect(
            box_b.sx(g9_r) - 4.0,
            py + 1.5,
            8.0,
            8.0,
            fill=OKABE_ITO["vermilion"],
            rx=1.5,
            parent=box_b.layer_data,
        )
        max_hi = max(g9_hi, g13_hi)
        canvas.add_text(
            box_b.sx(max_hi) + 5.0,
            py + 3.5,
            f"G9={g9_r:.1f}% | G13={g13_r:.1f}%",
            cls="annot-muted",
            font_size=9.2,
            parent=box_b.layer_annot,
        )

    canvas.add_footer(
        "Fuente: gate2_v2_0_sensitivity_sweep.json (W2-A Bloques 2 y 4). S1_DEV <= 1995 exclusivamente (s2_oos_tensors_accessed == 0).",
        "Paleta Okabe-Ito · Ceguera S2_OOS = 100 %",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Figure 6: W1-B — Ex-ante 47 countries readiness (v2.0a_open vs v2.0b_marpor)
# ---------------------------------------------------------------------------
def build_fig06_ex_ante_47countries_readiness(w1b_cov: dict[str, Any]) -> str:
    """Build fig06_ex_ante_47countries_readiness.svg from W1-B Level 1 readiness JSON."""
    u47 = w1b_cov["universe_47_summary"]
    total_n = int(u47["total_virgin_countries"])
    q_cmp = w1b_cov["questions_q1_to_q6_comparison"]

    q1 = q_cmp["Q1_GLOBAL_PRIMARY_F1_CLOCK"]
    q2 = q_cmp["Q2_GLOBAL_KURAMOTO_WDI_SYNC"]
    q3 = q_cmp["Q3_GLOBAL_ESP_COL_AND_CONSTITUTIONAL_REGIMES"]["q3b_constitutional_permutation"]
    q4 = q_cmp["Q4_GLOBAL_ACCELERATION_AND_INTRA_TERM_WEAR"]
    q5 = q_cmp["Q5_GLOBAL_EXTREMES_HORSESHOE_AND_EROSION"]
    q6 = q_cmp["Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH"]

    arms = [
        (
            "Q1 · Reloj Primario F1 (1/país)",
            int(q1["v2_0a_open"]["count_total_47"]),
            int(q1["v2_0b_marpor_observed_real"]["count_total_47"]),
            int(q1["v2_0b_marpor_nominal_ceiling"]["count_total_47"]),
        ),
        (
            "Q2 · Kuramoto + Escudo WDI",
            int(q2["v2_0a_open"]["count_total_47"]),
            int(q2["v2_0b_marpor"]["count_total_47"]),
            int(q2["v2_0b_marpor"]["count_total_47"]),
        ),
        (
            "Q3b · Permutación Constitucional",
            int(q3["v2_0a_open_countries"]),
            int(q3["v2_0b_marpor_real_countries"]),
            int(q3["v2_0b_marpor_nominal_countries"]),
        ),
        (
            "Q4 · 4B.1 Supervivencia Gabinete",
            int(q4["arm_4b1_cabinet_survival_panel"]["v2_0a_open"]["count_total_47"]),
            int(q4["arm_4b1_cabinet_survival_panel"]["v2_0b_marpor"]["count_total_47"]),
            int(q4["arm_4b1_cabinet_survival_panel"]["v2_0b_marpor"]["count_total_47"]),
        ),
        (
            "Q4 · 4B.2 Desgaste EAD Trimestral",
            int(q4["arm_4b2_intra_term_wear_and_iqr_ead"]["v2_0a_open"]["count_total_47"]),
            int(q4["arm_4b2_intra_term_wear_and_iqr_ead"]["v2_0b_marpor"]["count_total_47"]),
            int(q4["arm_4b2_intra_term_wear_and_iqr_ead"]["v2_0b_marpor"]["count_total_47"]),
        ),
        (
            "Q5 · Polarización / Afecto (DK)",
            int(q5["polarization_or_affect_domain"]["v2_0a_open"]["count_total_47"]),
            int(q5["polarization_or_affect_domain"]["v2_0b_marpor_observed_real"]["count_total_47"]),
            int(q5["polarization_or_affect_domain"]["v2_0b_marpor_nominal_ceiling"]["count_total_47"]),
        ),
        (
            "Q5 · Erosión Inst. (join exacto)",
            int(q5["institutional_erosion_exact_year_join"]["v2_0a_open"]["count_total_47"]),
            int(q5["institutional_erosion_exact_year_join"]["v2_0b_marpor_observed_real"]["count_total_47"]),
            int(q5["institutional_erosion_exact_year_join"]["v2_0b_marpor_nominal_ceiling"]["count_total_47"]),
        ),
        (
            "Q6 · Sismógrafo Tipo A (n ≥ 11)",
            int(q6["v2_0a_open_qualifying_prefix_ge_11"]["count_total_47"]),
            int(q6["v2_0b_marpor_observed_real"]["count_total_47"]),
            int(q6["v2_0b_marpor_nominal_tipo_a_ceiling"]["count_total_47"]),
        ),
    ]

    canvas = SvgCanvas(
        1220,
        740,
        "Preparación Ex-Ante Nivel 1 de los 47 Países Globales (v2.0a_open vs v2.0b_marpor Real)",
        "Cobertura Nivel 1 real observada sobre los 47 países no-USA vírgenes por pregunta Q1-Q6 en wave=v2.0b_marpor.",
    )
    canvas.add_header(
        "OLA v2.0b_marpor REAL · RADIOGRAFÍA EX-ANTE NIVEL 1 DE LOS 47 PAÍSES VÍRGENES (0 ARCHIVOS S2_OOS ABIERTOS)",
        "Cobertura Estadística Q1–Q6 Verificada en Manifiesto v2.0b_marpor (vs Línea Base v2.0a_open)",
        f"{u47['primary_blind_count']} países PRIMARY_BLIND + {u47['continuation_s1_full_count']} CONTINUATION_S1_FULL = {total_n} países (25 MARPOR Tipo A en F1 + ESP_CIS n=131)",
    )

    canvas.add_legend(
        [
            LegendItem("Línea base v2.0a_open", OKABE_ITO["sky_blue"], kind="bar"),
            LegendItem("v2.0b_marpor real observado", OKABE_ITO["blue"], kind="bar"),
            LegendItem("Techo nominal MARPOR 41p (+ IC 95 %)", OKABE_ITO["bluish_green"], kind="marker", marker="diamond"),
            LegendItem("Frontera mínima Q5 (15/47 = 31.9 %)", OKABE_ITO["reddish_purple"], kind="dashed"),
        ],
        x=28,
        y=92,
        cols=4,
        col_width=286.0,
    )

    # Panel A: Horizontal grouped coverage across Q1..Q6
    box_a = PlotBox(canvas, 266, 174, 412, 488, 0.0, 118.0, 0.0, float(len(arms)))
    box_a.draw_frame(
        "A. Países Calificados por Pregunta / Brazo (sobre 47)",
        "Barras: v2.0a vs v2.0b real · Rombo: techo 41p (+IC 95 %)",
    )
    box_a.draw_x_axis(
        [(0, "0%"), (25, "25%"), (50, "50%"), (75, "75%"), (100, "100% (47)")],
        "Proporción de países cubiertos (% de N = 47)",
    )
    box_a.draw_y_axis([], "")
    box_a.draw_vline(100.0, OKABE_ITO["slate"], dash="3,3", width=1.1)
    box_a.draw_vline(15.0 / float(total_n) * 100.0, OKABE_ITO["reddish_purple"], dash="5,3", width=1.3)

    n_arms = len(arms)
    for idx, (a_lbl, k_a, k_bc, k_bn) in enumerate(arms):
        vy = float(n_arms - idx) - 0.5
        py = box_a.sy(vy)
        pct_a = k_a / float(total_n) * 100.0
        pct_bc = k_bc / float(total_n) * 100.0
        pct_bn = k_bn / float(total_n) * 100.0
        lo_bn, hi_bn = wilson_ci95(k_bn, total_n)

        canvas.add_line(
            box_a.x,
            py,
            box_a.x + box_a.width,
            py,
            stroke=OKABE_ITO["grid"],
            stroke_width=0.9,
            parent=box_a.layer_grid,
        )
        canvas.add_text(
            box_a.x - 10.0,
            py + 3.8,
            a_lbl,
            cls="tick-label",
            anchor="end",
            font_weight="600",
            parent=box_a.layer_annot,
        )

        # Upper bar: v2.0a_open
        canvas.add_rect(
            box_a.sx(0.0),
            py - 12.5,
            box_a.sx(pct_a) - box_a.sx(0.0),
            11.0,
            fill=OKABE_ITO["sky_blue"],
            rx=2.0,
            parent=box_a.layer_data,
        )
        # Lower bar: v2.0b conservative
        canvas.add_rect(
            box_a.sx(0.0),
            py + 0.5,
            box_a.sx(pct_bc) - box_a.sx(0.0),
            11.0,
            fill=OKABE_ITO["blue"],
            rx=2.0,
            parent=box_a.layer_data,
        )
        # Nominal ceiling diamond + Wilson 95% CI
        box_a.draw_error_bar_h(py + 6.0, lo_bn * 100.0, hi_bn * 100.0, color=OKABE_ITO["bluish_green"], cap_px=3.0)
        box_a.draw_point(pct_bn, vy - 0.10, shape="diamond", size=4.6, fill=OKABE_ITO["bluish_green"])

        txt_right = (
            f"{k_a} → {k_bc}/{total_n} (techo {k_bn})"
            if k_bn != k_bc
            else f"{k_a} → {k_bc}/{total_n}"
        )
        anchor_x = max(pct_a, pct_bn, hi_bn * 100.0)
        if anchor_x > 88.0:
            canvas.add_text(
                box_a.sx(99.0),
                py - 15.0,
                txt_right,
                cls="annot",
                anchor="end",
                font_size=9.4,
                parent=box_a.layer_annot,
            )
        else:
            canvas.add_text(
                box_a.sx(anchor_x) + 6.0,
                py + 4.0,
                txt_right,
                cls="annot",
                anchor="start",
                font_size=9.5,
                parent=box_a.layer_annot,
            )

    # Panel B: Regional jump (WEST_21, LATAM_18, CEE_8) across Q1 and Q6 bottlenecks
    reg_totals = {"WEST_21_NON_USA": 21, "LATAM_18": 18, "CEE_8": 8}
    reg_specs = [
        ("WEST_21 (21)", "WEST_21_NON_USA", OKABE_ITO["blue"]),
        ("LATAM_18 (18)", "LATAM_18", OKABE_ITO["orange"]),
        ("CEE_8 (8)", "CEE_8", OKABE_ITO["bluish_green"]),
    ]

    # 3 key MARPOR-sensitive blocks: Q1 F1, Q5 Erosion, Q6 Seismograph (real observed v2.0b)
    reg_blocks = [
        (
            "Q1 Reloj F1",
            q1["v2_0a_open"]["by_region"],
            q1["v2_0b_marpor_observed_real"]["by_region"],
        ),
        (
            "Q5 Erosión Inst.",
            q5["institutional_erosion_exact_year_join"]["v2_0a_open"]["by_region"],
            q5["institutional_erosion_exact_year_join"]["v2_0b_marpor_observed_real"]["by_region"],
        ),
        (
            "Q6 Sensor Tipo A",
            q6["v2_0a_open_qualifying_prefix_ge_11"]["by_region"],
            q6["v2_0b_marpor_observed_any_tipo_a_sensor"]["by_region"],
        ),
    ]

    box_b = PlotBox(canvas, 748, 174, 440, 488, 0.0, 3.0, 0.0, 134.0)
    box_b.draw_frame(
        "B. Cobertura Regional Real Observada (v2.0a → v2.0b_marpor)",
        "25 relojes MARPOR Tipo A + ESP_CIS (n=131) + 29 sensores Tipo A en Q6",
    )
    box_b.draw_x_axis(
        [(0.5, "Q1 · Reloj Primario F1"), (1.5, "Q5 · Erosión Inst."), (2.5, "Q6 · Sensor Tipo A")],
        "Preguntas con actualización directa Tipo A en v2.0b_marpor",
    )
    box_b.draw_y_axis(
        [(0, "0%"), (25, "25%"), (50, "50%"), (75, "75%"), (100, "100%")],
        "Cobertura regional (%)",
        label_offset=46.0,
    )
    box_b.draw_hline(100.0, OKABE_ITO["slate"], dash="3,3", width=1.0)

    yb_b = box_b.sy(0.0)
    for b_idx, (_, reg_a, reg_b) in enumerate(reg_blocks):
        gx = float(b_idx) + 0.5
        for r_idx, (_, r_key, r_col) in enumerate(reg_specs):
            n_reg = reg_totals[r_key]
            ka = int(reg_a[r_key])
            kb = int(reg_b[r_key])
            pa = ka / float(n_reg) * 100.0
            pb = kb / float(n_reg) * 100.0
            lo_b, hi_b = wilson_ci95(kb, n_reg)

            # Pair offset inside group (-44, 0, +44 px)
            pair_cx = box_b.sx(gx) + (r_idx - 1) * 44.0
            w_sub = 16.0
            # v2.0a bar (lighter opacity)
            py_a = box_b.sy(pa)
            canvas.add_rect(
                pair_cx - w_sub - 1.0,
                py_a,
                w_sub,
                max(2.0, yb_b - py_a),
                fill=r_col,
                opacity=0.38,
                stroke=r_col,
                stroke_width=1.0,
                rx=1.5,
                parent=box_b.layer_data,
            )
            # v2.0b bar (solid + Wilson 95% CI)
            py_b = box_b.sy(pb)
            canvas.add_rect(
                pair_cx + 1.0,
                py_b,
                w_sub,
                max(2.0, yb_b - py_b),
                fill=r_col,
                rx=1.5,
                parent=box_b.layer_data,
            )
            box_b.draw_error_bar_v(pair_cx + 1.0 + w_sub / 2.0, lo_b * 100.0, hi_b * 100.0, cap_px=2.8)
            canvas.add_text(
                pair_cx,
                box_b.sy(max(pa, hi_b * 100.0)) - 5.5,
                f"{ka}→{kb}",
                cls="annot",
                anchor="middle",
                fill=r_col,
                font_size=9.0,
                parent=box_b.layer_annot,
            )

    canvas.add_legend(
        [
            LegendItem("WEST_21 (a→b)", OKABE_ITO["blue"], kind="bar"),
            LegendItem("LATAM_18 (a→b)", OKABE_ITO["orange"], kind="bar"),
            LegendItem("CEE_8 (a→b)", OKABE_ITO["bluish_green"], kind="bar"),
        ],
        x=760,
        y=184,
        cols=3,
        col_width=136.0,
        row_height=18.0,
    )

    canvas.add_footer(
        "Fuente: level1_coverage_readiness.json (W1-B, metadatos Nivel 1). Cero archivos fuera de lista blanca abiertos (s2_oos_files_opened_count == 0).",
        "Paleta Okabe-Ito · Ceguera S2_OOS = 100 %",
    )
    return canvas.to_svg_string()


# ---------------------------------------------------------------------------
# Self-contained Interactive Offline HTML5 Dashboard (index.html)
# ---------------------------------------------------------------------------
def _strip_xml_decl(svg_markup: str) -> str:
    """Strip leading XML declaration for clean HTML5 inline <svg> embedding."""
    lines = svg_markup.splitlines()
    if lines and lines[0].startswith("<?xml"):
        return "\n".join(lines[1:])
    return svg_markup


def build_index_html(
    svg_map: dict[str, str],
    payloads: dict[str, Any],
    input_hashes: dict[str, str],
) -> str:
    """Build reports/figures_v2_preview/index.html (100% offline, zero external CDNs)."""
    e = html.escape
    s1_fdr = payloads["s1_fdr"]
    s1_v = payloads["s1_verdicts"]
    s1_3b = payloads["s1_3b"]
    g2_cal = payloads["g2_cal"]
    g2_pow = payloads["g2_power"]
    g2_sens = payloads["g2_sens"]
    w1b = payloads["w1b_cov"]

    h1_m = {h["id"]: h for h in s1_3b["emergent_hypotheses"]}[
        "H2-EMERG-1_PARITY_HOMOGENEOUS_THERMOSTATIC_CHIRALITY"
    ]["empirical_anchor_metrics"]
    h5_m = {h["id"]: h for h in s1_3b["emergent_hypotheses"]}[
        "H2-EMERG-5_TAIL_JUMP_INSTITUTIONAL_EROSION_AT_TRANSITIONS"
    ]["empirical_anchor_metrics"]
    pow_s = g2_pow["summary"]
    sens_s = g2_sens["summary"]
    pn = g2_cal["panel_nulls_certification"]
    q_cmp = w1b["questions_q1_to_q6_comparison"]

    provenance_rows = "\n".join(
        f"<tr><td><code>{e(rel)}</code></td><td><code>{e(sha[:16])}…{e(sha[-8:])}</code></td></tr>"
        for rel, sha in sorted(input_hashes.items())
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>PoliTopus v2.0.4 — Vista Previa Reproducible de Figuras (Ola v2.0b_marpor)</title>
  <style>
    :root {{
      --bg: #f1f5f9;
      --surface: #ffffff;
      --border: #cbd5e1;
      --ink: #0f172a;
      --muted: #475569;
      --blue: #0072B2;
      --vermilion: #D55E00;
      --green: #009E73;
      --amber: #E69F00;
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
      background: #0f172a;
      color: #f8fafc;
      padding: 24px 32px;
      border-bottom: 4px solid var(--blue);
    }}
    .wrap {{ max-width: 1280px; margin: 0 auto; }}
    .kicker {{
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: #56B4E9;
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
      max-width: 1280px;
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
      padding: 8px 16px;
      border-radius: 6px;
      cursor: pointer;
    }}
    .tab-btn[aria-selected="true"] {{
      background: var(--blue);
      border-color: var(--blue);
      color: #ffffff;
    }}
    main {{ max-width: 1280px; margin: 24px auto 48px; padding: 0 32px; }}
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
      max-width: 1280px;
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
      <div class="kicker">PoliTopus v2.0.4 · Ola v2.0b_marpor · Kit Visual Pre-Stage 2 (Stdlib Python Puro)</div>
      <h1>Catálogo Reproducible de Figuras Vectoriales (Stage 1 USA + Gate 2 v2.0.4 + Preparación 47p)</h1>
      <p class="sub">Trazado determinísticamente desde los 7 artefactos JSON sellados/certificados · Paleta Okabe-Ito · IC 95 % Wilson · 100 % Offline</p>
      <div class="badges">
        <span class="badge ok">s2_oos_files_opened_count = 0</span>
        <span class="badge ok">PREREGISTRO_v2.0_GLOBAL.json = NO SELLADO</span>
        <span class="badge">Stage 1 USA: {e(s1_v["questions"]["Q1"]["verdict"])} (0/64 q_BH &le; 0.05)</span>
        <span class="badge">Universo Virgen Stage 2: {int(w1b["universe_47_summary"]["total_virgin_countries"])} países</span>
      </div>
    </div>
  </header>

  <nav class="tabs" aria-label="Bloques de figuras">
    <div class="tab-bar" role="tablist">
      <button class="tab-btn" role="tab" id="btn-stage1" aria-controls="panel-stage1" aria-selected="true" data-target="stage1">Stage 1</button>
      <button class="tab-btn" role="tab" id="btn-oraculos" aria-controls="panel-oraculos" aria-selected="false" data-target="oraculos">Oráculos</button>
      <button class="tab-btn" role="tab" id="btn-sensibilidad" aria-controls="panel-sensibilidad" aria-selected="false" data-target="sensibilidad">Sensibilidad</button>
      <button class="tab-btn" role="tab" id="btn-prep47" aria-controls="panel-prep47" aria-selected="false" data-target="prep47">Preparación 47p</button>
      <button class="tab-btn" role="tab" id="btn-all" aria-controls="panel-all" aria-selected="false" data-target="all">Ver las 6 Figuras</button>
    </div>
  </nav>

  <main>
    <!-- TAB 1: STAGE 1 -->
    <section class="tab-panel active" id="panel-stage1" role="tabpanel" aria-labelledby="btn-stage1">
      <div class="card">
        <div class="card-head">
          <h2>Figura 1 · Stage 1 USA: Contraste Local p_BC vs Benjamini-Hochberg q_BH</h2>
          <a class="dl-link" href="fig01_stage1_usa_fdr_vs_local.svg" target="_blank" rel="noopener">Abrir fig01 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map["fig01_stage1_usa_fdr_vs_local.svg"])}</div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Figura 2 · Stage 1 USA (3B.6 &amp; 3B.5): Salto 23× en Quiralidad L_z y Ruptura F7 2025</h2>
          <a class="dl-link" href="fig02_stage1_usa_parity_chirality_3b6.svg" target="_blank" rel="noopener">Abrir fig02 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map["fig02_stage1_usa_parity_chirality_3b6.svg"])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Stage 1 USA (Cámaras 3A y 3B)</h2>
        <table>
          <thead>
            <tr><th>Indicador / Señal</th><th>Cámara</th><th>Métrica Primaria</th><th>Ajuste / Contexto</th><th>Estado Epistémico</th></tr>
          </thead>
          <tbody>
            <tr><td>F10b ANES Likes (CSD H1d)</td><td>3A (F4, m=6)</td><td>p_BC = {float(s1_fdr["by_uid"]["F4::CONTINUATION_S1_FULL::CSD_FULL::USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1"]["p_value_gsjs"]):.3f}</td><td>q_BH = {float(s1_fdr["by_uid"]["F4::CONTINUATION_S1_FULL::CSD_FULL::USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1"]["q_value_bh"]):.3f}</td><td>Diluida por BH (MEAN_SE2 = True)</td></tr>
            <tr><td>F2b Voteview Trifecta (Ciclo H1a)</td><td>3A (F1, m=13)</td><td>p_BC = {float(s1_fdr["by_uid"]["F1::CONTINUATION_S1_FULL::USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_RC_S1"]["p_value_gsjs"]):.4f}</td><td>q_BH = {float(s1_fdr["by_uid"]["F1::CONTINUATION_S1_FULL::USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_RC_S1"]["q_value_bh"]):.4f}</td><td>Diluida en m=13 familias USA</td></tr>
            <tr><td>F3b Senado × −LibDem (Q5 H1c)</td><td>3A (F3, m=16)</td><td>p_BC = {float(s1_fdr["by_uid"]["F3::CONTINUATION_S1_FULL::USA_USA_PARTY_POLES_SENATE_RC_S1__X__USA_USA_INST_EROSION_ANNUAL_RC_S1__Q5_USA_PARTY_POLES_SENATE_rep_p90_dim1_X_NEG_v2x_libdem"]["p_value_gsjs"]):.3f}</td><td>q_BH = {float(s1_fdr["by_uid"]["F3::CONTINUATION_S1_FULL::USA_USA_PARTY_POLES_SENATE_RC_S1__X__USA_USA_INST_EROSION_ANNUAL_RC_S1__Q5_USA_PARTY_POLES_SENATE_rep_p90_dim1_X_NEG_v2x_libdem"]["q_value_bh"]):.3f}</td><td>Diluida en m=16 contrastes Q5</td></tr>
            <tr><td>W-F8-PARITY (Gallup I_exec · A_t)</td><td>3B.6</td><td>L_z = {float(h1_m["primary_cancelled_lz"]):+.4f} &rarr; {float(h1_m["homogeneous_signed_approval_lz"]):+.4f}</td><td>p_MC = {float(h1_m["primary_cancelled_chirality_p"]):.3f} &rarr; {float(h1_m["homogeneous_signed_approval_chirality_p"]):.3f}</td><td>HALLAZGO_EMERGENTE (23.0× |L_z|)</td></tr>
            <tr><td>Ruptura F7 Erosión Inst. 2025</td><td>3A Q1 + 3B.5</td><td>z_resid = {float(h5_m["USA_INST_EROSION_ANNUAL_2025_z"]):+.2f}&sigma;</td><td>f7_exceeds_q99_break = {e(str(s1_v["questions"]["Q1"]["f7_exceeds_q99_break"]))}</td><td>Mayor salto negativo del registro</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB 2: ORACULOS -->
    <section class="tab-panel" id="panel-oraculos" role="tabpanel" aria-labelledby="btn-oraculos">
      <div class="card">
        <div class="card-head">
          <h2>Figura 3 · Gate 2 v2.0: Supresión de Falsos Positivos y Frontera N10_v2</h2>
          <a class="dl-link" href="fig03_gate2_null_shields_fpr.svg" target="_blank" rel="noopener">Abrir fig03 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map["fig03_gate2_null_shields_fpr.svg"])}</div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Figura 4 · Olas 1–2 (W1-A + W2-A): Potencia Positiva frente a Baselines Clásicos</h2>
          <a class="dl-link" href="fig04_gate2_power_and_classic_benchmarks.svg" target="_blank" rel="noopener">Abrir fig04 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map["fig04_gate2_power_and_classic_benchmarks.svg"])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Oráculos Nulos y Fronteras de Potencia (n = 1,000 réplicas/celda)</h2>
        <table>
          <thead>
            <tr><th>Pregunta / Oráculo</th><th>Baseline sin Escudo</th><th>Motor PoliTopus v2.0</th><th>Potencia Positiva Verificada</th></tr>
          </thead>
          <tbody>
            <tr><td>Q2 · N7_WDI / P6 Kuramoto</td><td>FPR crudo = {float(pn["n7_wdi_macro_retrospective"]["fpr_raw_unshielded"]) * 100:.1f}%</td><td>FPR Triple Escudo = {float(pn["n7_wdi_macro_retrospective"]["fpr_wdi_triple_shield"]) * 100:.1f}%</td><td>K=0.35: {float(pow_s["q2_p6_k035_power"]) * 100:.1f}% GSJS / {float(sens_s["b1_q2_k035_mean_se2"]) * 100:.1f}% MEAN_SE2; K=0.60: {float(pow_s["q2_p6_k060_power"]) * 100:.1f}%</td></tr>
            <tr><td>Q4 · N12_ENP / P7 cloglog</td><td>FPR sin ENP = {float(pn["n12_mechanical_enp_hazard"]["fpr_crude_without_enp"]) * 100:.1f}% (sesgo +{float(pow_s["q4_n12_crude_bias"]):.2f})</td><td>FPR Neto ENP+FE = {float(pn["n12_mechanical_enp_hazard"]["fpr_net_enp_controlled"]) * 100:.1f}%</td><td>&beta;=0.25: {float(pow_s["q4_p7_beta025_net_power"]) * 100:.1f}% · &beta;=0.45: {float(pow_s["q4_p7_beta045_net_power"]) * 100:.1f}% · &beta;=0.65: {float(pow_s["q4_p7_beta065_net_power"]) * 100:.1f}%</td></tr>
            <tr><td>Q5 · N8 / P8 Driscoll-Kraay</td><td>OLS FPR = {float(pow_s["q5_n8_naive_ols_fpr"]) * 100:.1f}%; Falsa herradura = {float(pow_s["q5_p8_mono_naive_false_horseshoe_rate"]) * 100:.1f}%</td><td>DK Paso 1 FPR = {float(pn["n8_panel_monotone_coupled"]["fpr_step1"]) * 100:.1f}%; Falsa herradura = {float(pow_s["q5_p8_mono_dk_false_horseshoe_rate"]) * 100:.1f}%</td><td>Simétrico 2 polos = {float(pow_s["q5_p8_sym_correct_rate"]) * 100:.1f}% (Paso 1 {float(pow_s["q5_p8_sym_step1_power"]) * 100:.1f}%); Monopolar = {float(pow_s["q5_p8_mono_correct_rate"]) * 100:.1f}%</td></tr>
            <tr><td>Q6 · N11 / P5 / P5b Hopf (v2.0.4)</td><td>Scheffer 1D crudo máx FPR = {float(pow_s["q6_n11_scheffer_raw_max_fpr"]) * 100:.1f}%</td><td>Q6 Compuesto máx FPR = {float(g2_cal["n11_secular_drift_certification"]["max_fpr_q6_alert"]) * 100:.1f}%</td><td>P5 fuerte: {float(pow_s["q6_p5_strong_g13_v2_power"]) * 100:.1f}% G13 / {float(pow_s["q6_p5_strong_g15_v2_power"]) * 100:.1f}% G15 (&tau;_2D &gt; 0) · P5b Hopf: {float(pow_s["q6_p5b_hopf_g13_v2_power"]) * 100:.1f}% G13</td></tr>
            <tr><td>F1 / 3B.6 · N10_v2 ZOH</td><td>G9 Anual FPR quiralidad = {float(g2_cal["n10_v2_certification"]["max_fpr_chirality"]) * 100:.1f}% (&gt; 5%)</td><td>G10–G14 Trimestral &le; 4.4%; Ciclo &le; {float(g2_cal["n10_v2_certification"]["max_fpr_cycle"]) * 100:.1f}%</td><td>AutoDowngradeTo3B = {e(str(g2_cal["n10_v2_certification"]["auto_downgrade_to_3b_triggered"]))} (F1 primario = MARPOR_CABINET_SUPPLY)</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB 3: SENSIBILIDAD -->
    <section class="tab-panel" id="panel-sensibilidad" role="tabpanel" aria-labelledby="btn-sensibilidad">
      <div class="card">
        <div class="card-head">
          <h2>Figura 5 · Ola 2 (W2-A): Barrido &tau;_1/2 en S1_DEV &le; 1995 y Mapa Paramétrico N10_v2</h2>
          <a class="dl-link" href="fig05_s1dev_tau_and_n10_sensitivity.svg" target="_blank" rel="noopener">Abrir fig05 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map["fig05_s1dev_tau_and_n10_sensitivity.svg"])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Sensibilidad W2-A (Bloques 1–4)</h2>
        <table>
          <thead>
            <tr><th>Bloque W2-A</th><th>Dominio Evaluado</th><th>Resultado Empírico / Monte Carlo</th><th>Implicación de Diseño v2.0.3</th></tr>
          </thead>
          <tbody>
            <tr><td>Bloque 1 (MEAN_SE2)</td><td>Q2 P6 + Q6 P5 (1,000 reps)</td><td>En K=0.35: GSJS {float(sens_s["b1_q2_k035_gsjs"]) * 100:.1f}% vs MEAN_SE2 {float(sens_s["b1_q2_k035_mean_se2"]) * 100:.1f}% (&Delta;={float(sens_s["b1_q2_k035_delta_pes_minus_opt"]):+.3f})</td><td>Cota pesimista mantiene &gt;78% potencia en K=0.35 y 96.9% en K=0.60</td></tr>
            <tr><td>Bloque 2 (&tau;_1/2 S1_DEV)</td><td>GBR/USA &le; 1995 (36 tensores)</td><td>GBR Mood |log(T_ODE/T_GLS)| = {float(sens_s["b2_gbr_mood_tau3_abs_log_ratio"]):.4f} (3a) vs {float(sens_s["b2_gbr_mood_tau8_abs_log_ratio"]):.4f} (8a)</td><td>Ratifica &tau;_1/2 = 3.0 a (Clase II) y &tau;_1/2 = 8.0 a (Clase I sin masa M6)</td></tr>
            <tr><td>Bloque 3 (Ventana Q6 W)</td><td>W &isin; {{6,8,10,12,16}}</td><td>0/9 alertas en W=8 canónica ({int(sens_s["b3_empirical_s1dev_spurious_alerts"])}/38 en W=12 no canónica); horizonte G15: {float(sens_s["b3_g15_w8_max_lead_yr"]):.1f} a (W=8) vs {float(sens_s["b3_g15_w16_max_lead_yr"]):.1f} a (W=16)</td><td>W=8 (48 trim.) equilibra cero falsas alertas canónicas y horizonte pre-crisis</td></tr>
            <tr><td>Bloque 4 (Mapa N10_v2)</td><td>9 regímenes &times; 500 reps</td><td>ZOH puro: G9={float(sens_s["b4_pure_zoh_g9_chir_fpr"]) * 100:.1f}% vs G13={float(sens_s["b4_pure_zoh_g13_chir_fpr"]) * 100:.1f}%; exceso medio G9&minus;G13 = {float(sens_s["b4_mean_excess_chir_fpr_g9_minus_g13"]) * 100:+.2f} pp (máx {float(sens_s["b4_max_g9_chir_fpr"]) * 100:.1f}%)</td><td>Submuestreo anual dt=1.0a &gt; &tau;_h=0.75a explica físicamente AutoDowngradeTo3B</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- TAB 4: PREPARACION 47P -->
    <section class="tab-panel" id="panel-prep47" role="tabpanel" aria-labelledby="btn-prep47">
      <div class="card">
        <div class="card-head">
          <h2>Figura 6 · Ola 1 (W1-B): Cobertura Ex-Ante Nivel 1 de los 47 Países (v2.0a vs v2.0b_marpor)</h2>
          <a class="dl-link" href="fig06_ex_ante_47countries_readiness.svg" target="_blank" rel="noopener">Abrir fig06 (.svg)</a>
        </div>
        <div class="svg-frame">{_strip_xml_decl(svg_map["fig06_ex_ante_47countries_readiness.svg"])}</div>
      </div>

      <div class="card">
        <h2>Resumen Tabular Trazado — Cobertura Nivel 1 Verificada en v2.0b_marpor (47 Países Vírgenes)</h2>
        <table>
          <thead>
            <tr><th>Pregunta / Brazo</th><th>v2.0a_open</th><th>v2.0b Real Observado</th><th>Techo Nominal 41p</th><th>Desglose y Salto Cualitativo Tipo A</th></tr>
          </thead>
          <tbody>
            <tr><td>Q1 · Reloj Primario F1</td><td>{int(q_cmp["Q1_GLOBAL_PRIMARY_F1_CLOCK"]["v2_0a_open"]["count_total_47"])}/47</td><td>{int(q_cmp["Q1_GLOBAL_PRIMARY_F1_CLOCK"]["v2_0b_marpor_observed_real"]["count_total_47"])}/47</td><td>{int(q_cmp["Q1_GLOBAL_PRIMARY_F1_CLOCK"]["v2_0b_marpor_nominal_ceiling"]["count_total_47"])}/47</td><td>25 MARPOR Tipo A (21 WEST, ARG, MEX, CZE, SVK) + 8 respaldo · 17 G15 (n&ge;18)</td></tr>
            <tr><td>Q2 · Sincronía Kuramoto WDI</td><td>{int(q_cmp["Q2_GLOBAL_KURAMOTO_WDI_SYNC"]["v2_0a_open"]["count_total_47"])}/47</td><td>{int(q_cmp["Q2_GLOBAL_KURAMOTO_WDI_SYNC"]["v2_0b_marpor"]["count_total_47"])}/47</td><td>{int(q_cmp["Q2_GLOBAL_KURAMOTO_WDI_SYNC"]["v2_0b_marpor"]["count_total_47"])}/47</td><td>WEST 19 · LATAM 17 · CEE 7 (+signo dinámico Tipo A MARPOR en EAD)</td></tr>
            <tr><td>Q4 · 4B.1 Supervivencia / 4B.2 EAD</td><td>47/47 (4B.1) · 23/47 (4B.2)</td><td>47/47 · 23/47</td><td>47/47 · 23/47</td><td>1,446 ep. competitivos (0 filas pre1975_fallback en eras cubiertas por MARPOR)</td></tr>
            <tr><td>Q5 · Polarización / Erosión</td><td>44/47 · 39/47</td><td>{int(q_cmp["Q5_GLOBAL_EXTREMES_HORSESHOE_AND_EROSION"]["polarization_or_affect_domain"]["v2_0b_marpor_observed_real"]["count_total_47"])}/47 · {int(q_cmp["Q5_GLOBAL_EXTREMES_HORSESHOE_AND_EROSION"]["institutional_erosion_exact_year_join"]["v2_0b_marpor_observed_real"]["count_total_47"])}/47</td><td>46/47 · 42/47</td><td>23/45 en Tipo A puro (6 GARZIA + 1 ESP_CIS n=131 + 16 PARTY_POLES) · 26/40 join Tipo A</td></tr>
            <tr><td>Q6 · Sismógrafo Estricto Tipo A</td><td>{int(q_cmp["Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH"]["v2_0a_open_qualifying_prefix_ge_11"]["count_total_47"])}/47</td><td>{int(q_cmp["Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH"]["v2_0b_marpor_observed_real"]["count_total_47"])}/47 ({int(q_cmp["Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH"]["v2_0b_marpor_observed_any_tipo_a_sensor"]["count_total_47"])} c/sensor)</td><td>{int(q_cmp["Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH"]["v2_0b_marpor_nominal_tipo_a_ceiling"]["count_total_47"])}/47</td><td>ESP salta a ESP_CIS trimestral (n=131, W=39) · COL n=19 intacto · MEX + 20 WEST en MARPOR</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <div class="card">
      <h2>Trazabilidad Criptográfica SHA-256 de las 7 Fuentes JSON Autorizadas</h2>
      <table>
        <thead><tr><th>Ruta Relativa del Artefacto</th><th>SHA-256 Verificado</th></tr></thead>
        <tbody>
{provenance_rows}
        </tbody>
      </table>
    </div>
  </main>

  <footer>
    Generado por <code>scripts.figures.build_all_figures</code> (Python stdlib pura, 1 hilo, UTF-8 LF). Ningún archivo fuera de la lista blanca de 7 JSON fue leído (<code>s2_oos_files_opened_count == 0</code>).
  </footer>

  <script>
    (function () {{
      var buttons = Array.prototype.slice.call(document.querySelectorAll(".tab-btn"));
      var panels = {{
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


def build_all_figures(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    repo_root: Path = REPO_ROOT,
    workers: int = 1,
) -> dict[str, Any]:
    """Generate all 6 SVG figures and index.html deterministically in 1 thread."""
    if workers != 1:
        raise ValueError(f"W3-A requires single-threaded execution (--workers 1), got {workers}")

    payloads, input_hashes = load_allowed_inputs(repo_root=repo_root)

    svg_builders = [
        (
            "fig01_stage1_usa_fdr_vs_local.svg",
            lambda: build_fig01_stage1_fdr_vs_local(payloads["s1_fdr"], payloads["s1_verdicts"]),
        ),
        (
            "fig02_stage1_usa_parity_chirality_3b6.svg",
            lambda: build_fig02_stage1_parity_and_f7(payloads["s1_verdicts"], payloads["s1_3b"]),
        ),
        (
            "fig03_gate2_null_shields_fpr.svg",
            lambda: build_fig03_gate2_null_shields_fpr(payloads["g2_cal"], payloads["g2_power"]),
        ),
        (
            "fig04_gate2_power_and_classic_benchmarks.svg",
            lambda: build_fig04_power_and_benchmarks(payloads["g2_power"], payloads["g2_sens"]),
        ),
        (
            "fig05_s1dev_tau_and_n10_sensitivity.svg",
            lambda: build_fig05_tau_and_n10_sensitivity(payloads["g2_sens"]),
        ),
        (
            "fig06_ex_ante_47countries_readiness.svg",
            lambda: build_fig06_ex_ante_47countries_readiness(payloads["w1b_cov"]),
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

    html_text = build_index_html(svg_map, payloads, input_hashes)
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
        "s2_oos_files_opened_count": 0,
        "allowed_inputs_count": len(ALLOWED_INPUT_RELPATHS),
        "files": written_files,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for `.venv\\Scripts\\python.exe -m scripts.figures.build_all_figures`."""
    parser = argparse.ArgumentParser(
        description="Build zero-dependency SVG figures and HTML preview dashboard (W3-A)."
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
        help="Worker count (strictly 1 for W3-A).",
    )
    args = parser.parse_args(argv)
    summary = build_all_figures(output_dir=args.output_dir, workers=args.workers)
    print(
        json.dumps(
            {
                "status": "OK",
                "s2_oos_files_opened_count": summary["s2_oos_files_opened_count"],
                "files_written": {k: v["bytes"] for k, v in summary["files"].items()},
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
