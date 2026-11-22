"""Orquestador de Fase 2A: benchmark `1×100` + batería sintética Anti-Slutsky-Yule (`--quick`/`--full`).

Genera de forma 100% determinista (sin sellos de tiempo variables dentro del JSON):
  - `reports/gate2/oracle_battery.json` (o `oracle_battery_quick.json` en `--quick`)
  - `reports/gate2/gate2_oracle_report.md` renderizado íntegramente desde JSON (cero números a mano).
"""

from __future__ import annotations

import argparse
import functools
import os
from pathlib import Path
from typing import Any, Dict, List

from oracles.battery import benchmark_single_cell, run_oracle_battery
from oracles.sampling import (
    compact_real_profiles_to_six_archetypes,
    compact_real_profiles_to_twelve_archetypes_v12,
)
from politopus.config import Gate2Config
from politopus.data_access import (
    DEFAULT_PROJECT_ROOT,
    extract_gate2_v12_oracle_profiles,
    extract_s1_dev_oracle_profiles,
)
from politopus.io_utils import write_json_lf, write_text_lf
from politopus.pipeline import analyze_oracle_panel, analyze_oracle_sample


def render_oracle_markdown_report(payload: Dict[str, Any]) -> str:
    """Renderiza `gate2_oracle_report.md` 100% desde el diccionario JSON verificado."""
    summ = payload["summary"]
    lines: List[str] = [
        "# Informe de Batería de Oráculos Sintéticos Anti-Slutsky-Yule (`Gate 2A`)",
        "",
        f"- **Réplicas por celda:** `{payload['n_replicates_per_cell']}`",
        f"- **Semilla maestra:** `{payload['master_seed']}`",
        f"- **Veredicto global de especificidad nula (`FPR <= 0.05` en todas las celdas):** "
        f"`{'PASS' if summ['all_nulls_fpr_le_005'] else 'FAIL'}`",
        f"- **Máxima `FPR` de ciclo observada:** `{summ['max_cycle_fpr']:.4f}`",
        f"- **Máxima `FPR` de quiralidad `H1b` (`conjugate_2d` reversible):** `{summ['max_chirality_fpr']:.4f}`",
        f"- **Máxima `FPR` de herradura `H1c` observada:** `{summ['max_horseshoe_fpr']:.4f}`",
        f"- **Máxima `FPR` de deriva de período `WWZ` (nulos / `P1..P3` estacionarios):** "
        f"`{summ['max_null_drift_fpr']:.4f}` / `{summ['max_stationary_osc_drift_fpr']:.4f}`",
        f"- **Máxima `FPR` de sincronización independiente `R(t)`:** `{summ['max_panel_independent_fpr']:.4f}`",
        "",
        f"## 1. Los {len(payload['designs'])} Arquetipos de Malla (`S1_DEV + S1_LONG_DEV` + Frontera Sintética)",
        "",
        "| Diseño | Familia | Reloj | `N_obs` | `Span_yr` | `mean(dt)` | `CV_dt` | `eta_opt` | `eta_pes` | Modo geométrico |",
        "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | :--- | :--- |",
    ]
    for d in payload["designs"]:
        lines.append(
            f"| `{d['design_id']}` | `{d['family_archetype']}` | `{d['clock_type']}` | "
            f"{d['n_obs']} | {d['span_yr']:.2f} | {d['mean_dt_yr']:.2f} | {d['cv_dt']:.3f} | "
            f"`{d['eta_opt_by_ch']}` | `{d['eta_pes_by_ch']}` | `{d['pair_mode']}` |"
        )

    lines.extend(
        [
            "",
            "## 2. Especificidad Anti-Slutsky-Yule por Celda Nula (`FPR <= 0.05`)",
            "",
            "| Oráculo Nulo | Diseño | Régimen Ruido | `N_rep` | `FPR Ciclo` | `IC95% Ciclo` | `FPR Quiralidad` | `FPR H1c` | `FPR Deriva T` | Estado |",
            "| :--- | :--- | :--- | ---: | ---: | :--- | ---: | ---: | ---: | :--- |",
        ]
    )
    for c in payload["null_cells"]:
        ok = (
            c["pass_cycle_fpr_le_005"]
            and c["pass_chirality_fpr_le_005"]
            and c["pass_horseshoe_fpr_le_005"]
            and c["pass_drift_fpr_le_005"]
        )
        chir_txt = (
            f"`{c['chirality_fpr']:.4f}`"
            if c["chirality_null_applicable"] and c["chirality_fpr"] is not None
            else f"`N/A ({c['chirality_rate']:.4f})`"
        )
        lines.append(
            f"| `{c['oracle_id']}` | `{c['design_id']}` | `{c['noise_regime']}` | {c['n_replicates']} | "
            f"`{c['cycle_fpr']:.4f}` | `[{c['cycle_fpr_ci95'][0]:.4f}, {c['cycle_fpr_ci95'][1]:.4f}]` | "
            f"{chir_txt} | `{c['horseshoe_fpr']:.4f}` | `{c['drift_fpr']:.4f}` | `{'PASS' if ok else 'FAIL'}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Sensibilidad en Oráculos con Verdad Analítica (`GSJS` vs `MEAN_SE2`)",
            "",
            "| Oráculo Positivo | Diseño | Régimen Ruido | `Sens. Ciclo` | `IC95%` | `Sens. Quiralidad` | `Sens. H1c` | `Deriva T` | Error rel. mediano `T` |",
            "| :--- | :--- | :--- | ---: | :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for c in payload["positive_cells"]:
        err_txt = f"`{c['median_period_rel_error']:.4f}`" if c["median_period_rel_error"] is not None else "`N/A`"
        dr_txt = (
            f"`{c['period_drift_sensitivity']:.4f}` (FPR)"
            if c.get("stationary_oscillator_drift_null")
            else f"`{c['period_drift_sensitivity']:.4f}`"
        )
        lines.append(
            f"| `{c['oracle_id']}` | `{c['design_id']}` | `{c['noise_regime']}` | "
            f"`{c['cycle_sensitivity']:.4f}` | `[{c['cycle_sens_ci95'][0]:.4f}, {c['cycle_sens_ci95'][1]:.4f}]` | "
            f"`{c['chirality_sensitivity']:.4f}` | `{c['horseshoe_sensitivity']:.4f}` | "
            f"{dr_txt} | {err_txt} |"
        )

    lines.extend(
        [
            "",
            "## 4. Resumen de Robustez por Diseño y Régimen (`Q2 = A`, Ciclo Ref. `P1,P2,P3,P6` + `H1c` separado)",
            "",
            "| Diseño | Régimen | Sens. Media Ciclo Ref. | Sens. Mín. Ciclo Ref. | Sens. `H1c` (`P8`) | Clasificación `Q2` |",
            "| :--- | :--- | ---: | ---: | ---: | :--- |",
        ]
    )
    for d_id, reg_map in summ["sensitivity_by_design_regime"].items():
        for reg_name, stats in reg_map.items():
            h1c_txt = (
                f"`{stats['h1c_horseshoe_sensitivity']:.4f}`"
                if stats.get("h1c_horseshoe_sensitivity") is not None
                else "`N/A`"
            )
            lines.append(
                f"| `{d_id}` | `{reg_name}` | `{stats['mean_sensitivity_ref']:.4f}` | "
                f"`{stats['min_sensitivity_ref']:.4f}` | {h1c_txt} | `{stats['q2_classification']}` |"
            )

    lines.extend(
        [
            "",
            "## 5. Sincronización de Panel Kuramoto `R(t)` (`N7` Conductor Común vs `P7` Acoplado)",
            "",
            "| Diseño | Régimen | `FPR` Nulo Independiente | Confusor Conductor Común | Conductor Común (Sin Shocks) | Sensibilidad `P7` (`K=1.25`) |",
            "| :--- | :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for pc in payload["panel_cells"]:
        lines.append(
            f"| `{pc['design_id']}` | `{pc['noise_regime']}` | `{pc['independent_null_fpr']:.4f}` | "
            f"`{pc['common_driver_confounder_rate']:.4f}` | `{pc['common_driver_shock_masked_rate']:.4f}` | "
            f"`{pc['kuramoto_coupled_sensitivity']:.4f}` |"
        )

    if payload.get("frontier_cells"):
        lines.extend(
            [
                "",
                "## 6. Frontera de Detectabilidad (`R_ciclos × zeta` bajo `GSJS`)",
                "",
                "| Diseño | `N_obs` | `R_ciclos` | `zeta` | Potencia `CICLO_DETECTADO` | Recuperación `WSINDy` Complejo |",
                "| :--- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for fc in payload["frontier_cells"]:
            lines.append(
                f"| `{fc['design_id']}` | {fc['n_obs']} | `{fc['r_cycles']:.2f}` | `{fc['zeta']:.2f}` | "
                f"`{fc['cycle_power_gsjs']:.4f}` | `{fc['wsindy_recovery_gsjs']:.4f}` |"
            )

    return "\n".join(lines) + "\n"


def execute_gate2a(
    *,
    mode: str = "full",
    target: str = "v1.2",
    project_root: Path | None = None,
    cfg: Gate2Config | None = None,
    n_workers: int | None = None,
    write_outputs: bool = True,
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    conf = cfg or Gate2Config()
    is_v12 = str(target) == "v1.2"

    if is_v12:
        profiles = extract_gate2_v12_oracle_profiles(project_root=root)
        designs = compact_real_profiles_to_twelve_archetypes_v12(profiles, seed=conf.master_seed)
    else:
        profiles = extract_s1_dev_oracle_profiles(project_root=root)
        designs = compact_real_profiles_to_six_archetypes(profiles, seed=conf.master_seed)

    s_fn = functools.partial(analyze_oracle_sample, cfg=conf)
    p_fn = functools.partial(analyze_oracle_panel, cfg=conf)

    if mode == "benchmark":
        if not is_v12:
            return benchmark_single_cell(designs[0], s_fn, n_replicates=100, seed=conf.master_seed)
        new_designs = [d for d in designs if d.design_id.startswith(("G7_", "G8_", "G9_", "G10_", "G11_", "G12_"))]
        bench_cells: List[Dict[str, Any]] = []
        total_sec = 0.0
        max_ram_mb = 0.0
        for d_new in new_designs:
            b_n2 = benchmark_single_cell(d_new, s_fn, oracle_id="N2_AR1_SMOOTH", n_replicates=100, seed=conf.master_seed)
            bench_cells.append(b_n2)
            total_sec += float(b_n2["elapsed_sec"])
            max_ram_mb = max(max_ram_mb, float(b_n2["peak_ram_mb"]))
            if d_new.pair_mode == "conjugate_2d":
                b_n10 = benchmark_single_cell(
                    d_new, s_fn, oracle_id="N10_ZOH_ALTERNATION_INDEPENDENT", n_replicates=100, seed=conf.master_seed + 10
                )
                bench_cells.append(b_n10)
                total_sec += float(b_n10["elapsed_sec"])
                max_ram_mb = max(max_ram_mb, float(b_n10["peak_ram_mb"]))
            else:
                b_n9 = benchmark_single_cell(
                    d_new, s_fn, oracle_id="N9_STEP_IRT", n_replicates=100, seed=conf.master_seed + 9
                )
                bench_cells.append(b_n9)
                total_sec += float(b_n9["elapsed_sec"])
                max_ram_mb = max(max_ram_mb, float(b_n9["peak_ram_mb"]))
        bench_payload = {
            "target": "v1.2",
            "n_archetypes_benchmarked": len(new_designs),
            "n_cells_benchmarked": len(bench_cells),
            "total_elapsed_sec": round(total_sec, 4),
            "max_peak_ram_mb": round(max_ram_mb, 3),
            "cells": bench_cells,
        }
        if write_outputs:
            out_dir_b = root / "reports" / "gate2" / "v1_2"
            out_dir_b.mkdir(parents=True, exist_ok=True)
            sha_b = write_json_lf(out_dir_b / "oracle_benchmark_v12.json", bench_payload)
            bench_payload["_output_sha256"] = sha_b
        return bench_payload

    eff_workers = (
        int(n_workers)
        if n_workers is not None
        else max(1, min(14, (os.cpu_count() or 4) - 2))
    )
    n_rep = 100 if mode == "quick" else 1000
    inc_front = mode == "full"
    battery_res = run_oracle_battery(
        designs,
        s_fn,
        p_fn,
        n_replicates=n_rep,
        regimes=("GSJS", "MEAN_SE2"),
        master_seed=conf.master_seed,
        include_irt_stress=True,
        include_frontier=inc_front,
        n_workers=eff_workers,
    )
    battery_res["target_version"] = "v1.2" if is_v12 else "v1.0"
    battery_res["config"] = conf.to_canonical_dict()

    if write_outputs:
        if is_v12:
            out_dir = root / "reports" / "gate2" / "v1_2"
            out_dir.mkdir(parents=True, exist_ok=True)
            if mode == "quick":
                json_path = out_dir / "oracle_battery_v12_quick.json"
                sha_json = write_json_lf(json_path, battery_res)
                battery_res["_output_sha256"] = sha_json
            else:
                json_path = out_dir / "oracle_battery_v12.json"
                md_path = out_dir / "gate2_v12_oracle_report.md"
                sha_json = write_json_lf(json_path, battery_res)
                md_txt = render_oracle_markdown_report(battery_res)
                sha_md = write_text_lf(md_path, md_txt)
                battery_res["_output_sha256"] = sha_json
                battery_res["_report_md_sha256"] = sha_md
        else:
            out_dir = root / "reports" / "gate2"
            if mode == "quick":
                json_path = out_dir / "oracle_battery_quick.json"
                sha_json = write_json_lf(json_path, battery_res)
                battery_res["_output_sha256"] = sha_json
            else:
                json_path = out_dir / "oracle_battery.json"
                md_path = out_dir / "gate2_oracle_report.md"
                sha_json = write_json_lf(json_path, battery_res)
                md_txt = render_oracle_markdown_report(battery_res)
                sha_md = write_text_lf(md_path, md_txt)
                battery_res["_output_sha256"] = sha_json
                battery_res["_report_md_sha256"] = sha_md

    return battery_res


def main() -> None:
    parser = argparse.ArgumentParser(description="Gate 2A: Batería de oráculos sintéticos Anti-Slutsky-Yule.")
    grp = parser.add_mutually_exclusive_group()
    grp.add_argument("--benchmark", action="store_true", help="Ejecuta benchmark 1 celda x 100 réplicas por arquetipo.")
    grp.add_argument("--quick", action="store_true", help="Ejecuta batería rápida (100 réplicas/celda).")
    grp.add_argument("--full", action="store_true", help="Ejecuta batería canónica (1,000 réplicas/celda).")
    parser.add_argument("--target", choices=("v1", "v1.2"), default="v1.2", help="Conjunto de arquetipos destino.")
    args = parser.parse_args()

    mode = "benchmark" if args.benchmark else ("quick" if args.quick else "full")
    res = execute_gate2a(mode=mode, target=args.target)
    if mode == "benchmark":
        if "cells" in res:
            print(
                f"[BENCHMARK v1.2 1x100] cells={res['n_cells_benchmarked']} total_elapsed={res['total_elapsed_sec']}s "
                f"max_peak_ram={res['max_peak_ram_mb']} MB"
            )
            for c in res["cells"]:
                print(
                    f"  - {c['cell']}: {c['elapsed_sec']}s ({c['ms_per_replicate']} ms/rep) "
                    f"cyc_fpr={c['fpr_hat']} chir_fpr={c['chirality_fpr_hat']}"
                )
        else:
            print(
                f"[BENCHMARK 1x100] cell={res['cell']} elapsed={res['elapsed_sec']}s "
                f"({res['ms_per_replicate']} ms/rep) peak_ram={res['peak_ram_mb']} MB fpr={res['fpr_hat']}"
            )
    else:
        s = res["summary"]
        print(
            f"[GATE 2A {args.target} {mode.upper()}] all_nulls_pass={s['all_nulls_fpr_le_005']} "
            f"max_cycle_fpr={s['max_cycle_fpr']} max_chir_fpr={s['max_chirality_fpr']} "
            f"max_horse_fpr={s['max_horseshoe_fpr']} max_drift_fpr={s['max_drift_fpr']} "
            f"max_panel_fpr={s['max_panel_independent_fpr']} sha256={res.get('_output_sha256', 'none')}"
        )
        if s["failing_null_cells"]:
            print("FAILING NULL CELLS:", s["failing_null_cells"])


if __name__ == "__main__":
    main()
