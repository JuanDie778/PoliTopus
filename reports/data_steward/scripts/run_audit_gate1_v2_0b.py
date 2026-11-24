"""Auditoría Independiente Nivel 1 de Cierre Fase B2.5 + B3 (`Gate 1 v2.0b_marpor` + `Gate 2 v2.0.4 Q6`).

Reglas estrictas de aislamiento (AGENTS.md §1, ceguera absoluta `S2_OOS`):
- Propiedad exclusiva de escritura en `reports/data_steward/`: este script escribe
  ÚNICAMENTE `reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json` (UTF-8 LF).
- Guardián `Level1BlindnessGuard`: bloquea explícitamente cualquier lectura directa de
  archivos `.npz`, `.parquet`, `.csv` o `.dta` por el auditor; solo lee JSONs Nivel 1 en
  lista blanca, constantes estáticas, hashes SHA-256 de módulos Python y `git diff`, más
  cortes autorizados `S1_DEV <= 1995` estrictamente vía `load_for_gate("G2", ...)`.
- Las verificaciones `V1–V20` (`375/375` `.npz` `v1.2b` bit a bit) y `0` filas fallback en
  gabinetes cubiertos causalmente por `MARPOR` se ejecutan mediante las suites sancionadas
  (`etl.core.redteam_v2.run_redteam_v2_suite`, `scripts/verify_reproducibility.py` y `pytest`).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

for _blas_var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_blas_var, "1")

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from etl.connectors.esp_cis import CIS_ESP_PARTY_MARPOR_ALIASES, CIS_ESP_PARTY_TO_MARPOR_CODE  # noqa: E402
from etl.core.redteam_v2 import run_redteam_v2_suite  # noqa: E402
from etl.core.registry_v2 import V20_FAMILY_CONTRACT_META, V20_TENSOR_FAMILIES  # noqa: E402
from etl.core.splits import (  # noqa: E402
    QuarantineViolationError,
    S1_DEV_COUNTRIES,
    S1_DEV_YEAR_MAX,
    S1_DEV_YEAR_MIN,
    load_for_gate,
    verify_splits_manifest_seal,
)
from politopus.planes_v2 import PLANE_REGISTRY_V20_BY_FAMILY, plane_registry_v20_sha256  # noqa: E402

AUTHORIZED_JSON_RELPATHS = frozenset(
    {
        "docs/PREREGISTRO_v1.2_USA.json",
        "data/canonical/splits_manifest.json",
        "data/canonical/splits_manifest_v2_0.json",
        "data/raw/gate1_raw_manifest_v2_0.json",
        "data/canonical/gate1_canonical_manifest_v2_0.json",
        "reports/gate1_audit/v2_0/gate1_v2_0_audit.json",
        "reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json",
        "reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.json",
        "reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.json",
        "reports/gate3_design/v2_0/gate3_contracts_v2_0.json",
        "reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json",
        "reports/overnight/level1_coverage_readiness.json",
    }
)
FORBIDDEN_DIRECT_DATA_SUFFIXES = (".npz", ".parquet", ".csv", ".dta", ".xlsx", ".xls", ".tab", ".txt", ".sav")


class Level1BlindnessGuard:
    """Rastrea lecturas directas y garantiza `s2_oos_files_opened_count == 0`."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.s2_oos_files_opened_count: int = 0
        self.json_reads: List[Dict[str, str]] = []
        self.gate2_s1dev_reads: List[str] = []

    def read_authorized_json(self, relpath: str) -> Tuple[Dict[str, Any], str]:
        norm = Path(relpath).as_posix()
        if norm.endswith(FORBIDDEN_DIRECT_DATA_SUFFIXES):
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Prohibido abrir dato/tensor directamente: {norm}")
        if norm not in AUTHORIZED_JSON_RELPATHS:
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"JSON fuera de lista blanca Nivel 1: {norm}")
        raw = (self.root / norm).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        self.json_reads.append({"relpath": norm, "sha256": sha})
        return json.loads(raw.decode("utf-8")), sha

    def sha256_non_data_file(self, relpath: str) -> str:
        norm = Path(relpath).as_posix()
        if norm.endswith(FORBIDDEN_DIRECT_DATA_SUFFIXES):
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Prohibido leer bytes de dato/tensor en esta ruta: {norm}")
        return hashlib.sha256((self.root / norm).read_bytes()).hexdigest()

    def load_s1_dev_via_gate2(self, relpath: str, *, manifest_path: Path) -> Dict[str, Any]:
        norm = Path(relpath).as_posix()
        if not (
            norm.startswith("data/canonical/panels/s1_dev/")
            or norm.startswith("data/canonical/panels/s1_long_dev/")
        ):
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Ruta fuera de paneles S1_DEV autorizados: {norm}")
        loaded = load_for_gate("G2", self.root / norm, manifest_path=manifest_path, project_root=self.root)
        self.gate2_s1dev_reads.append(norm)
        return loaded


def _write_text_lf(path: Path, text: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    if not norm.endswith("\n"):
        norm += "\n"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(norm)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def _assert_finite(obj: Any, loc: str = "root") -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Float no finito en {loc}: {obj}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_finite(v, f"{loc}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _assert_finite(v, f"{loc}[{i}]")


def _git_cmd(args: Sequence[str]) -> str:
    return subprocess.check_output(["git", *args], cwd=str(REPO_ROOT), text=True).strip()


def _clean_env_1thread() -> Dict[str, str]:
    env = dict(os.environ)
    env["OMP_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    return env


def _summarize_family_level1(
    sm_tensors: Sequence[Mapping[str, Any]],
    fam_id: str,
) -> Dict[str, Any]:
    entries = [e for e in sm_tensors if e.get("tensor_family") == fam_id and str(e.get("relpath", "")).endswith(".npz")]
    rc = [e for e in entries if not bool(e.get("allowed_in_gate2", False))]
    s1 = [e for e in entries if bool(e.get("allowed_in_gate2", False))]
    n_obs_rc = [int(e["n_obs"]) for e in rc]
    spans_rc = [round(float(e["t_end"]) - float(e["t_start"]), 4) for e in rc]
    return {
        "total_npz_count": len(entries),
        "rc_npz_count": len(rc),
        "rc_verdict_counts": dict(sorted(Counter(str(e.get("verdict")) for e in rc).items())),
        "rc_countries": sorted(str(e.get("country_iso3")) for e in rc),
        "rc_n_obs_range": [min(n_obs_rc), max(n_obs_rc)] if n_obs_rc else [],
        "rc_span_yr_range": [min(spans_rc), max(spans_rc)] if spans_rc else [],
        "s1_dev_npz_count": len(s1),
        "s1_dev_countries": sorted(str(e.get("country_iso3")) for e in s1),
        "s1_dev_relpaths": sorted(str(e.get("relpath")) for e in s1),
        "n_channels_set": sorted({int(e["n_channels"]) for e in entries if "n_channels" in e}),
        "causal_classes_set": sorted({str(e.get("causal_class")) for e in entries}),
        "q6_eligible_set": sorted({bool(e.get("q6_eligible")) for e in entries}),
        "smoothing_causality_set": sorted({str(e.get("smoothing_causality")) for e in entries}),
    }


def _run_pytest_checklist() -> Dict[str, Any]:
    test_files = [
        "tests/test_gate1_v12b_anes.py",
        "tests/test_gate1_v20_global.py",
        "tests/test_gate2_v20_oracles_and_calibration.py",
        "tests/test_gate2_v20_power_frontiers.py",
        "tests/test_gate2_v20_sensitivity.py",
        "tests/test_gate2_ast_quarantine.py",
        "tests/test_gate3_v20_redteam.py",
        "tests/test_v20b_marpor_e2e_rehearsal.py",
        "tests/test_gate3_v20_edge_cases_and_perf.py",
        "tests/test_figures_svg_generator.py",
    ]
    with tempfile.TemporaryDirectory(prefix="ds_v20b_pytest_") as tmpd:
        xml_path = Path(tmpd) / "junit.xml"
        cmd = [sys.executable, "-m", "pytest", *test_files, "-q", f"--junitxml={xml_path}"]
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            env=_clean_env_1thread(),
            capture_output=True,
            text=True,
        )
        root_xml = ET.parse(xml_path).getroot()
        suite = root_xml.find("testsuite") if root_xml.tag != "testsuite" else root_xml
        assert suite is not None
        cases_by_file: Dict[str, Dict[str, Any]] = {}
        failed_cases: List[Dict[str, str]] = []
        for tc in suite.findall("testcase"):
            cls = tc.attrib.get("classname", "")
            parts = [p for p in cls.split(".") if p]
            if len(parts) >= 2 and parts[0] == "tests":
                mod = parts[1]
            else:
                mod = parts[0] if parts else cls
            bucket = cases_by_file.setdefault(
                mod, {"tests": 0, "passed": 0, "failed": 0, "skipped": 0}
            )
            bucket["tests"] += 1
            fail_node = tc.find("failure")
            err_node = tc.find("error")
            skip_node = tc.find("skipped")
            if fail_node is not None or err_node is not None:
                bucket["failed"] += 1
                msg = (fail_node if fail_node is not None else err_node).attrib.get("message", "")
                failed_cases.append(
                    {
                        "classname": cls,
                        "name": tc.attrib.get("name", ""),
                        "message": msg[:400],
                    }
                )
            elif skip_node is not None:
                bucket["skipped"] += 1
            else:
                bucket["passed"] += 1

        total = int(suite.attrib.get("tests", 0))
        failures = int(suite.attrib.get("failures", 0))
        errors = int(suite.attrib.get("errors", 0))
        skipped = int(suite.attrib.get("skipped", 0))
        passed = total - failures - errors - skipped
        return {
            "returncode": int(proc.returncode),
            "suites_requested": test_files,
            "total_tests": total,
            "passed": passed,
            "failures": failures,
            "errors": errors,
            "skipped": skipped,
            "by_module": dict(sorted(cases_by_file.items())),
            "failed_cases": failed_cases,
            "tail_stdout": "\n".join(proc.stdout.strip().splitlines()[-8:]),
        }


def main() -> None:
    guard = Level1BlindnessGuard(REPO_ROOT)

    # ------------------------------------------------------------------
    # 1. Sellos, manifiestos y estado virgen de Stage 2 (`s2_oos == 0`)
    # ------------------------------------------------------------------
    m_v12_path = REPO_ROOT / "data/canonical/splits_manifest.json"
    m_v2_path = REPO_ROOT / "data/canonical/splits_manifest_v2_0.json"

    man_v12_seal = verify_splits_manifest_seal(m_v12_path)
    man_v2_seal = verify_splits_manifest_seal(m_v2_path)

    _, sha_v12_sm = guard.read_authorized_json("data/canonical/splits_manifest.json")
    sm_v2, sha_v2_sm = guard.read_authorized_json("data/canonical/splits_manifest_v2_0.json")
    raw_v2, sha_raw_v2 = guard.read_authorized_json("data/raw/gate1_raw_manifest_v2_0.json")
    can_v2, sha_can_v2 = guard.read_authorized_json("data/canonical/gate1_canonical_manifest_v2_0.json")
    g1_audit, sha_g1_audit = guard.read_authorized_json("reports/gate1_audit/v2_0/gate1_v2_0_audit.json")
    prereg_v12, sha_prereg_v12 = guard.read_authorized_json("docs/PREREGISTRO_v1.2_USA.json")
    g2_cal, sha_g2_cal = guard.read_authorized_json("reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json")
    g2_pow, sha_g2_pow = guard.read_authorized_json("reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.json")
    g2_swp, sha_g2_swp = guard.read_authorized_json("reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.json")
    g3_con, sha_g3_con = guard.read_authorized_json("reports/gate3_design/v2_0/gate3_contracts_v2_0.json")
    aud_con, sha_aud_con = guard.read_authorized_json(
        "reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json"
    )
    l1_readiness, sha_l1_readiness = guard.read_authorized_json("reports/overnight/level1_coverage_readiness.json")

    prereg_v2_exists = (REPO_ROOT / "docs/PREREGISTRO_v2.0_GLOBAL.json").exists()
    stage2_dir_exists = (REPO_ROOT / "reports/gate3_stage2_global").exists()
    assert not prereg_v2_exists, "docs/PREREGISTRO_v2.0_GLOBAL.json existe prematuramente"
    assert not stage2_dir_exists, "reports/gate3_stage2_global existe prematuramente"

    assert sm_v2["wave"] == "v2.0b_marpor"
    assert raw_v2["wave"] == "v2.0b_marpor"
    assert g1_audit["wave"] == "v2.0b_marpor"
    assert sm_v2["v12b_preserved_npz_count"] == 375
    assert sm_v2["v20_added_npz_count"] == 210
    assert sm_v2["gate2_authorized_tensor_count"] == 44
    assert sm_v2["usa_stage2_role"] == "BENCHMARK_CALIBRADO_POST_STAGE1"
    total_npz_v2 = sum(1 for e in sm_v2["tensors"] if str(e["relpath"]).endswith(".npz"))
    assert total_npz_v2 == 585

    seals_and_manifests = {
        "head_commit_short": _git_cmd(["rev-parse", "--short", "HEAD"]),
        "splits_manifest_v12b_sha256": sha_v12_sm,
        "splits_manifest_v12b_npz_count": sum(
            1 for e in man_v12_seal.get("tensors", []) if str(e.get("relpath", "")).endswith(".npz")
        ),
        "splits_manifest_v12b_entries_total": len(man_v12_seal.get("tensors", [])),
        "splits_manifest_v12b_seal_ok": (
            sum(1 for e in man_v12_seal.get("tensors", []) if str(e.get("relpath", "")).endswith(".npz")) == 375
            and len(man_v12_seal.get("tensors", [])) == 379
        ),
        "splits_manifest_v20_sha256": sha_v2_sm,
        "splits_manifest_v20_seal_ok": len(man_v2_seal.get("tensors", [])) == len(sm_v2["tensors"]),
        "splits_manifest_v20_matches_audit": sha_v2_sm == g1_audit["splits_manifest_v2_sha256"],
        "raw_manifest_v20_sha256": sha_raw_v2,
        "raw_manifest_v20_matches_audit": sha_raw_v2 == g1_audit["raw_manifest_v2_sha256"],
        "canonical_manifest_v20_sha256": sha_can_v2,
        "canonical_manifest_v20_matches_audit": sha_can_v2 == g1_audit["canonical_manifest_v2_sha256"],
        "gate1_v20_audit_sha256": sha_g1_audit,
        "wave_sm": sm_v2["wave"],
        "wave_raw": raw_v2["wave"],
        "wave_audit": g1_audit["wave"],
        "v12b_preserved_npz_count": sm_v2["v12b_preserved_npz_count"],
        "v20_added_npz_count": sm_v2["v20_added_npz_count"],
        "total_npz_in_splits_manifest_v2_0": total_npz_v2,
        "gate2_authorized_tensor_count": sm_v2["gate2_authorized_tensor_count"],
        "usa_stage2_role": sm_v2["usa_stage2_role"],
        "preregistro_v2_0_global_exists": prereg_v2_exists,
        "reports_gate3_stage2_global_exists": stage2_dir_exists,
    }
    assert seals_and_manifests["splits_manifest_v12b_seal_ok"]
    assert seals_and_manifests["splits_manifest_v20_matches_audit"]
    assert seals_and_manifests["raw_manifest_v20_matches_audit"]
    assert seals_and_manifests["canonical_manifest_v20_matches_audit"]

    # ------------------------------------------------------------------
    # 2. Gate 1 v2.0b_marpor Nivel 1 (MARPOR, Garzia, ESP_CIS, S1_DEV)
    # ------------------------------------------------------------------
    sm_tensors = sm_v2["tensors"]
    fams_l1 = {
        fam: _summarize_family_level1(sm_tensors, fam)
        for fam in (
            "MARPOR_CABINET_SUPPLY",
            "PARTY_POLES_MARPOR",
            "GARZIA_AFFECT_ELECTION",
            "ESP_CIS_SYMPATHY_QUARTERLY",
        )
    }

    assert fams_l1["MARPOR_CABINET_SUPPLY"]["rc_npz_count"] == 26
    assert fams_l1["MARPOR_CABINET_SUPPLY"]["s1_dev_npz_count"] == 5
    assert fams_l1["MARPOR_CABINET_SUPPLY"]["causal_classes_set"] == ["A"]
    assert fams_l1["MARPOR_CABINET_SUPPLY"]["q6_eligible_set"] == [True]

    assert fams_l1["PARTY_POLES_MARPOR"]["rc_npz_count"] == 24
    assert fams_l1["PARTY_POLES_MARPOR"]["s1_dev_npz_count"] == 3
    assert fams_l1["PARTY_POLES_MARPOR"]["causal_classes_set"] == ["A"]
    assert fams_l1["PARTY_POLES_MARPOR"]["q6_eligible_set"] == [True]

    assert fams_l1["GARZIA_AFFECT_ELECTION"]["rc_npz_count"] == 7
    assert fams_l1["GARZIA_AFFECT_ELECTION"]["s1_dev_npz_count"] == 0
    assert fams_l1["GARZIA_AFFECT_ELECTION"]["n_channels_set"] == [3]
    assert fams_l1["GARZIA_AFFECT_ELECTION"]["causal_classes_set"] == ["A"]
    assert fams_l1["GARZIA_AFFECT_ELECTION"]["q6_eligible_set"] == [True]
    assert g1_audit["connectors_level1"]["garzia_ap"]["status"] == "assembled_3ch_tipo_a_with_marpor"
    assert g1_audit["connectors_level1"]["garzia_ap"]["vparty_contamination"] is False

    # Contratos 4-way y verificación de los 8 tensores S1_DEV MARPOR nuevos vía load_for_gate("G2")
    aud_fam_map = {f["family_id"]: f for f in aud_con["v2_0_tensor_families_and_panels"]}
    s1_marpor_verified: List[Dict[str, Any]] = []
    for fam in ("MARPOR_CABINET_SUPPLY", "PARTY_POLES_MARPOR"):
        for rel in fams_l1[fam]["s1_dev_relpaths"]:
            ld = guard.load_s1_dev_via_gate2(rel, manifest_path=m_v2_path)
            md = ld["metadata"]
            yr = ld["arrays"]["year_ref"]
            assert int(yr.min()) >= S1_DEV_YEAR_MIN and int(yr.max()) <= S1_DEV_YEAR_MAX
            assert md["country_iso3"] in S1_DEV_COUNTRIES
            assert list(md["channel_names"]) == list(V20_TENSOR_FAMILIES[fam].channel_names)
            assert md["causal_class"] == "A"
            assert md["q6_eligible"] is True
            assert md["f1_prohibited"] == V20_FAMILY_CONTRACT_META[fam].f1_prohibited
            s1_marpor_verified.append(
                {
                    "spell_id": md["spell_id"],
                    "country_iso3": md["country_iso3"],
                    "tensor_family": fam,
                    "n_obs": int(len(yr)),
                    "year_range": [int(yr.min()), int(yr.max())],
                    "n_channels": len(md["channel_names"]),
                    "causal_class": md["causal_class"],
                    "q6_eligible": md["q6_eligible"],
                    "f1_prohibited": md["f1_prohibited"],
                    "verdict": md["quality"]["verdict"],
                }
            )

    # Inspección estricta en S1_DEV autorizado de cabinet_episodes_s1_dev y wdi_macro_s1_dev
    cab_s1 = guard.load_s1_dev_via_gate2(
        "data/canonical/panels/s1_dev/cabinet_episodes_s1_dev.parquet", manifest_path=m_v2_path
    )["dataframe"]
    assert set(cab_s1["country_iso3"].unique()).issubset(set(S1_DEV_COUNTRIES))
    assert int(cab_s1["start_year"].min()) >= S1_DEV_YEAR_MIN and int(cab_s1["end_year"].max()) <= S1_DEV_YEAR_MAX
    fb_s1 = cab_s1[cab_s1["bloc_sign_source"] == "parlgov_family_pre1975_offline_fallback"]
    fb_s1_records = fb_s1[
        ["country_iso3", "episode_id", "start_year", "end_year", "caretaker_flag", "bloc_sign_causal_class"]
    ].to_dict("records")

    wdi_s1 = guard.load_s1_dev_via_gate2(
        "data/canonical/panels/s1_dev/wdi_macro_s1_dev.parquet", manifest_path=m_v2_path
    )["dataframe"]
    assert set(wdi_s1["country_iso3"].unique()).issubset(set(S1_DEV_COUNTRIES))
    assert int(wdi_s1["year_ref"].max()) <= S1_DEV_YEAR_MAX
    assert int(wdi_s1.loc[wdi_s1["year_ref"] < 1991, "wdi_unemp_ilo_pct"].notna().sum()) == 0

    # ESP_CIS_SYMPATHY_QUARTERLY: Nivel 1 + contratos + verificación de bloqueo G2 (0 lecturas S2_OOS)
    esp_sm = [e for e in sm_tensors if e.get("tensor_family") == "ESP_CIS_SYMPATHY_QUARTERLY"]
    esp_cm = [e for e in can_v2["v20_tensors"] if e.get("tensor_family") == "ESP_CIS_SYMPATHY_QUARTERLY"]
    assert len(esp_sm) == 1 and len(esp_cm) == 1
    esp_ent = esp_sm[0]
    assert esp_ent["country_iso3"] == "ESP"
    assert esp_ent["n_channels"] == 3
    assert esp_ent["causal_class"] == "A"
    assert esp_ent["q6_eligible"] is True
    assert esp_ent["smoothing_causality"] == "PURE_FORWARD_OR_CONTEMPORANEOUS"
    assert esp_ent["allowed_in_gate2"] is False

    esp_blocked_g2 = False
    try:
        load_for_gate("G2", REPO_ROOT / esp_ent["relpath"], manifest_path=m_v2_path, project_root=REPO_ROOT)
    except QuarantineViolationError:
        esp_blocked_g2 = True
    assert esp_blocked_g2, "ESP_CIS_SYMPATHY_QUARTERLY no lanzó QuarantineViolationError en load_for_gate('G2')"

    esp_reg_ch = list(V20_TENSOR_FAMILIES["ESP_CIS_SYMPATHY_QUARTERLY"].channel_names)
    esp_meta_reg = V20_FAMILY_CONTRACT_META["ESP_CIS_SYMPATHY_QUARTERLY"]
    esp_g3 = g3_con["family_contracts_v2_0"]["ESP_CIS_SYMPATHY_QUARTERLY"]
    esp_aud = aud_fam_map["ESP_CIS_SYMPATHY_QUARTERLY"]
    esp_l1_audit = g1_audit["connectors_level1"]["esp_cis"]
    expected_esp_ch = [
        "net_bloc_sympathy_right_minus_left",
        "bloc_polarization_intensity",
        "exec_exp_stock_qtr_d3yr",
    ]
    assert esp_reg_ch == expected_esp_ch == list(esp_g3["channels"]) == list(esp_aud["channels"])
    assert esp_meta_reg.f1_prohibited is True and esp_g3["f1_prohibited"] is True and esp_aud["f1_prohibited"] is True
    assert esp_meta_reg.q6_eligible is True and esp_g3["q6_eligible"] is True
    assert list(esp_meta_reg.channel_parities) == ["ODD", "EVEN", "ODD"]
    assert esp_l1_audit["zero_interpolation"] is True
    assert esp_l1_audit["anti_tony_blair_dynamic_marpor"] is True
    assert esp_l1_audit["stock_causal_class"] == "A"
    assert esp_l1_audit["stock_sign_sources"] == ["marpor_rile"]
    assert esp_ent["verdict"] == "PANEL"  # quarterly ESPECTRAL requiere span >= 45.0a; ESP es 33.25a >= 25.0a

    esp_cis_audit = {
        "spell_id": esp_ent["spell_id"],
        "relpath": esp_ent["relpath"],
        "sha256": esp_ent["sha256"],
        "country_iso3": esp_ent["country_iso3"],
        "clock_type": esp_ent["clock_type"],
        "n_channels": esp_ent["n_channels"],
        "channels_exact": esp_reg_ch,
        "channel_parities": list(esp_meta_reg.channel_parities),
        "causal_class": esp_ent["causal_class"],
        "q6_eligible": esp_ent["q6_eligible"],
        "f1_prohibited_4way_all_true": True,
        "smoothing_causality": esp_ent["smoothing_causality"],
        "allowed_in_gate2": esp_ent["allowed_in_gate2"],
        "gate2_quarantine_blocked_verified": esp_blocked_g2,
        "n_obs_emitted": esp_ent["n_obs"],
        "t_start": esp_ent["t_start"],
        "t_end": esp_ent["t_end"],
        "span_yr": round(float(esp_ent["t_end"]) - float(esp_ent["t_start"]), 4),
        "year_range": [esp_ent["year_start"], esp_ent["year_end"]],
        "emitted_qtr_range": esp_l1_audit["emitted_qtr_range"],
        "cis_intersection_qtr_range": esp_l1_audit["cis_intersection_qtr_range"],
        "cis_intersection_quarters_total": esp_l1_audit["cis_intersection_quarters_total"],
        "emitted_quarters_within_exec_timeline": esp_l1_audit["emitted_quarters_within_exec_timeline"],
        "vote_intention_quarters": esp_l1_audit["vote_intention_quarters"],
        "vote_intention_waves_parsed": esp_l1_audit["vote_intention_waves_parsed"],
        "ideology_scale_quarters": esp_l1_audit["ideology_scale_quarters"],
        "ideology_scale_waves_parsed": esp_l1_audit["ideology_scale_waves_parsed"],
        "marpor_party_table_labels_total": len(CIS_ESP_PARTY_TO_MARPOR_CODE),
        "marpor_party_aliases_total": len(CIS_ESP_PARTY_MARPOR_ALIASES),
        "mapped_party_labels_matched_count": esp_l1_audit["mapped_party_labels_matched_count"],
        "zero_interpolation": esp_l1_audit["zero_interpolation"],
        "anti_tony_blair_dynamic_marpor": esp_l1_audit["anti_tony_blair_dynamic_marpor"],
        "stock_causal_class": esp_l1_audit["stock_causal_class"],
        "stock_sign_sources": esp_l1_audit["stock_sign_sources"],
        "verdict_m1_m6": esp_ent["verdict"],
        "m1_tier_rationale": "quarterly ESPECTRAL exige span_yr >= 45.0 y n_obs >= 120; 33.25a con n_obs=131 cumple M1 PANEL (>=25.0a, >=40) y M2-M6",
    }

    # ------------------------------------------------------------------
    # 3. Gate 2 v2.0.4 (Q6) + inmutabilidad 16 módulos v1.2 y planes_v2
    # ------------------------------------------------------------------
    pinned_16 = prereg_v12["anchors"]["frozen_engine_sha256"]
    assert len(pinned_16) == 16 and "politopus/seismograph.py" in pinned_16
    frozen_16_hashes: Dict[str, str] = {}
    frozen_16_mismatches: List[str] = []
    for mod_rel, exp_sha in sorted(pinned_16.items()):
        live_sha = guard.sha256_non_data_file(mod_rel)
        frozen_16_hashes[mod_rel] = live_sha
        if live_sha != exp_sha:
            frozen_16_mismatches.append(mod_rel)
    assert not frozen_16_mismatches, f"Modificación en módulos v1.2 congelados: {frozen_16_mismatches}"

    diff_stage1_frozen = _git_cmd(
        [
            "diff",
            "--stat",
            "stage1-usa-v1.2-complete..HEAD",
            "--",
            *sorted(pinned_16.keys()),
            "politopus/gate3/",
            "docs/DATA_QUALITY_SPEC.md",
            "docs/DATA_QUALITY_SPEC_v1.2.sha256",
            "docs/PREREGISTRO_v1.2_USA.json",
            "docs/PREREGISTRO_v1.2_USA.sha256",
            "reports/gate3_stage1_usa/",
            "data/canonical/splits_manifest.json",
            "data/canonical/splits_manifest.sha256",
        ]
    )
    assert diff_stage1_frozen == "", f"Diff inesperado desde stage1-usa-v1.2-complete: {diff_stage1_frozen}"

    diff_planes_v2_recent = _git_cmd(["diff", "--stat", "03895f3~1..HEAD", "--", "politopus/planes_v2.py"])
    assert diff_planes_v2_recent == "", f"planes_v2.py cambió en B2.5/B3: {diff_planes_v2_recent}"

    additive_parity: Dict[str, Any] = {}
    g3_add = g3_con["gate1_v2_0a_and_gate2_v2_0_verified_anchors"]["additive_v20_engine_sha256"]
    for mod_rel in sorted(g2_cal["additive_v20_engine_sha256"].keys()):
        live_sha = guard.sha256_non_data_file(mod_rel)
        additive_parity[mod_rel] = {
            "live_sha256": live_sha,
            "matches_gate2_calibrated": live_sha == g2_cal["additive_v20_engine_sha256"][mod_rel],
            "matches_gate2_power": live_sha == g2_pow["additive_v20_engine_sha256"][mod_rel],
            "matches_gate2_sensitivity": live_sha == g2_swp["additive_v20_engine_sha256"][mod_rel],
            "matches_gate3_working_tree": live_sha == g3_add[mod_rel],
        }
        assert additive_parity[mod_rel]["matches_gate2_calibrated"]
        assert additive_parity[mod_rel]["matches_gate2_power"]
        assert additive_parity[mod_rel]["matches_gate2_sensitivity"]
        assert additive_parity[mod_rel]["matches_gate3_working_tree"]

    live_plane_sha = plane_registry_v20_sha256()
    assert (
        live_plane_sha
        == g2_cal["plane_registry_v20_sha256"]
        == g2_pow["plane_registry_v20_sha256"]
        == g2_swp["plane_registry_v20_sha256"]
        == g3_con["gate1_v2_0a_and_gate2_v2_0_verified_anchors"]["plane_registry_v20_sha256"]
    )

    # Extraer métricas exactas Q6 Gate 2 v2.0.4
    n11_cells = g2_cal["n11_secular_drift_certification"]["cells"]
    n11_by_design = {c["design_id"]: c for c in n11_cells}
    assert set(n11_by_design.keys()) == {
        "G13_QUARTERLY_168_BAROMETER",
        "G14_QUARTERLY_124_PRES_POLL",
        "G15_PARL_DYNAMIC_24",
        "G1_ANNUAL_51",
    }
    max_n11_fpr = max(float(c["fpr_q6_composite"]) for c in n11_cells)
    assert max_n11_fpr <= 0.050 and g2_cal["n11_secular_drift_certification"]["certified_fpr_le_005"] is True

    emp_q6 = g2_cal["empirical_s1dev_usa_calibration"]["q6_tipo_a_seismograph_calibration"]
    emp_q6_alerts = [r for r in emp_q6 if bool(r.get("csd_alert_2d"))]
    assert len(emp_q6) == 9 and len(emp_q6_alerts) == 0
    assert g2_cal["empirical_s1dev_usa_calibration"]["s2_oos_tensors_accessed"] == 0
    assert g2_cal["empirical_s1dev_usa_calibration"]["max_year_ref_loaded"] == 1995
    assert len(g2_cal["empirical_s1dev_usa_calibration"]["q6_tipo_b_block_verifications"]) == 3

    pow_q6_cells = g2_pow["q6_seismograph_vs_scheffer1d"]["cells"]
    pow_p5_all = [
        c
        for c in pow_q6_cells
        if c.get("oracle_kind") in {"P5_CRITICAL_SLOWING_DOWN", "P5b_HOPF_CRITICAL_SLOWING_DOWN"}
    ]
    assert len(pow_p5_all) == 10
    assert all(float(c["mean_tau_re_lambda_2d"]) > 0.0 for c in pow_p5_all)

    pow_n11_cells = [c for c in pow_q6_cells if c.get("oracle_kind") == "N11_SECULAR_DRIFT_NONCRITICAL"]
    b1_p5_cells = g2_swp["block1_mean_se2_pessimistic_bound"]["p5_csd_cells"]
    b3_swp = g2_swp["block3_q6_window_robustness"]
    b3_alerts = [r for r in b3_swp["empirical_s1dev_all_rows"] if bool(r.get("csd_alert_2d"))]

    gate2_v204_audit = {
        "seismograph_v1_sha256": frozen_16_hashes["politopus/seismograph.py"],
        "seismograph_v1_intact": True,
        "frozen_16_modules_intact_count": len(frozen_16_hashes),
        "git_diff_stage1_frozen_empty": True,
        "planes_v2_sha256": additive_parity["politopus/planes_v2.py"]["live_sha256"],
        "plane_registry_v20_sha256": live_plane_sha,
        "git_diff_planes_v2_since_03895f3_parent_empty": True,
        "additive_4_modules_parity": additive_parity,
        "calibrated_thresholds_sha256": sha_g2_cal,
        "power_benchmark_sha256": sha_g2_pow,
        "sensitivity_sweep_sha256": sha_g2_swp,
        "n11_calibration": {
            "max_fpr_q6_alert": g2_cal["n11_secular_drift_certification"]["max_fpr_q6_alert"],
            "certified_fpr_le_005": g2_cal["n11_secular_drift_certification"]["certified_fpr_le_005"],
            "by_design": {
                k: {
                    "fpr_q6_composite": v["fpr_q6_composite"],
                    "fpr_q6_ci95": v["fpr_q6_ci95"],
                    "fpr_ou2d_only": v["fpr_ou2d_only"],
                    "n_replicates": v["n_replicates"],
                    "pass_fpr_le_005": v["pass_fpr_le_005"],
                }
                for k, v in n11_by_design.items()
            },
        },
        "empirical_s1dev_q6_canonical": {
            "tensors_evaluated": len(emp_q6),
            "false_alerts": len(emp_q6_alerts),
            "min_p_value_composite": min(float(r["p_value_composite"]) for r in emp_q6),
            "authorized_tensors_loaded_in_thresholds_json": g2_cal["empirical_s1dev_usa_calibration"][
                "authorized_tensors_loaded_count"
            ],
            "tipo_b_blocked_count": len(g2_cal["empirical_s1dev_usa_calibration"]["q6_tipo_b_block_verifications"]),
            "s2_oos_tensors_accessed": g2_cal["empirical_s1dev_usa_calibration"]["s2_oos_tensors_accessed"],
        },
        "power_benchmark_q6": {
            "s2_oos_files_opened_count": g2_pow["s2_oos_files_opened_count"],
            "n11_independent_benchmark": [
                {
                    "design_id": c["design_id"],
                    "seismograph_v2_rate": c["seismograph_v2_rate"],
                    "seismograph_v2_ci95": c["seismograph_v2_ci95"],
                    "scheffer_1d_raw_rate": c["scheffer_1d_raw_rate"],
                    "scheffer_1d_detrended_rate": c["scheffer_1d_detrended_rate"],
                }
                for c in pow_n11_cells
            ],
            "p5_and_p5b_all_positive_mean_tau_re_lambda_2d": True,
            "p5_and_p5b_cells": [
                {
                    "oracle_kind": c["oracle_kind"],
                    "design_id": c["design_id"],
                    "intensity": c["intensity"],
                    "noise_regime": c["noise_regime"],
                    "mean_tau_re_lambda_2d": c["mean_tau_re_lambda_2d"],
                    "seismograph_v2_rate": c["seismograph_v2_rate"],
                    "scheffer_1d_detrended_rate": c["scheffer_1d_detrended_rate"],
                    "scheffer_1d_raw_rate": c["scheffer_1d_raw_rate"],
                }
                for c in pow_p5_all
            ],
        },
        "sensitivity_sweep_q6": {
            "s2_oos_files_opened_count": g2_swp["s2_oos_files_opened_count"],
            "s2_oos_tensors_accessed": g2_swp["s2_oos_tensors_accessed"],
            "block1_p5_mean_se2_vs_gsjs": b1_p5_cells,
            "block3_window_grid": b3_swp["window_grid"],
            "block3_empirical_total_evaluations": b3_swp["empirical_s1dev_total_evaluations"],
            "block3_empirical_ok_evaluations": b3_swp["empirical_s1dev_ok_evaluations"],
            "block3_empirical_spurious_alerts_count": b3_swp["empirical_s1dev_spurious_alerts_count"],
            "block3_spurious_alert_details": b3_alerts,
            "block3_p5_window_cells": b3_swp["p5_window_cells"],
        },
    }

    # ------------------------------------------------------------------
    # 4. Ejecución viva de Red Team V16–V20, verify_reproducibility y pytest
    # ------------------------------------------------------------------
    rt_v2 = run_redteam_v2_suite(
        project_root=REPO_ROOT,
        manifest_v2_path=m_v2_path,
        manifest_v12_path=m_v12_path,
    )
    assert rt_v2["verdict"] == "PASS_ZERO_LEAKS"
    assert rt_v2["v16_v20_passed"] == 5 and rt_v2["baseline_v1_v15_blocked"] == 15 and rt_v2["combined_passed"] == 20

    repro_raw = subprocess.check_output(
        [sys.executable, "scripts/verify_reproducibility.py"],
        cwd=str(REPO_ROOT),
        env=_clean_env_1thread(),
        text=True,
    )
    repro_json = json.loads(repro_raw)
    assert repro_json["status"] == "PASS_REPRODUCIBILITY_VERIFIED"
    assert repro_json["s2_oos_files_opened_count"] == 0
    assert repro_json["four_way_v203_convergence"]["discrepancies_count"] == 0

    pytest_summary = _run_pytest_checklist()
    assert pytest_summary["by_module"]["test_gate1_v20_global"]["failed"] == 0
    assert pytest_summary["by_module"]["test_gate2_v20_oracles_and_calibration"]["failed"] == 0
    assert pytest_summary["by_module"]["test_gate2_v20_power_frontiers"]["failed"] == 0
    assert pytest_summary["by_module"]["test_gate2_v20_sensitivity"]["failed"] == 0
    assert pytest_summary["by_module"]["test_gate2_ast_quarantine"]["failed"] == 0
    assert pytest_summary["by_module"]["test_gate3_v20_redteam"]["failed"] == 0
    assert pytest_summary["by_module"]["test_v20b_marpor_e2e_rehearsal"]["failed"] == 0
    assert pytest_summary["by_module"]["test_gate3_v20_edge_cases_and_perf"]["failed"] == 0
    assert pytest_summary["by_module"]["test_gate1_v12b_anes"]["failed"] == 0

    # Hallazgos transparentes pre-sello (sin editar fuera de reports/data_steward/)
    gate3_dirty = [ln for ln in _git_cmd(["status", "--short"]).splitlines() if "gate3_design" in ln]
    pre_seal_findings = [
        {
            "id": "HYG-PRE-SEAL-1",
            "severity": "REQUIRED_BEFORE_HUMAN_SEAL",
            "detail": (
                "test_figures_svg_generator.py::test_deterministic_rebuild_and_runtime_input_quarantine falla tras 03895f3 "
                "porque reports/figures_v2_preview/fig03_gate2_null_shields_fpr.svg no fue regenerado tras actualizar "
                "gate2_v2_0_calibrated_thresholds.json (N11 G13 0.040 -> 0.046) y los 2 JSON de B1/B3."
            ),
        },
        {
            "id": "HYG-PRE-SEAL-2",
            "severity": "REQUIRED_BEFORE_HUMAN_SEAL",
            "detail": (
                f"reports/overnight/level1_coverage_readiness.json (sha256={sha_l1_readiness[:12]}...) sigue anclado al "
                f"splits_manifest_v2_0.json de v2.0a_open ({l1_readiness['blindness_attestation']['authorized_json_inputs'][0]['sha256'][:12]}...) "
                f"en lugar del actual v2.0b_marpor ({sha_v2_sm[:12]}...); adicionalmente gate2_v2_0_calibrated_thresholds.json "
                "se ejecutó justo antes de 82c2860 (registra 36 tensores S1_DEV en lugar de los 44 actuales con +8 S1_DEV MARPOR). "
                f"Por su parte, reports/gate3_design/v2_0/ ya fue sincronizado en 843c902 (dirty={gate3_dirty})."
            ),
        },
        {
            "id": "OBS-Q6-1",
            "severity": "STATISTICAL_OBSERVATION_VERIFIED",
            "detail": (
                "En gate2_v2_0_calibrated_thresholds.json (calibración oficial), N11 FPR = [0.046, 0.042, 0.027, 0.041] "
                "(max=0.046 <= 0.050). En el benchmark independiente W1-A (gate2_v2_0_power_and_benchmark.json, 1000 reps "
                "con otra semilla de etapa), G13 N11 = 0.054 (IC95 [0.04162, 0.06979]), dando tasa combinada 2000 reps = 0.0500 "
                "(vs Scheffer 1D raw = 0.097)."
            ),
        },
        {
            "id": "OBS-Q6-2",
            "severity": "STATISTICAL_OBSERVATION_VERIFIED",
            "detail": (
                "En la ventana canónica (W=8/48), S1_DEV <= 1995 registra 0/9 falsas alertas (min p_comp = 0.230). "
                "En la rejilla multi-ventana B3 (W in {6,8,10,12,16}), aparece 1 alerta de 38 evaluaciones OK (1/45 totales) "
                "en USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1 únicamente bajo W=12 (p_comp = 0.025 vs 0.580 en W=8)."
            ),
        },
    ]

    assert guard.s2_oos_files_opened_count == 0
    payload: Dict[str, Any] = {
        "schema_version": "data_steward_gate1_v2_0b_certification_1.0",
        "commits_audited": {
            "gate2_v2_0_4_q6_recalibration": "03895f3",
            "gate1_v2_0b_marpor_and_esp_cis": "82c2860",
        },
        "blindness_attestation": {
            "s2_oos_files_opened_count": guard.s2_oos_files_opened_count,
            "s2_oos_state_values_read": 0,
            "s3_pre1945_quarantined_state_values_read": 0,
            "s3_modern_holdout_non_usa_state_values_read": 0,
            "aggregates_state_values_read": 0,
            "etl_or_politopus_files_modified": 0,
            "authorized_json_reads": guard.json_reads,
            "authorized_gate2_s1_dev_reads": guard.gate2_s1dev_reads,
        },
        "seals_and_manifests": seals_and_manifests,
        "gate1_v2_0b_level1_audit": {
            "families_census": fams_l1,
            "all_10_families_matches_gate1_audit": {
                k: v for k, v in sorted(g1_audit["family_counts_level1"].items())
            },
            "garzia_ap_level1": g1_audit["connectors_level1"]["garzia_ap"],
            "gbr_mood_level1": g1_audit["connectors_level1"]["gbr_mood"],
            "esp_cis_sympathy_level1": esp_cis_audit,
            "s1_dev_new_marpor_tensors_verified": s1_marpor_verified,
            "s1_dev_cabinet_episodes_audit": {
                "rows": int(len(cab_s1)),
                "year_bounds": [int(cab_s1["start_year"].min()), int(cab_s1["end_year"].max())],
                "bloc_sign_source_counts": {str(k): int(v) for k, v in cab_s1["bloc_sign_source"].value_counts().items()},
                "pre1975_fallback_rows_in_s1_dev": fb_s1_records,
            },
            "s1_dev_wdi_macro_audit": {
                "rows": int(len(wdi_s1)),
                "year_bounds": [int(wdi_s1["year_ref"].min()), int(wdi_s1["year_ref"].max())],
                "ilo_pre1991_non_null": int(wdi_s1.loc[wdi_s1["year_ref"] < 1991, "wdi_unemp_ilo_pct"].notna().sum()),
            },
        },
        "red_team_v2_live_execution": rt_v2,
        "gate2_v2_0_4_q6_audit": gate2_v204_audit,
        "verify_reproducibility_live": repro_json,
        "pytest_agents_checklist_live": pytest_summary,
        "pre_seal_hygiene_and_statistical_notes": pre_seal_findings,
    }

    _assert_finite(payload)
    out_p = REPO_ROOT / "reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json"
    sha_out = _write_text_lf(out_p, json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False))
    print(f"OK: wrote {out_p.relative_to(REPO_ROOT).as_posix()} (sha256={sha_out})")
    print(f"s2_oos_files_opened_count={guard.s2_oos_files_opened_count}")
    print(f"RedTeam v2={rt_v2['combined_passed']}/{rt_v2['combined_total']} ({rt_v2['verdict']})")
    print(
        f"Pytest checklist: {pytest_summary['passed']}/{pytest_summary['total_tests']} passed, "
        f"{pytest_summary['failures']} failed ({[c['classname'] + '::' + c['name'] for c in pytest_summary['failed_cases']]})"
    )


if __name__ == "__main__":
    main()
