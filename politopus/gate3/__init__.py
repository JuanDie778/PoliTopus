"""Subsistema `politopus.gate3` — Contraste Confirmatorio Ciego en Dos Etapas y Tres Cámaras (`v1.3.2`).

Preserva 100% intactos los 16 módulos matemáticos congelados de `politopus/*.py` (`R-G2-2`).
"""

from __future__ import annotations

from politopus.gate3.exceptions import (
    CausalClassViolationError,
    ChamberOrderViolationError,
    DerivativeGuardError,
    Gate3IntegrityError,
    IrregularGridError,
    IsolatedHoldoutSliceError,
    LookaheadLeakageError,
    MasterRunAlreadySealedError,
    PreregSealError,
    ReportProvenanceError,
    SawtoothDerivativeViolationError,
    ScopeLockViolationError,
    ZeroRetuningViolationError,
)

__version__ = "1.3.2"

__all__ = [
    "__version__",
    "CausalClassViolationError",
    "ChamberOrderViolationError",
    "DerivativeGuardError",
    "Gate3IntegrityError",
    "IrregularGridError",
    "IsolatedHoldoutSliceError",
    "LookaheadLeakageError",
    "MasterRunAlreadySealedError",
    "PreregSealError",
    "ReportProvenanceError",
    "SawtoothDerivativeViolationError",
    "ScopeLockViolationError",
    "ZeroRetuningViolationError",
]
