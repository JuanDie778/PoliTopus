"""Orquestador `Gate 2 v2.0` (`R-G2-V2-1..8`): certificación de oráculos `v2.0` + calibración `USA` / `GBR S1_DEV <= 1995`.

Cumplimiento estricto:
  1. **Ceguera `S2_OOS` (`G3-V2-RT15`, `S2OOSQuarantineLeakError`):** ZERO lectura de `S2_OOS` (42 países),
     `S3_PRE1945_QUARANTINED`, `S3_MODERN_HOLDOUT` no-USA ni paneles globales completos. Todo acceso empírico
     pasa exclusivamente por `politopus.data_access` sobre `panels/s1_dev/` y `panels/s1_long_dev/`.
  2. **Inmutabilidad Stage 1:** Cero modificación de los 16 módulos congelados `v1.2`.
  3. **Sin sellado prematuro:** Emite `reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json` y
     `reports/gate2_v2_0/GATE2_V2_0_CALIBRATION_REPORT.md` SIN sellar `docs/PREREGISTRO_v2.0_GLOBAL.json`.
  4. **Cero `pandas`, cero `pyarrow`, cero `etl`, cero `.oracle_id`.**
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import math
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from oracles.nulls_v2 import (
    generate_n7_wdi_macro_retrospective,
    generate_n8_panel_monotone_coupled,
    generate_n10_signed_honeymoon_wear_zoh,
    generate_n11_secular_drift_noncritical,
    generate_n12_mechanical_enp_hazard,
)
from oracles.positives_v2 import (
    OMEGA_REF_V2,
    TARGET_ZETA_EFF_V2,
    generate_p2_thermostat_v2_scaled,
    p2_thermostat_v2_matrices,
)
from oracles.sampling_v2 import (
    G16_PANEL_SPEC,
    all_sixteen_archetypes_v20,
    default_v20_archetypes,
    n10_v2_target_archetypes,
)
from oracles.truth import GridDesign
from politopus.config import Gate2Config
from politopus.data_access import (
    DEFAULT_PROJECT_ROOT,
    PoliSeries,
    PoliTensorND,
    QuarantineViolationError,
    iter_gate2_v12_tensors,
    load_gate2_v12_tensor,
)
from politopus.engine_bridge import get_topology_diagnostics
from politopus.geometry import evaluate_phase_geometry_and_chirality
from politopus.io_utils import sha256_file, write_json_lf, write_text_lf
from politopus.panel_fe_v2 import (
    evaluate_q5_driscoll_kraay_two_step,
    fit_cloglog_panel_fe_enp,
)
from politopus.pipeline import analyze_poli_series, analyze_single_spell
from politopus.planes_v2 import (
    ALL_PLANES_V20_BY_ID,
    PLANE_REGISTRY_V20_BY_FAMILY,
    get_plane_spec_v2,
    plane_registry_v20_sha256,
    project_plane_v2,
)
from politopus.seismograph import CausalClassViolationError
from politopus.seismograph_v2 import evaluate_causal_seismograph_v2
from politopus.sync_v2 import evaluate_kuramoto_wdi_triple_shield_v2

AUTHORIZED_G2_S1_COUNTRIES = frozenset({"USA", "GBR", "CRI", "SWE", "NLD", "DEU"})
AUTHORIZED_G2_PREFIXES = ("data/canonical/panels/s1_dev/", "data/canonical/panels/s1_long_dev/")
ADDITIVE_V20_ENGINE_MODULES = (
    "politopus/planes_v2.py",
    "politopus/seismograph_v2.py",
    "politopus/sync_v2.py",
    "politopus/panel_fe_v2.py",
)


class S2OOSQuarantineLeakError(PermissionError):
    """Bloqueo estricto (`G3-V2-RT15`) ante cualquier intento de acceso fuera de `S1_DEV`/`S1_LONG_DEV` en Gate 2 v2.0."""


def wilson_ci_95(k_hits: int, n_total: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    """Intervalo de confianza de Wilson al 95 % para una proporción `k / n`."""
    if n_total <= 0:
        return (0.0, 1.0)
    p = float(k_hits) / float(n_total)
    z2 = z * z
    denom = 1.0 + z2 / float(n_total)
    center = (p + z2 / (2.0 * float(n_total))) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * float(n_total))) / float(n_total))) / denom
    return (round(max(0.0, center - half), 5), round(min(1.0, center + half), 5))


def _derive_seed(master_seed: int, tag: str, rep_idx: int) -> np.random.Generator:
    digest = hashlib.blake2b(f"{tag}|rep={rep_idx}|v2.0".encode("utf-8"), digest_size=8).digest()
    u64 = int.from_bytes(digest, "little")
    return np.random.default_rng(np.random.SeedSequence([int(master_seed), u64, int(rep_idx)]))


def _verify_v20_manifest_seal(manifest_path: Path) -> Dict[str, Any]:
    m_path = manifest_path.resolve()
    sha_path = m_path.with_suffix(".sha256")
    if not m_path.is_file() or not sha_path.is_file():
        raise S2OOSQuarantineLeakError(f"Manifiesto v2.0 o sello .sha256 ausente: '{m_path}'.")
    expected_sha = sha_path.read_text(encoding="utf-8").strip().split()[0].lower()
    actual_sha = sha256_file(m_path).lower()
    if actual_sha != expected_sha:
        raise S2OOSQuarantineLeakError(
            f"Sello SHA-256 de '{m_path.name}' comprometido (esperado {expected_sha[:12]}, actual {actual_sha[:12]})."
        )
    return json.loads(m_path.read_text(encoding="utf-8"))


def load_authorized_gate2_v20_tensor(
    artifact_path: Path,
    *,
    project_root: Optional[Path] = None,
    manifest_path: Optional[Path] = None,
    gate2_bucket: str = "s1_dev_v20_ext",
) -> PoliTensorND:
    """
    Carga un tensor `.npz` autorizado en `Gate 2 v2.0` delegando en `politopus.data_access.load_gate2_v12_tensor`.
    Lanza `S2OOSQuarantineLeakError` (`G3-V2-RT15`) ante cualquier intento de abrir artefactos fuera de
    `panels/s1_dev/` o `panels/s1_long_dev/`, países fuera de `S1_DEV` o años `> 1995`.
    """
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    art = artifact_path.resolve()
    try:
        rel = art.relative_to(root).as_posix()
    except ValueError as exc:
        raise S2OOSQuarantineLeakError(f"Ruta externa al repositorio bloqueada en Gate 2 v2.0: '{art}'.") from exc

    if not any(rel.startswith(pref) for pref in AUTHORIZED_G2_PREFIXES):
        raise S2OOSQuarantineLeakError(
            f"Bloqueo G3-V2-RT15 S2OOSQuarantineLeakError: ruta '{rel}' fuera de los directorios autorizados S1_DEV/S1_LONG_DEV."
        )

    m_path = (manifest_path or (root / "data" / "canonical" / "splits_manifest_v2_0.json")).resolve()
    try:
        ts = load_gate2_v12_tensor(
            art,
            manifest_path=m_path,
            project_root=root,
            gate2_bucket=gate2_bucket,
        )
    except QuarantineViolationError as exc:
        raise S2OOSQuarantineLeakError(f"Bloqueo G3-V2-RT15 en '{rel}': {exc}") from exc

    if ts.country_iso3 not in AUTHORIZED_G2_S1_COUNTRIES or int(np.max(ts.year_ref)) > 1995:
        raise S2OOSQuarantineLeakError(
            f"Bloqueo G3-V2-RT15: '{rel}' ({ts.country_iso3}, max_yr={int(np.max(ts.year_ref))}) viola frontera S1_DEV <= 1995."
        )
    return ts


def iter_authorized_gate2_v20_tensors(project_root: Optional[Path] = None) -> List[PoliTensorND]:
    """Enumera los 28 tensores `v1.2` + todos los `.npz` `s1_dev_v20_ext` (`GBR/CRI/SWE/NLD/DEU/USA <= 1995`)."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    v12_tensors = iter_gate2_v12_tensors(project_root=root)
    m_v2_path = root / "data" / "canonical" / "splits_manifest_v2_0.json"
    man_v2 = _verify_v20_manifest_seal(m_v2_path)

    v2_ext_rels = sorted(
        str(e["relpath"])
        for e in man_v2.get("tensors", [])
        if e.get("gate2_bucket") == "s1_dev_v20_ext"
        and bool(e.get("allowed_in_gate2", False))
        and str(e.get("relpath", "")).lower().endswith(".npz")
    )
    out = list(v12_tensors)
    for rel in v2_ext_rels:
        out.append(
            load_authorized_gate2_v20_tensor(
                root / rel,
                project_root=root,
                manifest_path=m_v2_path,
                gate2_bucket="s1_dev_v20_ext",
            )
        )
    return out


# ---------------------------------------------------------------------------
# Workers paralelizados por bloques (ProcessPoolExecutor, 100 % deterministas)
# ---------------------------------------------------------------------------

def _set_single_thread_blas() -> None:
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[var] = "1"


def _worker_init() -> None:
    _set_single_thread_blas()
    get_topology_diagnostics(mode="auto")


def _run_n10_v2_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, regime, master_seed, tag, rep_indices, k_spell, discrete_dpi_mode, cfg_dict) = args
    cfg = Gate2Config(**cfg_dict)
    cyc_hits = 0
    chir_hits = 0
    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        samp = generate_n10_signed_honeymoon_wear_zoh(
            design,
            regime,
            rng,
            k_spell=float(k_spell),
            discrete_dpi_mode=bool(discrete_dpi_mode),
        )
        res = analyze_single_spell(
            samp.t_years,
            samp.X_obs,
            se=samp.se_obs,
            pair_mode="conjugate_2d",
            noise_regime=regime,
            cfg=cfg,
            compute_wwz=False,
            rng=rng,
        )
        cyc_hits += int(bool(res["cycle_detected"]))
        chir_hits += int(bool(res["chirality_detected"]))
    return {"cyc_hits": cyc_hits, "chir_hits": chir_hits, "n": len(rep_indices)}


def _run_p2_v2_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, regime, master_seed, tag, rep_indices, cfg_dict) = args
    cfg = Gate2Config(**cfg_dict)
    cyc_hits = 0
    chir_hits = 0
    rel_errs: List[float] = []
    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        samp = generate_p2_thermostat_v2_scaled(design, regime, rng, r_cycles=3.2)
        res = analyze_single_spell(
            samp.t_years,
            samp.X_obs,
            se=samp.se_obs,
            pair_mode="conjugate_2d",
            noise_regime=regime,
            cfg=cfg,
            compute_wwz=False,
            rng=rng,
        )
        cyc_hits += int(bool(res["cycle_detected"]))
        chir_hits += int(bool(res["chirality_detected"]))
        t_est = res.get("estimated_period_yr")
        t_true = samp.truth.true_period_yr
        if t_est is not None and t_true is not None and t_true > 0.0:
            rel_errs.append(abs(float(t_est) - float(t_true)) / float(t_true))
    return {"cyc_hits": cyc_hits, "chir_hits": chir_hits, "rel_errs": rel_errs, "n": len(rep_indices)}


def _run_n11_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, regime, master_seed, tag, rep_indices, n_surr) = args
    alerts = 0
    ou_only_alerts = 0
    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        samp = generate_n11_secular_drift_noncritical(design, regime, rng)
        res = evaluate_causal_seismograph_v2(
            samp.t_years,
            samp.X_obs,
            family="EXEC_APPROVAL_QUARTERLY" if design.clock_type == "quarterly" else "MARPOR_CABINET_SUPPLY",
            causal_class="A",
            channel_causal_classes=("A", "A"),
            smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng,
        )
        alerts += int(bool(res["csd_alert_2d"]))
        ou_only_alerts += int(bool(res["tau_re_lambda_2d"] > 0.0 and res["p_value_ou2d"] <= 0.05))
    return {"alerts": alerts, "ou_only_alerts": ou_only_alerts, "n": len(rep_indices)}


def _run_n7_wdi_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (design, regime, master_seed, tag, rep_indices, n_countries, n_surr) = args
    raw_hits = 0
    wdi_masked_hits = 0
    triple_hits = 0
    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        panel = generate_n7_wdi_macro_retrospective(design, regime, rng, n_countries=int(n_countries))
        res = evaluate_kuramoto_wdi_triple_shield_v2(
            panel.entries,
            panel.wdi_controls_by_country,
            shock_buffer_years=2,
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng,
        )
        raw_hits += int(bool(res["sync_raw_detected"]))
        wdi_masked_hits += int(bool(res["sync_wdi_masked_detected"]))
        triple_hits += int(bool(res["sync_triple_shield_confirmed"]))
    return {
        "raw_hits": raw_hits,
        "wdi_masked_hits": wdi_masked_hits,
        "triple_hits": triple_hits,
        "n": len(rep_indices),
    }


def _run_n12_enp_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (master_seed, tag, rep_indices, n_countries, eps_per_c, n_perm, n_boot) = args
    crude_hits = 0
    net_hits = 0
    enp_hits = 0
    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        panel = generate_n12_mechanical_enp_hazard(
            rng, n_countries=int(n_countries), episodes_per_country=int(eps_per_c)
        )
        res = fit_cloglog_panel_fe_enp(
            panel.episodes,
            n_permutations=int(n_perm),
            n_boot=int(n_boot),
            alpha=0.05,
            enforce_competitive_filter=True,
            rng=rng,
        )
        crude_hits += int(bool(res["beta_era_crude"] > 0.0 and res["p_era_crude"] <= 0.05))
        net_hits += int(bool(res["net_era_confirmed"]))
        enp_hits += int(bool(res["enp_mechanical_driver_confirmed"]))
    return {"crude_hits": crude_hits, "net_hits": net_hits, "enp_hits": enp_hits, "n": len(rep_indices)}


def _run_n8_panel_chunk(args: Tuple[Any, ...]) -> Dict[str, Any]:
    (master_seed, tag, rep_indices, n_countries, n_years, n_surr) = args
    step1_hits = 0
    null_sym_violations = 0
    for idx in rep_indices:
        rng = _derive_seed(master_seed, tag, idx)
        panel = generate_n8_panel_monotone_coupled(
            rng, n_countries=int(n_countries), n_years=int(n_years)
        )
        res = evaluate_q5_driscoll_kraay_two_step(
            panel.observations,
            knot_sd=0.75,
            n_surrogates=int(n_surr),
            alpha=0.05,
            rng=rng,
        )
        if bool(res["step1_confirmed"]):
            step1_hits += 1
        else:
            if res.get("symmetry_holds") is not None or res.get("symmetry_holds_within_035_or_ci") is not None:
                null_sym_violations += 1
    return {
        "step1_hits": step1_hits,
        "null_sym_violations": null_sym_violations,
        "n": len(rep_indices),
    }


def _split_chunks(n_reps: int, n_chunks: int) -> List[List[int]]:
    k = max(1, min(int(n_chunks), int(n_reps)))
    buckets: List[List[int]] = [[] for _ in range(k)]
    for i in range(int(n_reps)):
        buckets[i % k].append(i)
    return [b for b in buckets if b]


# ---------------------------------------------------------------------------
# Calibración empírica estrictamente en USA + S1_DEV <= 1995 (incl. GBR <= 1995)
# ---------------------------------------------------------------------------

def _dominant_freq_phase_lag_deg(
    t_years: np.ndarray,
    x0: np.ndarray,
    x1: np.ndarray,
    period_yr: float,
) -> float:
    """Ángulo de fase dominante (grados in [-180, +180]) entre `x0` y `x1` en `omega = 2*pi/T`."""
    if period_yr <= 1e-6 or t_years.size < 6:
        return 0.0
    omega = 2.0 * math.pi / float(period_yr)
    t_c = t_years - float(np.mean(t_years))
    z0 = (x0 - float(np.mean(x0))) / max(float(np.std(x0)), 1e-12)
    z1 = (x1 - float(np.mean(x1))) / max(float(np.std(x1)), 1e-12)
    basis = np.exp(-1j * omega * t_c)
    c0 = complex(np.dot(z0, basis))
    c1 = complex(np.dot(z1, basis))
    cross = c0 * np.conj(c1)
    return round(float(math.degrees(math.atan2(cross.imag, cross.real))), 2)


def _evaluate_tau_candidate(
    ps: PoliSeries,
    *,
    coupling_class: str,
    tau_half_yr: float,
    label: str,
    cfg: Gate2Config,
) -> Dict[str, Any]:
    res = analyze_poli_series(ps, cfg=cfg, compute_wwz=False)
    t_gls = res["gls"].get("peak_period_yr")
    geom_full = evaluate_phase_geometry_and_chirality(
        ps.t_years,
        ps.X,
        pair_mode=ps.pair_mode,
        n_chirality_surrogates=0,
        bridge_mode="auto",
    )
    t_ode_ws = res.get("wsindy", {}).get("linear_period_yr")
    t_ode_obs = geom_full.get("observed_xy_topology", {}).get("jacobian", {}).get("orbital_period")
    t_ode_conj = geom_full.get("conjugate_topology", {}).get("jacobian", {}).get("orbital_period")
    t_ode = (
        t_ode_ws
        if (t_ode_ws is not None and float(t_ode_ws) > 0.0)
        else (
            t_ode_obs
            if (t_ode_obs is not None and float(t_ode_obs) > 0.0)
            else t_ode_conj
        )
    )

    abs_log_ratio: Optional[float] = None
    if t_gls is not None and t_ode is not None and float(t_gls) > 0.0 and float(t_ode) > 0.0:
        abs_log_ratio = round(abs(math.log(float(t_ode) / float(t_gls))), 4)

    ref_t = float(t_gls) if (t_gls is not None and float(t_gls) > 0.0) else max(float(ps.t_years[-1] - ps.t_years[0]) / 3.0, 4.0)
    phase_deg = _dominant_freq_phase_lag_deg(ps.t_years, ps.X[:, 0], ps.X[:, 1], ref_t)
    zero_lag_r = round(float(np.corrcoef(ps.X[:, 0], ps.X[:, 1])[0, 1]), 4)
    antiphase_double_int = bool(abs(phase_deg) >= 145.0)

    return {
        "label": label,
        "tensor_id": ps.tensor_id,
        "country_iso3": ps.country_iso3,
        "family": ps.family,
        "plane_id": ps.plane_id,
        "channels": list(ps.channel_names),
        "coupling_class": coupling_class,
        "tau_half_yr": float(tau_half_yr),
        "n_obs": int(ps.t_years.size),
        "year_range": [int(ps.year_ref[0]), int(ps.year_ref[-1])],
        "primary_verdict": res["primary_verdict"],
        "t_gls_yr": round(float(t_gls), 3) if t_gls is not None else None,
        "gls_p_value": round(float(res["gls"]["p_value"]), 4),
        "t_ode_yr": round(float(t_ode), 3) if t_ode is not None else None,
        "abs_log_t_ode_over_t_gls": abs_log_ratio,
        "dominant_phase_lag_deg": phase_deg,
        "antiphase_double_integration_flag": antiphase_double_int,
        "zero_lag_pearson_r": zero_lag_r,
        "lz_trap_observed_xy": round(float(res["geometry"]["lz_trap_observed_xy"]), 5),
        "chirality_2d_p_value": round(float(res["geometry"]["chirality_2d_p_value"]), 4),
        "chirality_detected": bool(res["chirality_detected"]),
    }


def run_empirical_s1dev_and_usa_calibration(
    project_root: Path,
    cfg: Gate2Config,
    *,
    seismograph_surrogates: int = 199,
) -> Dict[str, Any]:
    """
    Calibración empírica `Gate 2 v2.0` estrictamente sobre `USA` (`S1_DEV` + `S1_LONG_DEV`) y
    `S1_DEV <= 1995` (incluido `GBR_POLICY_MOOD_ANNUAL_S1DEV` `N=51` y `EAD_S1DEV`):
      1. Sismógrafo `Q6` (`seismograph_v2`) sobre series autorizadas `Tipo A` + verificación explícita
         de bloqueo `CausalClassViolationError` en `GBR_POLICY_MOOD_ANNUAL` y `EAD_DYAD_APPROVAL_QUARTERLY`.
      2. Calibración de vida media `tau_1/2` (`8.0a` vs `3.0a` vs `0.0a` directo) en Clase I vs Clase II.
    """
    tensors = iter_authorized_gate2_v20_tensors(project_root=project_root)
    by_id = {ts.tensor_id: ts for ts in tensors}

    # --- A. Calibración Q6 / H1d sobre Tipo A autorizados + verificación bloqueo Tipo B ---
    q6_tipo_a_results: List[Dict[str, Any]] = []
    q6_tipo_b_blocked_verified: List[Dict[str, Any]] = []

    for ts in tensors:
        fam = ts.family
        try:
            spec = get_plane_spec_v2(fam)
            ps = project_plane_v2(ts, spec)
        except Exception:
            continue

        sc = str(ps.meta.get("smoothing_causality", ""))
        if not sc:
            sc = "PURE_FORWARD_OR_CONTEMPORANEOUS" if ps.causal_class == "A" else "FULL_SAMPLE_IRT_RETROSPECTIVE"
        ch_cc = tuple(ps.meta.get("projected_channel_causal_classes", [ps.causal_class, ps.causal_class]))

        if fam in {"GBR_POLICY_MOOD_ANNUAL", "EAD_DYAD_APPROVAL_QUARTERLY"} or ps.causal_class != "A":
            blocked = False
            err_msg = ""
            try:
                evaluate_causal_seismograph_v2(
                    ps.t_years,
                    ps.X,
                    family=fam,
                    causal_class=ps.causal_class,
                    channel_causal_classes=ch_cc,
                    smoothing_causality=sc,
                    n_surrogates=19,
                )
            except CausalClassViolationError as exc:
                blocked = True
                err_msg = str(exc)
            if fam in {"GBR_POLICY_MOOD_ANNUAL", "EAD_DYAD_APPROVAL_QUARTERLY"}:
                q6_tipo_b_blocked_verified.append(
                    {
                        "tensor_id": ts.tensor_id,
                        "country_iso3": ts.country_iso3,
                        "family": fam,
                        "smoothing_causality": sc,
                        "blocked_by_causal_class_violation": blocked,
                        "reason": err_msg[:160],
                    }
                )
            continue

        rng_q6 = _derive_seed(cfg.master_seed, f"Q6_EMP|{ts.tensor_id}", 0)
        sr = evaluate_causal_seismograph_v2(
            ps.t_years,
            ps.X,
            family=fam,
            causal_class=ps.causal_class,
            channel_causal_classes=ch_cc,
            smoothing_causality=sc,
            exog_shock_flag=ps.exog_shock_flag,
            n_surrogates=int(seismograph_surrogates),
            alpha=0.05,
            rng=rng_q6,
        )
        q6_tipo_a_results.append(
            {
                "tensor_id": ts.tensor_id,
                "country_iso3": ts.country_iso3,
                "family": fam,
                "gate2_bucket": ts.gate2_bucket,
                "n_obs": int(ps.t_years.size),
                "year_range": [int(ps.year_ref[0]), int(ps.year_ref[-1])],
                **sr,
            }
        )

    # --- B. Calibración tau_1/2 (R-G2-V2-3) en USA + GBR_POLICY_MOOD_ANNUAL_S1DEV (1945-1995, N=51) ---
    tau_candidates: List[Dict[str, Any]] = []

    # Clase II: GBR_POLICY_MOOD_ANNUAL_S1DEV (N=51, 1945-1995) — d3yr vs d8yr
    gbr_mood_ts = by_id.get("GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1")
    if gbr_mood_ts is not None:
        ps_gbr_d3 = project_plane_v2(gbr_mood_ts, PLANE_REGISTRY_V20_BY_FAMILY["GBR_POLICY_MOOD_ANNUAL"])
        ps_gbr_d8 = project_plane_v2(gbr_mood_ts, ALL_PLANES_V20_BY_ID["v2_gbr_mood_vs_cab_stock_d8yr"])
        tau_candidates.append(
            _evaluate_tau_candidate(
                ps_gbr_d3,
                coupling_class="CLASS_II_INTEGRATED_POLICY_MOOD",
                tau_half_yr=3.0,
                label="GBR_MOOD_S1DEV_x_STOCK_D3YR",
                cfg=cfg,
            )
        )
        tau_candidates.append(
            _evaluate_tau_candidate(
                ps_gbr_d8,
                coupling_class="CLASS_II_INTEGRATED_POLICY_MOOD",
                tau_half_yr=8.0,
                label="GBR_MOOD_S1DEV_x_STOCK_D8YR",
                cfg=cfg,
            )
        )

    # Clase II USA benchmarks: Direct supply (tau=0.0) vs d8yr (F4 annual & F5 quarterly)
    for tid, tau_v, lbl in (
        ("USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1", 0.0, "USA_MOOD_x_DIRECT_HOUSE_SUPPLY_TAU0"),
        ("USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1", 8.0, "USA_F4_MOOD_ANNUAL_x_STOCK_D8YR"),
        ("USA_USA_MOOD_QUARTERLY_S1DEV_S1", 8.0, "USA_F5_MOOD_QTR_x_STOCK_D8YR"),
    ):
        ts_u = by_id.get(tid)
        if ts_u is not None:
            ps_u = project_plane_v2(ts_u, get_plane_spec_v2(ts_u.family))
            tau_candidates.append(
                _evaluate_tau_candidate(
                    ps_u,
                    coupling_class="CLASS_II_INTEGRATED_POLICY_MOOD",
                    tau_half_yr=tau_v,
                    label=lbl,
                    cfg=cfg,
                )
            )

    # Clase I: Instant Approval Flow x Slow Stock (tau=8.0 yr) en USA + GBR S1_DEV
    for tid, plane_spec, lbl in (
        ("USA_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1", PLANE_REGISTRY_V20_BY_FAMILY["EAD_DYAD_APPROVAL_QUARTERLY"], "USA_EAD_SIGNED_SMOOTH_x_STOCK_D8YR"),
        ("USA_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1", ALL_PLANES_V20_BY_ID["v2_ead_dyad_unsmoothed_vs_stock_d8yr"], "USA_EAD_SIGNED_UNSMOOTH_x_STOCK_D8YR"),
        ("GBR_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1", PLANE_REGISTRY_V20_BY_FAMILY["EAD_DYAD_APPROVAL_QUARTERLY"], "GBR_EAD_SIGNED_SMOOTH_x_STOCK_D8YR"),
        ("GBR_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1", ALL_PLANES_V20_BY_ID["v2_ead_dyad_unsmoothed_vs_stock_d8yr"], "GBR_EAD_SIGNED_UNSMOOTH_x_STOCK_D8YR"),
    ):
        ts_a = by_id.get(tid)
        if ts_a is not None:
            ps_a = project_plane_v2(ts_a, plane_spec)
            tau_candidates.append(
                _evaluate_tau_candidate(
                    ps_a,
                    coupling_class="CLASS_I_INSTANT_APPROVAL_FLOW",
                    tau_half_yr=8.0,
                    label=lbl,
                    cfg=cfg,
                )
            )

    # Selección objetiva en Clase II (GBR S1_DEV 1945–1995): d3yr vs d8yr por |log(T_ODE/T_GLS)| y anti-fase
    gbr_cands = [c for c in tau_candidates if c["tensor_id"] == "GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1"]
    selected_class2_tau = 3.0
    selection_rationale = "default_3.0yr_fast_stock_or_direct_supply"
    if len(gbr_cands) == 2:
        c3 = next(c for c in gbr_cands if abs(c["tau_half_yr"] - 3.0) < 0.1)
        c8 = next(c for c in gbr_cands if abs(c["tau_half_yr"] - 8.0) < 0.1)
        err3 = c3["abs_log_t_ode_over_t_gls"] if c3["abs_log_t_ode_over_t_gls"] is not None else 9.99
        err8 = c8["abs_log_t_ode_over_t_gls"] if c8["abs_log_t_ode_over_t_gls"] is not None else 9.99
        if c8["antiphase_double_integration_flag"] and not c3["antiphase_double_integration_flag"]:
            selected_class2_tau = 3.0
            selection_rationale = "d8yr_triggers_antiphase_double_integration_d3yr_preserves_quadrature"
        elif err3 <= err8:
            selected_class2_tau = 3.0
            selection_rationale = f"d3yr_minimizes_abs_log_T_ratio ({err3:.4f} <= {err8:.4f})"
        else:
            selected_class2_tau = 8.0 if not c8["antiphase_double_integration_flag"] else 3.0
            selection_rationale = (
                f"d8yr_lower_log_T_ratio ({err8:.4f} < {err3:.4f})_without_antiphase"
                if selected_class2_tau == 8.0
                else f"d3yr_selected_antiphase_guard ({err3:.4f} vs {err8:.4f})"
            )

    return {
        "authorized_tensors_loaded_count": len(tensors),
        "authorized_countries_only": sorted({ts.country_iso3 for ts in tensors}),
        "max_year_ref_loaded": int(max(int(np.max(ts.year_ref)) for ts in tensors)),
        "s2_oos_tensors_accessed": 0,
        "q6_tipo_a_seismograph_calibration": q6_tipo_a_results,
        "q6_tipo_b_block_verifications": q6_tipo_b_blocked_verified,
        "tau_half_calibration_candidates": tau_candidates,
        "tau_half_calibration_decision": {
            "class_i_instant_approval_tau_half_yr": 8.0,
            "class_ii_policy_mood_selected_tau_half_yr": float(selected_class2_tau),
            "class_ii_direct_supply_alternative_tau_half_yr": 0.0,
            "selection_rationale": selection_rationale,
        },
    }


# ---------------------------------------------------------------------------
# Renderizador 100 % trazable desde JSON (cero cifras manuales)
# ---------------------------------------------------------------------------

def render_gate2_v20_markdown_report(payload: Dict[str, Any]) -> str:
    """Renderiza `GATE2_V2_0_CALIBRATION_REPORT.md` 100 % desde `gate2_v2_0_calibrated_thresholds.json`."""
    summ = payload["summary"]
    n10_d = payload["n10_v2_certification"]
    n11_d = payload["n11_secular_drift_certification"]
    pan_d = payload["panel_nulls_certification"]
    p2_d = payload["p2_thermostat_v2_certification"]
    emp_d = payload["empirical_s1dev_usa_calibration"]

    lines: List[str] = [
        "# Informe de Calibración y Certificación de Oráculos — `Gate 2 v2.0` (`R-G2-V2-1..8`)",
        "",
        "> **Estado del Prerregistro:** `PREREGISTRO_v2.0_GLOBAL.json` **NO SELLADO** (detención controlada para auditoría independiente y enchufe posterior de `MARPOR` `v2.0b`).  ",
        f"> **Ceguera `S2_OOS`:** `{emp_d['s2_oos_tensors_accessed']}` tensores `S2_OOS` abiertos (`{emp_d['authorized_tensors_loaded_count']}` tensores autorizados en `S1_DEV` + `S1_LONG_DEV`, `max(year_ref) = {emp_d['max_year_ref_loaded']}`, países = `{','.join(emp_d['authorized_countries_only'])}`).",
        "",
        "## Resumen Ejecutivo de Compuertas `Gate 2 v2.0`",
        "",
        f"- **Réplicas por celda de certificación:** `{payload['n_replicates_per_cell']}` (modo `{payload['run_mode']}`, semilla maestra `{payload['master_seed']}`)",
        f"- **SHA-256 `PLANE_REGISTRY_V20`:** `{payload['plane_registry_v20_sha256']}`",
        f"- **`R-G2-V2-1` (`N10_v2` + `AutoDowngradeTo3B`):** `max_fpr_cycle = {n10_d['max_fpr_cycle']:.4f}`, `max_fpr_chirality = {n10_d['max_fpr_chirality']:.4f}` → **`signed_approval_promoted_to_3a = {n10_d['signed_approval_promoted_to_3a']}`** (`auto_downgrade_to_3b_triggered = {n10_d['auto_downgrade_to_3b_triggered']}`, reloj primario F1 recomendado: `{n10_d['f1_primary_family_recommended']}`)",
        f"- **`R-G2-V2-2` (`N11_SECULAR_DRIFT_NONCRITICAL` Q6):** `max_fpr_q6 = {n11_d['max_fpr_q6_alert']:.4f}` → **`{'PASS' if n11_d['certified_fpr_le_005'] else 'FAIL'}`**",
        f"- **`R-G2-V2-4` (`P2_THERMOSTAT_V2_SCALED` invarianza de escala):** `max_zeta_drift = {p2_d['analytical_scale_invariance']['max_zeta_drift']:.2e}`, `max_sigma_inf_drift = {p2_d['analytical_scale_invariance']['max_sigma_inf_drift']:.2e}` → **`{'PASS' if p2_d['analytical_scale_invariance']['certified'] else 'FAIL'}`**",
        f"- **`R-G2-V2-7` (Nulos de Panel `Q2/Q4/Q5`):** `N7_WDI = {pan_d['n7_wdi_macro_retrospective']['fpr_wdi_triple_shield']:.4f}` (vs crudo `{pan_d['n7_wdi_macro_retrospective']['fpr_raw_unshielded']:.4f}`), `N12_ENP = {pan_d['n12_mechanical_enp_hazard']['fpr_net_enp_controlled']:.4f}` (vs crudo `{pan_d['n12_mechanical_enp_hazard']['fpr_crude_without_enp']:.4f}`), `N8_Panel Q5 = {pan_d['n8_panel_monotone_coupled']['fpr_step1']:.4f}` → **`{'PASS' if pan_d['all_panel_nulls_fpr_le_005'] else 'FAIL'}`**",
        f"- **`R-G2-V2-3` (Calibración `tau_1/2` en `USA + GBR S1_DEV <= 1995`):** Clase I = `{emp_d['tau_half_calibration_decision']['class_i_instant_approval_tau_half_yr']:.1f} a`, Clase II = `{emp_d['tau_half_calibration_decision']['class_ii_policy_mood_selected_tau_half_yr']:.1f} a` (`{emp_d['tau_half_calibration_decision']['selection_rationale']}`)",
        "",
        "## 1. Candado Duro `N10_ZOH_ALTERNATION_INDEPENDENT` v2.0 (`R-G2-V2-1`)",
        "",
        "| Arquetipo | Variante | `N_rep` | `FPR Ciclo` (`IC95% Wilson`) | `FPR Quiralidad` (`IC95% Wilson`) | Cumple `<= 0.05` |",
        "| :--- | :--- | ---: | :--- | :--- | :---: |",
    ]
    for cell in n10_d["cells"]:
        ok_c = cell["cycle_fpr"] <= 0.050 and cell["chirality_fpr"] <= 0.050
        lines.append(
            f"| `{cell['design_id']}` | `{cell['variant']}` | {cell['n_replicates']} | "
            f"`{cell['cycle_fpr']:.4f}` (`[{cell['cycle_fpr_ci95'][0]:.4f}, {cell['cycle_fpr_ci95'][1]:.4f}]`) | "
            f"`{cell['chirality_fpr']:.4f}` (`[{cell['chirality_fpr_ci95'][0]:.4f}, {cell['chirality_fpr_ci95'][1]:.4f}]`) | "
            f"`{'PASS' if ok_c else 'AUTO_DOWNGRADE_3B'}` |"
        )

    lines.extend(
        [
            "",
            "## 2. Candado Anti-Deriva Secular `N11_SECULAR_DRIFT_NONCRITICAL` (`R-G2-V2-2`, `Q6`)",
            "",
            "| Arquetipo | `N_rep` | `FPR Compuesto Q6` (`IC95% Wilson`) | `FPR Solo OU2D (sin N11)` | Estado |",
            "| :--- | ---: | :--- | ---: | :---: |",
        ]
    )
    for cell in n11_d["cells"]:
        lines.append(
            f"| `{cell['design_id']}` | {cell['n_replicates']} | "
            f"`{cell['fpr_q6_composite']:.4f}` (`[{cell['fpr_q6_ci95'][0]:.4f}, {cell['fpr_q6_ci95'][1]:.4f}]`) | "
            f"`{cell['fpr_ou2d_only']:.4f}` | `{'PASS' if cell['pass_fpr_le_005'] else 'FAIL'}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Certificación de Nulos de Panel (`R-G2-V2-7`: `Q2`, `Q4`, `Q5`)",
            "",
            "| Oráculo de Panel | `N_rep` | `FPR Sin Escudo / Crudo` | `FPR Con Escudo v2.0` (`IC95% Wilson`) | Estado |",
            "| :--- | ---: | ---: | :--- | :---: |",
        ]
    )
    n7 = pan_d["n7_wdi_macro_retrospective"]
    n12 = pan_d["n12_mechanical_enp_hazard"]
    n8 = pan_d["n8_panel_monotone_coupled"]
    lines.append(
        f"| `N7_WDI_MACRO_RETROSPECTIVE` (`Q2`) | {n7['n_replicates']} | `{n7['fpr_raw_unshielded']:.4f}` | "
        f"`{n7['fpr_wdi_triple_shield']:.4f}` (`[{n7['fpr_wdi_triple_shield_ci95'][0]:.4f}, {n7['fpr_wdi_triple_shield_ci95'][1]:.4f}]`) | "
        f"`{'PASS' if n7['pass_fpr_le_005'] else 'FAIL'}` |"
    )
    lines.append(
        f"| `N12_MECHANICAL_ENP_HAZARD` (`Q4 Arm 4B.1`) | {n12['n_replicates']} | `{n12['fpr_crude_without_enp']:.4f}` | "
        f"`{n12['fpr_net_enp_controlled']:.4f}` (`[{n12['fpr_net_enp_ci95'][0]:.4f}, {n12['fpr_net_enp_ci95'][1]:.4f}]`) | "
        f"`{'PASS' if n12['pass_fpr_le_005'] else 'FAIL'}` |"
    )
    lines.append(
        f"| `N8_PANEL_MONOTONE_COUPLED` (`Q5 Paso 1`) | {n8['n_replicates']} | `N/A` | "
        f"`{n8['fpr_step1']:.4f}` (`[{n8['fpr_step1_ci95'][0]:.4f}, {n8['fpr_step1_ci95'][1]:.4f}]`) | "
        f"`{'PASS' if n8['pass_fpr_le_005'] else 'FAIL'}` |"
    )

    lines.extend(
        [
            "",
            "## 4. Invarianza de Escala y Frontera de Potencia `P2_THERMOSTAT_V2_SCALED` (`G13..G15`)",
            "",
            "| Arquetipo | Régimen | `N_rep` | `Sens. Ciclo` (`IC95% Wilson`) | `Sens. Quiralidad` (`IC95% Wilson`) | Error rel. mediano `T` |",
            "| :--- | :--- | ---: | :--- | :--- | ---: |",
        ]
    )
    for cell in p2_d["power_cells"]:
        err_s = f"`{cell['median_period_rel_error']:.4f}`" if cell["median_period_rel_error"] is not None else "`N/A`"
        lines.append(
            f"| `{cell['design_id']}` | `{cell['noise_regime']}` | {cell['n_replicates']} | "
            f"`{cell['cycle_sensitivity']:.4f}` (`[{cell['cycle_sens_ci95'][0]:.4f}, {cell['cycle_sens_ci95'][1]:.4f}]`) | "
            f"`{cell['chirality_sensitivity']:.4f}` (`[{cell['chirality_sens_ci95'][0]:.4f}, {cell['chirality_sens_ci95'][1]:.4f}]`) | {err_s} |"
        )

    lines.extend(
        [
            "",
            "## 5. Calibración Empírica `tau_1/2` (`USA` + `GBR S1_DEV <= 1995`, Cero `S2_OOS`)",
            "",
            "| Etiqueta | Tensor | Clase | `tau_1/2` | `N` | `T_GLS` (`p`) | `T_ODE` | `|log(T_ODE/T_GLS)|` | Fase (`deg`) | Doble Int. Anti-fase | `L_z` (`p`) |",
            "| :--- | :--- | :--- | ---: | ---: | :--- | ---: | ---: | ---: | :---: | :--- |",
        ]
    )
    for tc in emp_d["tau_half_calibration_candidates"]:
        tgls_s = f"`{tc['t_gls_yr']:.2f}y` (`{tc['gls_p_value']:.3f}`)" if tc["t_gls_yr"] is not None else "`N/A`"
        tode_s = f"`{tc['t_ode_yr']:.2f}y`" if tc["t_ode_yr"] is not None else "`N/A`"
        lr_s = f"`{tc['abs_log_t_ode_over_t_gls']:.4f}`" if tc["abs_log_t_ode_over_t_gls"] is not None else "`N/A`"
        lines.append(
            f"| `{tc['label']}` | `{tc['tensor_id']}` | `{tc['coupling_class']}` | `{tc['tau_half_yr']:.1f}` | "
            f"{tc['n_obs']} | {tgls_s} | {tode_s} | {lr_s} | `{tc['dominant_phase_lag_deg']:+.1f}°` | "
            f"`{tc['antiphase_double_integration_flag']}` | `{tc['lz_trap_observed_xy']:+.4f}` (`{tc['chirality_2d_p_value']:.3f}`) |"
        )

    lines.extend(
        [
            "",
            "## 6. Calibración Sismógrafo `Q6` (`seismograph_v2`) y Bloqueo `G3-V2-RT14` en `S1_DEV`",
            "",
            "### 6.1 Bloqueo `CausalClassViolationError` Verificado sobre `Tipo B` / *Dyad-Ratios* en `S1_DEV`",
            "",
            "| Tensor `S1_DEV` | País | Familia | `smoothing_causality` | Bloqueado (`CausalClassViolationError`) |",
            "| :--- | :---: | :--- | :--- | :---: |",
        ]
    )
    for blk in emp_d["q6_tipo_b_block_verifications"]:
        lines.append(
            f"| `{blk['tensor_id']}` | `{blk['country_iso3']}` | `{blk['family']}` | "
            f"`{blk['smoothing_causality']}` | **`{blk['blocked_by_causal_class_violation']}`** |"
        )

    lines.extend(
        [
            "",
            "### 6.2 Diagnóstico `Q6` sobre Tensores `Tipo A` Autorizados (`USA` + `S1_DEV <= 1995`)",
            "",
            "| Tensor | País | Familia | `N` | Prefijos | `tau_2d` | `p_OU2D` | `p_N11` | `p_comp` | Alerta `Q6` |",
            "| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
        ]
    )
    for row in emp_d["q6_tipo_a_seismograph_calibration"]:
        lines.append(
            f"| `{row['tensor_id']}` | `{row['country_iso3']}` | `{row['family']}` | {row['n_obs']} | "
            f"{row['n_prefixes_evaluated']} | `{row['tau_re_lambda_2d']:+.4f}` | `{row['p_value_ou2d']:.4f}` | "
            f"`{row['p_value_n11_drift']:.4f}` | `{row['p_value_composite']:.4f}` | `{row['csd_alert_2d']}` |"
        )

    lines.extend(
        [
            "",
            "## 7. Hashes SHA-256 de los 4 Módulos Aditivos `v2.0` (Base para Futuro Sello `v2.0`)",
            "",
            "| Módulo | SHA-256 |",
            "| :--- | :--- |",
        ]
    )
    for mod_rel, h_val in sorted(payload["additive_v20_engine_sha256"].items()):
        lines.append(f"| `{mod_rel}` | `{h_val}` |")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Orquestador principal
# ---------------------------------------------------------------------------

def execute_gate2_v20(
    *,
    project_root: Optional[Path] = None,
    n_replicates: int = 1000,
    workers: int = 4,
    quick: bool = False,
    write_outputs: bool = True,
) -> Dict[str, Any]:
    """Ejecuta la batería completa `Gate 2 v2.0` y emite JSON + Markdown (SIN sellar prerregistro)."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    cfg = Gate2Config()
    cfg_dict = cfg.__dict__.copy()
    n_rep = 40 if quick else int(n_replicates)
    n_surr_mc = 49 if quick else 99
    n_workers = max(1, min(int(workers), os.cpu_count() or 1))
    n_chunks = max(n_workers * 4, 8) if n_rep >= 32 else 1

    # Pre-calentamiento KineTopus y control de hilos BLAS antes del pool
    _set_single_thread_blas()
    get_topology_diagnostics(mode="auto")
    t_all = time.perf_counter()

    arch16 = {d.design_id: d for d in all_sixteen_archetypes_v20(seed=cfg.master_seed)}
    n10_targets = n10_v2_target_archetypes(seed=cfg.master_seed)
    n11_targets = [
        arch16["G13_QUARTERLY_168_BAROMETER"],
        arch16["G14_QUARTERLY_124_PRES_POLL"],
        arch16["G15_PARL_DYNAMIC_24"],
        arch16["G1_ANNUAL_51"],
    ]
    p2_targets = [
        (arch16["G13_QUARTERLY_168_BAROMETER"], "GSJS"),
        (arch16["G13_QUARTERLY_168_BAROMETER"], "MEAN_SE2"),
        (arch16["G14_QUARTERLY_124_PRES_POLL"], "GSJS"),
        (arch16["G15_PARL_DYNAMIC_24"], "GSJS"),
    ]
    g16_design = arch16["G16_GLOBAL_PANEL_47"]

    # 1. Verificación analítica exacta de invarianza de escala P2_THERMOSTAT_V2_SCALED
    ref_m = p2_thermostat_v2_matrices(50.0, r_cycles=3.2)
    span_checks: List[Dict[str, Any]] = []
    max_zeta_drift = 0.0
    max_sig_drift = 0.0
    for sp_yr in (30.0, 42.0, 50.0, 78.0, 120.0, 196.0):
        m_s = p2_thermostat_v2_matrices(sp_yr, r_cycles=3.2)
        dz = abs(float(m_s["zeta_eff"]) - TARGET_ZETA_EFF_V2)
        ds = float(np.max(np.abs(m_s["sigma_inf"] - ref_m["sigma_inf"])))
        max_zeta_drift = max(max_zeta_drift, dz)
        max_sig_drift = max(max_sig_drift, ds)
        span_checks.append(
            {
                "span_yr": sp_yr,
                "t_orb_yr": round(float(m_s["t_orb"]), 4),
                "scale_factor": round(float(m_s["scale"]), 6),
                "zeta_eff": round(float(m_s["zeta_eff"]), 8),
                "sigma_inf_diag": [round(float(m_s["sigma_inf"][0, 0]), 6), round(float(m_s["sigma_inf"][1, 1]), 6)],
            }
        )

    with ProcessPoolExecutor(max_workers=n_workers, initializer=_worker_init) as pool:
        # 2. P2_THERMOSTAT_V2_SCALED potencia sobre G13..G15
        t_st = time.perf_counter()
        p2_cells: List[Dict[str, Any]] = []
        for des, reg in p2_targets:
            chunks = _split_chunks(n_rep, n_chunks)
            tag = f"P2V2|{des.design_id}|{reg}"
            jobs = [(des, reg, cfg.master_seed, tag, ch, cfg_dict) for ch in chunks]
            res_list = list(pool.map(_run_p2_v2_chunk, jobs))
            tot = sum(r["n"] for r in res_list)
            c_h = sum(r["cyc_hits"] for r in res_list)
            h_h = sum(r["chir_hits"] for r in res_list)
            errs = [e for r in res_list for e in r["rel_errs"]]
            p2_cells.append(
                {
                    "design_id": des.design_id,
                    "noise_regime": reg,
                    "n_replicates": tot,
                    "cycle_sensitivity": round(c_h / tot, 4),
                    "cycle_sens_ci95": list(wilson_ci_95(c_h, tot)),
                    "chirality_sensitivity": round(h_h / tot, 4),
                    "chirality_sens_ci95": list(wilson_ci_95(h_h, tot)),
                    "median_period_rel_error": round(float(np.median(errs)), 4) if errs else None,
                }
            )
        print(f"[Gate 2 v2.0 1/6] P2_v2 ({len(p2_cells)} cells x {n_rep} reps) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # 3. N10_ZOH_ALTERNATION_INDEPENDENT v2.0 (5 arquetipos primarios + sensibilidades k=1 y DPI)
        t_st = time.perf_counter()
        n10_jobs_spec: List[Tuple[GridDesign, str, float, bool]] = [
            (des, "primary_gamma_k2_tanh", 2.0, False) for des in n10_targets
        ] + [
            (arch16["G13_QUARTERLY_168_BAROMETER"], "sensitivity_exp_k1_tanh", 1.0, False),
            (arch16["G14_QUARTERLY_124_PRES_POLL"], "sensitivity_gamma_k2_dpi_discrete", 2.0, True),
        ]
        n10_cells: List[Dict[str, Any]] = []
        for des, var_name, k_sp, dpi_m in n10_jobs_spec:
            chunks = _split_chunks(n_rep, n_chunks)
            tag = f"N10V2|{des.design_id}|{var_name}"
            jobs = [(des, "GSJS", cfg.master_seed, tag, ch, k_sp, dpi_m, cfg_dict) for ch in chunks]
            res_list = list(pool.map(_run_n10_v2_chunk, jobs))
            tot = sum(r["n"] for r in res_list)
            c_h = sum(r["cyc_hits"] for r in res_list)
            h_h = sum(r["chir_hits"] for r in res_list)
            n10_cells.append(
                {
                    "design_id": des.design_id,
                    "variant": var_name,
                    "is_primary_gate_cell": var_name == "primary_gamma_k2_tanh",
                    "n_replicates": tot,
                    "cycle_hits": c_h,
                    "cycle_fpr": round(c_h / tot, 4),
                    "cycle_fpr_ci95": list(wilson_ci_95(c_h, tot)),
                    "chirality_hits": h_h,
                    "chirality_fpr": round(h_h / tot, 4),
                    "chirality_fpr_ci95": list(wilson_ci_95(h_h, tot)),
                }
            )
        print(f"[Gate 2 v2.0 2/6] N10_v2 ({len(n10_cells)} cells x {n_rep} reps) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # 4. N11_SECULAR_DRIFT_NONCRITICAL (Q6)
        t_st = time.perf_counter()
        n11_cells: List[Dict[str, Any]] = []
        for des in n11_targets:
            chunks = _split_chunks(n_rep, n_chunks)
            tag = f"N11V2|{des.design_id}"
            jobs = [(des, "GSJS", cfg.master_seed, tag, ch, n_surr_mc) for ch in chunks]
            res_list = list(pool.map(_run_n11_chunk, jobs))
            tot = sum(r["n"] for r in res_list)
            al = sum(r["alerts"] for r in res_list)
            ou_al = sum(r["ou_only_alerts"] for r in res_list)
            fpr_q6 = al / tot
            n11_cells.append(
                {
                    "design_id": des.design_id,
                    "n_replicates": tot,
                    "q6_composite_alerts": al,
                    "fpr_q6_composite": round(fpr_q6, 4),
                    "fpr_q6_ci95": list(wilson_ci_95(al, tot)),
                    "fpr_ou2d_only": round(ou_al / tot, 4),
                    "pass_fpr_le_005": bool(fpr_q6 <= 0.050),
                }
            )
        print(f"[Gate 2 v2.0 3/6] N11_Q6 ({len(n11_cells)} cells x {n_rep} reps) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # 5. Panel Nulls (N7_WDI, N12_ENP, N8_PANEL)
        # 5a. N7_WDI_MACRO_RETROSPECTIVE
        t_st = time.perf_counter()
        n7_chunks = _split_chunks(n_rep, n_chunks)
        n7_res = list(
            pool.map(
                _run_n7_wdi_chunk,
                [(g16_design, "GSJS", cfg.master_seed, "N7_WDI", ch, 6, n_surr_mc) for ch in n7_chunks],
            )
        )
        n7_tot = sum(r["n"] for r in n7_res)
        n7_raw = sum(r["raw_hits"] for r in n7_res)
        n7_mask = sum(r["wdi_masked_hits"] for r in n7_res)
        n7_tri = sum(r["triple_hits"] for r in n7_res)
        n7_fpr = n7_tri / n7_tot
        print(f"[Gate 2 v2.0 4/6] N7_WDI ({n7_tot} reps) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # 5b. N12_MECHANICAL_ENP_HAZARD (47 países x 12 eps = 564 episodios regulares > 500)
        t_st = time.perf_counter()
        n12_chunks = _split_chunks(n_rep, n_chunks)
        n12_res = list(
            pool.map(
                _run_n12_enp_chunk,
                [(cfg.master_seed, "N12_ENP", ch, 47, 12, n_surr_mc, 0) for ch in n12_chunks],
            )
        )
        n12_tot = sum(r["n"] for r in n12_res)
        n12_cr = sum(r["crude_hits"] for r in n12_res)
        n12_net = sum(r["net_hits"] for r in n12_res)
        n12_enp = sum(r["enp_hits"] for r in n12_res)
        n12_fpr = n12_net / n12_tot
        print(f"[Gate 2 v2.0 5/6] N12_ENP ({n12_tot} reps) done in {time.perf_counter()-t_st:.1f}s", flush=True)

        # 5c. N8_PANEL_MONOTONE_COUPLED (Q5 Paso 1, B=199 en --full para resolución 0.005)
        t_st = time.perf_counter()
        n8_chunks = _split_chunks(n_rep, n_chunks)
        n8_surr = 49 if quick else 199
        n8_res = list(
            pool.map(
                _run_n8_panel_chunk,
                [(cfg.master_seed, "N8_PANEL_Q5", ch, 18, 30, n8_surr) for ch in n8_chunks],
            )
        )
        n8_tot = sum(r["n"] for r in n8_res)
        n8_fp = sum(r["step1_hits"] for r in n8_res)
        n8_null_viol = sum(r["null_sym_violations"] for r in n8_res)
        n8_fpr = n8_fp / n8_tot
        print(f"[Gate 2 v2.0 6/6] N8_Panel ({n8_tot} reps) done in {time.perf_counter()-t_st:.1f}s | total_mc={time.perf_counter()-t_all:.1f}s", flush=True)

    # Regla automática AutoDowngradeTo3B (R-G2-V2-1) sobre las 5 celdas primarias
    prim_n10 = [c for c in n10_cells if c["is_primary_gate_cell"]]
    max_n10_cyc = max(float(c["cycle_fpr"]) for c in prim_n10)
    max_n10_chir = max(float(c["chirality_fpr"]) for c in prim_n10)
    signed_approval_promoted = bool(max_n10_cyc <= 0.050 and max_n10_chir <= 0.050)
    auto_downgrade = not signed_approval_promoted

    max_n11_fpr = max(float(c["fpr_q6_composite"]) for c in n11_cells)
    n11_pass = bool(max_n11_fpr <= 0.050)
    pan_pass = bool(n7_fpr <= 0.050 and n12_fpr <= 0.050 and n8_fpr <= 0.050 and n8_null_viol == 0)

    # 6. Calibración empírica autorizada (USA + S1_DEV <= 1995, CERO S2_OOS)
    empirical_cal = run_empirical_s1dev_and_usa_calibration(
        root, cfg, seismograph_surrogates=49 if quick else 199
    )

    additive_sha = {rel: sha256_file(root / rel) for rel in ADDITIVE_V20_ENGINE_MODULES}

    payload: Dict[str, Any] = {
        "schema_version": "gate2_v2_0_calibration_v2.0",
        "preregistro_v2_0_sealed": False,
        "run_mode": "quick" if quick else "full",
        "master_seed": int(cfg.master_seed),
        "n_replicates_per_cell": int(n_rep),
        "plane_registry_v20_sha256": plane_registry_v20_sha256(),
        "additive_v20_engine_sha256": additive_sha,
        "new_archetypes_g13_g16": [
            {
                "design_id": d.design_id,
                "clock_type": d.clock_type,
                "n_obs": int(d.t_years.size),
                "span_yr": round(float(d.span_yr), 3),
                "pair_mode": d.pair_mode,
            }
            for d in default_v20_archetypes(seed=cfg.master_seed)
        ],
        "g16_panel_spec": {
            "design_id": G16_PANEL_SPEC.design_id,
            "n_countries": G16_PANEL_SPEC.n_countries,
            "n_regular_cabinet_episodes_min": G16_PANEL_SPEC.n_regular_cabinet_episodes_min,
            "target_questions": list(G16_PANEL_SPEC.target_questions),
        },
        "p2_thermostat_v2_certification": {
            "analytical_scale_invariance": {
                "omega_ref_rad_per_yr": round(OMEGA_REF_V2, 10),
                "target_zeta_eff": round(TARGET_ZETA_EFF_V2, 8),
                "max_zeta_drift": float(max_zeta_drift),
                "max_sigma_inf_drift": float(max_sig_drift),
                "certified": bool(max_zeta_drift < 1e-12 and max_sig_drift < 1e-12),
                "span_checks": span_checks,
            },
            "power_cells": p2_cells,
        },
        "n10_v2_certification": {
            "cells": n10_cells,
            "max_fpr_cycle": round(max_n10_cyc, 4),
            "max_fpr_chirality": round(max_n10_chir, 4),
            "signed_approval_promoted_to_3a": signed_approval_promoted,
            "auto_downgrade_to_3b_triggered": auto_downgrade,
            "f1_primary_family_recommended": (
                "EXEC_APPROVAL_QUARTERLY" if signed_approval_promoted else "MARPOR_CABINET_SUPPLY"
            ),
        },
        "n11_secular_drift_certification": {
            "cells": n11_cells,
            "max_fpr_q6_alert": round(max_n11_fpr, 4),
            "certified_fpr_le_005": n11_pass,
        },
        "panel_nulls_certification": {
            "n7_wdi_macro_retrospective": {
                "n_replicates": n7_tot,
                "fpr_raw_unshielded": round(n7_raw / n7_tot, 4),
                "fpr_wdi_masked": round(n7_mask / n7_tot, 4),
                "fpr_wdi_triple_shield": round(n7_fpr, 4),
                "fpr_wdi_triple_shield_ci95": list(wilson_ci_95(n7_tri, n7_tot)),
                "pass_fpr_le_005": bool(n7_fpr <= 0.050),
            },
            "n12_mechanical_enp_hazard": {
                "n_replicates": n12_tot,
                "n_countries": 47,
                "n_regular_episodes_per_panel": 564,
                "fpr_crude_without_enp": round(n12_cr / n12_tot, 4),
                "fpr_net_enp_controlled": round(n12_fpr, 4),
                "fpr_net_enp_ci95": list(wilson_ci_95(n12_net, n12_tot)),
                "enp_driver_detection_rate": round(n12_enp / n12_tot, 4),
                "pass_fpr_le_005": bool(n12_fpr <= 0.050),
            },
            "n8_panel_monotone_coupled": {
                "n_replicates": n8_tot,
                "fpr_step1": round(n8_fpr, 4),
                "fpr_step1_ci95": list(wilson_ci_95(n8_fp, n8_tot)),
                "null_symmetry_hygiene_violations": int(n8_null_viol),
                "pass_fpr_le_005": bool(n8_fpr <= 0.050 and n8_null_viol == 0),
            },
            "all_panel_nulls_fpr_le_005": pan_pass,
        },
        "empirical_s1dev_usa_calibration": empirical_cal,
        "summary": {
            "p2_scale_invariance_pass": bool(max_zeta_drift < 1e-12 and max_sig_drift < 1e-12),
            "n10_v2_signed_approval_promoted_to_3a": signed_approval_promoted,
            "n10_v2_auto_downgrade_to_3b_triggered": auto_downgrade,
            "n11_q6_fpr_le_005_pass": n11_pass,
            "panel_nulls_q2_q4_q5_fpr_le_005_pass": pan_pass,
            "all_hard_gates_certified": bool(
                (max_zeta_drift < 1e-12 and max_sig_drift < 1e-12)
                and n11_pass
                and pan_pass
                and all(b["blocked_by_causal_class_violation"] for b in empirical_cal["q6_tipo_b_block_verifications"])
            ),
            "s2_oos_blindness_verified": bool(empirical_cal["s2_oos_tensors_accessed"] == 0),
            "preregistro_v2_0_sealed": False,
        },
    }

    if write_outputs:
        out_dir = root / "reports" / "gate2_v2_0"
        out_dir.mkdir(parents=True, exist_ok=True)
        json_p = out_dir / "gate2_v2_0_calibrated_thresholds.json"
        md_p = out_dir / "GATE2_V2_0_CALIBRATION_REPORT.md"
        write_json_lf(json_p, payload)
        write_text_lf(md_p, render_gate2_v20_markdown_report(payload))

    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Gate 2 v2.0 Oracle Certification & S1_DEV/USA Calibration (no seal).")
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--full", action="store_true", help="Certificación completa de 1,000 réplicas por celda.")
    mode_grp.add_argument("--quick", action="store_true", help="Ejecución rápida (40 réplicas) para smoke tests.")
    parser.add_argument("--replicates", type=int, default=1000, help="Número de réplicas en modo --full (default 1000).")
    parser.add_argument("--workers", type=int, default=4, help="Workers paralelos (default 4, respeta presupuesto 16GB RAM).")
    args = parser.parse_args(argv)

    payload = execute_gate2_v20(
        n_replicates=int(args.replicates),
        workers=int(args.workers),
        quick=bool(args.quick),
        write_outputs=True,
    )
    summ = payload["summary"]
    n10 = payload["n10_v2_certification"]
    n11 = payload["n11_secular_drift_certification"]
    pan = payload["panel_nulls_certification"]
    print(
        f"[Gate 2 v2.0 DONE] mode={payload['run_mode']} reps={payload['n_replicates_per_cell']} | "
        f"N10_v2(cyc={n10['max_fpr_cycle']:.4f}, chir={n10['max_fpr_chirality']:.4f}, "
        f"promoted_3A={n10['signed_approval_promoted_to_3a']}) | "
        f"N11_Q6(max_fpr={n11['max_fpr_q6_alert']:.4f}) | "
        f"Panels(N7={pan['n7_wdi_macro_retrospective']['fpr_wdi_triple_shield']:.4f}, "
        f"N12={pan['n12_mechanical_enp_hazard']['fpr_net_enp_controlled']:.4f}, "
        f"N8={pan['n8_panel_monotone_coupled']['fpr_step1']:.4f}) | "
        f"hard_gates={summ['all_hard_gates_certified']} | sealed={summ['preregistro_v2_0_sealed']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
