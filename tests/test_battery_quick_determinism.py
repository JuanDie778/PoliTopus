"""Prueba de determinismo exacto bit a bit entre corridas secuenciales y multiproceso (`SeedSequence`)."""

from __future__ import annotations

import functools
import json

from oracles.battery import run_oracle_battery
from oracles.sampling import default_six_archetypes
from politopus.config import Gate2Config
from politopus.pipeline import analyze_oracle_panel, analyze_oracle_sample


def test_oracle_battery_single_vs_multiprocess_exact_hash_parity() -> None:
    designs = default_six_archetypes()[:2]
    cfg = Gate2Config(
        gls_n_surrogates=29,
        chirality_n_surrogates=29,
        extremes_n_surrogates=29,
        kuramoto_n_surrogates=29,
        esindy_n_bags=15,
    )
    s_fn = functools.partial(analyze_oracle_sample, cfg=cfg)
    p_fn = functools.partial(analyze_oracle_panel, cfg=cfg)

    r_seq = run_oracle_battery(
        designs,
        s_fn,
        p_fn,
        n_replicates=8,
        regimes=("GSJS",),
        master_seed=20261120,
        include_irt_stress=False,
        include_frontier=False,
        n_workers=1,
    )
    r_par = run_oracle_battery(
        designs,
        s_fn,
        p_fn,
        n_replicates=8,
        regimes=("GSJS",),
        master_seed=20261120,
        include_irt_stress=False,
        include_frontier=False,
        n_workers=2,
    )

    j_seq = json.dumps(r_seq, sort_keys=True)
    j_par = json.dumps(r_par, sort_keys=True)
    assert j_seq == j_par
