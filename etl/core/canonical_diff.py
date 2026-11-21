"""Verificador criptográfico de invariancia de arrays entre snapshots canónicos Gate 1 (v1.1 -> v1.2a -> v1.2b)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from etl.core.io import write_json_lf


def _hash_npz_arrays(npz_path: Path) -> tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
    with np.load(npz_path, allow_pickle=False) as npz:
        arr_map: Dict[str, Dict[str, Any]] = {}
        for key in sorted(npz.files):
            if key == "metadata_json":
                continue
            arr = np.ascontiguousarray(npz[key])
            arr_map[key] = {
                "dtype": str(arr.dtype),
                "shape": list(arr.shape),
                "sha256": hashlib.sha256(arr.tobytes(order="C")).hexdigest(),
            }
        meta = json.loads(str(npz["metadata_json"].item()))
    return arr_map, meta


def _locate_fingerprint_json(base_dir: Path) -> Path:
    candidates = sorted(base_dir.glob("*_array_fingerprints.json"))
    if not candidates:
        raise FileNotFoundError(f"No se halló ningún '*_array_fingerprints.json' en {base_dir}")
    return candidates[0]


def compute_canonical_diff_against_snapshot(
    *,
    project_root: Path,
    base_dir: Path,
    strict_s1_dev: bool = True,
    strict_zero_modified_or_removed: bool = False,
) -> Dict[str, Any]:
    fp_path = _locate_fingerprint_json(base_dir)
    fp_base = json.loads(fp_path.read_text(encoding="utf-8"))
    base_tensors: Dict[str, Any] = fp_base["tensors"]
    base_tag = base_dir.name

    cur_splits_path = project_root / "data" / "canonical" / "splits_manifest.json"
    cur_splits = json.loads(cur_splits_path.read_text(encoding="utf-8"))
    cur_npz_rels = sorted(
        e["relpath"] for e in cur_splits["tensors"] if str(e["relpath"]).endswith(".npz")
    )
    cur_s1_legacy_rels = sorted(
        r for r in cur_splits.get("s1_dev_relpaths", []) if str(r).endswith(".npz")
    )

    # En v1.1 todos los allowed_in_gate2 eran los 16 legados; en v1.2a+ filtramos gate2_bucket == 's1_dev_legacy' si existe
    base_s1_rels = sorted(
        rel
        for rel, obj in base_tensors.items()
        if (
            obj.get("gate2_bucket") == "s1_dev_legacy"
            if "gate2_bucket" in obj and obj.get("gate2_bucket") is not None
            else bool(obj.get("allowed_in_gate2"))
        )
    )

    s1_invariance_failures: List[Dict[str, Any]] = []
    s1_metadata_added_keys: Dict[str, List[str]] = {}

    if cur_s1_legacy_rels != base_s1_rels:
        s1_invariance_failures.append(
            {
                "error": "s1_dev_relpaths_set_changed",
                "base": base_s1_rels,
                "current": cur_s1_legacy_rels,
            }
        )

    for rel in base_s1_rels:
        cur_p = project_root / rel
        if not cur_p.exists():
            s1_invariance_failures.append({"relpath": rel, "error": "missing_on_disk"})
            continue
        cur_arrs, cur_meta = _hash_npz_arrays(cur_p)
        base_arrs = base_tensors[rel]["arrays"]
        base_meta = base_tensors[rel]["metadata"]
        if cur_arrs != base_arrs:
            s1_invariance_failures.append(
                {
                    "relpath": rel,
                    "error": "array_bytes_or_shape_changed",
                    "base_arrays": base_arrs,
                    "current_arrays": cur_arrs,
                }
            )
        added_k = sorted(set(cur_meta.keys()) - set(base_meta.keys()))
        s1_metadata_added_keys[rel] = added_k

    base_rel_set = set(base_tensors.keys())
    cur_rel_set = set(cur_npz_rels)

    added_rels = sorted(cur_rel_set - base_rel_set)
    removed_rels = sorted(base_rel_set - cur_rel_set)
    common_rels = sorted(base_rel_set & cur_rel_set)

    common_identical_arrays: List[str] = []
    common_modified_arrays: List[Dict[str, Any]] = []

    for rel in common_rels:
        cur_arrs, _ = _hash_npz_arrays(project_root / rel)
        if cur_arrs == base_tensors[rel]["arrays"]:
            common_identical_arrays.append(rel)
        else:
            common_modified_arrays.append({"relpath": rel})

    s1_all_identical = (len(base_s1_rels) == 16) and (len(s1_invariance_failures) == 0)
    if strict_s1_dev and not s1_all_identical:
        raise AssertionError(
            f"STOP OBLIGATORIO: detectado cambio en arrays de los 16 tensores S1_DEV frente a {base_tag}: {s1_invariance_failures}"
        )

    all_base_retained_identical = (
        len(removed_rels) == 0
        and len(common_modified_arrays) == 0
        and len(common_identical_arrays) == len(base_rel_set)
    )
    if strict_zero_modified_or_removed and not all_base_retained_identical:
        raise AssertionError(
            f"STOP OBLIGATORIO: v1.2b alteró o eliminó tensores existentes de {base_tag}: "
            f"removed={removed_rels}, modified={common_modified_arrays}"
        )

    return {
        "schema_version": "canonical_diff_1.1",
        "base_snapshot": base_tag,
        "base_fingerprint_file": fp_path.name,
        "s1_dev_16_bit_for_bit_array_identical": bool(s1_all_identical),
        "all_base_npz_bit_for_bit_array_identical": bool(all_base_retained_identical),
        "s1_dev_legacy_count_v11": len(base_s1_rels),
        "s1_dev_legacy_count_v12a": len(cur_s1_legacy_rels),
        "s1_dev_invariance_failures": s1_invariance_failures,
        "s1_dev_metadata_new_keys_sample": next(iter(s1_metadata_added_keys.values()), []),
        "base_total_npz": len(base_rel_set),
        "current_total_npz": len(cur_rel_set),
        "v11_total_npz": len(base_rel_set),
        "v12a_total_npz": len(cur_rel_set),
        "common_retained_npz_count": len(common_rels),
        "common_identical_arrays_count": len(common_identical_arrays),
        "common_modified_arrays_count": len(common_modified_arrays),
        "common_modified_arrays": common_modified_arrays,
        "removed_from_v11_count": len(removed_rels),
        "removed_from_v11_relpaths": removed_rels,
        "added_in_v12a_count": len(added_rels),
        "added_in_v12a_relpaths": added_rels,
    }


def compute_v11_to_v12_canonical_diff(
    *,
    project_root: Path,
    base_v11_dir: Path,
    strict_s1_dev: bool = True,
) -> Dict[str, Any]:
    return compute_canonical_diff_against_snapshot(
        project_root=project_root,
        base_dir=base_v11_dir,
        strict_s1_dev=strict_s1_dev,
        strict_zero_modified_or_removed=False,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Verifica invariancia bit a bit de arrays entre snapshots de Gate 1.")
    ap.add_argument("--base", type=str, default="reports/gate1_audit/v1_2a", help="Directorio snapshot base (v1_1 o v1_2a).")
    ap.add_argument("--out", type=str, default="", help="Ruta JSON de salida opcional.")
    args = ap.parse_args()

    root = Path(__file__).resolve().parents[2]
    base_dir = (root / args.base).resolve()
    strict_all = base_dir.name != "v1_1"
    diff_res = compute_canonical_diff_against_snapshot(
        project_root=root,
        base_dir=base_dir,
        strict_s1_dev=True,
        strict_zero_modified_or_removed=strict_all,
    )
    default_name = f"{base_dir.name}_to_current_diff.json" if base_dir.name != "v1_1" else "v1_1_to_v1_2a_diff.json"
    out_p = (root / args.out).resolve() if args.out else (root / "reports" / "gate1_audit" / default_name)
    sha = write_json_lf(out_p, diff_res)
    print(
        f"[CANONICAL DIFF OK] base={base_dir.name} | s1_dev_16_identical={diff_res['s1_dev_16_bit_for_bit_array_identical']} | "
        f"common_identical={diff_res['common_identical_arrays_count']}/{diff_res['common_retained_npz_count']} | "
        f"added={diff_res['added_in_v12a_count']} | removed={diff_res['removed_from_v11_count']} | sha256={sha[:16]}"
    )


if __name__ == "__main__":
    main()
