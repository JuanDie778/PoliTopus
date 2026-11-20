"""Adaptador de solo lectura hacia `TopologyDiagnostics` de `KineTopus Engine` (`Q1 = A`).

Garantías de aislamiento y reproducibilidad:
  1. Cero escritura sobre `KineTopus Engine` (`sys.dont_write_bytecode = True` durante la carga,
     sin añadir `KineTopus Engine` de forma permanente a `sys.path`).
  2. Verificación criptográfica SHA-256 (`PINNED_SHA256`) tanto sobre el motor vivo como sobre
     la copia byte-exacta en `politopus/_engine_snapshot/`.
  3. Carga aislada mediante `importlib.util.spec_from_file_location` y paquetes sintéticos
     efímeros en `sys.modules` para NO ejecutar `src/quant_engine/__init__.py` (que arrastraría
     `pysindy`, `sklearn` y `yfinance`).
  4. Adaptación explícita de convención de ejes: KineTopus usa `(V, r)` con `L_z = V*r_dot - r*V_dot`;
     este puente mapea `V <- X` (eje 0) y `r <- Y` (eje 1) para obtener `L_z = X*Y_dot - Y*X_dot`
     estándar (rotación antihoraria `> 0`) pasando SIEMPRE derivadas continuas explícitas.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Dict, Optional, Tuple

import numpy as np

DEFAULT_KINETOPUS_ROOT = Path(
    os.environ.get("KINETOPUS_ENGINE_PATH", r"C:\Users\ussaa\Documents\KineTopus Engine")
)
SNAPSHOT_DIR = Path(__file__).resolve().parent / "_engine_snapshot"

PINNED_SHA256: Dict[str, str] = {
    "topology.py": "30f5817b22277486460c93ba8e1917151f7786aa67298838d368fe7bfbba4210",
    "blender.py": "f86e59e7a226a8a56685307d07e27a71588250063166ffc64741b2055e240014",
    "nervous.py": "76a64c695e12393bc77c83174b7bf47d1dcb82e7cfdc477714103f01ccbf171b",
}


class EngineDriftError(RuntimeError):
    """Se dispara cuando los archivos anclados de KineTopus difieren del SHA-256 sellado."""


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_source_dir_hashes(base_dir: Path) -> Dict[str, str]:
    """Verifica que `topology.py`, `blender.py` y `nervous.py` coincidan exactamente con `PINNED_SHA256`."""
    observed: Dict[str, str] = {}
    for fname, expected in PINNED_SHA256.items():
        fpath = base_dir / fname
        if not fpath.is_file():
            raise EngineDriftError(f"Archivo requerido ausente en '{base_dir}': '{fname}'.")
        actual = _sha256_file(fpath)
        observed[fname] = actual
        if actual != expected:
            raise EngineDriftError(
                f"Deriva SHA-256 detectada en '{fpath}': esperado {expected[:12]}…, observado {actual[:12]}…."
            )
    return observed


def _load_isolated_topology_class(source_dir: Path) -> Any:
    """Importa `blender`, `nervous` y `topology` sin tocar disco ni contaminar `sys.modules`."""
    prev_bytecode = sys.dont_write_bytecode
    saved_src = sys.modules.get("src")
    saved_qe = sys.modules.get("src.quant_engine")
    saved_bl = sys.modules.get("src.quant_engine.blender")
    saved_nv = sys.modules.get("src.quant_engine.nervous")
    saved_tp = sys.modules.get("src.quant_engine.topology")

    sys.dont_write_bytecode = True
    try:
        pkg_src = ModuleType("src")
        pkg_src.__path__ = []
        pkg_qe = ModuleType("src.quant_engine")
        pkg_qe.__path__ = [str(source_dir)]
        sys.modules["src"] = pkg_src
        sys.modules["src.quant_engine"] = pkg_qe

        loaded: Dict[str, ModuleType] = {}
        for mod_short in ("blender", "nervous", "topology"):
            full_name = f"src.quant_engine.{mod_short}"
            file_path = source_dir / f"{mod_short}.py"
            spec = importlib.util.spec_from_file_location(full_name, str(file_path))
            if spec is None or spec.loader is None:
                raise EngineDriftError(f"No fue posible crear spec para '{file_path}'.")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[full_name] = mod
            spec.loader.exec_module(mod)
            loaded[mod_short] = mod

        return loaded["topology"].TopologyDiagnostics
    finally:
        sys.dont_write_bytecode = prev_bytecode
        for name, prev in (
            ("src.quant_engine.topology", saved_tp),
            ("src.quant_engine.nervous", saved_nv),
            ("src.quant_engine.blender", saved_bl),
            ("src.quant_engine", saved_qe),
            ("src", saved_src),
        ):
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


_CACHED_BRIDGE: Dict[Tuple[str, str], Tuple[Any, Dict[str, Any]]] = {}


def get_topology_diagnostics(
    *,
    mode: str = "auto",
    live_root: Optional[Path] = None,
    snapshot_dir: Optional[Path] = None,
) -> Tuple[Any, Dict[str, Any]]:
    """
    Obtiene `(TopologyDiagnostics, provenance_dict)` según `mode`:
      - `strict_live`: exige el repositorio vivo en `live_root / src / quant_engine` con SHA-256 exacto.
      - `snapshot`: carga desde `snapshot_dir` verificando `PINNED_SHA256`.
      - `auto` (por defecto `Q1 = A`): usa `live` si está presente e idéntico al pin; si `KineTopus Engine`
        no está disponible o evolucionó en otra sesión, conmuta limpiamente al `snapshot` sellado
        (garantizando reproducibilidad perpetua de Gate 2/3).
    """
    eff_live_root = (live_root or DEFAULT_KINETOPUS_ROOT).resolve()
    eff_live_qe = eff_live_root / "src" / "quant_engine"
    eff_snap = (snapshot_dir or SNAPSHOT_DIR).resolve()

    cache_key = (mode, f"{eff_live_qe}::{eff_snap}")
    if cache_key in _CACHED_BRIDGE:
        return _CACHED_BRIDGE[cache_key]

    if mode == "strict_live":
        hashes = verify_source_dir_hashes(eff_live_qe)
        cls_td = _load_isolated_topology_class(eff_live_qe)
        info = {"mode_used": "live_verified", "source_dir": str(eff_live_qe), "sha256": hashes}
    elif mode == "snapshot":
        hashes = verify_source_dir_hashes(eff_snap)
        cls_td = _load_isolated_topology_class(eff_snap)
        info = {"mode_used": "snapshot_verified", "source_dir": str(eff_snap), "sha256": hashes}
    elif mode == "auto":
        # Verificar siempre integridad del snapshot sellado primero
        snap_hashes = verify_source_dir_hashes(eff_snap)
        try:
            live_hashes = verify_source_dir_hashes(eff_live_qe)
            cls_td = _load_isolated_topology_class(eff_live_qe)
            info = {
                "mode_used": "live_verified",
                "source_dir": str(eff_live_qe),
                "sha256": live_hashes,
                "snapshot_verified": True,
            }
        except EngineDriftError as exc:
            cls_td = _load_isolated_topology_class(eff_snap)
            info = {
                "mode_used": "snapshot_fallback",
                "source_dir": str(eff_snap),
                "sha256": snap_hashes,
                "live_drift_reason": str(exc),
            }
    else:
        raise ValueError(f"Modo inválido en engine_bridge: '{mode}'. Use 'auto', 'strict_live' o 'snapshot'.")

    _CACHED_BRIDGE[cache_key] = (cls_td, info)
    return cls_td, info


def evaluate_2d_topology_via_bridge(
    X_plane: np.ndarray,
    dX_dt_plane: np.ndarray,
    *,
    mode: str = "auto",
) -> Dict[str, Any]:
    """
    Evalúa en `float64 C_CONTIGUOUS` el retrato de fases 2D `(X, Y)` y sus velocidades
    continuas `(dX/dt, dY/dt)` mediante `TopologyDiagnostics`:
      - Convención cartesiana estándar: `L_z = X_norm * dY_norm/dt - Y_norm * dX_norm/dt`
        (`> 0` antihoraria: `X` lidera a `Y`; `< 0` horaria: `Y` lidera a `X`).
      - Devuelve invariantes crudos de Fitzgibbon y del Jacobiano lineal `J_raw` sin aplicar
        etiquetas financieras de KineTopus.
    """
    xp = np.ascontiguousarray(X_plane, dtype=np.float64)
    vp = np.ascontiguousarray(dX_dt_plane, dtype=np.float64)
    if xp.ndim != 2 or xp.shape[1] != 2 or vp.shape != xp.shape:
        raise ValueError("evaluate_2d_topology_via_bridge exige X_plane y dX_dt_plane de forma (N, 2).")

    cls_td, bridge_info = get_topology_diagnostics(mode=mode)

    # KineTopus define L_z = V * r_dot - r * V_dot y atan2(r, V) => pasamos V <- X[:,0], r <- X[:,1]
    geom_raw = cls_td.compute_phase_geometry(
        r_smooth=np.ascontiguousarray(xp[:, 1], dtype=np.float64),
        v_smooth=np.ascontiguousarray(xp[:, 0], dtype=np.float64),
        r_dot=np.ascontiguousarray(vp[:, 1], dtype=np.float64),
        v_dot=np.ascontiguousarray(vp[:, 0], dtype=np.float64),
    )

    # Estandarizar canales por desviación típica antes de extraer J_raw para invariancia de unidades
    sx = max(float(np.std(xp[:, 0])), 1e-12)
    sy = max(float(np.std(xp[:, 1])), 1e-12)
    x_std = np.column_stack(((xp[:, 0] - float(np.mean(xp[:, 0]))) / sx, (xp[:, 1] - float(np.mean(xp[:, 1]))) / sy))
    v_std = np.column_stack((vp[:, 0] / sx, vp[:, 1] / sy))
    jac_raw = cls_td.extract_raw_jacobian(x_std, v_std, has_volume=True)

    lz_mean = float(geom_raw.get("lz_mean", 0.0))
    if lz_mean > 1e-6:
        orientation = "CCW_X_LEADS_Y"
    elif lz_mean < -1e-6:
        orientation = "CW_Y_LEADS_X"
    else:
        orientation = "NEUTRAL"

    return {
        "conic_type": str(geom_raw.get("conic_type", "DEGENERADO")),
        "discriminant_b2_4ac": float(geom_raw.get("discriminant_b2_4ac", 0.0)),
        "sampson_residual": float(geom_raw.get("sampson_residual", 1.0)),
        "eccentricity": float(geom_raw.get("eccentricity", 1.0)),
        "lz_mean": lz_mean,
        "lz_instant": float(geom_raw.get("lz_instant", 0.0)),
        "lz_persistence": float(geom_raw.get("lz_persistence", 0.5)),
        "winding_turns": float(geom_raw.get("winding_turns", 0.0)),
        "orientation": orientation,
        "jacobian": jac_raw,
        "bridge_mode": bridge_info["mode_used"],
    }
