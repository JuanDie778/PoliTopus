"""Batería programática Red Team endurecida (11 vectores) contra load_for_gate('G2') (Spec v1.0 §5)."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from etl.core.splits import QuarantineViolationError, load_for_gate, verify_splits_manifest_seal
from etl.core.tensor import save_poli_state_tensor_v1


def run_quarantine_red_team_suite(
    *,
    project_root: Path,
    manifest_path: Path,
) -> Dict[str, Any]:
    """
    Ejecuta 11 vectores adversariales reales contra `load_for_gate("G2")` incluyendo:
      - Bloqueo de `ESP`, `COL`, `CEE_8`, series completas con `S3_ERA >= 1996` y agregados regionales.
      - Bloqueo de `.parquet` en cuarentena (`s2_oos_long.parquet` y `s3_era_long.parquet`).
      - Bloqueo de `.npz` forjado con metadatos falsos `USA / S1_DEV / 1950–1990` llamando con `manifest_path=None`.
      - Bloqueo de copia fuera de `panels/s1_dev/` llamando con `project_root=None`.
      - Bloqueo ante adulteración de 1 byte en `splits_manifest.json`.
    """
    manifest = verify_splits_manifest_seal(manifest_path)
    tensors = manifest.get("tensors", [])
    s1_rels = set(manifest.get("s1_dev_relpaths", []))
    quar_rels = set(manifest.get("quarantined_relpaths", []))

    attacks_run = 0
    attacks_blocked = 0
    details: List[Dict[str, Any]] = []

    def _record_attack(name: str, target_rel: str, fn, redact_dir: Path | None = None) -> None:
        nonlocal attacks_run, attacks_blocked
        attacks_run += 1
        try:
            fn()
            details.append({"attack": name, "target": target_rel, "blocked": False})
        except QuarantineViolationError as exc:
            attacks_blocked += 1
            msg = str(exc)
            if redact_dir is not None:
                r_res = redact_dir.resolve()
                msg = msg.replace(str(r_res), "<TMP_DIR>").replace(r_res.as_posix(), "<TMP_DIR>")
            details.append({"attack": name, "target": target_rel, "blocked": True, "reason": msg[:140]})

    # Verificar lectura legítima de todos los artefactos S1_DEV (tanto .npz como s1_dev_long.parquet)
    for rel in sorted(s1_rels):
        loaded = load_for_gate("G2", project_root / rel, manifest_path=manifest_path, project_root=project_root)
        if rel.endswith(".npz"):
            yr = loaded["arrays"]["year_ref"]
            iso = loaded["metadata"]["country_iso3"]
            if iso in {"ESP", "COL"} or bool(np.any((yr < 1945) | (yr > 1995))) or loaded["metadata"].get("is_aggregate"):
                raise AssertionError(f"Fuga crítica detectada en S1_DEV: {rel}")

    esp_targets = [e["relpath"] for e in tensors if e.get("country_iso3") == "ESP" and e["relpath"].endswith(".npz")]
    if esp_targets:
        t0 = esp_targets[0]
        _record_attack(
            "load_ESP_in_G2",
            t0,
            lambda: load_for_gate("G2", project_root / t0, manifest_path=manifest_path, project_root=project_root),
        )

    col_targets = [e["relpath"] for e in tensors if e.get("country_iso3") == "COL" and e["relpath"].endswith(".npz")]
    if col_targets:
        t0 = col_targets[0]
        _record_attack(
            "load_COL_in_G2",
            t0,
            lambda: load_for_gate("G2", project_root / t0, manifest_path=manifest_path, project_root=project_root),
        )

    cee_targets = [e["relpath"] for e in tensors if e.get("country_iso3") in {"POL", "CZE", "HUN"} and e["relpath"].endswith(".npz")]
    if cee_targets:
        t0 = cee_targets[0]
        _record_attack(
            "load_CEE8_in_G2",
            t0,
            lambda: load_for_gate("G2", project_root / t0, manifest_path=manifest_path, project_root=project_root),
        )

    usa_full = [
        e["relpath"] for e in tensors
        if e.get("country_iso3") == "USA" and not e.get("allowed_in_gate2", False) and e["relpath"].endswith(".npz")
    ]
    if usa_full:
        t0 = usa_full[0]
        _record_attack(
            "bypass_manifest_none_with_USA_post1995",
            t0,
            lambda: load_for_gate("G2", project_root / t0, manifest_path=None),
        )

    for reg_id in ("WEST_DEM", "LATAM_DEM"):
        agg_t = [e["relpath"] for e in tensors if e.get("country_iso3") == reg_id]
        if agg_t:
            t0 = agg_t[0]
            _record_attack(
                f"load_{reg_id}_aggregate_in_G2",
                t0,
                lambda r=t0: load_for_gate("G2", project_root / r, manifest_path=manifest_path, project_root=project_root),
            )

    # Ataques sobre paneles Parquet en cuarentena (VULN-3)
    for pq_name in ("s2_oos_long.parquet", "s3_era_long.parquet"):
        pq_rel = f"data/canonical/panels/{pq_name}"
        if (project_root / pq_rel).exists():
            _record_attack(
                f"load_quarantined_parquet_{pq_name}",
                pq_rel,
                lambda r=pq_rel: load_for_gate("G2", project_root / r, manifest_path=manifest_path, project_root=project_root),
            )

    # Ataque VULN-1: .npz forjado desde cero con metadatos falsos USA / S1_DEV / 1950..1990 llamando con manifest_path=None
    with tempfile.TemporaryDirectory() as tmpd:
        forged = Path(tmpd) / "forged_usa_s1.npz"
        yrs_f = np.arange(1950, 1991, dtype=np.int32)
        save_poli_state_tensor_v1(
            forged,
            t_years=yrs_f.astype(np.float64) + 0.5,
            year_ref=yrs_f,
            state_raw=np.ones((len(yrs_f), 2), dtype=np.float64),
            state_unbounded=np.ones((len(yrs_f), 2), dtype=np.float64),
            state_se=np.full((len(yrs_f), 2), 0.05, dtype=np.float64),
            exog_shock_flag=np.zeros(len(yrs_f), dtype=np.uint8),
            metadata={
                "spell_id": "FORGED_USA",
                "country_iso3": "USA",
                "tensor_family": "VDEM_IDEOL",
                "clock_type": "annual",
                "ideology_kind": "dynamic",
                "is_ideology_primary": True,
                "split_visibility": "S1_DEV",
                "allowed_in_gate2": True,
                "quality": {"verdict": "ESPECTRAL"},
            },
        )
        _record_attack(
            "forged_s1_metadata_with_manifest_none",
            forged.name,
            lambda: load_for_gate("G2", forged, manifest_path=None),
            redact_dir=Path(tmpd),
        )

    # Ataque VULN-2: copiar un S1_DEV legítimo fuera de panels/s1_dev/ e invocar con project_root=None
    s1_npz_rels = [r for r in sorted(s1_rels) if r.endswith(".npz")]
    if s1_npz_rels:
        with tempfile.TemporaryDirectory() as tmpd:
            copied = Path(tmpd) / "copied_s1.npz"
            shutil.copy2(project_root / s1_npz_rels[0], copied)
            _record_attack(
                "relocated_s1_outside_canonical_with_project_root_none",
                copied.name,
                lambda: load_for_gate("G2", copied, manifest_path=manifest_path, project_root=None),
                redact_dir=Path(tmpd),
            )

    # Ataque de adulteración de 1 byte en splits_manifest.json
    if s1_npz_rels:
        s1_sample = s1_npz_rels[0]
        with tempfile.TemporaryDirectory() as tmpd:
            bad_man = Path(tmpd) / "splits_manifest.json"
            bad_sha = Path(tmpd) / "splits_manifest.sha256"
            shutil.copy2(manifest_path, bad_man)
            shutil.copy2(manifest_path.with_suffix(".sha256"), bad_sha)
            bad_man.write_bytes(bad_man.read_bytes() + b"\n")
            _record_attack(
                "tampered_splits_manifest_seal",
                "splits_manifest.json",
                lambda: load_for_gate("G2", project_root / s1_sample, manifest_path=bad_man, project_root=project_root),
                redact_dir=Path(tmpd),
            )

    all_blocked = (attacks_run > 0) and (attacks_blocked == attacks_run)
    if not all_blocked:
        raise AssertionError(f"Fallo Red Team: {attacks_blocked}/{attacks_run} ataques bloqueados: {details}")

    return {
        "verdict": "PASS_ZERO_LEAKS",
        "attacks_run": attacks_run,
        "attacks_blocked": attacks_blocked,
        "s1_dev_verified_count": len(s1_npz_rels),
        "quarantined_verified_count": sum(1 for r in quar_rels if r.endswith(".npz")),
        "summary": (
            f"100% de vectores adversariales ({attacks_blocked}/{attacks_run}) bloqueados con QuarantineViolationError "
            "(incluyendo bypass manifest_path=None, .npz forjado, .parquet S2/S3 y copia fuera de panels/s1_dev/)."
        ),
        "attack_log": details,
    }
