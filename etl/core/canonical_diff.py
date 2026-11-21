"""Verificador criptográfico de invariancia de arrays v1.1 -> v1.2a para los 16 tensores S1_DEV y diff global."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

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


def compute_v11_to_v12_canonical_diff(
    *,
    project_root: Path,
    base_v11_dir: Path,
    strict_s1_dev: bool = True,
) -> Dict[str, Any]:
    fp_path = base_v11_dir / "v1_1_array_fingerprints.json"
    if not fp_path.exists():
        raise FileNotFoundError(f"Falta huella base v1.1 en {fp_path}")

    fp_base = json.loads(fp_path.read_text(encoding="utf-8"))
    v11_tensors: Dict[str, Any] = fp_base["tensors"]

    cur_splits_path = project_root / "data" / "canonical" / "splits_manifest.json"
    cur_splits = json.loads(cur_splits_path.read_text(encoding="utf-8"))
    cur_npz_rels = sorted(
        e["relpath"] for e in cur_splits["tensors"] if str(e["relpath"]).endswith(".npz")
    )
    cur_s1_legacy_rels = sorted(
        r for r in cur_splits.get("s1_dev_relpaths", []) if str(r).endswith(".npz")
    )

    v11_s1_rels = sorted(rel for rel, obj in v11_tensors.items() if obj.get("allowed_in_gate2"))

    s1_invariance_failures: List[Dict[str, Any]] = []
    s1_metadata_added_keys: Dict[str, List[str]] = {}

    if cur_s1_legacy_rels != v11_s1_rels:
        s1_invariance_failures.append(
            {
                "error": "s1_dev_relpaths_set_changed",
                "v11": v11_s1_rels,
                "v12": cur_s1_legacy_rels,
            }
        )

    for rel in v11_s1_rels:
        cur_p = project_root / rel
        if not cur_p.exists():
            s1_invariance_failures.append({"relpath": rel, "error": "missing_on_disk"})
            continue
        cur_arrs, cur_meta = _hash_npz_arrays(cur_p)
        base_arrs = v11_tensors[rel]["arrays"]
        base_meta = v11_tensors[rel]["metadata"]
        if cur_arrs != base_arrs:
            s1_invariance_failures.append(
                {
                    "relpath": rel,
                    "error": "array_bytes_or_shape_changed",
                    "v11_arrays": base_arrs,
                    "v12_arrays": cur_arrs,
                }
            )
        added_k = sorted(set(cur_meta.keys()) - set(base_meta.keys()))
        s1_metadata_added_keys[rel] = added_k

    v11_rel_set = set(v11_tensors.keys())
    cur_rel_set = set(cur_npz_rels)

    added_rels = sorted(cur_rel_set - v11_rel_set)
    removed_rels = sorted(v11_rel_set - cur_rel_set)
    common_rels = sorted(v11_rel_set & cur_rel_set)

    common_identical_arrays: List[str] = []
    common_modified_arrays: List[Dict[str, Any]] = []

    for rel in common_rels:
        cur_arrs, _ = _hash_npz_arrays(project_root / rel)
        if cur_arrs == v11_tensors[rel]["arrays"]:
            common_identical_arrays.append(rel)
        else:
            common_modified_arrays.append({"relpath": rel})

    s1_all_identical = (len(v11_s1_rels) == 16) and (len(s1_invariance_failures) == 0)
    if strict_s1_dev and not s1_all_identical:
        raise AssertionError(
            f"STOP OBLIGATORIO: detectado cambio en arrays de los 16 tensores S1_DEV: {s1_invariance_failures}"
        )

    return {
        "schema_version": "canonical_diff_v1_1_to_v1_2a_1.0",
        "s1_dev_16_bit_for_bit_array_identical": bool(s1_all_identical),
        "s1_dev_legacy_count_v11": len(v11_s1_rels),
        "s1_dev_legacy_count_v12a": len(cur_s1_legacy_rels),
        "s1_dev_invariance_failures": s1_invariance_failures,
        "s1_dev_metadata_new_keys_sample": next(iter(s1_metadata_added_keys.values()), []),
        "v11_total_npz": len(v11_rel_set),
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


def main() -> None:
    ap = argparse.ArgumentParser(description="Verifica invariancia bit a bit de arrays entre Gate 1 v1.1 y v1.2a.")
    ap.add_argument("--base", type=str, default="reports/gate1_audit/v1_1", help="Directorio snapshot v1.1.")
    args = ap.parse_args()

    root = Path(__file__).resolve().parents[2]
    diff_res = compute_v11_to_v12_canonical_diff(
        project_root=root,
        base_v11_dir=(root / args.base).resolve(),
        strict_s1_dev=True,
    )
    out_p = root / "reports" / "gate1_audit" / "v1_1_to_v1_2a_diff.json"
    sha = write_json_lf(out_p, diff_res)
    print(
        f"[CANONICAL DIFF OK] s1_dev_16_identical={diff_res['s1_dev_16_bit_for_bit_array_identical']} | "
        f"common_identical={diff_res['common_identical_arrays_count']}/{diff_res['common_retained_npz_count']} | "
        f"added={diff_res['added_in_v12a_count']} | removed={diff_res['removed_from_v11_count']} | sha256={sha[:16]}"
    )


if __name__ == "__main__":
    main()
