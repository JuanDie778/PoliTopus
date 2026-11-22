"""CLI Maestro de `Gate 3` (`politopus/runners/run_gate3.py`, `v1.3.2`).

Soporta tanto los modos de certificación en seco (`--preflight-only`, `--redteam-only`, `0` apertura
de datos en cuarentena) como la ejecución confirmatoria controlada (`--execute-master-run` / `--chamber`).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Dict, Optional

from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.gate3.chamber_3a_confirmatory import execute_chamber_3a
from politopus.gate3.chamber_3b_discovery import execute_chamber_3b_scan
from politopus.gate3.preflight import run_gate3_preflight, serialize_preflight_summary
from politopus.gate3.redteam_gate3 import run_gate3_redteam
from politopus.gate3.report_builder import compile_stage_report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="PoliTopus Gate 3 (v1.3.2) — Dos Etapas (USA Pilot -> Global 47) y Tres Cámaras (3A -> 3B -> 3C)."
    )
    parser.add_argument(
        "--scope",
        required=True,
        choices=("usa-only", "global"),
        help="Alcance físico de la bóveda ('usa-only' activa ScopeLockViolationError sobre los 47 países no-USA).",
    )
    parser.add_argument(
        "--prereg",
        "--prereg-path",
        dest="prereg_path",
        type=str,
        default=None,
        help="Ruta al prerregistro sellado (por defecto docs/PREREGISTRO_v1.2_USA.json en --scope usa-only).",
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument(
        "--preflight-only",
        action="store_true",
        help="Ejecuta únicamente preflight criptográfico en seco (0 apertura de .npz/.parquet).",
    )
    mode_grp.add_argument(
        "--redteam-only",
        action="store_true",
        help="Ejecuta los 13 vectores adversarios G3-RT1..G3-RT13 en tmp_path sintético (0 datos reales).",
    )
    mode_grp.add_argument(
        "--execute-master-run",
        action="store_true",
        help="Dispara la corrida maestra confirmatoria (3A + 3B-scan) sobre la bóveda autorizada.",
    )
    mode_grp.add_argument(
        "--chamber",
        choices=("preflight", "redteam", "3A", "3B-scan", "all-math", "compile-report", "verify-idempotency"),
        default=None,
        help="Selector explícito de cámara u operación.",
    )
    parser.add_argument("--workers", type=int, default=4, help="Número de hilos deterministas (defecto: 4).")
    parser.add_argument("--max-ram-gb", type=float, default=16.0, help="Presupuesto máximo de RAM en GB (defecto: 16.0).")
    parser.add_argument("--output-dir", type=str, default=None, help="Directorio de salida opcional (para tests).")
    return parser


def run_cli(argv: Optional[list[str]] = None, *, project_root: Optional[Path] = None) -> Dict[str, Any]:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    p_arg = Path(args.prereg_path) if args.prereg_path else None
    out_dir = Path(args.output_dir).resolve() if args.output_dir else None

    action = args.chamber
    if args.preflight_only:
        action = "preflight"
    elif args.redteam_only:
        action = "redteam"
    elif args.execute_master_run:
        action = "all-math"
    elif action is None:
        action = "preflight"

    # Siempre verificar preflight primero (0 acceso a .npz/.parquet)
    ctx = run_gate3_preflight(root, scope=args.scope, prereg_path=p_arg)
    pf_summary = serialize_preflight_summary(ctx)

    if action == "preflight":
        print(
            f"[GATE 3 PREFLIGHT PASS] scope={ctx.scope} stage={ctx.stage_id} "
            f"prereg_sha256={ctx.prereg_sha256} frozen_modules={ctx.frozen_modules_verified}/16 "
            f"npz_opened=0"
        )
        return pf_summary

    if action == "redteam":
        rt = run_gate3_redteam(project_root=root)
        print(
            f"[GATE 3 REDTEAM {rt['verdict']}] {rt['blocked_count']}/{rt['total_vectors']} PASS "
            f"(G3-RT1..G3-RT13) real_quarantined_files_accessed={rt['real_quarantined_files_accessed']}"
        )
        if rt["verdict"] != "PASS_ZERO_VIOLATIONS":
            sys.exit(1)
        return {"preflight": pf_summary, "redteam": rt}

    stage_cfg = ctx.contracts.get_stage_contract(ctx.scope)
    eff_stage_dir = out_dir or (root / str(stage_cfg["output_root"])).resolve()

    if action == "3A":
        res_3a = execute_chamber_3a(ctx, output_dir=eff_stage_dir, workers=args.workers)
        print(f"[GATE 3 CHAMBER 3A SEALED] receipt_sha256={res_3a['receipt_sha256']}")
        return res_3a

    if action == "3B-scan":
        res_3b = execute_chamber_3b_scan(ctx, output_dir=eff_stage_dir)
        print(f"[GATE 3 CHAMBER 3B SCAN SEALED] scan_sha256={res_3b['scan_sha256']}")
        return res_3b

    if action == "all-math":
        res_3a = execute_chamber_3a(ctx, output_dir=eff_stage_dir, workers=args.workers)
        res_3b = execute_chamber_3b_scan(ctx, output_dir=eff_stage_dir)
        print(
            f"[GATE 3 MASTER MATH COMPLETE] 3A_sha256={res_3a['receipt_sha256']} "
            f"3B_sha256={res_3b['scan_sha256']}"
        )
        return {"chamber_3a": res_3a, "chamber_3b": res_3b}

    if action == "compile-report":
        rep = compile_stage_report(eff_stage_dir, scope=ctx.scope)
        print(f"[GATE 3 REPORT COMPILED] {rep['report_path']} sha256={rep['report_sha256']}")
        return rep

    if action == "verify-idempotency":
        rec_file = eff_stage_dir / "chamber_3a" / "3a_execution_receipt.json"
        if not rec_file.is_file():
            raise RuntimeError("No existe corrida 3A previa para verificar idempotencia.")
        orig_rec = json.loads(rec_file.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="politopus_g3_idemp_") as tmp_v:
            tmp_stage = Path(tmp_v) / "stage_check"
            re_3a = execute_chamber_3a(
                ctx, output_dir=tmp_stage, workers=args.workers, allow_ephemeral_verify=True
            )
            if re_3a["receipt"]["artifact_sha256"] != orig_rec["artifact_sha256"]:
                raise RuntimeError("Fallo de idempotencia bit a bit en artefactos 3A.")
            shutil.rmtree(tmp_stage, ignore_errors=True)
        print("[GATE 3 IDEMPOTENCY PASS] 100% bitwise identical 3A artifacts.")
        return {"status": "PASS_IDEMPOTENT"}

    raise ValueError(f"Acción desconocida: {action}")


def main() -> None:
    run_cli()


if __name__ == "__main__":
    main()
