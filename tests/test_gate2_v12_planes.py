"""Tests AST y unitarios de Fase G1 (Gate 2 v1.2): acceso multicanal, PLANE_REGISTRY_V12, guarda §8.1 y filtro §8.2."""

from __future__ import annotations

import ast
import dataclasses
from pathlib import Path

import numpy as np
import pytest

from politopus.config import Gate2Config
from politopus.data_access import iter_gate2_v12_tensors
from politopus.pipeline import analyze_poli_series, analyze_single_spell
from politopus.planes import (
    PLANE_REGISTRY_BY_FAMILY,
    DerivativeGuardError,
    PlaneSpec,
    compute_sawtooth_ccf_summary,
    plane_registry_v12_sha256,
    project_plane,
    tipo_a_plane_or_none,
)
from politopus.wsindy import fit_weak_esindy


def test_ast_no_direct_wsindy_bypass_outside_pipeline() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    pol_root = repo_root / "politopus"
    allowed_callers = {"politopus/pipeline.py", "politopus/wsindy.py"}
    violations = []

    for py_path in sorted(pol_root.rglob("*.py")):
        if "__pycache__" in py_path.parts:
            continue
        rel = py_path.relative_to(repo_root).as_posix()
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        calls_seen = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    calls_seen.add(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    calls_seen.add(node.func.attr)
        if "fit_weak_esindy" in calls_seen and rel not in allowed_callers:
            violations.append(f"{rel}: invoca fit_weak_esindy directamente fuera de pipeline.py")
        if rel == "politopus/runners/run_gate2c_v12.py" and "project_plane" not in calls_seen:
            violations.append(f"{rel}: debe proyectar todo PoliTensorND mediante project_plane()")

    assert not violations, "\n".join(violations)


def test_gate2_v12_tensors_projection_derivative_guard_and_tipo_a_mask() -> None:
    assert len(plane_registry_v12_sha256()) == 64
    tensors = iter_gate2_v12_tensors()
    assert len(tensors) == 28  # 16 S1_DEV legados + 3 S1_DEV v1.2 (F4, F5, F10b) + 9 S1_LONG_DEV (F1..F3b, F6..F9)

    by_fam = {ts.family: ts for ts in tensors}

    # 1. Todos los 28 tensores autorizados proyectan limpiamente su plano preregistrado sin tocar dientes de sierra
    for ts in tensors:
        ps = project_plane(ts)
        assert ps.X.shape == (ts.t_years.size, 2)
        assert ps.derivative_guard_passed is True
        assert ps.plane_id == PLANE_REGISTRY_BY_FAMILY[ts.family].plane_id

    # 2. §8.1: intentar meter un contador en diente de sierra en un plano lanza DerivativeGuardError
    f4 = by_fam["USA_MACRO_POLITY_ANNUAL"]
    bad_spec_f4 = PlaneSpec(
        family="USA_MACRO_POLITY_ANNUAL",
        plane_id="illegal_sawtooth_plane",
        channels=("stimson_mood_annual_lr", "exec_signed_tenure_sawtooth"),
        derived=None,
        derived_names=None,
        pair_mode="conjugate_2d",
        hypotheses=("H1a",),
    )
    with pytest.raises(DerivativeGuardError, match="exec_signed_tenure_sawtooth"):
        project_plane(f4, bad_spec_f4)

    # También bloqueado en fit_weak_esindy, analyze_single_spell y analyze_poli_series
    with pytest.raises(DerivativeGuardError):
        fit_weak_esindy(f4.t_years, f4.X[:, [0, 2]], channel_derivative_allowed=(True, False))
    with pytest.raises(DerivativeGuardError):
        analyze_single_spell(
            f4.t_years,
            f4.X[:, [0, 2]],
            plane_meta={"derivative_guard_passed": False},
        )
    ps_f4_ok = project_plane(f4)
    ps_f4_tampered = dataclasses.replace(ps_f4_ok, derivative_guard_passed=False)
    with pytest.raises(DerivativeGuardError):
        analyze_poli_series(ps_f4_tampered)

    # El resumen CCF no diferencial sobre el diente de sierra funciona sin derivadas
    ccf_f4 = compute_sawtooth_ccf_summary(f4)
    assert len(ccf_f4) == 1
    assert ccf_f4[0]["counter_channel"] == "exec_signed_tenure_sawtooth"
    assert ccf_f4[0]["derivatives_computed"] is False

    # 3. §8.2: filtro Tipo A en F4 y F5 da NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL; en F1/F6/F8/F9/F10b da OK_PRIMARY_PLANE
    for fam_single_a in ("USA_MACRO_POLITY_ANNUAL", "USA_MOOD_QUARTERLY"):
        p_a, st_a, ch_a = tipo_a_plane_or_none(by_fam[fam_single_a])
        assert p_a is None
        assert st_a == "NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL"
        assert len(ch_a) == 1

    p_b, st_b, _ = tipo_a_plane_or_none(by_fam["USA_VOTEVIEW_BICAMERAL_BIENNIAL"])
    assert p_b is None and st_b == "SKIPPED_TIPO_B"

    for fam_ok_a in (
        "USA_EXEC_COMPETITION_BIENNIAL",
        "USA_HOUSE_POPVOTE_BIENNIAL",
        "USA_EXEC_APPROVAL_QUARTERLY",
        "USA_PRES_ELECTION_INCUMBENCY",
        "USA_ANES_PARTY_AFFECT_LIKES",
    ):
        p_ok, st_ok, _ = tipo_a_plane_or_none(by_fam[fam_ok_a])
        assert p_ok is not None
        assert st_ok == "OK_PRIMARY_PLANE"
        assert p_ok.causal_class == "A"

    # 4. §8.3: combinación lineal exacta de polos en F3a (I = 0.5*(dem_med + rep_med), P = rep_p90 - dem_p10)
    f3a = by_fam["USA_PARTY_POLES_HOUSE"]
    ps_f3a = project_plane(f3a)
    idx_map = {n: i for i, n in enumerate(f3a.channel_names)}
    exp_i = 0.5 * (f3a.X[:, idx_map["dem_median_dim1"]] + f3a.X[:, idx_map["rep_median_dim1"]])
    exp_p = f3a.X[:, idx_map["rep_p90_dim1"]] - f3a.X[:, idx_map["dem_p10_dim1"]]
    exp_se_i = np.sqrt(
        (0.5 * f3a.se[:, idx_map["dem_median_dim1"]]) ** 2 + (0.5 * f3a.se[:, idx_map["rep_median_dim1"]]) ** 2
    )
    exp_se_p = np.sqrt(f3a.se[:, idx_map["rep_p90_dim1"]] ** 2 + f3a.se[:, idx_map["dem_p10_dim1"]] ** 2)
    np.testing.assert_allclose(ps_f3a.X[:, 0], exp_i, rtol=1e-13, atol=1e-13)
    np.testing.assert_allclose(ps_f3a.X[:, 1], exp_p, rtol=1e-13, atol=1e-13)
    np.testing.assert_allclose(ps_f3a.se[:, 0], exp_se_i, rtol=1e-13, atol=1e-13)
    np.testing.assert_allclose(ps_f3a.se[:, 1], exp_se_p, rtol=1e-13, atol=1e-13)

    # 5. pair_mode == 'ideology_kinematic' (F2a) omite H1c y ejecuta limpiamente en modo rápido
    ps_f2a = project_plane(by_fam["USA_VOTEVIEW_BICAMERAL_BIENNIAL"])
    assert ps_f2a.pair_mode == "ideology_kinematic"
    fast_cfg = dataclasses.replace(Gate2Config(), gls_n_surrogates=29, esindy_n_bags=15)
    out_f2a = analyze_poli_series(ps_f2a, cfg=fast_cfg, compute_wwz=False)
    assert out_f2a["geometry"]["plane_kind"] == "kinematic_i_minus_didt"
    assert out_f2a["horseshoe_detected"] is False
    assert out_f2a["extremes"]["p_value"] == 1.0
