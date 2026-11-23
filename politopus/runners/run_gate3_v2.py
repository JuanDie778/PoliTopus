"""Orquestador CLI de `Gate 3 v2.0` (`Stage 2: Global Confirmatory Contrast`, `v2.0.2`).

Cero `pandas`, cero `pyarrow`, cero `etl` (verificado por `G3-V2-RT18`).

Modos soportados:
  - `--dry-run`: ejecuta preflight en seco (`0` archivos `.npz`/`.parquet` abiertos) + los `18/18` vectores
    `G3-V2-RT1..G3-V2-RT18` sobre datos 100 % sintéticos (`0` accesos a los 47 países `S2_OOS`).
  - `--seal-prereg-v2`: sella `docs/PREREGISTRO_v2.0_GLOBAL.json` + `.sha256` exigiendo por defecto
    `wave == 'v2.0b_marpor'` (salvo `--allow-wave-override --override-reason '...'`).
  - `--execute-stage2-global`: disparo maestro confirmatorio de `Stage 2 Global` (`3A` + `3B-scan`),
    **físicamente bloqueado (`PreregSealError`) si no existe sello válido `SHA-256` en `docs/PREREGISTRO_v2.0_GLOBAL.json`**.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.gate3_v2.chamber_3a_v2 import run_chamber_3a_v2
from politopus.gate3_v2.chamber_3b_v2 import run_chamber_3b_v2_scan
from politopus.gate3_v2.preflight_v2 import run_gate3_v2_preflight, serialize_preflight_v2_summary
from politopus.gate3_v2.redteam_v2 import run_gate3_v2_redteam
from politopus.gate3_v2.report_builder_v2 import compile_stage2_global_report
from politopus.gate3_v2.seal_prereg_v2 import seal_preregistro_v20


def _configure_single_thread_blas_env() -> None:
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ.setdefault(var, "1")


def build_arg_parser_v2() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m politopus.runners.run_gate3_v2",
        description="Motor confirmatorio tripartito Gate 3 v2.0 (Stage 2 Global 47 Countries).",
    )
    p.add_argument(
        "--project-root",
        type=Path,
        default=DEFAULT_PROJECT_ROOT,
        help="Raíz del repositorio.",
    )
    p.add_argument(
        "--prereg",
        type=Path,
        default=None,
        help="Ruta opcional a PREREGISTRO_v2.0_GLOBAL.json.",
    )
    p.add_argument(
        "--output-root",
        type=Path,
        default=None,
        help="Directorio de salida para Stage 2 (por defecto reports/gate3_stage2_global).",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Ejecuta preflight + 18/18 vectores Red Team en seco con 0 accesos a S2_OOS.",
    )
    p.add_argument(
        "--redteam-only",
        action="store_true",
        help="Ejecuta únicamente los 18 vectores adversariales G3-V2-RT1..RT18.",
    )
    p.add_argument(
        "--seal-prereg-v2",
        action="store_true",
        help="Emite y sella docs/PREREGISTRO_v2.0_GLOBAL.json + .sha256 (exige wave=='v2.0b_marpor' por defecto).",
    )
    p.add_argument(
        "--allow-wave-override",
        action="store_true",
        help="Autorización humana explícita para sellar sobre una ola distinta de v2.0b_marpor.",
    )
    p.add_argument(
        "--override-reason",
        type=str,
        default="",
        help="Justificación obligatoria (>=12 caracteres) cuando se activa --allow-wave-override.",
    )
    p.add_argument(
        "--execute-stage2-global",
        action="store_true",
        help="Ejecuta el disparo único confirmatorio Stage 2 Global (bloqueado sin sello SHA-256 válido).",
    )
    p.add_argument(
        "--chamber",
        choices=("preflight", "redteam", "3A", "3B-scan", "compile-report"),
        default=None,
        help="Ejecución granular de una cámara individual.",
    )
    p.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Número de workers deterministas para Cámara 3A (por defecto 4).",
    )
    return p


def execute_cli_v2(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    _configure_single_thread_blas_env()
    args = build_arg_parser_v2().parse_args(argv)
    root = args.project_root.resolve()
    out_root = (args.output_root or (root / "reports" / "gate3_stage2_global")).resolve()

    if args.seal_prereg_v2:
        return seal_preregistro_v20(
            root,
            prereg_out_path=args.prereg,
            allow_wave_override=bool(args.allow_wave_override),
            override_reason=str(args.override_reason),
        )

    if args.redteam_only or args.chamber == "redteam":
        return run_gate3_v2_redteam(root)

    if args.dry_run:
        ctx = run_gate3_v2_preflight(
            root,
            prereg_path=args.prereg,
            require_sealed_prereg=False,
        )
        rt = run_gate3_v2_redteam(root)
        return {
            "mode": "DRY_RUN_CERTIFIED",
            "preflight": serialize_preflight_v2_summary(ctx),
            "redteam": rt,
            "s2_oos_files_opened_count": 0,
            "stage2_opened": False,
        }

    if args.chamber == "preflight":
        ctx = run_gate3_v2_preflight(
            root,
            prereg_path=args.prereg,
            require_sealed_prereg=True,
        )
        return serialize_preflight_v2_summary(ctx)

    if args.execute_stage2_global:
        # Exige obligatoriamente PREREGISTRO_v2.0_GLOBAL.json + .sha256 válidos (G3-V2-RT1 / RT2)
        ctx = run_gate3_v2_preflight(
            root,
            prereg_path=args.prereg,
            require_sealed_prereg=True,
        )
        rt = run_gate3_v2_redteam(root)
        res_3a = run_chamber_3a_v2(
            ctx,
            stage_root=out_root,
            workers=int(args.workers),
            redteam_report=rt,
        )
        res_3b = run_chamber_3b_v2_scan(ctx, stage_root=out_root)
        return {
            "mode": "STAGE2_GLOBAL_MASTER_RUN_SEALED",
            "chamber_3a": res_3a,
            "chamber_3b": res_3b,
        }

    if args.chamber == "3A":
        ctx = run_gate3_v2_preflight(root, prereg_path=args.prereg, require_sealed_prereg=True)
        rt = run_gate3_v2_redteam(root)
        return run_chamber_3a_v2(ctx, stage_root=out_root, workers=int(args.workers), redteam_report=rt)

    if args.chamber == "3B-scan":
        ctx = run_gate3_v2_preflight(root, prereg_path=args.prereg, require_sealed_prereg=True)
        return run_chamber_3b_v2_scan(ctx, stage_root=out_root)

    if args.chamber == "compile-report":
        _ = run_gate3_v2_preflight(root, prereg_path=args.prereg, require_sealed_prereg=True)
        return compile_stage2_global_report(out_root)

    # Si no se pasa ninguna bandera explícita, ejecuta dry-run seguro sin tocar S2_OOS
    ctx = run_gate3_v2_preflight(root, prereg_path=args.prereg, require_sealed_prereg=False)
    rt = run_gate3_v2_redteam(root)
    return {
        "mode": "DEFAULT_SAFE_DRY_RUN",
        "preflight": serialize_preflight_v2_summary(ctx),
        "redteam": rt,
        "s2_oos_files_opened_count": 0,
        "stage2_opened": False,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    summary = execute_cli_v2(argv)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
