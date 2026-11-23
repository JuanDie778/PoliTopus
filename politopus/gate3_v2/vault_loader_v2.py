"""Único punto autorizado de acceso a `data/canonical/` en `politopus/gate3_v2/` (`v2.0.2`).

Aislamiento verificable por AST (`G3-V2-RT18`):
  - Este es el **ÚNICO** archivo de `politopus/gate3_v2/` autorizado a importar `etl`, `pandas` o `pyarrow`.
  - Ningún `pandas.DataFrame` sale de este módulo: los paneles `.parquet` se convierten aquí mismo
    a estructuras nativas inmutables (`tuple[dict, ...]`, `dict[str, dict[int, dict[str, float]]]`).

Candados duros implementados:
  1. `G3-V2-RT9` (`S2OOSQuarantineLeakError`): en `mode in {'dry_run', 'gate2_only'}` bloquea antes de
     tocar disco cualquier intento de abrir un país `S2_OOS`, una observación `>= 1996` no-USA,
     un agregado regional o un panel `.parquet` global.
  2. `G3-V2-RT8` (`QuarantineViolationError` + `IrregularGridError`): excluye permanentemente todas las
     rebanadas truncadas de `Gate 2` (`gate2_authorized_relpaths`, `panels/s1_dev/`, `panels/s1_long_dev/`)
     y prohíbe `IAAFT` cuando `CV_dt >= 0.05`.
  3. `G3-V2-RT10`: segrega físicamente `USA` en `usa_benchmark_tensors` (`BENCHMARK_CALIBRADO_POST_STAGE1`),
     jamás mezclado con `virgin_47_rc_tensors`.
  4. `G3-V2-RT16` (`ConstructValidityViolationError`): valida el candado Anti-Tony-Blair del Frente Nacional
     colombiano (`COL`, `1958–1974`) tanto en tensores `.npz` como en `cabinet_episodes_v2_0.parquet`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from etl.core.splits import (
    CEE_8,
    LATAM_18,
    QuarantineViolationError,
    S1_DEV_COUNTRIES,
    WEST_22,
    country_block,
    load_for_gate,
    verify_splits_manifest_seal,
)
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliSeries, PoliTensorND
from politopus.gate3_v2.contracts_v2 import (
    Gate3V2Contracts,
    resolve_ead_smoothed_sensitivity_spec,
    resolve_primary_plane_spec_for_gate3_v2,
)
from politopus.gate3_v2.exceptions_v2 import (
    CausalClassViolationError,
    ConstructValidityViolationError,
    DerivativeGuardError,
    Gate3V2IntegrityError,
    IrregularGridError,
    S2OOSQuarantineLeakError,
    ScopeLockViolationError,
)
from politopus.planes import PlaneSpec
from politopus.planes_v2 import PlaneSpecV2, project_plane_v2
from politopus.surrogates import check_grid_cv

DEFAULT_SPLITS_MANIFEST_V2_RELPATH = "data/canonical/splits_manifest_v2_0.json"
DEFAULT_CABINET_PANEL_V2_RELPATH = "data/canonical/panels/cabinet_episodes_v2_0.parquet"
DEFAULT_WDI_PANEL_V2_RELPATH = "data/canonical/panels/wdi_macro_controls_v2_0.parquet"

WEST_22_ISO3: Tuple[str, ...] = tuple(WEST_22)
LATAM_18_ISO3: Tuple[str, ...] = tuple(LATAM_18)
CEE_8_ISO3: Tuple[str, ...] = tuple(CEE_8)
S1_DEV_ISO3: Tuple[str, ...] = tuple(S1_DEV_COUNTRIES)


def resolve_country_region_v2(country_iso3: str) -> str:
    return str(country_block(str(country_iso3)))


@dataclass
class VaultAccessAuditV2:
    mode: str
    opened_virgin_47_relpaths: List[str] = field(default_factory=list)
    opened_r2_relpaths: List[str] = field(default_factory=list)
    opened_aggregate_relpaths: List[str] = field(default_factory=list)
    opened_usa_benchmark_relpaths: List[str] = field(default_factory=list)
    opened_parquet_relpaths: List[str] = field(default_factory=list)
    s2_oos_files_opened_count: int = 0
    usa_benchmark_files_opened_count: int = 0
    gate2_slices_skipped_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "opened_virgin_47_relpaths": sorted(self.opened_virgin_47_relpaths),
            "opened_r2_relpaths": sorted(self.opened_r2_relpaths),
            "opened_aggregate_relpaths": sorted(self.opened_aggregate_relpaths),
            "opened_usa_benchmark_relpaths": sorted(self.opened_usa_benchmark_relpaths),
            "opened_parquet_relpaths": sorted(self.opened_parquet_relpaths),
            "s2_oos_files_opened_count": int(self.s2_oos_files_opened_count),
            "usa_benchmark_files_opened_count": int(self.usa_benchmark_files_opened_count),
            "gate2_slices_skipped_count": int(self.gate2_slices_skipped_count),
        }


@dataclass(frozen=True)
class LoadedStage2VaultBundle:
    mode: str
    active_wave: str
    virgin_47_rc_tensors: Tuple[PoliTensorND, ...]
    virgin_47_r2_tensors: Tuple[PoliTensorND, ...]
    regional_aggregate_tensors: Tuple[PoliTensorND, ...]
    usa_benchmark_tensors: Tuple[PoliTensorND, ...]
    cabinet_episodes_records: Tuple[Dict[str, Any], ...]
    wdi_controls_by_country: Mapping[str, Mapping[int, Mapping[str, float]]]
    audit: VaultAccessAuditV2


def _is_sensitivity_r2_relpath_or_meta(relpath: str, meta: Mapping[str, Any]) -> bool:
    rel_norm = f"/{relpath.replace(chr(92), '/')}"
    if "/sensitivity_R2/" in rel_norm or "/sensitivity_r2/" in rel_norm.lower():
        return True
    if str(meta.get("split_visibility", "")) == "SENSITIVITY_R2_QUARANTINED":
        return True
    if str(meta.get("regime_rule", "")).upper() == "R2":
        return True
    return False


def enforce_colombia_frente_nacional_tensor_guard(
    country_iso3: str,
    family: str,
    year_ref: np.ndarray,
    meta: Mapping[str, Any],
) -> None:
    """
    Candado Anti-Tony-Blair (`G3-V2-RT16`) para el Frente Nacional colombiano (`COL`, `1958–1974`):
      - `COL_ELECTORAL_COMPETITION` debe declarar `ideology_kind == 'none'`.
      - Ningún tensor de `COL` con observaciones en `1958..1974` puede usar etiquetas estáticas de
        familia partidista (`static_party_family`) ni signos partidistas forzados sobre el pacto paritario.
    """
    if str(country_iso3).upper() != "COL":
        return
    fam = str(family).strip()
    ik = str(meta.get("ideology_kind", "none")).strip().lower()
    yr = np.asarray(year_ref, dtype=np.int32)
    overlaps_fn = bool(yr.size > 0 and np.any((yr >= 1958) & (yr <= 1974)))

    if fam == "COL_ELECTORAL_COMPETITION":
        ch_iks = [str(x).strip().lower() for x in meta.get("channel_ideology_kinds", ["none", "none"])]
        if ik != "none" or any(x != "none" for x in ch_iks):
            raise ConstructValidityViolationError(
                f"Bloqueo G3-V2-RT16: COL_ELECTORAL_COMPETITION exige ideology_kind='none' "
                f"(recibido ideology_kind='{ik}', channel_ideology_kinds={ch_iks})."
            )

    if overlaps_fn:
        if ik in {"static_party_family", "static_bloc_sign", "frente_nacional_partisan_sign"} or bool(
            meta.get("frente_nacional_partisan_sign_injected", False)
        ):
            raise ConstructValidityViolationError(
                f"Bloqueo G3-V2-RT16: prohibido asignar signo ideológico estático al Frente Nacional "
                f"colombiano (1958–1974) en '{fam}' (ideology_kind='{ik}')."
            )


def _enforce_pre_read_quarantine_walls(
    relpath: str,
    *,
    mode: str,
    gate2_auth_set: set[str],
    manifest_entry: Optional[Mapping[str, Any]] = None,
) -> None:
    rel_norm = relpath.replace("\\", "/").lstrip("/")

    # En dry_run / gate2_only, CUALQUIER acceso a S2_OOS, >=1996, agregados o paneles globales es fuga
    if mode in {"dry_run", "gate2_only"}:
        is_s1_slice = "/panels/s1_dev/" in f"/{rel_norm}" or "/panels/s1_long_dev/" in f"/{rel_norm}"
        if not is_s1_slice:
            raise S2OOSQuarantineLeakError(
                f"Bloqueo G3-V2-RT9: intento ilegal de abrir '{rel_norm}' (S2_OOS / Stage 2) en modo '{mode}'."
            )
        if manifest_entry is not None and not bool(manifest_entry.get("allowed_in_gate2", False)):
            raise S2OOSQuarantineLeakError(
                f"Bloqueo G3-V2-RT9: '{rel_norm}' tiene allowed_in_gate2=False y está bloqueado en modo '{mode}'."
            )

    # En Gate 3 Stage 2, las rebanadas truncadas de Gate 2 están permanentemente excluidas (G3-V2-RT8)
    if (
        rel_norm in gate2_auth_set
        or "/panels/s1_dev/" in f"/{rel_norm}"
        or "/panels/s1_long_dev/" in f"/{rel_norm}"
    ):
        raise QuarantineViolationError(
            f"Bloqueo G3-V2-RT8: la rebanada truncada de Gate 2 '{rel_norm}' está excluida permanentemente de Gate 3 v2.0."
        )


def load_single_gate3_v2_tensor(
    artifact_path: Path,
    *,
    mode: str = "stage2_global",
    contracts: Gate3V2Contracts,
    manifest_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
    audit: Optional[VaultAccessAuditV2] = None,
) -> PoliTensorND:
    """Carga un único tensor `.npz` verificando `splits_manifest_v2_0.json`, SHA-256, `load_for_gate('G3')` y guardas."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    m_path = (manifest_path or (root / DEFAULT_SPLITS_MANIFEST_V2_RELPATH)).resolve()
    manifest_data = verify_splits_manifest_seal(m_path)

    resolved_file = artifact_path.resolve()
    try:
        rel = resolved_file.relative_to(root).as_posix()
    except ValueError as exc:
        raise ScopeLockViolationError(
            f"Ruta '{resolved_file}' fuera de la raíz controlada '{root}'."
        ) from exc

    gate2_auth_set = {str(r).replace("\\", "/") for r in manifest_data.get("gate2_authorized_relpaths", [])}
    by_rel = {str(e["relpath"]).replace("\\", "/"): e for e in manifest_data.get("tensors", [])}
    m_entry = by_rel.get(rel)

    _enforce_pre_read_quarantine_walls(rel, mode=mode, gate2_auth_set=gate2_auth_set, manifest_entry=m_entry)

    if m_entry is None:
        raise QuarantineViolationError(f"Artefacto '{rel}' no figura en '{m_path.name}'.")

    actual_sha = hashlib.sha256(resolved_file.read_bytes()).hexdigest()
    if m_entry.get("sha256") != actual_sha:
        raise QuarantineViolationError(
            f"Hash SHA-256 inválido para '{rel}': esperado {m_entry.get('sha256')}, actual {actual_sha}."
        )

    payload = load_for_gate("G3", resolved_file, manifest_path=m_path, project_root=root)
    meta = dict(payload["metadata"])
    arrays = payload["arrays"]

    iso = str(meta.get("country_iso3", ""))
    is_agg = bool(meta.get("is_aggregate", False))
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

    enforce_colombia_frente_nacional_tensor_guard(iso, fam, year_ref, meta)

    fc = contracts.get_family_contract(fam)
    if fc is not None:
        exp_d = int(fc.get("n_channels", d_ch))
        if d_ch != exp_d:
            raise Gate3V2IntegrityError(
                f"Descalce n_channels en '{fam}' ('{rel}'): esperado {exp_d}, hallado {d_ch}."
            )

    if iso == "USA" and not is_agg:
        meta["stage2_epistemic_role"] = "BENCHMARK_CALIBRADO_POST_STAGE1"

    if audit is not None:
        if iso == "USA" and not is_agg:
            audit.usa_benchmark_files_opened_count += 1
            audit.opened_usa_benchmark_relpaths.append(rel)
        elif is_agg:
            audit.s2_oos_files_opened_count += 1
            audit.opened_aggregate_relpaths.append(rel)
        elif _is_sensitivity_r2_relpath_or_meta(rel, meta):
            audit.s2_oos_files_opened_count += 1
            audit.opened_r2_relpaths.append(rel)
        else:
            audit.s2_oos_files_opened_count += 1
            audit.opened_virgin_47_relpaths.append(rel)

    return PoliTensorND(
        tensor_id=str(meta.get("spell_id", resolved_file.stem)),
        relpath=rel,
        country_iso3=iso,
        family=fam,
        clock_type=str(meta.get("clock_type", "")),
        causal_class=fam_causal,
        se_semantics=fam_se_sem,
        split_visibility=str(meta.get("split_visibility", "")),
        gate2_bucket="gate3_v2_vault",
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


def _clean_scalar(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        fv = float(val)
        return float("nan") if math.isnan(fv) else fv
    sv = str(val)
    if sv in {"<NA>", "NaT", "nan", "NaN", "None"}:
        return None
    return sv


def load_cabinet_episodes_panel_v2(
    parquet_path: Optional[Path] = None,
    *,
    mode: str = "stage2_global",
    manifest_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
    audit: Optional[VaultAccessAuditV2] = None,
) -> Tuple[Dict[str, Any], ...]:
    """Carga `cabinet_episodes_v2_0.parquet` y devuelve registros nativos Python (`0` DataFrame aguas abajo)."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    p_path = (parquet_path or (root / DEFAULT_CABINET_PANEL_V2_RELPATH)).resolve()
    m_path = (manifest_path or (root / DEFAULT_SPLITS_MANIFEST_V2_RELPATH)).resolve()
    manifest_data = verify_splits_manifest_seal(m_path)

    rel = p_path.relative_to(root).as_posix()
    gate2_auth_set = {str(r).replace("\\", "/") for r in manifest_data.get("gate2_authorized_relpaths", [])}
    by_rel = {str(e["relpath"]).replace("\\", "/"): e for e in manifest_data.get("tensors", [])}
    m_entry = by_rel.get(rel)

    _enforce_pre_read_quarantine_walls(rel, mode=mode, gate2_auth_set=gate2_auth_set, manifest_entry=m_entry)
    if m_entry is None:
        raise QuarantineViolationError(f"Panel '{rel}' no registrado en '{m_path.name}'.")

    actual_sha = hashlib.sha256(p_path.read_bytes()).hexdigest()
    if m_entry.get("sha256") != actual_sha:
        raise QuarantineViolationError(f"Hash SHA-256 inválido para '{rel}'.")

    loaded = load_for_gate("G3", p_path, manifest_path=m_path, project_root=root)
    df = loaded["dataframe"]

    records: List[Dict[str, Any]] = []
    for raw_row in df.to_dict(orient="records"):
        row = {str(k): _clean_scalar(v) for k, v in raw_row.items()}
        # Candado G3-V2-RT16: COL 1958-1974 Frente Nacional no puede llevar signo ideológico finito
        if str(row.get("country_iso3", "")) == "COL":
            sy = int(row.get("start_year", 0) or 0)
            bloc_s = row.get("cabinet_ideology_bloc_sign")
            if 1958 <= sy <= 1974 and bloc_s is not None and isinstance(bloc_s, float) and math.isfinite(bloc_s):
                raise ConstructValidityViolationError(
                    f"Bloqueo G3-V2-RT16: episodio COL {sy} en Frente Nacional (1958–1974) contiene "
                    f"cabinet_ideology_bloc_sign={bloc_s} finito."
                )
        records.append(row)

    if audit is not None:
        audit.s2_oos_files_opened_count += 1
        audit.opened_parquet_relpaths.append(rel)

    return tuple(records)


def load_wdi_macro_controls_v2(
    parquet_path: Optional[Path] = None,
    *,
    mode: str = "stage2_global",
    manifest_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
    audit: Optional[VaultAccessAuditV2] = None,
) -> Dict[str, Dict[int, Dict[str, float]]]:
    """Carga `wdi_macro_controls_v2_0.parquet` indexado como `{country_iso3: {year_ref: {col: float}}}`."""
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    p_path = (parquet_path or (root / DEFAULT_WDI_PANEL_V2_RELPATH)).resolve()
    m_path = (manifest_path or (root / DEFAULT_SPLITS_MANIFEST_V2_RELPATH)).resolve()
    manifest_data = verify_splits_manifest_seal(m_path)

    rel = p_path.relative_to(root).as_posix()
    gate2_auth_set = {str(r).replace("\\", "/") for r in manifest_data.get("gate2_authorized_relpaths", [])}
    by_rel = {str(e["relpath"]).replace("\\", "/"): e for e in manifest_data.get("tensors", [])}
    m_entry = by_rel.get(rel)

    _enforce_pre_read_quarantine_walls(rel, mode=mode, gate2_auth_set=gate2_auth_set, manifest_entry=m_entry)
    if m_entry is None:
        raise QuarantineViolationError(f"Panel WDI '{rel}' no registrado en '{m_path.name}'.")

    actual_sha = hashlib.sha256(p_path.read_bytes()).hexdigest()
    if m_entry.get("sha256") != actual_sha:
        raise QuarantineViolationError(f"Hash SHA-256 inválido para '{rel}'.")

    loaded = load_for_gate("G3", p_path, manifest_path=m_path, project_root=root)
    df = loaded["dataframe"]

    num_cols = (
        "wdi_gdp_growth_pct",
        "wdi_cpi_inflation_pct",
        "wdi_cpi_asinh",
        "wdi_unemp_ilo_pct",
        "wdi_unemp_nat_pct",
        "global_mean_cpi_asinh",
        "global_mean_gdp_growth_pct",
    )
    out: Dict[str, Dict[int, Dict[str, float]]] = {}
    for raw_row in df.to_dict(orient="records"):
        iso = str(raw_row["country_iso3"])
        yr = int(raw_row["year_ref"])
        vals: Dict[str, float] = {}
        for col in num_cols:
            v = raw_row.get(col)
            if v is None:
                vals[col] = float("nan")
            else:
                try:
                    fv = float(v)
                    vals[col] = float("nan") if math.isnan(fv) else fv
                except (TypeError, ValueError):
                    vals[col] = float("nan")
        out.setdefault(iso, {})[yr] = vals

    if audit is not None:
        audit.s2_oos_files_opened_count += 1
        audit.opened_parquet_relpaths.append(rel)

    return out


def load_stage2_vault_bundle(
    *,
    project_root: Optional[Path] = None,
    mode: str = "stage2_global",
    contracts: Gate3V2Contracts,
    manifest_path: Optional[Path] = None,
    sealed_families: Optional[Sequence[str]] = None,
) -> LoadedStage2VaultBundle:
    """
    Carga determinísticamente la bóveda completa de `Stage 2 Global`:
      - En `mode in {'dry_run', 'gate2_only'}` lanza `S2OOSQuarantineLeakError` antes de abrir datos.
      - Separa estrictamente los `47` países vírgenes (`virgin_47_rc_tensors`) de `USA`
        (`usa_benchmark_tensors`, `BENCHMARK_CALIBRADO_POST_STAGE1`).
    """
    if mode in {"dry_run", "gate2_only"}:
        raise S2OOSQuarantineLeakError(
            f"Bloqueo G3-V2-RT9: prohibido invocar load_stage2_vault_bundle en modo '{mode}'."
        )

    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    m_path = (manifest_path or (root / DEFAULT_SPLITS_MANIFEST_V2_RELPATH)).resolve()
    manifest_data = verify_splits_manifest_seal(m_path)

    gate2_auth_set = {str(r).replace("\\", "/") for r in manifest_data.get("gate2_authorized_relpaths", [])}
    allowed_fams = set(sealed_families) if sealed_families is not None else None
    audit = VaultAccessAuditV2(mode=mode)

    virgin_rc: List[PoliTensorND] = []
    virgin_r2: List[PoliTensorND] = []
    agg_list: List[PoliTensorND] = []
    usa_bench: List[PoliTensorND] = []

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
        fam = str(entry.get("tensor_family", ""))
        if allowed_fams is not None and fam and fam not in allowed_fams:
            continue

        ts = load_single_gate3_v2_tensor(
            root / rel,
            mode=mode,
            contracts=contracts,
            manifest_path=m_path,
            project_root=root,
            audit=audit,
        )
        if bool(ts.meta.get("is_aggregate", False)):
            agg_list.append(ts)
        elif ts.country_iso3 == "USA":
            usa_bench.append(ts)
        elif _is_sensitivity_r2_relpath_or_meta(rel, ts.meta):
            virgin_r2.append(ts)
        else:
            virgin_rc.append(ts)

    cab_records: Tuple[Dict[str, Any], ...] = ()
    cab_path = root / DEFAULT_CABINET_PANEL_V2_RELPATH
    if cab_path.is_file():
        cab_records = load_cabinet_episodes_panel_v2(
            cab_path, mode=mode, manifest_path=m_path, project_root=root, audit=audit
        )

    wdi_map: Dict[str, Dict[int, Dict[str, float]]] = {}
    wdi_path = root / DEFAULT_WDI_PANEL_V2_RELPATH
    if wdi_path.is_file():
        wdi_map = load_wdi_macro_controls_v2(
            wdi_path, mode=mode, manifest_path=m_path, project_root=root, audit=audit
        )

    return LoadedStage2VaultBundle(
        mode=mode,
        active_wave=str(manifest_data.get("wave", "")),
        virgin_47_rc_tensors=tuple(virgin_rc),
        virgin_47_r2_tensors=tuple(virgin_r2),
        regional_aggregate_tensors=tuple(agg_list),
        usa_benchmark_tensors=tuple(usa_bench),
        cabinet_episodes_records=cab_records,
        wdi_controls_by_country=wdi_map,
        audit=audit,
    )


def project_primary_plane_v2(
    ts: PoliTensorND,
    *,
    contracts: Optional[Gate3V2Contracts] = None,
    spec: Optional[PlaneSpecV2 | PlaneSpec] = None,
) -> PoliSeries:
    """
    Proyecta el plano 2D principal de `Gate 3 v2.0.2` (respetando `v2_ead_dyad_unsmoothed_vs_stock_d8yr`
    como primario de `EAD_DYAD_APPROVAL_QUARTERLY`, `DerivativeGuardError` `RT5` y `ParityMismatchError` `RT6`).
    """
    eff_spec = spec if spec is not None else resolve_primary_plane_spec_for_gate3_v2(ts.family, contracts)
    return project_plane_v2(ts, eff_spec)


def project_ead_smoothed_sensitivity_plane_v2(
    ts: PoliTensorND,
    *,
    contracts: Optional[Gate3V2Contracts] = None,
) -> PoliSeries:
    """Proyecta el plano suavizado `v2_ead_dyad_smoothed_vs_stock_d8yr` únicamente para sensibilidad `3B.6`."""
    if ts.family != "EAD_DYAD_APPROVAL_QUARTERLY":
        raise Gate3V2IntegrityError("Solo EAD_DYAD_APPROVAL_QUARTERLY posee plano de sensibilidad suavizada EAD.")
    return project_plane_v2(ts, resolve_ead_smoothed_sensitivity_spec(contracts))


def assert_iaaft_allowed_v2(ts: PoliTensorND, contracts: Optional[Gate3V2Contracts] = None) -> float:
    """Bloquea `IAAFT` con `IrregularGridError` (`G3-V2-RT8`) cuando `CV_dt >= 0.05`."""
    cv = check_grid_cv(ts.t_years)
    prohibited = False
    if contracts is not None:
        fc = contracts.get_family_contract(ts.family)
        if fc is not None:
            prohibited = bool(fc.get("iaaft_prohibited", False))
    if cv >= 0.05 or prohibited:
        raise IrregularGridError(
            f"Bloqueo G3-V2-RT8: IAAFT prohibido sobre malla irregular en '{ts.tensor_id}' "
            f"(family={ts.family}, CV_dt={cv:.4f})."
        )
    return cv


def build_exact_year_ref_join_v2(
    left_ts: PoliTensorND,
    left_channel: str,
    right_ts: PoliTensorND,
    right_channel: str,
    *,
    invert_right_sign: bool = False,
    pair_mode: str = "ideology_polarization",
    join_id: str = "exact_year_join_v2",
    min_matched_years: int = 10,
) -> Optional[PoliSeries]:
    """
    Cruce exacto por entero `year_ref` con **cero interpolación** (`Q5` ideología/afecto × `INST_EROSION_ANNUAL`),
    preservando `state_unbounded` tal cual (`v2x_horacc` en `R` sin logit).
    """
    if left_ts.country_iso3 != right_ts.country_iso3:
        raise Gate3V2IntegrityError("Prohibido cruzar tensores de distinto país en build_exact_year_ref_join_v2.")

    l_map = {n: i for i, n in enumerate(left_ts.channel_names)}
    r_map = {n: i for i, n in enumerate(right_ts.channel_names)}
    if left_channel not in l_map or right_channel not in r_map:
        return None
    li = l_map[left_channel]
    ri = r_map[right_channel]

    if left_ts.deterministic_counter[li] or not left_ts.wsindy_derivative_allowed[li]:
        raise DerivativeGuardError(f"Bloqueo G3-V2-RT5: canal izquierdo '{left_channel}' prohibido en derivadas.")
    if right_ts.deterministic_counter[ri] or not right_ts.wsindy_derivative_allowed[ri]:
        raise DerivativeGuardError(f"Bloqueo G3-V2-RT5: canal derecho '{right_channel}' prohibido en derivadas.")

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

    if len(matched_l) < int(min_matched_years):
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


def extract_strict_tipo_a_2d_for_q6_v2(
    ts: PoliTensorND,
    *,
    contracts: Optional[Gate3V2Contracts] = None,
) -> Tuple[PoliSeries, Tuple[str, str]]:
    """
    Extrae el plano 2D estrictamente `Tipo A` para `Q6` (`F4`), o lanza `CausalClassViolationError` (`RT14`)
    si el tensor o cualquiera de sus canales proyectados es `Tipo B` (ej. `EAD_DYAD_APPROVAL_QUARTERLY`,
    `GBR_POLICY_MOOD_ANNUAL`, `INST_EROSION_ANNUAL`, `VDEM_*`, `VPARTY_*`).
    """
    blocked_fams = {
        "EAD_DYAD_APPROVAL_QUARTERLY",
        "GBR_POLICY_MOOD_ANNUAL",
        "INST_EROSION_ANNUAL",
        "USA_INST_EROSION_ANNUAL",
        "VPARTY_CABINET_SUPPLY",
        "VPARTY_POLES",
        "VDEM_IDEOL",
        "VDEM_INST",
        "VPARTY_ELECTION",
    }
    if ts.family in blocked_fams or ts.causal_class != "A":
        raise CausalClassViolationError(
            f"Bloqueo G3-V2-RT14: '{ts.family}' ('{ts.tensor_id}', causal_class='{ts.causal_class}') "
            "tiene prohibido entrar en el sismógrafo causal prospectivo Q6."
        )

    ps = project_primary_plane_v2(ts, contracts=contracts)
    ch_map = {n: i for i, n in enumerate(ts.channel_names)}
    for ch_n in ps.channel_names:
        if ch_n in ch_map and ts.channel_causal_classes[ch_map[ch_n]] != "A":
            raise CausalClassViolationError(
                f"Bloqueo G3-V2-RT14: canal '{ch_n}' en '{ts.tensor_id}' no es Tipo A."
            )
    if ps.causal_class != "A":
        raise CausalClassViolationError(
            f"Bloqueo G3-V2-RT14: proyección '{ps.plane_id}' resultó con causal_class='{ps.causal_class}' != 'A'."
        )
    return ps, (str(ps.channel_names[0]), str(ps.channel_names[1]))
