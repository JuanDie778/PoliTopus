"""Construcción, previsualización (`--preview`) y sellado criptográfico (`--seal`) de `PREREGISTRO_v1.json`.

Respetando `Q4 = A`, el modo `--preview` (por defecto) escribe únicamente el borrador en
`reports/gate2/preregistro_v1_draft.json` + `reports/gate2/preregistro_v1_preview.md` sin crear
ni tocar `docs/PREREGISTRO_v1.json` hasta recibir aprobación humana explícita.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.engine_bridge import PINNED_SHA256
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf


class PreregSealError(RuntimeError):
    """Error de integridad o precondición incumplida al construir/verificar el prerregistro."""


def build_preregistro_v1_payload(
    *,
    project_root: Path | None = None,
    cfg: Gate2Config | None = None,
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    conf = cfg or Gate2Config()

    spec_path = root / "docs" / "DATA_QUALITY_SPEC.md"
    splits_path = root / "data" / "canonical" / "splits_manifest.json"
    canon_path = root / "data" / "canonical" / "gate1_canonical_manifest.json"
    oracle_path = root / "reports" / "gate2" / "oracle_battery.json"
    s1dev_path = root / "reports" / "gate2" / "s1dev_calibration.json"
    rt_path = root / "reports" / "gate2" / "redteam_gate2.json"

    for req_p in (spec_path, splits_path, canon_path, oracle_path, s1dev_path, rt_path):
        if not req_p.is_file():
            raise PreregSealError(f"Artefacto obligatorio ausente antes de prerregistrar: '{req_p}'.")

    oracle_data = json.loads(oracle_path.read_text(encoding="utf-8"))
    s1dev_data = json.loads(s1dev_path.read_text(encoding="utf-8"))
    rt_data = json.loads(rt_path.read_text(encoding="utf-8"))

    if not bool(oracle_data.get("summary", {}).get("all_nulls_fpr_le_005", False)):
        raise PreregSealError(
            f"Bloqueo de salida Gate 2: alguna celda nula supera FPR > 0.05: "
            f"{oracle_data.get('summary', {}).get('failing_null_cells')}"
        )
    if rt_data.get("verdict") != "PASS_ZERO_LEAKS":
        raise PreregSealError("Bloqueo de salida Gate 2: Red Team no está en PASS_ZERO_LEAKS.")

    return {
        "prereg_version": "v1.0",
        "project": "PoliTopus",
        "anchors": {
            "git_commit_gate1_sealed": "6363175",
            "data_quality_spec_v1_1_sha256": sha256_file(spec_path),
            "splits_manifest_sha256": sha256_file(splits_path),
            "gate1_canonical_manifest_sha256": sha256_file(canon_path),
            "oracle_battery_json_sha256": sha256_file(oracle_path),
            "s1dev_calibration_json_sha256": sha256_file(s1dev_path),
            "redteam_gate2_json_sha256": sha256_file(rt_path),
            "engine_bridge": {
                "mode": "live_plus_sealed_snapshot",
                "pinned_sha256": dict(sorted(PINNED_SHA256.items())),
            },
        },
        "config": conf.to_canonical_dict(),
        "decision_rules": {
            "CICLO_DETECTADO": {
                "conditions_all_required": [
                    f"gls_p_value <= {conf.alpha_level} en conjugate_2d y gls_p_value <= {conf.cycle_kinematic_gls_alpha} en modo cinemático 1D (REDFIT sobre Z(f)=-ln(1-P_GLS) suavizado Daniell frente a CAR(2) sobreamortiguado)",
                    f"r_cycles_in_span >= {conf.min_r_cycles_for_detection}",
                    f"rotación en el par conjugado natural: en conjugate_2d requiere QUIRALIDAD_DETECTADA, |L_z| > {conf.min_lz_conjugate_2d} y winding >= {conf.min_winding_conjugate_2d}; en familias (I, P)/competition_2d evalúa (Ĩ, -dĨ/dt_norm) con |L_z| > {conf.min_lz_kinematic} y winding >= {conf.min_winding_kinematic} sin exigir área neta en (I, P)",
                    f"autovalores complejos robustos: cuantil 10% de |Im(lambda)| > 1e-4 y prob_complex >= {conf.bag_complex_prob_conjugate} en conjugate_2d (>= {conf.bag_complex_prob_kinematic} o J_raw Im > 1e-4 en modo cinemático)",
                    f"concordancia de período max(T_GLS/T_ODE, T_ODE/T_GLS) <= {conf.period_concordance_max_ratio}",
                ],
                "hypothesis": "H1a",
            },
            "QUIRALIDAD_DETECTADA": {
                "conditions_all_required": [
                    "pair_mode == 'conjugate_2d'",
                    f"chirality_2d_p_value <= {conf.chirality_alpha} (B={conf.chirality_n_surrogates}) frente a CAR(2) 2D reversible (car2_2d_reversible_batch) sobre modos propios ortogonales instantáneos tras ols_detrend_batch simétrico",
                ],
                "hypothesis": "H1b",
            },
            "DERIVA_PERIODO_DETECTADA": {
                "conditions_all_required": [
                    "cycle_detected == True (condicionado estrictamente a oscilación genuina H1a)",
                    "cresta WWZ continua por interpolación parabólica de 3 puntos dentro del COI (N_eff >= 5)",
                    f"|period_drift_slope_yr_per_yr| > 0.035 y period_drift_p_value <= {conf.wwz_drift_alpha} (B={conf.wwz_drift_n_surrogates}) con estadístico pivotal t_HAC de Newey-West frente a IAAFT (CV_dt < 0.05) o subrogados armónicos estacionarios + CAR(2) (CV_dt >= 0.05)",
                ],
                "hypothesis": "Manifiesto Q4",
            },
            "CURVATURA_EXTREMOS_DETECTADA": {
                "conditions_all_required": [
                    "pair_mode == 'ideology_polarization' y gamma = d^2 P / dI^2 > 0 controlado por tendencia lineal",
                    f"condición de dos polos de Lind-Mehlum: pendiente izquierda < 0 en q{int(conf.extremes_vertex_quantile_bounds[0]*100)}(I) y derecha > 0 en q{int(conf.extremes_vertex_quantile_bounds[1]*100)}(I)",
                    f"p_value <= {conf.extremes_alpha} (B={conf.extremes_n_surrogates}) en bootstrap pivotal HAC Newey-West bajo nulo lineal CAR(2)",
                ],
                "hypothesis": "H1c",
            },
            "SYNC_EXCESO": {
                "conditions_all_required": [
                    "fase geométrica atan2(-dĨ/dt_norm, Ĩ) en familias (I, P)/VDEM_INST y atan2(Ỹ, X̃) en conjugate_2d sobre años comunes exactos",
                    f"p_value <= {conf.kuramoto_alpha} (B={conf.kuramoto_n_surrogates}) de R_mean frente a paneles de subrogados independientes por país (IAAFT si CV_dt < 0.05)",
                ],
                "hypothesis": "H1b / Manifiesto Q2",
            },
            "ALERTA_CSD_DETECTADA": {
                "conditions_all_required": [
                    "causal_class == 'A' estricto (prohibido en Tipo B)",
                    f"tau_re_lambda_2d > 0 y p_value_2d <= {conf.alpha_level} (B={conf.seismograph_n_surrogates}) en prefijos causales cut_t < event_t",
                ],
                "hypothesis": "H1d",
            },
            "epistemic_safeguards": {
                "INCONCLUSO_BAJO_FRONTERA": "Emitido cuando N_obs o el diseño caen bajo la frontera de potencia >= 0.85 en GSJS; prohibido interpretarlo como ausencia de ciclo.",
                "INCONCLUSO_NO_ROBUSTO_PESIMISTA": "Emitido cuando una familia cae < 0.85 de sensibilidad bajo MEAN_SE2 y no detecta ciclo (Q2 = A).",
            },
        },
        "oracle_validation_summary": oracle_data["summary"],
        "s1dev_stability_summary": s1dev_data["summary"],
        "gate3_analysis_plan": {
            "zero_retuning": True,
            "single_master_run": True,
            "multiple_testing": {
                "method": "Benjamini-Hochberg_FDR",
                "q_threshold": conf.fdr_q_gate3,
                "fdr_families": [
                    "F1_H1a_cycles_S2_OOS_and_S3_ERA",
                    "F2_H1b_chirality_and_kuramoto_sync",
                    "F3_H1c_horseshoe_extremes_curvature",
                    "F4_H1d_causal_seismograph_Tipo_A",
                ],
            },
            "hypotheses_scope": {
                "H1a": "Contraste ciego de CICLO_DETECTADO en S2_OOS (incluidos ESP, COL, CEE_8 y resto de 42 países) y S3_ERA (1996-2026 y <1945); nulos IAAFT en malla uniforme / CAR(2)+OU continuo + block bootstrap en malla irregular.",
                "H1b": "Quiralidad L_z en USA_THERMOSTAT_BIENNIAL (S3_ERA 1996-2024) y sincronización de Kuramoto R(t) inter-país sobre canastas fijas BALANCED_POST1950 / BALANCED_POST1980 y UNBALANCED_RC.",
                "H1c": "Curvatura simétrica d^2P/dI^2 > 0 e índice de asimetría entre polos en VDEM_IDEOL, VPARTY_ELECTION y VOTEVIEW_HOUSE.",
                "H1d": {
                    "active_operational_family": "PARLGOV_COMPETITION (Tipo A, Re(lambda_max) vs Scheffer 1D en cut_t < crisis_t)",
                    "ideological_tipo_a_status": "DEFERRED_PENDING_MARPOR_TIPO_A",
                },
            },
            "manifesto_questions_mapping": {
                "Q1_western_rightward_turn": "Posición de fase y velocidad orbital actual en WEST_DEM (BALANCED_POST1950/1980 vs UNBALANCED_RC) y S3_ERA nacional.",
                "Q2_global_synchronization": "Exceso de Kuramoto R(t) - q95(nulo) pre-1995 vs era digital 1996-2025, con control LOCO y máscara de shocks globales.",
                "Q3_spain_colombia_mirror": "Comparación ciega de retrato de fases, período, desfase angular y curvatura H1c entre ESP (1977-2025) y COL (1959-2025) en S2_OOS.",
                "Q4_historical_acceleration": "Pendiente dT/dt sobre cresta WWZ Morlet dentro del COI en series largas seculares.",
                "Q5_extremes_similarity": "Prueba H1c (gamma > 0 + Lind-Mehlum dos polos) e índice de asimetría de polarización e impacto institucional.",
            },
        },
        "seeds": {
            "master_seed": conf.master_seed,
        },
    }


def render_prereg_preview_markdown(payload: Dict[str, Any], draft_sha: str) -> str:
    anc = payload["anchors"]
    s_or = payload["oracle_validation_summary"]
    s_s1 = payload["s1dev_stability_summary"]
    lines = [
        "# Borrador Pre-Sellado de `PREREGISTRO_v1` (`Q4 = A` — Pendiente de Aprobación Humana)",
        "",
        f"- **Borrador JSON:** `reports/gate2/preregistro_v1_draft.json` (`SHA-256 = {draft_sha}`)",
        "- **Estado de `docs/PREREGISTRO_v1.json`:** **NO SELLADO** (esperando revisión humana antes de abrir Gate 3).",
        "",
        "## 1. Anclas Criptográficas Verificadas",
        "",
        f"- `git_commit_gate1_sealed`: `{anc['git_commit_gate1_sealed']}`",
        f"- `DATA_QUALITY_SPEC.md (v1.1)`: `{anc['data_quality_spec_v1_1_sha256']}`",
        f"- `splits_manifest.json`: `{anc['splits_manifest_sha256']}`",
        f"- `gate1_canonical_manifest.json`: `{anc['gate1_canonical_manifest_sha256']}`",
        f"- `oracle_battery.json`: `{anc['oracle_battery_json_sha256']}`",
        f"- `s1dev_calibration.json`: `{anc['s1dev_calibration_json_sha256']}`",
        f"- `redteam_gate2.json`: `{anc['redteam_gate2_json_sha256']}`",
        "",
        "## 2. Certificación de Compuerta 2",
        "",
        f"- **Especificidad nula (`FPR <= 0.05` en todas las celdas):** `{s_or['all_nulls_fpr_le_005']}` "
        f"(máx ciclo `{s_or['max_cycle_fpr']:.4f}`, máx quiralidad `{s_or['max_chirality_fpr']:.4f}`, "
        f"máx herradura `{s_or['max_horseshoe_fpr']:.4f}`, máx deriva `WWZ` `{s_or['max_drift_fpr']:.4f}`, "
        f"máx panel `{s_or['max_panel_independent_fpr']:.4f}`).",
        f"- **Estabilidad en `S1_DEV` (`16` tensores):** `{s_s1['n_stable_tensors']}/{s_s1['n_tensors_loaded']}` estables (`>= 0.80`), "
        f"`{s_s1['n_regime_concordant']}/{s_s1['n_tensors_loaded']}` concordantes entre `GSJS` y `MEAN_SE2`.",
        "- **Acotamiento explícito de `H1d`:** activo en `PARLGOV_COMPETITION` (`Tipo A`); canal ideológico `Tipo A` declarado `DEFERRED_PENDING_MARPOR_TIPO_A`.",
        "",
        "## 3. Comando de Sellado Definitivo (Tras tu Aprobación)",
        "",
        "```powershell",
        "uv run python -m politopus.runners.seal_prereg --seal",
        "uv run python -m politopus.runners.seal_prereg --verify",
        "```",
    ]
    return "\n".join(lines) + "\n"


def write_prereg_draft(project_root: Path | None = None) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    payload = build_preregistro_v1_payload(project_root=root)
    draft_json = root / "reports" / "gate2" / "preregistro_v1_draft.json"
    draft_md = root / "reports" / "gate2" / "preregistro_v1_preview.md"
    sha_j = write_json_lf(draft_json, payload)
    write_text_lf(draft_md, render_prereg_preview_markdown(payload, sha_j))
    return {"mode": "preview_draft", "draft_path": str(draft_json), "sha256": sha_j}


def _assert_no_anchor_drift_vs_draft(root: Path) -> None:
    """
    Candado anti-sellado accidental: si existe `reports/gate2/preregistro_v1_draft.json` y alguna
    ancla en disco (`DATA_QUALITY_SPEC.md`, `splits_manifest.json`, `gate1_canonical_manifest.json`,
    etc.) cambió después de generar ese borrador (ej. actualización Gate 1 v1.2a), bloquea `--seal`
    exigiendo recalibrar y previsualizar Gate 2 v1.2 antes de congelar cualquier prerregistro.
    """
    draft_json = root / "reports" / "gate2" / "preregistro_v1_draft.json"
    if not draft_json.is_file():
        return
    draft_data = json.loads(draft_json.read_text(encoding="utf-8"))
    anc = draft_data.get("anchors", {})
    anchor_paths = {
        "data_quality_spec_v1_1_sha256": root / "docs" / "DATA_QUALITY_SPEC.md",
        "splits_manifest_sha256": root / "data" / "canonical" / "splits_manifest.json",
        "gate1_canonical_manifest_sha256": root / "data" / "canonical" / "gate1_canonical_manifest.json",
        "oracle_battery_json_sha256": root / "reports" / "gate2" / "oracle_battery.json",
        "s1dev_calibration_json_sha256": root / "reports" / "gate2" / "s1dev_calibration.json",
        "redteam_gate2_json_sha256": root / "reports" / "gate2" / "redteam_gate2.json",
    }
    drifted = []
    for k, p in anchor_paths.items():
        if not p.is_file() or anc.get(k) != sha256_file(p):
            drifted.append(k)
    if drifted:
        raise PreregSealError(
            "Candado anti-deriva activo: las anclas en disco difieren del borrador preview vigente "
            f"({', '.join(drifted)}). Prohibido sellar PREREGISTRO_v1.json tras actualizar Gate 1 v1.2a "
            "sin recalibrar primero Gate 2 v1.2."
        )


def seal_preregistro_v1(project_root: Path | None = None) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    _assert_no_anchor_drift_vs_draft(root)
    payload = build_preregistro_v1_payload(project_root=root)
    target_json = root / "docs" / "PREREGISTRO_v1.json"
    target_sha = root / "docs" / "PREREGISTRO_v1.sha256"
    sha_hex = write_json_lf(target_json, payload)
    write_text_lf(target_sha, f"{sha_hex}  PREREGISTRO_v1.json\n")
    return {"mode": "sealed", "prereg_path": str(target_json), "sha256": sha_hex}


def verify_preregistro_v1(project_root: Path | None = None) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    target_json = root / "docs" / "PREREGISTRO_v1.json"
    target_sha = root / "docs" / "PREREGISTRO_v1.sha256"
    if not target_json.is_file() or not target_sha.is_file():
        raise PreregSealError("PREREGISTRO_v1.json o su archivo .sha256 no existen.")

    recorded = target_sha.read_text(encoding="utf-8").strip().split()[0]
    actual = sha256_file(target_json)
    if recorded != actual:
        raise PreregSealError(
            f"Violación de sello SHA-256 en PREREGISTRO_v1.json: esperado {recorded}, actual {actual}."
        )

    data = json.loads(target_json.read_text(encoding="utf-8"))
    anc = data["anchors"]
    checks = {
        "data_quality_spec_v1_1_sha256": root / "docs" / "DATA_QUALITY_SPEC.md",
        "splits_manifest_sha256": root / "data" / "canonical" / "splits_manifest.json",
        "gate1_canonical_manifest_sha256": root / "data" / "canonical" / "gate1_canonical_manifest.json",
    }
    for key, fpath in checks.items():
        if anc.get(key) != sha256_file(fpath):
            raise PreregSealError(f"Deriva detectada en ancla '{key}' respecto a '{fpath}'.")

    return {"verified": True, "sha256": actual}


def main() -> None:
    parser = argparse.ArgumentParser(description="Previsualización o sellado de PREREGISTRO_v1.json.")
    grp = parser.add_mutually_exclusive_group()
    grp.add_argument("--preview", action="store_true", help="Genera borrador sin sellar docs/PREREGISTRO_v1.json.")
    grp.add_argument("--seal", action="store_true", help="Escribe y sella docs/PREREGISTRO_v1.json + .sha256.")
    grp.add_argument("--verify", action="store_true", help="Verifica el sello SHA-256 de docs/PREREGISTRO_v1.json.")
    args = parser.parse_args()

    if args.seal:
        out = seal_preregistro_v1()
        print(f"[PREREG SEALED] {out['prereg_path']} sha256={out['sha256']}")
    elif args.verify:
        out = verify_preregistro_v1()
        print(f"[PREREG VERIFIED] sha256={out['sha256']}")
    else:
        out = write_prereg_draft()
        print(f"[PREREG PREVIEW DRAFT] {out['draft_path']} sha256={out['sha256']}")


if __name__ == "__main__":
    main()
