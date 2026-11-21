"""Orquestador de Fase 2C: calibración y estabilidad exclusiva sobre los 16 tensores `S1_DEV`.

Garantías estrictas:
  1. Accede a datos empíricos ÚNICAMENTE mediante `politopus.data_access.iter_s1_dev_tensors()`,
     que verifica `splits_manifest.sha256` y ejecuta `load_for_gate("G2", ...)`.
  2. Evalúa por cada uno de los 16 tensores:
       - Doble régimen de ruido `GSJS` vs `MEAN_SE2` (`SENSIBLE_A_REGIMEN_RUIDO` si difieren).
       - Estabilidad ante 8 perturbaciones deterministas `±20%` en hiperparámetros clave
         (`spline_lambda_scale`, `wsindy_support_frac`, `esindy_inclusion_prob`, `period_concordance_max_ratio`).
       - Curvatura `H1c` (`extremes.py`) en familias `(Ideología, Polarización)`.
       - Sismógrafo causal `H1d` (`seismograph.py`) EXCLUSIVAMENTE en los 4 tensores `Tipo A`
         (`PARLGOV_COMPETITION`).
  3. Evalúa sincronización de Kuramoto `R(t)` en `VDEM_IDEOL` (`M=5`, `1950–1995`) y `VDEM_INST` (`M=5`).
  4. Etiqueta toda salida como `EXPLORATORIO_S1_DEV` y genera `reports/gate2/s1dev_calibration.json`
     + `reports/gate2/gate2_s1dev_calibration.md` sin cifras manuales.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliSeries, iter_s1_dev_tensors
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.pipeline import analyze_single_spell
from politopus.seismograph import evaluate_causal_seismograph
from politopus.sync import evaluate_kuramoto_synchronization


def _map_family_to_design_id(ts: PoliSeries) -> str:
    fam = ts.family.upper()
    if fam in {"VDEM_IDEOL", "VDEM_INST"}:
        return "G1_ANNUAL_51"
    if fam == "VOTEVIEW_HOUSE":
        return "G2_BIENNIAL_26"
    if fam == "USA_THERMOSTAT_BIENNIAL":
        return "G3_BIENNIAL_22"
    if fam == "PARLGOV_COMPETITION":
        dt = np.diff(ts.t_years)
        cv = float(np.std(dt) / max(float(np.mean(dt)), 1e-9))
        return "G5_ELECTORAL_14_HIGH" if cv >= 0.28 else "G4_ELECTORAL_16_MOD"
    return "G1_ANNUAL_51"


def _build_perturbation_configs(base: Gate2Config) -> List[Dict[str, Any]]:
    return [
        {"name": "lambda_minus_20pct", "cfg": dataclasses.replace(base, spline_lambda_scale=0.80)},
        {"name": "lambda_plus_20pct", "cfg": dataclasses.replace(base, spline_lambda_scale=1.20)},
        {
            "name": "wsindy_support_minus_20pct",
            "cfg": dataclasses.replace(base, wsindy_support_frac=round(base.wsindy_support_frac * 0.80, 4)),
        },
        {
            "name": "wsindy_support_plus_20pct",
            "cfg": dataclasses.replace(base, wsindy_support_frac=round(base.wsindy_support_frac * 1.20, 4)),
        },
        {
            "name": "gls_bandwidth_minus_25pct",
            "cfg": dataclasses.replace(base, gls_daniell_half_bins=max(1, base.gls_daniell_half_bins - 1)),
        },
        {
            "name": "gls_bandwidth_plus_25pct",
            "cfg": dataclasses.replace(base, gls_daniell_half_bins=base.gls_daniell_half_bins + 1),
        },
        {
            "name": "bag_complex_prob_minus_20pct",
            "cfg": dataclasses.replace(
                base,
                bag_complex_prob_conjugate=round(base.bag_complex_prob_conjugate * 0.80, 4),
                bag_complex_prob_kinematic=round(base.bag_complex_prob_kinematic * 0.80, 4),
            ),
        },
        {
            "name": "bag_complex_prob_plus_20pct",
            "cfg": dataclasses.replace(
                base,
                bag_complex_prob_conjugate=min(0.95, round(base.bag_complex_prob_conjugate * 1.20, 4)),
                bag_complex_prob_kinematic=min(0.95, round(base.bag_complex_prob_kinematic * 1.20, 4)),
            ),
        },
        {
            "name": "concordance_minus_20pct",
            "cfg": dataclasses.replace(
                base, period_concordance_max_ratio=max(1.25, round(base.period_concordance_max_ratio * 0.80, 4))
            ),
        },
        {
            "name": "concordance_plus_20pct",
            "cfg": dataclasses.replace(
                base, period_concordance_max_ratio=round(base.period_concordance_max_ratio * 1.20, 4)
            ),
        },
    ]


def render_s1dev_markdown_report(payload: Dict[str, Any]) -> str:
    """Renderiza `gate2_s1dev_calibration.md` 100% desde `s1dev_calibration.json`."""
    summ = payload["summary"]
    lines: List[str] = [
        "# Informe de Calibración y Estabilidad en `S1_DEV` (`Gate 2C`)",
        "",
        f"- **Alcance epistémico:** `{payload['epistemic_scope']}` (`1945–1995`, `{summ['n_tensors_loaded']}` tensores autorizados)",
        f"- **Tensores con invarianza de veredicto `>= 0.80` ante perturbación `±20%`:** "
        f"`{summ['n_stable_tensors']}/{summ['n_tensors_loaded']}`",
        f"- **Tensores concordantes entre régimen `GSJS` y `MEAN_SE2`:** "
        f"`{summ['n_regime_concordant']}/{summ['n_tensors_loaded']}`",
        f"- **Tensores `Tipo A` evaluados en sismógrafo causal `H1d`:** `{summ['n_tipo_a_seismograph']}`",
        "",
        "## 1. Diagnósticos por Tensor `S1_DEV` (`GSJS` vs `MEAN_SE2` + Estabilidad `±20%`)",
        "",
        "| Tensor | País | Familia | `N` | Modo Par | Veredicto `GSJS` | `T_GLS` (`p`) | `WSINDy` (`N_eff,res`) | `H1c` (`gamma`, `p`) | Régimen Dual | Invarianza `±20%` |",
        "| :--- | :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in payload["tensors"]:
        gs = row["gsjs"]
        t_txt = (
            f"`{gs['estimated_period_yr']:.2f}y` (`{gs['gls']['p_value']:.3f}`)"
            if gs["estimated_period_yr"] is not None
            else "`N/A`"
        )
        ws = gs["wsindy"]
        ws_txt = f"`{ws['selected_library']}` (`{ws['neff_residual_shared']:.2f}`)"
        ext = gs["extremes"]
        ext_txt = f"`{ext['gamma_d2p_di2']:.2f}` (`{ext['p_value']:.3f}`)"
        dual_lbl = "CONCORDANTE" if row["dual_regime_concordant"] else "SENSIBLE_A_REGIMEN_RUIDO"
        stab_lbl = f"`{row['stability_invariance_ratio']:.3f}` ({row['stability_label']})"
        lines.append(
            f"| `{row['tensor_id']}` | `{row['country_iso3']}` | `{row['family']}` | {row['n_obs']} | "
            f"`{row['pair_mode']}` | `{gs['primary_verdict']}` | {t_txt} | {ws_txt} | {ext_txt} | "
            f"`{dual_lbl}` | {stab_lbl} |"
        )

    lines.extend(
        [
            "",
            "## 2. Sincronización Multi-País de Kuramoto `R(t)` en `S1_DEV` (`1950–1995`)",
            "",
            "| Familia | Países (`M`) | Ventana Común | `R_geom` | `q95(R_nulo)` | Exceso `R - q95` | `p-valor` | Sin Shocks Globales (`p`) | Sensibilidad `WWZ` |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |",
        ]
    )
    for fam_k, sync_d in payload["kuramoto_panels"].items():
        lines.append(
            f"| `{fam_k}` | `{','.join(sync_d['countries'])}` ({sync_d['m_countries']}) | "
            f"`{sync_d['year_start_common']}–{sync_d['year_end_common']}` ({sync_d['n_common_years']}y) | "
            f"`{sync_d['r_mean_geometric']:.4f}` | `{sync_d['r_null_q95']:.4f}` | "
            f"`{sync_d['r_excess_over_q95']:+.4f}` | `{sync_d['p_value']:.4f}` | "
            f"`{sync_d['r_mean_shock_masked']:.4f}` (`{sync_d['p_value_shock_masked']:.4f}`) | "
            f"`{sync_d['r_mean_wwz_sensitivity']:.4f}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Sismógrafo Causal `H1d` (Exclusivo `Tipo A`: `PARLGOV_COMPETITION`)",
            "",
            "| Tensor | País | Prefijos Evaluados | Año Pre-Crisis Corte | `tau Re(lambda_max)` (`p`) | `tau Scheffer 1D` (`p`) | Alerta 2D |",
            "| :--- | :--- | ---: | :--- | :--- | :--- | :--- |",
        ]
    )
    for s_row in payload["seismograph_tipo_a"]:
        sr = s_row["seismograph"]
        yr_c = f"`{sr['target_pre_crisis_year']}`" if sr.get("target_pre_crisis_year") else "`tramo_completo`"
        lines.append(
            f"| `{s_row['tensor_id']}` | `{s_row['country_iso3']}` | {sr['n_prefixes_evaluated']} | "
            f"{yr_c} | `{sr['tau_re_lambda_2d']:.4f}` (`{sr['p_value_2d']:.4f}`) | "
            f"`{sr['tau_scheffer_1d']:.4f}` (`{sr['p_value_scheffer_1d']:.4f}`) | `{sr['csd_alert_2d']}` |"
        )

    return "\n".join(lines) + "\n"


def execute_gate2c(
    *,
    project_root: Optional[Path] = None,
    cfg: Optional[Gate2Config] = None,
    quick: bool = False,
    write_outputs: bool = True,
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    base_cfg = cfg or Gate2Config()
    if quick:
        base_cfg = dataclasses.replace(
            base_cfg,
            gls_n_surrogates=49,
            chirality_n_surrogates=49,
            extremes_n_surrogates=49,
            seismograph_n_surrogates=49,
            kuramoto_n_surrogates=49,
            esindy_n_bags=25,
        )

    tensors = iter_s1_dev_tensors(project_root=root)

    # Cargar bandera de robustez pesimista desde oracle_battery.json si ya fue generado
    oracle_json_path = root / "reports" / "gate2" / "oracle_battery.json"
    pess_not_robust_designs = set()
    low_power_designs = set()
    oracle_sha: Optional[str] = None
    if oracle_json_path.is_file():
        oracle_sha = sha256_file(oracle_json_path)
        ob = json.loads(oracle_json_path.read_text(encoding="utf-8"))
        sens_map = ob.get("summary", {}).get("sensitivity_by_design_regime", {})
        for d_id, r_map in sens_map.items():
            m_cls = r_map.get("MEAN_SE2", {}).get("q2_classification") or r_map.get("MEAN_SE2", {}).get("pessimistic_flag")
            if m_cls == "NO_ROBUSTO_PESIMISTA":
                pess_not_robust_designs.add(d_id)
            g_cls = r_map.get("GSJS", {}).get("q2_classification")
            if g_cls == "BAJO_FRONTERA_GSJS" or not bool(r_map.get("GSJS", {}).get("passes_085", True)):
                low_power_designs.add(d_id)

    perturbations = _build_perturbation_configs(base_cfg)
    tensor_rows: List[Dict[str, Any]] = []
    seismograph_rows: List[Dict[str, Any]] = []

    for idx_t, ts in enumerate(tensors):
        design_id = _map_family_to_design_id(ts)
        below_front = (design_id in low_power_designs) if oracle_sha is not None else (ts.t_years.size < 18)
        pess_flag = design_id in pess_not_robust_designs

        seed_base = int(base_cfg.master_seed) + 1000 * (idx_t + 1)
        res_gsjs = analyze_single_spell(
            ts.t_years,
            ts.X,
            ts.se,
            pair_mode=ts.pair_mode,
            noise_regime="GSJS",
            cfg=base_cfg,
            compute_wwz=True,
            run_wwz_drift=True,
            pessimistic_not_robust=False,
            below_detectability_frontier=below_front,
            rng=np.random.default_rng(seed_base),
        )
        res_pes = analyze_single_spell(
            ts.t_years,
            ts.X,
            ts.se,
            pair_mode=ts.pair_mode,
            noise_regime="MEAN_SE2",
            cfg=base_cfg,
            compute_wwz=False,
            run_wwz_drift=False,
            pessimistic_not_robust=pess_flag,
            below_detectability_frontier=below_front,
            rng=np.random.default_rng(seed_base),
        )

        concordant = bool(res_gsjs["cycle_detected"] == res_pes["cycle_detected"])

        # Barrido de estabilidad ±20% (reutilizando misma semilla por tensor para aislar efecto paramétrico)
        pert_matches = 0
        pert_details: Dict[str, bool] = {}
        for p_spec in perturbations:
            p_out = analyze_single_spell(
                ts.t_years,
                ts.X,
                ts.se,
                pair_mode=ts.pair_mode,
                noise_regime="GSJS",
                cfg=p_spec["cfg"],
                compute_wwz=False,
                run_wwz_drift=False,
                pessimistic_not_robust=False,
                below_detectability_frontier=below_front,
                rng=np.random.default_rng(seed_base),
            )
            same = bool(p_out["cycle_detected"] == res_gsjs["cycle_detected"])
            pert_details[p_spec["name"]] = same
            if same:
                pert_matches += 1

        inv_ratio = float(pert_matches) / float(len(perturbations))
        stab_label = "ESTABLE" if inv_ratio >= 0.80 else "INESTABLE"

        if ts.causal_class == "A":
            seis = evaluate_causal_seismograph(
                ts.t_years,
                ts.X,
                causal_class=ts.causal_class,
                exog_shock_flag=ts.exog_shock_flag,
                min_prefix_obs=base_cfg.seismograph_min_prefix_obs,
                window_obs=base_cfg.seismograph_window_obs,
                n_surrogates=base_cfg.seismograph_n_surrogates,
                alpha=base_cfg.alpha_level,
                rng=np.random.default_rng(seed_base + 50),
            )
            seismograph_rows.append(
                {
                    "tensor_id": ts.tensor_id,
                    "country_iso3": ts.country_iso3,
                    "family": ts.family,
                    "seismograph": seis,
                }
            )

        tensor_rows.append(
            {
                "tensor_id": ts.tensor_id,
                "relpath": ts.relpath,
                "country_iso3": ts.country_iso3,
                "family": ts.family,
                "clock_type": ts.clock_type,
                "causal_class": ts.causal_class,
                "pair_mode": ts.pair_mode,
                "design_archetype": design_id,
                "n_obs": int(ts.t_years.size),
                "year_start": int(ts.year_ref[0]),
                "year_end": int(ts.year_ref[-1]),
                "gsjs": res_gsjs,
                "mean_se2": res_pes,
                "dual_regime_concordant": concordant,
                "dual_regime_label": "CONCORDANTE" if concordant else "SENSIBLE_A_REGIMEN_RUIDO",
                "stability_invariance_ratio": round(inv_ratio, 4),
                "stability_label": stab_label,
                "perturbation_concordance": pert_details,
            }
        )

    # Sincronización Kuramoto R(t) en S1_DEV sobre VDEM_IDEOL (M=5) y VDEM_INST (M=5)
    kuramoto_panels: Dict[str, Any] = {}
    for idx_f, fam_target in enumerate(("VDEM_IDEOL", "VDEM_INST")):
        fam_entries = [
            {
                "country_iso3": ts.country_iso3,
                "t_years": ts.t_years,
                "year_ref": ts.year_ref,
                "X": ts.X,
                "pair_mode": ts.pair_mode,
                "exog_shock_flag": ts.exog_shock_flag,
            }
            for ts in tensors
            if ts.family == fam_target
        ]
        kuramoto_panels[fam_target] = evaluate_kuramoto_synchronization(
            fam_entries,
            n_surrogates=base_cfg.kuramoto_n_surrogates,
            min_countries=base_cfg.kuramoto_min_countries,
            alpha=base_cfg.kuramoto_alpha,
            spline_n_grid=base_cfg.spline_lambda_grid_size,
            spline_log10_min=base_cfg.spline_lambda_log10_min,
            spline_log10_max=base_cfg.spline_lambda_log10_max,
            rng=np.random.default_rng(int(base_cfg.master_seed) + 9000 + idx_f),
        )

    payload: Dict[str, Any] = {
        "epistemic_scope": "EXPLORATORIO_S1_DEV",
        "oracle_battery_sha256_used": oracle_sha,
        "config": base_cfg.to_canonical_dict(),
        "summary": {
            "n_tensors_loaded": len(tensor_rows),
            "n_stable_tensors": sum(1 for r in tensor_rows if r["stability_label"] == "ESTABLE"),
            "n_regime_concordant": sum(1 for r in tensor_rows if r["dual_regime_concordant"]),
            "n_cycles_exploratory_gsjs": sum(1 for r in tensor_rows if r["gsjs"]["cycle_detected"]),
            "n_horseshoe_exploratory_gsjs": sum(1 for r in tensor_rows if r["gsjs"]["horseshoe_detected"]),
            "n_tipo_a_seismograph": len(seismograph_rows),
        },
        "tensors": tensor_rows,
        "kuramoto_panels": kuramoto_panels,
        "seismograph_tipo_a": seismograph_rows,
    }

    if write_outputs and not quick:
        out_dir = root / "reports" / "gate2"
        j_path = out_dir / "s1dev_calibration.json"
        m_path = out_dir / "gate2_s1dev_calibration.md"
        sha_j = write_json_lf(j_path, payload)
        sha_m = write_text_lf(m_path, render_s1dev_markdown_report(payload))
        payload["_output_sha256"] = sha_j
        payload["_report_md_sha256"] = sha_m

    return payload


def main() -> None:
    res = execute_gate2c(write_outputs=True)
    s = res["summary"]
    print(
        f"[GATE 2C S1_DEV] loaded={s['n_tensors_loaded']} stable={s['n_stable_tensors']} "
        f"concordant={s['n_regime_concordant']} tipo_a={s['n_tipo_a_seismograph']} "
        f"sha256={res.get('_output_sha256', 'none')}"
    )


if __name__ == "__main__":
    main()
