"""Guardarraíl estático AST extendido a todo el paquete etl/ (core, connectors, pilot, orquestador)."""

from __future__ import annotations

import ast
from pathlib import Path

FORBIDDEN_IMPORT_PREFIXES = (
    "pysindy",
    "scipy.signal",
    "scipy.fft",
    "numpy.fft",
    "pywt",
    "politopus",
)

FORBIDDEN_IDENTIFIER_SUBSTRINGS = (
    "lz",
    "fitzgibbon",
    "jacobian",
    "period",
    "spectr",
    "sindy",
    "fft",
    "wavelet",
    "lyapunov",
    "poincare",
)


def test_entire_etl_package_has_no_dynamical_or_cycle_leakage() -> None:
    etl_root = Path(__file__).resolve().parents[1] / "etl"
    py_files = sorted(p for p in etl_root.rglob("*.py") if "__pycache__" not in p.parts)
    assert len(py_files) >= 15, f"Se esperaban módulos de pilot, core y connectors; hallados {len(py_files)}."

    violations = []
    for py_path in py_files:
        rel = py_path.relative_to(etl_root).as_posix()
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in FORBIDDEN_IMPORT_PREFIXES:
                        if alias.name == bad or alias.name.startswith(bad + "."):
                            violations.append(f"{rel}: import prohibido '{alias.name}'")
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                for bad in FORBIDDEN_IMPORT_PREFIXES:
                    if mod == bad or mod.startswith(bad + "."):
                        violations.append(f"{rel}: from-import prohibido '{mod}'")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                low = node.name.lower()
                for sub in FORBIDDEN_IDENTIFIER_SUBSTRINGS:
                    if sub in low:
                        violations.append(f"{rel}: definición prohibida '{node.name}' ({sub})")
            elif isinstance(node, ast.arg):
                low = node.arg.lower()
                for sub in FORBIDDEN_IDENTIFIER_SUBSTRINGS:
                    if sub in low:
                        violations.append(f"{rel}: argumento prohibido '{node.arg}' ({sub})")
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                low = node.id.lower()
                for sub in FORBIDDEN_IDENTIFIER_SUBSTRINGS:
                    if sub in low:
                        violations.append(f"{rel}: variable prohibida '{node.id}' ({sub})")

    assert not violations, "Violaciones del guardarraíl anti-contaminación en etl/:\n" + "\n".join(violations)
