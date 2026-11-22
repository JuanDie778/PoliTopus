"""Jerarquía de excepciones y guardarraíles criptográficos de `Gate 3` (`v1.3.2`)."""

from __future__ import annotations

from politopus.planes import DerivativeGuardError
from politopus.runners.seal_prereg import PreregSealError
from politopus.seismograph import CausalClassViolationError
from politopus.surrogates import IrregularGridError


class Gate3IntegrityError(RuntimeError):
    """Error base de integridad metodológica, criptográfica o de secuencia en Gate 3."""


class ScopeLockViolationError(PermissionError):
    """Bloqueo físico duro cuando `--scope usa-only` intenta abrir países != USA, agregados o parquets."""


class ChamberOrderViolationError(Gate3IntegrityError):
    """Violación del diodo temporal unidireccional `3A -> 3B -> 3C`."""


class ZeroRetuningViolationError(Gate3IntegrityError):
    """Intento de alterar `Gate2Config` o cualquiera de los 16 módulos congelados en `politopus/`."""


class IsolatedHoldoutSliceError(Gate3IntegrityError):
    """Intento prohibido de evaluar `1996–2026` como recorte aislado de 30 años para `GLS/WSINDy/WWZ`."""


class LookaheadLeakageError(Gate3IntegrityError):
    """Fuga de información futura (`year_ref >= 1996`) hacia operadores prospectivos calibrados en `<= 1995`."""


class MasterRunAlreadySealedError(Gate3IntegrityError):
    """Bloqueo de corrida maestra única cuando `3a_execution_receipt.sha256` ya fue sellado."""


class ReportProvenanceError(Gate3IntegrityError):
    """Violación de procedencia numérica o de validación de fuentes/hipótesis rivales en informes 3A/3C."""


# Alias de compatibilidad exacta con §8.1 de `politopus.planes`
SawtoothDerivativeViolationError = DerivativeGuardError

__all__ = [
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
