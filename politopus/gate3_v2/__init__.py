"""Paquete aditivo confirmatorio `Gate 3 v2.0` (`Stage 2: Global 47 Countries`, `v2.0.3`).

Preserva 100 % intactos `politopus/gate3/` (`Stage 1 USA`) y los `20` módulos matemáticos congelados.
"""

from __future__ import annotations

from politopus.gate3_v2.contracts_v2 import (
    EXPECTED_SCHEMA_VERSION_V2,
    Gate3V2Contracts,
    load_gate3_v2_contracts,
    resolve_ead_smoothed_sensitivity_spec,
    resolve_primary_plane_spec_for_gate3_v2,
)
from politopus.gate3_v2.exceptions_v2 import (
    CausalClassViolationError,
    ChamberOrderViolationError,
    ConstructValidityViolationError,
    DerivativeGuardError,
    FDRHygieneViolationError,
    Gate3V2IntegrityError,
    IrregularGridError,
    IsolatedHoldoutSliceError,
    LookaheadLeakageError,
    MasterRunAlreadySealedError,
    OnePrimaryClockPerCountryError,
    OracleFPRViolationError,
    ParityMismatchError,
    PostStage1BenchmarkContaminationError,
    PreregSealError,
    PreregWaveNotReadyError,
    QuarantineViolationError,
    ReportProvenanceError,
    S2OOSQuarantineLeakError,
    ScopeLockViolationError,
    UnempRegimeConcatenationError,
    ZeroRetuningViolationError,
)
from politopus.gate3_v2.preflight_v2 import PreflightV2Context, run_gate3_v2_preflight
from politopus.gate3_v2.redteam_v2 import run_gate3_v2_redteam, verify_gate3_v2_ast_isolation
from politopus.gate3_v2.seal_prereg_v2 import (
    FROZEN_ENGINE_MODULES_V20,
    build_preregistro_v20_payload,
    seal_preregistro_v20,
    verify_preregistro_v20_seal,
)

__version__ = "2.0.3"

__all__ = [
    "EXPECTED_SCHEMA_VERSION_V2",
    "FROZEN_ENGINE_MODULES_V20",
    "CausalClassViolationError",
    "ChamberOrderViolationError",
    "ConstructValidityViolationError",
    "DerivativeGuardError",
    "FDRHygieneViolationError",
    "Gate3V2Contracts",
    "Gate3V2IntegrityError",
    "IrregularGridError",
    "IsolatedHoldoutSliceError",
    "LookaheadLeakageError",
    "MasterRunAlreadySealedError",
    "OnePrimaryClockPerCountryError",
    "OracleFPRViolationError",
    "ParityMismatchError",
    "PostStage1BenchmarkContaminationError",
    "PreflightV2Context",
    "PreregSealError",
    "PreregWaveNotReadyError",
    "QuarantineViolationError",
    "ReportProvenanceError",
    "S2OOSQuarantineLeakError",
    "ScopeLockViolationError",
    "UnempRegimeConcatenationError",
    "ZeroRetuningViolationError",
    "__version__",
    "build_preregistro_v20_payload",
    "load_gate3_v2_contracts",
    "resolve_ead_smoothed_sensitivity_spec",
    "resolve_primary_plane_spec_for_gate3_v2",
    "run_gate3_v2_preflight",
    "run_gate3_v2_redteam",
    "seal_preregistro_v20",
    "verify_gate3_v2_ast_isolation",
    "verify_preregistro_v20_seal",
]
