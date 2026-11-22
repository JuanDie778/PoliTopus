"""Guardarraíles AST e invariantes de contratos `v1.3.2` para `politopus/gate3/` (`Stage 1 USA`)."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import List

from politopus.gate3.contracts import EXPECTED_SCHEMA_VERSION, load_gate3_contracts
from politopus.planes import PLANE_REGISTRY_BY_FAMILY, PLANE_REGISTRY_V12


def test_gate3_ast_single_vault_gateway_and_no_wsindy_bypass() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    gate3_files = sorted((repo_root / "politopus" / "gate3").rglob("*.py")) + [
        repo_root / "politopus" / "runners" / "run_gate3.py"
    ]
    gate3_files = [p for p in gate3_files if "__pycache__" not in p.parts]
    assert len(gate3_files) >= 21

    violations: List[str] = []
    vault_rel = "politopus/gate3/vault_loader.py"

    for py_path in gate3_files:
        rel = py_path.relative_to(repo_root).as_posix()
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "etl" or alias.name.startswith("etl."):
                        if rel != vault_rel:
                            violations.append(f"{rel}:{node.lineno} import etl fuera de vault_loader.py")
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if mod == "etl" or mod.startswith("etl."):
                    if rel != vault_rel or mod != "etl.core.splits":
                        violations.append(f"{rel}:{node.lineno} from-import etl fuera de vault_loader.py ('{mod}')")
            elif isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Name) and fn.id == "load_for_gate":
                    if rel != vault_rel:
                        violations.append(f"{rel}:{node.lineno} load_for_gate fuera de vault_loader.py")
                    elif not node.args or not isinstance(node.args[0], ast.Constant) or node.args[0].value != "G3":
                        violations.append(f"{rel}:{node.lineno} load_for_gate sin literal 'G3'")
                if isinstance(fn, ast.Name) and fn.id == "fit_weak_esindy":
                    violations.append(f"{rel}:{node.lineno} llamada directa prohibida a fit_weak_esindy")
                if isinstance(fn, ast.Attribute) and fn.attr == "fit_weak_esindy":
                    violations.append(f"{rel}:{node.lineno} llamada directa prohibida a .fit_weak_esindy")

    assert not violations, "Violaciones AST en politopus/gate3/:\n" + "\n".join(violations)


def test_gate3_contracts_v132_alignment_and_safeguards() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    contracts = load_gate3_contracts(repo_root)
    assert contracts.schema_version == EXPECTED_SCHEMA_VERSION == "gate3_contracts_v1.3.2"
    assert len(PLANE_REGISTRY_V12) == 19

    raw_text = contracts.contracts_path.read_text(encoding="utf-8")
    assert "Q1_USA_ DESCRIPTIVE_UNDERPOWERED_H1A" not in raw_text
    assert "Q1_USA_DESCRIPTIVE_UNDERPOWERED_H1A" in raw_text

    # Paridad 19/19 con PLANE_REGISTRY_V12
    fams = contracts.raw["family_contracts"]
    assert set(PLANE_REGISTRY_BY_FAMILY.keys()).issubset(set(fams.keys()))

    # SAFEGUARD-1: W-F8-PARITY registrado y sin mutar PLANE_REGISTRY_V12
    w_parity = contracts.get_w_f8_parity_clause()
    assert w_parity["id"] == "W-F8-PARITY"
    assert w_parity["plane_registry_v12_mutated"] is False
    assert fams["USA_EXEC_APPROVAL_QUARTERLY"]["primary_projection"] == [
        "gallup_net_approval",
        "exec_exp_stock_qtr_d8yr",
    ]

    # SAFEGUARD-2: F10b corregido a biennial, D=3, ["A","A","A"], [True, True, True]
    f10b = fams["USA_ANES_PARTY_AFFECT_LIKES"]
    assert f10b["clock_type"] == "biennial"
    assert f10b["n_channels"] == 3
    assert f10b["channel_causal_classes"] == ["A", "A", "A"]
    assert f10b["wsindy_derivative_allowed"] == [True, True, True]

    # SAFEGUARD-3: underpowered_registry exclusivo para F1 (H1a)
    pf_rule = contracts.raw["fdr_architecture"]["ex_ante_independent_power_gate_d1a"]
    assert pf_rule["safeguard_ref"] == "SAFEGUARD-3"
    assert pf_rule["strictly_confined_to_fdr_families"] == ["F1"]
    assert set(pf_rule["exempt_active_fdr_families"]) == {"F1_Q4", "F2", "F3", "F4"}

    # Anclas documentales v1.3.2 sincronizadas con el prerregistro sellado real
    prereg = json.loads((repo_root / "docs" / "PREREGISTRO_v1.2_USA.json").read_text(encoding="utf-8"))
    anc = contracts.raw["gate1_v1_2b_and_gate2_v1_2_verified_anchors"]
    assert anc["prereg_v1_2_usa_seal_git_commit"] == "7ff4836"
    assert anc["gate1_v1_2b_git_commit"] == "7733a19"
    assert anc["gate2_v1_2_git_commit"] == "8bf908c"
    assert anc["prereg_v1_2_usa_sha256"].startswith("ebc38cda8c043daa")
    assert prereg["stage_contract"]["stage_id"] == "STAGE1_USA_PILOT"

    for doc_name in ("PLIEGO_GATE3_CONFIRMATORIO.md", "GATE3_IMPLEMENTATION_BLUEPRINT.md"):
        doc_txt = (repo_root / "reports" / "gate3_design" / doc_name).read_text(encoding="utf-8")
        assert "1.3.2" in doc_txt
        assert "W-F8-PARITY" in doc_txt
        assert "SAFEGUARD-3" in doc_txt
        assert "7ff4836" in doc_txt
