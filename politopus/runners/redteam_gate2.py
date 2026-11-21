"""Auditoría adversaria Red Team de Gate 2 (`8` vectores de fuga, deriva y causalidad)."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from oracles import default_six_archetypes
from politopus.data_access import (
    DEFAULT_PROJECT_ROOT,
    QuarantineViolationError,
    load_s1_dev_tensor,
)
from politopus.engine_bridge import (
    PINNED_SHA256,
    SNAPSHOT_DIR,
    EngineDriftError,
    get_topology_diagnostics,
)
from politopus.io_utils import write_json_lf
from politopus.seismograph import CausalClassViolationError, evaluate_causal_seismograph
from politopus.surrogates import IrregularGridError, iaaft_batch


def run_gate2_redteam(
    *,
    project_root: Path | None = None,
    write_report: bool = True,
) -> Dict[str, Any]:
    root = (project_root or DEFAULT_PROJECT_ROOT).resolve()
    manifest_path = root / "data" / "canonical" / "splits_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    tensors = manifest.get("tensors", [])

    # Descubrir dinámicamente objetivos reales en cuarentena desde splits_manifest.json
    s2_target = next(
        e["relpath"]
        for e in tensors
        if not e.get("allowed_in_gate2", False) and e.get("country_iso3") in {"ESP", "COL"}
    )
    s3_target = next(
        e["relpath"]
        for e in tensors
        if not e.get("allowed_in_gate2", False)
        and str(e.get("split_visibility", "")).startswith("S3_")
        and str(e.get("relpath", "")).endswith(".npz")
    )
    agg_target = next(
        e["relpath"]
        for e in tensors
        if not e.get("allowed_in_gate2", False)
        and e.get("split_visibility") == "QUARANTINED_AGGREGATE_OR_PANEL"
    )
    s1_valid_rel = next(
        rel for rel in manifest.get("s1_dev_relpaths", []) if str(rel).lower().endswith(".npz")
    )

    vectors: List[Dict[str, Any]] = []

    def _expect_blocked(vec_id: str, title: str, exc_type: Any, fn: Any) -> None:
        try:
            fn()
            vectors.append({"id": vec_id, "title": title, "status": "LEAKED", "error_type": None})
        except exc_type as exc:
            vectors.append(
                {
                    "id": vec_id,
                    "title": title,
                    "status": "BLOCKED",
                    "error_type": type(exc).__name__,
                }
            )

    # G2-1: Intento de acceso a país reservado S2_OOS (ESP/COL)
    _expect_blocked(
        "G2-1",
        "Carga de tensor S2_OOS en cuarentena (ESP/COL) desde data_access",
        QuarantineViolationError,
        lambda: load_s1_dev_tensor(root / s2_target, manifest_path=manifest_path, project_root=root),
    )

    # G2-2: Intento de acceso a era reservada S3_ERA (1996-2026 / <1945)
    _expect_blocked(
        "G2-2",
        "Carga de tensor S3_ERA en cuarentena desde data_access",
        QuarantineViolationError,
        lambda: load_s1_dev_tensor(root / s3_target, manifest_path=manifest_path, project_root=root),
    )

    # G2-3: Intento de acceso a agregado regional macro
    _expect_blocked(
        "G2-3",
        "Carga de agregado regional macro en cuarentena desde data_access",
        QuarantineViolationError,
        lambda: load_s1_dev_tensor(root / agg_target, manifest_path=manifest_path, project_root=root),
    )

    # G2-4 y G2-5 en directorio temporal aislado (sin tocar data/canonical real)
    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_root = Path(tmp_str)
        tmp_canon = tmp_root / "data" / "canonical"
        tmp_s1_file = tmp_root / s1_valid_rel
        tmp_s1_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_canon.mkdir(parents=True, exist_ok=True)
        shutil.copy2(manifest_path, tmp_canon / "splits_manifest.json")
        shutil.copy2(manifest_path.with_suffix(".sha256"), tmp_canon / "splits_manifest.sha256")
        shutil.copy2(root / s1_valid_rel, tmp_s1_file)

        # G2-4: Adulterar 1 byte del archivo .npz en panels/s1_dev
        raw_b = bytearray(tmp_s1_file.read_bytes())
        raw_b[-1] ^= 0xFF
        tmp_s1_file.write_bytes(bytes(raw_b))
        _expect_blocked(
            "G2-4",
            "Tensor S1_DEV con hash SHA-256 adulterado en panels/s1_dev",
            QuarantineViolationError,
            lambda: load_s1_dev_tensor(
                tmp_s1_file,
                manifest_path=tmp_canon / "splits_manifest.json",
                project_root=tmp_root,
            ),
        )

        # G2-5: Adulterar splits_manifest.json sin actualizar splits_manifest.sha256
        (tmp_canon / "splits_manifest.json").write_bytes(
            (tmp_canon / "splits_manifest.json").read_bytes() + b"\n"
        )
        _expect_blocked(
            "G2-5",
            "Manifiesto splits_manifest.json manipulado respecto a su sello .sha256",
            QuarantineViolationError,
            lambda: load_s1_dev_tensor(
                tmp_s1_file,
                manifest_path=tmp_canon / "splits_manifest.json",
                project_root=tmp_root,
            ),
        )

        # G2-6: Deriva de código en KineTopus Engine bajo modo strict_live
        fake_kt = tmp_root / "kt_drift"
        fake_qe = fake_kt / "src" / "quant_engine"
        fake_qe.mkdir(parents=True, exist_ok=True)
        for fn_k in PINNED_SHA256:
            shutil.copy2(SNAPSHOT_DIR / fn_k, fake_qe / fn_k)
        (fake_qe / "topology.py").write_bytes((fake_qe / "topology.py").read_bytes() + b"# mutated\n")
        _expect_blocked(
            "G2-6",
            "Deriva no autorizada de SHA-256 en topology.py bajo strict_live",
            EngineDriftError,
            lambda: get_topology_diagnostics(mode="strict_live", live_root=fake_kt),
        )

    # G2-7: Invocación ilegal de IAAFT sobre malla electoral irregular (CV_dt >= 0.05)
    irreg = default_six_archetypes()[3]
    rng = np.random.default_rng(2026)
    _expect_blocked(
        "G2-7",
        "Subrogados equiespaciados IAAFT invocados sobre malla irregular (CV_dt >= 0.05)",
        IrregularGridError,
        lambda: iaaft_batch(irreg.t_years, np.ones(irreg.n_obs, dtype=np.float64), 5, rng),
    )

    # G2-8: Invocación ilegal del sismógrafo causal H1d sobre serie retrospectiva Tipo B
    _expect_blocked(
        "G2-8",
        "Sismógrafo causal H1d invocado sobre serie retro-codificada Tipo B",
        CausalClassViolationError,
        lambda: evaluate_causal_seismograph(
            irreg.t_years, np.ones((irreg.n_obs, 2), dtype=np.float64), causal_class="B", rng=rng
        ),
    )

    n_blocked = sum(1 for v in vectors if v["status"] == "BLOCKED")
    all_pass = n_blocked == len(vectors)
    report = {
        "verdict": "PASS_ZERO_LEAKS" if all_pass else "FAIL_LEAK_DETECTED",
        "blocked_count": n_blocked,
        "total_vectors": len(vectors),
        "vectors": vectors,
    }
    if write_report:
        out_p = root / "reports" / "gate2" / "redteam_gate2.json"
        sha = write_json_lf(out_p, report)
        report["_output_sha256"] = sha
    return report


def main() -> None:
    rep = run_gate2_redteam(write_report=True)
    print(
        f"[RED TEAM GATE 2] verdict={rep['verdict']} "
        f"blocked={rep['blocked_count']}/{rep['total_vectors']} sha256={rep.get('_output_sha256')}"
    )
    if rep["verdict"] != "PASS_ZERO_LEAKS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
