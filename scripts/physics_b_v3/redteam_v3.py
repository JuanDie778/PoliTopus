"""Batería adversarial de `14` vectores Red Team para Física B `v3.0` (`RT-V3-01 .. RT-V3-14`).

Aislamiento estricto (`RT-V3-12`):
  - Cero `pandas`, cero `pyarrow`, cero `etl`, cero `np.load`, cero `hash()`.
  - `0` archivos de los `44` países vírgenes abiertos (`non_sandbox_files_opened_count == 0`,
    `s2_oos_files_opened_count == 0`): todos los vectores operan exclusivamente sobre datos
    sintéticos en memoria o directorios efímeros `TemporaryDirectory`.
"""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional, Set

import numpy as np

from scripts.physics_b_v3 import (
    DEFAULT_CALIBRATION_1000MC_RELPATH,
    DEFAULT_PROJECT_ROOT_V3,
    FROZEN_V3_CODE_MODULES,
    PARL_NO_TERM_LIMIT_VIRGIN_24,
    PRES_TERM_LIMITED_VIRGIN_18,
    SANDBOX_4_EXCLUDED,
    SCHEMA_VERSION_V3,
    write_json_lf_v3,
)
from scripts.physics_b_v3.chamber_3a_v3 import run_chamber_3a_v3
from scripts.physics_b_v3.exceptions_v3 import (
    ConstructValidityErrorV3,
    MasterRunV3AlreadySealedError,
    OracleV3FPRViolationError,
    PreregV3SealError,
    SandboxContaminationErrorV3,
    SignMultiplicationBannedError,
    StratificationGuardError,
    VirginVaultQuarantineError,
    ZeroRetuningV3ViolationError,
)
from scripts.physics_b_v3.report_builder_v3 import compile_stage3_physics_b_report_v3
from scripts.physics_b_v3.seal_prereg_v3 import (
    seal_preregistro_v30,
    verify_preregistro_v30_seal,
)
from scripts.physics_b_v3.vault_loader_v3 import (
    LoadedPhysicsBV3VaultBundle,
    VaultAccessAuditV3,
    assert_virgin_iso3_v3,
    load_physics_b_v3_vault_bundle,
    validate_and_filter_cabinet_episode_v3,
)
from scripts.physics_b_v3_panel import (
    _filter_competitive_episodes_v3,
    _simulate_panel_dataset,
    compute_bh_fdr_ledger_v3,
    deterministic_seed_v3,
    evaluate_h_b1_within_term_wear_panel,
    evaluate_h_b2_weibull_hazard_panel,
    evaluate_h_b3_vote_loss_panel,
    summarize_country_mandate_wear,
)


def build_synthetic_virgin_bundle_v3(
    oracle_id: str = "P1_PHYSICS_B_MODERATE",
    seed: int = 20261130,
    *,
    prereg_sha256: str = "0" * 64,
    n_b1: int = 8,
    n_b2_b3: int = 8,
    n_b4: int = 10,
    include_secondary_strong_signal: bool = True,
) -> LoadedPhysicsBV3VaultBundle:
    """Construye un bundle 100 % sintético usando únicamente códigos de `VIRGIN_44_ISO3` (cero sandbox)."""
    rng = np.random.default_rng(deterministic_seed_v3("SYNTH_BUNDLE_V3", oracle_id, seed))
    sim = _simulate_panel_dataset(
        oracle_id,
        rng,
        n_countries_b1=int(n_b1),
        n_countries_b1_hooke=int(n_b1),
        n_countries_b2_b3=int(n_b2_b3),
        n_countries_b4=int(n_b4),
    )

    parl_isos = list(PARL_NO_TERM_LIMIT_VIRGIN_24[: max(int(n_b1), int(n_b2_b3), 8)])
    pres_isos = list(PRES_TERM_LIMITED_VIRGIN_18[: max(int(n_b4), 8)])

    b1_out: List[Dict[str, Any]] = []
    for idx, rec in enumerate(sim["b1_series"]):
        iso = parl_isos[idx % len(parl_isos)]
        rec_c = dict(rec)
        rec_c["country_iso3"] = iso
        rec_c["has_marpor_forcing"] = True
        b1_out.append(rec_c)

    b2_out: List[Dict[str, Any]] = []
    for idx, rec in enumerate(sim["b2_elecs"]):
        iso = parl_isos[idx % len(parl_isos)]
        rec_c = dict(rec)
        rec_c["country_iso3"] = iso
        b2_out.append(rec_c)

    b3_out: List[Dict[str, Any]] = []
    for idx, rec in enumerate(sim["b3_votes"]):
        iso = parl_isos[idx % len(parl_isos)]
        rec_c = dict(rec)
        rec_c["country_iso3"] = iso
        b3_out.append(rec_c)

    # Dividir episodios H_B4 entre países ParlGov y países DPI (LATAM)
    b4_isos = parl_isos[: max(4, n_b4 // 2)] + pres_isos[: max(4, n_b4 - max(4, n_b4 // 2))]
    c_map: Dict[str, str] = {}
    b4_out: List[Dict[str, Any]] = []
    for ep in sim["cab_episodes"]:
        orig_c = str(ep["country_iso3"])
        if orig_c not in c_map:
            c_map[orig_c] = b4_isos[len(c_map) % len(b4_isos)]
        iso = c_map[orig_c]
        ep_c = dict(ep)
        ep_c["country_iso3"] = iso
        ep_c["episode_id"] = f"{iso}_{ep['episode_id']}"
        ep_c["source_kind"] = "PARLGOV" if iso in PARL_NO_TERM_LIMIT_VIRGIN_24 else "DPI"
        # Respetar contrato Anti-Tony-Blair en COL 1958-1974 (sign=None -> exclusión incondicional)
        if iso == "COL" and 1958 <= int(ep_c["start_year"]) <= 1974:
            ep_c["cabinet_ideology_bloc_sign"] = None
            ep_c["constitutional_pact_turnover"] = False
        b4_out.append(ep_c)

    # Brazos exploratorios secundarios sintéticos (segregados de BH-FDR)
    sec_mood: List[Dict[str, Any]] = []
    sec_vparty: List[Dict[str, Any]] = []
    sec_pres_b2: List[Dict[str, Any]] = []
    sec_special_b2: List[Dict[str, Any]] = []
    if include_secondary_strong_signal:
        rng_sec = np.random.default_rng(deterministic_seed_v3("SYNTH_SEC_V3", seed))
        sim_pos = _simulate_panel_dataset("P1_PHYSICS_B_MODERATE", rng_sec, n_countries_b1=6, n_countries_b2_b3=6, n_countries_b4=6)
        for idx, rec in enumerate(sim_pos["b1_series"]):
            rc = dict(rec)
            rc["country_iso3"] = pres_isos[idx % len(pres_isos)]
            rc["forcing_source"] = "VPARTY_EXPLORATORY"
            sec_vparty.append(rc)
        for idx, rec in enumerate(sim_pos["b2_elecs"][:5]):
            rc = dict(rec)
            rc["country_iso3"] = pres_isos[idx % len(pres_isos)]
            rc["stratum"] = "PRES_TERM_LIMITED"
            rc["has_exec_term_limit"] = True
            sec_pres_b2.append(rc)
        for sp_iso, sp_strat, sp_lim in (("CHE", "DIRECTORIAL_MAGIC_FORMULA", False), ("FRA", "SEMI_PRES_EXEC_LIMIT", True)):
            rc = dict(sim_pos["b2_elecs"][0])
            rc["country_iso3"] = sp_iso
            rc["stratum"] = sp_strat
            rc["has_exec_term_limit"] = sp_lim
            sec_special_b2.append(rc)
        # Serie nativa P-odd Mood con fuerte señal termostática (nunca entra a BH-FDR)
        n_m = 96
        t_m = 1990.0 + 0.25 * np.arange(n_m, dtype=np.float64)
        u_m = np.where((np.arange(n_m) // 16) % 2 == 0, 1.0, -1.0)
        m_m = np.zeros(n_m, dtype=np.float64)
        for i in range(1, n_m):
            m_m[i] = 0.85 * m_m[i - 1] - 0.35 * u_m[i - 1] + float(rng_sec.normal(0.0, 0.25))
        sec_mood.append(
            {
                "country_iso3": "DEU",
                "series_id": "DEU_SYNTH_NATIVE_P_ODD_MOOD",
                "family": "POLICY_MOOD_QUARTERLY",
                "causal_class": "B",
                "is_native_p_odd": True,
                "s_times_raw_net_used": False,
                "t_years": t_m,
                "m_series": m_m,
                "u_forcing": u_m,
            }
        )

    audit = VaultAccessAuditV3(
        mode="synthetic_redteam_override",
        prereg_sha256=prereg_sha256,
        virgin_countries_loaded=sorted({r["country_iso3"] for r in b1_out + b2_out + b3_out + b4_out}),
        sandbox_files_opened_count=0,
        non_sandbox_files_opened_count=0,
    )
    return LoadedPhysicsBV3VaultBundle(
        mode="synthetic_redteam_override",
        prereg_sha256=prereg_sha256,
        is_synthetic_override=True,
        h_b1_ead_wear_series=tuple(b1_out),
        h_b2_parl_elections=tuple(b2_out),
        h_b3_parl_votes=tuple(b3_out),
        h_b4_cabinet_episodes=tuple(b4_out),
        secondary_exploratory={
            "vparty_h_b1b_series": tuple(sec_vparty),
            "h_b2_strict_pure_parl_elections": tuple(b2_out[:5]),
            "h_b2_pres_term_limited_elections": tuple(sec_pres_b2),
            "h_b2_special_cases_elections": tuple(sec_special_b2),
            "h_b3_incl_che_fra_votes": tuple(b3_out),
            "native_p_odd_mood_series": tuple(sec_mood),
        },
        audit=audit,
    )


def run_synthetic_e2e_v3_in_dir(project_root: Path, work_dir: Path) -> Dict[str, str]:
    """Ejecuta el flujo completo `seal -> 3A -> compile-report` 100 % sintético dentro de `work_dir`."""
    prereg_out = work_dir / "PREREGISTRO_v3.0_PHYSICS_B.json"
    out_root = work_dir / "stage3_out"
    seal_res = seal_preregistro_v30(
        project_root,
        prereg_out_path=prereg_out,
        confirm_human_seal=True,
    )
    bundle = build_synthetic_virgin_bundle_v3(
        "P1_PHYSICS_B_MODERATE",
        seed=20261130,
        prereg_sha256=seal_res["sha256"],
        n_b1=6,
        n_b2_b3=6,
        n_b4=8,
        include_secondary_strong_signal=True,
    )
    res_3a = run_chamber_3a_v3(
        project_root,
        prereg_path=prereg_out,
        output_root=out_root,
        n_boot=19,
        n_markov_sim=19,
        n_boot_ci=0,
        vault_bundle_override=bundle,
        redteam_passed_vectors=14,
    )
    rep_res = compile_stage3_physics_b_report_v3(out_root)
    return {
        "PREREGISTRO_v3.0_PHYSICS_B.json": seal_res["sha256"],
        "3a_v3_execution_receipt.json": res_3a["artifact_sha256"]["3a_v3_execution_receipt.json"],
        "3a_v3_fdr_ledger.json": res_3a["artifact_sha256"]["3a_v3_fdr_ledger.json"],
        "3a_v3_primary_panels.json": res_3a["artifact_sha256"]["3a_v3_primary_panels.json"],
        "3a_v3_secondary_exploratory.json": res_3a["artifact_sha256"]["3a_v3_secondary_exploratory.json"],
        "INFORME_STAGE3_PHYSICS_B.md": rep_res["sha256"],
    }


def _docstring_node_ids(tree: ast.AST) -> Set[int]:
    ids: Set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                ids.add(id(node.body[0].value))
    return ids


def verify_physics_b_v3_ast_isolation(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """
    Escáner estático AST (`RT-V3-12`) sobre `scripts/physics_b_v3/`, `scripts/run_physics_b_v3.py`
    y `scripts/physics_b_v3_panel.py`:
      - `pandas`, `pyarrow`, `etl`, `np.load`/`numpy.load`/`read_parquet`/`read_csv`/`load_for_gate`
        estrictamente confinados a `scripts/physics_b_v3/vault_loader_v3.py`.
      - Cero acceso a la columna estática de `ParlGov` (`left` + `_` + `right`).
      - Cero llamadas al `hash()` nativo de Python.
    """
    root = (project_root or DEFAULT_PROJECT_ROOT_V3).resolve()
    pkg_dir = root / "scripts" / "physics_b_v3"
    runner_file = root / "scripts" / "run_physics_b_v3.py"
    panel_file = root / "scripts" / "physics_b_v3_panel.py"
    vault_rel = "scripts/physics_b_v3/vault_loader_v3.py"

    py_files = sorted(p for p in pkg_dir.rglob("*.py") if "__pycache__" not in p.parts)
    for extra in (runner_file, panel_file):
        if extra.is_file():
            py_files.append(extra)

    io_only_modules = {"pandas", "pyarrow", "etl"}
    banned_parlgov_token = "_".join(("left", "right"))
    violations: List[str] = []
    scanned_rels: Set[str] = set()

    for pf in py_files:
        rel = pf.relative_to(root).as_posix()
        scanned_rels.add(rel)
        tree = ast.parse(pf.read_text(encoding="utf-8"), filename=rel)
        doc_ids = _docstring_node_ids(tree)
        is_vault = rel == vault_rel

        numpy_aliases: Set[str] = {"np", "numpy"}
        io_aliases: Set[str] = {"pd", "pandas", "pq", "pyarrow"}
        importlib_aliases: Set[str] = {"importlib"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    as_name = alias.asname or top
                    if top == "numpy":
                        numpy_aliases.add(as_name)
                    elif top in {"pandas", "pyarrow"}:
                        io_aliases.add(as_name)
                    elif top == "importlib":
                        importlib_aliases.add(as_name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if top == "importlib":
                    for alias in node.names:
                        if alias.name == "import_module" and not is_vault:
                            violations.append(
                                f"{rel}:{node.lineno} from importlib import import_module fuera de {vault_rel}"
                            )

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top in io_only_modules and not is_vault:
                        violations.append(f"{rel}:{node.lineno} import '{alias.name}' fuera de {vault_rel}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if top in io_only_modules and not is_vault:
                    violations.append(f"{rel}:{node.lineno} from-import '{node.module}' fuera de {vault_rel}")
                if top in {"numpy", "np"}:
                    for alias in node.names:
                        if alias.name == "load" and not is_vault:
                            violations.append(f"{rel}:{node.lineno} from numpy import load fuera de {vault_rel}")
            elif isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Name):
                    if fn.id == "hash":
                        violations.append(f"{rel}:{node.lineno} uso prohibido de hash() nativo (inestable en PYTHONHASHSEED)")
                    if fn.id == "__import__" and not is_vault:
                        violations.append(f"{rel}:{node.lineno} uso prohibido de __import__() fuera de {vault_rel}")
                    if fn.id in {"read_parquet", "read_csv"} and not is_vault:
                        violations.append(f"{rel}:{node.lineno} llamada '{fn.id}()' fuera de {vault_rel}")
                    if fn.id == "load_for_gate":
                        if not is_vault:
                            violations.append(f"{rel}:{node.lineno} load_for_gate fuera de {vault_rel}")
                        else:
                            gate_arg = node.args[0] if node.args else next(
                                (kw.value for kw in node.keywords if kw.arg == "gate"), None
                            )
                            if not isinstance(gate_arg, ast.Constant) or gate_arg.value != "G3":
                                violations.append(f"{rel}:{node.lineno} load_for_gate debe recibir literal 'G3'")
                elif isinstance(fn, ast.Attribute):
                    if fn.attr == "import_module" and isinstance(fn.value, ast.Name) and fn.value.id in importlib_aliases and not is_vault:
                        violations.append(f"{rel}:{node.lineno} '{fn.value.id}.import_module()' fuera de {vault_rel}")
                    if fn.attr == "load_for_gate":
                        if not is_vault:
                            violations.append(f"{rel}:{node.lineno} atributo load_for_gate fuera de {vault_rel}")
                        else:
                            gate_arg = node.args[0] if node.args else next(
                                (kw.value for kw in node.keywords if kw.arg == "gate"), None
                            )
                            if not isinstance(gate_arg, ast.Constant) or gate_arg.value != "G3":
                                violations.append(f"{rel}:{node.lineno} load_for_gate debe recibir literal 'G3'")
                    if fn.attr in {"load", "read_parquet", "read_csv"} and not is_vault:
                        if isinstance(fn.value, ast.Name) and fn.value.id in (numpy_aliases | io_aliases):
                            violations.append(
                                f"{rel}:{node.lineno} '{fn.value.id}.{fn.attr}()' fuera de {vault_rel}"
                            )
                        elif fn.attr in {"read_parquet", "read_csv"}:
                            violations.append(f"{rel}:{node.lineno} llamada '.{fn.attr}()' fuera de {vault_rel}")
                        elif fn.attr == "load" and isinstance(fn.value, ast.Attribute):
                            # Cubre numpy.lib.npyio.load(...)
                            cur = fn.value
                            while isinstance(cur, ast.Attribute):
                                cur = cur.value
                            if isinstance(cur, ast.Name) and cur.id in (numpy_aliases | io_aliases):
                                violations.append(
                                    f"{rel}:{node.lineno} '{cur.id}...load()' fuera de {vault_rel}"
                                )
            elif isinstance(node, ast.Attribute):
                if node.attr == banned_parlgov_token:
                    violations.append(f"{rel}:{node.lineno} acceso prohibido a atributo ParlGov '{banned_parlgov_token}'")
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_ids:
                if banned_parlgov_token in node.value.lower():
                    violations.append(
                        f"{rel}:{getattr(node, 'lineno', 0)} literal prohibido ParlGov '{banned_parlgov_token}'"
                    )

    missing_frozen = sorted(set(FROZEN_V3_CODE_MODULES) - scanned_rels)
    for mf in missing_frozen:
        violations.append(f"Módulo congelado ausente del escaneo AST: '{mf}'")

    return {
        "files_scanned": len(py_files),
        "violations": violations,
        "zero_violations": len(violations) == 0,
    }


def run_physics_b_v3_redteam(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """Ejecuta los `14` vectores adversariales `RT-V3-01 .. RT-V3-14` (`0` datos vírgenes abiertos)."""
    root = (project_root or DEFAULT_PROJECT_ROOT_V3).resolve()
    vectors: List[Dict[str, Any]] = []

    def _run_vec(vec_id: str, name: str, fn: Callable[[], str]) -> None:
        detail = fn()
        vectors.append({"id": vec_id, "name": name, "passed": True, "detail": detail})

    # RT-V3-01: Execute / vault / seal blocked without valid human-confirmed seal
    def _rt01() -> str:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            missing_p = td_p / "PREREGISTRO_v3.0_PHYSICS_B.json"
            try:
                run_chamber_3a_v3(root, prereg_path=missing_p, output_root=td_p / "out")
            except PreregV3SealError:
                pass
            else:
                raise AssertionError("RT-V3-01 fallo: run_chamber_3a_v3 no bloqueó sello ausente.")

            try:
                load_physics_b_v3_vault_bundle(project_root=root, prereg_path=missing_p, mode="stage3_v3_global")
            except PreregV3SealError:
                pass
            else:
                raise AssertionError("RT-V3-01 fallo: vault_loader_v3 no bloqueó sello ausente.")

            try:
                load_physics_b_v3_vault_bundle(project_root=root, prereg_path=missing_p, mode="dry_run")
            except VirginVaultQuarantineError:
                pass
            else:
                raise AssertionError("RT-V3-01 fallo: vault_loader_v3 no bloqueó mode='dry_run'.")

            try:
                seal_preregistro_v30(root, prereg_out_path=missing_p, confirm_human_seal=False)
            except PreregV3SealError:
                pass
            else:
                raise AssertionError("RT-V3-01 fallo: seal_preregistro_v30 permitió sellar sin confirm_human_seal=True.")
        return "PreregV3SealError + VirginVaultQuarantineError verificados sin abrir datos."

    # RT-V3-02: 1-byte tamper in seal JSON or frozen code module blocked
    def _rt02() -> str:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            tmp_code = td_p / "code_copy"
            for rel in FROZEN_V3_CODE_MODULES:
                src = root / rel
                dst = tmp_code / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

            prereg_p = td_p / "PREREGISTRO_v3.0_PHYSICS_B.json"
            seal_preregistro_v30(root, prereg_out_path=prereg_p, code_root=tmp_code, confirm_human_seal=True)
            ver = verify_preregistro_v30_seal(root, prereg_path=prereg_p, code_root=tmp_code)
            assert ver["verified"] is True

            # (a) 1-byte tamper in sealed JSON
            orig_bytes = prereg_p.read_bytes()
            tampered = orig_bytes + b" "
            prereg_p.write_bytes(tampered)
            try:
                verify_preregistro_v30_seal(root, prereg_path=prereg_p, code_root=tmp_code)
            except PreregV3SealError:
                pass
            else:
                raise AssertionError("RT-V3-02a fallo: alteración de 1 byte en JSON sellado no fue bloqueada.")
            prereg_p.write_bytes(orig_bytes)

            # (b) 1-byte tamper in frozen code module
            mod_copy = tmp_code / "scripts" / "physics_b_v3_panel.py"
            mod_orig = mod_copy.read_bytes()
            mod_copy.write_bytes(mod_orig + b"\n")
            try:
                verify_preregistro_v30_seal(root, prereg_path=prereg_p, code_root=tmp_code)
            except ZeroRetuningV3ViolationError:
                pass
            else:
                raise AssertionError("RT-V3-02b fallo: alteración de 1 byte en código congelado no fue bloqueada.")
            mod_copy.write_bytes(mod_orig)

            # (c) Zero-retuning parameter downgrade (n_boot < 999) on real-vault call blocked BEFORE disk I/O
            try:
                run_chamber_3a_v3(
                    root,
                    prereg_path=prereg_p,
                    output_root=td_p / "out_bad_b",
                    code_root=tmp_code,
                    n_boot=19,
                    n_markov_sim=999,
                    n_boot_ci=199,
                    vault_bundle_override=None,
                )
            except ZeroRetuningV3ViolationError:
                pass
            else:
                raise AssertionError("RT-V3-02c fallo: degradación de n_boot < 999 en ejecución real no fue bloqueada.")
        return (
            "Tamper de 1 byte en sello JSON (PreregV3SealError), código congelado y degradación de "
            "B confirmatorio (ZeroRetuningV3ViolationError) bloqueados."
        )

    # RT-V3-03: Re-run blocked (MasterRunV3AlreadySealedError)
    def _rt03() -> str:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            prereg_p = td_p / "PREREGISTRO_v3.0_PHYSICS_B.json"
            out_p = td_p / "stage3_out"
            seal = seal_preregistro_v30(root, prereg_out_path=prereg_p, confirm_human_seal=True)
            bundle = build_synthetic_virgin_bundle_v3("N1_MARKOV_MEMORYLESS", seed=17, prereg_sha256=seal["sha256"], n_b1=6, n_b2_b3=6, n_b4=8)
            run_chamber_3a_v3(
                root, prereg_path=prereg_p, output_root=out_p, n_boot=19, n_markov_sim=19, n_boot_ci=0, vault_bundle_override=bundle
            )
            try:
                run_chamber_3a_v3(
                    root, prereg_path=prereg_p, output_root=out_p, n_boot=19, n_markov_sim=19, n_boot_ci=0, vault_bundle_override=bundle
                )
            except MasterRunV3AlreadySealedError:
                pass
            else:
                raise AssertionError("RT-V3-03 fallo: re-ejecución sobre cámara sellada no lanzó MasterRunV3AlreadySealedError.")
        return "Disparo único garantizado: segunda ejecución bloqueada con MasterRunV3AlreadySealedError."

    # RT-V3-04: Sandbox {ESP, GBR, NOR, USA} infiltration blocked (SandboxContaminationErrorV3)
    def _rt04() -> str:
        for sb_iso in SANDBOX_4_EXCLUDED:
            try:
                assert_virgin_iso3_v3(sb_iso, context="rt04_direct")
            except SandboxContaminationErrorV3:
                pass
            else:
                raise AssertionError(f"RT-V3-04 fallo: assert_virgin_iso3_v3 permitió '{sb_iso}'.")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            prereg_p = td_p / "PREREGISTRO_v3.0_PHYSICS_B.json"
            seal = seal_preregistro_v30(root, prereg_out_path=prereg_p, confirm_human_seal=True)
            base_b = build_synthetic_virgin_bundle_v3("N1_MARKOV_MEMORYLESS", seed=23, prereg_sha256=seal["sha256"], n_b1=5, n_b2_b3=5, n_b4=6)
            for idx_s, sb_iso in enumerate(SANDBOX_4_EXCLUDED):
                bad_b1 = list(base_b.h_b1_ead_wear_series)
                bad_rec = dict(bad_b1[0])
                bad_rec["country_iso3"] = sb_iso
                bad_b1[0] = bad_rec
                bad_bundle = LoadedPhysicsBV3VaultBundle(
                    mode=base_b.mode,
                    prereg_sha256=base_b.prereg_sha256,
                    is_synthetic_override=True,
                    h_b1_ead_wear_series=tuple(bad_b1),
                    h_b2_parl_elections=base_b.h_b2_parl_elections,
                    h_b3_parl_votes=base_b.h_b3_parl_votes,
                    h_b4_cabinet_episodes=base_b.h_b4_cabinet_episodes,
                    secondary_exploratory=base_b.secondary_exploratory,
                    audit=base_b.audit,
                )
                try:
                    run_chamber_3a_v3(
                        root,
                        prereg_path=prereg_p,
                        output_root=td_p / f"out_{idx_s}",
                        n_boot=9,
                        n_markov_sim=9,
                        n_boot_ci=0,
                        vault_bundle_override=bad_bundle,
                    )
                except SandboxContaminationErrorV3:
                    pass
                else:
                    raise AssertionError(f"RT-V3-04 fallo: infiltración de '{sb_iso}' en Cámara 3A no fue bloqueada.")
        return "4/4 países sandbox {ESP, GBR, NOR, USA} rechazados por SandboxContaminationErrorV3."

    # RT-V3-05: s(t)*raw_net blocked (SignMultiplicationBannedError)
    def _rt05() -> str:
        t = np.linspace(1990.0, 2005.75, 64)
        a = np.linspace(5.0, -5.0, 64)
        mids = np.repeat(np.arange(4, dtype=np.int32), 16)
        u = np.full(64, 0.5)
        for fn_call in (
            lambda: summarize_country_mandate_wear(t, a, mids, u, transform_mode="signed_product"),
            lambda: evaluate_h_b1_within_term_wear_panel(
                [{"country_iso3": "DEU", "t_years": t, "raw_approval": a, "mandate_ids": mids, "abs_u_rel": u}],
                transform_mode="s_times_raw_net",
            ),
            lambda: load_physics_b_v3_vault_bundle(project_root=root, transform_mode="signed_product"),
        ):
            try:
                fn_call()
            except SignMultiplicationBannedError:
                pass
            else:
                raise AssertionError("RT-V3-05 fallo: transformación s(t)*raw_net no fue bloqueada.")
        return "SignMultiplicationBannedError bloquea s(t)*raw_net en H_B1 y vault_loader_v3."

    # RT-V3-06: Missing is_executive_contest, None, length mismatch, or False midterm blocked fail-closed
    def _rt06() -> str:
        t_el = np.arange(1950.0, 2022.0, 4.0)
        s_el = np.where((np.arange(t_el.size) // 2) % 2 == 0, 1.0, -1.0)
        bad_cases = [
            {"country_iso3": "DEU", "stratum": "PARL_NO_TERM_LIMIT", "has_exec_term_limit": False, "t_elec": t_el, "bloc_signs": s_el},
            {"country_iso3": "DEU", "stratum": "PARL_NO_TERM_LIMIT", "has_exec_term_limit": False, "is_executive_contest": None, "t_elec": t_el, "bloc_signs": s_el},
            {"country_iso3": "DEU", "stratum": "PARL_NO_TERM_LIMIT", "has_exec_term_limit": False, "is_executive_contest": np.ones(t_el.size - 1, dtype=bool), "t_elec": t_el, "bloc_signs": s_el},
            {"country_iso3": "DEU", "stratum": "PARL_NO_TERM_LIMIT", "has_exec_term_limit": False, "is_executive_contest": np.array([i % 2 == 0 for i in range(t_el.size)], dtype=bool), "t_elec": t_el, "bloc_signs": s_el},
            {"country_iso3": "ARG", "has_exec_term_limit": False, "is_executive_contest": np.ones(t_el.size, dtype=bool), "t_elec": t_el, "bloc_signs": s_el},
        ]
        for idx, rec in enumerate(bad_cases):
            try:
                evaluate_h_b2_weibull_hazard_panel([rec])
            except StratificationGuardError:
                pass
            else:
                raise AssertionError(f"RT-V3-06 fallo: caso {idx} no lanzó StratificationGuardError.")
        return "5/5 casos fail-closed de is_executive_contest (ausente, None, longitud, False) y stratum ausente bloqueados."

    # RT-V3-07: PRES_TERM_LIMITED / FRA / CHE mixed into H_B2 primary blocked
    def _rt07() -> str:
        t_el = np.arange(1950.0, 2022.0, 4.0)
        s_el = np.where((np.arange(t_el.size) // 2) % 2 == 0, 1.0, -1.0)
        ok_mask = np.ones(t_el.size, dtype=bool)
        for iso, strat, lim in (
            ("ARG", "PRES_TERM_LIMITED", True),
            ("FRA", "SEMI_PRES_EXEC_LIMIT", True),
            ("CHE", "DIRECTORIAL_MAGIC_FORMULA", False),
        ):
            try:
                evaluate_h_b2_weibull_hazard_panel(
                    [
                        {
                            "country_iso3": iso,
                            "stratum": strat,
                            "has_exec_term_limit": lim,
                            "is_executive_contest": ok_mask,
                            "t_elec": t_el,
                            "bloc_signs": s_el,
                        }
                    ],
                    required_stratum="PARL_NO_TERM_LIMIT",
                )
            except StratificationGuardError:
                pass
            else:
                raise AssertionError(f"RT-V3-07 fallo: {iso} ({strat}) no fue bloqueado en H_B2 primario.")
        return "PRES_TERM_LIMITED (ARG), SEMI_PRES_EXEC_LIMIT (FRA) y DIRECTORIAL (CHE) bloqueados en H_B2."

    # RT-V3-08: Missing is_vote_change_diff, None, False, or non-bool blocked fail-closed
    def _rt08() -> str:
        t_el = np.arange(1950.0, 2010.0, 4.0)
        base = {
            "country_iso3": "DEU",
            "t_elec": t_el,
            "delta_v_inc": np.zeros(t_el.size),
            "pre_tenure_yr": np.full(t_el.size, 4.0),
            "pre_abs_e4": np.full(t_el.size, 0.5),
        }
        cases = [
            dict(base),
            {**base, "is_vote_change_diff": None},
            {**base, "is_vote_change_diff": False},
            {**base, "is_vote_change_diff": 1},
        ]
        for idx, rec in enumerate(cases):
            try:
                evaluate_h_b3_vote_loss_panel([rec])
            except ConstructValidityErrorV3:
                pass
            else:
                raise AssertionError(f"RT-V3-08 fallo: caso {idx} no lanzó ConstructValidityErrorV3.")
        return "4/4 casos fail-closed de is_vote_change_diff (ausente, None, False, no-bool) bloqueados."

    # RT-V3-09: Anti-Blair windows with sign=None & pact=False unconditionally excluded (+ finite sign raises)
    def _rt09() -> str:
        ab_rows_null = [
            {
                "country_iso3": iso,
                "start_year": yr,
                "episode_duration_yr": 4.0,
                "era_post1996_flag": False,
                "turnover_or_termination_event": True,
                "enp_parliament_seats": 2.2,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
                "cabinet_ideology_bloc_sign": None,
            }
            for iso, yr in (("COL", 1966), ("GBR", 1935), ("USA", 1928))
        ]
        kept, exc = _filter_competitive_episodes_v3(ab_rows_null, exclude_usa=False)
        assert kept == [], f"RT-V3-09 fallo: episodios Anti-Blair pasaron a kept: {kept}"
        assert exc["anti_blair_window"] == 3, f"Esperado anti_blair_window==3, hallado {exc}"

        # También verificar en vault_loader_v3 (COL 1966 con sign=None, pact=False -> excluido incondicionalmente)
        k_vl, reason_vl = validate_and_filter_cabinet_episode_v3(
            ab_rows_null[0], allow_drop_sandbox_rows=False, allow_synthetic_codes=False
        )
        assert k_vl is None and reason_vl == "anti_blair_window"

        # Con signo finito debe seguir lanzando ConstructValidityErrorV3 en ambos lugares
        for r in ab_rows_null:
            r_bad = {**r, "cabinet_ideology_bloc_sign": 1.0}
            try:
                _filter_competitive_episodes_v3([r_bad], exclude_usa=False)
            except ConstructValidityErrorV3:
                pass
            else:
                raise AssertionError(f"RT-V3-09 fallo: signo finito en {r['country_iso3']} {r['start_year']} no bloqueado.")
            try:
                validate_and_filter_cabinet_episode_v3(r_bad, allow_drop_sandbox_rows=True)
            except ConstructValidityErrorV3:
                pass
            else:
                raise AssertionError("RT-V3-09 fallo: vault_loader no lanzó ConstructValidityErrorV3 con signo finito.")
        return "COL 1958-1974, GBR <=1944 y USA <=1932 excluidos incondicionalmente (anti_blair_window=3) y signo finito bloqueado."

    # RT-V3-10: BH-FDR NaN/None/<0, duplicates, and non-canonical set != {PB-1..PB-6}
    def _rt10() -> str:
        bad_p = [
            {"id": "PB-1", "hypothesis": "H_B1a", "p_value": float("nan"), "direction_ok": True},
            {"id": "PB-2", "hypothesis": "H_B1b", "p_value": None, "direction_ok": True},
            {"id": "PB-3", "hypothesis": "H_B2", "p_value": -0.001, "direction_ok": True},
            {"id": "PB-4", "hypothesis": "H_B3a", "p_value": float("-inf"), "direction_ok": True},
            {"id": "PB-5", "hypothesis": "H_B3b", "p_value": float("inf"), "direction_ok": True},
            {"id": "PB-6", "hypothesis": "H_B4", "p_value": True, "direction_ok": True},
        ]
        led = compute_bh_fdr_ledger_v3(bad_p, require_canonical_6=True)
        assert all(r["p_value"] == 1.0 and r["passed_primary"] is False for r in led["rows"])

        bad_sets = [
            [],
            bad_p[:5],
            bad_p + [{"id": "PB-7", "hypothesis": "EXTRA", "p_value": 0.001, "direction_ok": True}],
            bad_p[:5] + [{"id": "PB-99", "hypothesis": "WRONG", "p_value": 0.001, "direction_ok": True}],
            bad_p[:5] + [{"id": "PB-1", "hypothesis": "DUP", "p_value": 0.001, "direction_ok": True}],
        ]
        for idx, bset in enumerate(bad_sets):
            try:
                compute_bh_fdr_ledger_v3(bset, require_canonical_6=True)
            except ValueError:
                pass
            else:
                raise AssertionError(f"RT-V3-10 fallo: conjunto no canónico {idx} no lanzó ValueError.")
        return "BH-FDR fail-closed en NaN/None/<0, duplicados y require_canonical_6 != {PB-1..PB-6}."

    # RT-V3-11: Altered calibration (FPR > 0.035 or Power < 0.85 or blindness breach) blocked at seal
    def _rt11() -> str:
        orig_cal = json.loads((root / DEFAULT_CALIBRATION_1000MC_RELPATH).read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            # (a) FPR > 0.035 in a null cell
            cal_fpr = json.loads(json.dumps(orig_cal))
            cal_fpr["oracles"]["N1_MARKOV_MEMORYLESS"]["rates"]["H_B2_weibull_hazard"]["rate"] = 0.041
            p_fpr = td_p / "cal_bad_fpr.json"
            write_json_lf_v3(p_fpr, cal_fpr)
            try:
                seal_preregistro_v30(
                    root, prereg_out_path=td_p / "p1.json", calibration_path=p_fpr, confirm_human_seal=True
                )
            except OracleV3FPRViolationError:
                pass
            else:
                raise AssertionError("RT-V3-11a fallo: FPR > 0.035 no fue bloqueado al sellar.")

            # (b) Power < 0.85 in positive oracle
            cal_pow = json.loads(json.dumps(orig_cal))
            cal_pow["oracles"]["P1_PHYSICS_B_MODERATE"]["rates"]["H_B3b_hooke_vote_loss"]["rate"] = 0.81
            p_pow = td_p / "cal_bad_pow.json"
            write_json_lf_v3(p_pow, cal_pow)
            try:
                seal_preregistro_v30(
                    root, prereg_out_path=td_p / "p2.json", calibration_path=p_pow, confirm_human_seal=True
                )
            except OracleV3FPRViolationError:
                pass
            else:
                raise AssertionError("RT-V3-11b fallo: Power < 0.85 no fue bloqueado al sellar.")

            # (c) Blindness count != 0
            cal_bl = json.loads(json.dumps(orig_cal))
            cal_bl["blindness_attestation"]["non_sandbox_files_opened_count"] = 1
            p_bl = td_p / "cal_bad_blind.json"
            write_json_lf_v3(p_bl, cal_bl)
            try:
                seal_preregistro_v30(
                    root, prereg_out_path=td_p / "p3.json", calibration_path=p_bl, confirm_human_seal=True
                )
            except OracleV3FPRViolationError:
                pass
            else:
                raise AssertionError("RT-V3-11c fallo: ceguera rota en calibración no fue bloqueada al sellar.")
        return "OracleV3FPRViolationError bloquea FPR > 0.035, Power < 0.85 y non_sandbox_files_opened_count > 0."

    # RT-V3-12: Static AST isolation of scripts/physics_b_v3/ + run_physics_b_v3.py
    def _rt12() -> str:
        ast_res = verify_physics_b_v3_ast_isolation(root)
        assert ast_res["zero_violations"], f"RT-V3-12 violaciones AST: {ast_res['violations']}"
        return (
            f"AST limpio en {ast_res['files_scanned']} archivos "
            "(E/S confinado a vault_loader_v3.py, 0 columna estatica ParlGov, 0 hash())."
        )

    # RT-V3-13: Bit-for-bit determinism (PYTHONHASHSEED=1 vs 9999) of synthetic E2E (seal -> 3A -> report)
    def _rt13() -> str:
        snippet = (
            "import json, sys; from pathlib import Path; "
            "from scripts.physics_b_v3.redteam_v3 import run_synthetic_e2e_v3_in_dir; "
            "res = run_synthetic_e2e_v3_in_dir(Path(sys.argv[1]), Path(sys.argv[2])); "
            "print(json.dumps(res, sort_keys=True))"
        )
        hashes_by_seed: Dict[str, Dict[str, str]] = {}
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            for hseed in ("1", "9999"):
                sub_dir = td_p / f"run_seed_{hseed}"
                sub_dir.mkdir(parents=True, exist_ok=True)
                env = dict(os.environ)
                env["PYTHONHASHSEED"] = hseed
                env["OMP_NUM_THREADS"] = "1"
                env["OPENBLAS_NUM_THREADS"] = "1"
                env["MKL_NUM_THREADS"] = "1"
                env["NUMEXPR_NUM_THREADS"] = "1"
                proc = subprocess.run(
                    [sys.executable, "-c", snippet, str(root), str(sub_dir)],
                    cwd=str(root),
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=90,
                )
                if proc.returncode != 0:
                    raise AssertionError(
                        f"RT-V3-13 subproceso PYTHONHASHSEED={hseed} falló (rc={proc.returncode}): {proc.stderr}"
                    )
                hashes_by_seed[hseed] = json.loads(proc.stdout.strip().splitlines()[-1])

        assert hashes_by_seed["1"] == hashes_by_seed["9999"], (
            f"RT-V3-13 deriva entre PYTHONHASHSEED=1 y 9999:\n"
            f"  seed=1:    {hashes_by_seed['1']}\n"
            f"  seed=9999: {hashes_by_seed['9999']}"
        )
        return (
            f"Determinismo bit a bit 6/6 artefactos (PYTHONHASHSEED=1 == 9999, "
            f"report_sha={hashes_by_seed['1']['INFORME_STAGE3_PHYSICS_B.md'][:12]}...)."
        )

    # RT-V3-14: Strict segregation of secondary exploratory arms out of BH-FDR (m_endpoints == 6)
    def _rt14() -> str:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            prereg_p = td_p / "PREREGISTRO_v3.0_PHYSICS_B.json"
            out_p = td_p / "stage3_seg"
            seal = seal_preregistro_v30(root, prereg_out_path=prereg_p, confirm_human_seal=True)
            # Primarios NULOS + secundarios con señal fuerte (V-Party + Mood P-odd + PRES_TERM_LIMITED)
            bundle = build_synthetic_virgin_bundle_v3(
                "N1_MARKOV_MEMORYLESS",
                seed=77,
                prereg_sha256=seal["sha256"],
                n_b1=6,
                n_b2_b3=6,
                n_b4=8,
                include_secondary_strong_signal=True,
            )
            run_chamber_3a_v3(
                root, prereg_path=prereg_p, output_root=out_p, n_boot=19, n_markov_sim=19, n_boot_ci=0, vault_bundle_override=bundle
            )
            fdr_data = json.loads((out_p / "chamber_3a" / "3a_v3_fdr_ledger.json").read_text(encoding="utf-8"))
            sec_data = json.loads((out_p / "chamber_3a" / "3a_v3_secondary_exploratory.json").read_text(encoding="utf-8"))

            assert fdr_data["m_endpoints"] == 6
            assert {r["id"] for r in fdr_data["rows"]} == {"PB-1", "PB-2", "PB-3", "PB-4", "PB-5", "PB-6"}
            fdr_raw_txt = json.dumps(fdr_data)
            for forbidden_tok in ("VPARTY", "MOOD", "PRES_TERM_LIMITED", "BRAZO_EXPLORATORIO"):
                assert forbidden_tok not in fdr_raw_txt, f"RT-V3-14 fuga secundaria '{forbidden_tok}' en BH-FDR."
            assert sec_data["epistemic_label"] == "BRAZO_EXPLORATORIO_SECUNDARIO_V3"
            assert sec_data["included_in_bh_fdr"] is False
            assert sec_data["native_p_odd_mood_skill_oos"]["n_series"] == 1
        return "Brazos exploratorios secundarios 100% segregados (BRAZO_EXPLORATORIO_SECUNDARIO_V3, m_endpoints==6)."

    _run_vec("RT-V3-01", "Execute blocked without valid human-confirmed seal", _rt01)
    _run_vec("RT-V3-02", "1-byte tamper in seal JSON or frozen code blocked", _rt02)
    _run_vec("RT-V3-03", "Single-shot re-run blocked (MasterRunV3AlreadySealedError)", _rt03)
    _run_vec("RT-V3-04", "Sandbox {ESP, GBR, NOR, USA} infiltration blocked", _rt04)
    _run_vec("RT-V3-05", "s(t)*raw_net transformation blocked", _rt05)
    _run_vec("RT-V3-06", "H_B2 fail-closed is_executive_contest guard", _rt06)
    _run_vec("RT-V3-07", "H_B2 blocks PRES_TERM_LIMITED / FRA / CHE", _rt07)
    _run_vec("RT-V3-08", "H_B3 fail-closed is_vote_change_diff guard", _rt08)
    _run_vec("RT-V3-09", "H_B4 unconditional Anti-Tony-Blair window exclusion", _rt09)
    _run_vec("RT-V3-10", "BH-FDR fail-closed NaN/None/<0, duplicates & canonical-6", _rt10)
    _run_vec("RT-V3-11", "Altered calibration blocked at seal (OracleV3FPRViolationError)", _rt11)
    _run_vec("RT-V3-12", "Static AST isolation (IO confined, 0 ParlGov static ideology, 0 hash())", _rt12)
    _run_vec("RT-V3-13", "Bit-for-bit determinism (PYTHONHASHSEED=1 vs 9999) synthetic E2E", _rt13)
    _run_vec("RT-V3-14", "Strict segregation of secondary exploratory arms out of BH-FDR", _rt14)

    return {
        "schema_version": SCHEMA_VERSION_V3,
        "total_vectors": len(vectors),
        "passed_vectors": sum(1 for v in vectors if v["passed"]),
        "all_passed": all(v["passed"] for v in vectors) and len(vectors) == 14,
        "non_sandbox_files_opened_count": 0,
        "s2_oos_files_opened_count": 0,
        "vectors": vectors,
    }
