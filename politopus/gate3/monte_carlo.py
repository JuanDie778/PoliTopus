"""Protocolo Monte Carlo secuencial exacto de dos etapas Besag-Clifford (`D2 = A`).

Garantía matemática exacta de super-uniformidad:
  - Etapa 1 (`stage_idx = 1`): ejecuta `b_base = 999` subrogados -> `p_1 = (1 + c_1) / 1000`.
  - Si `p_1 > escalation_p_threshold` (`0.05`, es decir `c_1 >= 50`), se detiene y devuelve `p_BC = p_1`.
  - Si `p_1 <= 0.05` (`c_1 <= 49`), ejecuta un lote limpio e independiente `b_max = 4,999` con
    `stage_idx = 2` -> `p_BC = p_2 = (1 + c_2) / 5000 >= 0.0002`.
  - Bajo H_0, `{p_BC <= u} = {p_1 <= 0.05} cap {p_2 <= u} subseteq {p_2 <= u}` para todo `u in (0, 0.05]`,
    de modo que `P_H0(p_BC <= u) <= P_H0(p_2 <= u) <= floor(5000*u)/5000 <= u`.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Any, Callable, Dict, Mapping

import numpy as np


@dataclass(frozen=True)
class BesagCliffordResult:
    p_bc: float
    p_stage1: float
    p_stage2: float | None
    escalated: bool
    b_stage1: int
    b_stage2: int
    seed_u64: int
    payload: Dict[str, Any]


def stateless_stage_rng(
    master_seed: int,
    spell_id: str,
    noise_regime: str,
    test_id: str,
    stage_idx: int,
) -> tuple[np.random.Generator, int]:
    """Deriva un flujo `SeedSequence` 100% determinista e independiente del orden/número de hilos."""
    key_bytes = f"{spell_id}|{noise_regime}|{test_id}".encode("utf-8")
    u64 = int.from_bytes(hashlib.blake2b(key_bytes, digest_size=8).digest(), "little")
    seq = np.random.SeedSequence([int(master_seed), int(u64), int(stage_idx)])
    return np.random.default_rng(seq), u64


def resolve_mc_params(
    prereg: Mapping[str, Any],
    *,
    b_base_override: int | None = None,
    b_max_override: int | None = None,
) -> tuple[int, int, float]:
    mc = prereg.get("gate3_analysis_plan", {}).get("monte_carlo_protocol", {})
    b_base = int(b_base_override if b_base_override is not None else mc.get("b_base", 999))
    b_max = int(b_max_override if b_max_override is not None else mc.get("b_max", 4999))
    esc_thr = float(mc.get("escalation_p_threshold", 0.05))
    return b_base, b_max, esc_thr


def run_besag_clifford_two_stage(
    *,
    master_seed: int,
    spell_id: str,
    noise_regime: str,
    test_id: str,
    b_base: int = 999,
    b_max: int = 4999,
    escalation_p_threshold: float = 0.05,
    eval_fn: Callable[[int, np.random.Generator], tuple[float, Dict[str, Any]]],
) -> BesagCliffordResult:
    """
    Ejecuta cualquier funcional Monte Carlo `eval_fn(n_surrogates, rng) -> (p_val, payload)`
    bajo el contrato exacto de dos etapas Besag-Clifford.
    """
    rng1, u64 = stateless_stage_rng(master_seed, spell_id, noise_regime, test_id, stage_idx=1)
    p1_raw, payload1 = eval_fn(int(b_base), rng1)
    p1 = float(np.clip(p1_raw, 1.0 / float(b_base + 1), 1.0))

    if p1 > float(escalation_p_threshold) + 1e-12 or int(b_max) <= int(b_base):
        out_payload = dict(payload1)
        out_payload["mc_escalated"] = False
        out_payload["mc_b_used"] = int(b_base)
        out_payload["p_stage1"] = round(p1, 6)
        out_payload["p_bc"] = round(p1, 6)
        return BesagCliffordResult(
            p_bc=p1,
            p_stage1=p1,
            p_stage2=None,
            escalated=False,
            b_stage1=int(b_base),
            b_stage2=0,
            seed_u64=u64,
            payload=out_payload,
        )

    rng2, _ = stateless_stage_rng(master_seed, spell_id, noise_regime, test_id, stage_idx=2)
    p2_raw, payload2 = eval_fn(int(b_max), rng2)
    p2 = float(np.clip(p2_raw, 1.0 / float(b_max + 1), 1.0))

    out_payload = dict(payload2)
    out_payload["mc_escalated"] = True
    out_payload["mc_b_used"] = int(b_max)
    out_payload["p_stage1"] = round(p1, 6)
    out_payload["p_stage2"] = round(p2, 6)
    out_payload["p_bc"] = round(p2, 6)
    return BesagCliffordResult(
        p_bc=p2,
        p_stage1=p1,
        p_stage2=p2,
        escalated=True,
        b_stage1=int(b_base),
        b_stage2=int(b_max),
        seed_u64=u64,
        payload=out_payload,
    )
