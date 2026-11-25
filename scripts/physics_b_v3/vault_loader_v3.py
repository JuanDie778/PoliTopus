"""Único punto autorizado de E/S sustantiva de `scripts/physics_b_v3/` (`RT-V3-12`).

Aislamiento AST estricto:
  - Este es el **ÚNICO** módulo de `scripts/physics_b_v3/` autorizado a importar `pandas`, `pyarrow`,
    `etl` o invocar `load_for_gate("G3", ...)` / `np.load`.
  - Ningún `pandas.DataFrame` sale jamás de este módulo: devuelve exclusivamente estructuras
    inmutables de NumPy / diccionarios Python (`LoadedPhysicsBV3VaultBundle`).

Candados físicos obligatorios:
  1. Exige `mode == "stage3_v3_global"` y verificación previa exitosa de `PREREGISTRO_v3.0_PHYSICS_B.json`
     + `.sha256` + cero deriva de código (`verify_preregistro_v30_seal`) ANTES de abrir cualquier archivo.
  2. Rechaza `{ESP, GBR, NOR, USA}` y cualquier país fuera de `VIRGIN_44_ISO3` (`SandboxContaminationErrorV3`).
  3. Aplica Regla Anti-Tony-Blair incondicional (`COL 1958–1974`, `GBR <= 1944`, `USA <= 1932`):
     lanza `ConstructValidityErrorV3` ante signo finito y excluye incondicionalmente incluso con
     `sign=None, pact=False`.
  4. Cero uso de la columna ideológica estática de `ParlGov` (verificado en tiempo de carga y por AST).
  5. Cero uso de `s(t) * raw_net`: en `EAD` lee exclusivamente `raw_net_ead_unsmoothed_qtr` sin signo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.parlgov import extract_parlgov_cabinet_episodes_v2, load_parlgov_election_shares
from etl.core.splits import load_for_gate, verify_splits_manifest_seal
from scripts.physics_b_v3 import (
    DEFAULT_CABINET_PANEL_V2_RELPATH,
    DEFAULT_PROJECT_ROOT_V3,
    DEFAULT_SPLITS_MANIFEST_V2_RELPATH,
    PARLGOV_VIRGIN_26,
    SANDBOX_4_EXCLUDED_SET,
    VIRGIN_44_ISO3,
    VIRGIN_44_SET,
    classify_stratum_v3,
    sha256_file_v3,
)
from scripts.physics_b_v3.exceptions_v3 import (
    ConstructValidityErrorV3,
    SandboxContaminationErrorV3,
    SignMultiplicationBannedError,
    VirginVaultQuarantineError,
)
from scripts.physics_b_v3.seal_prereg_v3 import verify_preregistro_v30_seal

DEFAULT_TAU_HALF_V3 = 4.0
DEFAULT_DEADZONE_RILE_V3 = 2.0
DEFAULT_TANH_SCALE_REL_V3 = 12.0
DEFAULT_VPARTY_DEADZONE_V3 = 0.15
DEFAULT_VPARTY_TANH_SCALE_V3 = 0.75

NATIVE_P_ODD_MOOD_FAMILIES_V3: frozenset[str] = frozenset(
    {
        "GBR_POLICY_MOOD_ANNUAL",
        "USA_MOOD_QUARTERLY",
        "ESP_CIS_SYMPATHY_QUARTERLY",
        "POLICY_MOOD_ANNUAL",
        "POLICY_MOOD_QUARTERLY",
    }
)


@dataclass
class VaultAccessAuditV3:
    mode: str
    prereg_sha256: str = ""
    opened_virgin_npz_relpaths: List[str] = field(default_factory=list)
    opened_secondary_npz_relpaths: List[str] = field(default_factory=list)
    opened_parquet_relpaths: List[str] = field(default_factory=list)
    opened_parlgov_sources: List[str] = field(default_factory=list)
    virgin_countries_loaded: List[str] = field(default_factory=list)
    sandbox_files_opened_count: int = 0
    non_sandbox_files_opened_count: int = 0
    anti_blair_excluded_count: int = 0
    gate2_slices_skipped_count: int = 0
    sensitivity_r2_skipped_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": str(self.mode),
            "prereg_sha256": str(self.prereg_sha256),
            "opened_virgin_npz_relpaths": sorted(set(self.opened_virgin_npz_relpaths)),
            "opened_secondary_npz_relpaths": sorted(set(self.opened_secondary_npz_relpaths)),
            "opened_parquet_relpaths": sorted(set(self.opened_parquet_relpaths)),
            "opened_parlgov_sources": sorted(set(self.opened_parlgov_sources)),
            "virgin_countries_loaded": sorted(set(self.virgin_countries_loaded)),
            "virgin_countries_loaded_count": len(set(self.virgin_countries_loaded)),
            "sandbox_files_opened_count": int(self.sandbox_files_opened_count),
            "non_sandbox_files_opened_count": int(self.non_sandbox_files_opened_count),
            "anti_blair_excluded_count": int(self.anti_blair_excluded_count),
            "gate2_slices_skipped_count": int(self.gate2_slices_skipped_count),
            "sensitivity_r2_skipped_count": int(self.sensitivity_r2_skipped_count),
        }


@dataclass(frozen=True)
class LoadedPhysicsBV3VaultBundle:
    mode: str
    prereg_sha256: str
    is_synthetic_override: bool
    h_b1_ead_wear_series: Tuple[Dict[str, Any], ...]
    h_b2_parl_elections: Tuple[Dict[str, Any], ...]
    h_b3_parl_votes: Tuple[Dict[str, Any], ...]
    h_b4_cabinet_episodes: Tuple[Dict[str, Any], ...]
    secondary_exploratory: Mapping[str, Any]
    audit: VaultAccessAuditV3


def assert_virgin_iso3_v3(
    iso3: str,
    *,
    context: str = "",
    allow_synthetic_codes: bool = False,
) -> str:
    """Rechaza cualquier país del sandbox `{ESP, GBR, NOR, USA}` o fuera de `VIRGIN_44_ISO3`."""
    iso = str(iso3).strip().upper()
    if iso in SANDBOX_4_EXCLUDED_SET:
        raise SandboxContaminationErrorV3(
            f"Bloqueo RT-V3-04: país sandbox '{iso}' prohibido en el pool virgen confirmatorio v3.0 ({context})."
        )
    if not allow_synthetic_codes and iso not in VIRGIN_44_SET:
        raise SandboxContaminationErrorV3(
            f"Bloqueo RT-V3-04: país '{iso}' no pertenece a VIRGIN_44_ISO3 ({context})."
        )
    return iso


def _assert_no_parlgov_static_ideology_columns(df: pd.DataFrame, context: str) -> None:
    for col in df.columns:
        low = str(col).strip().lower()
        if "left" in low and "right" in low:
            raise ConstructValidityErrorV3(
                f"Bloqueo Anti-Tony-Blair ParlGov ({context}): columna ideológica estática prohibida '{col}'."
            )


def is_in_anti_blair_window_v3(iso3: str, start_year: int) -> bool:
    iso = str(iso3).strip().upper()
    sy = int(start_year)
    return (
        (iso == "COL" and 1958 <= sy <= 1974)
        or (iso == "GBR" and sy <= 1944)
        or (iso == "USA" and sy <= 1932)
    )


def validate_and_filter_cabinet_episode_v3(
    row: Mapping[str, Any],
    *,
    allow_drop_sandbox_rows: bool = False,
    allow_synthetic_codes: bool = False,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Valida un episodio de gabinete bajo cuarentena sandbox + Regla Anti-Tony-Blair incondicional.
    Devuelve `(cleaned_row, None)` si se conserva, o `(None, exclusion_reason)` si se excluye.
    Lanza `SandboxContaminationErrorV3` o `ConstructValidityErrorV3` ante violaciones duras.
    """
    iso = str(row.get("country_iso3", "")).strip().upper()
    s_yr_raw = row.get("start_year")
    s_yr = 0
    if s_yr_raw is not None and not isinstance(s_yr_raw, bool):
        try:
            s_yr_f = float(s_yr_raw)
            if math.isfinite(s_yr_f):
                s_yr = int(s_yr_f)
        except (TypeError, ValueError):
            s_yr = 0
    b_sign = row.get("cabinet_ideology_bloc_sign")

    # 1. Guarda Anti-Tony-Blair estricta: signo finito en ventana prohibida SIEMPRE aborta
    in_ab = is_in_anti_blair_window_v3(iso, s_yr)
    if in_ab and b_sign is not None and not isinstance(b_sign, bool):
        is_fin = False
        try:
            is_fin = math.isfinite(float(b_sign))
        except (TypeError, ValueError):
            is_fin = False
        if is_fin:
            raise ConstructValidityErrorV3(
                f"Bloqueo Anti-Tony-Blair v3.0 (vault_loader): episodio {iso} {s_yr} "
                f"con signo ideológico finito {b_sign}."
            )

    # 2. Cuarentena Sandbox
    if iso in SANDBOX_4_EXCLUDED_SET:
        if allow_drop_sandbox_rows:
            return None, "sandbox_excluded"
        raise SandboxContaminationErrorV3(
            f"Bloqueo RT-V3-04: episodio de gabinete del país sandbox '{iso}' infiltrado en bóveda virgen."
        )
    if not allow_synthetic_codes and iso not in VIRGIN_44_SET:
        raise SandboxContaminationErrorV3(
            f"Bloqueo RT-V3-04: episodio de gabinete de país no-virgen '{iso}'."
        )

    # 3. Exclusión incondicional de ventanas Anti-Blair incluso si sign is None y pact is False
    if in_ab:
        return None, "anti_blair_window"

    return dict(row), None


def validate_bundle_no_sandbox_contamination_v3(bundle: LoadedPhysicsBV3VaultBundle) -> None:
    """Audita todos los brazos primarios y secundarios de un bundle contra contaminación sandbox."""
    allow_syn = bool(bundle.is_synthetic_override)
    for label, seq in (
        ("h_b1_ead_wear_series", bundle.h_b1_ead_wear_series),
        ("h_b2_parl_elections", bundle.h_b2_parl_elections),
        ("h_b3_parl_votes", bundle.h_b3_parl_votes),
        ("h_b4_cabinet_episodes", bundle.h_b4_cabinet_episodes),
    ):
        for rec in seq:
            assert_virgin_iso3_v3(str(rec.get("country_iso3", "")), context=label, allow_synthetic_codes=allow_syn)

    sec = bundle.secondary_exploratory or {}
    for sec_key in (
        "vparty_h_b1b_series",
        "h_b2_strict_pure_parl_elections",
        "h_b2_pres_term_limited_elections",
        "h_b2_special_cases_elections",
        "h_b3_incl_che_fra_votes",
        "native_p_odd_mood_series",
    ):
        for rec in sec.get(sec_key, ()):
            assert_virgin_iso3_v3(
                str(rec.get("country_iso3", "")),
                context=f"secondary.{sec_key}",
                allow_synthetic_codes=allow_syn,
            )


def _clean_scalar_v3(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        fv = float(val)
        return None if not math.isfinite(fv) else fv
    sv = str(val)
    if sv in {"<NA>", "NaT", "nan", "NaN", "None"}:
        return None
    return sv


def compute_centered_forcing_v3(
    t_elec: np.ndarray,
    r_cab: np.ndarray,
    r_parl: np.ndarray,
    *,
    deadzone: float = DEFAULT_DEADZONE_RILE_V3,
    tanh_scale: float = DEFAULT_TANH_SCALE_REL_V3,
) -> Dict[str, np.ndarray]:
    """Forzamiento causal centrado `Delta R = R_cab - R_parl` (cero *look-ahead*)."""
    te = np.ascontiguousarray(t_elec, dtype=np.float64)
    rc = np.ascontiguousarray(r_cab, dtype=np.float64)
    rp = np.ascontiguousarray(r_parl, dtype=np.float64)
    delta_r = rc - rp
    u_rel = np.tanh(delta_r / float(tanh_scale))
    s_rel = np.where(
        np.isfinite(delta_r),
        np.where(delta_r >= float(deadzone), 1.0, np.where(delta_r <= -float(deadzone), -1.0, 0.0)),
        math.nan,
    )
    return {"t_elec": te, "delta_r": delta_r, "u_rel": u_rel, "s_rel": s_rel}


def project_step_forcing_to_grid_v3(
    t_grid: np.ndarray,
    t_steps: np.ndarray,
    u_steps: np.ndarray,
    s_steps: np.ndarray,
    *,
    tau_half_yr: float = DEFAULT_TAU_HALF_V3,
) -> Dict[str, np.ndarray]:
    """
    Proyecta forzamiento ZOH estrictamente causal (`t_step <= t`) e integra analíticamente `E_tau` y `T_bloc`.
    Reglas estrictas anti-look-ahead y anti-propagación de `NaN`:
      1. Para todo `t < t_steps[0]` (`idx < 0`), emite `NaN` en `(u, s, e_tau, t_bloc)` (jamás proyecta
         la primera elección hacia atrás en el pasado).
      2. Si un paso interior tiene `u_steps[k]` no finito (`NaN`), el stock `E_tau` decae hacia `0.0`
         sin envenenar pasos posteriores `j > k`, mientras el paso faltante emite `NaN` en la malla.
    """
    tg = np.ascontiguousarray(t_grid, dtype=np.float64)
    ts = np.ascontiguousarray(t_steps, dtype=np.float64)
    us = np.ascontiguousarray(u_steps, dtype=np.float64)
    ss = np.ascontiguousarray(s_steps, dtype=np.float64)
    n = tg.size
    m = ts.size
    if m == 0:
        raise ValueError("Secuencia de forzamiento vacía.")
    finite_t = np.isfinite(ts)
    if not bool(np.all(finite_t)):
        ts = ts[finite_t]
        us = us[finite_t]
        ss = ss[finite_t]
        m = int(ts.size)
        if m == 0:
            nan_arr = np.full(n, math.nan, dtype=np.float64)
            return {
                "u": nan_arr.copy(),
                "s": nan_arr.copy(),
                "e_tau": nan_arr.copy(),
                "t_bloc": nan_arr.copy(),
            }
    if m >= 2 and bool(np.any(np.diff(ts) < 0.0)):
        ord_s = np.argsort(ts, kind="mergesort")
        ts = ts[ord_s]
        us = us[ord_s]
        ss = ss[ord_s]

    gamma = math.log(2.0) / max(float(tau_half_yr), 0.25)
    e_at_step = np.empty(m, dtype=np.float64)
    u0_eff = float(us[0]) if math.isfinite(float(us[0])) else 0.0
    e_cur = u0_eff * (1.0 - math.exp(-gamma * 4.0))
    e_at_step[0] = e_cur
    for k in range(m - 1):
        dt_k = max(0.0, float(ts[k + 1] - ts[k]))
        u_k_raw = float(us[k])
        u_k_eff = u_k_raw if math.isfinite(u_k_raw) else 0.0
        e_cur = u_k_eff + (e_cur - u_k_eff) * math.exp(-gamma * dt_k)
        e_at_step[k + 1] = e_cur

    streak_start = np.empty(m, dtype=np.float64)
    streak_start[0] = float(ts[0]) if math.isfinite(float(ss[0])) else math.nan
    for k in range(1, m):
        sk = float(ss[k])
        sk_prev = float(ss[k - 1])
        if not math.isfinite(sk):
            streak_start[k] = math.nan
        elif math.isfinite(sk_prev) and sk != 0.0 and sk == sk_prev and math.isfinite(float(streak_start[k - 1])):
            streak_start[k] = streak_start[k - 1]
        else:
            streak_start[k] = float(ts[k])

    u_out = np.full(n, math.nan, dtype=np.float64)
    s_out = np.full(n, math.nan, dtype=np.float64)
    e_out = np.full(n, math.nan, dtype=np.float64)
    t_bloc_out = np.full(n, math.nan, dtype=np.float64)

    for i in range(n):
        ti = float(tg[i])
        if not math.isfinite(ti):
            continue
        idx = int(np.searchsorted(ts, ti, side="right")) - 1
        if idx < 0:
            # Estrictamente causal: sin observación previa -> NaN (cero look-ahead)
            continue
        u_k = float(us[idx])
        s_k = float(ss[idx])
        if not math.isfinite(u_k):
            continue
        dt_rem = max(0.0, ti - float(ts[idx]))
        e_val = u_k + (float(e_at_step[idx]) - u_k) * math.exp(-gamma * dt_rem)
        u_out[i] = u_k
        s_out[i] = s_k
        e_out[i] = float(e_val)
        if math.isfinite(s_k) and math.isfinite(float(streak_start[idx])):
            t_bloc_out[i] = max(0.0, ti - float(streak_start[idx]))

    return {"u": u_out, "s": s_out, "e_tau": e_out, "t_bloc": t_bloc_out}


def segment_mandates_from_sawtooth_v3(sawtooth: np.ndarray, t_years: Optional[np.ndarray] = None) -> np.ndarray:
    """Segmenta mandatos discretos a partir del contador de tenencia (sin interpolar huecos > 2 años)."""
    sw = np.ascontiguousarray(sawtooth, dtype=np.float64)
    t_arr = np.ascontiguousarray(t_years, dtype=np.float64) if t_years is not None else None
    n = sw.size
    mids = np.zeros(n, dtype=np.int32)
    cur = 0
    for i in range(1, n):
        s0, s1 = float(sw[i - 1]), float(sw[i])
        if not (math.isfinite(s0) and math.isfinite(s1)):
            cur += 1
        else:
            a0, a1 = abs(s0), abs(s1)
            sign_flip = (s0 * s1) < -1e-9
            drop_reset = a1 + 0.15 < a0
            big_gap = bool(t_arr is not None and (float(t_arr[i] - t_arr[i - 1]) > 2.0))
            if sign_flip or drop_reset or big_gap:
                cur += 1
        mids[i] = cur
    return mids


def _build_parlgov_incumbent_vote_loss_v3(
    iso: str,
    shares_df: pd.DataFrame,
    cabs_df: pd.DataFrame,
    marpor_forcing: Mapping[str, np.ndarray],
) -> Dict[str, Any]:
    """Reconstruye `Delta V_inc(t_e)` estrictamente en primeras diferencias (`is_vote_change_diff=True`)."""
    sh = shares_df[shares_df["country_iso3"] == iso].copy()
    cb = cabs_df[(cabs_df["country_iso3"] == iso) & (~cabs_df["caretaker_flag"].astype(bool))].copy()
    cb_sort_cols = ["start_t_years", "cabinet_id"] if "cabinet_id" in cb.columns else ["start_t_years"]
    cb = cb.sort_values(cb_sort_cols, kind="mergesort").reset_index(drop=True)

    elec_map: Dict[int, Tuple[float, Dict[int, float]]] = {}
    for eid, grp in sh.groupby("election_id"):
        t_yr = math.nan
        for raw_t in grp["t_years"]:
            try:
                cand_t = float(raw_t)
            except (TypeError, ValueError):
                continue
            if math.isfinite(cand_t):
                t_yr = cand_t
                break
        if not math.isfinite(t_yr):
            continue
        p_map: Dict[int, float] = {}
        for r in grp.itertuples(index=False):
            try:
                vs_f = float(r.eff_vote_share)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(vs_f):
                continue
            pid = int(r.parlgov_party_id)
            p_map[pid] = p_map.get(pid, 0.0) + vs_f
        if p_map:
            elec_map[int(eid)] = (t_yr, p_map)

    sorted_elecs = sorted(elec_map.items(), key=lambda kv: (kv[1][0], kv[0]))
    t_mp = np.ascontiguousarray(marpor_forcing["t_elec"], dtype=np.float64)
    u_mp = np.ascontiguousarray(marpor_forcing["u_rel"], dtype=np.float64)
    s_mp = np.ascontiguousarray(marpor_forcing["s_rel"], dtype=np.float64)
    strat = classify_stratum_v3(iso)
    if t_mp.size == 0:
        return {
            "country_iso3": iso,
            "stratum": strat["primary_stratum"],
            "is_vote_change_diff": True,
            "t_elec": t_mp,
            "delta_v_inc": np.empty(0, dtype=np.float64),
            "pre_tenure_yr": np.empty(0, dtype=np.float64),
            "pre_abs_e4": np.empty(0, dtype=np.float64),
            "bloc_signs": s_mp,
        }

    candidate_pairs: List[Tuple[float, int, int]] = []
    for k, te in enumerate(t_mp):
        te_f = float(te)
        if not math.isfinite(te_f):
            continue
        for idx_e, (_, (t_pg, _)) in enumerate(sorted_elecs):
            diff = abs(t_pg - te_f)
            if diff < 0.65:
                # Cuantización a 1e-9 años (~0.03 s) para evitar ruido IEEE-754 en empates equidistantes
                candidate_pairs.append((round(diff, 9), k, idx_e))
    candidate_pairs.sort()

    used_mp: set[int] = set()
    used_pg: set[int] = set()
    matched_pairs: List[Tuple[int, int]] = []
    for _, k, idx_e in candidate_pairs:
        if k in used_mp or idx_e in used_pg:
            continue
        te_k = float(t_mp[k])
        t_pg_e = float(sorted_elecs[idx_e][1][0])
        if any(
            (te_k - float(t_mp[kp])) * (t_pg_e - float(sorted_elecs[ip][1][0])) < 0.0
            for kp, ip in matched_pairs
        ):
            continue
        used_mp.add(k)
        used_pg.add(idx_e)
        matched_pairs.append((k, idx_e))

    dv_out = np.full(t_mp.size, math.nan, dtype=np.float64)
    for k, best_idx in sorted(matched_pairs):
        if best_idx == 0:
            continue
        _, (t_cur, map_cur) = sorted_elecs[best_idx]
        _, (_, map_prev) = sorted_elecs[best_idx - 1]
        prev_cabs = cb[cb["start_t_years"] < t_cur - 0.05]
        if prev_cabs.empty:
            continue
        inc_row = prev_cabs.iloc[-1]
        inc_party_ids = list(dict.fromkeys(int(spec[0]) for spec in inc_row["cabinet_party_specs"]))
        if not inc_party_ids:
            continue
        v_prev = sum(map_prev.get(pid, 0.0) for pid in inc_party_ids)
        v_cur = sum(map_cur.get(pid, 0.0) for pid in inc_party_ids)
        if math.isfinite(v_prev) and math.isfinite(v_cur) and v_prev > 1.0:
            dv_out[k] = float(v_cur - v_prev)

    proj_pre = project_step_forcing_to_grid_v3(
        t_mp - 0.01, t_mp, u_mp, s_mp, tau_half_yr=DEFAULT_TAU_HALF_V3
    )
    return {
        "country_iso3": iso,
        "stratum": strat["primary_stratum"],
        "is_vote_change_diff": True,
        "t_elec": t_mp,
        "delta_v_inc": dv_out,
        "pre_tenure_yr": proj_pre["t_bloc"],
        "pre_abs_e4": np.abs(proj_pre["e_tau"]),
        "bloc_signs": s_mp,
    }


def _select_longest_spell(entries: Sequence[Mapping[str, Any]]) -> Optional[Mapping[str, Any]]:
    if not entries:
        return None
    return sorted(
        entries,
        key=lambda e: (-int(e.get("n_obs", 0)), str(e.get("spell_id", "")), str(e.get("relpath", ""))),
    )[0]


def _load_verified_virgin_npz_v3(
    root: Path,
    manifest_path: Path,
    entry: Mapping[str, Any],
    *,
    audit: VaultAccessAuditV3,
    is_secondary: bool = False,
) -> Dict[str, Any]:
    rel = str(entry["relpath"]).replace("\\", "/")
    iso = assert_virgin_iso3_v3(str(entry.get("country_iso3", "")), context=f"npz_entry:{rel}")
    if "/sensitivity_r2/" in f"/{rel}".lower() or "/panels/s1_dev/" in f"/{rel}".lower():
        raise VirginVaultQuarantineError(f"Artefacto en cuarentena prohibido en Stage 3 v3.0: '{rel}'.")

    full_path = (root / rel).resolve()
    if not full_path.is_file():
        raise VirginVaultQuarantineError(f"Tensor virgen ausente en disco: '{rel}'.")
    actual_sha = sha256_file_v3(full_path).lower()
    expected_sha = str(entry.get("sha256", "")).lower()
    if not expected_sha or actual_sha != expected_sha:
        raise VirginVaultQuarantineError(
            f"Hash SHA-256 inválido en tensor virgen '{rel}' ({expected_sha[:12]} != {actual_sha[:12]})."
        )

    loaded = load_for_gate("G3", full_path, manifest_path=manifest_path, project_root=root)
    meta = dict(loaded["metadata"])
    arrays = loaded["arrays"]
    meta_iso = assert_virgin_iso3_v3(str(meta.get("country_iso3", "")), context=f"npz_meta:{rel}")
    if meta_iso != iso:
        raise VirginVaultQuarantineError(f"Descalce country_iso3 en '{rel}': {iso} != {meta_iso}.")

    ch_names = tuple(str(c) for c in meta.get("channel_names", []))
    audit.non_sandbox_files_opened_count += 1
    audit.virgin_countries_loaded.append(iso)
    if is_secondary:
        audit.opened_secondary_npz_relpaths.append(rel)
    else:
        audit.opened_virgin_npz_relpaths.append(rel)

    return {
        "iso3": iso,
        "relpath": rel,
        "spell_id": str(meta.get("spell_id", entry.get("spell_id", ""))),
        "family": str(meta.get("tensor_family", entry.get("tensor_family", ""))),
        "causal_class": str(meta.get("causal_class", "")),
        "channel_names": ch_names,
        "t_years": np.ascontiguousarray(arrays["t_years"], dtype=np.float64),
        "year_ref": np.ascontiguousarray(arrays["year_ref"], dtype=np.int32),
        "state_raw": np.ascontiguousarray(arrays["state_raw"], dtype=np.float64),
        "state_unbounded": np.ascontiguousarray(arrays["state_unbounded"], dtype=np.float64),
    }


def load_physics_b_v3_vault_bundle(
    *,
    project_root: Optional[Path] = None,
    prereg_path: Optional[Path] = None,
    code_root: Optional[Path] = None,
    calibration_path: Optional[Path] = None,
    level1_audit_path: Optional[Path] = None,
    mode: str = "stage3_v3_global",
    transform_mode: str = "raw_unsigned_only",
) -> LoadedPhysicsBV3VaultBundle:
    """
    Carga la bóveda confirmatoria de los `44` países vírgenes para Física B `v3.0`.
    Físicamente bloqueada salvo `mode == "stage3_v3_global"` con `PREREGISTRO_v3.0_PHYSICS_B.json`
    + `.sha256` + `zero_retuning` verificados.
    """
    if transform_mode != "raw_unsigned_only":
        raise SignMultiplicationBannedError(
            f"Bloqueo RT-V3-05: transform_mode='{transform_mode}' prohibido en vault_loader_v3."
        )
    if mode != "stage3_v3_global":
        raise VirginVaultQuarantineError(
            f"Bloqueo de bóveda virgen: prohibido abrir archivos vírgenes en modo '{mode}'."
        )

    root = (project_root or DEFAULT_PROJECT_ROOT_V3).resolve()
    seal_info = verify_preregistro_v30_seal(
        root,
        prereg_path=prereg_path,
        code_root=code_root,
        calibration_path=calibration_path,
        level1_audit_path=level1_audit_path,
    )
    prereg_sha = str(seal_info["prereg_sha256"])

    m_path = (root / DEFAULT_SPLITS_MANIFEST_V2_RELPATH).resolve()
    manifest_data = verify_splits_manifest_seal(m_path)
    gate2_auth_set = {str(r).replace("\\", "/") for r in manifest_data.get("gate2_authorized_relpaths", [])}

    audit = VaultAccessAuditV3(mode=mode, prereg_sha256=prereg_sha)

    # 1. Indexar tensores RC elegibles de los 44 países vírgenes (excluyendo sandbox, Gate 2, R2 y agregados)
    rc_by_iso_fam: Dict[str, Dict[str, List[Mapping[str, Any]]]] = {c: {} for c in VIRGIN_44_ISO3}
    for entry in sorted(manifest_data.get("tensors", []), key=lambda d: str(d.get("relpath", ""))):
        rel = str(entry.get("relpath", "")).replace("\\", "/")
        if not rel.lower().endswith(".npz"):
            continue
        if rel in gate2_auth_set or bool(entry.get("allowed_in_gate2", False)):
            audit.gate2_slices_skipped_count += 1
            continue
        if "/sensitivity_r2/" in f"/{rel}".lower() or str(entry.get("regime_rule", "")).upper() == "R2":
            audit.sensitivity_r2_skipped_count += 1
            continue
        if not rel.startswith("data/canonical/by_country/") or str(entry.get("verdict", "")) == "RECHAZADO":
            continue
        iso = str(entry.get("country_iso3", "")).strip().upper()
        if iso in SANDBOX_4_EXCLUDED_SET or iso not in VIRGIN_44_SET:
            continue
        fam = str(entry.get("tensor_family", ""))
        rc_by_iso_fam[iso].setdefault(fam, []).append(entry)

    # 2. Cargar MARPOR_CABINET_SUPPLY (Tipo A, 5 canales) para los países vírgenes elegibles
    marpor_forcing_by_iso: Dict[str, Dict[str, np.ndarray]] = {}
    for iso in VIRGIN_44_ISO3:
        mp_entry = _select_longest_spell(rc_by_iso_fam[iso].get("MARPOR_CABINET_SUPPLY", ()))
        if mp_entry is None or int(mp_entry.get("n_channels", 0)) != 5:
            continue
        mp = _load_verified_virgin_npz_v3(root, m_path, mp_entry, audit=audit, is_secondary=False)
        ch_map = {name: mp["state_raw"][:, i] for i, name in enumerate(mp["channel_names"])}
        if "cab_rile_weighted" not in ch_map or "parl_rile_weighted" not in ch_map:
            raise VirginVaultQuarantineError(f"MARPOR_CABINET_SUPPLY sin canales cab/parl en '{iso}'.")
        marpor_forcing_by_iso[iso] = compute_centered_forcing_v3(
            mp["t_years"],
            ch_map["cab_rile_weighted"],
            ch_map["parl_rile_weighted"],
            deadzone=DEFAULT_DEADZONE_RILE_V3,
            tanh_scale=DEFAULT_TANH_SCALE_REL_V3,
        )

    # 3. Identificar países elegibles EAD (>=4 mandatos) y cargar VPARTY_CABINET_SUPPLY solo cuando se usa
    #    (principio de mínima exposición de bóveda: únicamente EAD sin MARPOR para brazo secundario V-Party)
    ead_eligible_entries: Dict[str, Mapping[str, Any]] = {}
    for iso in VIRGIN_44_ISO3:
        ead_entry = _select_longest_spell(rc_by_iso_fam[iso].get("EAD_DYAD_APPROVAL_QUARTERLY", ()))
        if ead_entry is None:
            continue
        span_yr = float(ead_entry.get("t_end", 0.0)) - float(ead_entry.get("t_start", 0.0))
        if span_yr < 16.0 or int(ead_entry.get("n_obs", 0)) < 48:
            continue
        ead_eligible_entries[iso] = ead_entry

    vparty_forcing_by_iso: Dict[str, Dict[str, np.ndarray]] = {}
    for iso in sorted(ead_eligible_entries.keys()):
        if iso in marpor_forcing_by_iso:
            continue
        vp_entry = _select_longest_spell(rc_by_iso_fam[iso].get("VPARTY_CABINET_SUPPLY", ()))
        if vp_entry is None:
            continue
        vp = _load_verified_virgin_npz_v3(root, m_path, vp_entry, audit=audit, is_secondary=True)
        ch_map = {name: vp["state_raw"][:, i] for i, name in enumerate(vp["channel_names"])}
        if "vparty_cab_lr_weighted" in ch_map and "vparty_parl_lr_weighted" in ch_map:
            vparty_forcing_by_iso[iso] = compute_centered_forcing_v3(
                vp["t_years"],
                ch_map["vparty_cab_lr_weighted"],
                ch_map["vparty_parl_lr_weighted"],
                deadzone=DEFAULT_VPARTY_DEADZONE_V3,
                tanh_scale=DEFAULT_VPARTY_TANH_SCALE_V3,
            )

    # 4. Construir H_B1 (EAD sin signo, cero s(t)*raw_net) + brazo exploratorio V-Party
    h_b1_series: List[Dict[str, Any]] = []
    sec_vparty_b1b: List[Dict[str, Any]] = []
    for iso in sorted(ead_eligible_entries.keys()):
        ead_entry = ead_eligible_entries[iso]
        ead = _load_verified_virgin_npz_v3(root, m_path, ead_entry, audit=audit, is_secondary=False)
        ch_e = {name: ead["state_raw"][:, i] for i, name in enumerate(ead["channel_names"])}
        if "raw_net_ead_unsmoothed_qtr" not in ch_e or "exec_unsigned_tenure_qtr_sawtooth" not in ch_e:
            raise VirginVaultQuarantineError(f"EAD sin canales sin signo requeridos en '{iso}'.")
        te_q = ead["t_years"]
        raw_net = np.ascontiguousarray(ch_e["raw_net_ead_unsmoothed_qtr"], dtype=np.float64)
        mids_e = segment_mandates_from_sawtooth_v3(ch_e["exec_unsigned_tenure_qtr_sawtooth"], te_q)

        has_mp = iso in marpor_forcing_by_iso
        if has_mp:
            fc = marpor_forcing_by_iso[iso]
            proj_c = project_step_forcing_to_grid_v3(
                te_q, fc["t_elec"], fc["u_rel"], fc["s_rel"], tau_half_yr=DEFAULT_TAU_HALF_V3
            )
            abs_u_mp = np.abs(proj_c["u"])
        else:
            abs_u_mp = np.full(te_q.size, math.nan, dtype=np.float64)

        h_b1_series.append(
            {
                "country_iso3": iso,
                "stratum": classify_stratum_v3(iso)["primary_stratum"],
                "has_marpor_forcing": has_mp,
                "t_years": te_q,
                "raw_approval": raw_net,
                "mandate_ids": mids_e,
                "abs_u_rel": abs_u_mp,
            }
        )

        # Sensibilidad exploratoria secundaria V-Party (o MARPOR) para H_B1b
        if has_mp:
            sec_vparty_b1b.append(
                {
                    "country_iso3": iso,
                    "forcing_source": "MARPOR",
                    "t_years": te_q,
                    "raw_approval": raw_net,
                    "mandate_ids": mids_e,
                    "abs_u_rel": abs_u_mp,
                }
            )
        elif iso in vparty_forcing_by_iso:
            vp_fc = vparty_forcing_by_iso[iso]
            proj_vp = project_step_forcing_to_grid_v3(
                te_q, vp_fc["t_elec"], vp_fc["u_rel"], vp_fc["s_rel"], tau_half_yr=DEFAULT_TAU_HALF_V3
            )
            sec_vparty_b1b.append(
                {
                    "country_iso3": iso,
                    "forcing_source": "VPARTY_EXPLORATORY",
                    "t_years": te_q,
                    "raw_approval": raw_net,
                    "mandate_ids": mids_e,
                    "abs_u_rel": np.abs(proj_vp["u"]),
                }
            )

    # 5. Construir H_B2 (PARL_NO_TERM_LIMIT primario + estratos secundarios separados)
    h_b2_primary: List[Dict[str, Any]] = []
    sec_h_b2_strict: List[Dict[str, Any]] = []
    sec_h_b2_pres: List[Dict[str, Any]] = []
    sec_h_b2_special: List[Dict[str, Any]] = []
    for iso in VIRGIN_44_ISO3:
        if iso not in marpor_forcing_by_iso:
            continue
        fc = marpor_forcing_by_iso[iso]
        n_el = int(fc["t_elec"].size)
        if n_el < 10:
            continue
        strat = classify_stratum_v3(iso)
        rec_b2 = {
            "country_iso3": iso,
            "stratum": strat["primary_stratum"],
            "has_exec_term_limit": bool(strat["has_exec_term_limit"]),
            "is_executive_contest": np.ones(n_el, dtype=bool),
            "t_elec": fc["t_elec"],
            "bloc_signs": fc["s_rel"],
        }
        if strat["eligible_h_b2_primary_parl"]:
            h_b2_primary.append(rec_b2)
            if strat["eligible_h_b2_strict_pure_parl"]:
                sec_h_b2_strict.append(rec_b2)
        elif strat["primary_stratum"] == "PRES_TERM_LIMITED":
            sec_h_b2_pres.append(rec_b2)
        else:
            sec_h_b2_special.append(rec_b2)

    # 6. Construir H_B3 (ParlGov x MARPOR sin left_right, is_vote_change_diff=True)
    shares_df = load_parlgov_election_shares(root, PARLGOV_VIRGIN_26)
    cabs_df = extract_parlgov_cabinet_episodes_v2(root, PARLGOV_VIRGIN_26)
    if shares_df.empty or cabs_df.empty:
        raise VirginVaultQuarantineError(
            "Faltan datos ParlGov Tipo A (view_election.csv / view_cabinet.csv / view_party.csv) para PARLGOV_VIRGIN_26."
        )
    _assert_no_parlgov_static_ideology_columns(shares_df, "parlgov_shares")
    _assert_no_parlgov_static_ideology_columns(cabs_df, "parlgov_cabinets")
    for df_lbl, df_pg in (("shares", shares_df), ("cabs", cabs_df)):
        if not df_pg.empty:
            found_isos = {str(x).strip().upper() for x in df_pg["country_iso3"].unique()}
            for fi in sorted(found_isos):
                assert_virgin_iso3_v3(fi, context=f"parlgov_{df_lbl}")
    audit.opened_parlgov_sources.extend(
        [
            "data/raw/parlgov/view_election.csv (filtered strictly to PARLGOV_VIRGIN_26)",
            "data/raw/parlgov/view_cabinet.csv (filtered strictly to PARLGOV_VIRGIN_26; zero static ideology)",
            "data/raw/parlgov/view_party.csv (party IDs only)",
        ]
    )
    audit.non_sandbox_files_opened_count += 3

    h_b3_primary: List[Dict[str, Any]] = []
    sec_h_b3_incl_che_fra: List[Dict[str, Any]] = []
    for iso in PARLGOV_VIRGIN_26:
        if iso not in marpor_forcing_by_iso:
            continue
        v_rec = _build_parlgov_incumbent_vote_loss_v3(iso, shares_df, cabs_df, marpor_forcing_by_iso[iso])
        sec_h_b3_incl_che_fra.append(v_rec)
        if classify_stratum_v3(iso)["eligible_h_b2_primary_parl"]:
            h_b3_primary.append(v_rec)

    # 7. Construir H_B4 (cabinet_episodes_v2_0.parquet: 44 países vírgenes, Anti-Blair incondicional)
    cab_path = (root / DEFAULT_CABINET_PANEL_V2_RELPATH).resolve()
    by_rel = {str(e["relpath"]).replace("\\", "/"): e for e in manifest_data.get("tensors", [])}
    cab_entry = by_rel.get(DEFAULT_CABINET_PANEL_V2_RELPATH)
    if cab_entry is None or not cab_path.is_file():
        raise VirginVaultQuarantineError("Falta panel 'cabinet_episodes_v2_0.parquet' en manifiesto o disco.")
    if sha256_file_v3(cab_path).lower() != str(cab_entry.get("sha256", "")).lower():
        raise VirginVaultQuarantineError("Hash SHA-256 inválido en 'cabinet_episodes_v2_0.parquet'.")
    cab_loaded = load_for_gate("G3", cab_path, manifest_path=m_path, project_root=root)
    cab_df = cab_loaded["dataframe"]
    _assert_no_parlgov_static_ideology_columns(cab_df, "cabinet_episodes_v2_0")
    audit.opened_parquet_relpaths.append(DEFAULT_CABINET_PANEL_V2_RELPATH)
    audit.non_sandbox_files_opened_count += 1

    h_b4_episodes: List[Dict[str, Any]] = []
    for raw_r in cab_df.to_dict(orient="records"):
        clean_r = {str(k): _clean_scalar_v3(v) for k, v in raw_r.items()}
        kept_r, exc_reason = validate_and_filter_cabinet_episode_v3(
            clean_r, allow_drop_sandbox_rows=True, allow_synthetic_codes=False
        )
        if kept_r is None:
            if exc_reason == "anti_blair_window":
                audit.anti_blair_excluded_count += 1
            continue
        audit.virgin_countries_loaded.append(str(kept_r["country_iso3"]).upper())
        h_b4_episodes.append(kept_r)
    h_b4_episodes.sort(
        key=lambda r: (
            str(r.get("country_iso3", "")),
            int(r.get("start_year") or 0),
            str(r.get("episode_id", "")),
        )
    )

    # 8. Series nativas P-odd Mood en países vírgenes (si existieran — segregadas en brazo secundario)
    native_p_odd_mood: List[Dict[str, Any]] = []
    for iso in VIRGIN_44_ISO3:
        for fam in sorted(NATIVE_P_ODD_MOOD_FAMILIES_V3):
            m_entry = _select_longest_spell(rc_by_iso_fam[iso].get(fam, ()))
            if m_entry is None or iso not in marpor_forcing_by_iso:
                continue
            md = _load_verified_virgin_npz_v3(root, m_path, m_entry, audit=audit, is_secondary=True)
            fc = marpor_forcing_by_iso[iso]
            proj_m = project_step_forcing_to_grid_v3(
                md["t_years"], fc["t_elec"], fc["u_rel"], fc["s_rel"], tau_half_yr=DEFAULT_TAU_HALF_V3
            )
            native_p_odd_mood.append(
                {
                    "country_iso3": iso,
                    "series_id": md["spell_id"],
                    "family": fam,
                    "causal_class": md["causal_class"],
                    "is_native_p_odd": True,
                    "s_times_raw_net_used": False,
                    "t_years": md["t_years"],
                    "m_series": np.ascontiguousarray(md["state_unbounded"][:, 0], dtype=np.float64),
                    "u_forcing": proj_m["u"],
                }
            )

    bundle = LoadedPhysicsBV3VaultBundle(
        mode=mode,
        prereg_sha256=prereg_sha,
        is_synthetic_override=False,
        h_b1_ead_wear_series=tuple(sorted(h_b1_series, key=lambda d: str(d["country_iso3"]))),
        h_b2_parl_elections=tuple(sorted(h_b2_primary, key=lambda d: str(d["country_iso3"]))),
        h_b3_parl_votes=tuple(sorted(h_b3_primary, key=lambda d: str(d["country_iso3"]))),
        h_b4_cabinet_episodes=tuple(h_b4_episodes),
        secondary_exploratory={
            "vparty_h_b1b_series": tuple(sorted(sec_vparty_b1b, key=lambda d: str(d["country_iso3"]))),
            "h_b2_strict_pure_parl_elections": tuple(
                sorted(sec_h_b2_strict, key=lambda d: str(d["country_iso3"]))
            ),
            "h_b2_pres_term_limited_elections": tuple(
                sorted(sec_h_b2_pres, key=lambda d: str(d["country_iso3"]))
            ),
            "h_b2_special_cases_elections": tuple(
                sorted(sec_h_b2_special, key=lambda d: str(d["country_iso3"]))
            ),
            "h_b3_incl_che_fra_votes": tuple(
                sorted(sec_h_b3_incl_che_fra, key=lambda d: str(d["country_iso3"]))
            ),
            "native_p_odd_mood_series": tuple(
                sorted(native_p_odd_mood, key=lambda d: (str(d["country_iso3"]), str(d["series_id"])))
            ),
        },
        audit=audit,
    )
    validate_bundle_no_sandbox_contamination_v3(bundle)
    return bundle
