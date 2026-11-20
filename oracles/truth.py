"""Contratos inmutables de verdad analítica y muestras sintéticas en float64 C_CONTIGUOUS.

Este paquete (`oracles/`) es 100% sintético: cero lectura/escritura de disco y cero
dependencia de `etl` o `politopus`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional, Tuple

import numpy as np


def ensure_f64_c(arr: Any) -> np.ndarray:
    """Garantiza `np.ndarray` con `dtype=np.float64` y memoria `C_CONTIGUOUS`."""
    out = np.ascontiguousarray(arr, dtype=np.float64)
    if out.dtype != np.float64 or not out.flags["C_CONTIGUOUS"]:
        raise TypeError("Violación de invariante numérico: se exige float64 C_CONTIGUOUS.")
    return out


@dataclass(frozen=True)
class GridDesign:
    """Diseño representativo de malla temporal `t_years` y escala adimensional de ruido."""

    design_id: str
    family_archetype: str
    clock_type: str
    t_years: np.ndarray
    eta_opt_by_ch: Tuple[float, float]
    eta_pes_by_ch: Tuple[float, float]
    pair_mode: str = "ideology_polarization"
    source_note: str = ""

    def __post_init__(self) -> None:
        t = ensure_f64_c(self.t_years)
        if t.ndim != 1 or t.size < 6:
            raise ValueError(f"GridDesign '{self.design_id}' requiere 1D con N >= 6.")
        if bool(np.any(np.diff(t) <= 0.0)):
            raise ValueError(f"GridDesign '{self.design_id}' requiere t_years estrictamente creciente.")
        object.__setattr__(self, "t_years", t)

    @property
    def n_obs(self) -> int:
        return int(self.t_years.size)

    @property
    def span_yr(self) -> float:
        return float(self.t_years[-1] - self.t_years[0])

    @property
    def mean_dt_yr(self) -> float:
        return float(np.mean(np.diff(self.t_years)))

    @property
    def cv_dt(self) -> float:
        dt = np.diff(self.t_years)
        m = float(np.mean(dt))
        return float(np.std(dt) / m) if m > 1e-12 else 0.0

    def to_summary_dict(self) -> Dict[str, Any]:
        return {
            "design_id": self.design_id,
            "family_archetype": self.family_archetype,
            "clock_type": self.clock_type,
            "n_obs": self.n_obs,
            "span_yr": round(self.span_yr, 4),
            "mean_dt_yr": round(self.mean_dt_yr, 4),
            "cv_dt": round(self.cv_dt, 4),
            "eta_opt_by_ch": [round(float(v), 5) for v in self.eta_opt_by_ch],
            "eta_pes_by_ch": [round(float(v), 5) for v in self.eta_pes_by_ch],
            "pair_mode": self.pair_mode,
            "source_note": self.source_note,
        }


@dataclass(frozen=True)
class AnalyticalTruth:
    """Verdad analítica conocida del generador sintético."""

    oracle_id: str
    is_null: bool
    has_true_cycle: bool
    has_true_chirality: bool = False
    has_true_horseshoe: bool = False
    has_true_sync: bool = False
    has_period_drift: bool = False
    has_regime_break: bool = False
    true_period_yr: Optional[float] = None
    true_period_end_yr: Optional[float] = None
    true_damping_ratio: Optional[float] = None
    true_eigenvalues_real: Tuple[float, ...] = ()
    true_eigenvalues_imag: Tuple[float, ...] = ()
    true_lz_sign: int = 0
    true_horseshoe_kappa: float = 0.0
    true_kuramoto_k: float = 0.0
    pair_mode: str = "conjugate_2d"
    bounded_support: Optional[Tuple[float, float]] = None
    notes: str = ""
    extra: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class OracleSample:
    """Realización bivariada individual muestreada exactamente sobre `t_years`."""

    oracle_id: str
    design_id: str
    noise_regime: str
    t_years: np.ndarray
    X_clean: np.ndarray
    X_obs: np.ndarray
    se_obs: np.ndarray
    truth: AnalyticalTruth
    spell_slices: Tuple[Tuple[int, int], ...] = ()

    def __post_init__(self) -> None:
        t = ensure_f64_c(self.t_years)
        xc = ensure_f64_c(self.X_clean)
        xo = ensure_f64_c(self.X_obs)
        se = ensure_f64_c(self.se_obs)
        n = t.size
        if xc.shape != (n, 2) or xo.shape != (n, 2) or se.shape != (n, 2):
            raise ValueError("OracleSample requiere arrays (N, 2) alineados con t_years (N,).")
        object.__setattr__(self, "t_years", t)
        object.__setattr__(self, "X_clean", xc)
        object.__setattr__(self, "X_obs", xo)
        object.__setattr__(self, "se_obs", se)
        if not self.spell_slices:
            object.__setattr__(self, "spell_slices", ((0, n),))


@dataclass(frozen=True)
class OraclePanelSample:
    """Realización multi-país `(M, N, 2)` sobre malla común para pruebas de sincronización `R(t)`."""

    oracle_id: str
    design_id: str
    noise_regime: str
    t_years: np.ndarray
    X_panel_clean: np.ndarray
    X_panel_obs: np.ndarray
    exog_shock_flag: np.ndarray
    truth: AnalyticalTruth

    def __post_init__(self) -> None:
        t = ensure_f64_c(self.t_years)
        xc = ensure_f64_c(self.X_panel_clean)
        xo = ensure_f64_c(self.X_panel_obs)
        sh = np.ascontiguousarray(self.exog_shock_flag, dtype=np.uint8)
        if xc.ndim != 3 or xo.shape != xc.shape or xc.shape[1] != t.size or xc.shape[2] != 2:
            raise ValueError("OraclePanelSample requiere X_panel de forma (M, N, 2).")
        if sh.shape != (t.size,):
            raise ValueError("exog_shock_flag requiere forma (N,).")
        object.__setattr__(self, "t_years", t)
        object.__setattr__(self, "X_panel_clean", xc)
        object.__setattr__(self, "X_panel_obs", xo)
        object.__setattr__(self, "exog_shock_flag", sh)
