"""Guardarraíl estático AST: prohíbe cálculos dinámicos/ciclos en etl/pilot/."""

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


def test_pilot_etl_has_no_dynamical_or_cycle_leakage() -> None:
    pilot_dir = Path(__file__).resolve().parents[1] / "etl" / "pilot"
    py_files = sorted(pilot_dir.glob("*.py"))
    assert len(py_files) >= 4, "Se esperaban los módulos de etl/pilot/."

    violations = []
    for py_path in py_files:
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in FORBIDDEN_IMPORT_PREFIXES:
                        if alias.name == bad or alias.name.startswith(bad + "."):
                            violations.append(f"{py_path.name}: import prohibido '{alias.name}'")
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                for bad in FORBIDDEN_IMPORT_PREFIXES:
                    if mod == bad or mod.startswith(bad + "."):
                        violations.append(f"{py_path.name}: from-import prohibido '{mod}'")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                low = node.name.lower()
                for sub in FORBIDDEN_IDENTIFIER_SUBSTRINGS:
                    if sub in low:
                        violations.append(f"{py_path.name}: definición prohibida '{node.name}' ({sub})")
            elif isinstance(node, ast.arg):
                low = node.arg.lower()
                for sub in FORBIDDEN_IDENTIFIER_SUBSTRINGS:
                    if sub in low:
                        violations.append(f"{py_path.name}: argumento prohibido '{node.arg}' ({sub})")
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                low = node.id.lower()
                for sub in FORBIDDEN_IDENTIFIER_SUBSTRINGS:
                    if sub in low:
                        violations.append(f"{py_path.name}: variable prohibida '{node.id}' ({sub})")

    assert not violations, "Violaciones del guardarraíl anti-contaminación:\n" + "\n".join(violations)
