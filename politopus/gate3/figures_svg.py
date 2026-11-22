"""Renderizador vectorial SVG puro, determinista bit a bit y sin dependencias GUI (`Gate 3 v1.3.2`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

import numpy as np

from politopus.io_utils import sha256_file, write_text_lf


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _polyline_points(xs: Sequence[float], ys: Sequence[float], x0: float, y0: float, w: float, h: float) -> str:
    if len(xs) == 0 or len(ys) == 0:
        return ""
    xa = np.asarray(xs, dtype=np.float64)
    ya = np.asarray(ys, dtype=np.float64)
    fin = np.isfinite(xa) & np.isfinite(ya)
    if int(np.sum(fin)) < 2:
        return ""
    xa = xa[fin]
    ya = ya[fin]
    xmin, xmax = float(np.min(xa)), float(np.max(xa))
    ymin, ymax = float(np.min(ya)), float(np.max(ya))
    dx = max(xmax - xmin, 1e-9)
    dy = max(ymax - ymin, 1e-9)
    px = x0 + ((xa - xmin) / dx) * w
    py = y0 + h - ((ya - ymin) / dy) * h
    return " ".join(f"{ float(xi):.2f},{ float(yi):.2f}" for xi, yi in zip(px, py))


def render_stage_3a_svgs(
    output_dir: Path,
    *,
    spell_records: Sequence[Mapping[str, Any]],
    q4_verdict: Mapping[str, Any],
    q5_verdict: Mapping[str, Any],
    fdr_ledger: Mapping[str, Any],
) -> Dict[str, str]:
    """Genera los SVGs deterministas de la Cámara 3A y devuelve `{rel_name: sha256}`."""
    fig_dir = output_dir / "figures_3a"
    fig_dir.mkdir(parents=True, exist_ok=True)
    hashes: Dict[str, str] = {}

    # Figura 1: Retratos de Fase Primarios (hasta 4 familias principales)
    lines1: List[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="880" height="520" viewBox="0 0 880 520">',
        '<rect width="880" height="520" fill="#0f172a"/>',
        '<text x="24" y="34" fill="#f8fafc" font-family="monospace" font-size="16" font-weight="bold">'
        'PoliTopus Gate 3 (Chamber 3A) - Phase Portraits &amp; Spectral Summary</text>',
    ]
    top_recs = list(spell_records)[:4]
    for idx, rec in enumerate(top_recs):
        col = idx % 2
        row = idx // 2
        bx = 30.0 + col * 420.0
        by = 55.0 + row * 220.0
        lines1.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="390" height="195" rx="6" fill="#1e293b" stroke="#334155"/>'
        )
        fam = _esc(str(rec.get("family", "")))
        p_gls = float(rec.get("p_gls_bc", 1.0))
        lines1.append(
            f'<text x="{bx + 12:.1f}" y="{by + 22:.1f}" fill="#e2e8f0" font-family="monospace" font-size="11">'
            f'{fam[:34]} (p_BC={p_gls:.4f})</text>'
        )
        ps = rec.get("projected_ps")
        if ps is not None and ps.X.shape[0] >= 3:
            pts = _polyline_points(ps.X[:, 0], ps.X[:, 1], bx + 20.0, by + 36.0, 350.0, 140.0)
            if pts:
                lines1.append(f'<polyline fill="none" stroke="#38bdf8" stroke-width="1.6" points="{pts}"/>')
    lines1.append("</svg>\n")
    p1 = fig_dir / "fig_3a_1_phase_portraits.svg"
    write_text_lf(p1, "\n".join(lines1))
    hashes[p1.name] = sha256_file(p1)

    # Figura 2: Resumen BH-FDR y Salvaguardas (SAFEGUARD-1 & SAFEGUARD-3)
    lines2: List[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="880" height="420" viewBox="0 0 880 420">',
        '<rect width="880" height="420" fill="#0f172a"/>',
        '<text x="24" y="34" fill="#f8fafc" font-family="monospace" font-size="16" font-weight="bold">'
        'PoliTopus Gate 3 (Chamber 3A) - BH-FDR Pools, Q4 &amp; Q5 Summary</text>',
    ]
    y_cursor = 72
    for pool_name, fam_dict in sorted(fdr_ledger.get("pools", {}).items()):
        for fam_k, cell in sorted(fam_dict.items()):
            m_t = int(cell.get("m_tests", 0))
            n_c = int(cell.get("n_confirmed", 0))
            bar_w = 0.0 if m_t == 0 else (260.0 * float(n_c) / float(m_t))
            lines2.append(
                f'<text x="28" y="{y_cursor}" fill="#cbd5e1" font-family="monospace" font-size="12">'
                f'{_esc(pool_name[:16]):16s} | {_esc(fam_k):6s} | confirmed={n_c}/{m_t}</text>'
            )
            lines2.append(f'<rect x="420" y="{y_cursor - 11}" width="260" height="12" fill="#1e293b"/>')
            lines2.append(f'<rect x="420" y="{y_cursor - 11}" width="{bar_w:.2f}" height="12" fill="#22c55e"/>')
            y_cursor += 28
    lines2.append(
        f'<text x="28" y="{y_cursor + 14}" fill="#fbbf24" font-family="monospace" font-size="12">'
        f'Underpowered F1 Registry (SAFEGUARD-3): {int(fdr_ledger.get("underpowered_count", 0))} | '
        f'Q4={_esc(str(q4_verdict.get("verdict", "")))} | Q5={_esc(str(q5_verdict.get("verdict", "")))}</text>'
    )
    lines2.append("</svg>\n")
    p2 = fig_dir / "fig_3a_2_fdr_and_verdicts.svg"
    write_text_lf(p2, "\n".join(lines2))
    hashes[p2.name] = sha256_file(p2)

    return hashes


def render_stage_3b_svgs(
    output_dir: Path,
    *,
    scan_payload: Mapping[str, Any],
) -> Dict[str, str]:
    """Genera el SVG determinista de la Cámara 3B (`Top-5` acoplamientos, rupturas y `W-F8-PARITY`)."""
    fig_dir = output_dir / "figures_3b"
    fig_dir.mkdir(parents=True, exist_ok=True)

    top_ccf = scan_payload.get("module_3b1_cross_couplings", {}).get("descriptive_top_5", [])
    top_out = scan_payload.get("module_3b5_outlier_dates", {}).get("descriptive_top_5", [])
    f8_exp = scan_payload.get("module_3b6_w_f8_parity_exploration", {})

    lines: List[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="880" height="440" viewBox="0 0 880 440">',
        '<rect width="880" height="440" fill="#111827"/>',
        '<text x="24" y="34" fill="#f9fafb" font-family="monospace" font-size="15" font-weight="bold">'
        'Chamber 3B Open Discovery (Post-Seal 3A) - Top-5 Couplings, Outliers &amp; W-F8-PARITY</text>',
    ]
    y = 70
    lines.append('<text x="24" y="56" fill="#93c5fd" font-family="monospace" font-size="12">Top-5 Cross-Channel Couplings:</text>')
    for item in top_ccf[:5]:
        y += 22
        lbl = _esc(f"{item.get('pair_id', '')[:42]} | r={item.get('max_abs_ccf', 0.0):.3f} | q<=0.10:{item.get('passes_q_exploratory_010')}")
        lines.append(f'<text x="36" y="{y}" fill="#e5e7eb" font-family="monospace" font-size="11">{lbl}</text>')

    y += 30
    lines.append(f'<text x="24" y="{y}" fill="#fca5a5" font-family="monospace" font-size="12">Top-5 Anomaly Dates (|z_resid|):</text>')
    for item in top_out[:5]:
        y += 22
        lbl = _esc(f"{item.get('tensor_id', '')[:32]} | year={item.get('year_ref')} | |z|={item.get('abs_z_resid', 0.0):.2f}")
        lines.append(f'<text x="36" y="{y}" fill="#e5e7eb" font-family="monospace" font-size="11">{lbl}</text>')

    y += 32
    lines.append(
        f'<text x="24" y="{y}" fill="#fde047" font-family="monospace" font-size="12">'
        f'3B.6 W-F8-PARITY Homogeneous Pair Status: {_esc(str(f8_exp.get("status", "N/A")))}</text>'
    )
    lines.append("</svg>\n")

    p_svg = fig_dir / "fig_3b_1_emergence_overview.svg"
    write_text_lf(p_svg, "\n".join(lines))
    return {p_svg.name: sha256_file(p_svg)}
