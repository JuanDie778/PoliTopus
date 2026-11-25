#!/usr/bin/env python3
"""Post-Seal Exploratory Deep-Dive (`3B+`) & Hooke/WSINDy Physical Law Synthesis (`Stage 2 Global`).

Read-only, zero-external-dependency, deterministic analyzer reading ONLY already-sealed
Chamber `3A` (`Stage 2 Global` + `Stage 1 USA` cross-reference) and Chamber `3B`
(`3b_emergence_scan.json`) JSON artifacts. NEVER mutates any sealed `3A` or `3B` artifact
and NEVER opens raw or canonical `.npz`/`.parquet` vault files (`s2_oos_files_opened_by_script == 0`).

Outputs (UTF-8, strict LF, RFC 8259 finite JSON with zero NaN/Inf):
  - `reports/gate3_stage2_global/chamber_3b/3b_deep_dive_post_seal.json`
  - `reports/gate3_stage2_global/chamber_3b/3b_deep_dive_post_seal.md`

Epistemic contract: every finding emitted carries the mandatory exploratory label
`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS` and `modifies_3a_or_3b_math = false`.
"""

from __future__ import annotations

import os

# Enforce single-threaded BLAS discipline before any runtime activity.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

EMERGENT_LABEL = "HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS"
SCHEMA_VERSION = "stage2_3b_plus_deep_dive_v1.0"

BREAK_WINDOWS: Tuple[str, ...] = (
    "pre_1989",
    "1989_1995",
    "1996_2007",
    "2008_2015",
    "2016_2026",
)

# Canonical family cadence classification (derived strictly from v2.0 family contracts)
FAMILY_CADENCE: Mapping[str, str] = {
    "COL_ELECTORAL_COMPETITION": "electoral",
    "GARZIA_AFFECT_ELECTION": "electoral",
    "MARPOR_CABINET_SUPPLY": "electoral",
    "PARLGOV_COMPETITION": "electoral",
    "PARTY_POLES_MARPOR": "electoral",
    "VPARTY_CABINET_SUPPLY": "electoral",
    "VPARTY_ELECTION": "electoral",
    "VPARTY_POLES": "electoral",
    "EAD_DYAD_APPROVAL_QUARTERLY": "quarterly",
    "ESP_CIS_SYMPATHY_QUARTERLY": "quarterly",
    "EXEC_APPROVAL_QUARTERLY": "quarterly",
    "GBR_POLICY_MOOD_ANNUAL": "annual",
    "INST_EROSION_ANNUAL": "annual",
    "VDEM_IDEOL": "annual",
    "VDEM_INST": "annual",
}

EXACT_SHARED_BACKBONE_PAIRS = frozenset(
    {
        frozenset(("VPARTY_ELECTION", "VPARTY_POLES")),
        frozenset(("GARZIA_AFFECT_ELECTION", "PARTY_POLES_MARPOR")),
        frozenset(("VDEM_INST", "INST_EROSION_ANNUAL")),
    }
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _verify_sha256_sidecar(json_path: Path, sha_path: Path) -> str:
    if not json_path.is_file():
        raise FileNotFoundError(f"Missing sealed JSON input: {json_path}")
    actual = _sha256_file(json_path).lower()
    if sha_path.is_file():
        expected = sha_path.read_text(encoding="utf-8").strip().split()[0].lower()
        if expected != actual:
            raise ValueError(
                f"Sealed SHA-256 mismatch for {json_path.name}: expected {expected}, got {actual}"
            )
    return actual


def _sanitize_json(obj: Any) -> Any:
    """Strict RFC 8259 sanitizer: non-finite floats -> None, deterministic sorted dict keys."""
    if obj is None or isinstance(obj, bool):
        return obj
    if isinstance(obj, int):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, str):
        return obj
    if isinstance(obj, Mapping):
        return {str(k): _sanitize_json(obj[k]) for k in sorted(obj.keys(), key=str)}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    return str(obj)


def _write_text_lf(path: Path, text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fh:
        fh.write(normalized.encode("utf-8"))
    return _sha256_file(path)


def _write_json_lf(path: Path, payload: Mapping[str, Any]) -> str:
    clean = _sanitize_json(payload)
    serialized = json.dumps(clean, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    return _write_text_lf(path, serialized)


def _r(val: Optional[float], ndigits: int = 5) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    fv = float(val)
    if not math.isfinite(fv):
        return None
    return round(fv, ndigits)


def _stats_summary(values: Sequence[Optional[float]], ndigits: int = 5) -> Dict[str, Any]:
    fin = [float(v) for v in values if v is not None and not isinstance(v, bool) and math.isfinite(float(v))]
    if not fin:
        return {"n": 0, "min": None, "median": None, "mean": None, "max": None}
    fin_s = sorted(fin)
    return {
        "n": len(fin_s),
        "min": round(fin_s[0], ndigits),
        "median": round(statistics.median(fin_s), ndigits),
        "mean": round(sum(fin_s) / len(fin_s), ndigits),
        "max": round(fin_s[-1], ndigits),
    }


def _year_to_break_window(yr: int) -> str:
    if yr < 1989:
        return "pre_1989"
    if yr <= 1995:
        return "1989_1995"
    if yr <= 2007:
        return "1996_2007"
    if yr <= 2015:
        return "2008_2015"
    return "2016_2026"


def _year_to_historical_era(yr: int) -> str:
    if yr <= 1948:
        return "pre_1948_interwar_wwii"
    if yr <= 1988:
        return "1949_1988_cold_war"
    if yr <= 1995:
        return "1989_1995_post_cold_war"
    if yr <= 2007:
        return "1996_2007_globalization"
    if yr <= 2015:
        return "2008_2015_gfc_euro"
    if yr <= 2022:
        return "2016_2022_populism_covid"
    return "2023_2025_recent_tail"


def _fmt(val: Any, ndigits: int = 4, fallback: str = "N/A") -> str:
    if val is None or isinstance(val, bool):
        return fallback
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        return f"{val:.{ndigits}f}" if math.isfinite(val) else fallback
    return str(val)


def _fmt_signed(val: Any, ndigits: int = 4, fallback: str = "N/A") -> str:
    if val is None or isinstance(val, bool):
        return fallback
    fv = float(val)
    if not math.isfinite(fv):
        return fallback
    return f"{fv:+.{ndigits}f}"


# ---------------------------------------------------------------------------
# Section 1: Hooke's Law & WSINDy Physical Synthesis (3A + 3B.6 + USA Mirror)
# ---------------------------------------------------------------------------

def build_hooke_wsindy_section(
    spells_3a: Mapping[str, Any],
    usa_3a: Mapping[str, Any],
    scan_3b: Mapping[str, Any],
    stage1_spells_3a: Mapping[str, Any],
) -> Dict[str, Any]:
    spells: List[Dict[str, Any]] = list(spells_3a.get("spells") or [])
    by_reg_3a: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for sp in spells:
        reg = str((sp.get("wsindy_physics") or {}).get("physical_law_regime", "SUBTHRESHOLD_N"))
        by_reg_3a[reg].append(sp)

    def _extract_3a_clock(sp: Mapping[str, Any]) -> Dict[str, Any]:
        ws = sp.get("wsindy_physics") or {}
        pg = sp.get("phase_geometry") or {}
        cont = sp.get("continuation_1996") or {}
        return {
            "country_iso3": sp.get("country_iso3"),
            "tensor_id": sp.get("tensor_id"),
            "family": sp.get("family"),
            "design_id": sp.get("design_id"),
            "pool": sp.get("pool"),
            "n_obs": int(sp.get("n_obs", 0)),
            "span_yr": _r(sp.get("span_yr"), 4),
            "p_gls_bc": _r(sp.get("p_gls_bc"), 6),
            "f1_q_value_bh": _r(sp.get("f1_q_value_bh"), 6),
            "f1_epistemic_status": sp.get("f1_epistemic_status"),
            "estimated_period_yr": _r(sp.get("estimated_period_yr"), 4),
            "physical_law_regime": ws.get("physical_law_regime"),
            "selected_library": ws.get("selected_library"),
            "wsindy_status": ws.get("status"),
            "identifiable_nonlinear": bool(ws.get("identifiable_nonlinear", False)),
            "selected_bic": _r(ws.get("selected_bic"), 4),
            "neff_residual_shared": _r(ws.get("neff_residual_shared"), 4),
            "linear_period_yr": _r(ws.get("linear_period_yr"), 4),
            "linear_im_lambda": _r(ws.get("linear_im_lambda"), 5),
            "bag_prob_complex": _r(ws.get("bag_prob_complex"), 4),
            "bag_im_lambda_q10": _r(ws.get("bag_im_lambda_q10"), 5),
            "bag_im_lambda_median": _r(ws.get("bag_im_lambda_median"), 5),
            "active_esindy_terms": list(ws.get("active_esindy_terms") or []),
            "inclusion_probabilities": dict(ws.get("inclusion_probabilities") or {}),
            "lz_trap_observed_xy": _r(pg.get("lz_trap_observed_xy"), 5),
            "chirality_2d_p_value": _r(pg.get("chirality_2d_p_value"), 6),
            "winding_turns": _r(pg.get("winding_turns"), 4),
            "jacobian_im_lambda_abs": _r(pg.get("jacobian_im_lambda_abs"), 5),
            "continuation_1996_status": cont.get("status"),
            "continuation_1996_cos": _r(cont.get("prospective_phase_alignment_cos"), 5),
            "continuation_1996_p_bc": _r(cont.get("p_value_bc"), 5),
            "epistemic_label": EMERGENT_LABEL,
        }

    hooke_3a = sorted(
        [_extract_3a_clock(sp) for sp in by_reg_3a["HOOKE_DAMPED_OR_COUPLED_2D"]],
        key=lambda r: (float(r["selected_bic"] or 0.0), str(r["country_iso3"])),
    )
    l0_3a = sorted(
        [_extract_3a_clock(sp) for sp in by_reg_3a["OVERDAMPED_MARKOV_DRIFT_L0"]],
        key=lambda r: str(r["country_iso3"]),
    )
    sub_3a = sorted(
        [_extract_3a_clock(sp) for sp in by_reg_3a["SUBTHRESHOLD_N"]],
        key=lambda r: str(r["country_iso3"]),
    )

    def _group_stats_3a(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        return {
            "count": len(rows),
            "countries": sorted(str(r["country_iso3"]) for r in rows),
            "n_obs": _stats_summary([r["n_obs"] for r in rows], 2),
            "span_yr": _stats_summary([r["span_yr"] for r in rows], 4),
            "p_gls_bc": _stats_summary([r["p_gls_bc"] for r in rows], 5),
            "estimated_period_yr": _stats_summary([r["estimated_period_yr"] for r in rows], 4),
            "linear_period_yr": _stats_summary([r["linear_period_yr"] for r in rows], 4),
            "linear_im_lambda": _stats_summary([r["linear_im_lambda"] for r in rows], 5),
            "bag_prob_complex": _stats_summary([r["bag_prob_complex"] for r in rows], 4),
            "selected_bic": _stats_summary([r["selected_bic"] for r in rows], 4),
            "abs_lz_trap_observed_xy": _stats_summary(
                [abs(r["lz_trap_observed_xy"]) if r["lz_trap_observed_xy"] is not None else None for r in rows],
                5,
            ),
            "winding_turns": _stats_summary([r["winding_turns"] for r in rows], 4),
            "jacobian_im_lambda_abs": _stats_summary([r["jacobian_im_lambda_abs"] for r in rows], 5),
        }

    # Chamber 3B.6 quarterly 2D conjugate pairs (47 virgin)
    m3b6 = scan_3b.get("module_3b6_downgraded_approval_pairs") or {}
    ead_3b6_raw = list(m3b6.get("ead_dyad_records") or [])
    exec_3b6_raw = list(m3b6.get("exec_approval_records") or [])

    def _extract_3b6_pair(rec: Mapping[str, Any], source_family: str) -> Dict[str, Any]:
        ws = rec.get("wsindy_physics") or {}
        if source_family == "EAD_DYAD_APPROVAL_QUARTERLY":
            lz_u = _r(rec.get("lz_unsmoothed"), 5)
            p_u = _r(rec.get("p_chirality_unsmoothed"), 6)
            lz_s = _r(rec.get("lz_smoothed_sensitivity"), 5)
            p_s = _r(rec.get("p_chirality_smoothed_sensitivity"), 6)
            plane_id = rec.get("primary_plane_id")
            smooth_delta = _r((lz_s - lz_u) if (lz_s is not None and lz_u is not None) else None, 5)
        else:
            lz_u = _r(rec.get("lz_signed_approval"), 5)
            p_u = _r(rec.get("p_chirality_exploratory"), 6)
            lz_s = None
            p_s = None
            plane_id = rec.get("plane_id")
            smooth_delta = None

        direction = (
            "COUNTERCLOCKWISE_THERMOSTATIC_POS_LZ"
            if (lz_u is not None and lz_u > 0.0)
            else ("CLOCKWISE_INVERTED_NEG_LZ" if (lz_u is not None and lz_u < 0.0) else "ZERO")
        )
        return {
            "country_iso3": rec.get("country_iso3"),
            "tensor_id": rec.get("tensor_id"),
            "family": source_family,
            "primary_plane_id": plane_id,
            "physical_law_regime": ws.get("physical_law_regime"),
            "selected_library": ws.get("selected_library"),
            "wsindy_status": ws.get("status"),
            "identifiable_nonlinear": bool(ws.get("identifiable_nonlinear", False)),
            "selected_bic": _r(ws.get("selected_bic"), 4),
            "neff_residual_shared": _r(ws.get("neff_residual_shared"), 4),
            "linear_period_yr": _r(ws.get("linear_period_yr"), 4),
            "linear_im_lambda": _r(ws.get("linear_im_lambda"), 5),
            "bag_prob_complex": _r(ws.get("bag_prob_complex"), 4),
            "bag_im_lambda_q10": _r(ws.get("bag_im_lambda_q10"), 5),
            "bag_im_lambda_median": _r(ws.get("bag_im_lambda_median"), 5),
            "active_esindy_terms": list(ws.get("active_esindy_terms") or []),
            "inclusion_probabilities": dict(ws.get("inclusion_probabilities") or {}),
            "lz_trap_observed_xy": lz_u,
            "p_chirality_primary": p_u,
            "lz_smoothed_sensitivity": lz_s,
            "p_chirality_smoothed_sensitivity": p_s,
            "smoothing_delta_lz": smooth_delta,
            "chirality_direction": direction,
            "epistemic_label": EMERGENT_LABEL,
        }

    all_3b6 = [_extract_3b6_pair(r, "EAD_DYAD_APPROVAL_QUARTERLY") for r in ead_3b6_raw] + [
        _extract_3b6_pair(r, str(r.get("family", "EXEC_APPROVAL_QUARTERLY"))) for r in exec_3b6_raw
    ]
    by_reg_3b6: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in all_3b6:
        by_reg_3b6[str(row["physical_law_regime"])].append(row)

    hooke_3b6 = sorted(
        by_reg_3b6["HOOKE_DAMPED_OR_COUPLED_2D"],
        key=lambda r: (-abs(float(r["lz_trap_observed_xy"] or 0.0)), str(r["country_iso3"])),
    )
    nl_3b6 = sorted(
        by_reg_3b6["NONLINEAR_DUFFING_OR_HOPF"],
        key=lambda r: str(r["country_iso3"]),
    )
    l0_3b6 = sorted(
        by_reg_3b6["OVERDAMPED_MARKOV_DRIFT_L0"],
        key=lambda r: (-abs(float(r["lz_trap_observed_xy"] or 0.0)), str(r["country_iso3"])),
    )

    def _group_stats_3b6(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        return {
            "count": len(rows),
            "countries": sorted(str(r["country_iso3"]) for r in rows),
            "n_finite_linear_period": sum(1 for r in rows if r["linear_period_yr"] is not None),
            "n_purely_real_overdamped": sum(1 for r in rows if r["linear_period_yr"] is None),
            "linear_period_yr": _stats_summary([r["linear_period_yr"] for r in rows], 4),
            "linear_im_lambda": _stats_summary([r["linear_im_lambda"] for r in rows], 5),
            "bag_prob_complex": _stats_summary([r["bag_prob_complex"] for r in rows], 4),
            "selected_bic": _stats_summary([r["selected_bic"] for r in rows], 4),
            "neff_residual_shared": _stats_summary([r["neff_residual_shared"] for r in rows], 4),
            "abs_lz_trap_observed_xy": _stats_summary(
                [abs(r["lz_trap_observed_xy"]) if r["lz_trap_observed_xy"] is not None else None for r in rows],
                5,
            ),
            "p_chirality_primary": _stats_summary([r["p_chirality_primary"] for r in rows], 5),
            "n_counterclockwise_pos_lz": sum(
                1 for r in rows if r["lz_trap_observed_xy"] is not None and r["lz_trap_observed_xy"] > 0
            ),
            "n_clockwise_neg_lz": sum(
                1 for r in rows if r["lz_trap_observed_xy"] is not None and r["lz_trap_observed_xy"] < 0
            ),
        }

    # Cross-cadence overlap: countries evaluated in BOTH 3A F1 and 3B.6!
    f1_by_iso = {str(sp["country_iso3"]): _extract_3a_clock(sp) for sp in spells}
    b6_by_iso = {str(r["country_iso3"]): r for r in all_3b6}
    both_isos = sorted(set(f1_by_iso.keys()).intersection(b6_by_iso.keys()))
    cross_cadence_transitions: List[Dict[str, Any]] = []
    for iso in both_isos:
        f1_r = f1_by_iso[iso]
        b6_r = b6_by_iso[iso]
        cross_cadence_transitions.append(
            {
                "country_iso3": iso,
                "f1_family": f1_r["family"],
                "f1_n_obs": f1_r["n_obs"],
                "f1_regime": f1_r["physical_law_regime"],
                "f1_library": f1_r["selected_library"],
                "f1_linear_period_yr": f1_r["linear_period_yr"],
                "b6_regime": b6_r["physical_law_regime"],
                "b6_library": b6_r["selected_library"],
                "b6_linear_period_yr": b6_r["linear_period_yr"],
                "b6_bag_prob_complex": b6_r["bag_prob_complex"],
                "b6_lz_unsmoothed": b6_r["lz_trap_observed_xy"],
                "b6_p_chirality": b6_r["p_chirality_primary"],
                "upgraded_at_quarterly_cadence": bool(
                    f1_r["physical_law_regime"] == "OVERDAMPED_MARKOV_DRIFT_L0"
                    and b6_r["physical_law_regime"] in {"HOOKE_DAMPED_OR_COUPLED_2D", "NONLINEAR_DUFFING_OR_HOPF"}
                ),
            }
        )

    # USA Stage 2 mirror + Stage 1 v1.2 exact cross-reference
    usa_records = list(usa_3a.get("records") or [])
    usa_law_counts = dict(
        sorted(Counter(str((r.get("wsindy_physics") or {}).get("physical_law_regime", "SUBTHRESHOLD_N")) for r in usa_records).items())
    )
    stage1_by_tid = {str(sp.get("tensor_id")): sp for sp in (stage1_spells_3a.get("spells") or [])}

    usa_hooke_records: List[Dict[str, Any]] = []
    usa_high_bag_l0_conjugate: List[Dict[str, Any]] = []
    for rec in usa_records:
        ws = rec.get("wsindy_physics") or {}
        pg = rec.get("phase_geometry") or {}
        tid = str(rec.get("tensor_id"))
        s1_match = stage1_by_tid.get(tid)
        s1_ws = (s1_match.get("gsjs") or {}).get("wsindy") if isinstance(s1_match, Mapping) else None
        entry = {
            "country_iso3": "USA",
            "tensor_id": tid,
            "family": rec.get("family"),
            "plane_id": rec.get("plane_id"),
            "n_obs": int(rec.get("n_obs", 0)),
            "gls_p_benchmark": _r(rec.get("gls_p_benchmark"), 6),
            "estimated_period_yr": _r(rec.get("estimated_period_yr"), 4),
            "physical_law_regime": ws.get("physical_law_regime"),
            "selected_library": ws.get("selected_library"),
            "selected_bic": _r(ws.get("selected_bic"), 4),
            "neff_residual_shared": _r(ws.get("neff_residual_shared"), 4),
            "linear_period_yr": _r(ws.get("linear_period_yr"), 4),
            "linear_im_lambda": _r(ws.get("linear_im_lambda"), 5),
            "bag_prob_complex": _r(ws.get("bag_prob_complex"), 4),
            "active_esindy_terms": list(ws.get("active_esindy_terms") or []),
            "lz_trap_observed_xy": _r(pg.get("lz_trap_observed_xy"), 5),
            "chirality_2d_p_value": _r(pg.get("chirality_2d_p_value"), 6),
            "winding_turns": _r(pg.get("winding_turns"), 4),
            "jacobian_im_lambda_abs": _r(pg.get("jacobian_im_lambda_abs"), 5),
            "stage1_v12_selected_library": s1_ws.get("selected_library") if isinstance(s1_ws, Mapping) else None,
            "stage1_v12_linear_period_yr": _r(s1_ws.get("linear_period_yr"), 4) if isinstance(s1_ws, Mapping) else None,
            "stage1_v12_exact_library_match": bool(
                isinstance(s1_ws, Mapping) and str(s1_ws.get("selected_library")) == str(ws.get("selected_library"))
            ),
            "epistemic_label": EMERGENT_LABEL,
        }
        if ws.get("physical_law_regime") in {"HOOKE_DAMPED_OR_COUPLED_2D", "NONLINEAR_DUFFING_OR_HOPF"}:
            usa_hooke_records.append(entry)
        elif str(ws.get("selected_library")) == "L0_OU_DIAG" and float(ws.get("bag_prob_complex") or 0.0) >= 0.80:
            usa_high_bag_l0_conjugate.append(entry)

    usa_pf1 = usa_3a.get("primary_f1_mirror") or {}
    usa_pf1_ws = usa_pf1.get("wsindy_physics") or {}
    usa_pf1_pg = usa_pf1.get("phase_geometry") or {}
    usa_3b6 = (scan_3b.get("usa_benchmark_3b_mirror") or {}).get("module_3b6_downgraded_approval_pairs") or {}

    return {
        "epistemic_label": EMERGENT_LABEL,
        "overview_counts": {
            "chamber_3a_f1_virgin_clocks": len(spells),
            "chamber_3a_f1_wsindy_law_counts": dict(spells_3a.get("wsindy_law_counts_f1") or {}),
            "chamber_3b6_virgin_quarterly_pairs": len(all_3b6),
            "chamber_3b6_wsindy_law_counts": dict(m3b6.get("wsindy_law_counts_3b6") or {}),
            "usa_stage2_benchmark_24_law_counts": usa_law_counts,
            "usa_stage2_3b6_law_counts": dict(usa_3b6.get("wsindy_law_counts_3b6") or {}),
            "usa_stage1_v12_18_law_counts": dict(
                sorted(
                    Counter(
                        str(((sp.get("gsjs") or {}).get("wsindy") or {}).get("selected_library", "NONE"))
                        for sp in (stage1_spells_3a.get("spells") or [])
                    ).items()
                )
            ),
            "total_hooke_recoveries_stage2_plus_usa": len(hooke_3a) + len(hooke_3b6) + len(usa_hooke_records),
            "total_nonlinear_recoveries_stage2_plus_usa": len(nl_3b6),
        },
        "chamber_3a_f1_hooke_clocks": hooke_3a,
        "chamber_3a_f1_regime_comparison": {
            "HOOKE_DAMPED_OR_COUPLED_2D": _group_stats_3a(hooke_3a),
            "OVERDAMPED_MARKOV_DRIFT_L0": _group_stats_3a(l0_3a),
            "SUBTHRESHOLD_N": _group_stats_3a(sub_3a),
        },
        "chamber_3a_f1_l0_clocks_compact": [
            {
                "country_iso3": r["country_iso3"],
                "family": r["family"],
                "n_obs": r["n_obs"],
                "p_gls_bc": r["p_gls_bc"],
                "selected_library": r["selected_library"],
                "selected_bic": r["selected_bic"],
                "linear_period_yr": r["linear_period_yr"],
                "bag_prob_complex": r["bag_prob_complex"],
                "winding_turns": r["winding_turns"],
                "jacobian_im_lambda_abs": r["jacobian_im_lambda_abs"],
            }
            for r in l0_3a
        ],
        "chamber_3b6_hooke_pairs": hooke_3b6,
        "chamber_3b6_nonlinear_pairs": nl_3b6,
        "chamber_3b6_l0_pairs_compact": [
            {
                "country_iso3": r["country_iso3"],
                "tensor_id": r["tensor_id"],
                "selected_library": r["selected_library"],
                "selected_bic": r["selected_bic"],
                "linear_period_yr": r["linear_period_yr"],
                "bag_prob_complex": r["bag_prob_complex"],
                "lz_trap_observed_xy": r["lz_trap_observed_xy"],
                "p_chirality_primary": r["p_chirality_primary"],
                "lz_smoothed_sensitivity": r["lz_smoothed_sensitivity"],
                "p_chirality_smoothed_sensitivity": r["p_chirality_smoothed_sensitivity"],
            }
            for r in l0_3b6
        ],
        "chamber_3b6_regime_comparison": {
            "NONLINEAR_DUFFING_OR_HOPF": _group_stats_3b6(nl_3b6),
            "HOOKE_DAMPED_OR_COUPLED_2D": _group_stats_3b6(hooke_3b6),
            "OVERDAMPED_MARKOV_DRIFT_L0": _group_stats_3b6(l0_3b6),
        },
        "cross_cadence_overlap_3a_vs_3b6": {
            "n_countries_in_both_3a_f1_and_3b6": len(cross_cadence_transitions),
            "n_f1_hooke_countries_also_in_3b6": sum(
                1 for r in cross_cadence_transitions if r["f1_regime"] == "HOOKE_DAMPED_OR_COUPLED_2D"
            ),
            "n_l0_in_f1_upgraded_to_hooke_or_nl_in_3b6": sum(
                1 for r in cross_cadence_transitions if r["upgraded_at_quarterly_cadence"]
            ),
            "upgraded_countries": [
                r["country_iso3"] for r in cross_cadence_transitions if r["upgraded_at_quarterly_cadence"]
            ],
            "records": cross_cadence_transitions,
        },
        "usa_mirror_and_stage1_v12": {
            "usa_hooke_records": usa_hooke_records,
            "usa_primary_f1_mirror": {
                "tensor_id": usa_pf1.get("tensor_id"),
                "family": usa_pf1.get("family"),
                "n_obs": usa_pf1.get("n_obs"),
                "span_yr": _r(usa_pf1.get("span_yr"), 4),
                "p_gls_bc": _r(usa_pf1.get("p_gls_bc"), 6),
                "estimated_period_yr": _r(usa_pf1.get("estimated_period_yr"), 4),
                "physical_law_regime": usa_pf1_ws.get("physical_law_regime"),
                "selected_library": usa_pf1_ws.get("selected_library"),
                "selected_bic": _r(usa_pf1_ws.get("selected_bic"), 4),
                "linear_period_yr": _r(usa_pf1_ws.get("linear_period_yr"), 4),
                "bag_prob_complex": _r(usa_pf1_ws.get("bag_prob_complex"), 4),
                "active_esindy_terms": list(usa_pf1_ws.get("active_esindy_terms") or []),
                "lz_trap_observed_xy": _r(usa_pf1_pg.get("lz_trap_observed_xy"), 5),
                "winding_turns": _r(usa_pf1_pg.get("winding_turns"), 4),
                "jacobian_im_lambda_abs": _r(usa_pf1_pg.get("jacobian_im_lambda_abs"), 5),
            },
            "usa_high_bag_l0_conjugate_pairs": usa_high_bag_l0_conjugate,
            "usa_3b6_records": [
                _extract_3b6_pair(r, "EAD_DYAD_APPROVAL_QUARTERLY")
                for r in (usa_3b6.get("ead_dyad_records") or [])
            ]
            + [
                _extract_3b6_pair(r, str(r.get("family", "USA_EXEC_APPROVAL_QUARTERLY")))
                for r in (usa_3b6.get("exec_approval_records") or [])
            ],
        },
        "physical_synthesis_diagnosis": {
            "where_hooke_or_2d_thermostat_emerges": (
                "Damped 2nd-order Hooke / coupled 2D thermostat dynamics emerge in two sharply delineated regimes: "
                "(1) Five F1 cabinet-supply clocks (NOR, NZL, IRL, GRC, DOM; 5/26 = 19.2% of N>=12 clocks) where "
                "causal one-step BIC strictly beats 1D Ornstein-Uhlenbeck (all 5 have selected_bic in [-2.2958, -0.5486] "
                "vs [0.0000, +0.2503] for all 21 L0 clocks), featuring shorter inertial periods (median T_ODE=20.67 yr vs "
                "29.15 yr) and >2x stronger phase-space rotation (median jacobian_im_lambda_abs=0.3304 vs 0.1548; "
                "winding_turns=2.549 vs 1.296), anchored by NOR — the sole globally BH-FDR-confirmed cycle (p=0.003, q=0.027); "
                "(2) Seven quarterly 2D approval-stock conjugate pairs in 3B.6 (6 L1_LINEAR: DEU, ESP, GBR, PRT, SLV, URY; "
                "1 L2_QUAD: CHE; 7/23 = 30.4%), which separate cleanly from the 16 L0_OU_DIAG pairs by >3x chirality "
                "(|L_z| median 0.3846 for Hooke and 0.6123 p=0.02 for CHE vs 0.1267 for L0) and >2x complex-eigenvalue "
                "stability (bag_prob_complex median 0.9416 and 1.0000 vs 0.4416); and "
                "(3) USA_ANES_PARTY_AFFECT_LIKES (L1_DAMPED_2ND, T_ODE=12.74 yr, selected_bic=-4.2773), reproduced bit-for-bit "
                "between Stage 1 v1.2 and Stage 2 v2.0.4."
            ),
            "why_l0_markov_drift_dominates_elsewhere": (
                "Overdamped 1st-order Markov drift (L0) dominates 21/33 (63.6%) of F1 clocks, 16/23 (69.6%) of 3B.6 pairs, "
                "and 22/24 (91.7%) of USA benchmark tensors for three distinct dynamical and statistical reasons: "
                "(a) Cadence aliasing: all 5 countries appearing in both F1 and 3B.6 with Hooke/Nonlinear dynamics (CHE, DEU, "
                "ESP, GBR, PRT) collapse to L0_OU1D at 3-4 yr electoral cadence yet reveal coupled 2D linear/quadratic "
                "restoring dynamics at quarterly resolution (N_eff=58-132); "
                "(b) Weak off-diagonal restoring torque under exogenous shock dominance: in 2D conjugate space, 4/16 L0 pairs "
                "(ARG, AUS, COL, ECU) yield strictly real overdamped eigenvalues (im_lambda=0), while even high-bag_prob_complex "
                "L0 pairs (FRA, MEX, CHL; USA_THERMOSTAT_BIENNIAL, USA_MOOD_QUARTERLY) fail the shared-N_eff BIC parsimony "
                "hurdle because exogenous shocks swamp weak inertial curvature; and "
                "(c) Methodological distinction in 1D scalar mode: weak-form integration-by-parts naturally yields negative "
                "unpruned spring coefficients (making bag_prob_complex ~ 0.93-1.00 even on L0_OU1D clocks), so genuine "
                "2nd-order Hooke recovery in 1D requires strictly negative causal predictive BIC gain over 1st-order OU."
            ),
            "sole_nonlinear_law_caveat_che": (
                "CHE_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1 is the sole NONLINEAR_DUFFING_OR_HOPF (L2_QUAD) detection across all "
                "48 countries (T_ODE=17.5396 yr, bag_prob_complex=1.0, L_z=+0.61226 p=0.02 unsmoothed, +0.60851 p=0.02 smoothed). "
                "However, it remains strictly exploratory (AutoDowngradeTo3B under N10_v2 FPR=0.052, Tipo B dyad-ratios) and "
                "faces an institutional rival explanation: Switzerland's permanent Magic Formula (Zauberformel) grand coalition "
                "compresses executive ideological stock variance, potentially inflating normalized quadratic cross-terms."
            ),
        },
    }


# ---------------------------------------------------------------------------
# Section 2: 3B.4 Break-Wave Asymmetry (Tipo A vs Tipo B — Little & Meng 2024)
# ---------------------------------------------------------------------------

def build_break_asymmetry_section(
    scan_3b: Mapping[str, Any],
    usa_3a: Mapping[str, Any],
) -> Dict[str, Any]:
    brks = list(scan_3b.get("module_3b4_pelt_bic_breaks") or [])
    waves = dict(scan_3b.get("module_3b4_wave_summary") or {})
    recs_3b2 = list((scan_3b.get("module_3b2_institutional_friction") or {}).get("records") or [])
    vel_3b5 = list(scan_3b.get("module_3b5_velocity_mad_shocks") or [])

    # Derive family -> causal_class strictly from sealed JSONs (3B.4 + 3B.5 + USA Q6 Tipo A mirror)
    fam_cc: Dict[str, str] = {}
    for b in brks:
        fam_cc[str(b["family"])] = str(b["causal_class"]).strip().upper()
    for s in vel_3b5:
        fam_cc[str(s["family"])] = str(s["causal_class"]).strip().upper()
    for srec in ((usa_3a.get("q6_v204_seismograph_mirror") or {}).get("sensor_records") or []):
        fam_cc[str(srec["family"])] = "A"

    # Total virgin RC series scanned in 3B (3B.2 checks all 345 virgin RC tensors with n_obs >= 8)
    fam_total_series = Counter(str(r["family"]) for r in recs_3b2)
    for fam in fam_total_series:
        if fam not in fam_cc:
            raise ValueError(f"Unable to determine causal_class from sealed JSONs for family '{fam}'")

    brk_series_by_fam = Counter(str(b["family"]) for b in brks)
    brk_events_by_fam: Counter[str] = Counter()
    brk_events_by_fam_win: Dict[str, Counter[str]] = defaultdict(Counter)
    event_years_all: Counter[int] = Counter()
    event_years_a: Counter[int] = Counter()
    event_years_b: Counter[int] = Counter()
    event_years_b_vdem: Counter[int] = Counter()

    for b in brks:
        fam = str(b["family"])
        cc = str(b["causal_class"]).strip().upper()
        yrs_raw = b.get("pelt_multi_break_years") or (
            [int(round(float(b["break_year"])))] if b.get("break_year") is not None else []
        )
        yrs = sorted({int(round(float(y))) for y in yrs_raw if y is not None})
        brk_events_by_fam[fam] += len(yrs)
        for y in yrs:
            win = _year_to_break_window(y)
            brk_events_by_fam_win[fam][win] += 1
            event_years_all[y] += 1
            if cc == "A":
                event_years_a[y] += 1
            else:
                event_years_b[y] += 1
                if fam in {"VDEM_INST", "VDEM_IDEOL", "INST_EROSION_ANNUAL"}:
                    event_years_b_vdem[y] += 1

    n_ser_a = sum(cnt for f, cnt in fam_total_series.items() if fam_cc[f] == "A")
    n_ser_b = sum(cnt for f, cnt in fam_total_series.items() if fam_cc[f] == "B")
    n_brk_ser_a = sum(cnt for f, cnt in brk_series_by_fam.items() if fam_cc[f] == "A")
    n_brk_ser_b = sum(cnt for f, cnt in brk_series_by_fam.items() if fam_cc[f] == "B")
    n_ev_a = sum(cnt for f, cnt in brk_events_by_fam.items() if fam_cc[f] == "A")
    n_ev_b = sum(cnt for f, cnt in brk_events_by_fam.items() if fam_cc[f] == "B")

    rate_a = n_ev_a / max(n_ser_a, 1)
    rate_b = n_ev_b / max(n_ser_b, 1)
    prev_a = n_brk_ser_a / max(n_ser_a, 1)
    prev_b = n_brk_ser_b / max(n_ser_b, 1)

    # Window-by-window Little & Meng normalized comparison
    window_rows: List[Dict[str, Any]] = []
    tipo_a_wins = dict(waves.get("tipo_a_counts") or {})
    tipo_b_wins = dict(waves.get("tipo_b_counts") or {})
    esp_cis_wins = brk_events_by_fam_win["ESP_CIS_SYMPATHY_QUARTERLY"]
    for win in BREAK_WINDOWS:
        ca = int(tipo_a_wins.get(win, 0))
        cb = int(tipo_b_wins.get(win, 0))
        ca_electoral = ca - int(esp_cis_wins.get(win, 0))
        ra_per100 = 100.0 * ca / max(n_ser_a, 1)
        rb_per100 = 100.0 * cb / max(n_ser_b, 1)
        ratio_norm = (rb_per100 / ra_per100) if ra_per100 > 0 else None
        window_rows.append(
            {
                "window": win,
                "tipo_a_events": ca,
                "tipo_a_electoral_only_events": ca_electoral,
                "tipo_a_esp_cis_quarterly_events": int(esp_cis_wins.get(win, 0)),
                "tipo_b_events": cb,
                "total_events": ca + cb,
                "tipo_a_events_per_100_series": round(ra_per100, 3),
                "tipo_b_events_per_100_series": round(rb_per100, 3),
                "normalized_rate_ratio_b_over_a": _r(ratio_norm, 3),
                "tipo_b_share_of_window_events": round(cb / max(ca + cb, 1), 4),
            }
        )

    # Family breakdown & matched-cadence decomposition
    family_table: List[Dict[str, Any]] = []
    cadence_buckets: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for fam in sorted(fam_total_series.keys()):
        cc = fam_cc[fam]
        cad = FAMILY_CADENCE.get(fam, "other")
        nt = int(fam_total_series[fam])
        nb = int(brk_series_by_fam[fam])
        ne = int(brk_events_by_fam[fam])
        family_table.append(
            {
                "family": fam,
                "causal_class": cc,
                "cadence": cad,
                "n_series_in_3b": nt,
                "n_series_with_breaks": nb,
                "break_prevalence_pct": round(100.0 * nb / max(nt, 1), 2),
                "n_break_events": ne,
                "events_per_series": round(ne / max(nt, 1), 4),
                "events_per_breaking_series": round(ne / nb, 3) if nb > 0 else 0.0,
                "events_by_window": {w: int(brk_events_by_fam_win[fam][w]) for w in BREAK_WINDOWS},
            }
        )
        key = (cad, cc)
        bkt = cadence_buckets.setdefault(
            key,
            {
                "cadence": cad,
                "causal_class": cc,
                "families": [],
                "n_series_in_3b": 0,
                "n_series_with_breaks": 0,
                "n_break_events": 0,
                "events_by_window": {w: 0 for w in BREAK_WINDOWS},
            },
        )
        bkt["families"].append(fam)
        bkt["n_series_in_3b"] += nt
        bkt["n_series_with_breaks"] += nb
        bkt["n_break_events"] += ne
        for w in BREAK_WINDOWS:
            bkt["events_by_window"][w] += int(brk_events_by_fam_win[fam][w])

    cadence_summary: List[Dict[str, Any]] = []
    for key in sorted(cadence_buckets.keys()):
        bkt = cadence_buckets[key]
        nt = bkt["n_series_in_3b"]
        nb = bkt["n_series_with_breaks"]
        ne = bkt["n_break_events"]
        cadence_summary.append(
            {
                **bkt,
                "break_prevalence_pct": round(100.0 * nb / max(nt, 1), 2),
                "events_per_series": round(ne / max(nt, 1), 4),
                "events_per_breaking_series": round(ne / nb, 3) if nb > 0 else 0.0,
            }
        )

    tipo_a_break_series = sorted(
        [
            {
                "country_iso3": b["country_iso3"],
                "tensor_id": b["tensor_id"],
                "family": b["family"],
                "break_year": _r(b.get("break_year"), 4),
                "delta_bic": _r(b.get("delta_bic"), 4),
                "pelt_multi_break_years": list(b.get("pelt_multi_break_years") or []),
                "n_events": len(b.get("pelt_multi_break_years") or []),
                "epistemic_label": EMERGENT_LABEL,
            }
            for b in brks
            if str(b.get("causal_class", "")).upper() == "A"
        ],
        key=lambda r: (-int(r["n_events"]), str(r["country_iso3"])),
    )

    # USA mirror 3B.4 summary
    u_waves = dict((scan_3b.get("usa_benchmark_3b_mirror") or {}).get("module_3b4_wave_summary") or {})
    u_brks = list((scan_3b.get("usa_benchmark_3b_mirror") or {}).get("module_3b4_pelt_bic_breaks") or [])
    u_a_events = sum(int(v) for v in (u_waves.get("tipo_a_counts") or {}).values())
    u_b_events = sum(int(v) for v in (u_waves.get("tipo_b_counts") or {}).values())

    return {
        "epistemic_label": EMERGENT_LABEL,
        "headline_asymmetry": {
            "total_virgin_rc_series_in_3b": len(recs_3b2),
            "tipo_a_series_total": n_ser_a,
            "tipo_b_series_total": n_ser_b,
            "tipo_a_series_with_breaks": n_brk_ser_a,
            "tipo_b_series_with_breaks": n_brk_ser_b,
            "tipo_a_break_prevalence_pct": round(100.0 * prev_a, 2),
            "tipo_b_break_prevalence_pct": round(100.0 * prev_b, 2),
            "prevalence_ratio_b_over_a": round(prev_b / max(prev_a, 1e-9), 3),
            "tipo_a_break_events": n_ev_a,
            "tipo_b_break_events": n_ev_b,
            "total_break_events": n_ev_a + n_ev_b,
            "raw_event_ratio_b_over_a": round(n_ev_b / max(n_ev_a, 1), 3),
            "tipo_a_events_per_series": round(rate_a, 4),
            "tipo_b_events_per_series": round(rate_b, 4),
            "series_normalized_event_rate_ratio_b_over_a": round(rate_b / max(rate_a, 1e-9), 3),
            "tipo_a_events_per_breaking_series": round(n_ev_a / max(n_brk_ser_a, 1), 3),
            "tipo_b_events_per_breaking_series": round(n_ev_b / max(n_brk_ser_b, 1), 3),
            "tipo_a_electoral_only_series": n_ser_a - 1,
            "tipo_a_electoral_only_events": n_ev_a - int(brk_events_by_fam["ESP_CIS_SYMPATHY_QUARTERLY"]),
            "tipo_a_electoral_only_events_per_series": round(
                (n_ev_a - int(brk_events_by_fam["ESP_CIS_SYMPATHY_QUARTERLY"])) / max(n_ser_a - 1, 1), 4
            ),
            "vdem_annual_share_of_all_861_events": round(
                (
                    brk_events_by_fam["VDEM_INST"]
                    + brk_events_by_fam["VDEM_IDEOL"]
                    + brk_events_by_fam["INST_EROSION_ANNUAL"]
                )
                / max(n_ev_a + n_ev_b, 1),
                4,
            ),
        },
        "window_by_window_little_meng_test": window_rows,
        "cadence_controlled_decomposition": cadence_summary,
        "family_breakdown": family_table,
        "all_tipo_a_break_series": tipo_a_break_series,
        "top_15_peak_break_years": [
            {
                "year": int(yr),
                "total_events": int(cnt),
                "tipo_a_events": int(event_years_a[yr]),
                "tipo_b_events": int(event_years_b[yr]),
                "tipo_b_vdem_events": int(event_years_b_vdem[yr]),
            }
            for yr, cnt in sorted(event_years_all.items(), key=lambda kv: (-kv[1], kv[0]))[:15]
        ],
        "usa_mirror_3b4_summary": {
            "n_series_with_breaks": len(u_brks),
            "n_total_break_events": int(u_waves.get("n_total_break_events", 0)),
            "tipo_a_series_with_breaks": sum(1 for b in u_brks if str(b.get("causal_class")).upper() == "A"),
            "tipo_b_series_with_breaks": sum(1 for b in u_brks if str(b.get("causal_class")).upper() != "A"),
            "tipo_a_events": u_a_events,
            "tipo_b_events": u_b_events,
            "tipo_a_counts": dict(u_waves.get("tipo_a_counts") or {}),
            "tipo_b_counts": dict(u_waves.get("tipo_b_counts") or {}),
        },
        "little_meng_2024_quantitative_verdict": (
            "Two-part decomposition: (1) The raw 841 vs 20 (42.05x) and series-normalized 3.210 vs 0.241 (13.32x) "
            "asymmetry is strongly confounded by sampling cadence and series length N: in matched electoral cadence, "
            "Tipo B V-Party (5/87 = 5.75% breaking, 0.057 events/series) actually breaks NO MORE OFTEN than Tipo A "
            "electoral series (5/82 = 6.10%, 0.110 events/series), while 666/861 (77.35%) of all breaks originate from "
            "151 long-horizon annual V-Dem series (N~100-126) where PELT-BIC has vastly greater structural-break power "
            "than on N=10-30 election clocks. (2) However, even accounting for cadence, the 2016-2026 window displays "
            "a stark empirical divergence consistent with Little & Meng (2024): 116 Tipo B breaks (2020 is the #1 "
            "single break year globally with 38 breaks, 32 in V-Dem) and 33/33 (100%) Tipo B level anomalies in 2024-2025, "
            "versus 0 structural breaks across all 82 electoral Tipo A series in 2016-2026 (all 3 Tipo A breaks in "
            "2016-2026 come solely from quarterly ESP_CIS_SYMPATHY_QUARTERLY)."
        ),
    }


# ---------------------------------------------------------------------------
# Section 3: 3B.3 Subspace Rotation (rile vs galtan, 23 MARPOR + USA)
# ---------------------------------------------------------------------------

def build_subspace_rotation_section(scan_3b: Mapping[str, Any]) -> Dict[str, Any]:
    m3b3 = scan_3b.get("module_3b3_subspace_rotation_and_local_cycles") or {}
    u3b3 = (scan_3b.get("usa_benchmark_3b_mirror") or {}).get("module_3b3_subspace_rotation_and_local_cycles") or {}

    virgin_recs = list(m3b3.get("subspace_rotation_records") or [])
    usa_recs = list(u3b3.get("subspace_rotation_records") or [])

    def _enrich_rot(r: Mapping[str, Any], is_usa: bool) -> Dict[str, Any]:
        mean_sh = float(r["mean_galtan_share"])
        post_sh = float(r["post_2008_mean_galtan_share"]) if r.get("post_2008_mean_galtan_share") is not None else None
        slope = float(r["galtan_share_slope_per_yr"])
        delta_post = round(post_sh - mean_sh, 5) if post_sh is not None else None
        return {
            "country_iso3": r["country_iso3"],
            "tensor_id": r["tensor_id"],
            "is_usa_benchmark": is_usa,
            "n_obs": int(r["n_obs"]),
            "n_obs_post_2008": int(r["n_obs_post_2008"]),
            "mean_rile_spread": _r(r["mean_rile_spread"], 5),
            "mean_galtan_spread": _r(r["mean_galtan_spread"], 5),
            "mean_galtan_share": _r(mean_sh, 5),
            "post_2008_mean_galtan_share": _r(post_sh, 5),
            "delta_post_2008_minus_full_share": delta_post,
            "galtan_share_slope_per_yr": _r(slope, 6),
            "galtan_share_slope_per_decade": round(slope * 10.0, 5),
            "cultural_exceeds_economic_post_2008": r.get("cultural_exceeds_economic_post_2008"),
            "epistemic_label": EMERGENT_LABEL,
        }

    enriched_virgin = [_enrich_rot(r, False) for r in virgin_recs]
    enriched_usa = [_enrich_rot(r, True) for r in usa_recs]
    all_24 = enriched_virgin + enriched_usa

    ranked_by_slope = sorted(
        all_24,
        key=lambda r: (-float(r["galtan_share_slope_per_yr"]), str(r["country_iso3"])),
    )
    ranked_by_post08 = sorted(
        all_24,
        key=lambda r: (
            -(float(r["post_2008_mean_galtan_share"]) if r["post_2008_mean_galtan_share"] is not None else -1.0),
            str(r["country_iso3"]),
        ),
    )

    cult_dom = [r for r in enriched_virgin if r["cultural_exceeds_economic_post_2008"] is True]
    pos_slope_virgin = sum(1 for r in enriched_virgin if float(r["galtan_share_slope_per_yr"]) > 0.0)
    neg_slope_rows = [r for r in all_24 if float(r["galtan_share_slope_per_yr"]) < 0.0]

    return {
        "epistemic_label": EMERGENT_LABEL,
        "summary_stats": {
            "n_virgin_party_poles_marpor": len(enriched_virgin),
            "n_usa_benchmark": len(enriched_usa),
            "n_cultural_exceeds_economic_post_2008_virgin": len(cult_dom),
            "cultural_dominant_countries_virgin": sorted(r["country_iso3"] for r in cult_dom),
            "n_positive_secular_cultural_slope_virgin": pos_slope_virgin,
            "pct_positive_secular_cultural_slope_virgin": round(
                100.0 * pos_slope_virgin / max(len(enriched_virgin), 1), 2
            ),
            "n_positive_secular_cultural_slope_all_24": sum(
                1 for r in all_24 if float(r["galtan_share_slope_per_yr"]) > 0.0
            ),
            "negative_slope_countries": [r["country_iso3"] for r in neg_slope_rows],
            "virgin_mean_galtan_share_stats": _stats_summary([r["mean_galtan_share"] for r in enriched_virgin], 5),
            "virgin_post_2008_galtan_share_stats": _stats_summary(
                [r["post_2008_mean_galtan_share"] for r in enriched_virgin], 5
            ),
            "virgin_slope_per_yr_stats": _stats_summary(
                [r["galtan_share_slope_per_yr"] for r in enriched_virgin], 6
            ),
        },
        "cultural_dominant_post_2008_detail": {
            "records": sorted(cult_dom, key=lambda r: str(r["country_iso3"])),
            "nld_vs_mex_asymmetry_note": (
                "NLD is the sole unambiguous cultural-majority rotation (post_2008_mean_galtan_share=0.54517, "
                "jump +0.23610 over full-history mean 0.30907, steep secular slope +0.005157/yr). MEX also triggers "
                "cultural_exceeds_economic_post_2008=True because mean(galtan_spread_post2008) > mean(rile_spread_post2008) "
                "across its 4 post-2008 elections, even though its election-by-election mean share is 0.48128 < 0.50 "
                "(a Jensen's-inequality ratio-of-means vs mean-of-ratios divergence) and its full-period slope is slightly "
                "negative (-0.000582/yr). AUT sits immediately below threshold (0.49113, slope +0.006181/yr), while NZL "
                "exhibits the steepest global cultural slope (+0.006645/yr, +0.06645/decade, jumping +0.18799 to 0.46665)."
            ),
        },
        "usa_benchmark_rotation": enriched_usa[0] if enriched_usa else None,
        "ranked_by_secular_cultural_slope_all_24": ranked_by_slope,
        "ranked_by_post_2008_share_all_24": ranked_by_post08,
    }


# ---------------------------------------------------------------------------
# Section 4: 3B.5 Shocks, 3B.1 Cross-Couplings, 3B.2 Institutional Friction
# ---------------------------------------------------------------------------

def build_shocks_couplings_friction_section(scan_3b: Mapping[str, Any]) -> Dict[str, Any]:
    # --- 3B.5 Level anomalies (|z| >= 2.5) ---
    lvl_v = list(scan_3b.get("module_3b5_z25_anomalies") or [])
    vel_v = list(scan_3b.get("module_3b5_velocity_mad_shocks") or [])
    u_mirror = scan_3b.get("usa_benchmark_3b_mirror") or {}
    lvl_u = list(u_mirror.get("module_3b5_z25_anomalies") or [])
    vel_u = list(u_mirror.get("module_3b5_velocity_mad_shocks") or [])

    # Build family -> causal_class map from 3B.4 + 3B.5 velocity
    fam_cc: Dict[str, str] = {}
    for b in (scan_3b.get("module_3b4_pelt_bic_breaks") or []):
        fam_cc[str(b["family"])] = str(b["causal_class"]).strip().upper()
    for s in vel_v:
        fam_cc[str(s["family"])] = str(s["causal_class"]).strip().upper()
    fam_cc.setdefault("GARZIA_AFFECT_ELECTION", "A")
    fam_cc.setdefault("PARTY_POLES_MARPOR", "A")

    lvl_sorted = sorted(
        lvl_v,
        key=lambda r: (-abs(float(r["z_score"])), str(r["country_iso3"]), int(r["year_ref"]), str(r["tensor_id"])),
    )
    vel_sorted = sorted(
        vel_v,
        key=lambda r: (-float(r["abs_z_vel_mad"]), str(r["country_iso3"]), int(r["year_ref"]), str(r["tensor_id"])),
    )

    lvl_tipo_a = [r for r in lvl_sorted if fam_cc.get(str(r["family"]), "B") == "A"]
    vel_tipo_a = [r for r in vel_sorted if str(r.get("causal_class", "")).upper() == "A"]
    lvl_2024_2025 = [r for r in lvl_sorted if int(r["year_ref"]) in (2024, 2025)]

    # --- 3B.1 Cross-couplings (tautological vs genuinely independent cross-dataset) ---
    m3b1 = scan_3b.get("module_3b1_cross_couplings") or {}
    sig_3b1 = list(m3b1.get("significant_screened") or [])
    u3b1 = u_mirror.get("module_3b1_cross_couplings") or {}

    cat_counts: Counter[str] = Counter()
    independent_couplings: List[Dict[str, Any]] = []
    for rec in sig_3b1:
        part_a, part_b = str(rec["pair_id"]).split("__X__")
        _, fam_a, tid_a = part_a.split(":")
        _, fam_b, tid_b = part_b.split(":")
        fs = frozenset((fam_a, fam_b))
        if fs in EXACT_SHARED_BACKBONE_PAIRS:
            cat = "EXACT_SHARED_CHANNEL_OR_VDEM_INST_EROSION"
        elif (
            (fam_a.startswith("VPARTY") and fam_b.startswith("VPARTY"))
            or (fam_a.startswith("VDEM") and fam_b.startswith("VDEM"))
            or (fam_a.startswith("MARPOR") and fam_b.startswith("MARPOR"))
        ):
            cat = "SAME_DATASET_DIFF_CONSTRUCT"
        elif ("VDEM" in fam_a or "INST_EROSION" in fam_a or "VPARTY" in fam_a) and (
            "VDEM" in fam_b or "INST_EROSION" in fam_b or "VPARTY" in fam_b
        ):
            cat = "VDEM_ECOSYSTEM_CROSS_FAMILY"
        elif ("MARPOR" in fam_a or "GARZIA" in fam_a) and ("MARPOR" in fam_b or "GARZIA" in fam_b):
            cat = "MARPOR_ECOSYSTEM_CROSS_FAMILY"
        else:
            cat = "INDEPENDENT_CROSS_DATASET"
            independent_couplings.append(
                {
                    "country_iso3": rec["country_iso3"],
                    "family_a": fam_a,
                    "family_b": fam_b,
                    "tensor_a": tid_a,
                    "tensor_b": tid_b,
                    "n_common_years": int(rec["n_common_years"]),
                    "max_abs_ccf": _r(rec["max_abs_ccf"], 5),
                    "max_gaussian_copula_mi_nats": _r(rec["max_gaussian_copula_mi_nats"], 5),
                    "p_exploratory": _r(rec["p_exploratory"], 6),
                    "q_exploratory": _r(rec["q_exploratory"], 6),
                    "epistemic_label": EMERGENT_LABEL,
                }
            )
        cat_counts[cat] += 1

    independent_couplings.sort(
        key=lambda r: (-float(r["max_abs_ccf"]), -float(r["max_gaussian_copula_mi_nats"]), str(r["country_iso3"]))
    )

    # --- 3B.2 Institutional friction (speed_ratio_friction_over_unified) ---
    m3b2 = scan_3b.get("module_3b2_institutional_friction") or {}
    recs_3b2 = list(m3b2.get("records") or [])
    ok_3b2 = [r for r in recs_3b2 if r.get("status") == "OK" and r.get("speed_ratio_friction_over_unified") is not None]
    insuf_3b2 = [r for r in recs_3b2 if r.get("status") != "OK"]
    ok_sorted = sorted(
        ok_3b2,
        key=lambda r: (-float(r["speed_ratio_friction_over_unified"]), str(r["country_iso3"]), str(r["tensor_id"])),
    )

    by_fam_3b2: Dict[str, List[float]] = defaultdict(list)
    by_iso_3b2: Dict[str, List[float]] = defaultdict(list)
    for r in ok_3b2:
        rv = float(r["speed_ratio_friction_over_unified"])
        by_fam_3b2[str(r["family"])].append(rv)
        by_iso_3b2[str(r["country_iso3"])].append(rv)

    fam_friction_summary = [
        {
            "family": fam,
            "causal_class": fam_cc.get(fam, "B"),
            "n_ok": len(vals),
            "median_ratio": round(statistics.median(vals), 5),
            "mean_ratio": round(sum(vals) / len(vals), 5),
            "min_ratio": round(min(vals), 5),
            "max_ratio": round(max(vals), 5),
            "frac_gt_1": round(sum(1 for v in vals if v > 1.0) / len(vals), 4),
        }
        for fam, vals in sorted(by_fam_3b2.items(), key=lambda kv: (-statistics.median(kv[1]), kv[0]))
    ]

    iso_friction_summary = [
        {
            "country_iso3": iso,
            "n_ok": len(vals),
            "median_ratio": round(statistics.median(vals), 5),
            "mean_ratio": round(sum(vals) / len(vals), 5),
            "n_gt_1": sum(1 for v in vals if v > 1.0),
        }
        for iso, vals in sorted(by_iso_3b2.items(), key=lambda kv: (-statistics.median(kv[1]), kv[0]))
    ]

    u_recs_3b2 = list((u_mirror.get("module_3b2_institutional_friction") or {}).get("records") or [])
    u_ok_3b2 = [
        r for r in u_recs_3b2 if r.get("status") == "OK" and r.get("speed_ratio_friction_over_unified") is not None
    ]
    u_ratios = [float(r["speed_ratio_friction_over_unified"]) for r in u_ok_3b2]

    return {
        "epistemic_label": EMERGENT_LABEL,
        "module_3b5_level_anomalies": {
            "n_total_virgin": len(lvl_v),
            "n_tipo_a_virgin": len(lvl_tipo_a),
            "n_tipo_b_virgin": len(lvl_v) - len(lvl_tipo_a),
            "n_2024_2025_virgin": len(lvl_2024_2025),
            "n_2024_2025_tipo_a_virgin": sum(
                1 for r in lvl_2024_2025 if fam_cc.get(str(r["family"]), "B") == "A"
            ),
            "by_era": dict(sorted(Counter(_year_to_historical_era(int(r["year_ref"])) for r in lvl_v).items())),
            "top_10_years": [
                {"year": int(y), "count": int(c)}
                for y, c in sorted(Counter(int(r["year_ref"]) for r in lvl_v).items(), key=lambda kv: (-kv[1], kv[0]))[:10]
            ],
            "by_family": dict(sorted(Counter(str(r["family"]) for r in lvl_v).items(), key=lambda kv: (-kv[1], kv[0]))),
            "top_20_global": lvl_sorted[:20],
            "all_15_tipo_a": lvl_tipo_a,
            "usa_mirror_count": len(lvl_u),
            "usa_mirror_top_5": sorted(lvl_u, key=lambda r: (-abs(float(r["z_score"])), int(r["year_ref"])))[:5],
        },
        "module_3b5_velocity_mad_shocks": {
            "n_total_virgin": len(vel_v),
            "n_tipo_a_virgin": len(vel_tipo_a),
            "n_tipo_b_virgin": len(vel_v) - len(vel_tipo_a),
            "by_era": dict(sorted(Counter(_year_to_historical_era(int(r["year_ref"])) for r in vel_v).items())),
            "top_10_years": [
                {"year": int(y), "count": int(c)}
                for y, c in sorted(Counter(int(r["year_ref"]) for r in vel_v).items(), key=lambda kv: (-kv[1], kv[0]))[:10]
            ],
            "by_family": dict(sorted(Counter(str(r["family"]) for r in vel_v).items(), key=lambda kv: (-kv[1], kv[0]))),
            "top_20_global": vel_sorted[:20],
            "all_14_tipo_a": vel_tipo_a,
            "usa_mirror_count": len(vel_u),
            "usa_mirror_top_5": sorted(vel_u, key=lambda r: (-float(r["abs_z_vel_mad"]), int(r["year_ref"])))[:5],
        },
        "module_3b1_cross_couplings": {
            "n_pairs_evaluated_virgin": int(m3b1.get("n_pairs_evaluated", 0)),
            "n_significant_screened_q010": len(sig_3b1),
            "ecosystem_category_counts": dict(sorted(cat_counts.items())),
            "shared_ecosystem_share_pct": round(
                100.0 * (len(sig_3b1) - len(independent_couplings)) / max(len(sig_3b1), 1), 2
            ),
            "n_independent_cross_dataset_couplings": len(independent_couplings),
            "independent_cross_dataset_countries": sorted({str(r["country_iso3"]) for r in independent_couplings}),
            "all_independent_cross_dataset_couplings": independent_couplings,
            "usa_mirror": {
                "n_pairs_evaluated": int(u3b1.get("n_pairs_evaluated", 0)),
                "n_significant_screened": len(u3b1.get("significant_screened") or []),
                "descriptive_top_5": list(u3b1.get("descriptive_top_5") or []),
            },
        },
        "module_3b2_institutional_friction": {
            "n_series_checked_virgin": len(recs_3b2),
            "n_ok_virgin": len(ok_3b2),
            "n_insufficient_null_virgin": len(insuf_3b2),
            "n_ratio_gt_1": sum(1 for r in ok_3b2 if float(r["speed_ratio_friction_over_unified"]) > 1.0),
            "pct_ratio_gt_1": round(
                100.0 * sum(1 for r in ok_3b2 if float(r["speed_ratio_friction_over_unified"]) > 1.0) / max(len(ok_3b2), 1),
                2,
            ),
            "ratio_stats_virgin": _stats_summary([r["speed_ratio_friction_over_unified"] for r in ok_3b2], 5),
            "top_12_highest_friction_amplifiers": ok_sorted[:12],
            "top_10_lowest_friction_dampers": list(reversed(ok_sorted[-10:])),
            "by_family_summary": fam_friction_summary,
            "by_country_summary": iso_friction_summary,
            "usa_mirror": {
                "n_series_checked": len(u_recs_3b2),
                "n_ok": len(u_ok_3b2),
                "n_ratio_gt_1": sum(1 for v in u_ratios if v > 1.0),
                "pct_ratio_gt_1": round(100.0 * sum(1 for v in u_ratios if v > 1.0) / max(len(u_ratios), 1), 2),
                "ratio_stats": _stats_summary(u_ratios, 5),
                "top_5_highest": sorted(
                    u_ok_3b2, key=lambda r: (-float(r["speed_ratio_friction_over_unified"]), str(r["tensor_id"]))
                )[:5],
                "top_5_lowest": sorted(
                    u_ok_3b2, key=lambda r: (float(r["speed_ratio_friction_over_unified"]), str(r["tensor_id"]))
                )[:5],
            },
        },
    }


# ---------------------------------------------------------------------------
# Section 5: Cross-Country Clusters & Unknown Unknowns
# ---------------------------------------------------------------------------

def build_clusters_section(
    sec1: Mapping[str, Any],
    sec2: Mapping[str, Any],
    sec3: Mapping[str, Any],
    sec4: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    return [
        {
            "cluster_id": "CLUSTER_1_CADENCE_UNLOCKING_OF_HOOKE_PHYSICS",
            "title": "Quarterly Cadence Unlocks Coupled 2D Hooke/Nonlinear Physics Hidden at Electoral Cadence",
            "epistemic_label": EMERGENT_LABEL,
            "countries": sec1["cross_cadence_overlap_3a_vs_3b6"]["upgraded_countries"],
            "finding": (
                "All 5 countries present in both 3A F1 and 3B.6 that recover coupled 2D dynamics in 3B.6 "
                "(CHE, DEU, ESP, GBR, PRT) appear as OVERDAMPED_MARKOV_DRIFT_L0 (L0_OU1D) at 3-4 yr electoral "
                "cadence (N=13-21) yet resolve into L1_LINEAR Hooke (DEU, ESP, GBR, PRT) or L2_QUAD nonlinear "
                "(CHE, L_z=+0.61226, p=0.02) at quarterly approval-stock resolution (N_eff=58-132). Conversely, "
                "the 5 F1 Hooke supply clocks (NOR, NZL, IRL, GRC, DOM) have no EAD quarterly counterpart in 3B.6."
            ),
        },
        {
            "cluster_id": "CLUSTER_2_CHIRAL_POLARITY_BIFURCATION_3B6",
            "title": "Opposite-Sign Chirality Bifurcation Among 3B.6 Coupled 2D Thermostats",
            "epistemic_label": EMERGENT_LABEL,
            "countries": ["CHE", "PRT", "URY", "SLV", "DEU", "ESP", "GBR"],
            "finding": (
                "Among the 7 Hooke/Nonlinear quarterly approval-stock pairs in 3B.6, five (CHE +0.61226, PRT +0.42939, "
                "URY +0.41378, SLV +0.41029, DEU +0.35886) rotate counterclockwise (L_z > 0, canonical Mueller-Wlezien "
                "honeymoon-erosion -> alternation -> stock-shift loop), whereas two (ESP -0.35167, GBR -0.18586; plus "
                "L0 near-miss FRA -0.45669, p_smoothed=0.05) rotate clockwise (L_z < 0), signaling inverted lead-lag "
                "under prolonged multi-term incumbencies and re-election rallies."
            ),
        },
        {
            "cluster_id": "CLUSTER_3_FIVE_SYNCHRONIZED_GLOBAL_SHOCK_WAVES",
            "title": "Five Synchronized Historical Shock Waves — Ending in a 100%-Tipo-B 2024-2025 V-Dem Tail",
            "epistemic_label": EMERGENT_LABEL,
            "countries": ["DNK", "LUX", "NOR", "NLD", "ITA", "HUN", "PAN", "BEL", "DEU", "USA"],
            "finding": (
                "3B.4 and 3B.5 recover five global shock waves: (i) 1945-1947 Post-WWII European democratic restoration "
                "(6 of Top 11 level anomalies and 5 of Top 9 velocity shocks: DNK/LUX/NOR 1945-1946, NLD/ITA 1946-1947); "
                "(ii) 1973-1983 Southern Europe/LATAM transitions (CHL 1973, PRT 1976, ESP 1977-1978, ECU 1979, ARG 1983); "
                "(iii) 1989-1991 Post-Cold War democratization (#2 break year 1990=27, #1 velocity year 1990=14); "
                "(iv) 2020 COVID-19 emergency executive shift (#1 structural break year globally with 38 breaks, 32 V-Dem); "
                "and (v) 2024-2025 V-Dem tail (#1 level-anomaly year 2025=20 virgin + 2 USA; 33/33 virgin 2024-2025 "
                "anomalies are 100% Tipo B V-Dem with 0 Tipo A hard-data level anomalies)."
            ),
        },
        {
            "cluster_id": "CLUSTER_4_NORTHWEST_VS_SOUTH_CULTURAL_CLEAVAGE_SPLIT",
            "title": "Northwestern/Nordic/Anglosphere Cultural Rotation vs Southern Eurozone Economic Re-Anchoring",
            "epistemic_label": EMERGENT_LABEL,
            "countries": ["NZL", "AUT", "NLD", "SWE", "NOR", "ISL", "AUS", "IRL", "DEU", "FIN", "GRC", "ESP", "PRT"],
            "finding": (
                "21/23 (91.3%) virgin PARTY_POLES_MARPOR countries plus USA exhibit positive secular galtan slopes, "
                "led by NZL (+0.006645/yr), AUT (+0.006181/yr), NLD (+0.005157/yr, post-2008 share 0.54517), and the "
                "Nordic/Anglosphere block (+0.0041 to +0.0049/yr). In stark contrast, Eurozone-crisis Southern Europe "
                "stayed economically anchored (GRC -0.001364/yr, post-2008 share falling to 0.22678; ESP +0.000491/yr; "
                "PRT +0.000725/yr), directly mirroring Hutter, Kriesi & Vidal (2018)."
            ),
        },
        {
            "cluster_id": "CLUSTER_5_VETO_PLAYER_DAMPING_VS_USA_DIVIDED_ACCELERATION",
            "title": (
                f"Global Veto-Player Velocity Damping (Median {sec4['module_3b2_institutional_friction']['ratio_stats_virgin']['median']:.3f}) "
                f"vs USA Divided-Government Acceleration (Median {sec4['module_3b2_institutional_friction']['usa_mirror']['ratio_stats']['median']:.3f})"
            ),
            "epistemic_label": EMERGENT_LABEL,
            "countries": ["MEX", "CHL", "PRT", "ESP", "ISL", "GBR", "CAN", "NOR", "NZL", "USA"],
            "finding": (
                f"Across 158 virgin OK series in 3B.2, coalition/minority friction slows mean velocity more often than "
                f"not (median ratio={sec4['module_3b2_institutional_friction']['ratio_stats_virgin']['median']:.5f}, "
                f"only {sec4['module_3b2_institutional_friction']['pct_ratio_gt_1']:.1f}% > 1.0), especially in party-ideology series (VPARTY medians "
                f"0.419-0.749, PARLGOV 0.879) consistent with veto-player policy inertia — while extreme right-tail "
                f"amplifiers cluster in institutional erosion (median 1.240) and regime-transition approval volatility "
                f"(MEX EAD 30.273, pre- vs post-1997 PRI hegemony). USA inverts this pattern: divided government "
                f"accelerates 16/23 (69.6%) series (median {sec4['module_3b2_institutional_friction']['usa_mirror']['ratio_stats']['median']:.5f}) "
                f"EXCEPT V-Dem institutional/ideological scores (0.334-0.579)."
            ),
        },
        {
            "cluster_id": "CLUSTER_6_3B1_SHARED_BACKBONE_VS_CONVERGENT_VALIDITY",
            "title": "84.3% Shared-Backbone Dominance in 3B.1 vs 22 Genuine Cross-Dataset Validations (100% WEST)",
            "epistemic_label": EMERGENT_LABEL,
            "countries": sec4["module_3b1_cross_couplings"]["independent_cross_dataset_countries"],
            "finding": (
                "Of 140 pairs passing q_exploratory <= 0.10 in 3B.1, 118 (84.3%) share an underlying data ecosystem "
                "(55 exact shared-channel / VDEM_INST x INST_EROSION pairs). Filtering to the 22 genuinely independent "
                "cross-dataset couplings isolates 12 WEST democracies, confirming convergent validity between Tipo A "
                "MARPOR manifestos and Tipo B V-Party expert cabinet supply in GRC (0.834), NOR (0.765), DNK (0.748), "
                "AUS (0.742), ESP (0.735), and CAN (0.708), plus a rare Tipo A x Tipo B institutional link in GBR "
                "(INST_EROSION_ANNUAL x MARPOR_CABINET_SUPPLY, CCF=0.784, MI=0.543)."
            ),
        },
    ]


# ---------------------------------------------------------------------------
# Section 6: Verified JSON-Ready Chamber 3C Entries (G3-V2-RT13 compliant)
# ---------------------------------------------------------------------------

def build_chamber_3c_ready_entries() -> List[Dict[str, Any]]:
    return [
        {
            "target_id": "3B_PLUS_WSINDY_HOOKE_PHYSICAL_LAWS (5 F1 + 6 3B.6 + 1 USA Hooke; 1 CHE Nonlinear L2_QUAD)",
            "question_ref": "CHAMBER_3B6_WSINDY_HOOKE",
            "claimed_3a_verdict": EMERGENT_LABEL,
            "empirical_summary_immutable": (
                "Weak-SINDy/E-SINDy recovers HOOKE_DAMPED_OR_COUPLED_2D in 5/33 F1 virgin supply clocks "
                "(NOR BIC=-2.2958 T_ODE=22.5453 yr [sole Q1 BH-FDR confirmed cycle p=0.003 q=0.027], NZL BIC=-2.1602 "
                "T_ODE=16.8826 yr, DOM BIC=-1.1626 T_ODE=20.6713 yr, IRL BIC=-0.6963 T_ODE=22.8979 yr, GRC BIC=-0.5486 "
                "T_ODE=17.7138 yr), 6/23 quarterly 3B.6 EAD approval-stock pairs (DEU, ESP, GBR, PRT, SLV, URY; "
                "median |L_z|=0.38458, bag_prob_complex=0.8833-1.0000), and 1/24 USA mirror tensors "
                "(USA_ANES_PARTY_AFFECT_LIKES L1_DAMPED_2ND T_ODE=12.7398 yr, bit-for-bit match with Stage 1 v1.2), "
                "plus 1/23 NONLINEAR_DUFFING_OR_HOPF (CHE L2_QUAD, T_ODE=17.5396 yr, L_z=+0.61226 p=0.02 unsmoothed / "
                "+0.60851 p=0.02 smoothed). All 5 overlapping countries (CHE, DEU, ESP, GBR, PRT) are L0_OU1D at electoral "
                "cadence yet recover coupled 2D physics at quarterly cadence; L0 Markov drift dominates 21/33 F1, 16/23 "
                "3B.6, and 22/24 USA series."
            ),
            "convergent_or_contextual_sources": [
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1137/20M1343166",
                    "title_or_description": (
                        "Messenger, D. A., & Bortz, D. M. (2021). Weak SINDy: Galerkin-Based Data-Driven Model Selection. "
                        "Multiscale Modeling & Simulation, 19(3), 1474-1497."
                    ),
                },
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1098/rspa.2021.0904",
                    "title_or_description": (
                        "Fasel, U., Kutz, J. N., Brunton, B. W., & Brunton, S. L. (2022). Ensemble-SINDy: Robust sparse "
                        "model discovery in the low-data, high-noise limit, with active learning and control. "
                        "Proceedings of the Royal Society A, 478(2260), 20210904."
                    ),
                },
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1177/00104140241237481",
                    "title_or_description": (
                        "Martinez-Gallardo, C., Love, G. J., Hartlyn, J., Carlin, R. E., Hellwig, T., & Singer, M. M. "
                        "(2025). Executive Approval Dynamics in Presidential and Parliamentary Democratic Regimes. "
                        "Comparative Political Studies, 58(3), 526-561."
                    ),
                },
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1093/oso/9780192871664.003.0002",
                    "title_or_description": (
                        "Carlin, R. E., Hartlyn, J., Hellwig, T., Love, G. J., Martinez-Gallardo, C., & Singer, M. M. "
                        "(2023). The Executive Approval Database: Conceptual and Empirical Bases. In Economics and Politics "
                        "Revisited (pp. 32-53). Oxford University Press."
                    ),
                },
            ],
            "rival_explanations_and_contradictions": [
                (
                    "All 7 quarterly Hooke/Nonlinear recoveries in 3B.6 rely on Tipo B dyad-ratio Executive Approval "
                    "Database series (EAD 3.0) auto-downgraded from confirmatory 3A under R-G2-V2-1 (N10_v2 FPR=0.052 > "
                    "0.050); bilateral forward-backward dyad-ratio estimation and zero-order-hold sign switching of "
                    "executive stock D_8yr can artificially sharpen apparent 2D restoring loops and chirality."
                ),
                (
                    "The sole nonlinear L2_QUAD detection (CHE) occurs in Switzerland's permanent Magic Formula "
                    "(Zauberformel) four-party grand coalition, where minimal variance in executive ideological stock "
                    "can inflate standardized quadratic cross-terms without an authentic limit cycle or Hopf bifurcation; "
                    "meanwhile, in 1D scalar F1 clocks, 4 of 5 Hooke detections (NZL, IRL, GRC, DOM) fail global BH-FDR "
                    "spectral confirmation under overdamped CAR(2) nulls."
                ),
            ],
        },
        {
            "target_id": "3B_PLUS_BREAK_ASYMMETRY_TIPO_A_VS_TIPO_B (20 Tipo A vs 841 Tipo B Breaks; 2024-2025 100% Tipo B Tail)",
            "question_ref": "CHAMBER_3B4_3B5_BREAK_ASYMMETRY",
            "claimed_3a_verdict": EMERGENT_LABEL,
            "empirical_summary_immutable": (
                "Across 345 virgin 47-country RC series (83 Tipo A, 262 Tipo B), PELT-BIC detects 157 breaking series "
                "(6/83 = 7.23% Tipo A vs 151/262 = 57.63% Tipo B, 7.97x prevalence ratio) and 861 break events "
                "(20 Tipo A = 0.2410/series vs 841 Tipo B = 3.2099/series, 13.32x normalized rate ratio; 11 of 20 Tipo A "
                "events come from single quarterly series ESP_CIS_SYMPATHY_QUARTERLY). Controlling for cadence, electoral "
                "Tipo B V-Party (5/87 = 5.75%, 0.057/series) matches electoral Tipo A (5/82 = 6.10%, 0.110/series), "
                "while 666/861 (77.35%) of events arise in 151 annual V-Dem series (N~100-126). Yet in 2016-2026, Tipo B "
                "records 116 breaks (2020 is peak year globally with 38 breaks, 32 V-Dem) and 33/33 (100%) of virgin "
                "2024-2025 level anomalies (|z|>=2.5), versus 0 breaks across all 82 electoral Tipo A series."
            ),
            "convergent_or_contextual_sources": [
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1017/S104909652300063X",
                    "title_or_description": (
                        "Little, A. T., & Meng, A. (2024). Measuring Democratic Backsliding. "
                        "PS: Political Science & Politics, 57(2), 149-161."
                    ),
                },
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1017/S104909652300077X",
                    "title_or_description": (
                        "Knutsen, C. H., Marquardt, K. L., Seim, B., Coppedge, M., Edgell, A. B., Medzihorsky, J., "
                        "Pemstein, D., Teorell, J., Gerring, J., & Lindberg, S. I. (2024). Conceptual and Measurement "
                        "Issues in Assessing Democratic Backsliding. PS: Political Science & Politics, 57(2), 162-177."
                    ),
                },
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1080/01621459.2012.737745",
                    "title_or_description": (
                        "Killick, R., Fearnhead, P., & Eckley, I. A. (2012). Optimal Detection of Changepoints With a "
                        "Linear Computational Cost. Journal of the American Statistical Association, 107(500), 1590-1598."
                    ),
                },
            ],
            "rival_explanations_and_contradictions": [
                (
                    "Cadence and sample-size mechanical confounder (Killick et al. 2012): PELT-BIC with min_seg=6 and "
                    "penalty 3*ln(N) has vastly higher changepoint detection capacity on annual 126-year V-Dem panels "
                    "than on 10-30 observation electoral manifesto series; when cadence is held constant at electoral "
                    "frequency, Tipo B V-Party breaks at the same ~6% rate as Tipo A MARPOR/ParlGov."
                ),
                (
                    "Substantive defense of expert-coded indicators (Knutsen et al. 2024): institutional backsliding "
                    "via judicial capture, media pressure, or executive aggrandizement (v2x_horacc, v2x_libdem) occurs "
                    "continuously between elections and can erode checks and balances years before electoral vote shares "
                    "or party manifestos register an abrupt discontinuous jump."
                ),
            ],
        },
        {
            "target_id": "3B_PLUS_SUBSPACE_ROTATION_RILE_VS_GALTAN (21/23 Positive Cultural Slope; NLD/MEX Post-2008; South Europe Anchor)",
            "question_ref": "CHAMBER_3B3_SUBSPACE_ROTATION",
            "claimed_3a_verdict": EMERGENT_LABEL,
            "empirical_summary_immutable": (
                "Across 23 virgin PARTY_POLES_MARPOR countries plus USA (24 total), 21/23 virgin (91.3%) and 22/24 "
                "overall (91.7%) display positive secular galtan cultural share slopes (median +0.002944/yr, "
                "median share rising from 0.30907 full-history to 0.40266 post-2008). Steepest cultural rotations "
                "cluster in NZL (+0.006645/yr), AUT (+0.006181/yr, post-2008 0.49113), NLD (+0.005157/yr, post-2008 "
                "0.54517, sole unambiguous cultural majority), and Nordic/Anglosphere democracies (SWE, NOR, ISL, AUS, "
                "IRL, DEU, FIN). MEX also triggers cultural_exceeds_economic_post_2008=True via mean spread ratio despite "
                "mean share 0.48128 and slope -0.000582/yr. Southern Europe remains economically anchored (GRC -0.001364/yr "
                "to 0.22678; ESP +0.000491/yr; PRT +0.000725/yr); USA shows steady rise (+0.002106/yr, 0.23347 -> 0.35080)."
            ),
            "convergent_or_contextual_sources": [
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1177/001041402236310",
                    "title_or_description": (
                        "Hooghe, L., Marks, G., & Wilson, C. J. (2002). Does Left/Right Structure Party Positions on "
                        "European Integration? Comparative Political Studies, 35(8), 965-989."
                    ),
                },
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1080/13501763.2017.1310279",
                    "title_or_description": (
                        "Hooghe, L., & Marks, G. (2018). Cleavage theory meets Europe's crises: Lipset, Rokkan, and the "
                        "transnational cleavage. Journal of European Public Policy, 25(1), 109-135."
                    ),
                },
                {
                    "source_kind": "academic_doi",
                    "identifier_or_url": "10.1177/1354068817694503",
                    "title_or_description": (
                        "Hutter, S., Kriesi, H., & Vidal, G. (2018). Old versus new politics: The political spaces in "
                        "Southern Europe in times of crises. Party Politics, 24(1), 10-22."
                    ),
                },
            ],
            "rival_explanations_and_contradictions": [
                (
                    "Manifesto salience-composition artifact: MARPOR scales measure quasi-sentence salience rather than "
                    "pure voter policy intensity; the historical rise in galtan_share partly reflects long-run expansion "
                    "of manifesto length and post-materialist issue categories (environment, multiculturalism, EU) entering "
                    "party platforms rather than replacement of economic redistribution conflicts."
                ),
                (
                    "Persistence of economic dominance: despite 91.3% positive slopes, economic rile spread still exceeds "
                    "cultural galtan spread post-2008 in 21/23 virgin countries (and USA), and in MEX the post-2008 flag "
                    "reflects a Jensen's-inequality ratio-of-means artifact over only 4 elections rather than a monotonic "
                    "secular cultural takeover."
                ),
            ],
        },
    ]


# ---------------------------------------------------------------------------
# Markdown Renderer (deterministic, strict LF, mandatory epistemic labeling)
# ---------------------------------------------------------------------------

def render_markdown_report(payload: Mapping[str, Any]) -> str:
    meta = payload["metadata"]
    s1 = payload["section_1_hooke_wsindy_physical_synthesis"]
    s2 = payload["section_2_break_asymmetry_tipo_a_vs_tipo_b"]
    s3 = payload["section_3_subspace_rotation_rile_vs_galtan"]
    s4 = payload["section_4_shocks_couplings_and_friction"]
    s5 = payload["section_5_cross_country_clusters_and_unknown_unknowns"]
    s6 = payload["section_6_chamber_3c_ready_entries"]

    lines: List[str] = [
        "# PoliTopus Stage 2 Global — Post-Seal Deep-Dive (`3B+`) & Hooke/WSINDy Physical Law Synthesis",
        "",
        f"> [!IMPORTANT]",
        f"> **Etiqueta Epistémica Obligatoria:** `{EMERGENT_LABEL}`  ",
        f"> **Inmutabilidad Criptográfica (`modifies_3a_or_3b_math = false`):** Este informe exploratorio post-sellado "
        f"lee únicamente los JSON sellados de Cámara `3A` y `3B` (`s2_oos_files_opened_by_script = 0`). "
        f"Ningún veredicto confirmatorio, `p`-valor ni `q`-valor `BH-FDR` de `Stage 2 Global` se altera.",
        "",
        "## 0. Línea Base Sellada Inmutable y Trazabilidad",
        "",
        f"- **Veredictos confirmatorios sellados (`3A`, `47` países vírgenes, `0` `USA` en `BH-FDR`):** "
        + ", ".join(
            f"`{k}={v}`" for k, v in meta["sealed_3a_verdicts_immutable"].items()
        ),
        f"- **SHA-256 `PREREGISTRO_v2.0_GLOBAL.json`:** `{meta['prereg_sha256']}`",
        f"- **SHA-256 `3a_execution_receipt.json`:** `{meta['input_provenance_sha256']['3a_execution_receipt.json']}`",
        f"- **SHA-256 `3b_emergence_scan.json`:** `{meta['input_provenance_sha256']['3b_emergence_scan.json']}`",
        f"- **Generador determinista:** `scripts/analyze_stage2_3b_plus.py` (`{SCHEMA_VERSION}`, `0` dependencias externas, `RFC 8259`, `LF`).",
        "",
        "---",
        "",
        f"## 1. Síntesis Física Hooke / WSINDy (`3A` + `3B.6` + Espejo `USA`) — `{EMERGENT_LABEL}`",
        "",
    ]

    oc = s1["overview_counts"]
    f1_c = oc["chamber_3a_f1_wsindy_law_counts"]
    b6_c = oc["chamber_3b6_wsindy_law_counts"]
    u24_c = oc["usa_stage2_benchmark_24_law_counts"]
    lines.extend(
        [
            "### 1.1 Inventario Global de Regímenes Físicos Recuperados",
            "",
            "| Estrato | Series | `HOOKE_DAMPED_OR_COUPLED_2D` | `NONLINEAR_DUFFING_OR_HOPF` | `OVERDAMPED_MARKOV_DRIFT_L0` | `SUBTHRESHOLD_N` |",
            "| :--- | ---: | ---: | ---: | ---: | ---: |",
            f"| `3A F1` (Relojes primarios vírgenes, 1D escalar) | `{oc['chamber_3a_f1_virgin_clocks']}` | "
            f"`{f1_c.get('HOOKE_DAMPED_OR_COUPLED_2D', 0)}` | `{f1_c.get('NONLINEAR_DUFFING_OR_HOPF', 0)}` | "
            f"`{f1_c.get('OVERDAMPED_MARKOV_DRIFT_L0', 0)}` | `{f1_c.get('SUBTHRESHOLD_N', 0)}` |",
            f"| `3B.6` (Pares conjugados trimestrales `EAD`, 2D) | `{oc['chamber_3b6_virgin_quarterly_pairs']}` | "
            f"`{b6_c.get('HOOKE_DAMPED_OR_COUPLED_2D', 0)}` | `{b6_c.get('NONLINEAR_DUFFING_OR_HOPF', 0)}` | "
            f"`{b6_c.get('OVERDAMPED_MARKOV_DRIFT_L0', 0)}` | `{b6_c.get('SUBTHRESHOLD_N', 0)}` |",
            f"| `USA Stage 2` Benchmark (`3A` aislado, `0` FDR) | `24` | "
            f"`{u24_c.get('HOOKE_DAMPED_OR_COUPLED_2D', 0)}` | `{u24_c.get('NONLINEAR_DUFFING_OR_HOPF', 0)}` | "
            f"`{u24_c.get('OVERDAMPED_MARKOV_DRIFT_L0', 0)}` | `{u24_c.get('SUBTHRESHOLD_N', 0)}` |",
            f"| `USA Stage 2` Espejo `3B.6` (`EAD` + `EXEC`) | `2` | "
            f"`{oc['usa_stage2_3b6_law_counts'].get('HOOKE_DAMPED_OR_COUPLED_2D', 0)}` | "
            f"`{oc['usa_stage2_3b6_law_counts'].get('NONLINEAR_DUFFING_OR_HOPF', 0)}` | "
            f"`{oc['usa_stage2_3b6_law_counts'].get('OVERDAMPED_MARKOV_DRIFT_L0', 0)}` | "
            f"`{oc['usa_stage2_3b6_law_counts'].get('SUBTHRESHOLD_N', 0)}` |",
            "",
            "### 1.2 Los `5` Relojes `F1` (`3A`) en Régimen `HOOKE_DAMPED_OR_COUPLED_2D` (`L1_DAMPED_2ND`)",
            "",
            "| País | Familia | `N` | `p_GLS(BC)` | `q_BH` | Estado `F1` | Biblioteca | `BIC` | `T_ODE (yr)` | `bag_P(C)` | Términos E-SINDy | `L_z` | `Winding` | `|Im(λ_J)|` |",
            "| :--- | :--- | ---: | ---: | :--- | :--- | :--- | ---: | ---: | ---: | :--- | ---: | ---: | ---: |",
        ]
    )
    for r in s1["chamber_3a_f1_hooke_clocks"]:
        lines.append(
            f"| `{r['country_iso3']}` | `{r['family']}` | {r['n_obs']} | {_fmt(r['p_gls_bc'], 4)} | "
            f"`{_fmt(r['f1_q_value_bh'], 4, 'UNDERPOWERED')}` | `{r['f1_epistemic_status']}` | "
            f"`{r['selected_library']}` | {_fmt_signed(r['selected_bic'], 4)} | {_fmt(r['linear_period_yr'], 4)} | "
            f"{_fmt(r['bag_prob_complex'], 4)} | `{', '.join(r['active_esindy_terms'])}` | "
            f"{_fmt_signed(r['lz_trap_observed_xy'], 5)} | {_fmt(r['winding_turns'], 4)} | {_fmt(r['jacobian_im_lambda_abs'], 5)} |"
        )

    cmp_3a_h = s1["chamber_3a_f1_regime_comparison"]["HOOKE_DAMPED_OR_COUPLED_2D"]
    cmp_3a_l0 = s1["chamber_3a_f1_regime_comparison"]["OVERDAMPED_MARKOV_DRIFT_L0"]
    cmp_3a_sub = s1["chamber_3a_f1_regime_comparison"]["SUBTHRESHOLD_N"]
    lines.extend(
        [
            "",
            "**Contraste cuantitativo `3A F1`: `HOOKE (5)` vs `L0 Markov (21)` vs `SUBTHRESHOLD_N (7)`:**",
            "",
            "| Métrica (mediana `[min, max]`) | `HOOKE_DAMPED` (`n=5`) | `OVERDAMPED_L0` (`n=21`) | `SUBTHRESHOLD_N` (`n=7`) |",
            "| :--- | :--- | :--- | :--- |",
            f"| `selected_bic` | `{cmp_3a_h['selected_bic']['median']:.4f}` `[{cmp_3a_h['selected_bic']['min']:.4f}, {cmp_3a_h['selected_bic']['max']:.4f}]` | "
            f"`{cmp_3a_l0['selected_bic']['median']:.4f}` `[{cmp_3a_l0['selected_bic']['min']:.4f}, {cmp_3a_l0['selected_bic']['max']:.4f}]` | `N/A` |",
            f"| `linear_period_yr` (`T_ODE`) | `{cmp_3a_h['linear_period_yr']['median']:.4f}` `[{cmp_3a_h['linear_period_yr']['min']:.4f}, {cmp_3a_h['linear_period_yr']['max']:.4f}]` | "
            f"`{cmp_3a_l0['linear_period_yr']['median']:.4f}` `[{cmp_3a_l0['linear_period_yr']['min']:.4f}, {cmp_3a_l0['linear_period_yr']['max']:.4f}]` | `N/A` |",
            f"| `bag_prob_complex` | `{cmp_3a_h['bag_prob_complex']['median']:.4f}` `[{cmp_3a_h['bag_prob_complex']['min']:.4f}, {cmp_3a_h['bag_prob_complex']['max']:.4f}]` | "
            f"`{cmp_3a_l0['bag_prob_complex']['median']:.4f}` `[{cmp_3a_l0['bag_prob_complex']['min']:.4f}, {cmp_3a_l0['bag_prob_complex']['max']:.4f}]` | `0.0000` |",
            f"| `|L_z|` | `{cmp_3a_h['abs_lz_trap_observed_xy']['median']:.5f}` | `{cmp_3a_l0['abs_lz_trap_observed_xy']['median']:.5f}` | `{cmp_3a_sub['abs_lz_trap_observed_xy']['median']:.5f}` |",
            f"| `winding_turns` | `{cmp_3a_h['winding_turns']['median']:.4f}` | `{cmp_3a_l0['winding_turns']['median']:.4f}` | `{cmp_3a_sub['winding_turns']['median']:.4f}` |",
            f"| `jacobian_im_lambda_abs` | `{cmp_3a_h['jacobian_im_lambda_abs']['median']:.5f}` | `{cmp_3a_l0['jacobian_im_lambda_abs']['median']:.5f}` | `{cmp_3a_sub['jacobian_im_lambda_abs']['median']:.5f}` |",
            f"| `p_gls_bc` | `{cmp_3a_h['p_gls_bc']['median']:.4f}` (min `{cmp_3a_h['p_gls_bc']['min']:.4f}`) | `{cmp_3a_l0['p_gls_bc']['median']:.4f}` (min `{cmp_3a_l0['p_gls_bc']['min']:.4f}`) | `{cmp_3a_sub['p_gls_bc']['median']:.4f}` (min `{cmp_3a_sub['p_gls_bc']['min']:.4f}`) |",
            "",
            "### 1.3 Los `6` Pares `HOOKE` (`L1_LINEAR`) y el `1` Par `NONLINEAR` (`L2_QUAD`) en `3B.6` (`23` Pares Trimestrales `EAD`)",
            "",
            "| País | Régimen | Biblioteca | `BIC` | `N_eff` | `T_ODE (yr)` | `bag_P(C)` | `Im(λ_lin)` | `L_z` (sin suavizar) | `p_chir` | `L_z` (suavizado) | `p_suav` | Giro |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
        ]
    )
    for r in s1["chamber_3b6_nonlinear_pairs"] + s1["chamber_3b6_hooke_pairs"]:
        giro = "CCW (+)" if (r["lz_trap_observed_xy"] or 0.0) > 0 else "CW (-)"
        lines.append(
            f"| `{r['country_iso3']}` | `{r['physical_law_regime']}` | `{r['selected_library']}` | "
            f"{_fmt_signed(r['selected_bic'], 4)} | {_fmt(r['neff_residual_shared'], 2)} | "
            f"{_fmt(r['linear_period_yr'], 4)} | {_fmt(r['bag_prob_complex'], 4)} | {_fmt(r['linear_im_lambda'], 5)} | "
            f"{_fmt_signed(r['lz_trap_observed_xy'], 5)} | {_fmt(r['p_chirality_primary'], 4)} | "
            f"{_fmt_signed(r['lz_smoothed_sensitivity'], 5)} | {_fmt(r['p_chirality_smoothed_sensitivity'], 4)} | `{giro}` |"
        )

    cmp_b6_nl = s1["chamber_3b6_regime_comparison"]["NONLINEAR_DUFFING_OR_HOPF"]
    cmp_b6_h = s1["chamber_3b6_regime_comparison"]["HOOKE_DAMPED_OR_COUPLED_2D"]
    cmp_b6_l0 = s1["chamber_3b6_regime_comparison"]["OVERDAMPED_MARKOV_DRIFT_L0"]
    lines.extend(
        [
            "",
            "**Contraste cuantitativo `3B.6`: `NONLINEAR (1)` vs `HOOKE (6)` vs `L0_OU_DIAG (16)`:**",
            "",
            "| Métrica | `NONLINEAR` (`CHE`, `n=1`) | `HOOKE L1_LINEAR` (`n=6`) | `L0_OU_DIAG` (`n=16`) |",
            "| :--- | :--- | :--- | :--- |",
            f"| `|L_z|` mediana `[min, max]` | `{cmp_b6_nl['abs_lz_trap_observed_xy']['median']:.5f}` | "
            f"`{cmp_b6_h['abs_lz_trap_observed_xy']['median']:.5f}` `[{cmp_b6_h['abs_lz_trap_observed_xy']['min']:.5f}, {cmp_b6_h['abs_lz_trap_observed_xy']['max']:.5f}]` | "
            f"`{cmp_b6_l0['abs_lz_trap_observed_xy']['median']:.5f}` `[{cmp_b6_l0['abs_lz_trap_observed_xy']['min']:.5f}, {cmp_b6_l0['abs_lz_trap_observed_xy']['max']:.5f}]` |",
            f"| `bag_prob_complex` mediana `[min, max]` | `{cmp_b6_nl['bag_prob_complex']['median']:.4f}` | "
            f"`{cmp_b6_h['bag_prob_complex']['median']:.4f}` `[{cmp_b6_h['bag_prob_complex']['min']:.4f}, {cmp_b6_h['bag_prob_complex']['max']:.4f}]` | "
            f"`{cmp_b6_l0['bag_prob_complex']['median']:.4f}` `[{cmp_b6_l0['bag_prob_complex']['min']:.4f}, {cmp_b6_l0['bag_prob_complex']['max']:.4f}]` |",
            f"| `T_ODE (yr)` mediana (finitos) | `{cmp_b6_nl['linear_period_yr']['median']:.4f}` (`1/1`) | "
            f"`{cmp_b6_h['linear_period_yr']['median']:.4f}` (`{cmp_b6_h['n_finite_linear_period']}/6`) | "
            f"`{cmp_b6_l0['linear_period_yr']['median']:.4f}` (`{cmp_b6_l0['n_finite_linear_period']}/16`; `4` reales puros `Im=0`) |",
            f"| `p_chirality` mediana `[min, max]` | `{cmp_b6_nl['p_chirality_primary']['median']:.4f}` | "
            f"`{cmp_b6_h['p_chirality_primary']['median']:.4f}` `[{cmp_b6_h['p_chirality_primary']['min']:.4f}, {cmp_b6_h['p_chirality_primary']['max']:.4f}]` | "
            f"`{cmp_b6_l0['p_chirality_primary']['median']:.4f}` `[{cmp_b6_l0['p_chirality_primary']['min']:.4f}, {cmp_b6_l0['p_chirality_primary']['max']:.4f}]` |",
            "",
            "- **Términos activos E-SINDy en `3B.6` (todos los 7 pares Hooke/Nonlinear):** los `10` términos de la base "
            "conjugada 2D (`1_eq0..Y*r^2_eq1`) superan `inclusion_prob >= 0.60` en el ensamble de bagging (`p_inc = 0.667–1.000`), "
            "pero solo `L1_LINEAR` (`6` países) y `L2_QUAD` (`CHE`) superan la penalización `BIC` con `N_eff` compartido.",
            "",
            "### 1.4 Espejo `USA` (`Stage 2 v2.0.4` vs `Stage 1 v1.2`) y Desbloqueo por Cadencia",
            "",
        ]
    )
    uh = s1["usa_mirror_and_stage1_v12"]["usa_hooke_records"][0]
    upf1 = s1["usa_mirror_and_stage1_v12"]["usa_primary_f1_mirror"]
    cc_ov = s1["cross_cadence_overlap_3a_vs_3b6"]
    lines.extend(
        [
            f"- **Único Hooke en `USA` (`1/24`):** `{uh['tensor_id']}` (`{uh['family']}`, `N={uh['n_obs']}`, "
            f"`{uh['selected_library']}`, `BIC={_fmt_signed(uh['selected_bic'], 4)}`, `T_ODE={_fmt(uh['linear_period_yr'], 4)} yr`, "
            f"`bag_P(C)={_fmt(uh['bag_prob_complex'], 4)}`, `terms={uh['active_esindy_terms']}`, "
            f"`L_z={_fmt_signed(uh['lz_trap_observed_xy'], 5)}`, `winding={_fmt(uh['winding_turns'], 4)}`, "
            f"`|Im(λ_J)|={_fmt(uh['jacobian_im_lambda_abs'], 5)}`) — **réplica bit a bit con `Stage 1 v1.2`** "
            f"(`stage1_v12_exact_library_match = {uh['stage1_v12_exact_library_match']}`).",
            f"- **Espejo primario `F1` de `USA`:** `{upf1['tensor_id']}` (`N={upf1['n_obs']}`, `p_GLS={_fmt(upf1['p_gls_bc'], 4)}`) "
            f"permanece en `{upf1['physical_law_regime']}` (`{upf1['selected_library']}`, `BIC={_fmt_signed(upf1['selected_bic'], 4)}`, "
            f"`T_ODE={_fmt(upf1['linear_period_yr'], 4)} yr`). Sus pares trimestrales (`USA_EAD_DYAD` y `USA_EXEC_APPROVAL`) "
            f"y sus pares termostáticos (`USA_THERMOSTAT_BIENNIAL` `L_z=+0.24266`, `USA_MOOD_QUARTERLY` `L_z=-0.22129`, "
            f"ambos con `bag_P(C) >= 0.90`) también permanecen en `L0_OU_DIAG` bajo BIC.",
            f"- **Desbloqueo por cadencia en países solapados (`{cc_ov['n_countries_in_both_3a_f1_and_3b6']}` países en ambos `3A` y `3B.6`):** "
            f"los **{cc_ov['n_l0_in_f1_upgraded_to_hooke_or_nl_in_3b6']}** países solapados que muestran Hooke/Nonlinear en `3B.6` "
            f"(`{', '.join(cc_ov['upgraded_countries'])}`) son TODOS `L0_OU1D` a cadencia electoral (`3A F1`), revelando que la "
            f"física acoplada 2D se alisa en `L0` cuando el muestreo electoral (`3–4` años) submuestrea la retroalimentación trimestral.",
            "",
            "### 1.5 Diagnóstico Físico: Dónde Emerge Hooke/2D y Por Qué Domina `L0`",
            "",
            f"- **Dónde emerge Hooke / termostato 2D:** {s1['physical_synthesis_diagnosis']['where_hooke_or_2d_thermostat_emerges']}",
            f"- **Por qué domina `L0` en el resto:** {s1['physical_synthesis_diagnosis']['why_l0_markov_drift_dominates_elsewhere']}",
            f"- **Cautela sobre la única ley no lineal (`CHE L2_QUAD`):** {s1['physical_synthesis_diagnosis']['sole_nonlinear_law_caveat_che']}",
            "",
            "---",
            "",
            f"## 2. Asimetría de Rupturas `3B.4` (`Tipo A` vs `Tipo B` — Test Cuantitativo Little & Meng 2024) — `{EMERGENT_LABEL}`",
            "",
        ]
    )

    ha = s2["headline_asymmetry"]
    lines.extend(
        [
            f"- **Conteo crudo vs normalizado (`{ha['total_virgin_rc_series_in_3b']}` series `RC` vírgenes: `{ha['tipo_a_series_total']}` `Tipo A` vs `{ha['tipo_b_series_total']}` `Tipo B`):**",
            f"  - Series con ruptura: **`{ha['tipo_a_series_with_breaks']}/{ha['tipo_a_series_total']}` (`{ha['tipo_a_break_prevalence_pct']:.2f}%`) `Tipo A`** vs **`{ha['tipo_b_series_with_breaks']}/{ha['tipo_b_series_total']}` (`{ha['tipo_b_break_prevalence_pct']:.2f}%`) `Tipo B`** (razón de prevalencia **`{ha['prevalence_ratio_b_over_a']:.2f}x`**).",
            f"  - Eventos `PELT-BIC`: **`{ha['tipo_a_break_events']}` `Tipo A` (`{ha['tipo_a_events_per_series']:.4f}`/serie)** vs **`{ha['tipo_b_break_events']}` `Tipo B` (`{ha['tipo_b_events_per_series']:.4f}`/serie)** — razón cruda **`{ha['raw_event_ratio_b_over_a']:.2f}x`**, razón normalizada por serie **`{ha['series_normalized_event_rate_ratio_b_over_a']:.2f}x`**.",
            f"  - Concentración extrema en `Tipo A`: `11/20` (`55.0%`) de todos los eventos `Tipo A` proceden de UNA sola serie trimestral (`ESP_CIS_SYMPATHY_QUARTERLY`); las otras **`{ha['tipo_a_electoral_only_series']}` series electorales `Tipo A`** suman solo **`{ha['tipo_a_electoral_only_events']}` eventos (`{ha['tipo_a_electoral_only_events_per_series']:.4f}`/serie)**.",
            "",
            "### 2.1 Comparación por Ventana Histórica (5 Ventanas — Test Little & Meng 2024)",
            "",
            "| Ventana | Eventos `Tipo A` (Total) | `Tipo A` Electorales (`82` ser.) | `ESP_CIS` (`1` ser.) | Eventos `Tipo B` (`262` ser.) | Tasa `A` / 100 ser. | Tasa `B` / 100 ser. | Razón Norm. `B / A` | Cuota `Tipo B` |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for wr in s2["window_by_window_little_meng_test"]:
        lines.append(
            f"| `{wr['window']}` | {wr['tipo_a_events']} | {wr['tipo_a_electoral_only_events']} | "
            f"{wr['tipo_a_esp_cis_quarterly_events']} | {wr['tipo_b_events']} | "
            f"{wr['tipo_a_events_per_100_series']:.2f} | {wr['tipo_b_events_per_100_series']:.2f} | "
            f"`{_fmt(wr['normalized_rate_ratio_b_over_a'], 2)}x` | {100.0 * wr['tipo_b_share_of_window_events']:.1f}% |"
        )

    lines.extend(
        [
            "",
            "### 2.2 Descomposición Controlada por Cadencia (`Electoral` vs `Trimestral` vs `Anual`)",
            "",
            "| Cadencia | Clase | Familias | Series | Con Ruptura (%) | Eventos | Eventos / Serie | Eventos / Serie c/Ruptura |",
            "| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for cr in s2["cadence_controlled_decomposition"]:
        lines.append(
            f"| `{cr['cadence']}` | `Tipo {cr['causal_class']}` | `{', '.join(cr['families'])}` | "
            f"{cr['n_series_in_3b']} | {cr['n_series_with_breaks']} ({cr['break_prevalence_pct']:.1f}%) | "
            f"{cr['n_break_events']} | {cr['events_per_series']:.4f} | {cr['events_per_breaking_series']:.2f} |"
        )

    lines.extend(
        [
            "",
            f"- **Síntesis Little & Meng (2024):** {s2['little_meng_2024_quantitative_verdict']}",
            "",
            "**Las 6 series `Tipo A` con ruptura estructural detectada en `3B.4`:**",
            "",
            "| País | Familia | `break_year` | `Delta BIC` | Años `PELT` multi-ruptura |",
            "| :--- | :--- | ---: | ---: | :--- |",
        ]
    )
    for ta in s2["all_tipo_a_break_series"]:
        lines.append(
            f"| `{ta['country_iso3']}` | `{ta['family']}` | {_fmt(ta['break_year'], 3)} | "
            f"{_fmt_signed(ta['delta_bic'], 4)} | `{ta['pelt_multi_break_years']}` |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 3. Rotación de Subespacio `3B.3` (`rile` Económico vs `galtan` Cultural) — `{EMERGENT_LABEL}`",
            "",
        ]
    )
    ss3 = s3["summary_stats"]
    lines.extend(
        [
            f"- **Tendencia secular universal:** **`{ss3['n_positive_secular_cultural_slope_virgin']}/{ss3['n_virgin_party_poles_marpor']}` "
            f"(`{ss3['pct_positive_secular_cultural_slope_virgin']:.1f}%`)** de los países vírgenes + `USA` (**`{ss3['n_positive_secular_cultural_slope_all_24']}/24` = `91.7%`**) "
            f"presentan pendiente cultural `galtan` positiva (`mediana = {_fmt_signed(ss3['virgin_slope_per_yr_stats']['median'], 6)}/año`; "
            f"cuota mediana `galtan` pasando de `{ss3['virgin_mean_galtan_share_stats']['median']:.4f}` histórica a `{ss3['virgin_post_2008_galtan_share_stats']['median']:.4f}` post-2008).",
            f"- **Los `2` países con `cultural_exceeds_economic_post_2008 = True` (`NLD`, `MEX`):** {s3['cultural_dominant_post_2008_detail']['nld_vs_mex_asymmetry_note']}",
            "",
            "| Rango | País | `N` | `N>=2008` | `rile` medio | `galtan` medio | Cuota `galtan` | Cuota `post-2008` | `Delta` | Pendiente (`/año`) | Pendiente (`/déc.`) | `Cult > Econ (>=2008)` |",
            "| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
        ]
    )
    for idx_r, rr in enumerate(s3["ranked_by_secular_cultural_slope_all_24"], start=1):
        tag = f"`{rr['country_iso3']}`*" if rr["is_usa_benchmark"] else f"`{rr['country_iso3']}`"
        flag = "**Sí**" if rr["cultural_exceeds_economic_post_2008"] is True else "No"
        lines.append(
            f"| {idx_r} | {tag} | {rr['n_obs']} | {rr['n_obs_post_2008']} | {_fmt(rr['mean_rile_spread'], 2)} | "
            f"{_fmt(rr['mean_galtan_spread'], 2)} | {_fmt(rr['mean_galtan_share'], 4)} | "
            f"{_fmt(rr['post_2008_mean_galtan_share'], 4)} | {_fmt_signed(rr['delta_post_2008_minus_full_share'], 4)} | "
            f"{_fmt_signed(rr['galtan_share_slope_per_yr'], 6)} | {_fmt_signed(rr['galtan_share_slope_per_decade'], 4)} | {flag} |"
        )
    lines.append("")
    lines.append("*Nota: `USA*` corresponde al espejo benchmark aislado (`BENCHMARK_CALIBRADO_POST_STAGE1`, fuera de los `23` vírgenes).*")

    # Section 4: Shocks, Couplings, Friction
    m5l = s4["module_3b5_level_anomalies"]
    m5v = s4["module_3b5_velocity_mad_shocks"]
    m1 = s4["module_3b1_cross_couplings"]
    m2 = s4["module_3b2_institutional_friction"]

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 4. Choques Extremos (`3B.5`), Acoplamientos Cruzados (`3B.1`) y Fricción Institucional (`3B.2`) — `{EMERGENT_LABEL}`",
            "",
            f"### 4.1 Top 15 Anomalías Globales de Nivel (`3B.5`, `|z| >= 2.5`; Total `{m5l['n_total_virgin']}` vírgenes: `{m5l['n_tipo_a_virgin']}` `Tipo A` vs `{m5l['n_tipo_b_virgin']}` `Tipo B`)",
            "",
            f"- **Años pico de anomalías de nivel:** "
            + ", ".join(f"`{d['year']}` (`{d['count']}`)" for d in m5l["top_10_years"][:6])
            + f". En **2024–2025**, **`{m5l['n_2024_2025_virgin']}/{m5l['n_2024_2025_virgin']}` (`100%`)** son `Tipo B` V-Dem (`{m5l['n_2024_2025_tipo_a_virgin']}` `Tipo A`), replicado en `USA` (`2025` `USA_INST_EROSION_ANNUAL` `z=-7.6718`, `VDEM_INST` `z=-4.3373`).",
            "",
            "| Rango | País | Año | `z_score` | Familia | Tensor |",
            "| ---: | :--- | ---: | ---: | :--- | :--- |",
        ]
    )
    for idx_a, a in enumerate(m5l["top_20_global"][:15], start=1):
        lines.append(
            f"| {idx_a} | `{a['country_iso3']}` | {a['year_ref']} | {_fmt_signed(a['z_score'], 4)} | `{a['family']}` | `{a['tensor_id']}` |"
        )

    lines.extend(
        [
            "",
            f"### 4.2 Top 15 Choques Globales de Velocidad (`3B.5`, `|z_vel_mad| >= 3.0`; Total `{m5v['n_total_virgin']}` vírgenes: `{m5v['n_tipo_a_virgin']}` `Tipo A` vs `{m5v['n_tipo_b_virgin']}` `Tipo B`)",
            "",
            f"- **Años pico de choques de velocidad:** "
            + ", ".join(f"`{d['year']}` (`{d['count']}`)" for d in m5v["top_10_years"][:6])
            + ". El mayor choque `Tipo A` global es **`ESP 1996` (`ESP_CIS_SYMPATHY_QUARTERLY`, `z_vel=+7.2752`)**, seguido de `IRL 1927` (`-5.0038`), `ESP 2008` (`-4.7014`), `ESP 2000` (`-4.6364`) y `GRC 2012` (`-4.0069`).",
            "",
            "| Rango | País | Año | `z_vel_mad` | Clase | Familia | Tensor |",
            "| ---: | :--- | ---: | ---: | :---: | :--- | :--- |",
        ]
    )
    for idx_v, v in enumerate(m5v["top_20_global"][:15], start=1):
        lines.append(
            f"| {idx_v} | `{v['country_iso3']}` | {v['year_ref']} | {_fmt_signed(v['z_vel_mad'], 4)} | `Tipo {v['causal_class']}` | `{v['family']}` | `{v['tensor_id']}` |"
        )

    lines.extend(
        [
            "",
            f"### 4.3 Acoplamientos Cruzados `3B.1`: Filtro Anti-Tautología (`{m1['n_independent_cross_dataset_couplings']}/{m1['n_significant_screened_q010']}` Independientes)",
            "",
            f"- De `{m1['n_pairs_evaluated_virgin']}` pares evaluados (`{m1['n_significant_screened_q010']}` con `q_exploratory <= 0.10`), "
            f"**`{m1['shared_ecosystem_share_pct']:.1f}%` (`{m1['n_significant_screened_q010'] - m1['n_independent_cross_dataset_couplings']}` pares)** "
            f"comparten ecosistema de datos (`EXACT_SHARED_CHANNEL_OR_VDEM_INST_EROSION = {m1['ecosystem_category_counts'].get('EXACT_SHARED_CHANNEL_OR_VDEM_INST_EROSION', 0)}`, "
            f"`SAME_DATASET = {m1['ecosystem_category_counts'].get('SAME_DATASET_DIFF_CONSTRUCT', 0)}`, "
            f"`MARPOR_ECOSYSTEM = {m1['ecosystem_category_counts'].get('MARPOR_ECOSYSTEM_CROSS_FAMILY', 0)}`, "
            f"`VDEM_ECOSYSTEM = {m1['ecosystem_category_counts'].get('VDEM_ECOSYSTEM_CROSS_FAMILY', 0)}`).",
            f"- Los **`{m1['n_independent_cross_dataset_couplings']}` acoplamientos genuinamente entre bases independientes** "
            f"se concentran en `{len(m1['independent_cross_dataset_countries'])}` democracias `WEST` (top 12 abajo):",
            "",
            "| País | Familia A | Familia B | `N_común` | `max_|CCF|` | `MI (nats)` | `q_exp` |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for c in m1["all_independent_cross_dataset_couplings"][:12]:
        lines.append(
            f"| `{c['country_iso3']}` | `{c['family_a']}` | `{c['family_b']}` | {c['n_common_years']} | "
            f"{_fmt(c['max_abs_ccf'], 5)} | {_fmt(c['max_gaussian_copula_mi_nats'], 5)} | {_fmt(c['q_exploratory'], 4)} |"
        )

    lines.extend(
        [
            "",
            f"### 4.4 Fricción Institucional de Coalición/Minoría (`3B.2`, `speed_ratio_friction_over_unified`)",
            "",
            f"- **Resumen global (`{m2['n_ok_virgin']}` series `OK` de `{m2['n_series_checked_virgin']}`; `{m2['n_insufficient_null_virgin']}` `null` bajo `G3-V2-RT17`):** "
            f"mediana **`{m2['ratio_stats_virgin']['median']:.5f}`**, media **`{m2['ratio_stats_virgin']['mean']:.5f}`** (fuerte asimetría derecha), "
            f"con **`{m2['n_ratio_gt_1']}/{m2['n_ok_virgin']}` (`{m2['pct_ratio_gt_1']:.1f}%`) > 1.0** — la fricción de coalición/minoría **frena** la velocidad en la mayoría de series partidistas (`VPARTY` medianas `0.419–0.749`, `PARLGOV 0.879`) pero **amplifica** choques de erosión (`INST_EROSION_ANNUAL` mediana `1.2395`) y aprobación en transiciones (`MEX EAD 30.27303`).",
            f"- **Contraste espejo `USA` (`{m2['usa_mirror']['n_ok']}/{m2['usa_mirror']['n_series_checked']}` `OK`):** "
            f"el gobierno dividido en `USA` acelera **`{m2['usa_mirror']['n_ratio_gt_1']}/{m2['usa_mirror']['n_ok']}` (`{m2['usa_mirror']['pct_ratio_gt_1']:.1f}%`)** series "
            f"(mediana **`{m2['usa_mirror']['ratio_stats']['median']:.5f}`**), pero se invierte en V-Dem (`VDEM_IDEOL 0.3336`, `USA_INST_EROSION 0.4836`, `VDEM_INST 0.5789`).",
            "",
            "| Extremo | País | Familia | `n_fric` | `n_unif` | `v_fric` | `v_unif` | `ratio (fric/unif)` |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for r in m2["top_12_highest_friction_amplifiers"][:8]:
        lines.append(
            f"| Amplificador | `{r['country_iso3']}` | `{r['family']}` | {r['n_friction_obs']} | {r['n_unified_obs']} | "
            f"{_fmt(r['mean_speed_friction'], 5)} | {_fmt(r['mean_speed_unified'], 5)} | **{r['speed_ratio_friction_over_unified']:.5f}** |"
        )
    for r in m2["top_10_lowest_friction_dampers"][:5]:
        lines.append(
            f"| Amortiguador | `{r['country_iso3']}` | `{r['family']}` | {r['n_friction_obs']} | {r['n_unified_obs']} | "
            f"{_fmt(r['mean_speed_friction'], 5)} | {_fmt(r['mean_speed_unified'], 5)} | `{r['speed_ratio_friction_over_unified']:.5f}` |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 5. Clústeres Transnacionales y Patrones Ocultos (`Unknown Unknowns`) — `{EMERGENT_LABEL}`",
            "",
        ]
    )
    for cl in s5:
        lines.append(f"### `{cl['cluster_id']}` — {cl['title']}")
        lines.append(f"- **Países clave:** `{', '.join(cl['countries'])}`")
        lines.append(f"- **Hallazgo (`{cl['epistemic_label']}`):** {cl['finding']}")
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            f"## 6. Entradas Listas para Cámara `3C` (Verificadas con DOIs Reales, `G3-V2-RT13`) — `{EMERGENT_LABEL}`",
            "",
        ]
    )
    for ent in s6:
        lines.append(f"### `{ent['target_id']}`")
        lines.append(f"- **`question_ref`:** `{ent['question_ref']}` | **`claimed_3a_verdict`:** `{ent['claimed_3a_verdict']}`")
        lines.append(f"- **Resumen empírico inmutable:** {ent['empirical_summary_immutable']}")
        lines.append("- **Fuentes verificadas:**")
        for src in ent["convergent_or_contextual_sources"]:
            lines.append(f"  - `{src['source_kind']}`: `{src['identifier_or_url']}` — {src['title_or_description']}")
        lines.append("- **Explicaciones rivales y contradicciones (anti-cherry-picking):**")
        for riv in ent["rival_explanations_and_contradictions"]:
            lines.append(f"  - {riv}")
        lines.append("")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main CLI entrypoint
# ---------------------------------------------------------------------------

def run_analysis(project_root: Path) -> Dict[str, Any]:
    c3a_dir = project_root / "reports" / "gate3_stage2_global" / "chamber_3a"
    c3b_dir = project_root / "reports" / "gate3_stage2_global" / "chamber_3b"
    s1_c3a_dir = project_root / "reports" / "gate3_stage1_usa" / "chamber_3a"

    # Verify sealed digests (read-only)
    h_rec3a = _verify_sha256_sidecar(c3a_dir / "3a_execution_receipt.json", c3a_dir / "3a_execution_receipt.sha256")
    h_scan3b = _verify_sha256_sidecar(c3b_dir / "3b_emergence_scan.json", c3b_dir / "3b_emergence_scan.sha256")
    h_s1_rec = _verify_sha256_sidecar(s1_c3a_dir / "3a_execution_receipt.json", s1_c3a_dir / "3a_execution_receipt.sha256")

    receipt_3a = _load_json(c3a_dir / "3a_execution_receipt.json")
    verdicts_3a = _load_json(c3a_dir / "3a_manifesto_verdicts.json")
    spells_3a = _load_json(c3a_dir / "3a_spell_results.json")
    usa_3a = _load_json(c3a_dir / "3a_usa_post_stage1_benchmark.json")
    scan_3b = _load_json(c3b_dir / "3b_emergence_scan.json")
    stage1_spells_3a = _load_json(s1_c3a_dir / "3a_spell_results.json")
    stage1_verdicts_3a = _load_json(s1_c3a_dir / "3a_manifesto_verdicts.json")

    # Cross-check artifact hashes recorded inside 3a_execution_receipt.json
    art_hashes = receipt_3a.get("artifact_sha256") or {}
    for fname in ("3a_manifesto_verdicts.json", "3a_spell_results.json", "3a_usa_post_stage1_benchmark.json"):
        actual = _sha256_file(c3a_dir / fname)
        expected = art_hashes.get(fname)
        if expected and actual != expected:
            raise ValueError(f"Tampered sealed 3A artifact {fname}: expected {expected}, got {actual}")

    sec1 = build_hooke_wsindy_section(spells_3a, usa_3a, scan_3b, stage1_spells_3a)
    sec2 = build_break_asymmetry_section(scan_3b, usa_3a)
    sec3 = build_subspace_rotation_section(scan_3b)
    sec4 = build_shocks_couplings_friction_section(scan_3b)
    sec5 = build_clusters_section(sec1, sec2, sec3, sec4)
    sec6 = build_chamber_3c_ready_entries()

    sealed_verdicts = {
        qk: str((verdicts_3a.get("questions") or {}).get(qk, {}).get("verdict", "N/A"))
        for qk in ("Q1_GLOBAL", "Q2_GLOBAL", "Q3_GLOBAL", "Q4_GLOBAL", "Q5_GLOBAL", "Q6_GLOBAL")
    }
    stage1_verdicts = {
        qk: str((stage1_verdicts_3a.get("questions") or {}).get(qk, {}).get("verdict", "N/A"))
        for qk in sorted((stage1_verdicts_3a.get("questions") or {}).keys())
    }

    payload: Dict[str, Any] = {
        "metadata": {
            "schema": SCHEMA_VERSION,
            "stage_id": str(receipt_3a.get("stage_id", "STAGE2_GLOBAL_47")),
            "mandatory_epistemic_label": EMERGENT_LABEL,
            "modifies_3a_or_3b_math": False,
            "s2_oos_files_opened_by_script": 0,
            "prereg_sha256": receipt_3a.get("prereg_sha256"),
            "sealed_3a_verdicts_immutable": sealed_verdicts,
            "stage1_usa_v12_verdicts_reference": stage1_verdicts,
            "input_provenance_sha256": {
                "3a_execution_receipt.json": h_rec3a,
                "3a_manifesto_verdicts.json": _sha256_file(c3a_dir / "3a_manifesto_verdicts.json"),
                "3a_spell_results.json": _sha256_file(c3a_dir / "3a_spell_results.json"),
                "3a_usa_post_stage1_benchmark.json": _sha256_file(c3a_dir / "3a_usa_post_stage1_benchmark.json"),
                "3b_emergence_scan.json": h_scan3b,
                "stage1_usa_3a_execution_receipt.json": h_s1_rec,
                "stage1_usa_3a_spell_results.json": _sha256_file(s1_c3a_dir / "3a_spell_results.json"),
            },
        },
        "section_1_hooke_wsindy_physical_synthesis": sec1,
        "section_2_break_asymmetry_tipo_a_vs_tipo_b": sec2,
        "section_3_subspace_rotation_rile_vs_galtan": sec3,
        "section_4_shocks_couplings_and_friction": sec4,
        "section_5_cross_country_clusters_and_unknown_unknowns": sec5,
        "section_6_chamber_3c_ready_entries": sec6,
    }

    out_json = c3b_dir / "3b_deep_dive_post_seal.json"
    out_md = c3b_dir / "3b_deep_dive_post_seal.md"
    json_sha = _write_json_lf(out_json, payload)
    md_text = render_markdown_report(payload)
    md_sha = _write_text_lf(out_md, md_text)

    return {
        "status": "OK_3B_PLUS_DEEP_DIVE_GENERATED",
        "mandatory_epistemic_label": EMERGENT_LABEL,
        "s2_oos_files_opened_by_script": 0,
        "output_json": str(out_json),
        "output_json_sha256": json_sha,
        "output_md": str(out_md),
        "output_md_sha256": md_sha,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Stage 2 Global 3B+ Post-Seal Deep-Dive reports.")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory.",
    )
    args = parser.parse_args(argv)
    summary = run_analysis(args.project_root.resolve())
    print(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
