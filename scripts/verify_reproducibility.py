"""Verificador integral 1-clic de reproducibilidad, sellos SHA-256, convergencia 4-way y determinismo (`W2-C`).

Opera estrictamente en `1` hilo (`BLAS=1`) y con ceguera absoluta (`s2_oos_files_opened_count == 0`,
`0` archivos `.npz` o `.parquet` abiertos).

Valida en una única ejecución:
  1. Integridad `SHA-256` de `docs/DATA_QUALITY_SPEC.md` (`v1.2`), `docs/DATA_QUALITY_SPEC_v2.0.md`,
     `docs/PREREGISTRO_v1.2_USA.json`, `data/canonical/splits_manifest.json`,
     `data/canonical/splits_manifest_v2_0.json`, `Manifiesto.md` y los `20` módulos congelados
     (`16` `v1.2` + `4` `v2.0`).
  2. Convergencia `4-way` `v2.0.3` (`0` discrepancias entre `Auditor`, `Gate 3`, `planes_v2` y `registry_v2`).
  3. Determinismo bit a bit entre subprocesos con distinto `PYTHONHASHSEED` (`1` vs `42`) ejecutando
     un mini-pipeline sintético `chamber_3a_v2` + `build_secondary_corroboration_summary_v2` +
     `oracles/positives_v2` (`P2, P5, P6, P7, P8`) y exigiendo igualdad exacta `SHA-256`.
  4. Confirmación explícita de `PREREGISTRO_v2.0_GLOBAL.json == False`,
     `reports/gate3_stage2_global == False` y `s2_oos_files_opened_count == 0`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

for _blas_var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_blas_var, "1")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np

from etl.core.registry_v2 import V20_FAMILY_CONTRACT_META, V20_TENSOR_FAMILIES
from oracles.positives_v2 import (
    generate_p2_thermostat_v2_scaled,
    generate_p5_critical_slowing_down,
    generate_p6_kuramoto_wdi_coupled,
    generate_p7_cloglog_era_acceleration,
    generate_p8_panel_horseshoe_regimes,
)
from oracles.sampling import default_twelve_archetypes_v12
from oracles.sampling_v2 import default_v20_archetypes
from politopus.config import Gate2Config
from politopus.data_access import PoliTensorND
from politopus.gate3.monte_carlo import stateless_stage_rng
from politopus.gate3_v2 import (
    FROZEN_ENGINE_MODULES_V20,
    load_gate3_v2_contracts,
    run_gate3_v2_preflight,
)
from politopus.gate3_v2.chamber_3a_v2 import run_chamber_3a_v2
from politopus.gate3_v2.manifesto_q1_v2 import build_secondary_corroboration_summary_v2
from politopus.gate3_v2.redteam_v2 import _make_synth_ead_5ch_tensor, _make_synth_gbr_mood_tensor
from politopus.gate3_v2.vault_loader_v2 import LoadedStage2VaultBundle, VaultAccessAuditV2
from politopus.io_utils import sha256_bytes, sha256_file
from politopus.planes_v2 import PLANE_REGISTRY_V20_BY_FAMILY, plane_registry_v20_sha256

SEALED_ARTIFACT_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("docs/DATA_QUALITY_SPEC.md", "docs/DATA_QUALITY_SPEC_v1.2.sha256"),
    ("docs/DATA_QUALITY_SPEC_v2.0.md", "docs/DATA_QUALITY_SPEC_v2.0.sha256"),
    ("docs/PREREGISTRO_v1.2_USA.json", "docs/PREREGISTRO_v1.2_USA.sha256"),
    ("data/canonical/splits_manifest.json", "data/canonical/splits_manifest.sha256"),
    ("data/canonical/splits_manifest_v2_0.json", "data/canonical/splits_manifest_v2_0.sha256"),
)


class Level1ReadTracker:
    """Rastrea archivos leídos y garantiza 0 aperturas de .npz o .parquet S2_OOS."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.s2_oos_files_opened_count: int = 0

    def read_json(self, relpath: str) -> Dict[str, Any]:
        norm = Path(relpath).as_posix()
        if norm.endswith((".npz", ".parquet")):
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Apertura prohibida de tensor/parquet: {norm}")
        return json.loads((self.root / norm).read_text(encoding="utf-8"))

    def sha256_checked(self, relpath: str) -> str:
        norm = Path(relpath).as_posix()
        if norm.endswith((".npz", ".parquet")):
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Apertura prohibida de tensor/parquet: {norm}")
        return sha256_file(self.root / norm).lower()


# ---------------------------------------------------------------------------
# 1. Verificación de Sellos Criptográficos y 20 Módulos Congelados
# ---------------------------------------------------------------------------


def verify_cryptographic_seals_and_frozen_modules(
    project_root: Path,
    tracker: Level1ReadTracker,
) -> Dict[str, Any]:
    seal_results: Dict[str, Dict[str, Any]] = {}
    for target_rel, sha_rel in SEALED_ARTIFACT_PAIRS:
        t_path = project_root / target_rel
        s_path = project_root / sha_rel
        if not t_path.is_file() or not s_path.is_file():
            raise AssertionError(f"Falta archivo sellado o .sha256: {target_rel} / {sha_rel}")
        actual = tracker.sha256_checked(target_rel)
        expected = s_path.read_text(encoding="utf-8").strip().split()[0].lower()
        if actual != expected:
            raise AssertionError(f"Descalce SHA-256 en {target_rel}: {actual} != {expected}")
        seal_results[target_rel] = {"sha256": actual, "verified": True}

    prereg_v12 = tracker.read_json("docs/PREREGISTRO_v1.2_USA.json")
    gate2_cal = tracker.read_json("reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json")
    gate3_con = tracker.read_json("reports/gate3_design/v2_0/gate3_contracts_v2_0.json")

    manifesto_actual = tracker.sha256_checked("Manifiesto.md")
    manifesto_expected = str(gate3_con["constitutional_anchor"]["manifesto_sha256"]).lower()
    if manifesto_actual != manifesto_expected:
        raise AssertionError(f"Descalce SHA-256 en Manifiesto.md: {manifesto_actual} != {manifesto_expected}")
    seal_results["Manifiesto.md"] = {"sha256": manifesto_actual, "verified": True}

    pinned_16 = prereg_v12["anchors"]["frozen_engine_sha256"]
    pinned_4_g2 = gate2_cal["additive_v20_engine_sha256"]
    pinned_4_g3 = gate3_con["gate1_v2_0a_and_gate2_v2_0_verified_anchors"]["additive_v20_engine_sha256"]
    if pinned_4_g2 != pinned_4_g3:
        raise AssertionError("Descalce de hashes de los 4 módulos v2.0 entre Gate 2 y Gate 3.")

    if len(FROZEN_ENGINE_MODULES_V20) != 20:
        raise AssertionError(f"Se esperaban 20 módulos congelados, hallados {len(FROZEN_ENGINE_MODULES_V20)}")

    module_hashes: Dict[str, str] = {}
    for rel_mod in FROZEN_ENGINE_MODULES_V20:
        h_live = tracker.sha256_checked(rel_mod)
        if rel_mod in pinned_16:
            exp_h = str(pinned_16[rel_mod]).lower()
        elif rel_mod in pinned_4_g2:
            exp_h = str(pinned_4_g2[rel_mod]).lower()
        else:
            raise AssertionError(f"Módulo congelado '{rel_mod}' sin ancla criptográfica registrada.")
        if h_live != exp_h:
            raise AssertionError(f"Deriva detectada en módulo congelado '{rel_mod}': {h_live} != {exp_h}")
        module_hashes[rel_mod] = h_live

    return {
        "sealed_documents_verified": len(seal_results),
        "frozen_v12_modules_verified": len(pinned_16),
        "frozen_v20_additive_modules_verified": len(pinned_4_g2),
        "total_frozen_modules_verified": len(module_hashes),
        "seals": seal_results,
    }


# ---------------------------------------------------------------------------
# 2. Convergencia 4-Way v2.0.3 (Auditor, Gate 3, planes_v2, registry_v2)
# ---------------------------------------------------------------------------


def verify_four_way_v203_convergence(
    project_root: Path,
    tracker: Level1ReadTracker,
) -> Dict[str, Any]:
    auditor_json = tracker.read_json("reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json")
    gate3_json = tracker.read_json("reports/gate3_design/v2_0/gate3_contracts_v2_0.json")
    gate2_json = tracker.read_json("reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json")

    discrepancies: List[str] = []

    if auditor_json.get("contract_version") != "v2.0.3":
        discrepancies.append(f"Auditor contract_version={auditor_json.get('contract_version')} != 'v2.0.3'")
    if gate3_json.get("schema_version") != "gate3_contracts_v2.0.3":
        discrepancies.append(f"Gate 3 schema_version={gate3_json.get('schema_version')} != 'gate3_contracts_v2.0.3'")

    aud_by_fam = {
        str(item["family_id"]): item for item in auditor_json.get("v2_0_tensor_families_and_panels", [])
    }
    g3_by_fam = {str(k): v for k, v in gate3_json.get("family_contracts_v2_0", {}).items()}
    planes_by_fam = dict(PLANE_REGISTRY_V20_BY_FAMILY)
    reg_primary_fams = {
        k: v
        for k, v in V20_TENSOR_FAMILIES.items()
        if k not in {"VPARTY_CABINET_SUPPLY", "VPARTY_POLES"}
    }

    fam_sets = {
        "auditor": set(aud_by_fam.keys()),
        "gate3": set(g3_by_fam.keys()),
        "planes_v2": set(planes_by_fam.keys()),
        "registry_v2": set(reg_primary_fams.keys()),
    }
    ref_fams = fam_sets["gate3"]
    if len(ref_fams) != 9:
        discrepancies.append(f"Se esperaban 9 familias primarias v2.0, halladas {len(ref_fams)}")
    for src_name, fset in fam_sets.items():
        if fset != ref_fams:
            discrepancies.append(f"Conjunto de familias en {src_name} ({sorted(fset)}) != {sorted(ref_fams)}")

    for fam in sorted(ref_fams):
        if not all(fam in d for d in (aud_by_fam, g3_by_fam, planes_by_fam, reg_primary_fams)):
            continue
        a_f = aud_by_fam[fam]
        g_f = g3_by_fam[fam]
        p_f = planes_by_fam[fam]
        r_f = reg_primary_fams[fam]
        rm_f = V20_FAMILY_CONTRACT_META[fam]

        # Canales completos (Auditor == Gate 3 == registry_v2)
        ch_aud = list(a_f.get("channels") or a_f.get("channel_names") or [])
        ch_g3 = list(g_f.get("channels", []))
        ch_reg = list(r_f.channel_names)
        if not (ch_aud == ch_g3 == ch_reg):
            discrepancies.append(f"{fam}: canales difieren ({ch_aud} vs {ch_g3} vs {ch_reg})")

        # Reloj nativo
        clk_aud = str(a_f.get("native_clock") or a_f.get("clock_type"))
        clk_g3 = str(g_f.get("native_clock"))
        clk_reg = str(r_f.clock)
        if not (clk_aud == clk_g3 == clk_reg):
            discrepancies.append(f"{fam}: clock difiere ({clk_aud} vs {clk_g3} vs {clk_reg})")

        # smoothing_causality 4-way
        sm_vals = (
            str(a_f.get("smoothing_causality")),
            str(g_f.get("smoothing_causality")),
            str(p_f.smoothing_causality),
            str(rm_f.smoothing_causality),
        )
        if len(set(sm_vals)) != 1:
            discrepancies.append(f"{fam}: smoothing_causality 4-way difiere {sm_vals}")

        # f1_prohibited (Auditor == Gate 3 == registry_v2)
        f1_vals = (bool(a_f.get("f1_prohibited")), bool(g_f.get("f1_prohibited")), bool(rm_f.f1_prohibited))
        if len(set(f1_vals)) != 1:
            discrepancies.append(f"{fam}: f1_prohibited difiere {f1_vals}")

        # q6_eligible (Gate 3 == registry_v2)
        if bool(g_f.get("q6_eligible")) != bool(rm_f.q6_eligible):
            discrepancies.append(
                f"{fam}: q6_eligible difiere Gate3={g_f.get('q6_eligible')} vs registry_v2={rm_f.q6_eligible}"
            )

        # Proyección 2D primaria, plane_id, pair_mode y paridades
        if str(g_f.get("plane_id")) != str(p_f.plane_id):
            discrepancies.append(f"{fam}: plane_id difiere Gate3={g_f.get('plane_id')} vs planes_v2={p_f.plane_id}")
        if list(g_f.get("primary_projection", [])) != list(p_f.constituent_channels()):
            discrepancies.append(
                f"{fam}: primary_projection difiere {g_f.get('primary_projection')} vs {p_f.constituent_channels()}"
            )
        if not (str(g_f.get("pair_mode")) == str(p_f.pair_mode) == str(rm_f.pair_mode)):
            discrepancies.append(
                f"{fam}: pair_mode difiere ({g_f.get('pair_mode')}, {p_f.pair_mode}, {rm_f.pair_mode})"
            )
        if list(g_f.get("channel_parities", [])) != list(rm_f.channel_parities):
            discrepancies.append(
                f"{fam}: channel_parities completas difieren Gate3={g_f.get('channel_parities')} vs registry_v2={rm_f.channel_parities}"
            )
        proj_idx = [ch_reg.index(c) for c in p_f.constituent_channels() if c in ch_reg]
        if len(proj_idx) == 2:
            reg_proj_par = [rm_f.channel_parities[i] for i in proj_idx]
            if reg_proj_par != list(p_f.channel_parities):
                discrepancies.append(
                    f"{fam}: paridades proyectadas difieren planes_v2={p_f.channel_parities} vs registry_v2={reg_proj_par}"
                )

    live_plane_sha = plane_registry_v20_sha256()
    g2_plane_sha = str(gate2_json.get("plane_registry_v20_sha256", ""))
    g3_plane_sha = str(
        gate3_json.get("gate1_v2_0a_and_gate2_v2_0_verified_anchors", {}).get("plane_registry_v20_sha256", "")
    )
    if not (live_plane_sha == g2_plane_sha == g3_plane_sha):
        discrepancies.append(
            f"plane_registry_v20_sha256 difiere: live={live_plane_sha[:12]}, G2={g2_plane_sha[:12]}, G3={g3_plane_sha[:12]}"
        )

    if discrepancies:
        raise AssertionError("Discrepancias en convergencia 4-way v2.0.3:\n" + "\n".join(discrepancies))

    return {
        "families_checked": len(ref_fams),
        "discrepancies_count": 0,
        "plane_registry_v20_sha256": live_plane_sha,
    }


# ---------------------------------------------------------------------------
# 3. Sonda Determinista en Subproceso (`PYTHONHASHSEED=1` vs `42`)
# ---------------------------------------------------------------------------


def _make_probe_marpor_tensor(iso: str) -> PoliTensorND:
    rng, _ = stateless_stage_rng(20261120, f"PROBE_MARPOR_{iso}", "GSJS", "W2C_PROBE", 1)
    yr = np.arange(1954, 2023, 4, dtype=np.int32)
    t = yr.astype(np.float64) + 0.45
    ph = 2.0 * np.pi * (t - 1954.0) / 18.0
    c0 = 16.0 * np.sin(ph) + rng.normal(0.0, 2.0, size=t.size)
    c1 = c0 + rng.normal(0.0, 1.0, size=t.size)
    c2 = 14.0 * np.cos(ph) + rng.normal(0.0, 1.5, size=t.size)
    c3 = 0.4 * np.cos(ph)
    c4 = 0.3 * np.cos(ph)
    X = np.ascontiguousarray(np.column_stack((c0, c1, c2, c3, c4)), dtype=np.float64)
    return PoliTensorND(
        tensor_id=f"{iso}_PROBE_MARPOR",
        relpath=f"probe/{iso}/MARPOR_CABINET_SUPPLY.npz",
        country_iso3=iso,
        family="MARPOR_CABINET_SUPPLY",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=(
            "composite_supply_rile",
            "cab_rile_weighted",
            "parl_rile_weighted",
            "cab_exp_stock_d3yr",
            "cab_exp_stock_d8yr",
        ),
        channel_causal_classes=("A", "A", "A", "A", "A"),
        channel_se_semantics=("none", "none", "none", "exact_count", "exact_count"),
        deterministic_counter=(False, False, False, False, False),
        wsindy_derivative_allowed=(True, True, True, True, True),
        t_years=t,
        year_ref=yr,
        X=X,
        X_raw=X.copy(),
        se=np.full_like(X, np.nan),
        exog_shock_flag=np.zeros(t.size, dtype=np.uint8),
        meta={
            "tensor_family": "MARPOR_CABINET_SUPPLY",
            "ideology_kind": "dynamic",
            "channel_parities": ["ODD", "ODD", "ODD", "ODD", "ODD"],
        },
    )


def _run_worker_determinism_probe() -> str:
    """Ejecuta en memoria/tmp_dir `chamber_3a_v2` + `secondary_corroboration` + `positives_v2` y devuelve JSON canónico."""
    cfg = Gate2Config()
    ctx = run_gate3_v2_preflight(REPO_ROOT, require_sealed_prereg=False)
    contracts = load_gate3_v2_contracts(REPO_ROOT)

    ead_esp = _make_synth_ead_5ch_tensor("ESP")
    ead_col = _make_synth_ead_5ch_tensor("COL")
    gbr_mood = _make_synth_gbr_mood_tensor()

    # 1. Secondary corroboration summary
    sec_summary = build_secondary_corroboration_summary_v2(
        tensors=[ead_esp, ead_col, gbr_mood],
        contracts=contracts,
        cfg=cfg,
        signed_approval_promoted_to_3a=False,
    )
    sec_sha = sha256_bytes(json.dumps(sec_summary, sort_keys=True, ensure_ascii=False).encode("utf-8"))

    # 2. Mini-pipeline completo chamber_3a_v2 (1 hilo)
    rng_ep, _ = stateless_stage_rng(cfg.master_seed, "PROBE_CAB_EP", "GSJS", "W2C", 1)
    cab_eps: List[Dict[str, Any]] = []
    for k in range(28):
        iso = ("ESP", "COL", "GBR", "POL")[k % 4]
        yr = 1978 + 2 * (k % 21)
        cab_eps.append(
            {
                "country_iso3": iso,
                "episode_id": f"PROBE_{iso}_{k}",
                "source_kind": "PARLGOV",
                "start_year": yr,
                "end_year": yr + 2,
                "episode_duration_yr": round(float(1.5 + 2.0 * rng_ep.random()), 5),
                "turnover_or_termination_event": int(k % 2 == 0),
                "era_post1996_flag": int(yr >= 1996),
                "enp_parliament_seats": round(float(2.4 + 1.5 * rng_ep.random()), 5),
                "minority_cabinet_flag": int(k % 3 == 0),
                "coalition_cabinet_flag": int(k % 2 == 1),
                "cabinet_ideology_bloc_sign": 1.0,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
            }
        )

    bundle = LoadedStage2VaultBundle(
        mode="w2c_determinism_probe",
        active_wave="v2.0b_marpor",
        virgin_47_rc_tensors=(
            _make_probe_marpor_tensor("ESP"),
            _make_probe_marpor_tensor("COL"),
            _make_probe_marpor_tensor("GBR"),
            _make_probe_marpor_tensor("POL"),
            ead_esp,
            ead_col,
            gbr_mood,
        ),
        virgin_47_r2_tensors=(),
        regional_aggregate_tensors=(),
        usa_benchmark_tensors=(_make_probe_marpor_tensor("USA"),),
        cabinet_episodes_records=tuple(cab_eps),
        wdi_controls_by_country={},
        audit=VaultAccessAuditV2(mode="w2c_determinism_probe"),
    )

    c3a_hashes: Dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="w2c_3a_probe_") as tmp_d:
        st_dir = Path(tmp_d) / "stage2"
        run_chamber_3a_v2(
            ctx,
            stage_root=st_dir,
            workers=1,
            vault_bundle_override=bundle,
            b_base_override=29,
            b_max_override=49,
        )
        for fname in (
            "3a_spell_results.json",
            "3a_fdr_ledger.json",
            "3a_manifesto_verdicts.json",
            "3a_usa_post_stage1_benchmark.json",
            "3a_execution_receipt.json",
        ):
            c3a_hashes[fname] = sha256_file(st_dir / "chamber_3a" / fname)

    # 3. Los 5 generadores de oracles/positives_v2.py (P2, P5, P6, P7, P8)
    arch_by_id = {d.design_id: d for d in default_twelve_archetypes_v12() + default_v20_archetypes()}
    g13 = arch_by_id["G13_QUARTERLY_168_BAROMETER"]
    g16 = arch_by_id["G16_GLOBAL_PANEL_47"]

    rng_p2, _ = stateless_stage_rng(cfg.master_seed, "P2", "GSJS", "W2C_POS", 1)
    s_p2 = generate_p2_thermostat_v2_scaled(g13, "GSJS", rng_p2)

    rng_p5, _ = stateless_stage_rng(cfg.master_seed, "P5", "GSJS", "W2C_POS", 1)
    s_p5 = generate_p5_critical_slowing_down(g13, "GSJS", rng_p5, intensity="strong")

    rng_p6, _ = stateless_stage_rng(cfg.master_seed, "P6", "GSJS", "W2C_POS", 1)
    s_p6 = generate_p6_kuramoto_wdi_coupled(g16, "GSJS", rng_p6, coupling_k=0.35)

    rng_p7, _ = stateless_stage_rng(cfg.master_seed, "P7", "GSJS", "W2C_POS", 1)
    s_p7 = generate_p7_cloglog_era_acceleration(rng_p7, n_countries=12, episodes_per_country=6)

    rng_p8, _ = stateless_stage_rng(cfg.master_seed, "P8", "GSJS", "W2C_POS", 1)
    s_p8 = generate_p8_panel_horseshoe_regimes(rng_p8, mode="symmetric_two_pole", n_countries=8, n_years=16)

    pos_payload = {
        "p2_obs": np.round(s_p2.X_obs, 8).tolist(),
        "p5_obs": np.round(s_p5.X_obs, 8).tolist(),
        "p6_c0": np.round(np.asarray(s_p6.entries[0]["X"], dtype=np.float64), 8).tolist(),
        "p7_episodes": list(s_p7.episodes),
        "p8_obs": list(s_p8.observations[:25]),
    }
    pos_sha = sha256_bytes(json.dumps(pos_payload, sort_keys=True, ensure_ascii=False).encode("utf-8"))

    combined = {
        "chamber_3a_artifact_sha256": c3a_hashes,
        "secondary_corroboration_sha256": sec_sha,
        "oracles_positives_v2_sha256": pos_sha,
    }
    combined["bundle_total_sha256"] = sha256_bytes(
        json.dumps(combined, sort_keys=True, ensure_ascii=False).encode("utf-8")
    )
    return json.dumps(combined, sort_keys=True)


def verify_cross_process_pythonhashseed_determinism(seeds: Sequence[str] = ("1", "42")) -> Dict[str, Any]:
    outputs: Dict[str, Dict[str, Any]] = {}
    script_path = str(Path(__file__).resolve())
    for hs in seeds:
        env = dict(os.environ)
        env["PYTHONHASHSEED"] = str(hs)
        env["OMP_NUM_THREADS"] = "1"
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        env["NUMEXPR_NUM_THREADS"] = "1"
        raw = subprocess.check_output(
            [sys.executable, script_path, "--worker-determinism-probe"],
            cwd=str(REPO_ROOT),
            env=env,
            text=True,
        )
        outputs[str(hs)] = json.loads(raw.strip())

    s_a, s_b = str(seeds[0]), str(seeds[1])
    if outputs[s_a] != outputs[s_b]:
        raise AssertionError(
            f"Deriva no determinista entre PYTHONHASHSEED={s_a} y PYTHONHASHSEED={s_b}:\n"
            f"seed {s_a}: {outputs[s_a]}\nseed {s_b}: {outputs[s_b]}"
        )
    return {
        "seeds_compared": list(seeds),
        "bit_for_bit_identical": True,
        "verified_digests": outputs[s_a],
    }


def run_all_reproducibility_checks(project_root: Path = REPO_ROOT) -> Dict[str, Any]:
    tracker = Level1ReadTracker(project_root)

    seals_rep = verify_cryptographic_seals_and_frozen_modules(project_root, tracker)
    conv_rep = verify_four_way_v203_convergence(project_root, tracker)
    det_rep = verify_cross_process_pythonhashseed_determinism(("1", "42"))

    prereg_v2_exists = (project_root / "docs" / "PREREGISTRO_v2.0_GLOBAL.json").exists()
    stage2_dir_exists = (project_root / "reports" / "gate3_stage2_global").exists()
    if prereg_v2_exists:
        raise AssertionError("Violación AGENTS.md: docs/PREREGISTRO_v2.0_GLOBAL.json existe prematuramente.")
    if stage2_dir_exists:
        raise AssertionError("Violación AGENTS.md: reports/gate3_stage2_global existe prematuramente.")
    assert tracker.s2_oos_files_opened_count == 0

    return {
        "status": "PASS_REPRODUCIBILITY_VERIFIED",
        "s2_oos_files_opened_count": tracker.s2_oos_files_opened_count,
        "preregistro_v2_0_global_exists": prereg_v2_exists,
        "reports_gate3_stage2_global_exists": stage2_dir_exists,
        "cryptographic_seals_and_frozen_modules": seals_rep,
        "four_way_v203_convergence": conv_rep,
        "cross_process_pythonhashseed_determinism": det_rep,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verificador 1-clic de reproducibilidad PoliTopus v2.0.3.")
    parser.add_argument(
        "--worker-determinism-probe",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)
    if args.worker_determinism_probe:
        print(_run_worker_determinism_probe())
        return 0

    summary = run_all_reproducibility_checks(REPO_ROOT)
    print(json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
