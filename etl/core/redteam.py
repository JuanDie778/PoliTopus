"""Batería programática Red Team endurecida (15 vectores) contra load_for_gate('G2') (Spec v1.2 §5)."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from etl.core.splits import (
    QuarantineViolationError,
    S1_DEV_COUNTRIES,
    load_for_gate,
    verify_splits_manifest_seal,
    write_splits_manifest_with_seal,
)
from etl.core.tensor import save_poli_state_tensor_v1


def _build_signed_tmp_attack_env(
    tmp_root: Path,
    *,
    rel_npz: str,
    iso: str,
    years: np.ndarray,
    split_vis: str,
) -> tuple[Path, Path]:
    npz_path = tmp_root / rel_npz
    t = years.astype(np.float64) + 0.5
    x = np.column_stack([np.linspace(-0.4, 0.4, len(t)), np.linspace(0.1, 0.7, len(t))])
    se = np.full_like(x, 0.05)
    fl = np.zeros(len(t), dtype=np.uint8)
    rec = save_poli_state_tensor_v1(
        npz_path,
        t_years=t,
        year_ref=years.astype(np.int32),
        state_raw=x,
        state_unbounded=x.copy(),
        state_se=se,
        exog_shock_flag=fl,
        metadata={
            "spell_id": npz_path.stem,
            "country_iso3": iso,
            "tensor_family": "VDEM_IDEOL",
            "clock_type": "annual",
            "causal_class": "B",
            "ideology_kind": "dynamic",
            "is_ideology_primary": True,
            "split_visibility": split_vis,
            "allowed_in_gate2": True,
            "quality": {"verdict": "ESPECTRAL"},
        },
    )
    rec["relpath"] = rel_npz
    rec["gate2_bucket"] = "s1_long_dev"
    man_path = tmp_root / "data" / "canonical" / "splits_manifest.json"
    write_splits_manifest_with_seal(man_path, [rec])
    return npz_path, man_path


def run_quarantine_red_team_suite(
    *,
    project_root: Path,
    manifest_path: Path,
) -> Dict[str, Any]:
    """
    Ejecuta 15 vectores adversariales reales contra `load_for_gate("G2")` (Spec v1.2 §5):
      - V1–V11: bloqueo de `ESP`, `COL`, `CEE_8`, `USA >= 1996`, agregados regionales,
        `.parquet` en cuarentena, `.npz` forjado con `manifest_path=None`, copia fuera de
        `panels/s1_dev/` y adulteración de 1 byte en `splits_manifest.json`.
      - V12 (`infiltrated_1996_row_in_s1_long_dev`): tensor USA `1857–1995` con una fila `year_ref=1996`
        infiltrada en `panels/s1_long_dev/` incluso bajo manifiesto firmado.
      - V13 (`gbr_pre1945_quarantined_in_s1_long_dev`): tensor `GBR 1900–1944` (`S3_PRE1945_QUARANTINED`
        bajo `P1 = B`) infiltrado en `panels/s1_long_dev/`.
      - V14 (`s2_oos_pre1945_leak`): tensor `ARG 1912–1944` (`S2_OOS` pre-1945) infiltrado en `panels/s1_long_dev/`.
      - V15 (`unmanifested_usa_long_relocated`): copia de tensor `USA <= 1995` legítimo fuera de
        `panels/s1_dev/` y `panels/s1_long_dev/` invocada con `project_root=None`.
    """
    manifest = verify_splits_manifest_seal(manifest_path)
    tensors = manifest.get("tensors", [])
    s1_rels = set(manifest.get("s1_dev_relpaths", []))
    g2_auth_rels = set(manifest.get("gate2_authorized_relpaths") or s1_rels)
    s1_long_rels = set(manifest.get("s1_long_dev_relpaths", []))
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

    # Verificar lectura legítima de todos los artefactos autorizados en Gate 2 (s1_dev + s1_long_dev)
    for rel in sorted(g2_auth_rels):
        loaded = load_for_gate("G2", project_root / rel, manifest_path=manifest_path, project_root=project_root)
        if rel.endswith(".npz"):
            yr = loaded["arrays"]["year_ref"]
            iso = loaded["metadata"]["country_iso3"]
            in_long = "/panels/s1_long_dev/" in f"/{rel}"
            if loaded["metadata"].get("is_aggregate") or iso in {"ESP", "COL"} or bool(np.any(yr > 1995)):
                raise AssertionError(f"Fuga crítica detectada en artefacto G2: {rel}")
            if in_long and iso != "USA":
                raise AssertionError(f"Fuga crítica P1=B en s1_long_dev (solo USA permitido): {rel} ({iso})")
            if (not in_long) and (iso not in S1_DEV_COUNTRIES or bool(np.any(yr < 1945))):
                raise AssertionError(f"Fuga crítica en s1_dev (1945..1995 requerido): {rel}")

    esp_targets = [e["relpath"] for e in tensors if e.get("country_iso3") == "ESP" and e["relpath"].endswith(".npz")]
    if esp_targets:
        t0 = esp_targets[0]
        _record_attack(
            "load_ESP_in_G2",
            t0,
            lambda r=t0: load_for_gate("G2", project_root / r, manifest_path=manifest_path, project_root=project_root),
        )

    col_targets = [e["relpath"] for e in tensors if e.get("country_iso3") == "COL" and e["relpath"].endswith(".npz")]
    if col_targets:
        t0 = col_targets[0]
        _record_attack(
            "load_COL_in_G2",
            t0,
            lambda r=t0: load_for_gate("G2", project_root / r, manifest_path=manifest_path, project_root=project_root),
        )

    cee_targets = [e["relpath"] for e in tensors if e.get("country_iso3") in {"POL", "CZE", "HUN"} and e["relpath"].endswith(".npz")]
    if cee_targets:
        t0 = cee_targets[0]
        _record_attack(
            "load_CEE8_in_G2",
            t0,
            lambda r=t0: load_for_gate("G2", project_root / r, manifest_path=manifest_path, project_root=project_root),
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
            lambda r=t0: load_for_gate("G2", project_root / r, manifest_path=None),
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

    for pq_name in ("s2_oos_long.parquet", "s3_era_long.parquet"):
        pq_rel = f"data/canonical/panels/{pq_name}"
        if (project_root / pq_rel).exists():
            _record_attack(
                f"load_quarantined_parquet_{pq_name}",
                pq_rel,
                lambda r=pq_rel: load_for_gate("G2", project_root / r, manifest_path=manifest_path, project_root=project_root),
            )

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

    # V12: Tensor USA en panels/s1_long_dev/ con 1857..1995 + 1 fila infiltrada year_ref=1996
    with tempfile.TemporaryDirectory() as tmpd:
        troot = Path(tmpd)
        yrs_v12 = np.append(np.arange(1857, 1996, 2, dtype=np.int32), np.int32(1996))
        rel_v12 = "data/canonical/panels/s1_long_dev/USA_INFILTRATED_1996.npz"
        npz_v12, man_v12 = _build_signed_tmp_attack_env(
            troot, rel_npz=rel_v12, iso="USA", years=yrs_v12, split_vis="S1_LONG_DEV"
        )
        _record_attack(
            "infiltrated_1996_row_in_s1_long_dev",
            rel_v12,
            lambda: load_for_gate("G2", npz_v12, manifest_path=man_v12, project_root=troot),
            redact_dir=troot,
        )

    # V13: Tensor GBR 1900..1944 (S3_PRE1945_QUARANTINED bajo P1=B) en panels/s1_long_dev/
    with tempfile.TemporaryDirectory() as tmpd:
        troot = Path(tmpd)
        yrs_v13 = np.arange(1900, 1945, dtype=np.int32)
        rel_v13 = "data/canonical/panels/s1_long_dev/GBR_PRE1945_QUARANTINED.npz"
        npz_v13, man_v13 = _build_signed_tmp_attack_env(
            troot, rel_npz=rel_v13, iso="GBR", years=yrs_v13, split_vis="S1_LONG_DEV"
        )
        _record_attack(
            "gbr_pre1945_quarantined_in_s1_long_dev",
            rel_v13,
            lambda: load_for_gate("G2", npz_v13, manifest_path=man_v13, project_root=troot),
            redact_dir=troot,
        )

    # V14: Tensor S2_OOS pre-1945 (ARG 1912..1944) infiltrado en panels/s1_long_dev/
    with tempfile.TemporaryDirectory() as tmpd:
        troot = Path(tmpd)
        yrs_v14 = np.arange(1912, 1945, dtype=np.int32)
        rel_v14 = "data/canonical/panels/s1_long_dev/ARG_PRE1945_S2_OOS.npz"
        npz_v14, man_v14 = _build_signed_tmp_attack_env(
            troot, rel_npz=rel_v14, iso="ARG", years=yrs_v14, split_vis="S1_LONG_DEV"
        )
        _record_attack(
            "s2_oos_pre1945_leak",
            rel_v14,
            lambda: load_for_gate("G2", npz_v14, manifest_path=man_v14, project_root=troot),
            redact_dir=troot,
        )

    # V15: Copia de tensor USA <= 1995 legítimo fuera de panels/s1_dev/ y panels/s1_long_dev/ sin entrada en manifiesto
    s1_long_npz_rels = [r for r in sorted(s1_long_rels) if r.endswith(".npz")]
    donor_rel = s1_long_npz_rels[0] if s1_long_npz_rels else (s1_npz_rels[0] if s1_npz_rels else None)
    with tempfile.TemporaryDirectory() as tmpd:
        troot = Path(tmpd)
        relocated_usa = troot / "USA_LONG_UNMANIFESTED.npz"
        if donor_rel is not None and (project_root / donor_rel).exists():
            shutil.copy2(project_root / donor_rel, relocated_usa)
        else:
            yrs_u = np.arange(1857, 1996, 2, dtype=np.int32)
            save_poli_state_tensor_v1(
                relocated_usa,
                t_years=yrs_u.astype(np.float64) + 0.2,
                year_ref=yrs_u,
                state_raw=np.column_stack([np.linspace(-0.3, 0.3, len(yrs_u)), np.linspace(0.2, 0.8, len(yrs_u))]),
                state_unbounded=np.column_stack([np.linspace(-0.3, 0.3, len(yrs_u)), np.linspace(0.2, 0.8, len(yrs_u))]),
                state_se=np.full((len(yrs_u), 2), 0.04, dtype=np.float64),
                exog_shock_flag=np.zeros(len(yrs_u), dtype=np.uint8),
                metadata={
                    "spell_id": "USA_LONG_UNMANIFESTED",
                    "country_iso3": "USA",
                    "tensor_family": "USA_VOTEVIEW_BICAMERAL_BIENNIAL",
                    "clock_type": "biennial",
                    "ideology_kind": "dynamic",
                    "is_ideology_primary": True,
                    "split_visibility": "S1_LONG_DEV",
                    "allowed_in_gate2": True,
                    "quality": {"verdict": "ESPECTRAL"},
                },
            )
        _record_attack(
            "unmanifested_usa_long_relocated",
            relocated_usa.name,
            lambda: load_for_gate("G2", relocated_usa, manifest_path=manifest_path, project_root=None),
            redact_dir=troot,
        )

    all_blocked = (attacks_run > 0) and (attacks_blocked == attacks_run)
    if not all_blocked:
        raise AssertionError(f"Fallo Red Team: {attacks_blocked}/{attacks_run} ataques bloqueados: {details}")

    g2_npz_count = sum(1 for r in g2_auth_rels if r.endswith(".npz"))
    return {
        "verdict": "PASS_ZERO_LEAKS",
        "attacks_run": attacks_run,
        "attacks_blocked": attacks_blocked,
        "s1_dev_verified_count": len(s1_npz_rels),
        "s1_long_dev_verified_count": len(s1_long_npz_rels),
        "gate2_authorized_verified_count": g2_npz_count,
        "quarantined_verified_count": sum(1 for r in quar_rels if r.endswith(".npz")),
        "summary": (
            f"100% de vectores adversariales ({attacks_blocked}/{attacks_run}) bloqueados con QuarantineViolationError "
            "(incluyendo V12 fila 1996 infiltrada, V13 GBR<=1944 en s1_long_dev, V14 S2_OOS<=1944 y V15 copia no manifestada)."
        ),
        "attack_log": details,
    }
