"""Universo de 48 países, partición P1=Opción B y cargador blindado con cuarentena (Spec v1.2 §4–§5)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

WEST_22: Tuple[str, ...] = (
    "AUS", "AUT", "BEL", "CAN", "CHE", "DEU", "DNK", "ESP", "FIN", "FRA", "GBR",
    "GRC", "IRL", "ISL", "ITA", "LUX", "NLD", "NOR", "NZL", "PRT", "SWE", "USA",
)

LATAM_18: Tuple[str, ...] = (
    "ARG", "BOL", "BRA", "CHL", "COL", "CRI", "DOM", "ECU", "GTM",
    "HND", "MEX", "NIC", "PAN", "PER", "PRY", "SLV", "URY", "VEN",
)

CEE_8: Tuple[str, ...] = (
    "CZE", "EST", "HUN", "LTU", "LVA", "POL", "SVK", "SVN",
)

UNIVERSE_48: Tuple[str, ...] = WEST_22 + LATAM_18 + CEE_8
CORE_40: Tuple[str, ...] = WEST_22 + LATAM_18

S1_DEV_COUNTRIES: Tuple[str, ...] = ("USA", "GBR", "CRI", "SWE", "NLD", "DEU")
S1_HIST_COUNTRIES: Tuple[str, ...] = ("USA",)
S3_PRE1945_QUARANTINED_COUNTRIES: Tuple[str, ...] = ("GBR", "CRI", "SWE", "NLD", "DEU")
S1_DEV_YEAR_MIN: int = 1945
S1_DEV_YEAR_MAX: int = 1995
S3_MODERN_HOLDOUT_MIN_YEAR: int = 1996

OBSERVATION_SPLIT_LABELS: Tuple[str, ...] = (
    "S1_HIST_DEV",
    "S1_DEV",
    "S2_OOS",
    "S3_PRE1945_QUARANTINED",
    "S3_MODERN_HOLDOUT",
)

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]


class QuarantineViolationError(PermissionError):
    """Excepción lanzada cuando Gate 2 intenta acceder a datos en cuarentena (S2_OOS / S3_* / agregados)."""


def country_block(country_iso3: str) -> str:
    iso = str(country_iso3)
    if iso in WEST_22:
        return "WEST_22"
    if iso in LATAM_18:
        return "LATAM_18"
    if iso in CEE_8:
        return "CEE_8"
    return "EXTERNAL"


def classify_observation_split(country_iso3: str, year_ref: int) -> str:
    """
    Regla determinista por observación `(ISO3, year_ref)` bajo `P1 = Opción B` (Spec v1.2 §4):
      1. `year_ref >= 1996` (48 países) -> `S3_MODERN_HOLDOUT`.
      2. `year_ref < 1945`:
         - `ISO3 == "USA"` -> `S1_HIST_DEV`
         - `ISO3 in {GBR, CRI, SWE, NLD, DEU}` -> `S3_PRE1945_QUARANTINED`
         - resto (42 países) -> `S2_OOS`.
      3. `1945 <= year_ref <= 1995`:
         - `ISO3 in S1_DEV_COUNTRIES` -> `S1_DEV`
         - resto (42 países) -> `S2_OOS`.
    """
    yr = int(year_ref)
    iso = str(country_iso3)
    if yr >= S3_MODERN_HOLDOUT_MIN_YEAR:
        return "S3_MODERN_HOLDOUT"
    if yr < S1_DEV_YEAR_MIN:
        if iso in S1_HIST_COUNTRIES:
            return "S1_HIST_DEV"
        if iso in S3_PRE1945_QUARANTINED_COUNTRIES:
            return "S3_PRE1945_QUARANTINED"
        return "S2_OOS"
    if iso in S1_DEV_COUNTRIES:
        return "S1_DEV"
    return "S2_OOS"


def evaluate_tensor_quarantine(
    country_iso3: str,
    year_ref: np.ndarray,
    *,
    is_aggregate: bool = False,
    is_full_panel: bool = False,
    allow_gate2_slice: bool = False,
    gate2_slice_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Evalúa herencia estricta de cuarentena sobre un tensor (Spec v1.2 §4):
      - `gate2_slice_mode == "S1_DEV"` (o `allow_gate2_slice=True`): exclusivo de `panels/s1_dev/`,
        requiere `ISO3 in S1_DEV_COUNTRIES` y `100%` de observaciones en `1945..1995`.
      - `gate2_slice_mode == "S1_LONG_DEV"`: exclusivo de `panels/s1_long_dev/`,
        requiere `ISO3 == "USA"` (`S1_HIST_COUNTRIES`) y `100%` de observaciones con `year_ref <= 1995`.
      - Todo otro tensor (`by_country/`, `sensitivity_R2/`, `aggregates/`, `S2_OOS`, `S3_*`) recibe
        `allowed_in_gate2 = False`.
    """
    y_arr = np.asarray(year_ref, dtype=np.int32)
    counts = {lbl: 0 for lbl in OBSERVATION_SPLIT_LABELS}
    iso = str(country_iso3)
    eff_mode = gate2_slice_mode if gate2_slice_mode is not None else ("S1_DEV" if allow_gate2_slice else None)

    if is_aggregate or is_full_panel:
        for yr in y_arr:
            if int(yr) >= S3_MODERN_HOLDOUT_MIN_YEAR:
                counts["S3_MODERN_HOLDOUT"] += 1
            else:
                counts["S2_OOS"] += 1
        return {
            "split_visibility": "QUARANTINED_AGGREGATE_OR_PANEL",
            "allowed_in_gate2": False,
            "allowed_gates": ["G1", "G3"],
            "obs_split_counts": counts,
        }

    for yr in y_arr:
        sp = classify_observation_split(iso, int(yr))
        counts[sp] += 1

    n_tot = len(y_arr)
    pure_s1_dev = (
        eff_mode == "S1_DEV"
        and iso in S1_DEV_COUNTRIES
        and n_tot > 0
        and counts["S1_DEV"] == n_tot
    )
    pure_s1_long = (
        eff_mode == "S1_LONG_DEV"
        and iso in S1_HIST_COUNTRIES
        and n_tot > 0
        and (counts["S1_HIST_DEV"] + counts["S1_DEV"]) == n_tot
    )

    if pure_s1_dev:
        vis = "S1_DEV"
        gates = ["G1", "G2", "G3"]
        allow_g2 = True
    elif pure_s1_long:
        vis = "S1_LONG_DEV"
        gates = ["G1", "G2", "G3"]
        allow_g2 = True
    elif iso not in S1_DEV_COUNTRIES:
        if counts["S3_MODERN_HOLDOUT"] == 0:
            vis = "S2_OOS"
        elif counts["S2_OOS"] == 0:
            vis = "S3_MODERN_HOLDOUT"
        else:
            vis = "S2_OOS_AND_S3_MODERN_HOLDOUT"
        gates = ["G1", "G3"]
        allow_g2 = False
    else:
        allow_g2 = False
        gates = ["G1", "G3"]
        if n_tot > 0 and counts["S1_DEV"] == n_tot:
            vis = "BY_COUNTRY_QUARANTINED_USE_S1_PANEL"
        elif n_tot > 0 and counts["S3_MODERN_HOLDOUT"] == n_tot:
            vis = "S3_MODERN_HOLDOUT"
        elif n_tot > 0 and counts["S3_PRE1945_QUARANTINED"] == n_tot:
            vis = "S3_PRE1945_QUARANTINED"
        elif n_tot > 0 and (counts["S1_HIST_DEV"] + counts["S1_DEV"]) == n_tot:
            vis = "BY_COUNTRY_USA_LE1995_USE_S1_LONG_PANEL"
        else:
            vis = "MIXED_S1_AND_S3_QUARANTINED"

    return {
        "split_visibility": vis,
        "allowed_in_gate2": bool(allow_g2),
        "allowed_gates": gates,
        "obs_split_counts": counts,
    }


def _infer_gate2_bucket(entry: Dict[str, Any]) -> str:
    explicit = entry.get("gate2_bucket")
    if explicit in {"s1_dev_legacy", "s1_dev_v12_ext", "s1_long_dev", "s1_dev_v20_ext"}:
        return str(explicit)
    rel = str(entry.get("relpath", ""))
    if "/panels/s1_long_dev/" in f"/{rel}":
        return "s1_long_dev"
    return "s1_dev_legacy"


def write_splits_manifest_with_seal(
    manifest_path: Path,
    artifact_entries: Sequence[Dict[str, Any]],
    *,
    manifest_version: str = "gate1_splits_v1.2",
    wave: Optional[str] = None,
    extra_top_level: Optional[Dict[str, Any]] = None,
) -> Tuple[Path, str]:
    """Escribe `splits_manifest*.json` en LF determinista y su sello `.sha256`."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    quarantined = [e["relpath"] for e in artifact_entries if not e.get("allowed_in_gate2", False)]
    g2_all = [e["relpath"] for e in artifact_entries if e.get("allowed_in_gate2", False)]

    s1_legacy = [
        e["relpath"]
        for e in artifact_entries
        if e.get("allowed_in_gate2", False) and _infer_gate2_bucket(e) == "s1_dev_legacy"
    ]
    s1_v12_ext = [
        e["relpath"]
        for e in artifact_entries
        if e.get("allowed_in_gate2", False) and _infer_gate2_bucket(e) == "s1_dev_v12_ext"
    ]
    s1_long = [
        e["relpath"]
        for e in artifact_entries
        if e.get("allowed_in_gate2", False) and _infer_gate2_bucket(e) == "s1_long_dev"
    ]
    s1_v20_ext = [
        e["relpath"]
        for e in artifact_entries
        if e.get("allowed_in_gate2", False) and _infer_gate2_bucket(e) == "s1_dev_v20_ext"
    ]

    s1_legacy_npz_n = sum(1 for r in s1_legacy if str(r).endswith(".npz"))
    s1_v12_ext_npz_n = sum(1 for r in s1_v12_ext if str(r).endswith(".npz"))
    s1_long_npz_n = sum(1 for r in s1_long if str(r).endswith(".npz"))
    s1_v20_ext_npz_n = sum(1 for r in s1_v20_ext if str(r).endswith(".npz"))
    g2_all_npz_n = sum(1 for r in g2_all if str(r).endswith(".npz"))
    quar_npz_n = sum(1 for r in quarantined if str(r).endswith(".npz"))

    payload: Dict[str, Any] = {
        "manifest_version": str(manifest_version),
        "partition_policy": {
            "decision_id": "P1_Option_B",
            "s1_dev_countries": list(S1_DEV_COUNTRIES),
            "s1_hist_countries": list(S1_HIST_COUNTRIES),
            "s3_pre1945_quarantined_countries": list(S3_PRE1945_QUARANTINED_COUNTRIES),
            "s1_dev_year_bounds": [S1_DEV_YEAR_MIN, S1_DEV_YEAR_MAX],
            "s3_modern_holdout_min_year": S3_MODERN_HOLDOUT_MIN_YEAR,
            "gate2_loadable_panel_dirs": [
                "data/canonical/panels/s1_dev/",
                "data/canonical/panels/s1_long_dev/",
            ],
        },
        "s1_dev_countries": list(S1_DEV_COUNTRIES),
        "s1_hist_countries": list(S1_HIST_COUNTRIES),
        "s1_dev_year_bounds": [S1_DEV_YEAR_MIN, S1_DEV_YEAR_MAX],
        "universe_counts": {
            "WEST_22": len(WEST_22),
            "LATAM_18": len(LATAM_18),
            "CEE_8": len(CEE_8),
            "total": len(UNIVERSE_48),
        },
        "s1_dev_tensor_count": s1_legacy_npz_n,
        "s1_dev_v12_ext_tensor_count": s1_v12_ext_npz_n,
        "s1_long_dev_tensor_count": s1_long_npz_n,
        "gate2_authorized_tensor_count": g2_all_npz_n,
        "quarantined_tensor_count": quar_npz_n,
        "s1_dev_relpaths": sorted(s1_legacy),
        "s1_dev_v12_ext_relpaths": sorted(s1_v12_ext),
        "s1_long_dev_relpaths": sorted(s1_long),
        "gate2_authorized_relpaths": sorted(g2_all),
        "quarantined_relpaths": sorted(quarantined),
        "tensors": sorted(artifact_entries, key=lambda d: str(d["relpath"])),
    }
    if s1_v20_ext or str(manifest_version).startswith("gate1_splits_v2"):
        payload["s1_dev_v20_ext_tensor_count"] = s1_v20_ext_npz_n
        payload["s1_dev_v20_ext_relpaths"] = sorted(s1_v20_ext)
    if wave is not None:
        payload["wave"] = str(wave)
    if extra_top_level:
        for k, v in extra_top_level.items():
            payload[k] = v

    raw_bytes = (json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
    manifest_path.write_bytes(raw_bytes)

    digest = hashlib.sha256(raw_bytes).hexdigest()
    sha_path = manifest_path.with_suffix(".sha256")
    sha_line = f"{digest}  {manifest_path.name}\n".encode("utf-8")
    sha_path.write_bytes(sha_line)
    return sha_path, digest


def verify_splits_manifest_seal(manifest_path: Path) -> Dict[str, Any]:
    """Verifica el hash SHA-256 de `splits_manifest.json` antes de autorizar lecturas."""
    if not manifest_path.exists():
        raise QuarantineViolationError(f"No existe splits_manifest.json requerido en {manifest_path}")
    sha_path = manifest_path.with_suffix(".sha256")
    if not sha_path.exists():
        raise QuarantineViolationError(f"Falta el sello criptográfico {sha_path}")

    recorded = sha_path.read_text(encoding="utf-8").strip().split()[0].lower()
    actual = hashlib.sha256(manifest_path.read_bytes()).hexdigest().lower()
    if actual != recorded:
        raise QuarantineViolationError(
            f"Sello SHA-256 inválido en {manifest_path.name}: esperado {recorded}, actual {actual}"
        )
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def load_for_gate(
    gate: str,
    artifact_path: Path,
    *,
    manifest_path: Path | None = None,
    project_root: Path | None = None,
) -> Dict[str, Any]:
    """
    Cargador oficial endurecido con bloqueo obligatorio por manifiesto sellado + inspección física:
      - En `G2`, `manifest_path` es siempre obligatorio (resolviendo `<repo>/data/canonical/splits_manifest.json`).
      - Autoriza exclusivamente `panels/s1_dev/` (`ISO3 in S1_DEV_COUNTRIES`, `1945 <= year_ref <= 1995`) y
        `panels/s1_long_dev/` (`ISO3 == "USA"`, `year_ref <= 1995`) listados con SHA-256 válido en
        `gate2_authorized_relpaths`.
    """
    gate_norm = str(gate).strip().upper()
    if gate_norm not in {"G1", "G2", "G3"}:
        raise ValueError(f"Compuerta desconocida '{gate}'. Use 'G1', 'G2' o 'G3'.")

    resolved_file = artifact_path.resolve()
    if not resolved_file.exists():
        raise FileNotFoundError(f"No existe el artefacto {resolved_file}")

    eff_manifest = manifest_path
    if gate_norm == "G2" and eff_manifest is None:
        eff_manifest = DEFAULT_REPO_ROOT / "data" / "canonical" / "splits_manifest.json"

    in_s1_dev = False
    in_s1_long = False

    if gate_norm == "G2":
        assert eff_manifest is not None
        eff_manifest_res = eff_manifest.resolve()
        manifest_data = verify_splits_manifest_seal(eff_manifest_res)

        eff_root = project_root.resolve() if project_root is not None else eff_manifest_res.parents[2]
        try:
            rel = resolved_file.relative_to(eff_root).as_posix()
        except ValueError as exc:
            raise QuarantineViolationError(
                f"Bloqueo G2: '{resolved_file}' está fuera de la raíz controlada '{eff_root}'."
            ) from exc

        auth_set = set(
            manifest_data.get("gate2_authorized_relpaths") or manifest_data.get("s1_dev_relpaths", [])
        )
        if rel not in auth_set:
            raise QuarantineViolationError(
                f"Bloqueo G2: ruta '{rel}' no autorizada en gate2_authorized_relpaths."
            )

        in_s1_dev = "/panels/s1_dev/" in f"/{rel}"
        in_s1_long = "/panels/s1_long_dev/" in f"/{rel}"
        if not (in_s1_dev or in_s1_long):
            raise QuarantineViolationError(
                f"Bloqueo G2: solo se permiten artefactos dentro de panels/s1_dev/ o panels/s1_long_dev/ ('{rel}')."
            )

        by_rel = {e["relpath"]: e for e in manifest_data.get("tensors", [])}
        entry = by_rel.get(rel)
        file_sha = hashlib.sha256(resolved_file.read_bytes()).hexdigest()
        if entry is None or entry.get("sha256") != file_sha or not entry.get("allowed_in_gate2", False):
            raise QuarantineViolationError(
                f"Bloqueo G2: hash SHA-256 o permiso inválido para '{rel}'."
            )

    if resolved_file.suffix.lower() == ".parquet":
        df_p = pd.read_parquet(resolved_file)
        if gate_norm == "G2":
            if df_p.empty:
                raise QuarantineViolationError("Bloqueo G2: panel parquet vacío.")
            if in_s1_long:
                bad_isos = set(df_p["country_iso3"].unique()) - set(S1_HIST_COUNTRIES)
                if bad_isos:
                    raise QuarantineViolationError(
                        f"Bloqueo G2 en parquet s1_long_dev: países prohibidos {sorted(bad_isos)} (solo USA permitido)."
                    )
                if bool((df_p["year_ref"] > S1_DEV_YEAR_MAX).any()):
                    raise QuarantineViolationError(
                        "Bloqueo G2 en parquet s1_long_dev: contiene años >= 1996 en cuarentena."
                    )
            else:
                bad_isos = set(df_p["country_iso3"].unique()) - set(S1_DEV_COUNTRIES)
                if bad_isos:
                    raise QuarantineViolationError(f"Bloqueo G2 en parquet: países prohibidos {sorted(bad_isos)}.")
                year_cols_found = [c for c in ("year_ref", "start_year", "end_year") if c in df_p.columns]
                if not year_cols_found:
                    raise QuarantineViolationError(
                        "Bloqueo G2 en parquet: ausencia de columna temporal verificable (year_ref/start_year/end_year)."
                    )
                for ycol in year_cols_found:
                    yser = pd.to_numeric(df_p[ycol], errors="coerce")
                    if bool(yser.isna().any()) or bool(((yser < S1_DEV_YEAR_MIN) | (yser > S1_DEV_YEAR_MAX)).any()):
                        raise QuarantineViolationError(
                            f"Bloqueo G2 en parquet: columna '{ycol}' contiene años fuera de 1945..1995."
                        )
        return {"metadata": {"artifact_kind": "parquet", "rows": len(df_p)}, "dataframe": df_p}

    with np.load(resolved_file, allow_pickle=False) as raw_npz:
        arrays = {k: raw_npz[k] for k in raw_npz.files}

    if "metadata_json" not in arrays or "year_ref" not in arrays:
        raise QuarantineViolationError(f"Tensor {resolved_file.name} incumple el contrato PoliStateTensor v1.2.")

    meta = json.loads(str(arrays["metadata_json"].item()))
    verdict = meta.get("quality", {}).get("verdict")
    if verdict == "RECHAZADO" and gate_norm in {"G2", "G3"}:
        raise QuarantineViolationError(
            f"Bloqueo {gate_norm}: '{resolved_file.name}' tiene veredicto RECHAZADO y está excluido del modelado."
        )

    year_ref = np.asarray(arrays["year_ref"], dtype=np.int32)
    iso = str(meta.get("country_iso3", ""))
    is_agg = bool(meta.get("is_aggregate", False))
    is_pan = bool(meta.get("is_full_panel", False))

    if gate_norm == "G2":
        if is_agg or is_pan:
            raise QuarantineViolationError(
                f"Bloqueo G2: los agregados regionales y paneles completos están en cuarentena ({resolved_file.name})."
            )
        if in_s1_long:
            if iso not in S1_HIST_COUNTRIES:
                raise QuarantineViolationError(
                    f"Bloqueo G2 (P1=B): '{iso}' está prohibido en panels/s1_long_dev/ (exclusivo de USA)."
                )
            if len(year_ref) == 0 or bool(np.any(year_ref > S1_DEV_YEAR_MAX)):
                bad_modern = sorted({int(y) for y in year_ref if int(y) > S1_DEV_YEAR_MAX})
                raise QuarantineViolationError(
                    f"Bloqueo G2: '{resolved_file.name}' contiene años S3_MODERN_HOLDOUT >= 1996 ({bad_modern[:6]})."
                )
            if not bool(meta.get("allowed_in_gate2", False)) or meta.get("split_visibility") != "S1_LONG_DEV":
                raise QuarantineViolationError(
                    f"Bloqueo G2: metadato split_visibility='{meta.get('split_visibility')}' inválido para s1_long_dev."
                )
        else:
            if iso not in S1_DEV_COUNTRIES:
                raise QuarantineViolationError(
                    f"Bloqueo G2: el país '{iso}' pertenece a S2_OOS y está en cuarentena estricta."
                )
            if len(year_ref) == 0 or bool(np.any((year_ref < S1_DEV_YEAR_MIN) | (year_ref > S1_DEV_YEAR_MAX))):
                bad_years = sorted({int(y) for y in year_ref if int(y) < S1_DEV_YEAR_MIN or int(y) > S1_DEV_YEAR_MAX})
                raise QuarantineViolationError(
                    f"Bloqueo G2: '{resolved_file.name}' contiene años fuera de 1945..1995 en cuarentena ({bad_years[:6]})."
                )
            if not bool(meta.get("allowed_in_gate2", False)) or meta.get("split_visibility") != "S1_DEV":
                raise QuarantineViolationError(
                    f"Bloqueo G2: metadato split_visibility='{meta.get('split_visibility')}' no autoriza Gate 2."
                )

    return {
        "metadata": meta,
        "arrays": {k: v for k, v in arrays.items() if k != "metadata_json"},
    }
