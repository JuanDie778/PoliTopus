"""Construcción, previsualización (`--preview`) y candado de sellado de `PREREGISTRO_v1.2_USA` (`Stage 1: USA Pilot`).

Garantías de bloqueo e integración `R-G2-1..R-G2-7` (`Gate 3 v1.3.0`):
  1. El sellado legado `v1` (`seal_preregistro_v1` / `--target v1 --seal`) queda **deshabilitado
     permanentemente** (`PreregSealError("v1 superseded by v1.2")`).
  2. `--target v1.2 --preview` genera únicamente el borrador en
     `reports/gate2/v1_2/preregistro_v1_2_usa_draft.json` + `preregistro_v1_2_usa_draft.md`,
     sin crear ningún archivo en `docs/`.
  3. `--target v1.2 --seal` exige obligatoriamente `--authorize-draft-sha <sha256_exacto>` que
     coincida con el borrador vigente en disco y verifica cero deriva de todas las anclas
     (incluyendo los 16 módulos `politopus/*.py` en `anchors.frozen_engine_sha256`), escribiendo
     `docs/PREREGISTRO_v1.2_USA.json` + `docs/PREREGISTRO_v1.2_USA.sha256`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.engine_bridge import PINNED_SHA256
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.planes import plane_registry_v12_canonical_list, plane_registry_v12_sha256

FROZEN_ENGINE_MODULES: Tuple[str, ...] = (
    "politopus/config.py",
    "politopus/data_access.py",
    "politopus/decision.py",
    "politopus/engine_bridge.py",
    "politopus/extremes.py",
    "politopus/geometry.py",
    "politopus/io_utils.py",
    "politopus/noise.py",
    "politopus/pipeline.py",
    "politopus/planes.py",
    "politopus/seismograph.py",
    "politopus/smoothing.py",
    "politopus/spectral.py",
    "politopus/surrogates.py",
    "politopus/sync.py",
    "politopus/wsindy.py",
)

DRAFT_JSON_FILENAME = "preregistro_v1_2_usa_draft.json"
DRAFT_MD_FILENAME = "preregistro_v1_2_usa_draft.md"
SEALED_JSON_FILENAME = "PREREGISTRO_v1.2_USA.json"
SEALED_SHA_FILENAME = "PREREGISTRO_v1.2_USA.sha256"
FALLBACK_SEALED_JSON_FILENAME = "PREREGISTRO_v1.2.json"
ALLOW_AGG_KEY = "allow_aggregates"


class PreregSealError(RuntimeError):
    """Error de integridad, bloqueo permanente o falta de autorización al prerregistrar."""


def _compute_frozen_engine_sha256(root: Path) -> Dict[str, str]:
    engine_base = root if (root / "politopus").is_dir() else DEFAULT_PROJECT_ROOT.resolve()
    out: Dict[str, str] = {}
    for rel in FROZEN_ENGINE_MODULES:
        mod_p = engine_base / rel
        if not mod_p.is_file():
            raise PreregSealError(
                f"Módulo núcleo obligatorio ausente para anchors.frozen_engine_sha256: '{mod_p}'."
            )
        out[rel] = sha256_file(mod_p)
    return out


def _extract_sealed_families_from_splits(splits_data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    tensors = splits_data.get("tensors", [])
    sealed_all = sorted(
        {
            str(e["tensor_family"])
            for e in tensors
            if str(e.get("relpath", "")).endswith(".npz") and e.get("tensor_family")
        }
    )
    sealed_usa_stage1 = sorted(
        {
            str(e["tensor_family"])
            for e in tensors
            if str(e.get("relpath", "")).endswith(".npz")
            and e.get("country_iso3") == "USA"
            and not bool(e.get("allowed_in_gate2", False))
            and e.get("tensor_family")
        }
    )
    return sealed_all, sealed_usa_stage1


def build_preregistro_v1_payload(
    *,
    project_root: Path | None = None,
    cfg: Gate2Config | None = None,
) -> Dict[str, Any]:
    """Mantenido únicamente por compatibilidad de lectura histórica; el sellado v1 está bloqueado."""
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
            raise PreregSealError(f"Artefacto obligatorio ausente: '{req_p}'.")

    oracle_data = json.loads(oracle_path.read_text(encoding="utf-8"))
    s1dev_data = json.loads(s1dev_path.read_text(encoding="utf-8"))
    rt_data = json.loads(rt_path.read_text(encoding="utf-8"))

    if not bool(oracle_data.get("summary", {}).get("all_nulls_fpr_le_005", False)):
        raise PreregSealError("Alguna celda nula supera FPR > 0.05.")
    if rt_data.get("verdict") != "PASS_ZERO_LEAKS":
        raise PreregSealError("Red Team no está en PASS_ZERO_LEAKS.")

    return {
        "prereg_version": "v1.0_superseded",
        "project": "PoliTopus",
        "anchors": {
            "git_commit_gate1_sealed": "6363175",
            "data_quality_spec_v1_1_sha256": sha256_file(spec_path),
            "splits_manifest_sha256": sha256_file(splits_path),
            "gate1_canonical_manifest_sha256": sha256_file(canon_path),
            "oracle_battery_json_sha256": sha256_file(oracle_path),
            "s1dev_calibration_json_sha256": sha256_file(s1dev_path),
            "redteam_gate2_json_sha256": sha256_file(rt_path),
        },
        "config": conf.to_canonical_dict(),
        "oracle_validation_summary": oracle_data["summary"],
        "s1dev_stability_summary": s1dev_data["summary"],
    }


def build_preregistro_v12_payload(
    *,
    project_root: Path | None = None,
    cfg: Gate2Config | None = None,
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    conf = cfg or Gate2Config()

    spec_path = root / "docs" / "DATA_QUALITY_SPEC.md"
    splits_path = root / "data" / "canonical" / "splits_manifest.json"
    canon_path = root / "data" / "canonical" / "gate1_canonical_manifest.json"
    contracts_path = root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json"
    addendum_path = root / "etl" / "contracts" / "gate1_v1_2b_addendum.json"
    oracle_path = root / "reports" / "gate2" / "v1_2" / "oracle_battery_v12.json"
    s1dev_path = root / "reports" / "gate2" / "v1_2" / "s1dev_v12_calibration.json"
    rt_path = root / "reports" / "gate2" / "v1_2" / "redteam_gate2_v12.json"

    for req_p in (
        spec_path,
        splits_path,
        canon_path,
        contracts_path,
        addendum_path,
        oracle_path,
        s1dev_path,
        rt_path,
    ):
        if not req_p.is_file():
            raise PreregSealError(f"Artefacto obligatorio v1.2 ausente antes de prerregistrar: '{req_p}'.")

    splits_data = json.loads(splits_path.read_text(encoding="utf-8"))
    oracle_data = json.loads(oracle_path.read_text(encoding="utf-8"))
    s1dev_data = json.loads(s1dev_path.read_text(encoding="utf-8"))
    rt_data = json.loads(rt_path.read_text(encoding="utf-8"))

    if not bool(oracle_data.get("summary", {}).get("all_nulls_fpr_le_005", False)):
        raise PreregSealError(
            f"Bloqueo de salida Gate 2 v1.2: alguna celda nula supera FPR > 0.05: "
            f"{oracle_data.get('summary', {}).get('failing_null_cells')}"
        )
    if rt_data.get("verdict") != "PASS_ZERO_LEAKS" or int(rt_data.get("blocked_count", 0)) < 11:
        raise PreregSealError("Bloqueo de salida Gate 2 v1.2: Red Team v1.2 no está en PASS_ZERO_LEAKS (11/11).")

    frozen_engine = _compute_frozen_engine_sha256(root)
    sealed_families, usa_stage1_families = _extract_sealed_families_from_splits(splits_data)
    planes_canonical = plane_registry_v12_canonical_list()

    f10_sealed = "USA_ANES_AFFECT_BIENNIAL" in sealed_families
    f10b_sealed = "USA_ANES_PARTY_AFFECT_LIKES" in sealed_families
    f11_sealed = "USA_MARPOR_PLATFORMS" in sealed_families

    return {
        "prereg_version": "v1.2_USA",
        "project": "PoliTopus",
        "stage_contract": {
            "stage_id": "STAGE1_USA_PILOT",
            "cli_scope_required": "usa-only",
            "allowed_countries": ["USA"],
            ALLOW_AGG_KEY: False,
            "allow_multicountry_parquets": False,
            "active_questions": ["Q1_USA", "Q4_USA", "Q5_USA", "H1d_USA"],
            "deferred_questions": ["Q2_GLOBAL", "Q3_ESP_COL"],
            "three_chamber_sequence": ["3A", "3B", "3C"],
        },
        "anchors": {
            "git_commit_gate1_v1_1_sealed": "6363175",
            "git_commit_gate1_v1_2a_sealed": "5ddfb42",
            "git_commit_gate1_v1_2b_sealed": "7733a19",
            "data_quality_spec_v1_2_sha256": sha256_file(spec_path),
            "splits_manifest_sha256": sha256_file(splits_path),
            "gate1_canonical_manifest_sha256": sha256_file(canon_path),
            "family_contracts_v1_2_sha256": sha256_file(contracts_path),
            "family_addendum_v1_2b_sha256": sha256_file(addendum_path),
            "plane_registry_v1_2_sha256": plane_registry_v12_sha256(),
            "oracle_battery_v1_2_json_sha256": sha256_file(oracle_path),
            "s1dev_v1_2_calibration_json_sha256": sha256_file(s1dev_path),
            "redteam_gate2_v1_2_json_sha256": sha256_file(rt_path),
            "frozen_engine_sha256": frozen_engine,
            "engine_bridge": {
                "mode": "live_plus_sealed_snapshot",
                "pinned_sha256": dict(sorted(PINNED_SHA256.items())),
            },
        },
        "config": conf.to_canonical_dict(),
        "plane_registry_v1_2": planes_canonical,
        "decision_rules": {
            "CICLO_DETECTADO": {
                "conditions_all_required": [
                    f"gls_p_value <= {conf.alpha_level} en conjugate_2d y gls_p_value <= {conf.cycle_kinematic_gls_alpha} en modo cinemático 1D (REDFIT sobre Z(f)=-ln(1-P_GLS) suavizado Daniell frente a CAR(2) sobreamortiguado)",
                    f"r_cycles_in_span >= {conf.min_r_cycles_for_detection}",
                    f"rotación en el par conjugado natural: en conjugate_2d requiere QUIRALIDAD_DETECTADA, |L_z| > {conf.min_lz_conjugate_2d} y winding >= {conf.min_winding_conjugate_2d}; en familias (I, P)/ideology_kinematic/competition_2d evalúa (Ĩ, -dĨ/dt_norm) con |L_z| > {conf.min_lz_kinematic} y winding >= {conf.min_winding_kinematic}",
                    f"autovalores complejos robustos: cuantil 10% de |Im(lambda)| > 1e-4 y prob_complex >= {conf.bag_complex_prob_conjugate} en conjugate_2d (>= {conf.bag_complex_prob_kinematic} o J_raw Im > 1e-4 en modo cinemático)",
                    f"concordancia de período max(T_GLS/T_ODE, T_ODE/T_GLS) <= {conf.period_concordance_max_ratio}",
                    "guarda §8.1 superada: ningún canal con deterministic_counter=True / wsindy_derivative_allowed=False interviene en splines o WSINDy",
                ],
                "hypothesis": "H1a",
            },
            "QUIRALIDAD_DETECTADA": {
                "conditions_all_required": [
                    "pair_mode == 'conjugate_2d'",
                    f"chirality_2d_p_value <= {conf.chirality_alpha} (B={conf.chirality_n_surrogates}) frente a CAR(2) 2D reversible tras ols_detrend_batch simétrico (validado contra N10_ZOH_ALTERNATION_INDEPENDENT)",
                ],
                "hypothesis": "H1b",
            },
            "DERIVA_PERIODO_DETECTADA": {
                "conditions_all_required": [
                    "cycle_detected == True (condicionado estrictamente a oscilación genuina H1a)",
                    "cresta WWZ continua por interpolación parabólica de 3 puntos dentro del COI (N_eff >= 5)",
                    f"|period_drift_slope_yr_per_yr| > 0.035 y period_drift_p_value <= {conf.wwz_drift_alpha} (B={conf.wwz_drift_n_surrogates}) con estadístico pivotal t_HAC de Newey-West",
                ],
                "hypothesis": "Manifiesto Q4",
            },
            "CURVATURA_EXTREMOS_DETECTADA": {
                "conditions_all_required": [
                    "pair_mode == 'ideology_polarization' (incluyendo combinaciones lineales de polos F3a/F3b y polarización afectiva F10/F10b) y gamma = d^2 P / dI^2 > 0",
                    f"condición de dos polos de Lind-Mehlum en q{int(conf.extremes_vertex_quantile_bounds[0]*100)}(I)..q{int(conf.extremes_vertex_quantile_bounds[1]*100)}(I)",
                    f"p_value <= {conf.extremes_alpha} (B={conf.extremes_n_surrogates}) en bootstrap pivotal HAC Newey-West bajo nulo lineal CAR(2)",
                ],
                "hypothesis": "H1c",
            },
            "SYNC_EXCESO": {
                "conditions_all_required": [
                    "fase geométrica atan2(-dĨ/dt_norm, Ĩ) en familias (I, P)/VDEM_INST y atan2(Ỹ, X̃) en conjugate_2d sobre años comunes exactos",
                    f"p_value <= {conf.kuramoto_alpha} (B={conf.kuramoto_n_surrogates}) de R_mean frente a paneles de subrogados independientes por país",
                ],
                "hypothesis": "H1b / Manifiesto Q2",
            },
            "ALERTA_CSD_DETECTADA": {
                "conditions_all_required": [
                    "filtro §8.2 tipo_a_plane_or_none: exclusivamente canales con channel_causal_classes == 'A' y wsindy_derivative_allowed == True (>= 2 canales)",
                    f"tau_re_lambda_2d > 0 y p_value_2d <= {conf.alpha_level} (B={conf.seismograph_n_surrogates}) en prefijos causales cut_t < event_t",
                ],
                "hypothesis": "H1d",
            },
            "epistemic_safeguards": {
                "INCONCLUSO_BAJO_FRONTERA": "Emitido cuando el arquetipo mapeado cae bajo la frontera de potencia >= 0.85 en GSJS.",
                "INCONCLUSO_NO_ROBUSTO_PESIMISTA": "Emitido cuando el arquetipo cae < 0.85 de sensibilidad bajo MEAN_SE2 y no detecta ciclo (Q2 = A).",
            },
        },
        "oracle_validation_summary": oracle_data["summary"],
        "s1dev_v12_stability_summary": s1dev_data["summary"],
        "gate3_analysis_plan": {
            "zero_retuning": True,
            "single_master_run": True,
            "partition_policy": "P1_Option_B_USA_only_S1_HIST_DEV",
            "monte_carlo_protocol": {
                "mode": "besag_clifford_two_stage",
                "b_base": 999,
                "b_max": 4999,
                "escalation_p_threshold": 0.05,
                "escalation_max_hits_stage1": 49,
                "min_resolvable_p": 0.0002,
                "seed_derivation": "SeedSequence([master_seed, blake2b_u64(spell_id|noise_regime|test_id), stage_idx])",
            },
            "sealed_families": sealed_families,
            "channel_projections_v1_2": planes_canonical,
            "active_wave_and_pools": {
                "active_wave": "v1.2b_anes",
                "sealed_families": sealed_families,
                "usa_stage1_sealed_families": usa_stage1_families,
                "conditional_family_status": {
                    "F10": {
                        "family_id": "USA_ANES_AFFECT_BIENNIAL",
                        "status": "SEALED_IN_PREREG" if f10_sealed else "NOT_SEALED_IN_PREREG",
                    },
                    "F10b": {
                        "family_id": "USA_ANES_PARTY_AFFECT_LIKES",
                        "status": "SEALED_IN_PREREG" if f10b_sealed else "NOT_SEALED_IN_PREREG",
                    },
                    "F11": {
                        "family_id": "USA_MARPOR_PLATFORMS",
                        "status": "SEALED_IN_PREREG" if f11_sealed else "NOT_SEALED_IN_PREREG",
                    },
                },
                "epistemic_pools_d4": {
                    "decision": "D4=A",
                    "pools": ["PRIMARY_BLIND", "CONTINUATION_S1_FULL"],
                    "PRIMARY_BLIND": {
                        "stage1_usa": "Pruebas estrictamente prospectivas 1996–2026 en USA (alineación circular de fase OOS C_phase_OOS y prefijos causales H1d post-1995 sobre operadores ajustados exclusivamente en <=1995).",
                        "stage2_global": "42 países S2_OOS + S3_PRE1945_QUARANTINED (GBR, CRI, SWE, NLD, DEU <=1944) + canastas macro-regionales fijas primarias + pruebas prospectivas 1996–2026 de los 5 países S1 no-USA.",
                    },
                    "CONTINUATION_S1_FULL": {
                        "stage1_usa": "Trayectorias continuas completas [t_0..2026] de las familias selladas de USA (F1..F9, VDEM_IDEOL, VDEM_INST, USA_THERMOSTAT_BIENNIAL, F10, F10b).",
                        "stage2_global": "Trayectorias continuas completas [t_0..2026] de los 5 países S1 no-USA (GBR, CRI, SWE, NLD, DEU).",
                    },
                    "exclude_gate2_authorized_slices_count": int(
                        splits_data.get("gate2_authorized_tensor_count", 28)
                    ),
                },
                "ex_ante_power_filter_d1": {
                    "decision": "D1=A",
                    "gsjs_sensitivity_min": 0.85,
                    "state_values_inspected": False,
                    "below_threshold_verdict": "INCONCLUSO_BAJO_FRONTERA",
                    "routed_to": "underpowered_registry",
                },
                "h1c_q5_hierarchy_d3": {
                    "decision": "D3=A",
                    "stage1_usa": "Curvatura de dos polos Lind-Mehlum en polos partidistas (F3a, F3b), polarización afectiva ciudadana (F10, F10b), VDEM_IDEOL y cruces exactos year_ref con erosión institucional F7 (-v2x_horacc en R sin logit, -v2x_libdem) + índice de asimetría firmada A_signed.",
                    "stage2_global": "Países individuales S2_OOS + Panel Agrupado S2_OOS con efectos fijos y tendencias lineales por país, errores Driscoll-Kraay y cluster block bootstrap.",
                },
                "q4_dual_arm_d5": {
                    "decision": "D5=A",
                    "fdr_subfamily": "F1_Q4",
                    "arm_4a_wwz_drift": "Deriva secular WWZ dT/dt < -0.035 (q_BH <= 0.05) condicionada a Span_yr >= 75.0 y CICLO_CONFIRMADO_G3 == True (subrogados armónicos + CAR(2) irregulares cuando CV_dt >= 0.05).",
                    "arm_4b_counter_hazard_and_wear": {
                        "arm_4b1_turnover_hazard": "Modelo discreto cloglog/Weibull de alternancia en la Casa Blanca sobre F9 (1828–2024 primaria) y F1 (1857–2025 corroboración) con permutaciones exactas Besag-Clifford.",
                        "arm_4b2_intramandate_wear": "Tasa de desgaste intra-mandato en F8 (gallup_net_approval sobre duración incumbente >= 0 sin signo, CV_dt=0.2045 irregular) y retroceso termostático en F4/F5 (sawtooth con signo -Dem/+Rep).",
                    },
                },
            },
            "multiple_testing": {
                "method": "Benjamini-Hochberg_FDR",
                "q_threshold": conf.fdr_q_gate3,
                "fdr_families": [
                    "F1",
                    "F1_Q4",
                    "F2",
                    "F3",
                    "F4",
                ],
                "fdr_family_descriptions": {
                    "F1": "H1a ciclos (con compuertas estructurales congeladas de decision.py)",
                    "F1_Q4": "Sub-familia jerárquica Q4 (D5=A: Arm 4A deriva WWZ dT/dt en ciclos >=75y + Arm 4B hazard F9/F1 y desgaste F8/F4/F5)",
                    "F2": "H1b quiralidad L_z en pares conjugados + alineación prospectiva de fase (y en Stage 2 Kuramoto R(t)/Delta_R y espejo ESP-COL)",
                    "F3": "H1c curvatura Lind-Mehlum en polos F3a/F3b, electorado ANES F10/F10b y cruces con F7 (y en Stage 2 panel FE S2_OOS D3=A)",
                    "F4": "H1d sismógrafo causal walk-forward estrictamente sobre planos Tipo A",
                },
            },
            "hypotheses_scope": {
                "H1a": "Contraste ciego de CICLO_DETECTADO en Stage 1 (USA 1828–2026 en F1..F10b, VDEM y Thermostat) y Stage 2 (42 países S2_OOS incl. ESP, COL, CEE_8 + 5 países S1 no-USA).",
                "H1b": "Quiralidad L_z en USA_THERMOSTAT_BIENNIAL, F1, F4, F5 y F8 + alineación prospectiva >=1996 (sincronización global Kuramoto R(t) diferida a Stage 2).",
                "H1c": "Curvatura d^2P/dI^2 > 0 a nivel de polos partidistas (F3a, F3b), polarización afectiva ciudadana (F10, F10b), erosión institucional (F7) y paneles internacionales en Stage 2.",
                "H1d": {
                    "active_operational_planes": [
                        "PARLGOV_COMPETITION",
                        "USA_EXEC_COMPETITION_BIENNIAL",
                        "USA_HOUSE_POPVOTE_BIENNIAL",
                        "USA_EXEC_APPROVAL_QUARTERLY",
                        "USA_PRES_ELECTION_INCUMBENCY",
                        "USA_ANES_AFFECT_BIENNIAL",
                        "USA_ANES_PARTY_AFFECT_LIKES",
                    ],
                    "non_evaluable_single_tipo_a_families": [
                        "USA_MACRO_POLITY_ANNUAL",
                        "USA_MOOD_QUARTERLY",
                    ],
                    "ideological_manifesto_status": "NOT_SEALED_IN_PREREG",
                },
            },
        },
        "seeds": {
            "master_seed": conf.master_seed,
        },
    }


def render_prereg_v12_preview_markdown(payload: Dict[str, Any], draft_sha: str) -> str:
    anc = payload["anchors"]
    sc = payload["stage_contract"]
    g3 = payload["gate3_analysis_plan"]
    mc = g3["monte_carlo_protocol"]
    aw = g3["active_wave_and_pools"]
    s_or = payload["oracle_validation_summary"]
    s_s1 = payload["s1dev_v12_stability_summary"]
    lines = [
        "# Borrador Pre-Sellado de `PREREGISTRO_v1.2_USA` (`Stage 1: USA Pilot` — Pendiente de Autorización Humana)",
        "",
        f"- **Borrador JSON:** `reports/gate2/v1_2/{DRAFT_JSON_FILENAME}` (`SHA-256 = {draft_sha}`)",
        f"- **Estado de `docs/{SEALED_JSON_FILENAME}`:** **NO SELLADO** (`docs/PREREGISTRO_v1*.json` inexistentes).",
        "- **Estado de `PREREGISTRO_v1` legado:** **DESHABILITADO PERMANENTEMENTE** (`superseded by v1.2`).",
        "",
        "## 1. Contrato de Etapa 1 (`stage_contract` — `R-G2-7`) y Oleada Activa (`R-G2-6`)",
        "",
        f"- `stage_id`: `{sc['stage_id']}` · `cli_scope_required`: `{sc['cli_scope_required']}` · `allowed_countries`: `{sc['allowed_countries']}` · `{ALLOW_AGG_KEY}`: `{sc[ALLOW_AGG_KEY]}`",
        f"- `active_questions`: `{sc['active_questions']}` · `deferred_questions`: `{sc['deferred_questions']}`",
        f"- `active_wave`: `{aw['active_wave']}` · `sealed_families` totales: `{len(aw['sealed_families'])}` (`USA Stage 1`: `{len(aw['usa_stage1_sealed_families'])}`)",
        f"- Estado condicional `v1.2b`: `F10 = {aw['conditional_family_status']['F10']['status']}` · `F10b = {aw['conditional_family_status']['F10b']['status']}` · `F11 = {aw['conditional_family_status']['F11']['status']}`",
        f"- Protocolo Monte Carlo (`R-G2-1`): `{mc['mode']}` (`B_1 = {mc['b_base']}` -> `B_2 = {mc['b_max']}` si `p_1 <= {mc['escalation_p_threshold']}` / `hits <= {mc['escalation_max_hits_stage1']}`, `p_min = {mc['min_resolvable_p']}`)",
        "",
        "## 2. Anclas Criptográficas Verificadas (`Gate 1 v1.2b + Gate 2 v1.2 + 16 Módulos Congelados`)",
        "",
        f"- `git_commit_gate1_v1_1_sealed`: `{anc['git_commit_gate1_v1_1_sealed']}`",
        f"- `git_commit_gate1_v1_2a_sealed`: `{anc['git_commit_gate1_v1_2a_sealed']}`",
        f"- `git_commit_gate1_v1_2b_sealed`: `{anc['git_commit_gate1_v1_2b_sealed']}`",
        f"- `DATA_QUALITY_SPEC.md (v1.2)`: `{anc['data_quality_spec_v1_2_sha256']}`",
        f"- `splits_manifest.json`: `{anc['splits_manifest_sha256']}`",
        f"- `gate1_canonical_manifest.json`: `{anc['gate1_canonical_manifest_sha256']}`",
        f"- `gate1_v1_2_family_contracts.json`: `{anc['family_contracts_v1_2_sha256']}`",
        f"- `gate1_v1_2b_addendum.json`: `{anc['family_addendum_v1_2b_sha256']}`",
        f"- `PLANE_REGISTRY_V12`: `{anc['plane_registry_v1_2_sha256']}`",
        f"- `oracle_battery_v12.json`: `{anc['oracle_battery_v1_2_json_sha256']}`",
        f"- `s1dev_v12_calibration.json`: `{anc['s1dev_v1_2_calibration_json_sha256']}`",
        f"- `redteam_gate2_v12.json`: `{anc['redteam_gate2_v1_2_json_sha256']}`",
        f"- `frozen_engine_sha256` (`{len(anc['frozen_engine_sha256'])}` módulos `politopus/*.py`): verificados",
        "",
        "## 3. Certificación `Gate 2 v1.2` (`12` Arquetipos + `N9_STEP_IRT` + `N10_ZOH`)",
        "",
        f"- **Especificidad nula (`FPR <= 0.05` en todas las celdas):** `{s_or['all_nulls_fpr_le_005']}` "
        f"(máx ciclo `{s_or['max_cycle_fpr']:.4f}`, máx quiralidad `{s_or['max_chirality_fpr']:.4f}`, "
        f"máx herradura `{s_or['max_horseshoe_fpr']:.4f}`, máx deriva `WWZ` `{s_or['max_drift_fpr']:.4f}`, "
        f"máx panel `{s_or['max_panel_independent_fpr']:.4f}`).",
        f"- **Estabilidad en `S1_DEV + S1_LONG_DEV` (`{s_s1['n_tensors_loaded']}` tensores):** "
        f"`{s_s1['n_stable_tensors']}/{s_s1['n_tensors_loaded']}` estables (`>= 0.80`), "
        f"`{s_s1['n_regime_concordant']}/{s_s1['n_tensors_loaded']}` concordantes entre `GSJS` y `MEAN_SE2`, "
        f"paridad legada `{s_s1['legacy_16_verdict_parity_count']}/16`.",
        f"- **Planos `Tipo A` evaluados en `H1d`:** `{s_s1['n_tipo_a_seismograph_evaluated']}` "
        f"(`NO_EVALUABLE` por canal único: `{s_s1['n_tipo_a_single_channel_not_evaluable']}`).",
        "",
        "## 4. Comando de Sellado Definitivo (Exclusivo Tras Aprobación Humana Explícita)",
        "",
        "```powershell",
        f".venv\\Scripts\\python.exe -m politopus.runners.seal_prereg --target v1.2 --seal --authorize-draft-sha {draft_sha}",
        ".venv\\Scripts\\python.exe -m politopus.runners.seal_prereg --target v1.2 --verify",
        "```",
    ]
    return "\n".join(lines) + "\n"


def write_prereg_draft(
    project_root: Path | None = None,
    *,
    target: str = "v1.2",
) -> Dict[str, Any]:
    if str(target) != "v1.2":
        raise PreregSealError("PREREGISTRO_v1 legado fue sustituido por v1.2; use --target v1.2 --preview.")
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    payload = build_preregistro_v12_payload(project_root=root)
    out_dir = root / "reports" / "gate2" / "v1_2"
    out_dir.mkdir(parents=True, exist_ok=True)
    draft_json = out_dir / DRAFT_JSON_FILENAME
    draft_md = out_dir / DRAFT_MD_FILENAME
    sha_j = write_json_lf(draft_json, payload)
    write_text_lf(draft_md, render_prereg_v12_preview_markdown(payload, sha_j))
    return {
        "mode": "preview_draft_v1_2_usa",
        "draft_path": str(draft_json),
        "draft_md_path": str(draft_md),
        "sha256": sha_j,
    }


def _assert_no_anchor_drift_vs_v12_draft(root: Path, draft_json: Path) -> None:
    draft_data = json.loads(draft_json.read_text(encoding="utf-8"))
    anc = draft_data.get("anchors", {})
    anchor_paths = {
        "data_quality_spec_v1_2_sha256": root / "docs" / "DATA_QUALITY_SPEC.md",
        "splits_manifest_sha256": root / "data" / "canonical" / "splits_manifest.json",
        "gate1_canonical_manifest_sha256": root / "data" / "canonical" / "gate1_canonical_manifest.json",
        "family_contracts_v1_2_sha256": root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json",
        "family_addendum_v1_2b_sha256": root / "etl" / "contracts" / "gate1_v1_2b_addendum.json",
        "oracle_battery_v1_2_json_sha256": root / "reports" / "gate2" / "v1_2" / "oracle_battery_v12.json",
        "s1dev_v1_2_calibration_json_sha256": root / "reports" / "gate2" / "v1_2" / "s1dev_v12_calibration.json",
        "redteam_gate2_v1_2_json_sha256": root / "reports" / "gate2" / "v1_2" / "redteam_gate2_v12.json",
    }
    drifted = []
    for k, p in anchor_paths.items():
        if not p.is_file() or anc.get(k) != sha256_file(p):
            drifted.append(k)
    if anc.get("plane_registry_v1_2_sha256") != plane_registry_v12_sha256():
        drifted.append("plane_registry_v1_2_sha256")
    cur_engine = _compute_frozen_engine_sha256(root)
    if anc.get("frozen_engine_sha256") != cur_engine:
        drifted.append("frozen_engine_sha256")
    if drifted:
        raise PreregSealError(
            f"Candado anti-deriva v1.2 activo: las anclas en disco difieren del borrador autorizado ({', '.join(drifted)})."
        )


def seal_preregistro_v1(project_root: Path | None = None) -> Dict[str, Any]:
    """Deshabilitado permanentemente: v1 fue superado por v1.2."""
    _ = project_root
    raise PreregSealError(
        "v1 superseded by v1.2: el sellado de docs/PREREGISTRO_v1.json está deshabilitado permanentemente."
    )


def verify_preregistro_v1(project_root: Path | None = None) -> Dict[str, Any]:
    _ = project_root
    raise PreregSealError("v1 superseded by v1.2: verifique PREREGISTRO_v1.2_USA tras su sellado autorizado.")


def seal_preregistro_v12(
    *,
    project_root: Path | None = None,
    authorize_draft_sha: str | None = None,
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    draft_json = root / "reports" / "gate2" / "v1_2" / DRAFT_JSON_FILENAME
    if not draft_json.is_file():
        raise PreregSealError(
            f"No existe reports/gate2/v1_2/{DRAFT_JSON_FILENAME}; ejecute primero --target v1.2 --preview."
        )
    actual_draft_sha = sha256_file(draft_json)
    auth = (authorize_draft_sha or "").strip().lower()
    if not auth or len(auth) != 64 or auth != actual_draft_sha:
        raise PreregSealError(
            "Bloqueo de prerregistro: --seal requiere --authorize-draft-sha exacto del borrador v1.2_USA vigente "
            f"(esperado '{actual_draft_sha}', recibido '{authorize_draft_sha or ''}')."
        )

    _assert_no_anchor_drift_vs_v12_draft(root, draft_json)
    payload = build_preregistro_v12_payload(project_root=root)
    target_json = root / "docs" / SEALED_JSON_FILENAME
    target_sha = root / "docs" / SEALED_SHA_FILENAME
    sha_hex = write_json_lf(target_json, payload)
    write_text_lf(target_sha, f"{sha_hex}  {SEALED_JSON_FILENAME}\n")
    return {"mode": "sealed_v1_2_usa", "prereg_path": str(target_json), "sha256": sha_hex}


def verify_preregistro_v12(
    project_root: Path | None = None,
    *,
    prereg_path: Optional[Path] = None,
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    if prereg_path is not None:
        target_json = prereg_path.resolve()
    else:
        primary_p = root / "docs" / SEALED_JSON_FILENAME
        fallback_p = root / "docs" / FALLBACK_SEALED_JSON_FILENAME
        target_json = primary_p if primary_p.is_file() else fallback_p
    target_sha = target_json.with_suffix(".sha256")
    if not target_json.is_file() or not target_sha.is_file():
        raise PreregSealError(f"{target_json.name} o su archivo .sha256 no existen.")

    recorded = target_sha.read_text(encoding="utf-8").strip().split()[0]
    actual = sha256_file(target_json)
    if recorded != actual:
        raise PreregSealError(
            f"Violación de sello SHA-256 en {target_json.name}: esperado {recorded}, actual {actual}."
        )

    data = json.loads(target_json.read_text(encoding="utf-8"))
    sc = data.get("stage_contract", {})
    if sc.get("stage_id") != "STAGE1_USA_PILOT":
        raise PreregSealError(
            f"stage_contract.stage_id inválido en {target_json.name}: {sc.get('stage_id')}."
        )

    anc = data["anchors"]
    checks = {
        "data_quality_spec_v1_2_sha256": root / "docs" / "DATA_QUALITY_SPEC.md",
        "splits_manifest_sha256": root / "data" / "canonical" / "splits_manifest.json",
        "gate1_canonical_manifest_sha256": root / "data" / "canonical" / "gate1_canonical_manifest.json",
        "family_contracts_v1_2_sha256": root / "etl" / "contracts" / "gate1_v1_2_family_contracts.json",
        "family_addendum_v1_2b_sha256": root / "etl" / "contracts" / "gate1_v1_2b_addendum.json",
    }
    for key, fpath in checks.items():
        if anc.get(key) != sha256_file(fpath):
            raise PreregSealError(f"Deriva detectada en ancla '{key}' respecto a '{fpath}'.")
    if anc.get("plane_registry_v1_2_sha256") != plane_registry_v12_sha256():
        raise PreregSealError("Deriva detectada en plane_registry_v1_2_sha256.")

    expected_engine = anc.get("frozen_engine_sha256")
    actual_engine = _compute_frozen_engine_sha256(root)
    if expected_engine != actual_engine:
        raise PreregSealError("Deriva detectada en anchors.frozen_engine_sha256 de politopus/*.py.")

    return {"verified": True, "prereg_path": str(target_json), "sha256": actual}


def main() -> None:
    parser = argparse.ArgumentParser(description="Previsualización o sellado autorizado de PREREGISTRO_v1.2_USA.")
    parser.add_argument("--target", choices=("v1", "v1.2"), default="v1.2", help="Versión destino (v1 deshabilitado en --seal).")
    grp = parser.add_mutually_exclusive_group()
    grp.add_argument("--preview", action="store_true", help="Genera borrador sin sellar en docs/.")
    grp.add_argument("--seal", action="store_true", help="Sella en docs/ únicamente si se pasa --authorize-draft-sha válido.")
    grp.add_argument("--verify", action="store_true", help="Verifica el sello SHA-256 en docs/.")
    parser.add_argument("--authorize-draft-sha", type=str, default="", help="SHA-256 exacto del borrador aprobado por el usuario.")
    args = parser.parse_args()

    if args.target == "v1":
        if args.seal:
            seal_preregistro_v1()
        elif args.verify:
            verify_preregistro_v1()
        else:
            raise PreregSealError("v1 superseded by v1.2: use --target v1.2 --preview.")
        return

    if args.seal:
        out = seal_preregistro_v12(authorize_draft_sha=args.authorize_draft_sha)
        print(f"[PREREG v1.2_USA SEALED] {out['prereg_path']} sha256={out['sha256']}")
    elif args.verify:
        out = verify_preregistro_v12()
        print(f"[PREREG v1.2_USA VERIFIED] {out['prereg_path']} sha256={out['sha256']}")
    else:
        out = write_prereg_draft(target="v1.2")
        print(f"[PREREG v1.2_USA PREVIEW DRAFT] {out['draft_path']} sha256={out['sha256']}")


if __name__ == "__main__":
    main()
