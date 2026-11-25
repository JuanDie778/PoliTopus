"""Compilador programático de `INFORME_STAGE3_PHYSICS_B.md` + `.sha256` desde JSON sellados de `chamber_3a/`.

Aislamiento AST (`RT-V3-12`):
  - Cero `pandas`, cero `pyarrow`, cero `etl`, cero `np.load`, cero `hash()`.
  - Re-verifica los `4` sellos `.sha256` de `chamber_3a/` y el enlace criptográfico en
    `3a_v3_execution_receipt.json` antes de emitir cualquier línea del informe.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping

from scripts.physics_b_v3 import (
    CANONICAL_PRIMARY_ENDPOINT_IDS_V3,
    SCHEMA_VERSION_V3,
    sha256_file_v3,
    write_text_lf_v3,
)
from scripts.physics_b_v3.exceptions_v3 import ReportV3IntegrityError
from scripts.physics_b_v3.seal_prereg_v3 import parse_sha256_sidecar_v3

REQUIRED_3A_FILES_V3 = (
    "3a_v3_execution_receipt.json",
    "3a_v3_fdr_ledger.json",
    "3a_v3_primary_panels.json",
    "3a_v3_secondary_exploratory.json",
)


def _fmt_num(val: Any, ndigits: int = 4, fallback: str = "N/A") -> str:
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
    if isinstance(val, (int, float)):
        fv = float(val)
        return f"{fv:+.{ndigits}f}" if math.isfinite(fv) else fallback
    return str(val)


def verify_chamber_3a_v3_seals(stage_root: Path) -> Dict[str, Any]:
    """Re-verifica los 4 JSON + 4 `.sha256` de `chamber_3a/` y su integridad interna."""
    c3a_dir = stage_root.resolve() / "chamber_3a"
    payloads: Dict[str, Dict[str, Any]] = {}
    hashes: Dict[str, str] = {}

    for fname in REQUIRED_3A_FILES_V3:
        jpath = c3a_dir / fname
        spath = jpath.with_suffix(".sha256")
        if not jpath.is_file() or not spath.is_file():
            raise ReportV3IntegrityError(
                f"Falta artefacto sellado requerido de Cámara 3A v3.0: '{fname}' o su '.sha256'."
            )
        expected = parse_sha256_sidecar_v3(spath, err_cls=ReportV3IntegrityError)
        actual = sha256_file_v3(jpath).lower()
        if expected != actual:
            raise ReportV3IntegrityError(
                f"Adulteración detectada en '{fname}' ({expected[:12]} != {actual[:12]})."
            )
        try:
            parsed_obj = json.loads(jpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ReportV3IntegrityError(f"JSON corrupto en '{fname}': {exc}") from exc
        if not isinstance(parsed_obj, dict):
            raise ReportV3IntegrityError(f"Artefacto '{fname}' debe ser un objeto JSON.")
        payloads[fname] = parsed_obj
        hashes[fname] = actual

    receipt = payloads["3a_v3_execution_receipt.json"]
    pinned = receipt.get("artifact_sha256", {})
    for dep_name in (
        "3a_v3_fdr_ledger.json",
        "3a_v3_primary_panels.json",
        "3a_v3_secondary_exploratory.json",
    ):
        if str(pinned.get(dep_name, "")).lower() != hashes[dep_name]:
            raise ReportV3IntegrityError(
                f"Descalce entre 3a_v3_execution_receipt.json y '{dep_name}'."
            )

    fdr = payloads["3a_v3_fdr_ledger.json"]
    panels = payloads["3a_v3_primary_panels.json"]
    rec_prereg = str(receipt.get("prereg_sha256", "")).lower()
    if (
        not rec_prereg
        or str(fdr.get("prereg_sha256", "")).lower() != rec_prereg
        or str(panels.get("prereg_sha256", "")).lower() != rec_prereg
    ):
        raise ReportV3IntegrityError(
            "Descalce de prereg_sha256 entre 3a_v3_execution_receipt.json, 3a_v3_fdr_ledger.json y 3a_v3_primary_panels.json."
        )
    row_ids = {str(r.get("id", "")) for r in fdr.get("rows", [])}
    if int(fdr.get("m_endpoints", -1)) != 6 or row_ids != set(CANONICAL_PRIMARY_ENDPOINT_IDS_V3):
        raise ReportV3IntegrityError(
            f"El libro mayor BH-FDR sellado no contiene exactamente los 6 endpoints PB-1..PB-6 (hallado {sorted(row_ids)})."
        )

    sec = payloads["3a_v3_secondary_exploratory.json"]
    if sec.get("epistemic_label") != "BRAZO_EXPLORATORIO_SECUNDARIO_V3" or sec.get("included_in_bh_fdr") is not False:
        raise ReportV3IntegrityError(
            "Violación de segregación epistémica en 3a_v3_secondary_exploratory.json."
        )

    return {"payloads": payloads, "hashes": hashes}


def render_stage3_physics_b_markdown_v3(
    *,
    receipt: Mapping[str, Any],
    fdr: Mapping[str, Any],
    panels: Mapping[str, Any],
    secondary: Mapping[str, Any],
    hashes: Mapping[str, str],
) -> str:
    """Renderiza el informe Markdown determinista estrictamente desde los JSON sellados de Cámara `3A`."""
    va = receipt.get("vault_audit", {})
    verdicts = fdr.get("hypothesis_verdicts", {})
    ks = fdr.get("kill_switches", {})

    lines: List[str] = [
        "# INFORME CONFIRMATORIO `STAGE 3` — Física B `v3.0` (44 Países Vírgenes)",
        "",
        "> [!IMPORTANT]",
        f"> **Esquema:** `{receipt.get('schema_version', SCHEMA_VERSION_V3)}` | **Etapa:** `{receipt.get('stage_id')}` | "
        f"**Disparo Único Sellado:** `{receipt.get('single_shot_sealed')}`  ",
        f"> **SHA-256 Prerregistro (`{receipt.get('prereg_filename')}`):** `{receipt.get('prereg_sha256')}`  ",
        f"> **Sandbox Excluido (`0` archivos abiertos):** `{receipt.get('sandbox_4_excluded')}` "
        f"(`sandbox_files_opened_count = {va.get('sandbox_files_opened_count', 0)}`) | "
        f"**Override sintético:** `{receipt.get('is_synthetic_override')}`",
        "",
        "---",
        "",
        "## Parte I — Libro Mayor `BH-FDR` Confirmatorio (`m = 6`, `PB-1..PB-6`), Veredictos y *Kill-Switches*",
        "",
        f"- **Umbral calibrado:** `alpha_cal = {_fmt_num(fdr.get('alpha_cal'), 3)}` | **FDR:** `q_BH <= {_fmt_num(fdr.get('q_fdr'), 3)}` | "
        f"**Endpoints primarios:** `m = {fdr.get('m_endpoints')}` (`secondary_exploratory_excluded_from_fdr = {fdr.get('secondary_exploratory_excluded_from_fdr')}`)",
        f"- **Regla `H_B4`:** `{fdr.get('h_b4_verdict_mode')}` (estrictamente dicotómica `CONFIRMADA` / `REFUTADA` sobre `PB-6` global bilateral).",
        "",
        "| ID | Hipótesis | `p_value` | `q_BH` | Dirección `H1` | Supera Primario |",
        "| :--- | :--- | ---: | ---: | :---: | :---: |",
    ]
    for row in fdr.get("rows", []):
        lines.append(
            f"| `{row.get('id')}` | `{row.get('hypothesis')}` | `{_fmt_num(row.get('p_value'), 5)}` | "
            f"`{_fmt_num(row.get('q_bh'), 5)}` | `{row.get('direction_ok')}` | **`{row.get('passed_primary')}`** |"
        )

    lines.extend(
        [
            "",
            "### Veredictos Confirmatorios por Hipótesis (`H_B1 .. H_B4`)",
            "",
            "| Hipótesis | Veredicto Confirmatorio `v3.0` |",
            "| :--- | :---: |",
        ]
    )
    for hk in ("H_B1", "H_B2", "H_B3", "H_B4"):
        lines.append(f"| `{hk}` | **`{verdicts.get(hk, 'N/A')}`** |")

    lines.extend(
        [
            "",
            "### Evaluación de *Kill-Switches* Preregistrados",
            "",
            f"- **`KS-HOOKE`:** `{ks.get('KS_HOOKE_triggered')}`",
            f"- **`KS-MARKOV`:** `{ks.get('KS_MARKOV_triggered')}`",
            f"- **`KS-TOTAL`:** `{ks.get('KS_TOTAL_triggered')}` "
            f"(`n_directional_primary_passed_of_5 = {ks.get('n_directional_primary_passed_of_5')}`)",
            "",
            "---",
            "",
            "## Parte II — Detalle de los `4` Brazos Primarios y Diagnósticos de Homogeneidad `H_B4`",
            "",
        ]
    )

    # H_B1
    b1 = panels.get("arm_H_B1", {})
    b1a = b1.get("arm_H_B1a_base_wear", {})
    b1b = b1.get("arm_H_B1b_hooke_theta2", {})
    b1b_noche = b1.get("diagnostic_H_B1b_excl_CHE", {})
    lines.extend(
        [
            "### 2.1 `H_B1` — Desgaste Intralegislatura y Proporcionalidad Hooke (Cero `s(t) * raw_net`)",
            "",
            f"- **`H_B1a` (`PB-1`):** `status={b1a.get('status')}`, `M={b1a.get('n_countries', 0)}`, "
            f"`mean_wear_rate={_fmt_signed(b1a.get('mean_wear_rate_per_yr'), 4)}` pts/yr, "
            f"`t={_fmt_num(b1a.get('t_wear'), 4)}`, `p_combined={_fmt_num(b1a.get('p_combined'), 5)}`.",
            f"- **`H_B1b` (`PB-2`):** `status={b1b.get('status')}`, `M={b1b.get('n_clusters', 0)}`, "
            f"`theta2_hooke={_fmt_signed(b1b.get('theta2_hooke'), 5)}`, "
            f"`t_CR1={_fmt_num(b1b.get('t_cr1'), 4)}`, `p_combined={_fmt_num(b1b.get('p_combined'), 5)}`.",
            f"- **Diagnóstico `H_B1b` excluyendo `CHE`:** `status={b1b_noche.get('status')}`, "
            f"`M={b1b_noche.get('n_clusters', 0)}`, `theta2_hooke={_fmt_signed(b1b_noche.get('theta2_hooke'), 5)}`, "
            f"`p_combined={_fmt_num(b1b_noche.get('p_combined'), 5)}`.",
            "",
        ]
    )

    # H_B2
    b2 = panels.get("arm_H_B2", {})
    lines.extend(
        [
            "### 2.2 `H_B2` — Envejecimiento Weibull Discreto (`k > 1`, `PARL_NO_TERM_LIMIT`)",
            "",
            f"- **`H_B2` (`PB-3`):** `status={b2.get('status')}`, `M={b2.get('n_countries', 0)}`, "
            f"`transitions={b2.get('n_transitions_total', 0)}`, `alternations={b2.get('n_alternations_total', 0)}`, "
            f"`k_hat={_fmt_num(b2.get('k_weibull_hat'), 4)}`, `k_bc={_fmt_num(b2.get('k_weibull_bc'), 4)}`, "
            f"`t_score={_fmt_num(b2.get('t_score_cluster'), 4)}`, `p_combined={_fmt_num(b2.get('p_combined'), 5)}`.",
            "",
        ]
    )

    # H_B3
    b3 = panels.get("arm_H_B3", {})
    b3a = b3.get("arm_H_B3a_cost_of_ruling_tenure", {})
    b3b = b3.get("arm_H_B3b_hooke_vote_loss", {})
    lines.extend(
        [
            "### 2.3 `H_B3` — Coste Electoral de Gobernar y Pérdida de Voto Hooke (`Delta V_inc`)",
            "",
            f"- **`H_B3a` (`PB-4`):** `status={b3a.get('status')}`, `M={b3a.get('n_clusters', 0)}`, "
            f"`psi_tenure={_fmt_signed(b3a.get('psi_tenure'), 5)}`, "
            f"`t_CR1={_fmt_num(b3a.get('t_cr1'), 4)}`, `p_combined={_fmt_num(b3a.get('p_combined'), 5)}`.",
            f"- **`H_B3b` (`PB-5`):** `status={b3b.get('status')}`, `M={b3b.get('n_clusters', 0)}`, "
            f"`psi_hooke_e4={_fmt_signed(b3b.get('psi_hooke_e4'), 5)}`, "
            f"`t_CR1={_fmt_num(b3b.get('t_cr1'), 4)}`, `p_combined={_fmt_num(b3b.get('p_combined'), 5)}`.",
            "",
        ]
    )

    # H_B4 + Homogeneity Diagnostics
    b4 = panels.get("arm_H_B4", {})
    cox4 = b4.get("cox_ph_stratified", {})
    hd = b4.get("homogeneity_diagnostics", {})
    w4 = hd.get("weibull_fe_corroboration", {})
    pg_d = hd.get("parlgov_stratum_diagnostic", {})
    dpi_d = hd.get("dpi_stratum_diagnostic", {})
    eras = hd.get("era_post1996_contrasts_3", {})
    lines.extend(
        [
            "### 2.4 `H_B4` — Supervivencia de Gabinetes `Pre-1996 vs Post-1996` (Dicotómica Global `PB-6`)",
            "",
            f"- **Cox PH Estratificado (`PB-6`, bilateral):** `status={b4.get('status')}`, `M={b4.get('n_countries', 0)}`, "
            f"`episodes={b4.get('n_competitive_episodes', 0)}`, `beta_era_net={_fmt_signed(cox4.get('beta_era_net'), 5)}`, "
            f"`HR={_fmt_num(cox4.get('hr_era_post1996'), 4)}`, `t_LW={_fmt_num(cox4.get('t_lin_wei'), 4)}`, "
            f"`p_two_sided_combined={_fmt_num(cox4.get('p_two_sided_combined'), 5)}`.",
            f"- **Auditoría Anti-Tony-Blair y exclusiones `H_B4`:** "
            f"`vault_anti_blair_excluded={va.get('anti_blair_excluded_count', 0)}`, "
            f"`panel_excluded_counts={b4.get('excluded_counts', {})}`.",
            "- **Diagnósticos de Homogeneidad `H_B4` (fuera de `BH-FDR`, no alteran veredicto dicotómico):**",
            f"  - `ParlGov`: `status={pg_d.get('status')}`, `M={pg_d.get('n_countries', 0)}`, "
            f"`beta_era={_fmt_signed(pg_d.get('cox_ph_stratified', {}).get('beta_era_net'), 5)}`, "
            f"`p_2col={_fmt_num(pg_d.get('cox_ph_stratified', {}).get('p_two_sided_combined'), 5)}`.",
            f"  - `DPI (LATAM)`: `status={dpi_d.get('status')}`, `M={dpi_d.get('n_countries', 0)}`, "
            f"`beta_era={_fmt_signed(dpi_d.get('cox_ph_stratified', {}).get('beta_era_net'), 5)}`, "
            f"`p_2col={_fmt_num(dpi_d.get('cox_ph_stratified', {}).get('p_two_sided_combined'), 5)}`.",
            f"  - `Weibull FE`: `status={w4.get('status')}`, `k_shape={_fmt_num(w4.get('k_weibull_shape'), 4)}`, "
            f"`beta_era_ph={_fmt_signed(w4.get('beta_era_ph'), 5)}`, `p_2col={_fmt_num(w4.get('p_two_sided'), 5)}`.",
            f"  - Contrastes de era (`2-col`): "
            f"`wear` (`status={eras.get('wear', {}).get('status')}`, `p={_fmt_num(eras.get('wear', {}).get('p_combined'), 5)}`), "
            f"`vote` (`status={eras.get('vote', {}).get('status')}`, `p={_fmt_num(eras.get('vote', {}).get('p_combined'), 5)}`), "
            f"`hazard` (`status={eras.get('hazard', {}).get('status')}`, `p={_fmt_num(eras.get('hazard', {}).get('p_combined'), 5)}`).",
            "",
            "---",
            "",
            "## Parte III — Brazos Exploratorios Secundarios (`BRAZO_EXPLORATORIO_SECUNDARIO_V3`)",
            "",
            f"- **Etiqueta Epistémica Obligatoria:** `{secondary.get('epistemic_label')}` "
            f"(`included_in_bh_fdr = {secondary.get('included_in_bh_fdr')}`, `primary_fdr_m_endpoints = {secondary.get('primary_fdr_m_endpoints')}`).",
            f"- **Sensibilidad `V-Party H_B1b`:** `status={secondary.get('vparty_h_b1b_sensitivity', {}).get('arm_H_B1b_hooke_theta2', {}).get('status', secondary.get('vparty_h_b1b_sensitivity', {}).get('status'))}`, "
            f"`countries={len(secondary.get('vparty_h_b1b_sensitivity', {}).get('countries_included', []))}`.",
            f"- **Sensibilidad `H_B2` Parlamentario Estricto:** `status={secondary.get('h_b2_strict_pure_parl_sensitivity', {}).get('status')}`, "
            f"`k_hat={_fmt_num(secondary.get('h_b2_strict_pure_parl_sensitivity', {}).get('k_weibull_hat'), 4)}`.",
            f"- **Estrato Comparación `PRES_TERM_LIMITED`:** `status={secondary.get('h_b2_pres_term_limited_comparison', {}).get('status')}`, "
            f"`k_hat={_fmt_num(secondary.get('h_b2_pres_term_limited_comparison', {}).get('k_weibull_hat'), 4)}`.",
            f"- **Casos Especiales (`CHE` / `FRA`):** `{len(secondary.get('h_b2_special_cases_che_fra', []))}` países documentados fuera de `H_B2` primario.",
            f"- **Sensibilidad `H_B3` incl. `CHE`/`FRA`:** `status={secondary.get('h_b3_incl_che_fra_sensitivity', {}).get('status')}`.",
            f"- **`Skill_OOS` en Series Nativas `P-odd` `Mood`:** "
            f"`status={secondary.get('native_p_odd_mood_skill_oos', {}).get('status')}`, "
            f"`n_series={secondary.get('native_p_odd_mood_skill_oos', {}).get('n_series', 0)}`.",
            "",
            "---",
            "",
            "## Parte IV — Proveniencia Criptográfica (`SHA-256` Sellados de Cámara `3A`)",
            "",
        ]
    )
    for fname in sorted(hashes.keys()):
        lines.append(f"- `{fname}`: `{hashes[fname]}`")
    lines.append("")
    return "\n".join(lines)


def compile_stage3_physics_b_report_v3(stage_root: Path) -> Dict[str, Any]:
    """Compila `INFORME_STAGE3_PHYSICS_B.md` + `.sha256` estrictamente desde los JSON sellados de `3A`."""
    resolved_root = stage_root.resolve()
    verified = verify_chamber_3a_v3_seals(resolved_root)
    payloads = verified["payloads"]
    hashes = verified["hashes"]

    md_text = render_stage3_physics_b_markdown_v3(
        receipt=payloads["3a_v3_execution_receipt.json"],
        fdr=payloads["3a_v3_fdr_ledger.json"],
        panels=payloads["3a_v3_primary_panels.json"],
        secondary=payloads["3a_v3_secondary_exploratory.json"],
        hashes=hashes,
    )
    report_path = resolved_root / "INFORME_STAGE3_PHYSICS_B.md"
    sha_path = resolved_root / "INFORME_STAGE3_PHYSICS_B.sha256"
    digest = write_text_lf_v3(report_path, md_text)
    write_text_lf_v3(sha_path, f"{digest}  {report_path.name}\n")

    return {
        "compiled": True,
        "report_filename": report_path.name,
        "sha256_filename": sha_path.name,
        "sha256": digest,
        "verified_3a_hashes": dict(hashes),
    }
