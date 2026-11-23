"""Jerarquía canónica de excepciones de `Gate 3 v2.0` (`G3-V2-RT1..G3-V2-RT18`)."""

from __future__ import annotations

from politopus.data_access import QuarantineViolationError
from politopus.gate3.exceptions import (
    ChamberOrderViolationError,
    Gate3IntegrityError,
    IrregularGridError,
    IsolatedHoldoutSliceError,
    LookaheadLeakageError,
    MasterRunAlreadySealedError,
    ReportProvenanceError,
    ScopeLockViolationError,
    ZeroRetuningViolationError,
)
from politopus.panel_fe_v2 import ConstructValidityViolationError
from politopus.planes import DerivativeGuardError
from politopus.planes_v2 import ParityMismatchError
from politopus.runners.run_gate2_v20 import S2OOSQuarantineLeakError
from politopus.runners.seal_prereg import PreregSealError
from politopus.seismograph import CausalClassViolationError
from politopus.sync_v2 import UnempRegimeConcatenationError

Gate3V2IntegrityError = Gate3IntegrityError


class PreregWaveNotReadyError(PreregSealError):
    """Bloqueo (`G3-V2-RT3`) al intentar `--seal-prereg-v2` sin `wave == 'v2.0b_marpor'` ni override explícito."""


class OracleFPRViolationError(PreregSealError):
    """Bloqueo (`G3-V2-RT3`) cuando algún nulo obligatorio (`N11`, nulos de panel) supera `FPR > 0.050`."""


class FDRHygieneViolationError(Gate3V2IntegrityError):
    """Bloqueo (`G3-V2-RT11`) contra múltiples relojes/país en `F1` o familias prohibidas en `F1`/`F2`/`F3`."""


OnePrimaryClockPerCountryError = FDRHygieneViolationError


class PostStage1BenchmarkContaminationError(PermissionError):
    """Bloqueo (`G3-V2-RT10`) si `USA` (`BENCHMARK_CALIBRADO_POST_STAGE1`) entra en los pools `BH-FDR` de `Stage 2`."""


__all__ = [
    "CausalClassViolationError",
    "ChamberOrderViolationError",
    "ConstructValidityViolationError",
    "DerivativeGuardError",
    "FDRHygieneViolationError",
    "Gate3IntegrityError",
    "Gate3V2IntegrityError",
    "IrregularGridError",
    "IsolatedHoldoutSliceError",
    "LookaheadLeakageError",
    "MasterRunAlreadySealedError",
    "OnePrimaryClockPerCountryError",
    "OracleFPRViolationError",
    "ParityMismatchError",
    "PostStage1BenchmarkContaminationError",
    "PreregSealError",
    "PreregWaveNotReadyError",
    "QuarantineViolationError",
    "ReportProvenanceError",
    "S2OOSQuarantineLeakError",
    "ScopeLockViolationError",
    "UnempRegimeConcatenationError",
    "ZeroRetuningViolationError",
]
