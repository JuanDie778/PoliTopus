"""Orquestador CLI confirmatorio de Física B `v3.0` (`Stage 3 Global: 44 Países Vírgenes`).

Aislamiento AST (`RT-V3-12`):
  - Cero `pandas`, cero `pyarrow`, cero `etl`, cero `np.load`, cero `hash()`.

Modos soportados:
  - `--dry-run`: preflight Nivel 1 + calibración `1,000`-MC + `14/14` vectores Red Team `RT-V3-01..RT-V3-14`
    (`0` archivos vírgenes abiertos, nunca sella).
  - `--redteam-only`: ejecuta únicamente los `14` vectores adversariales `RT-V3-01..RT-V3-14`.
  - `--seal-prereg-v3 --confirm-human-seal`: sella `docs/PREREGISTRO_v3.0_PHYSICS_B.json` + `.sha256`
    (`0` archivos sustantivos abiertos; bloqueado sin `--confirm-human-seal`).
  - `--execute-v3-global`: ejecuta el disparo único confirmatorio (`3A` + compilación de
    `INFORME_STAGE3_PHYSICS_B.md` + `.sha256`), físicamente bloqueado sin sello `SHA-256` válido.
"""

from __future__ import annotations

import os

for _blas_var in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ.setdefault(_blas_var, "1")

import argparse
from pathlib import Path
import sys
from typing import Any, Dict, Optional, Sequence

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from scripts.physics_b_v3 import (
    DEFAULT_OUTPUT_V3_RELPATH,
    DEFAULT_PROJECT_ROOT_V3,
    SCHEMA_VERSION_V3,
)
from scripts.physics_b_v3.chamber_3a_v3 import run_chamber_3a_v3
from scripts.physics_b_v3.exceptions_v3 import ZeroRetuningV3ViolationError
from scripts.physics_b_v3.redteam_v3 import run_physics_b_v3_redteam
from scripts.physics_b_v3.report_builder_v3 import compile_stage3_physics_b_report_v3
from scripts.physics_b_v3.seal_prereg_v3 import (
    run_preflight_v3_dry_checks,
    seal_preregistro_v30,
    verify_preregistro_v30_seal,
)
from scripts.physics_b_v3_panel import dumps_strict_json_v3


def build_arg_parser_v3() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python scripts/run_physics_b_v3.py",
        description="Runner confirmatorio Física B v3.0 (44 Países Vírgenes).",
    )
    p.add_argument(
        "--project-root",
        type=Path,
        default=DEFAULT_PROJECT_ROOT_V3,
        help="Raíz del repositorio.",
    )
    p.add_argument(
        "--prereg",
        type=Path,
        default=None,
        help="Ruta opcional a PREREGISTRO_v3.0_PHYSICS_B.json.",
    )
    p.add_argument(
        "--output-root",
        type=Path,
        default=None,
        help="Directorio de salida (por defecto reports/physics_b_v3_global).",
    )
    mode_grp = p.add_mutually_exclusive_group()
    mode_grp.add_argument(
        "--dry-run",
        action="store_true",
        help="Preflight Nivel 1 + 14/14 vectores Red Team en seco (0 archivos vírgenes abiertos).",
    )
    mode_grp.add_argument(
        "--redteam-only",
        action="store_true",
        help="Ejecuta únicamente los 14 vectores adversariales RT-V3-01..RT-V3-14.",
    )
    mode_grp.add_argument(
        "--seal-prereg-v3",
        action="store_true",
        help="Sella docs/PREREGISTRO_v3.0_PHYSICS_B.json + .sha256 (exige --confirm-human-seal).",
    )
    mode_grp.add_argument(
        "--execute-v3-global",
        action="store_true",
        help="Disparo único confirmatorio sobre los 44 países vírgenes (bloqueado sin sello SHA-256).",
    )
    p.add_argument(
        "--confirm-human-seal",
        action="store_true",
        help="Confirmación humana explícita obligatoria para --seal-prereg-v3.",
    )
    p.add_argument(
        "--n-boot",
        type=int,
        default=999,
        help="Réplicas Wild Cluster Bootstrap en Cámara 3A (fijado en 999 en ejecución confirmatoria).",
    )
    p.add_argument(
        "--n-markov-sim",
        type=int,
        default=999,
        help="Simulaciones Markov exactas para H_B2 en Cámara 3A (fijado en 999 en ejecución confirmatoria).",
    )
    p.add_argument(
        "--n-boot-ci",
        type=int,
        default=199,
        help="Réplicas bootstrap por clúster país para IC 95% de k_Weibull (fijado en 199 en ejecución confirmatoria).",
    )
    return p


def execute_cli_v3(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    args = build_arg_parser_v3().parse_args(argv)
    root = args.project_root.resolve()
    out_root = (args.output_root or (root / DEFAULT_OUTPUT_V3_RELPATH)).resolve()

    if args.seal_prereg_v3:
        return seal_preregistro_v30(
            root,
            prereg_out_path=args.prereg,
            confirm_human_seal=bool(args.confirm_human_seal),
        )

    if args.redteam_only:
        return run_physics_b_v3_redteam(root)

    if args.execute_v3_global:
        # Fail-fast: verificar sello + cero retuning ANTES de ejecutar Red Team o abrir la bóveda
        seal_check = verify_preregistro_v30_seal(root, prereg_path=args.prereg)
        fp_cfg = seal_check["prereg"]["frozen_parameters"]
        req_b = int(fp_cfg["b_confirmatory_default"])
        req_ci = int(fp_cfg["b_ci_confirmatory_default"])
        if int(args.n_boot) != req_b or int(args.n_markov_sim) != req_b or int(args.n_boot_ci) != req_ci:
            raise ZeroRetuningV3ViolationError(
                "Bloqueo RT-V3-02 (CLI zero-retuning): --execute-v3-global exige exactamente "
                f"--n-boot {req_b} --n-markov-sim {req_b} --n-boot-ci {req_ci}."
            )
        rt = run_physics_b_v3_redteam(root)
        if not bool(rt.get("all_passed", False)):
            raise RuntimeError("Aborto confirmatorio: la batería Red Team RT-V3-01..RT-V3-14 no pasó 14/14.")
        res_3a = run_chamber_3a_v3(
            root,
            prereg_path=args.prereg,
            output_root=out_root,
            n_boot=int(args.n_boot),
            n_markov_sim=int(args.n_markov_sim),
            n_boot_ci=int(args.n_boot_ci),
            redteam_passed_vectors=int(rt["passed_vectors"]),
        )
        rep = compile_stage3_physics_b_report_v3(out_root)
        return {
            "mode": "STAGE3_PHYSICS_B_V3_MASTER_RUN_SEALED",
            "schema_version": SCHEMA_VERSION_V3,
            "redteam_passed_vectors": int(rt["passed_vectors"]),
            "chamber_3a": res_3a,
            "report": rep,
        }

    # --dry-run (o sin banderas: dry-run seguro sin abrir datos vírgenes ni sellar)
    preflight = run_preflight_v3_dry_checks(root)
    rt = run_physics_b_v3_redteam(root)
    return {
        "mode": "DRY_RUN_CERTIFIED" if args.dry_run else "DEFAULT_SAFE_DRY_RUN",
        "schema_version": SCHEMA_VERSION_V3,
        "preflight": preflight,
        "redteam": rt,
        "non_sandbox_files_opened_count": 0,
        "s2_oos_files_opened_count": 0,
        "stage3_v3_opened": False,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    summary = execute_cli_v3(argv)
    print(dumps_strict_json_v3(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
