"""Universo de 48 países, asignación determinista de splits y cargador blindado con cuarentena (Spec v1.1 §5)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Sequence, Tuple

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
S1_DEV_YEAR_MIN: int = 1945
S1_DEV_YEAR_MAX: int = 1995

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]


class QuarantineViolationError(PermissionError):
    """Excepción lanzada cuando Gate 2 intenta acceder a datos en cuarentena (S2_OOS / S3_ERA / agregados)."""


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
    Regla determinista por observación `(ISO3, year_ref)` (Spec v1.0 §5):
      - `year_ref < 1945` o `year_ref >= 1996` -> `S3_ERA` (para los 48 países sin excepción).
      - `1945 <= year_ref <= 1995`:
          • si `ISO3 in S1_DEV_COUNTRIES` -> `S1_DEV`
          • en caso contrario -> `S2_OOS`.
    """
    yr = int(year_ref)
    if yr < S1_DEV_YEAR_MIN or yr > S1_DEV_YEAR_MAX:
        return "S3_ERA"
    if str(country_iso3) in S1_DEV_COUNTRIES:
        return "S1_DEV"
    return "S2_OOS"


def evaluate_tensor_quarantine(
    country_iso3: str,
    year_ref: np.ndarray,
    *,
    is_aggregate: bool = False,
    is_full_panel: bool = False,
    allow_gate2_slice: bool = False,
) -> Dict[str, Any]:
    """
    Evalúa herencia estricta de cuarentena sobre un tensor:
      - Solo recibe `split_visibility = "S1_DEV"` y `allowed_in_gate2 = True` cuando
        `allow_gate2_slice = True` (exclusivo de `panels/s1_dev/`), no es agregado regional,
        `country_iso3 in S1_DEV_COUNTRIES` y el `100%` de sus observaciones vive en `1945..1995`.
    """
    y_arr = np.asarray(year_ref, dtype=np.int32)
    counts = {"S1_DEV": 0, "S2_OOS": 0, "S3_ERA": 0}

    if is_aggregate or is_full_panel:
        for yr in y_arr:
            if int(yr) < S1_DEV_YEAR_MIN or int(yr) > S1_DEV_YEAR_MAX:
                counts["S3_ERA"] += 1
            else:
                counts["S2_OOS"] += 1
        return {
            "split_visibility": "QUARANTINED_AGGREGATE_OR_PANEL",
            "allowed_in_gate2": False,
            "allowed_gates": ["G1", "G3"],
            "obs_split_counts": counts,
        }

    for yr in y_arr:
        sp = classify_observation_split(country_iso3, int(yr))
        counts[sp] += 1

    pure_s1 = (
        bool(allow_gate2_slice)
        and str(country_iso3) in S1_DEV_COUNTRIES
        and len(y_arr) > 0
        and counts["S2_OOS"] == 0
        and counts["S3_ERA"] == 0
    )

    if pure_s1:
        vis = "S1_DEV"
        gates = ["G1", "G2", "G3"]
    elif str(country_iso3) not in S1_DEV_COUNTRIES:
        vis = "S2_OOS" if counts["S3_ERA"] == 0 else "S2_OOS_AND_S3_ERA"
        gates = ["G1", "G3"]
    elif not allow_gate2_slice and counts["S2_OOS"] == 0 and counts["S3_ERA"] == 0:
        vis = "BY_COUNTRY_QUARANTINED_USE_S1_PANEL"
        gates = ["G1", "G3"]
    else:
        vis = "S3_ERA" if counts["S1_DEV"] == 0 else "MIXED_S1_AND_S3_QUARANTINED"
        gates = ["G1", "G3"]

    return {
        "split_visibility": vis,
        "allowed_in_gate2": bool(pure_s1),
        "allowed_gates": gates,
        "obs_split_counts": counts,
    }


def write_splits_manifest_with_seal(
    manifest_path: Path,
    artifact_entries: Sequence[Dict[str, Any]],
) -> Tuple[Path, str]:
    """Escribe `splits_manifest.json` en LF determinista y su sello `splits_manifest.sha256`."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    quarantined = [e["relpath"] for e in artifact_entries if not e.get("allowed_in_gate2", False)]
    s1_allowed = [e["relpath"] for e in artifact_entries if e.get("allowed_in_gate2", False)]

    npz_entries = [e for e in artifact_entries if str(e["relpath"]).endswith(".npz")]
    s1_npz_count = sum(1 for e in npz_entries if e.get("allowed_in_gate2", False))
    quar_npz_count = sum(1 for e in npz_entries if not e.get("allowed_in_gate2", False))

    payload = {
        "manifest_version": "gate1_splits_v1.1",
        "s1_dev_countries": list(S1_DEV_COUNTRIES),
        "s1_dev_year_bounds": [S1_DEV_YEAR_MIN, S1_DEV_YEAR_MAX],
        "universe_counts": {
            "WEST_22": len(WEST_22),
            "LATAM_18": len(LATAM_18),
            "CEE_8": len(CEE_8),
            "total": len(UNIVERSE_48),
        },
        "s1_dev_tensor_count": s1_npz_count,
        "quarantined_tensor_count": quar_npz_count,
        "s1_dev_relpaths": sorted(s1_allowed),
        "quarantined_relpaths": sorted(quarantined),
        "tensors": sorted(artifact_entries, key=lambda d: str(d["relpath"])),
    }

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
      - Soporta tanto tensores `.npz` como tablas de panel `.parquet`.
      - En `G2`, `manifest_path` es **siempre obligatorio** (resolviendo automáticamente
        `<repo>/data/canonical/splits_manifest.json` si no se pasa), cerrando cualquier bypass con `manifest_path=None`.
      - Verifica `splits_manifest.sha256`, pertenencia por hash y por ruta canónica `panels/s1_dev*`,
        `verdict != 'RECHAZADO'` e inspección física de cada fila (`ISO3 in S1_DEV_COUNTRIES` y `1945 <= year_ref <= 1995`).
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

        if rel not in set(manifest_data.get("s1_dev_relpaths", [])):
            raise QuarantineViolationError(
                f"Bloqueo G2: ruta '{rel}' no autorizada en s1_dev_relpaths."
            )
        if "/panels/s1_dev" not in f"/{rel}":
            raise QuarantineViolationError(
                f"Bloqueo G2: solo se permiten artefactos dentro de panels/s1_dev ('{rel}')."
            )

        by_rel = {e["relpath"]: e for e in manifest_data.get("tensors", [])}
        entry = by_rel.get(rel)
        file_sha = hashlib.sha256(resolved_file.read_bytes()).hexdigest()
        if entry is None or entry.get("sha256") != file_sha or not entry.get("allowed_in_gate2", False):
            raise QuarantineViolationError(
                f"Bloqueo G2: hash SHA-256 o permiso inválido para '{rel}'."
            )

    # Soporte de tablas .parquet estratificadas
    if resolved_file.suffix.lower() == ".parquet":
        df_p = pd.read_parquet(resolved_file)
        if gate_norm == "G2":
            if df_p.empty:
                raise QuarantineViolationError("Bloqueo G2: panel parquet vacío.")
            bad_isos = set(df_p["country_iso3"].unique()) - set(S1_DEV_COUNTRIES)
            if bad_isos:
                raise QuarantineViolationError(f"Bloqueo G2 en parquet: países prohibidos {sorted(bad_isos)}.")
            if bool(((df_p["year_ref"] < S1_DEV_YEAR_MIN) | (df_p["year_ref"] > S1_DEV_YEAR_MAX)).any()):
                raise QuarantineViolationError("Bloqueo G2 en parquet: contiene años fuera de 1945..1995.")
        return {"metadata": {"artifact_kind": "parquet", "rows": len(df_p)}, "dataframe": df_p}

    with np.load(resolved_file, allow_pickle=False) as raw_npz:
        arrays = {k: raw_npz[k] for k in raw_npz.files}

    if "metadata_json" not in arrays or "year_ref" not in arrays:
        raise QuarantineViolationError(f"Tensor {resolved_file.name} incumple el contrato PoliStateTensor v1.0.")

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
        if iso not in S1_DEV_COUNTRIES:
            raise QuarantineViolationError(
                f"Bloqueo G2: el país '{iso}' pertenece a S2_OOS y está en cuarentena estricta."
            )
        if len(year_ref) == 0 or bool(np.any((year_ref < S1_DEV_YEAR_MIN) | (year_ref > S1_DEV_YEAR_MAX))):
            bad_years = sorted({int(y) for y in year_ref if int(y) < S1_DEV_YEAR_MIN or int(y) > S1_DEV_YEAR_MAX})
            raise QuarantineViolationError(
                f"Bloqueo G2: '{resolved_file.name}' contiene años S3_ERA en cuarentena ({bad_years[:6]})."
            )
        if not bool(meta.get("allowed_in_gate2", False)) or meta.get("split_visibility") != "S1_DEV":
            raise QuarantineViolationError(
                f"Bloqueo G2: metadato split_visibility='{meta.get('split_visibility')}' no autoriza Gate 2."
            )

    return {
        "metadata": meta,
        "arrays": {k: v for k, v in arrays.items() if k != "metadata_json"},
    }
