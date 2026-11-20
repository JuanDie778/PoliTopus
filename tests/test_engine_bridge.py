"""Pruebas unitarias de `politopus/engine_bridge.py`: pin SHA-256, cero escritura y paridad."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

from politopus.engine_bridge import (
    DEFAULT_KINETOPUS_ROOT,
    PINNED_SHA256,
    SNAPSHOT_DIR,
    EngineDriftError,
    evaluate_2d_topology_via_bridge,
    get_topology_diagnostics,
    verify_source_dir_hashes,
)


def test_snapshot_hashes_and_isolated_loading() -> None:
    obs_hashes = verify_source_dir_hashes(SNAPSHOT_DIR)
    assert obs_hashes == PINNED_SHA256

    cls_snap, info = get_topology_diagnostics(mode="snapshot")
    assert info["mode_used"] == "snapshot_verified"
    assert hasattr(cls_td := cls_snap, "fit_conic_fitzgibbon")
    assert hasattr(cls_td, "compute_phase_geometry")
    assert hasattr(cls_td, "extract_raw_jacobian")

    # Cero contaminación de sys.modules con paquetes 'src' de KineTopus
    assert "src.quant_engine.topology" not in sys.modules
    assert "src.quant_engine" not in sys.modules


def test_fail_closed_on_tampered_file_and_auto_fallback(tmp_path: Path) -> None:
    fake_root = tmp_path / "kt_tampered"
    fake_qe = fake_root / "src" / "quant_engine"
    fake_qe.mkdir(parents=True)
    for fname in PINNED_SHA256:
        shutil.copy2(SNAPSHOT_DIR / fname, fake_qe / fname)

    # Alterar 1 byte en topology.py
    topo_p = fake_qe / "topology.py"
    topo_p.write_bytes(topo_p.read_bytes() + b"\n# drift\n")

    with pytest.raises(EngineDriftError):
        get_topology_diagnostics(mode="strict_live", live_root=fake_root)

    # En modo auto (Q1 = A) conmuta de forma segura al snapshot verificado
    _, info_auto = get_topology_diagnostics(mode="auto", live_root=fake_root)
    assert info_auto["mode_used"] == "snapshot_fallback"

    # Y si alguien adultera el propio snapshot, modo auto también aborta fail-closed
    bad_snap = tmp_path / "bad_snap"
    shutil.copytree(SNAPSHOT_DIR, bad_snap)
    (bad_snap / "blender.py").write_bytes((bad_snap / "blender.py").read_bytes() + b" ")
    with pytest.raises(EngineDriftError):
        get_topology_diagnostics(mode="auto", live_root=fake_root, snapshot_dir=bad_snap)


def test_ccw_circle_chirality_ellipse_and_live_parity() -> None:
    t = np.linspace(0.0, 4.0 * np.pi, 120, dtype=np.float64)
    # Círculo antihorario estándar: X = cos(t), Y = sin(t) -> X*dY/dt - Y*dX/dt = +1 > 0
    X = np.column_stack((np.cos(t), np.sin(t)))
    V = np.column_stack((-np.sin(t), np.cos(t)))

    res_snap = evaluate_2d_topology_via_bridge(X, V, mode="snapshot")
    assert res_snap["lz_mean"] > 0.90
    assert res_snap["orientation"] == "CCW_X_LEADS_Y"
    assert res_snap["conic_type"] == "ELIPSE_ORBITAL_CERRADA"
    assert res_snap["jacobian"]["is_spiral_focus"] is True

    # Invertir orientación (horaria) -> L_z < 0
    X_cw = np.column_stack((np.cos(t), -np.sin(t)))
    V_cw = np.column_stack((-np.sin(t), -np.cos(t)))
    res_cw = evaluate_2d_topology_via_bridge(X_cw, V_cw, mode="snapshot")
    assert res_cw["lz_mean"] < -0.90
    assert res_cw["orientation"] == "CW_Y_LEADS_X"

    # Si KineTopus vivo coincide con el pin actual, comprobar paridad numérica exacta y cero .pyc nuevos
    live_qe = DEFAULT_KINETOPUS_ROOT / "src" / "quant_engine"
    if live_qe.exists():
        try:
            verify_source_dir_hashes(live_qe)
            live_matches = True
        except EngineDriftError:
            live_matches = False
        if live_matches:
            mtimes_before = {f: (live_qe / f).stat().st_mtime_ns for f in PINNED_SHA256}
            res_live = evaluate_2d_topology_via_bridge(X, V, mode="strict_live")
            mtimes_after = {f: (live_qe / f).stat().st_mtime_ns for f in PINNED_SHA256}
            assert mtimes_before == mtimes_after
            assert abs(res_live["lz_mean"] - res_snap["lz_mean"]) < 1e-12
            assert abs(res_live["sampson_residual"] - res_snap["sampson_residual"]) < 1e-12
