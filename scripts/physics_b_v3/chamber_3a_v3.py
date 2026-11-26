"""Cámara `3A` Confirmatoria de Disparo Único para Física B `v3.0` (`44` Países Vírgenes).

Aislamiento AST (`RT-V3-12`):
  - Cero `pandas`, cero `pyarrow`, cero `etl`, cero `np.load`, cero `hash()`.
  - Determinismo bit a bit invariante ante `PYTHONHASHSEED` (`sorted()` + semillas `BLAKE2b`,
    cero marcas de reloj de pared ni rutas absolutas locales en los artefactos JSON sellados).

Emite exactamente `4` artefactos JSON RFC 8259 (LF) + sellos `.sha256` bajo `<output_root>/chamber_3a/`:
  1. `3a_v3_primary_panels.json` (+ `.sha256`)
  2. `3a_v3_fdr_ledger.json` (+ `.sha256`, `require_canonical_6=True`, `m = 6`, `PB-1..PB-6`)
  3. `3a_v3_secondary_exploratory.json` (+ `.sha256`, `BRAZO_EXPLORATORIO_SECUNDARIO_V3`, excluido de `BH-FDR`)
  4. `3a_v3_execution_receipt.json` (+ `.sha256`, candado de disparo único `MasterRunV3AlreadySealedError`)
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

from scripts.physics_b_v3 import (
    DEFAULT_OUTPUT_V3_RELPATH,
    DEFAULT_PROJECT_ROOT_V3,
    SANDBOX_4_EXCLUDED,
    SCHEMA_VERSION_V3,
    STAGE_ID_V3,
    VIRGIN_44_ISO3,
    write_sealed_json_v3,
)
from scripts.physics_b_v3.exceptions_v3 import (
    MasterRunV3AlreadySealedError,
    SignMultiplicationBannedError,
    ZeroRetuningV3ViolationError,
)
from scripts.physics_b_v3.seal_prereg_v3 import verify_preregistro_v30_seal
from scripts.physics_b_v3.vault_loader_v3 import (
    LoadedPhysicsBV3VaultBundle,
    load_physics_b_v3_vault_bundle,
    validate_bundle_no_sandbox_contamination_v3,
)
from scripts.physics_b_v3_panel import (
    compute_bh_fdr_ledger_v3,
    deterministic_seed_v3,
    evaluate_h_b1_within_term_wear_panel,
    evaluate_h_b2_weibull_hazard_panel,
    evaluate_h_b3_vote_loss_panel,
    evaluate_h_b4_cabinet_survival_panel,
)

PRIMARY_ARTIFACT_NAMES_V3 = (
    "3a_v3_primary_panels.json",
    "3a_v3_fdr_ledger.json",
    "3a_v3_secondary_exploratory.json",
    "3a_v3_execution_receipt.json",
)


def _walkforward_native_p_odd_skill_oos(
    m_series: np.ndarray,
    u_forcing: np.ndarray,
    *,
    horizon: int = 4,
    min_train_floor: int = 20,
) -> Dict[str, Any]:
    """Walk-forward causal estricto (`H1_THERMO` vs `H0_OU`) para series nativas `P-odd` `Mood` (secundario)."""
    m_raw = np.ascontiguousarray(m_series, dtype=np.float64)
    u_raw = np.ascontiguousarray(u_forcing, dtype=np.float64)
    if m_raw.ndim != 1 or u_raw.ndim != 1 or m_raw.size != u_raw.size:
        return {"status": "LENGTH_MISMATCH", "n_obs": 0, "n_eval": 0, "skill_oos": None, "mean_gamma_oos": None}
    valid = np.isfinite(m_raw) & np.isfinite(u_raw)
    m_v = m_raw[valid]
    u_v = u_raw[valid]
    n = int(m_v.size)
    h = int(horizon)
    if n <= h + min_train_floor + 6 or float(np.std(m_v)) < 1e-10 or float(np.std(u_v)) < 1e-10:
        return {"status": "INSUFFICIENT_N", "n_obs": n, "n_eval": 0, "skill_oos": None, "mean_gamma_oos": None}

    ms = (m_v - float(np.mean(m_v))) / float(np.std(m_v))
    us = (u_v - float(np.mean(u_v))) / float(np.std(u_v))
    n_pairs = n - h
    min_tr = max(int(min_train_floor), int(math.floor(0.35 * n_pairs)))
    k_start = min_tr + h
    if k_start >= n_pairs - 4:
        return {"status": "INSUFFICIENT_N", "n_obs": n, "n_eval": 0, "skill_oos": None, "mean_gamma_oos": None}

    xm = ms[:n_pairs]
    xe = us[:n_pairs]
    y = ms[h:]

    c_1 = np.arange(1, n_pairs + 1, dtype=np.float64)
    c_m = np.cumsum(xm)
    c_e = np.cumsum(xe)
    c_y = np.cumsum(y)
    c_mm = np.cumsum(xm * xm)
    c_ee = np.cumsum(xe * xe)
    c_me = np.cumsum(xm * xe)
    c_my = np.cumsum(xm * y)
    c_ey = np.cumsum(xe * y)

    ks = np.arange(k_start, n_pairs, dtype=np.int32)
    ends = ks - h
    n_tr = c_1[ends]
    mu_m = c_m[ends] / n_tr
    mu_e = c_e[ends] / n_tr
    mu_y = c_y[ends] / n_tr

    v_mm = np.maximum(c_mm[ends] - n_tr * mu_m * mu_m, 1e-10)
    v_ee = np.maximum(c_ee[ends] - n_tr * mu_e * mu_e, 1e-10)
    v_me = c_me[ends] - n_tr * mu_m * mu_e
    v_my = c_my[ends] - n_tr * mu_m * mu_y
    v_ey = c_ey[ends] - n_tr * mu_e * mu_y

    phi0 = v_my / (v_mm + 1e-6 * n_tr)
    yhat0 = mu_y + phi0 * (xm[ks] - mu_m)

    a11 = v_mm + 1e-4 * v_mm
    a22 = v_ee + 0.08 * v_ee + 1e-4 * n_tr
    det = np.maximum(a11 * a22 - v_me * v_me, 1e-12)
    phi1 = (a22 * v_my - v_me * v_ey) / det
    b_e = (-v_me * v_my + a11 * v_ey) / det
    b_e_eff = np.minimum(b_e, 0.0)
    yhat1 = mu_y + phi1 * (xm[ks] - mu_m) + b_e_eff * (xe[ks] - mu_e)

    yk = y[ks]
    mse0 = float(np.mean((yk - yhat0) ** 2))
    mse1 = float(np.mean((yk - yhat1) ** 2))
    skill = 1.0 - (mse1 / max(mse0, 1e-15))
    return {
        "status": "OK",
        "n_obs": n,
        "n_eval": int(ks.size),
        "horizon_steps": h,
        "skill_oos": round(skill, 5),
        "mean_gamma_oos": round(float(-np.mean(b_e)), 5),
        "mse_h0": round(mse0, 6),
        "mse_h1": round(mse1, 6),
    }


def _summarize_special_cases_transitions(special_elecs: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for rec in sorted(special_elecs, key=lambda d: str(d.get("country_iso3", ""))):
        iso = str(rec["country_iso3"]).upper()
        sb = np.asarray(rec["bloc_signs"], dtype=np.float64)
        nz = sb[np.isfinite(sb) & (sb != 0.0)]
        flips = int(np.sum(nz[1:] != nz[:-1])) if nz.size >= 2 else 0
        out.append(
            {
                "country_iso3": iso,
                "stratum": str(rec.get("stratum", "")),
                "has_exec_term_limit": bool(rec.get("has_exec_term_limit", False)),
                "n_elections": int(sb.size),
                "n_nonzero_transitions": max(0, int(nz.size) - 1),
                "n_sign_flips": flips,
                "excluded_from_h_b2_primary": True,
            }
        )
    return out


def _evaluate_secondary_exploratory_arms(
    secondary: Mapping[str, Any],
    *,
    alpha_cal: float,
    n_boot: int,
    n_markov_sim: int,
    master_seed: int,
) -> Dict[str, Any]:
    """Evalúa todos los brazos exploratorios secundarios estrictamente fuera de `BH-FDR`."""
    rng_vp = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_SEC", master_seed, "VPARTY_B1B"))
    rng_st = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_SEC", master_seed, "HB2_STRICT_PARL"))
    rng_pr = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_SEC", master_seed, "HB2_PRES_LIMIT"))
    rng_b3 = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_SEC", master_seed, "HB3_INCL_CHE_FRA"))

    vp_series = sorted(secondary.get("vparty_h_b1b_series", ()), key=lambda d: str(d.get("country_iso3", "")))
    if vp_series:
        res_vp = evaluate_h_b1_within_term_wear_panel(
            vp_series, h_qtr=4, alpha_cal=alpha_cal, n_boot=n_boot, transform_mode="raw_unsigned_only", rng=rng_vp
        )
        res_vp["countries_included"] = [str(d["country_iso3"]).upper() for d in vp_series]
    else:
        res_vp = {"status": "NO_SERIES_AVAILABLE", "countries_included": []}

    strict_parl = sorted(
        secondary.get("h_b2_strict_pure_parl_elections", ()), key=lambda d: str(d.get("country_iso3", ""))
    )
    if strict_parl:
        res_strict = evaluate_h_b2_weibull_hazard_panel(
            strict_parl,
            required_stratum="PARL_NO_TERM_LIMIT",
            enforce_stratification_guard=True,
            alpha_cal=alpha_cal,
            n_markov_sim=n_markov_sim,
            n_boot_ci=0,
            n_boot_era=n_boot,
            compute_k_bc=True,
            rng=rng_st,
        )
        res_strict["countries_included"] = [str(d["country_iso3"]).upper() for d in strict_parl]
    else:
        res_strict = {"status": "NO_SERIES_AVAILABLE", "countries_included": []}

    pres_elecs = sorted(
        secondary.get("h_b2_pres_term_limited_elections", ()), key=lambda d: str(d.get("country_iso3", ""))
    )
    if pres_elecs:
        res_pres = evaluate_h_b2_weibull_hazard_panel(
            pres_elecs,
            required_stratum="PRES_TERM_LIMITED",
            enforce_stratification_guard=True,
            alpha_cal=alpha_cal,
            n_markov_sim=n_markov_sim,
            n_boot_ci=0,
            n_boot_era=n_boot,
            compute_k_bc=True,
            rng=rng_pr,
        )
        res_pres["countries_included"] = [str(d["country_iso3"]).upper() for d in pres_elecs]
    else:
        res_pres = {"status": "NO_SERIES_AVAILABLE", "countries_included": []}

    special_summary = _summarize_special_cases_transitions(secondary.get("h_b2_special_cases_elections", ()))

    b3_ext = sorted(secondary.get("h_b3_incl_che_fra_votes", ()), key=lambda d: str(d.get("country_iso3", "")))
    if b3_ext:
        res_b3_ext = evaluate_h_b3_vote_loss_panel(b3_ext, alpha_cal=alpha_cal, n_boot=n_boot, rng=rng_b3)
        res_b3_ext["countries_included"] = [str(d["country_iso3"]).upper() for d in b3_ext]
    else:
        res_b3_ext = {"status": "NO_SERIES_AVAILABLE", "countries_included": []}

    mood_raw_list = sorted(
        secondary.get("native_p_odd_mood_series", ()),
        key=lambda d: (str(d.get("country_iso3", "")), str(d.get("series_id", ""))),
    )
    mood_results: List[Dict[str, Any]] = []
    for rec in mood_raw_list:
        if rec.get("s_times_raw_net_used") is True or rec.get("is_native_p_odd") is not True:
            raise SignMultiplicationBannedError(
                f"Bloqueo RT-V3-05: serie Mood secundaria '{rec.get('series_id')}' viola prohibición "
                "de s(t)*raw_net o no es P-odd nativa."
            )
        wf = _walkforward_native_p_odd_skill_oos(rec["m_series"], rec["u_forcing"], horizon=int(rec.get("horizon", 4)))
        mood_results.append(
            {
                "country_iso3": str(rec["country_iso3"]).upper(),
                "series_id": str(rec.get("series_id", "")),
                "family": str(rec.get("family", "")),
                "causal_class": str(rec.get("causal_class", "B")),
                "epistemic_label": "BRAZO_EXPLORATORIO_SECUNDARIO_V3",
                "walkforward_skill_oos": wf,
            }
        )

    return {
        "schema_version": SCHEMA_VERSION_V3,
        "epistemic_label": "BRAZO_EXPLORATORIO_SECUNDARIO_V3",
        "included_in_bh_fdr": False,
        "primary_fdr_m_endpoints": 6,
        "vparty_h_b1b_sensitivity": res_vp,
        "h_b2_strict_pure_parl_sensitivity": res_strict,
        "h_b2_pres_term_limited_comparison": res_pres,
        "h_b2_special_cases_che_fra": special_summary,
        "h_b3_incl_che_fra_sensitivity": res_b3_ext,
        "native_p_odd_mood_skill_oos": {
            "status": "OK" if mood_results else "NO_NATIVE_P_ODD_MOOD_IN_VIRGIN_44",
            "n_series": len(mood_results),
            "series": mood_results,
        },
    }


def _finite_float_or_none(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    return fv if math.isfinite(fv) else None


def _extract_primary_6_endpoints(
    res_b1: Mapping[str, Any],
    res_b2: Mapping[str, Any],
    res_b3: Mapping[str, Any],
    res_b4: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    a1a = res_b1.get("arm_H_B1a_base_wear", {})
    a1b = res_b1.get("arm_H_B1b_hooke_theta2", {})
    a3a = res_b3.get("arm_H_B3a_cost_of_ruling_tenure", {})
    a3b = res_b3.get("arm_H_B3b_hooke_vote_loss", {})
    cox4 = res_b4.get("cox_ph_stratified", {})

    w1a = _finite_float_or_none(a1a.get("mean_wear_rate_per_yr"))
    th2 = _finite_float_or_none(a1b.get("theta2_hooke"))
    k2 = _finite_float_or_none(res_b2.get("k_weibull_hat"))
    ts2 = _finite_float_or_none(res_b2.get("t_score_cluster"))
    p3a = _finite_float_or_none(a3a.get("psi_tenure"))
    p3b = _finite_float_or_none(a3b.get("psi_hooke_e4"))
    b4_net = _finite_float_or_none(cox4.get("beta_era_net"))

    b1a_ok = bool(a1a.get("status") == "OK" and w1a is not None and w1a < 0.0)
    b1b_ok = bool(a1b.get("status") == "OK" and th2 is not None and th2 > 0.0)
    b2_ok = bool(
        res_b2.get("status") == "OK"
        and k2 is not None
        and k2 > 1.0
        and ts2 is not None
        and ts2 > 0.0
    )
    b3a_ok = bool(a3a.get("status") == "OK" and p3a is not None and p3a > 0.0)
    b3b_ok = bool(a3b.get("status") == "OK" and p3b is not None and p3b > 0.0)
    b4_ok = bool(res_b4.get("status") == "OK" and b4_net is not None)

    return [
        {
            "id": "PB-1",
            "hypothesis": "H_B1a",
            "p_value": a1a.get("p_combined"),
            "direction_ok": b1a_ok,
        },
        {
            "id": "PB-2",
            "hypothesis": "H_B1b",
            "p_value": a1b.get("p_combined"),
            "direction_ok": b1b_ok,
        },
        {
            "id": "PB-3",
            "hypothesis": "H_B2",
            "p_value": res_b2.get("p_combined"),
            "direction_ok": b2_ok,
        },
        {
            "id": "PB-4",
            "hypothesis": "H_B3a",
            "p_value": a3a.get("p_combined"),
            "direction_ok": b3a_ok,
        },
        {
            "id": "PB-5",
            "hypothesis": "H_B3b",
            "p_value": a3b.get("p_combined"),
            "direction_ok": b3b_ok,
        },
        {
            "id": "PB-6",
            "hypothesis": "H_B4",
            "p_value": cox4.get("p_two_sided_combined"),
            "direction_ok": b4_ok,
        },
    ]


def run_chamber_3a_v3(
    project_root: Optional[Path] = None,
    *,
    prereg_path: Optional[Path] = None,
    output_root: Optional[Path] = None,
    code_root: Optional[Path] = None,
    calibration_path: Optional[Path] = None,
    level1_audit_path: Optional[Path] = None,
    n_boot: int = 999,
    n_markov_sim: int = 999,
    n_boot_ci: int = 199,
    vault_bundle_override: Optional[LoadedPhysicsBV3VaultBundle] = None,
    redteam_passed_vectors: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Ejecutor confirmatorio determinista de disparo único para Cámara `3A v3.0`.
    Bloquea si falta sello válido (`PreregV3SealError`), hay deriva de código o de parámetros
    confirmatorios (`ZeroRetuningV3ViolationError`), o el directorio de salida ya fue sellado
    (`MasterRunV3AlreadySealedError`).
    """
    if int(n_boot) < 0 or int(n_markov_sim) < 0 or int(n_boot_ci) < 0:
        raise ValueError(
            f"Parámetros bootstrap/Markov negativos prohibidos: n_boot={n_boot}, "
            f"n_markov_sim={n_markov_sim}, n_boot_ci={n_boot_ci}."
        )

    root = (project_root or DEFAULT_PROJECT_ROOT_V3).resolve()
    out_root = (output_root or (root / DEFAULT_OUTPUT_V3_RELPATH)).resolve()
    c3a_dir = out_root / "chamber_3a"

    # 1. Verificación criptográfica del prerregistro v3.0 + cero deriva de código
    seal_info = verify_preregistro_v30_seal(
        root,
        prereg_path=prereg_path,
        code_root=code_root,
        calibration_path=calibration_path,
        level1_audit_path=level1_audit_path,
    )
    prereg = seal_info["prereg"]
    prereg_sha = str(seal_info["prereg_sha256"])

    # 2. Candado de disparo único: prohibido re-ejecutar sobre cámara o informe ya sellados (RT-V3-03)
    for fname in PRIMARY_ARTIFACT_NAMES_V3:
        fp = c3a_dir / fname
        if fp.exists() or fp.with_suffix(".sha256").exists():
            raise MasterRunV3AlreadySealedError(
                f"Bloqueo RT-V3-03: Cámara 3A v3.0 ya está sellada en '{c3a_dir.name}' "
                f"(archivo existente '{fname}'); prohibida la re-ejecución."
            )
    for rep_name in ("INFORME_STAGE3_PHYSICS_B.md", "INFORME_STAGE3_PHYSICS_B.sha256"):
        if (out_root / rep_name).exists():
            raise MasterRunV3AlreadySealedError(
                f"Bloqueo RT-V3-03: el directorio '{out_root.name}' ya contiene '{rep_name}'; prohibida la re-ejecución."
            )

    fp_cfg = prereg["frozen_parameters"]
    alpha_cal = float(fp_cfg["alpha_calibrated"])
    q_fdr = float(fp_cfg["q_fdr"])
    master_seed = int(fp_cfg["master_seed_v3"])
    h_qtr = int(fp_cfg["h_qtr_wear"])
    req_b_conf = int(fp_cfg["b_confirmatory_default"])
    req_b_ci = int(fp_cfg["b_ci_confirmatory_default"])

    # 2b. Candado zero-retuning sobre B confirmatorio en ejecución real sobre bóveda virgen
    if vault_bundle_override is None:
        if int(n_boot) != req_b_conf or int(n_markov_sim) != req_b_conf or int(n_boot_ci) != req_b_ci:
            raise ZeroRetuningV3ViolationError(
                "Bloqueo RT-V3-02 (zero-retuning): la ejecución confirmatoria real exige exactamente "
                f"n_boot={req_b_conf}, n_markov_sim={req_b_conf}, n_boot_ci={req_b_ci} "
                f"(recibido n_boot={n_boot}, n_markov_sim={n_markov_sim}, n_boot_ci={n_boot_ci})."
            )

    # 3. Cargar bóveda virgen (o validar override sintético con idéntica cuarentena sandbox)
    if vault_bundle_override is None:
        bundle = load_physics_b_v3_vault_bundle(
            project_root=root,
            prereg_path=prereg_path,
            code_root=code_root,
            calibration_path=calibration_path,
            level1_audit_path=level1_audit_path,
            mode="stage3_v3_global",
            transform_mode="raw_unsigned_only",
        )
    else:
        bundle = vault_bundle_override
        validate_bundle_no_sandbox_contamination_v3(bundle)

    # Ordenamiento explícito determinista (invariante ante PYTHONHASHSEED)
    b1_sorted = sorted(bundle.h_b1_ead_wear_series, key=lambda d: str(d["country_iso3"]))
    b2_sorted = sorted(bundle.h_b2_parl_elections, key=lambda d: str(d["country_iso3"]))
    b3_sorted = sorted(bundle.h_b3_parl_votes, key=lambda d: str(d["country_iso3"]))
    b4_sorted = sorted(
        bundle.h_b4_cabinet_episodes,
        key=lambda r: (
            str(r.get("country_iso3", "")),
            int(r.get("start_year") or 0),
            str(r.get("episode_id", "")),
        ),
    )

    # 4. Evaluación determinista de los 4 brazos primarios (BLAKE2b seeds)
    rng_b1 = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_3A", master_seed, "H_B1"))
    rng_b1_noche = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_3A", master_seed, "H_B1_NOCHE"))
    rng_b2 = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_3A", master_seed, "H_B2"))
    rng_b3 = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_3A", master_seed, "H_B3"))
    rng_b4 = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_3A", master_seed, "H_B4"))
    rng_b4_pg = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_3A", master_seed, "H_B4_PARLGOV"))
    rng_b4_dpi = np.random.default_rng(deterministic_seed_v3("STAGE3_V3_3A", master_seed, "H_B4_DPI"))

    res_b1 = evaluate_h_b1_within_term_wear_panel(
        b1_sorted, h_qtr=h_qtr, alpha_cal=alpha_cal, n_boot=int(n_boot), transform_mode="raw_unsigned_only", rng=rng_b1
    )
    b1_no_che = [r for r in b1_sorted if str(r["country_iso3"]).upper() != "CHE"]
    res_b1_no_che = evaluate_h_b1_within_term_wear_panel(
        b1_no_che,
        h_qtr=h_qtr,
        alpha_cal=alpha_cal,
        n_boot=int(n_boot),
        transform_mode="raw_unsigned_only",
        rng=rng_b1_noche,
    )

    res_b2 = evaluate_h_b2_weibull_hazard_panel(
        b2_sorted,
        required_stratum="PARL_NO_TERM_LIMIT",
        enforce_stratification_guard=True,
        alpha_cal=alpha_cal,
        n_markov_sim=int(n_markov_sim),
        n_boot_ci=int(n_boot_ci),
        n_boot_era=int(n_boot),
        compute_k_bc=True,
        rng=rng_b2,
    )

    res_b3 = evaluate_h_b3_vote_loss_panel(
        b3_sorted, alpha_cal=alpha_cal, n_boot=int(n_boot), rng=rng_b3
    )

    res_b4 = evaluate_h_b4_cabinet_survival_panel(
        b4_sorted, exclude_usa=True, alpha_cal=alpha_cal, n_boot=int(n_boot), include_diagnostics=True, rng=rng_b4
    )

    # Diagnósticos de homogeneidad H_B4 (ParlGov vs DPI, Weibull FE, 3 contrastes de era) — fuera de BH-FDR
    b4_parlgov = [r for r in b4_sorted if str(r.get("source_kind", "")).upper().startswith("PARLGOV")]
    b4_dpi = [r for r in b4_sorted if str(r.get("source_kind", "")).upper().startswith("DPI")]
    res_b4_parlgov = (
        evaluate_h_b4_cabinet_survival_panel(
            b4_parlgov, exclude_usa=True, alpha_cal=alpha_cal, n_boot=int(n_boot), include_diagnostics=False, rng=rng_b4_pg
        )
        if b4_parlgov
        else {"status": "NO_PARLGOV_EPISODES"}
    )
    res_b4_dpi = (
        evaluate_h_b4_cabinet_survival_panel(
            b4_dpi, exclude_usa=True, alpha_cal=alpha_cal, n_boot=int(n_boot), include_diagnostics=False, rng=rng_b4_dpi
        )
        if b4_dpi
        else {"status": "NO_DPI_EPISODES"}
    )

    # 5. Libro mayor BH-FDR canónico (m = 6, PB-1..PB-6, require_canonical_6=True)
    primary_endpoints = _extract_primary_6_endpoints(res_b1, res_b2, res_b3, res_b4)
    fdr_core = compute_bh_fdr_ledger_v3(
        primary_endpoints,
        alpha_cal=alpha_cal,
        q_fdr=q_fdr,
        require_canonical_6=True,
    )
    if fdr_core["m_endpoints"] != 6:
        raise ValueError(f"Error interno crítico: m_endpoints={fdr_core['m_endpoints']} != 6.")

    fdr_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION_V3,
        "stage_id": STAGE_ID_V3,
        "prereg_sha256": prereg_sha,
        "h_b4_verdict_mode": "DICHOTOMOUS_GLOBAL_BILATERAL_PB6",
        "secondary_exploratory_excluded_from_fdr": True,
        **fdr_core,
    }

    primary_panels_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION_V3,
        "stage_id": STAGE_ID_V3,
        "prereg_sha256": prereg_sha,
        "n_boot": int(n_boot),
        "n_markov_sim": int(n_markov_sim),
        "n_boot_ci": int(n_boot_ci),
        "countries_by_primary_arm": {
            "H_B1_ead": [str(r["country_iso3"]).upper() for r in b1_sorted],
            "H_B1b_ead_x_marpor": [str(r["country_iso3"]).upper() for r in b1_sorted if bool(r.get("has_marpor_forcing", False))],
            "H_B2_parl_no_limit": [str(r["country_iso3"]).upper() for r in b2_sorted],
            "H_B3_parl_votes": [str(r["country_iso3"]).upper() for r in b3_sorted],
            "H_B4_cabinets": sorted({str(r["country_iso3"]).upper() for r in b4_sorted}),
        },
        "arm_H_B1": {
            **res_b1,
            "diagnostic_H_B1b_excl_CHE": res_b1_no_che.get("arm_H_B1b_hooke_theta2", {}),
        },
        "arm_H_B2": res_b2,
        "arm_H_B3": res_b3,
        "arm_H_B4": {
            **res_b4,
            "verdict_mode": "DICHOTOMOUS_GLOBAL_BILATERAL_PB6",
            "homogeneity_diagnostics": {
                "excluded_from_bh_fdr": True,
                "parlgov_stratum_diagnostic": res_b4_parlgov,
                "dpi_stratum_diagnostic": res_b4_dpi,
                "weibull_fe_corroboration": res_b4.get("weibull_fe_right_censored", {}),
                "era_post1996_contrasts_3": {
                    "wear": res_b1.get("era_post1996_wear_contrast", {}),
                    "vote": res_b3.get("era_post1996_vote_contrast", {}),
                    "hazard": res_b2.get("era_post1996_hazard_contrast", {}),
                },
            },
        },
    }

    # 6. Brazos exploratorios secundarios estrictamente segregados fuera de BH-FDR
    secondary_payload = _evaluate_secondary_exploratory_arms(
        bundle.secondary_exploratory,
        alpha_cal=alpha_cal,
        n_boot=int(n_boot),
        n_markov_sim=int(n_markov_sim),
        master_seed=master_seed,
    )

    # 7. Escribir artefactos JSON RFC 8259 (LF) + .sha256 (recibo final escrito al último)
    c3a_dir.mkdir(parents=True, exist_ok=True)
    sha_panels = write_sealed_json_v3(c3a_dir / "3a_v3_primary_panels.json", primary_panels_payload)
    sha_fdr = write_sealed_json_v3(c3a_dir / "3a_v3_fdr_ledger.json", fdr_payload)
    sha_sec = write_sealed_json_v3(c3a_dir / "3a_v3_secondary_exploratory.json", secondary_payload)

    receipt_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION_V3,
        "stage_id": STAGE_ID_V3,
        "prereg_filename": seal_info["prereg_filename"],
        "prereg_sha256": prereg_sha,
        "single_shot_sealed": True,
        "is_synthetic_override": bool(bundle.is_synthetic_override),
        "n_boot": int(n_boot),
        "n_markov_sim": int(n_markov_sim),
        "n_boot_ci": int(n_boot_ci),
        "alpha_calibrated": alpha_cal,
        "q_fdr": q_fdr,
        "m_primary_endpoints": int(fdr_core["m_endpoints"]),
        "sandbox_4_excluded": list(SANDBOX_4_EXCLUDED),
        "virgin_44_expected_count": len(VIRGIN_44_ISO3),
        "redteam_passed_vectors": int(redteam_passed_vectors) if redteam_passed_vectors is not None else None,
        "vault_audit": bundle.audit.to_dict(),
        "hypothesis_verdicts": dict(fdr_core["hypothesis_verdicts"]),
        "kill_switches": dict(fdr_core["kill_switches"]),
        "artifact_sha256": {
            "3a_v3_fdr_ledger.json": sha_fdr,
            "3a_v3_primary_panels.json": sha_panels,
            "3a_v3_secondary_exploratory.json": sha_sec,
        },
    }
    sha_receipt = write_sealed_json_v3(c3a_dir / "3a_v3_execution_receipt.json", receipt_payload)

    return {
        "sealed": True,
        "schema_version": SCHEMA_VERSION_V3,
        "prereg_sha256": prereg_sha,
        "artifact_sha256": {
            "3a_v3_execution_receipt.json": sha_receipt,
            "3a_v3_fdr_ledger.json": sha_fdr,
            "3a_v3_primary_panels.json": sha_panels,
            "3a_v3_secondary_exploratory.json": sha_sec,
        },
        "hypothesis_verdicts": dict(fdr_core["hypothesis_verdicts"]),
        "kill_switches": dict(fdr_core["kill_switches"]),
        "m_primary_endpoints": int(fdr_core["m_endpoints"]),
    }
