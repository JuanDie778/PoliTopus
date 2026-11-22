"""Orquestador de Fase G3 (`Gate 2C v1.2`): calibración sobre los 28 tensores `S1_DEV + S1_LONG_DEV`.

Cumple íntegramente §4 y §8 del Pliego USA Gold-Standard Lab:
  1. Accede a datos exclusivamente vía `iter_gate2_v12_tensors()` -> `load_for_gate("G2", ...)`.
  2. Proyecta cada tensor mediante `project_plane(ts, spec)` (`PLANE_REGISTRY_V12`, guarda §8.1).
  3. Evalúa doble régimen `GSJS` vs `MEAN_SE2`, estabilidad ante 10 perturbaciones `±20%`,
     curvatura `H1c` a nivel de polos (`F3a`, `F3b`) y electorado (`F10b`), y sismógrafo causal
     `H1d` filtrado por canal `Tipo A` (§8.2).
  4. Ejecuta validación temporal bloqueada `<= 1932` vs `1933–1995` (`EXPLORATORIO_BLOQUE_TEMPORAL`)
     sobre las 7 familias seculares pre-*New Deal* (`F1, F2a, F3a, F3b, F6, F7, F9`).
  5. Preserva intacto `reports/gate2/s1dev_calibration.json` (`v1.1`) escribiendo en `reports/gate2/v1_2/`.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliTensorND, iter_gate2_v12_tensors
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.pipeline import analyze_poli_series, analyze_single_spell
from politopus.planes import (
    compute_sawtooth_ccf_summary,
    get_plane_spec_for_family,
    plane_registry_v12_canonical_list,
    plane_registry_v12_sha256,
    project_plane,
    tipo_a_plane_or_none,
)
from politopus.runners.run_gate2c import _build_perturbation_configs
from politopus.seismograph import evaluate_causal_seismograph
from politopus.sync import evaluate_kuramoto_synchronization

LONG_TEMPORAL_BLOCK_FAMILIES = (
    "USA_EXEC_COMPETITION_BIENNIAL",
    "USA_VOTEVIEW_BICAMERAL_BIENNIAL",
    "USA_PARTY_POLES_HOUSE",
    "USA_PARTY_POLES_SENATE",
    "USA_HOUSE_POPVOTE_BIENNIAL",
    "USA_INST_EROSION_ANNUAL",
    "USA_PRES_ELECTION_INCUMBENCY",
)


def map_v12_family_to_design_id(ts: PoliTensorND) -> str:
    """Regla preregistrada de mapeo: arquetipo de menor `N` con `CV_dt >=` real por reloj/familia."""
    fam = ts.family.upper()
    if fam in {"VDEM_IDEOL", "VDEM_INST", "USA_INST_EROSION_ANNUAL"}:
        return "G1_ANNUAL_51"
    if fam == "VOTEVIEW_HOUSE":
        return "G2_BIENNIAL_26"
    if fam == "USA_THERMOSTAT_BIENNIAL":
        return "G3_BIENNIAL_22"
    if fam == "PARLGOV_COMPETITION":
        dt = np.diff(ts.t_years)
        cv = float(np.std(dt) / max(float(np.mean(dt)), 1e-9))
        return "G5_ELECTORAL_14_HIGH" if cv >= 0.28 else "G4_ELECTORAL_16_MOD"
    if fam in {
        "USA_EXEC_COMPETITION_BIENNIAL",
        "USA_VOTEVIEW_BICAMERAL_BIENNIAL",
        "USA_PARTY_POLES_HOUSE",
        "USA_PARTY_POLES_SENATE",
    }:
        return "G7_BIENNIAL_70"
    if fam in {"USA_VOTEVIEW_TRIFECTA_BIENNIAL", "USA_HOUSE_POPVOTE_BIENNIAL"}:
        return "G8_BIENNIAL_32"
    if fam == "USA_MACRO_POLITY_ANNUAL":
        return "G9_ANNUAL_44"
    if fam == "USA_MOOD_QUARTERLY":
        return "G10_QUARTERLY_149"
    if fam == "USA_EXEC_APPROVAL_QUARTERLY":
        return "G11_QUARTERLY_196_IRR"
    if fam == "USA_PRES_ELECTION_INCUMBENCY":
        return "G12_ELECTORAL_42"
    if fam == "USA_ANES_PARTY_AFFECT_LIKES":
        return "G5_ELECTORAL_14_HIGH"
    return "G1_ANNUAL_51"


def render_s1dev_v12_markdown_report(payload: Dict[str, Any]) -> str:
    """Renderiza `gate2_s1dev_v12_calibration.md` 100% desde `s1dev_v12_calibration.json`."""
    summ = payload["summary"]
    lines: List[str] = [
        "# Informe de Calibración `Gate 2C v1.2` (`S1_DEV + S1_LONG_DEV`, §4 y §8 Pliego USA)",
        "",
        f"- **Alcance epistémico:** `{payload['epistemic_scope']}` (`{summ['n_tensors_loaded']}` tensores autorizados: "
        f"`16` legados `S1_DEV` + `{summ['n_s1_dev_v12_ext']}` `S1_DEV v1.2` + `{summ['n_s1_long_dev']}` `S1_LONG_DEV`)",
        f"- **Registro de planos 2D (`PLANE_REGISTRY_V12` SHA-256):** `{payload['plane_registry_sha256'][:16]}…`",
        f"- **Paridad de veredicto con `v1.1` en los `16` tensores legados:** `{summ['legacy_16_verdict_parity_count']}/16`",
        f"- **Tensores con invarianza `>= 0.80` ante perturbación `±20%`:** `{summ['n_stable_tensors']}/{summ['n_tensors_loaded']}`",
        f"- **Tensores concordantes entre `GSJS` y `MEAN_SE2`:** `{summ['n_regime_concordant']}/{summ['n_tensors_loaded']}`",
        f"- **Planos `Tipo A` evaluados en sismógrafo causal `H1d` (§8.2):** `{summ['n_tipo_a_seismograph_evaluated']}` "
        f"(`NO_EVALUABLE` por canal único `Tipo A`: `{summ['n_tipo_a_single_channel_not_evaluable']}`)",
        "",
        "## 1. Registro Preregistrado de Planos 2D (`PLANE_REGISTRY_V12`, Tabla Q2)",
        "",
        "| Familia | `plane_id` | Ejes / Derivación | `pair_mode` | Hipótesis |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for sp in payload["plane_registry"]:
        axes_txt = (
            f"`{sp['channels']}`"
            if sp["channels"] is not None
            else f"`{sp['derived_names']}` = `{sp['derived']}`"
        )
        lines.append(
            f"| `{sp['family']}` | `{sp['plane_id']}` | {axes_txt} | `{sp['pair_mode']}` | `{','.join(sp['hypotheses'])}` |"
        )

    lines.extend(
        [
            "",
            "## 2. Diagnósticos por Tensor Autorizado (`GSJS` vs `MEAN_SE2` + Estabilidad `±20%`)",
            "",
            "| Tensor | Bucket | Familia | `N` | Arquetipo | Modo Par | Veredicto `GSJS` | `T_GLS` (`p`) | `WSINDy` | `H1c` (`gamma`, `p`, 2-polos) | Régimen Dual | Invarianza `±20%` |",
            "| :--- | :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for row in payload["tensors"]:
        gs = row["gsjs"]
        t_txt = (
            f"`{gs['estimated_period_yr']:.2f}y` (`{gs['gls']['p_value']:.3f}`)"
            if gs["estimated_period_yr"] is not None
            else "`N/A`"
        )
        ws = gs["wsindy"]
        ws_txt = f"`{ws['selected_library']}` (`{ws['neff_residual_shared']:.1f}`)"
        ext = gs["extremes"]
        ext_txt = f"`{ext['gamma_d2p_di2']:.2f}` (`{ext['p_value']:.3f}`, `{ext['lind_mehlum_two_poles']}`)"
        dual_lbl = "CONCORDANTE" if row["dual_regime_concordant"] else "SENSIBLE_A_REGIMEN_RUIDO"
        stab_lbl = f"`{row['stability_invariance_ratio']:.2f}` ({row['stability_label']})"
        lines.append(
            f"| `{row['tensor_id']}` | `{row['gate2_bucket']}` | `{row['family']}` | {row['n_obs']} | "
            f"`{row['design_archetype']}` | `{row['pair_mode']}` | `{gs['primary_verdict']}` | {t_txt} | "
            f"{ws_txt} | {ext_txt} | `{dual_lbl}` | {stab_lbl} |"
        )

    lines.extend(
        [
            "",
            "## 3. Curvatura de Polos y Electorado `H1c` (§8.3: `F3a`, `F3b`, `F10b` y `F7` exploratorio)",
            "",
            "| Tensor | Familia | Plano `(I, P)` | `gamma (d²P/dI²)` | `t_HAC` | `p-valor` | Dos Polos (Lind-Mehlum) | Asimetría | Detectado |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | :---: | ---: | :---: |",
        ]
    )
    for h_row in payload["pole_and_affect_h1c"]:
        ex = h_row["extremes"]
        lines.append(
            f"| `{h_row['tensor_id']}` | `{h_row['family']}` | `{h_row['channel_names']}` | "
            f"`{ex['gamma_d2p_di2']:+.4f}` | `{ex['t_hac']:+.3f}` | `{ex['p_value']:.4f}` | "
            f"`{ex['lind_mehlum_two_poles']}` | `{ex['pole_asymmetry_index']:+.3f}` | **{h_row['horseshoe_detected']}** |"
        )

    lines.extend(
        [
            "",
            "## 4. Sismógrafo Causal `H1d` Filtrado por Canal `Tipo A` (§8.2)",
            "",
            "| Tensor | País | Familia | Estado Filtro `Tipo A` | Canales `Tipo A` Usados | Prefijos | Corte Pre-Crisis | `tau Re(lambda_max)` (`p`) | `tau Scheffer 1D` (`p`) | Alerta 2D |",
            "| :--- | :---: | :--- | :--- | :--- | ---: | :--- | :--- | :--- | :---: |",
        ]
    )
    for s_row in payload["seismograph_tipo_a"]:
        if s_row["filter_status"].startswith("NO_EVALUABLE"):
            lines.append(
                f"| `{s_row['tensor_id']}` | `{s_row['country_iso3']}` | `{s_row['family']}` | "
                f"`{s_row['filter_status']}` | `{s_row['tipo_a_channels']}` | — | — | — | — | `NO_EVALUABLE` |"
            )
        else:
            sr = s_row["seismograph"]
            yr_c = f"`{sr['target_pre_crisis_year']}`" if sr.get("target_pre_crisis_year") else "`tramo_completo`"
            lines.append(
                f"| `{s_row['tensor_id']}` | `{s_row['country_iso3']}` | `{s_row['family']}` | "
                f"`{s_row['filter_status']}` | `{s_row['tipo_a_channels']}` | {sr['n_prefixes_evaluated']} | "
                f"{yr_c} | `{sr['tau_re_lambda_2d']:+.4f}` (`{sr['p_value_2d']:.4f}`) | "
                f"`{sr['tau_scheffer_1d']:+.4f}` (`{sr['p_value_scheffer_1d']:.4f}`) | `{sr['csd_alert_2d']}` |"
            )

    lines.extend(
        [
            "",
            "## 5. Validación Temporal Bloqueada `<= 1932` vs `1933–1995` (§4, `EXPLORATORIO_BLOQUE_TEMPORAL`)",
            "",
            "| Familia | Bloque `<= 1932` (`N`, Veredicto, `T_GLS`) | Bloque `1933–1995` (`N`, Veredicto, `T_GLS`) | Concordancia Ciclo | Concordancia `H1c` | Razón `T_1 / T_2` |",
            "| :--- | :--- | :--- | :---: | :---: | ---: |",
        ]
    )
    for b_row in payload["temporal_blocks_usa_long"]:
        b1 = b_row["block_le1932"]
        b2 = b_row["block_1933_1995"]
        t1_s = f"{b1['estimated_period_yr']:.2f}y" if b1["estimated_period_yr"] else "N/A"
        t2_s = f"{b2['estimated_period_yr']:.2f}y" if b2["estimated_period_yr"] else "N/A"
        rat_s = f"`{b_row['period_ratio']:.3f}`" if b_row["period_ratio"] is not None else "`N/A`"
        lines.append(
            f"| `{b_row['family']}` | `N={b1['n_obs']}`, `{b1['primary_verdict']}`, `{t1_s}` | "
            f"`N={b2['n_obs']}`, `{b2['primary_verdict']}`, `{t2_s}` | "
            f"`{b_row['cycle_concordant']}` | `{b_row['horseshoe_concordant']}` | {rat_s} |"
        )

    lines.extend(
        [
            "",
            "## 6. Diagnósticos No Diferenciales `CCF` sobre Contadores en Diente de Sierra (§8.1)",
            "",
            "| Tensor | Familia | Contador (`wsindy_derivative_allowed=False`) | Canal Referencia | `r(lag=0)` | Derivadas Calculadas |",
            "| :--- | :--- | :--- | :--- | ---: | :---: |",
        ]
    )
    for c_row in payload["sawtooth_ccf_diagnostics"]:
        lines.append(
            f"| `{c_row['tensor_id']}` | `{c_row['family']}` | `{c_row['counter_channel']}` | "
            f"`{c_row['reference_channel']}` | `{c_row['zero_lag_r']:+.4f}` | `{c_row['derivatives_computed']}` |"
        )

    lines.extend(
        [
            "",
            "## 7. Sincronización Multi-País de Kuramoto `R(t)` en `S1_DEV` (`1950–1995`)",
            "",
            "| Familia | Países (`M`) | Ventana Común | `R_geom` | `q95(R_nulo)` | Exceso `R - q95` | `p-valor` | Sin Shocks (`p`) |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |",
        ]
    )
    for fam_k, sync_d in payload["kuramoto_panels"].items():
        lines.append(
            f"| `{fam_k}` | `{','.join(sync_d['countries'])}` ({sync_d['m_countries']}) | "
            f"`{sync_d['year_start_common']}–{sync_d['year_end_common']}` ({sync_d['n_common_years']}y) | "
            f"`{sync_d['r_mean_geometric']:.4f}` | `{sync_d['r_null_q95']:.4f}` | "
            f"`{sync_d['r_excess_over_q95']:+.4f}` | `{sync_d['p_value']:.4f}` | "
            f"`{sync_d['r_mean_shock_masked']:.4f}` (`{sync_d['p_value_shock_masked']:.4f}`) |"
        )

    return "\n".join(lines) + "\n"


def execute_gate2c_v12(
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

    tensors = iter_gate2_v12_tensors(project_root=root)

    oracle_v12_path = root / "reports" / "gate2" / "v1_2" / "oracle_battery_v12.json"
    pess_not_robust_designs = set()
    low_power_designs = set()
    oracle_sha: Optional[str] = None
    if oracle_v12_path.is_file():
        oracle_sha = sha256_file(oracle_v12_path)
        ob = json.loads(oracle_v12_path.read_text(encoding="utf-8"))
        sens_map = ob.get("summary", {}).get("sensitivity_by_design_regime", {})
        for d_id, r_map in sens_map.items():
            m_cls = r_map.get("MEAN_SE2", {}).get("q2_classification")
            if m_cls == "NO_ROBUSTO_PESIMISTA":
                pess_not_robust_designs.add(d_id)
            g_cls = r_map.get("GSJS", {}).get("q2_classification")
            if g_cls == "BAJO_FRONTERA_GSJS" or not bool(r_map.get("GSJS", {}).get("passes_085", True)):
                low_power_designs.add(d_id)

    legacy_v11_verdicts: Dict[str, str] = {}
    legacy_cal_path = root / "reports" / "gate2" / "s1dev_calibration.json"
    if legacy_cal_path.is_file():
        leg_data = json.loads(legacy_cal_path.read_text(encoding="utf-8"))
        for r_leg in leg_data.get("tensors", []):
            legacy_v11_verdicts[str(r_leg["tensor_id"])] = str(r_leg["gsjs"]["primary_verdict"])

    # Preservar exactamente las semillas 1000*(idx+1) de los 16 tensores legados para paridad numérica exacta con v1.1
    legacy_sorted = [ts for ts in tensors if ts.gate2_bucket == "s1_dev_legacy"]
    ext_sorted = [ts for ts in tensors if ts.gate2_bucket != "s1_dev_legacy"]
    ordered_tensors = legacy_sorted + ext_sorted

    perturbations = _build_perturbation_configs(base_cfg)
    tensor_rows: List[Dict[str, Any]] = []
    pole_h1c_rows: List[Dict[str, Any]] = []
    seismograph_rows: List[Dict[str, Any]] = []
    temporal_block_rows: List[Dict[str, Any]] = []
    sawtooth_ccf_rows: List[Dict[str, Any]] = []
    projected_by_id: Dict[str, Any] = {}

    for idx_t, ts in enumerate(ordered_tensors):
        spec = get_plane_spec_for_family(ts.family)
        ps = project_plane(ts, spec)
        projected_by_id[ts.tensor_id] = ps

        design_id = map_v12_family_to_design_id(ts)
        below_front = (design_id in low_power_designs) if oracle_sha is not None else (ps.t_years.size < 18)
        pess_flag = design_id in pess_not_robust_designs
        expl_h1c = "H1c_exploratory" in spec.hypotheses

        seed_base = int(base_cfg.master_seed) + 1000 * (idx_t + 1)
        res_gsjs = analyze_poli_series(
            ps,
            noise_regime="GSJS",
            cfg=base_cfg,
            compute_wwz=True,
            run_wwz_drift=True,
            run_exploratory_extremes=expl_h1c,
            pessimistic_not_robust=False,
            below_detectability_frontier=below_front,
            rng=np.random.default_rng(seed_base),
        )
        res_pes = analyze_poli_series(
            ps,
            noise_regime="MEAN_SE2",
            cfg=base_cfg,
            compute_wwz=False,
            run_wwz_drift=False,
            run_exploratory_extremes=expl_h1c,
            pessimistic_not_robust=pess_flag,
            below_detectability_frontier=below_front,
            rng=np.random.default_rng(seed_base),
        )

        concordant = bool(res_gsjs["cycle_detected"] == res_pes["cycle_detected"])

        pert_matches = 0
        pert_details: Dict[str, bool] = {}
        for p_spec in perturbations:
            p_out = analyze_poli_series(
                ps,
                noise_regime="GSJS",
                cfg=p_spec["cfg"],
                compute_wwz=False,
                run_wwz_drift=False,
                run_exploratory_extremes=False,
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

        # §8.3: reporte dedicado de H1c en polos (F3a, F3b), electorado (F10b) y F7 exploratorio
        if ts.family in {
            "USA_PARTY_POLES_HOUSE",
            "USA_PARTY_POLES_SENATE",
            "USA_ANES_PARTY_AFFECT_LIKES",
            "USA_INST_EROSION_ANNUAL",
        }:
            pole_h1c_rows.append(
                {
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    "plane_id": ps.plane_id,
                    "channel_names": list(ps.channel_names),
                    "exploratory_only": expl_h1c,
                    "horseshoe_detected": bool(res_gsjs["extremes"]["horseshoe_detected"]),
                    "extremes": res_gsjs["extremes"],
                }
            )

        # §8.2: sismógrafo causal H1d filtrado estrictamente por canal Tipo A
        ps_a, st_a, ch_a = tipo_a_plane_or_none(ts, spec)
        if ps_a is not None:
            seis = evaluate_causal_seismograph(
                ps_a.t_years,
                ps_a.X,
                causal_class=ps_a.causal_class,
                exog_shock_flag=ps_a.exog_shock_flag,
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
                    "plane_id": ps_a.plane_id,
                    "filter_status": st_a,
                    "tipo_a_channels": list(ch_a),
                    "seismograph": seis,
                }
            )
        elif st_a == "NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL":
            seismograph_rows.append(
                {
                    "tensor_id": ts.tensor_id,
                    "country_iso3": ts.country_iso3,
                    "family": ts.family,
                    "plane_id": ps.plane_id,
                    "filter_status": st_a,
                    "tipo_a_channels": list(ch_a),
                    "seismograph": None,
                }
            )

        # §8.1: CCF sin derivadas sobre contadores deterministas
        for ccf_item in compute_sawtooth_ccf_summary(ts):
            sawtooth_ccf_rows.append(
                {
                    "tensor_id": ts.tensor_id,
                    "family": ts.family,
                    **ccf_item,
                }
            )

        # §4: validación temporal bloqueada <= 1932 vs 1933–1995 en las 7 series largas seculares
        if ts.family in LONG_TEMPORAL_BLOCK_FAMILIES:
            m_b1 = ps.year_ref <= 1932
            m_b2 = (ps.year_ref >= 1933) & (ps.year_ref <= 1995)
            if int(np.sum(m_b1)) >= 10 and int(np.sum(m_b2)) >= 10:
                out_b1 = analyze_single_spell(
                    ps.t_years[m_b1],
                    ps.X[m_b1],
                    ps.se[m_b1],
                    pair_mode=ps.pair_mode,
                    noise_regime="GSJS",
                    cfg=base_cfg,
                    compute_wwz=False,
                    run_wwz_drift=False,
                    run_exploratory_extremes=expl_h1c,
                    plane_meta={"derivative_guard_passed": True},
                    rng=np.random.default_rng(seed_base + 301),
                )
                out_b2 = analyze_single_spell(
                    ps.t_years[m_b2],
                    ps.X[m_b2],
                    ps.se[m_b2],
                    pair_mode=ps.pair_mode,
                    noise_regime="GSJS",
                    cfg=base_cfg,
                    compute_wwz=False,
                    run_wwz_drift=False,
                    run_exploratory_extremes=expl_h1c,
                    plane_meta={"derivative_guard_passed": True},
                    rng=np.random.default_rng(seed_base + 302),
                )
                t1_est = out_b1["estimated_period_yr"]
                t2_est = out_b2["estimated_period_yr"]
                p_rat = (
                    round(max(float(t1_est) / float(t2_est), float(t2_est) / float(t1_est)), 4)
                    if (t1_est is not None and t2_est is not None and t1_est > 0 and t2_est > 0)
                    else None
                )
                temporal_block_rows.append(
                    {
                        "epistemic_tag": "EXPLORATORIO_BLOQUE_TEMPORAL",
                        "tensor_id": ts.tensor_id,
                        "family": ts.family,
                        "pair_mode": ps.pair_mode,
                        "block_le1932": {
                            "n_obs": int(np.sum(m_b1)),
                            "year_start": int(ps.year_ref[m_b1][0]),
                            "year_end": int(ps.year_ref[m_b1][-1]),
                            "primary_verdict": out_b1["primary_verdict"],
                            "cycle_detected": out_b1["cycle_detected"],
                            "horseshoe_detected": out_b1["horseshoe_detected"],
                            "estimated_period_yr": t1_est,
                        },
                        "block_1933_1995": {
                            "n_obs": int(np.sum(m_b2)),
                            "year_start": int(ps.year_ref[m_b2][0]),
                            "year_end": int(ps.year_ref[m_b2][-1]),
                            "primary_verdict": out_b2["primary_verdict"],
                            "cycle_detected": out_b2["cycle_detected"],
                            "horseshoe_detected": out_b2["horseshoe_detected"],
                            "estimated_period_yr": t2_est,
                        },
                        "cycle_concordant": bool(out_b1["cycle_detected"] == out_b2["cycle_detected"]),
                        "horseshoe_concordant": bool(
                            out_b1["horseshoe_detected"] == out_b2["horseshoe_detected"]
                        ),
                        "period_ratio": p_rat,
                    }
                )

        leg_prev = legacy_v11_verdicts.get(ts.tensor_id)
        leg_same = (leg_prev == res_gsjs["primary_verdict"]) if leg_prev is not None else None

        tensor_rows.append(
            {
                "tensor_id": ts.tensor_id,
                "relpath": ts.relpath,
                "gate2_bucket": ts.gate2_bucket,
                "country_iso3": ts.country_iso3,
                "family": ts.family,
                "plane_id": ps.plane_id,
                "projected_channels": list(ps.channel_names),
                "clock_type": ts.clock_type,
                "causal_class": ps.causal_class,
                "pair_mode": ps.pair_mode,
                "design_archetype": design_id,
                "n_obs": int(ps.t_years.size),
                "year_start": int(ps.year_ref[0]),
                "year_end": int(ps.year_ref[-1]),
                "legacy_v11_verdict": leg_prev,
                "legacy_v11_verdict_identical": leg_same,
                "gsjs": res_gsjs,
                "mean_se2": res_pes,
                "dual_regime_concordant": concordant,
                "dual_regime_label": "CONCORDANTE" if concordant else "SENSIBLE_A_REGIMEN_RUIDO",
                "stability_invariance_ratio": round(inv_ratio, 4),
                "stability_label": stab_label,
                "perturbation_concordance": pert_details,
            }
        )

    kuramoto_panels: Dict[str, Any] = {}
    for idx_f, fam_target in enumerate(("VDEM_IDEOL", "VDEM_INST")):
        fam_entries = [
            {
                "country_iso3": projected_by_id[ts.tensor_id].country_iso3,
                "t_years": projected_by_id[ts.tensor_id].t_years,
                "year_ref": projected_by_id[ts.tensor_id].year_ref,
                "X": projected_by_id[ts.tensor_id].X,
                "pair_mode": projected_by_id[ts.tensor_id].pair_mode,
                "exog_shock_flag": projected_by_id[ts.tensor_id].exog_shock_flag,
            }
            for ts in legacy_sorted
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

    n_leg_parity = sum(1 for r in tensor_rows if r["legacy_v11_verdict_identical"] is True)
    payload: Dict[str, Any] = {
        "epistemic_scope": "EXPLORATORIO_S1_DEV_AND_S1_LONG_DEV",
        "oracle_battery_v12_sha256_used": oracle_sha,
        "plane_registry_sha256": plane_registry_v12_sha256(),
        "plane_registry": plane_registry_v12_canonical_list(),
        "config": base_cfg.to_canonical_dict(),
        "summary": {
            "n_tensors_loaded": len(tensor_rows),
            "n_s1_dev_legacy": sum(1 for r in tensor_rows if r["gate2_bucket"] == "s1_dev_legacy"),
            "n_s1_dev_v12_ext": sum(1 for r in tensor_rows if r["gate2_bucket"] == "s1_dev_v12_ext"),
            "n_s1_long_dev": sum(1 for r in tensor_rows if r["gate2_bucket"] == "s1_long_dev"),
            "legacy_16_verdict_parity_count": n_leg_parity,
            "n_stable_tensors": sum(1 for r in tensor_rows if r["stability_label"] == "ESTABLE"),
            "n_regime_concordant": sum(1 for r in tensor_rows if r["dual_regime_concordant"]),
            "n_cycles_exploratory_gsjs": sum(1 for r in tensor_rows if r["gsjs"]["cycle_detected"]),
            "n_horseshoe_exploratory_gsjs": sum(1 for r in tensor_rows if r["gsjs"]["horseshoe_detected"]),
            "n_tipo_a_seismograph_evaluated": sum(
                1 for s in seismograph_rows if s["seismograph"] is not None
            ),
            "n_tipo_a_single_channel_not_evaluable": sum(
                1 for s in seismograph_rows if s["seismograph"] is None
            ),
            "n_temporal_block_families": len(temporal_block_rows),
            "n_sawtooth_ccf_checked": len(sawtooth_ccf_rows),
        },
        "tensors": tensor_rows,
        "pole_and_affect_h1c": pole_h1c_rows,
        "seismograph_tipo_a": seismograph_rows,
        "temporal_blocks_usa_long": temporal_block_rows,
        "sawtooth_ccf_diagnostics": sawtooth_ccf_rows,
        "kuramoto_panels": kuramoto_panels,
    }

    if write_outputs and not quick:
        out_dir = root / "reports" / "gate2" / "v1_2"
        out_dir.mkdir(parents=True, exist_ok=True)
        j_path = out_dir / "s1dev_v12_calibration.json"
        m_path = out_dir / "gate2_s1dev_v12_calibration.md"
        sha_j = write_json_lf(j_path, payload)
        sha_m = write_text_lf(m_path, render_s1dev_v12_markdown_report(payload))
        payload["_output_sha256"] = sha_j
        payload["_report_md_sha256"] = sha_m

    return payload


def main() -> None:
    res = execute_gate2c_v12(write_outputs=True)
    s = res["summary"]
    print(
        f"[GATE 2C v1.2] loaded={s['n_tensors_loaded']} (leg={s['n_s1_dev_legacy']}, ext={s['n_s1_dev_v12_ext']}, long={s['n_s1_long_dev']}) "
        f"leg_parity={s['legacy_16_verdict_parity_count']}/16 stable={s['n_stable_tensors']} "
        f"concordant={s['n_regime_concordant']} tipo_a={s['n_tipo_a_seismograph_evaluated']} "
        f"blocks={s['n_temporal_block_families']} sha256={res.get('_output_sha256', 'none')}"
    )


if __name__ == "__main__":
    main()
