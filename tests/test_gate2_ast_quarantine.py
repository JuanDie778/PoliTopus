"""Guardarraíl AST estático sobre `politopus/` y `oracles/` (cuarentena Gate 2 y cero `np.load` directo)."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import List, Set

FORBIDDEN_MODULE_IMPORTS = {"pandas", "pyarrow", "pickle", "zipfile"}
FORBIDDEN_ATTR_CALLS = {
    ("np", "load"),
    ("numpy", "load"),
    ("pd", "read_parquet"),
    ("pandas", "read_parquet"),
    ("pq", "read_table"),
    ("pickle", "load"),
}
FORBIDDEN_BARE_LOAD_NAMES = {"read_parquet", "read_table"}
QUARANTINE_SUBSTRINGS = (
    "by_country",
    "aggregates",
    "sensitivity_r2",
    "s2_oos_long",
    "s3_era_long",
)
ORACLE_FORBIDDEN_CALL_NAMES = {
    "open",
    "read_bytes",
    "read_text",
    "write_bytes",
    "write_text",
    "glob",
    "rglob",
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


def test_politopus_and_oracles_ast_quarantine_and_no_direct_np_load() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    politopus_root = repo_root / "politopus"
    oracles_root = repo_root / "oracles"

    py_files = sorted(
        p
        for base in (politopus_root, oracles_root)
        for p in base.rglob("*.py")
        if "__pycache__" not in p.parts
    )
    assert len(py_files) >= 18, f"Se esperaban >= 18 módulos en politopus/ + oracles/; hallados {len(py_files)}."

    violations: List[str] = []

    for py_path in py_files:
        rel = py_path.relative_to(repo_root).as_posix()
        is_oracle = rel.startswith("oracles/")
        is_data_access = rel == "politopus/data_access.py"
        is_gate3 = (
            rel.startswith("politopus/gate3/")
            or rel == "politopus/runners/run_gate3.py"
            or rel.startswith("politopus/gate3_v2/")
            or rel == "politopus/runners/run_gate3_v2.py"
        )
        is_gate3_vault = rel in {"politopus/gate3/vault_loader.py", "politopus/gate3_v2/vault_loader_v2.py"}
        allowed_etl_gateway = is_gate3_vault if is_gate3 else is_data_access
        expected_gate_literal = "G3" if is_gate3 else "G2"

        source = py_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(py_path))
        doc_ids = _docstring_node_ids(tree)
        numpy_load_aliases: Set[str] = set()

        for node in ast.walk(tree):
            # 1. Revisión de imports
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top in FORBIDDEN_MODULE_IMPORTS:
                        violations.append(f"{rel}:{node.lineno} import prohibido '{alias.name}'")
                    if alias.name == "etl" or alias.name.startswith("etl."):
                        if not allowed_etl_gateway:
                            violations.append(
                                f"{rel}:{node.lineno} import de 'etl' fuera de gateway autorizado ('{alias.name}')"
                            )
                    if is_oracle and (alias.name == "politopus" or alias.name.startswith("politopus.")):
                        violations.append(f"{rel}:{node.lineno} oracles/ importa politopus ('{alias.name}')")

            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                top = mod.split(".")[0] if mod else ""
                if top in FORBIDDEN_MODULE_IMPORTS:
                    violations.append(f"{rel}:{node.lineno} from-import prohibido '{mod}'")
                if top in {"numpy", "np"}:
                    for alias in node.names:
                        if alias.name == "load":
                            numpy_load_aliases.add(alias.asname or alias.name)
                            violations.append(f"{rel}:{node.lineno} from numpy import load prohibido")
                if top == "etl":
                    if not allowed_etl_gateway or mod != "etl.core.splits":
                        violations.append(
                            f"{rel}:{node.lineno} from-import de etl no autorizado ('{mod}')"
                        )
                if is_oracle and top == "politopus":
                    violations.append(f"{rel}:{node.lineno} oracles/ importa politopus ('{mod}')")

            # 2. Revisión de llamadas prohibidas y uso exclusivo de load_for_gate("G2"/"G3", ...)
            elif isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
                    pair = (fn.value.id, fn.attr)
                    if pair in FORBIDDEN_ATTR_CALLS:
                        violations.append(f"{rel}:{node.lineno} llamada directa prohibida '{pair[0]}.{pair[1]}()'")
                    if fn.attr == "load" and fn.value.id in {"npyio"}:
                        violations.append(f"{rel}:{node.lineno} llamada npyio.load prohibida")
                if isinstance(fn, ast.Attribute) and is_oracle and fn.attr in ORACLE_FORBIDDEN_CALL_NAMES:
                    violations.append(f"{rel}:{node.lineno} E/S prohibida en oracles/: '.{fn.attr}()'")
                if isinstance(fn, ast.Name):
                    if fn.id in FORBIDDEN_BARE_LOAD_NAMES or fn.id in numpy_load_aliases:
                        violations.append(f"{rel}:{node.lineno} llamada directa prohibida '{fn.id}()'")
                    if is_oracle and fn.id in ORACLE_FORBIDDEN_CALL_NAMES:
                        violations.append(f"{rel}:{node.lineno} E/S prohibida en oracles/: '{fn.id}()'")
                    if fn.id == " getattr" or fn.id == "getattr":
                        if (
                            len(node.args) >= 2
                            and isinstance(node.args[1], ast.Constant)
                            and node.args[1].value in {"load", "read_parquet", "oracle_id"}
                        ):
                            violations.append(f"{rel}:{node.lineno} getattr evasivo hacia '{node.args[1].value}'")
                    if fn.id == "load_for_gate":
                        if not allowed_etl_gateway:
                            violations.append(
                                f"{rel}:{node.lineno} load_for_gate llamado fuera de gateway autorizado"
                            )
                        elif (
                            not node.args
                            or not isinstance(node.args[0], ast.Constant)
                            or node.args[0].value != expected_gate_literal
                        ):
                            violations.append(
                                f"{rel}:{node.lineno} load_for_gate debe recibir literal exacto '{expected_gate_literal}'"
                            )

            # 2b. Prohibición absoluta de atajos por '.oracle_id' dentro de politopus/
            elif isinstance(node, ast.Attribute) and not is_oracle and node.attr == "oracle_id":
                violations.append(
                    f"{rel}:{node.lineno} lectura prohibida de '.oracle_id' en motor politopus/"
                )

            # 3. Literales de rutas en cuarentena fuera de docstrings (exclusivo sobre motor y runners de Gate 2)
            elif not is_gate3 and isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_ids:
                if rel == "politopus/runners/seal_prereg.py" and node.value == "allow_aggregates":
                    continue
                low_s = node.value.lower()
                for bad_sub in QUARANTINE_SUBSTRINGS:
                    if bad_sub in low_s:
                        violations.append(
                            f"{rel}:{getattr(node, 'lineno', 0)} literal de cuarentena '{bad_sub}' en '{node.value[:50]}'"
                        )

    assert not violations, "Violaciones AST de cuarentena en Gate 2:\n" + "\n".join(violations)
