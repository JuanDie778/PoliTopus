"""Jerarquía canónica de excepciones del runner confirmatorio Física B `v3.0` (`RT-V3-01..RT-V3-14`)."""

from __future__ import annotations

from scripts.physics_b_v3_panel import (
    ConstructValidityErrorV3,
    SignMultiplicationBannedError,
    StratificationGuardError,
)


class PreregV3SealError(RuntimeError):
    """Bloqueo (`RT-V3-01`/`RT-V3-02`): sello `PREREGISTRO_v3.0_PHYSICS_B.json` ausente, borrador, alterado o sin confirmación humana."""


class ZeroRetuningV3ViolationError(PreregV3SealError):
    """Bloqueo (`RT-V3-02`): deriva de código (>= 1 byte) o de parámetros congelados respecto al prerregistro `v3.0` sellado."""


class OracleV3FPRViolationError(PreregV3SealError):
    """Bloqueo (`RT-V3-11`): artefacto de calibración `1,000`-MC incumple `FPR <= 0.035`, `Power >= 0.85`, `n_mc >= 1000` o ceguera."""


class MasterRunV3AlreadySealedError(RuntimeError):
    """Bloqueo (`RT-V3-03`): prohibido re-ejecutar Cámara `3A v3.0` sobre un directorio ya sellado (disparo único)."""


class SandboxContaminationErrorV3(PermissionError):
    """Bloqueo (`RT-V3-04`): infiltración de países del sandbox `{ESP, GBR, NOR, USA}` o fuera de `VIRGIN_44_ISO3`."""


class VirginVaultQuarantineError(PermissionError):
    """Bloqueo de bóveda virgen: acceso prohibido sin sello verificado, modo no confirmatorio o archivo fuera de contrato."""


class ReportV3IntegrityError(RuntimeError):
    """Bloqueo al compilar `INFORME_STAGE3_PHYSICS_B.md`: sello `.sha256` de Cámara `3A` ausente o adulterado."""


__all__ = [
    "ConstructValidityErrorV3",
    "MasterRunV3AlreadySealedError",
    "OracleV3FPRViolationError",
    "PreregV3SealError",
    "ReportV3IntegrityError",
    "SandboxContaminationErrorV3",
    "SignMultiplicationBannedError",
    "StratificationGuardError",
    "VirginVaultQuarantineError",
    "ZeroRetuningV3ViolationError",
]
