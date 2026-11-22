"""Único punto autorizado de acceso a `data/canonical/` en `politopus/gate3/` (`v1.3.2`).

Cumple de forma estricta:
  1. Invocación exclusiva de `etl.core.splits.load_for_gate("G3", ...)` tras `verify_splits_manifest_seal`.
  2. Exclusión permanente de todas las rutas de `gate2_authorized_relpaths` (`28` rebanadas de Gate 2, `G3-RT9`).
  3. Doble Muro Físico `ScopeLockViolationError` (`G3-RT11`) cuando `scope == "usa-only"`:
     - Muro 1 (pre-lectura): rechaza toda ruta fuera de `by_country/USA/` (y `sensitivity_R2/by_country/USA/`),
       todo `.parquet` multi-país y cualquier entrada con `country_iso3 != "USA"` o `is_aggregate == True`.
     - Muro 2 (post-cabecera): verifica `country_iso3 == "USA"`, `not is_aggregate`, `not is_full_panel`.
  4. Separación estricta `primary_rc_tensors` vs `sensitivity_r2_tensors` (`by_country/USA/sensitivity_R2/`).
  5. Guardas §8.1 (`DerivativeGuardError`, `G3-RT5`), §8.2 (`CausalClassViolationError`, `G3-RT6`) y
     malla irregular `M2` (`IrregularGridError` en `F8` `CV_dt = 0.2045`, `G3-RT9`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from etl.core.splits import (
    QuarantineViolationError,
    load_for_gate,
    verify_splits_manifest_seal,
)
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliSeries, PoliTensorND
from politopus.gate3.contracts import Gate3Contracts
from politopus.gate3.exceptions import (
    CausalClassViolationError,
    DerivativeGuardError,
    Gate3IntegrityError,
    IrregularGridError,
    ScopeLockViolationError,
)
from politopus.planes import PlaneSpec, get_plane_spec_for_family, project_plane, tipo_a_plane_or_none
from politopus.surrogates import check_grid_cv

USA_ALLOWED_REL_PREFIXES: Tuple[str, ...] = (
    "data/canonical/by_country/USA/",
    "data/canonical/sensitivity_R2/by_country/USA/",
)


@dataclass
class VaultAccessAudit:
    scope: str
    opened_relpaths: List[str] = field(default_factory=list)
    opened_r2_relpaths: List[str] = field(default_factory=list)
    usa_files_opened_count: int = 0
    non_usa_files_opened_count: int = 0
    gate2_slices_skipped_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scope": self.scope,
            "opened_relpaths": sorted(self.opened_relpaths),
            "opened_r2_relpaths": sorted(self.opened_r2_relpaths),
            "usa_files_opened_count": int(self.usa_files_opened_count),
            "non_usa_files_opened_count": int(self.non_usa_files_opened_count),
            "gate2_slices_skipped_count": int(self.gate2_slices_skipped_count),
        }


@dataclass(frozen=True)
class LoadedVaultBundle:
    scope: str
    primary_rc_tensors: Tuple[PoliTensorND, ...]
    sensitivity_r2_tensors: Tuple[PoliTensorND, ...]
    audit: VaultAccessAudit


def _is_sensitivity_r2_relpath_or_meta(relpath: str, meta: Mapping[str, Any]) -> bool:
    rel_norm = f"/{relpath.replace(chr(92), '/')}"
    if "/sensitivity_R2/" in rel_norm or "/sensitivity_r2/" in rel_norm.lower():
        return True
    if str(meta.get("split_visibility", "")) == "SENSITIVITY_R2_QUARANTINED":
        return True
    if str(meta.get("regime_rule", "")).upper() == "R2":
        return True
    return False


def _enforce_wall1_pre_read(
    relpath: str,
    *,
    scope: str,
    gate2_auth_set: set[str],
    manifest_entry: Optional[Mapping[str, Any]] = None,
) -> None:
    rel_norm = relpath.replace("\\", "/").lstrip("/")
    if rel_norm in gate2_auth_set or "/panels/s1_dev/" in f"/{rel_norm}" or "/panels/s1_long_dev/" in f"/{rel_norm}":
        raise QuarantineViolationError(
            f"Bloqueo G3-RT9: la rebanada truncada de Gate 2 '{rel_norm}' está excluida permanentemente de Gate 3."
        )

    if scope == "usa-only":
        if rel_norm.lower().endswith(".parquet"):
            raise ScopeLockViolationError(
                f"Bloqueo G3-RT11 (Muro 1): paneles .parquet multi-país prohibidos en --scope usa-only ('{rel_norm}')."
            )
        if "/aggregates/" in f"/{rel_norm}":
            raise ScopeLockViolationError(
                f"Bloqueo G3-RT11 (Muro 1): agregados regionales prohibidos en --scope usa-only ('{rel_norm}')."
            )
        if not any(rel_norm.startswith(pref) for pref in USA_ALLOWED_REL_PREFIXES):
            raise ScopeLockViolationError(
                f"Bloqueo G3-RT11 (Muro 1): ruta '{rel_norm}' fuera del recinto autorizado USA ({USA_ALLOWED_REL_PREFIXES})."
            )
        if manifest_entry is not None:
            m_iso = str(manifest_entry.get("country_iso3", ""))
            if m_iso and m_iso != "USA":
                raise ScopeLockViolationError(
                    f"Bloqueo G3-RT11 (Muro 1): country_iso3='{m_iso}' != 'USA' en manifiesto ('{rel_norm}')."
                )
            if bool(manifest_entry.get("is_aggregate", False)) or bool(manifest_entry.get("is_full_panel", False)):
                raise ScopeLockViolationError(
                    f"Bloqueo G3-RT11 (Muro 1): agregado/panel prohibido en --scope usa-only ('{rel_norm}')."
                )


def load_single_gate3_tensor(
    artifact_path: Path,
    *,
    scope: str,
    contracts: Gate3Contracts,
    manifest_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
    audit: Optional[VaultAccessAudit] = None,
) -> PoliTensorND:
    """Carga un único tensor `.npz` para Gate 3 aplicando Muro 1, `load_for_gate('G3')`, SHA-256 y Muro 2."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    m_path = (manifest_path or (root / "data" / "canonical" / "splits_manifest.json")).resolve()
    manifest_data = verify_splits_manifest_seal(m_path)

    resolved_file = artifact_path.resolve()
    try:
        rel = resolved_file.relative_to(root).as_posix()
    except ValueError as exc:
        raise ScopeLockViolationError(
            f"Ruta '{resolved_file}' fuera de la raíz del proyecto '{root}'."
        ) from exc

    gate2_auth_set = {str(r).replace("\\", "/") for r in manifest_data.get("gate2_authorized_relpaths", [])}
    by_rel = {str(e["relpath"]).replace("\\", "/"): e for e in manifest_data.get("tensors", [])}
    m_entry = by_rel.get(rel)

    # Muro 1 (antes de tocar los bytes del .npz)
    _enforce_wall1_pre_read(rel, scope=scope, gate2_auth_set=gate2_auth_set, manifest_entry=m_entry)

    if m_entry is None:
        raise QuarantineViolationError(f"Tensor '{rel}' no está registrado en splits_manifest.json.")

    actual_sha = hashlib.sha256(resolved_file.read_bytes()).hexdigest()
    if m_entry.get("sha256") != actual_sha:
        raise QuarantineViolationError(
            f"Hash SHA-256 inválido para '{rel}': esperado {m_entry.get('sha256')}, actual {actual_sha}."
        )

    payload = load_for_gate("G3", resolved_file, manifest_path=m_path, project_root=root)
    meta = payload["metadata"]
    arrays = payload["arrays"]

    # Muro 2 (inspección post-cabecera antes de construir PoliTensorND)
    iso = str(meta.get("country_iso3", ""))
    is_agg = bool(meta.get("is_aggregate", False))
    is_pan = bool(meta.get("is_full_panel", False))
    if scope == "usa-only":
        if iso != "USA" or is_agg or is_pan:
            raise ScopeLockViolationError(
                f"Bloqueo G3-RT11 (Muro 2): metadatos internos ilegales en --scope usa-only "
                f"(country_iso3='{iso}', is_aggregate={is_agg}, is_full_panel={is_pan})."
            )

    t_years = np.ascontiguousarray(arrays["t_years"], dtype=np.float64)
    year_ref = np.ascontiguousarray(arrays["year_ref"], dtype=np.int32)
    X = np.ascontiguousarray(arrays["state_unbounded"], dtype=np.float64)
    X_raw = np.ascontiguousarray(arrays["state_raw"], dtype=np.float64)
    se = np.ascontiguousarray(arrays["state_se"], dtype=np.float64)
    shocks = np.ascontiguousarray(arrays["exog_shock_flag"], dtype=np.uint8)

    d_ch = int(X.shape[1])
    fam = str(meta.get("tensor_family", ""))
    ch_names = tuple(str(c) for c in meta.get("channel_names", [f"ch{j}" for j in range(d_ch)]))
    fam_causal = str(meta.get("causal_class", "B"))
    fam_se_sem = str(meta.get("se_semantics", "none"))
    ch_causal = tuple(str(c) for c in meta.get("channel_causal_classes", [fam_causal] * d_ch))
    ch_se_sem = tuple(str(c) for c in meta.get("channel_se_semantics", [fam_se_sem] * d_ch))
    det_cnt = tuple(bool(b) for b in meta.get("deterministic_counter", [False] * d_ch))
    deriv_ok = tuple(bool(b) for b in meta.get("wsindy_derivative_allowed", [not dc for dc in det_cnt]))

    # Validar contrato declarativo v1.3.2 si la familia está registrada
    if fam in contracts.raw.get("family_contracts", {}):
        fc = contracts.get_family_contract(fam)
        exp_d = int(fc.get("n_channels", d_ch))
        if d_ch != exp_d:
            raise Gate3IntegrityError(
                f"Descalce n_channels en '{fam}' ('{rel}'): esperado {exp_d}, hallado {d_ch}."
            )

    if audit is not None:
        if iso == "USA" and not is_agg:
            audit.usa_files_opened_count += 1
        else:
            audit.non_usa_files_opened_count += 1
        if _is_sensitivity_r2_relpath_or_meta(rel, meta):
            audit.opened_r2_relpaths.append(rel)
        else:
            audit.opened_relpaths.append(rel)

    return PoliTensorND(
        tensor_id=str(meta.get("spell_id", resolved_file.stem)),
        relpath=rel,
        country_iso3=iso,
        family=fam,
        clock_type=str(meta.get("clock_type", "")),
        causal_class=fam_causal,
        se_semantics=fam_se_sem,
        split_visibility=str(meta.get("split_visibility", "")),
        gate2_bucket="gate3_vault",
        channel_names=ch_names,
        channel_causal_classes=ch_causal,
        channel_se_semantics=ch_se_sem,
        deterministic_counter=det_cnt,
        wsindy_derivative_allowed=deriv_ok,
        t_years=t_years,
        year_ref=year_ref,
        X=X,
        X_raw=X_raw,
        se=se,
        exog_shock_flag=shocks,
        meta=meta,
    )


def load_stage_vault_bundle(
    *,
    project_root: Optional[Path] = None,
    scope: str,
    contracts: Gate3Contracts,
    sealed_families: Optional[Sequence[str]] = None,
    manifest_path: Optional[Path] = None,
) -> LoadedVaultBundle:
    """
    Enumera y carga de forma determinista únicamente los tensores `.npz` autorizados para la etapa:
      - Excluye las 28 rebanadas `gate2_authorized_relpaths` y todo `verdict == 'RECHAZADO'`.
      - En `--scope usa-only`, filtra estrictamente `USA` y separa `RC` primario de `sensitivity_R2`.
    """
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    m_path = (manifest_path or (root / "data" / "canonical" / "splits_manifest.json")).resolve()
    manifest_data = verify_splits_manifest_seal(m_path)

    gate2_auth_set = {str(r).replace("\\", "/") for r in manifest_data.get("gate2_authorized_relpaths", [])}
    allowed_fams = set(sealed_families) if sealed_families is not None else None
    audit = VaultAccessAudit(scope=scope)

    rc_list: List[PoliTensorND] = []
    r2_list: List[PoliTensorND] = []

    entries = sorted(manifest_data.get("tensors", []), key=lambda d: str(d.get("relpath", "")))
    for entry in entries:
        rel = str(entry.get("relpath", "")).replace("\\", "/")
        if not rel.lower().endswith(".npz"):
            continue
        if rel in gate2_auth_set or bool(entry.get("allowed_in_gate2", False)):
            audit.gate2_slices_skipped_count += 1
            continue
        if str(entry.get("verdict", "")) == "RECHAZADO":
            continue
        if scope == "usa-only":
            if not any(rel.startswith(pref) for pref in USA_ALLOWED_REL_PREFIXES):
                continue
            if str(entry.get("country_iso3", "")) != "USA" or bool(entry.get("is_aggregate", False)):
                continue

        fam = str(entry.get("tensor_family", ""))
        if allowed_fams is not None and fam and fam not in allowed_fams:
            continue

        ts = load_single_gate3_tensor(
            root / rel,
            scope=scope,
            contracts=contracts,
            manifest_path=m_path,
            project_root=root,
            audit=audit,
        )
        if _is_sensitivity_r2_relpath_or_meta(rel, ts.meta):
            r2_list.append(ts)
        else:
            rc_list.append(ts)

    return LoadedVaultBundle(
        scope=scope,
        primary_rc_tensors=tuple(rc_list),
        sensitivity_r2_tensors=tuple(r2_list),
        audit=audit,
    )


def project_primary_2d_plane(ts: PoliTensorND, spec: Optional[PlaneSpec] = None) -> PoliSeries:
    """Proyecta el plano 2D primario vía `politopus.planes.project_plane` (guarda §8.1 `DerivativeGuardError`)."""
    eff_spec = spec if spec is not None else get_plane_spec_for_family(ts.family)
    return project_plane(ts, eff_spec)


def extract_h1d_tipo_a_plane(
    ts: PoliTensorND,
    *,
    spec: Optional[PlaneSpec] = None,
    explicit_channels: Optional[Tuple[str, str]] = None,
) -> Tuple[Optional[PoliSeries], str, Tuple[str, ...]]:
    """
    Extrae un plano 2D estrictamente `Tipo A` para el sismógrafo causal `H1d`:
      - Si se pasa `explicit_channels` con algún canal `Tipo B`, lanza `CausalClassViolationError` (`G3-RT6`).
      - Si algún canal tiene `deterministic_counter=True` o `wsindy_derivative_allowed=False`,
        `project_plane` lanza `DerivativeGuardError` (`G3-RT5`).
    """
    if explicit_channels is not None:
        ch_map = {name: idx for idx, name in enumerate(ts.channel_names)}
        for cname in explicit_channels:
            if cname not in ch_map:
                raise KeyError(f"Canal '{cname}' ausente en '{ts.tensor_id}'.")
            idx = ch_map[cname]
            if ts.channel_causal_classes[idx] != "A":
                raise CausalClassViolationError(
                    f"Bloqueo G3-RT6: el canal '{cname}' en '{ts.tensor_id}' es Tipo '{ts.channel_causal_classes[idx]}' "
                    "y tiene prohibido entrar en el sismógrafo causal H1d."
                )
        custom_spec = PlaneSpec(
            family=ts.family,
            plane_id=f"{ts.family.lower()}__explicit_tipo_a",
            channels=explicit_channels,
            derived=None,
            derived_names=None,
            pair_mode="competition_2d",
            hypotheses=("H1d",),
        )
        proj = project_plane(ts, custom_spec)
        return proj, "OK_EXPLICIT_TIPO_A", explicit_channels

    return tipo_a_plane_or_none(ts, spec)


def assert_iaaft_allowed_for_tensor(ts: PoliTensorND, contracts: Optional[Gate3Contracts] = None) -> float:
    """Verifica `CV_dt < 0.05` y ausencia de prohibición `iaaft_prohibited` (`F8`, `G3-RT9`)."""
    cv = check_grid_cv(ts.t_years)
    prohibited = False
    if contracts is not None and ts.family in contracts.raw.get("family_contracts", {}):
        prohibited = bool(contracts.get_family_contract(ts.family).get("iaaft_prohibited", False))
    if cv >= 0.05 or prohibited:
        raise IrregularGridError(
            f"Bloqueo G3-RT9: IAAFT prohibido en '{ts.tensor_id}' (family={ts.family}, CV_dt={cv:.4f})."
        )
    return cv


def build_exact_year_ref_join(
    left_ts: PoliTensorND,
    left_channel: str,
    right_ts: PoliTensorND,
    right_channel: str,
    *,
    invert_right_sign: bool = False,
    pair_mode: str = "ideology_polarization",
    join_id: str = "exact_year_join",
) -> Optional[PoliSeries]:
    """
    Construye un cruce exacto por entero `year_ref` con **cero interpolación** (`Q5` `F3a/F3b × F7`,
    `VDEM_IDEOL × F7`), preservando `state_unbounded` tal cual (ej. `v2x_horacc` en `R` sin logit).
    """
    if left_ts.country_iso3 != right_ts.country_iso3:
        raise Gate3IntegrityError("Prohibido cruzar tensores de distinto país en build_exact_year_ref_join.")

    l_map = {n: i for i, n in enumerate(left_ts.channel_names)}
    r_map = {n: i for i, n in enumerate(right_ts.channel_names)}
    if left_channel not in l_map or right_channel not in r_map:
        return None
    li = l_map[left_channel]
    ri = r_map[right_channel]

    if left_ts.deterministic_counter[li] or not left_ts.wsindy_derivative_allowed[li]:
        raise DerivativeGuardError(f"Canal izquierdo '{left_channel}' bloqueado por §8.1.")
    if right_ts.deterministic_counter[ri] or not right_ts.wsindy_derivative_allowed[ri]:
        raise DerivativeGuardError(f"Canal derecho '{right_channel}' bloqueado por §8.1.")

    # Mapear únicamente años con observación única exacta en ambos tensores (cero interpolación)
    r_idx_by_yr: Dict[int, int] = {}
    r_dup_yrs: set[int] = set()
    for idx_r, yr_r in enumerate(right_ts.year_ref):
        yi = int(yr_r)
        if yi in r_idx_by_yr:
            r_dup_yrs.add(yi)
        else:
            r_idx_by_yr[yi] = idx_r

    matched_l: List[int] = []
    matched_r: List[int] = []
    seen_l_yrs: set[int] = set()
    for idx_l, yr_l in enumerate(left_ts.year_ref):
        yi = int(yr_l)
        if yi in seen_l_yrs or yi in r_dup_yrs:
            continue
        if yi in r_idx_by_yr:
            seen_l_yrs.add(yi)
            matched_l.append(idx_l)
            matched_r.append(r_idx_by_yr[yi])

    if len(matched_l) < 10:
        return None

    sgn = -1.0 if invert_right_sign else 1.0
    l_arr = np.asarray(matched_l, dtype=np.intp)
    r_arr = np.asarray(matched_r, dtype=np.intp)

    t_out = np.ascontiguousarray(left_ts.t_years[l_arr], dtype=np.float64)
    yr_out = np.ascontiguousarray(left_ts.year_ref[l_arr], dtype=np.int32)
    X_out = np.ascontiguousarray(
        np.column_stack((left_ts.X[l_arr, li], sgn * right_ts.X[r_arr, ri])),
        dtype=np.float64,
    )
    X_raw_out = np.ascontiguousarray(
        np.column_stack((left_ts.X_raw[l_arr, li], sgn * right_ts.X_raw[r_arr, ri])),
        dtype=np.float64,
    )
    se_out = np.ascontiguousarray(
        np.column_stack((left_ts.se[l_arr, li], right_ts.se[r_arr, ri])),
        dtype=np.float64,
    )
    shk_out = np.ascontiguousarray(
        np.bitwise_or(left_ts.exog_shock_flag[l_arr], right_ts.exog_shock_flag[r_arr]),
        dtype=np.uint8,
    )
    out_r_name = f"neg_{right_channel}" if invert_right_sign else right_channel

    return PoliSeries(
        tensor_id=f"{left_ts.tensor_id}__X__{right_ts.tensor_id}__{join_id}",
        relpath=f"{left_ts.relpath}+{right_ts.relpath}",
        country_iso3=left_ts.country_iso3,
        family=f"{left_ts.family}__X__{right_ts.family}",
        clock_type=left_ts.clock_type,
        causal_class="B"
        if ("B" in {left_ts.channel_causal_classes[li], right_ts.channel_causal_classes[ri]})
        else "A",
        se_semantics=left_ts.channel_se_semantics[li],
        pair_mode=pair_mode,
        channel_names=(left_channel, out_r_name),
        t_years=t_out,
        year_ref=yr_out,
        X=X_out,
        X_raw=X_raw_out,
        se=se_out,
        exog_shock_flag=shk_out,
        meta={
            "join_id": join_id,
            "interpolation_used": False,
            "projected_plane_id": join_id,
            "derivative_guard_passed": True,
        },
        derivative_guard_passed=True,
        plane_id=join_id,
    )
