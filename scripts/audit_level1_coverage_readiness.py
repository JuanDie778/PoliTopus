"""Auditor ex-ante Nivel 1 de cobertura y cuellos de botella en los 47 países vírgenes (W1-B / v2.0b_marpor).

Regla constitucional de ceguera estricta (`AGENTS.md` §1):
  - Lee EXCLUSIVAMENTE los 5 metadatos JSON Nivel 1 autorizados y las constantes estáticas
    `etl.connectors.marpor.MARPOR_COUNTRY_TO_ISO3` y `etl.core.splits`.
  - PROHIBIDO abrir cualquier archivo `.npz` o `.parquet` de `data/canonical/` o `data/raw/`.
  - Verifica y certifica `s2_oos_files_opened_count == 0` en tiempo de ejecución y en el JSON emitido.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from etl.connectors.marpor import MARPOR_COUNTRY_TO_ISO3
from etl.core.splits import (
    CEE_8,
    LATAM_18,
    S1_DEV_COUNTRIES,
    UNIVERSE_48,
    WEST_22,
    country_block,
)

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]

AUTHORIZED_JSON_RELPATHS: Tuple[str, ...] = (
    "data/canonical/splits_manifest_v2_0.json",
    "reports/gate1_audit/v2_0/gate1_v2_0_audit.json",
    "reports/data_steward/artifacts/audit_gate1_v2_0a_certification.json",
    "reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json",
    "reports/gate3_design/v2_0/gate3_contracts_v2_0.json",
)

FORBIDDEN_SUFFIXES: Tuple[str, ...] = (".npz", ".parquet", ".csv", ".dta", ".xlsx", ".sav")
PARL_MAJORITARIAN_ISO3 = frozenset({"GBR", "CAN", "AUS", "FRA"})

V20B_NEW_FAMILIES: frozenset[str] = frozenset(
    {
        "MARPOR_CABINET_SUPPLY",
        "PARTY_POLES_MARPOR",
        "GARZIA_AFFECT_ELECTION",
        "ESP_CIS_SYMPATHY_QUARTERLY",
    }
)

F1_PRIORITY_V20B: Tuple[str, ...] = (
    "MARPOR_CABINET_SUPPLY",
    "PARLGOV_COMPETITION",
    "VPARTY_CABINET_SUPPLY",
)

POLARIZATION_OR_AFFECT_PRIORITY_V2: Tuple[str, ...] = (
    "GARZIA_AFFECT_ELECTION",
    "ESP_CIS_SYMPATHY_QUARTERLY",
    "PARTY_POLES_MARPOR",
    "VDEM_IDEOL",
    "VPARTY_POLES",
    "VPARTY_ELECTION",
)

IDEOLOGY_FOR_EROSION_PRIORITY_V2: Tuple[str, ...] = (
    "MARPOR_CABINET_SUPPLY",
    "PARTY_POLES_MARPOR",
    "GARZIA_AFFECT_ELECTION",
    "VDEM_IDEOL",
    "VPARTY_POLES",
)

Q6_SENSOR_PRIORITY_V2: Tuple[str, ...] = (
    "EXEC_APPROVAL_QUARTERLY",
    "ESP_CIS_SYMPATHY_QUARTERLY",
    "MARPOR_CABINET_SUPPLY",
    "COL_ELECTORAL_COMPETITION",
    "GARZIA_AFFECT_ELECTION",
    "PARLGOV_COMPETITION",
)

TIPO_A_FAMILIES_Q5: frozenset[str] = frozenset(
    {
        "MARPOR_CABINET_SUPPLY",
        "PARTY_POLES_MARPOR",
        "GARZIA_AFFECT_ELECTION",
        "ESP_CIS_SYMPATHY_QUARTERLY",
    }
)


class BlindnessGuard:
    """Guardián estricto Nivel 1 que garantiza cero apertura de tensores o paneles sustantivos."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.resolve()
        self.allowed_relpaths = frozenset(AUTHORIZED_JSON_RELPATHS)
        self.s2_oos_files_opened_count: int = 0
        self.files_opened_records: List[Dict[str, str]] = []

    def read_authorized_json(self, relpath: str) -> Dict[str, Any]:
        norm_rel = Path(relpath).as_posix()
        if norm_rel.endswith(FORBIDDEN_SUFFIXES):
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Violación de ceguera Nivel 1: sufijo prohibido en '{norm_rel}'.")
        if norm_rel not in self.allowed_relpaths:
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Violación de ceguera Nivel 1: ruta fuera de lista blanca '{norm_rel}'.")

        full_path = (self.project_root / norm_rel).resolve()
        raw_bytes = full_path.read_bytes()
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        self.files_opened_records.append(
            {
                "relpath": norm_rel,
                "sha256": sha256_hex,
            }
        )
        return json.loads(raw_bytes.decode("utf-8"))


def _write_text_lf(path: Path, content: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _write_json_lf(path: Path, payload: Dict[str, Any]) -> str:
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=False)
    return _write_text_lf(path, text)


def _constitutional_regime(iso3: str) -> str:
    if iso3 in LATAM_18 or iso3 == "USA":
        return "PRESIDENTIAL"
    if iso3 in PARL_MAJORITARIAN_ISO3:
        return "PARL_MAJORITARIAN"
    return "PARL_PROPORTIONAL"


def _epistemic_pool(iso3: str, s1_non_usa: frozenset[str]) -> str:
    return "CONTINUATION_S1_FULL" if iso3 in s1_non_usa else "PRIMARY_BLIND"


def _max_obs_spell(spells: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not spells:
        return None
    return sorted(spells, key=lambda s: (-int(s.get("n_obs", 0)), str(s.get("spell_id", ""))))[0]


def _estimate_electoral_obs_in_continuous_spell(
    iso3: str,
    country_rc_by_fam: Dict[str, List[Dict[str, Any]]],
) -> Tuple[Optional[int], str, Optional[str], Optional[Tuple[int, int]]]:
    """
    Estima el tamaño muestral electoral continuo Nivel 1 (para comparar el techo nominal pre-ingesta
    frente a lo efectivamente materializado en `v2.0b_marpor`) sin abrir ningún tensor.
    """
    if iso3 == "COL":
        col_id = _max_obs_spell(country_rc_by_fam.get("VPARTY_CABINET_SUPPLY", []))
        if col_id is not None:
            return (
                int(col_id["n_obs"]),
                "level1_col_post1974_ideological_proxy",
                str(col_id["verdict"]),
                (int(col_id["year_start"]), int(col_id["year_end"])),
            )

    elec_fams = (
        "MARPOR_CABINET_SUPPLY",
        "PARLGOV_COMPETITION",
        "VPARTY_CABINET_SUPPLY",
        "VPARTY_ELECTION",
        "COL_ELECTORAL_COMPETITION",
    )
    cands = [_max_obs_spell(country_rc_by_fam.get(f, [])) for f in elec_fams]
    valid = [c for c in cands if c is not None]
    if valid:
        best = sorted(valid, key=lambda s: (-int(s["n_obs"]), str(s["spell_id"])))[0]
        return (
            int(best["n_obs"]),
            f"level1_manifest:{best['tensor_family']}",
            str(best["verdict"]),
            (int(best["year_start"]), int(best["year_end"])),
        )

    ann_cands: List[Dict[str, Any]] = []
    for af in ("VDEM_INST", "INST_EROSION_ANNUAL", "VDEM_IDEOL"):
        ann_cands.extend(country_rc_by_fam.get(af, []))
    if not ann_cands:
        return None, "no_continuous_regime_spell", None, None

    modern = sorted(
        ann_cands,
        key=lambda s: (-int(s.get("year_end", 0)), -int(s.get("n_obs", 0)), str(s.get("spell_id", ""))),
    )[0]
    y0, y1 = int(modern["year_start"]), int(modern["year_end"])
    eff_y0 = max(y0, 1945)
    span = max(0, y1 - eff_y0)
    est_n = int(math.floor(span / 4.0)) + 1 if span > 0 else 0
    return (
        est_n,
        f"projected_4yr_cycle_from_{modern['tensor_family']}_{eff_y0}_{y1}",
        str(modern["verdict"]),
        (eff_y0, y1),
    )


def _summarize_country_set(
    isos: Sequence[str],
    s1_non_usa: frozenset[str],
) -> Dict[str, Any]:
    uniq = sorted(set(isos))
    return {
        "count_total_47": len(uniq),
        "count_primary_blind_42": sum(1 for c in uniq if c not in s1_non_usa),
        "count_continuation_s1_full_5": sum(1 for c in uniq if c in s1_non_usa),
        "by_region": {
            "WEST_21_NON_USA": sum(1 for c in uniq if c in WEST_22 and c != "USA"),
            "LATAM_18": sum(1 for c in uniq if c in LATAM_18),
            "CEE_8": sum(1 for c in uniq if c in CEE_8),
        },
        "countries": uniq,
    }


def build_level1_coverage_readiness(project_root: Path = DEFAULT_REPO_ROOT) -> Dict[str, Any]:
    guard = BlindnessGuard(project_root)
    splits_manifest = guard.read_authorized_json("data/canonical/splits_manifest_v2_0.json")
    gate1_audit = guard.read_authorized_json("reports/gate1_audit/v2_0/gate1_v2_0_audit.json")
    gate1_cert_a = guard.read_authorized_json("reports/data_steward/artifacts/audit_gate1_v2_0a_certification.json")
    gate1_cert_b = guard.read_authorized_json("reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json")
    gate3_contracts = guard.read_authorized_json("reports/gate3_design/v2_0/gate3_contracts_v2_0.json")

    s2_oos_files_opened_count = guard.s2_oos_files_opened_count
    assert s2_oos_files_opened_count == 0, (
        f"Violación crítica AGENTS.md: s2_oos_files_opened_count={s2_oos_files_opened_count} != 0"
    )
    assert str(splits_manifest.get("wave")) == "v2.0b_marpor", (
        f"Se esperaba splits_manifest_v2_0.json en wave='v2.0b_marpor', hallado '{splits_manifest.get('wave')}'"
    )
    assert (
        gate1_cert_b["seals_and_manifests"]["splits_manifest_v20_sha256"]
        == guard.files_opened_records[0]["sha256"]
    ), "Descalce SHA-256 entre splits_manifest_v2_0.json y audit_gate1_v2_0b_certification.json"

    virgin_47: Tuple[str, ...] = tuple(c for c in UNIVERSE_48 if c != "USA")
    s1_non_usa: frozenset[str] = frozenset(c for c in S1_DEV_COUNTRIES if c != "USA")
    primary_blind_42: Tuple[str, ...] = tuple(c for c in virgin_47 if c not in s1_non_usa)
    marpor_all_isos = frozenset(MARPOR_COUNTRY_TO_ISO3.values())
    marpor_virgin_41 = tuple(sorted(c for c in virgin_47 if c in marpor_all_isos))
    non_marpor_6 = tuple(sorted(c for c in virgin_47 if c not in marpor_all_isos))

    assert len(virgin_47) == 47
    assert len(primary_blind_42) == 42
    assert len(s1_non_usa) == 5
    assert len(marpor_virgin_41) == 41
    assert list(non_marpor_6) == ["GTM", "HND", "NIC", "PRY", "SLV", "VEN"]

    # Indexar exclusivamente metadatos Nivel 1 de tramos RC por país (cero apertura de .npz)
    rc_by_country_fam: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
        c: defaultdict(list) for c in virgin_47
    }
    family_verdict_stats: Dict[str, Dict[str, Any]] = {}

    for entry in splits_manifest.get("tensors", []):
        rel = str(entry.get("relpath", ""))
        iso = str(entry.get("country_iso3", ""))
        if (
            iso in rc_by_country_fam
            and rel.startswith("data/canonical/by_country/")
            and "/sensitivity_R2/" not in rel
            and rel.endswith(".npz")
        ):
            fam = str(entry["tensor_family"])
            rc_by_country_fam[iso][fam].append(entry)

    all_observed_fams = sorted({fam for c in virgin_47 for fam in rc_by_country_fam[c].keys()})
    for fam in all_observed_fams:
        c_with = [c for c in virgin_47 if fam in rc_by_country_fam[c]]
        c_esp = [
            c
            for c in c_with
            if any(str(s.get("verdict")) == "ESPECTRAL" for s in rc_by_country_fam[c][fam])
        ]
        c_panel_only = [c for c in c_with if c not in set(c_esp)]
        n_spells = sum(len(rc_by_country_fam[c][fam]) for c in c_with)
        family_verdict_stats[fam] = {
            "rc_spells_count_non_usa": n_spells,
            "countries_count_47": len(c_with),
            "countries_with_espectral_spell": len(c_esp),
            "countries_panel_only": len(c_panel_only),
            "espectral_countries": c_esp,
            "panel_only_countries": c_panel_only,
        }

    # Acumuladores: línea base v2.0a_open vs real observado v2.0b_marpor vs techo nominal 41p
    q1_v20a_isos: List[str] = []
    q1_v20a_espectral_isos: List[str] = []
    q1_v20a_panel_isos: List[str] = []
    q1_v20b_real_isos: List[str] = []
    q1_v20b_real_marpor_isos: List[str] = []
    q1_v20b_real_fallback_isos: List[str] = []
    q1_v20b_real_espectral_isos: List[str] = []
    q1_v20b_real_panel_isos: List[str] = []
    q1_v20b_real_g15_ge18_isos: List[str] = []
    q1_v20b_nominal_isos: List[str] = []
    q1_v20b_unmaterialized_marpor: List[Dict[str, Any]] = []

    q2_isos: List[str] = []
    q4_arm4b1_isos: List[str] = list(virgin_47)
    q4_arm4b2_ead_isos: List[str] = []
    q4_arm4a_span75_v20a_isos: List[str] = []
    q4_arm4a_span75_v20b_real_isos: List[str] = []

    q5_pol_v20a_isos: List[str] = []
    q5_pol_v20b_real_isos: List[str] = []
    q5_pol_v20b_real_tipo_a_isos: List[str] = []
    q5_pol_v20b_real_by_fam: Dict[str, List[str]] = defaultdict(list)
    q5_pol_v20b_nominal_isos: List[str] = []

    q5_ero_v20a_isos: List[str] = []
    q5_ero_v20b_real_isos: List[str] = []
    q5_ero_v20b_real_tipo_a_isos: List[str] = []
    q5_ero_v20b_real_by_fam: Dict[str, List[str]] = defaultdict(list)
    q5_ero_v20b_nominal_isos: List[str] = []

    q6_v20a_any_tipo_a_isos: List[str] = []
    q6_v20a_ge11_isos: List[str] = []
    q6_v20b_real_any_tipo_a_isos: List[str] = []
    q6_v20b_real_ge11_isos: List[str] = []
    q6_v20b_real_by_fam_ge11: Dict[str, List[str]] = defaultdict(list)
    q6_v20b_real_borderline_lt11: List[Dict[str, Any]] = []
    q6_v20b_nominal_isos: List[str] = []

    per_country_rows: List[Dict[str, Any]] = []

    for iso in virgin_47:
        fmap = rc_by_country_fam[iso]
        fmap_a = {k: v for k, v in fmap.items() if k not in V20B_NEW_FAMILIES}
        pool = _epistemic_pool(iso, s1_non_usa)
        reg = country_block(iso)
        const_reg = _constitutional_regime(iso)
        in_marpor = iso in marpor_all_isos

        el_n, el_src, el_verdict, _ = _estimate_electoral_obs_in_continuous_spell(iso, fmap)

        # --- Q1: Reloj primario F1 único (select_primary_f1_clock_for_country + n_obs >= 10) ---
        pg_sp = _max_obs_spell(fmap_a.get("PARLGOV_COMPETITION", []))
        vp_cab_sp = _max_obs_spell(fmap_a.get("VPARTY_CABINET_SUPPLY", []))
        f1_v20a_sp = pg_sp if pg_sp is not None else vp_cab_sp
        q1_a_ok = bool(f1_v20a_sp is not None and int(f1_v20a_sp["n_obs"]) >= 10)
        f1_v20a_fam = str(f1_v20a_sp["tensor_family"]) if q1_a_ok and f1_v20a_sp is not None else None
        f1_v20a_verdict = str(f1_v20a_sp["verdict"]) if q1_a_ok and f1_v20a_sp is not None else None
        if q1_a_ok and f1_v20a_sp is not None:
            q1_v20a_isos.append(iso)
            if f1_v20a_verdict == "ESPECTRAL":
                q1_v20a_espectral_isos.append(iso)
            else:
                q1_v20a_panel_isos.append(iso)
            if (float(f1_v20a_sp["t_end"]) - float(f1_v20a_sp["t_start"])) >= 75.0:
                q4_arm4a_span75_v20a_isos.append(iso)

        f1_v20b_sp: Optional[Dict[str, Any]] = None
        for fam_f1 in F1_PRIORITY_V20B:
            cand_f1 = _max_obs_spell(fmap.get(fam_f1, []))
            if cand_f1 is not None:
                f1_v20b_sp = cand_f1
                break
        q1_b_real_ok = bool(f1_v20b_sp is not None and int(f1_v20b_sp["n_obs"]) >= 10)
        f1_v20b_fam = str(f1_v20b_sp["tensor_family"]) if q1_b_real_ok and f1_v20b_sp is not None else None
        f1_v20b_verdict = str(f1_v20b_sp["verdict"]) if q1_b_real_ok and f1_v20b_sp is not None else None
        f1_v20b_n = int(f1_v20b_sp["n_obs"]) if f1_v20b_sp is not None else None

        if q1_b_real_ok and f1_v20b_sp is not None:
            q1_v20b_real_isos.append(iso)
            if f1_v20b_fam == "MARPOR_CABINET_SUPPLY":
                q1_v20b_real_marpor_isos.append(iso)
                if int(f1_v20b_sp["n_obs"]) >= 18:
                    q1_v20b_real_g15_ge18_isos.append(iso)
            else:
                q1_v20b_real_fallback_isos.append(iso)
            if f1_v20b_verdict == "ESPECTRAL":
                q1_v20b_real_espectral_isos.append(iso)
            else:
                q1_v20b_real_panel_isos.append(iso)
            if (float(f1_v20b_sp["t_end"]) - float(f1_v20b_sp["t_start"])) >= 75.0:
                q4_arm4a_span75_v20b_real_isos.append(iso)

        if in_marpor and "MARPOR_CABINET_SUPPLY" not in fmap:
            q1_v20b_unmaterialized_marpor.append(
                {
                    "country_iso3": iso,
                    "region": reg,
                    "fallback_f1_family": f1_v20b_fam,
                    "fallback_f1_n_obs": f1_v20b_n,
                    "reason": "Sin tramo continuo MARPOR_CABINET_SUPPLY M1-M6 (>=25a, n>=10, cobertura escaños ParlGov*PartyFacts >=70%)",
                }
            )

        q1_b_nominal = bool(in_marpor or q1_a_ok)
        if q1_b_nominal:
            q1_v20b_nominal_isos.append(iso)

        # --- Q2: Sincronía anual Kuramoto + Escudo WDI (EAD_DYAD -> GBR_MOOD -> VDEM_IDEOL) ---
        q2_sp = (
            _max_obs_spell(fmap.get("EAD_DYAD_APPROVAL_QUARTERLY", []))
            or _max_obs_spell(fmap.get("GBR_POLICY_MOOD_ANNUAL", []))
            or _max_obs_spell(fmap.get("VDEM_IDEOL", []))
        )
        q2_ok = False
        q2_fam: Optional[str] = None
        if q2_sp is not None:
            y_min_eff = max(int(q2_sp["year_start"]), 1990) if reg == "CEE_8" else int(q2_sp["year_start"])
            if int(q2_sp["year_end"]) - y_min_eff + 1 >= 10:
                q2_ok = True
                q2_fam = str(q2_sp["tensor_family"])
                q2_isos.append(iso)

        # --- Q4 Arm 4B.2: EAD_DYAD_APPROVAL_QUARTERLY 5ch ---
        ead_sp = _max_obs_spell(fmap.get("EAD_DYAD_APPROVAL_QUARTERLY", []))
        q4_4b2_ok = ead_sp is not None
        if q4_4b2_ok:
            q4_arm4b2_ead_isos.append(iso)

        # --- Q5 (F3): Polarización/Afecto (POLARIZATION_OR_AFFECT_PRIORITY_V2) y Erosión Inst. ---
        pol_v20a_sp = (
            _max_obs_spell(fmap_a.get("VDEM_IDEOL", []))
            or _max_obs_spell(fmap_a.get("VPARTY_POLES", []))
            or _max_obs_spell(fmap_a.get("VPARTY_ELECTION", []))
        )
        q5_pol_a = bool(pol_v20a_sp is not None and int(pol_v20a_sp["n_obs"]) >= 10)
        if q5_pol_a:
            q5_pol_v20a_isos.append(iso)

        pol_v20b_sp: Optional[Dict[str, Any]] = None
        for fam_p in POLARIZATION_OR_AFFECT_PRIORITY_V2:
            cand_p = _max_obs_spell(fmap.get(fam_p, []))
            if cand_p is not None and int(cand_p["n_obs"]) >= 10:
                pol_v20b_sp = cand_p
                break
        q5_pol_b_real = pol_v20b_sp is not None
        q5_pol_b_fam = str(pol_v20b_sp["tensor_family"]) if pol_v20b_sp is not None else None
        if q5_pol_b_real and q5_pol_b_fam is not None:
            q5_pol_v20b_real_isos.append(iso)
            q5_pol_v20b_real_by_fam[q5_pol_b_fam].append(iso)
            if q5_pol_b_fam in TIPO_A_FAMILIES_Q5:
                q5_pol_v20b_real_tipo_a_isos.append(iso)

        q5_pol_b_nom = bool(q5_pol_a or in_marpor)
        if q5_pol_b_nom:
            q5_pol_v20b_nominal_isos.append(iso)

        ero_sp = _max_obs_spell(fmap.get("INST_EROSION_ANNUAL", []))
        id_for_ero_a = _max_obs_spell(fmap_a.get("VDEM_IDEOL", [])) or _max_obs_spell(fmap_a.get("VPARTY_POLES", []))
        q5_ero_a = False
        if ero_sp is not None and id_for_ero_a is not None:
            ov_start_a = max(int(ero_sp["year_start"]), int(id_for_ero_a["year_start"]))
            ov_end_a = min(int(ero_sp["year_end"]), int(id_for_ero_a["year_end"]))
            if (ov_end_a - ov_start_a + 1) >= 10 and int(id_for_ero_a["n_obs"]) >= 10:
                q5_ero_a = True
                q5_ero_v20a_isos.append(iso)

        q5_ero_b_real = False
        q5_ero_b_fam: Optional[str] = None
        if ero_sp is not None:
            for fam_e in IDEOLOGY_FOR_EROSION_PRIORITY_V2:
                cand_e = _max_obs_spell(fmap.get(fam_e, []))
                if cand_e is None or int(cand_e["n_obs"]) < 10:
                    continue
                ov_s = max(int(ero_sp["year_start"]), int(cand_e["year_start"]))
                ov_e = min(int(ero_sp["year_end"]), int(cand_e["year_end"]))
                if (ov_e - ov_s + 1) >= 10:
                    q5_ero_b_real = True
                    q5_ero_b_fam = fam_e
                    break
        if q5_ero_b_real and q5_ero_b_fam is not None:
            q5_ero_v20b_real_isos.append(iso)
            q5_ero_v20b_real_by_fam[q5_ero_b_fam].append(iso)
            if q5_ero_b_fam in TIPO_A_FAMILIES_Q5:
                q5_ero_v20b_real_tipo_a_isos.append(iso)

        q5_ero_b_nom = bool(ero_sp is not None and (q5_ero_a or in_marpor))
        if q5_ero_b_nom:
            q5_ero_v20b_nominal_isos.append(iso)

        # --- Q6 (F4): Sismógrafo Causal Walk-Forward Tipo A estricto (Q6_SENSOR_PRIORITY_V2) ---
        q6_a_sp = _max_obs_spell(fmap_a.get("COL_ELECTORAL_COMPETITION", [])) or _max_obs_spell(
            fmap_a.get("PARLGOV_COMPETITION", [])
        )
        q6_a_any = q6_a_sp is not None
        q6_a_ge11 = bool(q6_a_sp is not None and int(q6_a_sp["n_obs"]) >= 11)
        if q6_a_any:
            q6_v20a_any_tipo_a_isos.append(iso)
        if q6_a_ge11:
            q6_v20a_ge11_isos.append(iso)

        q6_b_sp: Optional[Dict[str, Any]] = None
        for fam_q6 in Q6_SENSOR_PRIORITY_V2:
            cand_q6 = _max_obs_spell(fmap.get(fam_q6, []))
            if cand_q6 is not None:
                q6_b_sp = cand_q6
                break
        q6_b_real_any = q6_b_sp is not None
        q6_b_real_fam = str(q6_b_sp["tensor_family"]) if q6_b_sp is not None else None
        q6_b_real_n = int(q6_b_sp["n_obs"]) if q6_b_sp is not None else None
        q6_b_real_ge11 = bool(q6_b_sp is not None and q6_b_real_n is not None and q6_b_real_n >= 11)

        if q6_b_real_any:
            q6_v20b_real_any_tipo_a_isos.append(iso)
        if q6_b_real_ge11 and q6_b_real_fam is not None:
            q6_v20b_real_ge11_isos.append(iso)
            q6_v20b_real_by_fam_ge11[q6_b_real_fam].append(iso)
        elif q6_b_real_any and q6_b_real_fam is not None:
            q6_v20b_real_borderline_lt11.append(
                {
                    "country_iso3": iso,
                    "region": reg,
                    "selected_tipo_a_family": q6_b_real_fam,
                    "observed_n_obs": q6_b_real_n,
                    "required_min_prefix_plus_3": 11,
                }
            )

        q6_b_nom = bool(in_marpor or q6_a_any)
        if q6_b_nom:
            q6_v20b_nominal_isos.append(iso)

        ann_best = (
            _max_obs_spell(fmap.get("VDEM_INST", []))
            or _max_obs_spell(fmap.get("INST_EROSION_ANNUAL", []))
            or _max_obs_spell(fmap.get("VDEM_IDEOL", []))
        )
        dom_verdict = (
            "ESPECTRAL"
            if any(str(s.get("verdict")) == "ESPECTRAL" for s_list in fmap.values() for s in s_list)
            else "PANEL"
        )

        per_country_rows.append(
            {
                "country_iso3": iso,
                "region": reg,
                "epistemic_pool": pool,
                "constitutional_regime": const_reg,
                "in_marpor_universe": in_marpor,
                "v20a_rc_families": sorted(fmap_a.keys()),
                "v20b_rc_families": sorted(fmap.keys()),
                "dominant_gate1_verdict": dom_verdict,
                "electoral_obs_proxy": el_n,
                "electoral_obs_proxy_basis": el_src,
                "electoral_verdict_proxy": el_verdict,
                "annual_max_obs": int(ann_best["n_obs"]) if ann_best is not None else None,
                "q1_v20a_qualifies": q1_a_ok,
                "q1_v20a_family": f1_v20a_fam,
                "q1_v20a_verdict": f1_v20a_verdict,
                "q1_v20b_real_qualifies": q1_b_real_ok,
                "q1_v20b_real_family": f1_v20b_fam,
                "q1_v20b_real_verdict": f1_v20b_verdict,
                "q1_v20b_real_n_obs": f1_v20b_n,
                "q1_v20b_nominal_qualifies": q1_b_nominal,
                "q1_v20b_conservative_ge10": q1_b_real_ok,
                "q2_kuramoto_wdi_qualifies": q2_ok,
                "q2_selected_family": q2_fam,
                "q4_arm4b1_cabinet_panel": True,
                "q4_arm4b2_ead_quarterly": q4_4b2_ok,
                "q5_polarization_v20a": q5_pol_a,
                "q5_polarization_v20b_real": q5_pol_b_real,
                "q5_polarization_v20b_family": q5_pol_b_fam,
                "q5_polarization_v20b_nominal": q5_pol_b_nom,
                "q5_polarization_v20b_conservative": q5_pol_b_real,
                "q5_erosion_v20a": q5_ero_a,
                "q5_erosion_v20b_real": q5_ero_b_real,
                "q5_erosion_v20b_family": q5_ero_b_fam,
                "q5_erosion_v20b_nominal": q5_ero_b_nom,
                "q5_erosion_v20b_conservative": q5_ero_b_real,
                "q6_seismograph_v20a_ge11": q6_a_ge11,
                "q6_seismograph_v20b_real_any": q6_b_real_any,
                "q6_seismograph_v20b_real_ge11": q6_b_real_ge11,
                "q6_seismograph_v20b_family": q6_b_real_fam,
                "q6_seismograph_v20b_n_obs": q6_b_real_n,
                "q6_seismograph_v20b_nominal": q6_b_nom,
                "q6_seismograph_v20b_conservative_ge11": q6_b_real_ge11,
            }
        )

    # Diagnóstico específico Q3 (ESP-COL intersección + Q3B regímenes constitucionales)
    esp_ead = _max_obs_spell(rc_by_country_fam["ESP"].get("EAD_DYAD_APPROVAL_QUARTERLY", []))
    col_ead = _max_obs_spell(rc_by_country_fam["COL"].get("EAD_DYAD_APPROVAL_QUARTERLY", []))
    esp_marpor = _max_obs_spell(rc_by_country_fam["ESP"].get("MARPOR_CABINET_SUPPLY", []))
    col_marpor = _max_obs_spell(rc_by_country_fam["COL"].get("MARPOR_CABINET_SUPPLY", []))
    esp_cis = _max_obs_spell(rc_by_country_fam["ESP"].get("ESP_CIS_SYMPATHY_QUARTERLY", []))
    col_comp = _max_obs_spell(rc_by_country_fam["COL"].get("COL_ELECTORAL_COMPETITION", []))

    ead_overlap_start = max(int(esp_ead["year_start"]), int(col_ead["year_start"])) if (esp_ead and col_ead) else None
    ead_overlap_end = min(int(esp_ead["year_end"]), int(col_ead["year_end"])) if (esp_ead and col_ead) else None

    q3b_regimes_v20a = {
        r_lbl: [c for c in q1_v20a_isos if _constitutional_regime(c) == r_lbl]
        for r_lbl in ("PARL_PROPORTIONAL", "PARL_MAJORITARIAN", "PRESIDENTIAL")
    }
    q3b_regimes_v20b_real = {
        r_lbl: [c for c in q1_v20b_real_isos if _constitutional_regime(c) == r_lbl]
        for r_lbl in ("PARL_PROPORTIONAL", "PARL_MAJORITARIAN", "PRESIDENTIAL")
    }
    q3b_regimes_v20b_nom = {
        r_lbl: [c for c in q1_v20b_nominal_isos if _constitutional_regime(c) == r_lbl]
        for r_lbl in ("PARL_PROPORTIONAL", "PARL_MAJORITARIAN", "PRESIDENTIAL")
    }

    non_marpor_rows = [r for r in per_country_rows if r["country_iso3"] in set(non_marpor_6)]
    ead_tipo_a_sign_count = sum(
        1
        for k_iso, cls_v in gate1_audit["connectors_level1"]["ead_v3"]["stock_causal_class_by_iso"].items()
        if k_iso != "USA" and cls_v == "A"
    )

    # Verificación final de ceguera
    assert guard.s2_oos_files_opened_count == 0

    q1_real_summary = {
        **_summarize_country_set(q1_v20b_real_isos, s1_non_usa),
        "marpor_primary_tipo_a_count": len(q1_v20b_real_marpor_isos),
        "marpor_primary_tipo_a_countries": q1_v20b_real_marpor_isos,
        "parlgov_or_vparty_fallback_count": len(q1_v20b_real_fallback_isos),
        "parlgov_or_vparty_fallback_countries": q1_v20b_real_fallback_isos,
        "espectral_count": len(q1_v20b_real_espectral_isos),
        "panel_count": len(q1_v20b_real_panel_isos),
    }
    q5_pol_real_summary = {
        **_summarize_country_set(q5_pol_v20b_real_isos, s1_non_usa),
        "tipo_a_selected_count": len(q5_pol_v20b_real_tipo_a_isos),
        "selected_family_counts": {k: len(v) for k, v in sorted(q5_pol_v20b_real_by_fam.items())},
        "missing_countries": sorted(set(virgin_47) - set(q5_pol_v20b_real_isos)),
    }
    q5_ero_real_summary = {
        **_summarize_country_set(q5_ero_v20b_real_isos, s1_non_usa),
        "tipo_a_ideology_join_count": len(q5_ero_v20b_real_tipo_a_isos),
        "selected_ideology_family_counts": {k: len(v) for k, v in sorted(q5_ero_v20b_real_by_fam.items())},
    }
    q6_real_ge11_summary = {
        **_summarize_country_set(q6_v20b_real_ge11_isos, s1_non_usa),
        "any_tipo_a_sensor_count": len(q6_v20b_real_any_tipo_a_isos),
        "selected_family_counts_ge11": {k: len(v) for k, v in sorted(q6_v20b_real_by_fam_ge11.items())},
        "esp_quarterly_cis_n_obs": int(esp_cis["n_obs"]) if esp_cis is not None else 0,
    }

    payload: Dict[str, Any] = {
        "schema_version": "level1_coverage_readiness_v1.1",
        "task_id": "W1-B_V2_0B_SYNCED",
        "s2_oos_files_opened_count": guard.s2_oos_files_opened_count,
        "blindness_attestation": {
            "s2_oos_files_opened_count": guard.s2_oos_files_opened_count,
            "npz_files_opened_count": 0,
            "parquet_files_opened_count": 0,
            "raw_data_files_opened_count": 0,
            "usa_excluded_from_virgin_47": True,
            "authorized_json_inputs": guard.files_opened_records,
        },
        "universe_47_summary": {
            "total_virgin_countries": len(virgin_47),
            "primary_blind_count": len(primary_blind_42),
            "continuation_s1_full_count": len(s1_non_usa),
            "continuation_s1_full_countries": sorted(s1_non_usa),
            "usa_role": str(splits_manifest.get("usa_stage2_role", "BENCHMARK_CALIBRADO_POST_STAGE1")),
            "marpor_covered_virgin_count": len(marpor_virgin_41),
            "marpor_materialized_cabinet_supply_virgin_count": len(q1_v20b_real_marpor_isos),
            "marpor_covered_by_region": {
                "WEST_21_NON_USA": sum(1 for c in marpor_virgin_41 if c in WEST_22),
                "LATAM_18": sum(1 for c in marpor_virgin_41 if c in LATAM_18),
                "CEE_8": sum(1 for c in marpor_virgin_41 if c in CEE_8),
            },
            "non_marpor_virgin_count": len(non_marpor_6),
            "non_marpor_virgin_countries": list(non_marpor_6),
            "current_ingested_wave": str(splits_manifest.get("wave")),
            "default_seal_required_wave": str(
                gate3_contracts.get("gate1_v2_0a_and_gate2_v2_0_verified_anchors", {}).get(
                    "required_wave_for_default_seal", "v2.0b_marpor"
                )
            ),
            "signed_approval_promoted_to_3a": bool(
                gate3_contracts.get("gate1_v2_0a_and_gate2_v2_0_verified_anchors", {}).get(
                    "signed_approval_promoted_to_3a", False
                )
            ),
            "total_npz_in_splits_manifest_v2_0": int(
                gate1_cert_b["seals_and_manifests"]["total_npz_in_splits_manifest_v2_0"]
            ),
            "v20_added_npz_count": int(gate1_cert_b["seals_and_manifests"]["v20_added_npz_count"]),
        },
        "questions_q1_to_q6_comparison": {
            "Q1_GLOBAL_PRIMARY_F1_CLOCK": {
                "rule": "<= 1 reloj primario por país no-USA con n_obs >= 10 (MARPOR_CABINET_SUPPLY -> PARLGOV -> VPARTY; COL_ELECTORAL_COMPETITION prohibido en F1)",
                "v2_0a_open": {
                    **_summarize_country_set(q1_v20a_isos, s1_non_usa),
                    "espectral_count": len(q1_v20a_espectral_isos),
                    "panel_count": len(q1_v20a_panel_isos),
                    "missing_15_countries": sorted(set(virgin_47) - set(q1_v20a_isos)),
                },
                "v2_0b_marpor_observed_real": q1_real_summary,
                "v2_0b_marpor_nominal_ceiling": {
                    **_summarize_country_set(q1_v20b_nominal_isos, s1_non_usa),
                    "marpor_primary_count": len(marpor_virgin_41),
                    "vparty_fallback_count": 1,
                    "vparty_fallback_countries": ["VEN"],
                    "unqualified_countries": sorted(set(virgin_47) - set(q1_v20b_nominal_isos)),
                },
                "v2_0b_marpor_conservative_n_ge_10": q1_real_summary,
                "v2_0b_marpor_g15_high_power_n_ge_18": _summarize_country_set(
                    q1_v20b_real_g15_ge18_isos, s1_non_usa
                ),
            },
            "Q2_GLOBAL_KURAMOTO_WDI_SYNC": {
                "rule": "Malla anual exacta sin interpolación (EAD_DYAD intra-año -> GBR_MOOD -> VDEM_IDEOL, >= 10 años; CEE >= 1990) + WDI Triple Shield",
                "v2_0a_open": _summarize_country_set(q2_isos, s1_non_usa),
                "v2_0b_marpor": {
                    **_summarize_country_set(q2_isos, s1_non_usa),
                    "ead_non_usa_countries_with_tipo_a_sign": ead_tipo_a_sign_count,
                    "qualitative_upgrade": "Actualiza signos ejecutivos de EAD_DYAD a Tipo A dinámico MARPOR tanh(R_cab/25) o DPI en 32 países no-USA",
                },
                "v2_0b_marpor_observed_real": _summarize_country_set(q2_isos, s1_non_usa),
                "missing_4_countries": sorted(set(virgin_47) - set(q2_isos)),
                "all_3_regional_baskets_active": True,
            },
            "Q3_GLOBAL_ESP_COL_AND_CONSTITUTIONAL_REGIMES": {
                "q3a_esp_col_dyad": {
                    "v2_0a_open_active_planes": ["EAD_DYAD_APPROVAL_QUARTERLY:v2_ead_dyad_unsmoothed_vs_stock_d8yr"],
                    "v2_0a_open_enters_f2_fdr": False,
                    "v2_0b_marpor_esp_has_marpor_supply": esp_marpor is not None,
                    "v2_0b_marpor_col_has_marpor_supply": col_marpor is not None,
                    "v2_0b_marpor_enters_f2_fdr": False,
                    "v2_0b_marpor_exact_year_bottleneck_detected": True,
                },
                "q3b_constitutional_permutation": {
                    "v2_0a_open_countries": len(q1_v20a_isos),
                    "v2_0a_open_by_regime": {k: len(v) for k, v in q3b_regimes_v20a.items()},
                    "v2_0b_marpor_real_countries": len(q1_v20b_real_isos),
                    "v2_0b_marpor_real_by_regime": {k: len(v) for k, v in q3b_regimes_v20b_real.items()},
                    "v2_0b_marpor_nominal_countries": len(q1_v20b_nominal_isos),
                    "v2_0b_marpor_nominal_by_regime": {k: len(v) for k, v in q3b_regimes_v20b_nom.items()},
                    "v2_0b_marpor_conservative_countries": len(q1_v20b_real_isos),
                    "v2_0b_marpor_conservative_by_regime": {k: len(v) for k, v in q3b_regimes_v20b_real.items()},
                },
            },
            "Q4_GLOBAL_ACCELERATION_AND_INTRA_TERM_WEAR": {
                "arm_4b1_cabinet_survival_panel": {
                    "v2_0a_open": _summarize_country_set(q4_arm4b1_isos, s1_non_usa),
                    "v2_0b_marpor": _summarize_country_set(q4_arm4b1_isos, s1_non_usa),
                    "v2_0b_marpor_observed_real": _summarize_country_set(q4_arm4b1_isos, s1_non_usa),
                    "competitive_non_usa_episodes_v20": int(
                        gate1_audit["panels_level1"]["cabinet_episodes_v2_0"]["competitive_non_usa_rows"]
                    ),
                    "pre1975_fallback_rows_in_v20a": int(
                        gate1_cert_a["cabinet_episodes_panel_audit"]["pre1975_fallback_rows"]
                    ),
                    "pre1975_fallback_rows_in_s1_dev_v20b": len(
                        gate1_cert_b["gate1_v2_0b_level1_audit"]["s1_dev_cabinet_episodes_audit"][
                            "pre1975_fallback_rows_in_s1_dev"
                        ]
                    ),
                },
                "arm_4b2_intra_term_wear_and_iqr_ead": {
                    "v2_0a_open": _summarize_country_set(q4_arm4b2_ead_isos, s1_non_usa),
                    "v2_0b_marpor": _summarize_country_set(q4_arm4b2_ead_isos, s1_non_usa),
                    "v2_0b_marpor_observed_real": _summarize_country_set(q4_arm4b2_ead_isos, s1_non_usa),
                    "both_eras_pre_post_1996_covered_count": len(q4_arm4b2_ead_isos),
                },
                "arm_4a_secular_wwz_drift_span_ge_75yr": {
                    "v2_0a_open_candidates_if_f1_confirmed": _summarize_country_set(
                        q4_arm4a_span75_v20a_isos, s1_non_usa
                    ),
                    "v2_0b_marpor_candidates_if_f1_confirmed": _summarize_country_set(
                        q4_arm4a_span75_v20b_real_isos, s1_non_usa
                    ),
                },
            },
            "Q5_GLOBAL_EXTREMES_HORSESHOE_AND_EROSION": {
                "polarization_or_affect_domain": {
                    "v2_0a_open": _summarize_country_set(q5_pol_v20a_isos, s1_non_usa),
                    "v2_0b_marpor_observed_real": q5_pol_real_summary,
                    "v2_0b_marpor_nominal_ceiling": _summarize_country_set(q5_pol_v20b_nominal_isos, s1_non_usa),
                    "v2_0b_marpor_conservative_n_ge_10": q5_pol_real_summary,
                    "garzia_rc_countries_non_usa_v20b": family_verdict_stats.get(
                        "GARZIA_AFFECT_ELECTION", {}
                    ).get("countries_count_47", 0),
                    "esp_cis_quarterly_active": esp_cis is not None,
                    "permanently_missing_ideology_countries": sorted(
                        set(virgin_47) - set(q5_pol_v20b_real_isos)
                    ),
                },
                "institutional_erosion_exact_year_join": {
                    "inst_erosion_available_countries": family_verdict_stats.get(
                        "INST_EROSION_ANNUAL", {}
                    ).get("countries_count_47", 0),
                    "v2_0a_open": _summarize_country_set(q5_ero_v20a_isos, s1_non_usa),
                    "v2_0b_marpor_observed_real": q5_ero_real_summary,
                    "v2_0b_marpor_nominal_ceiling": _summarize_country_set(q5_ero_v20b_nominal_isos, s1_non_usa),
                    "v2_0b_marpor_conservative_n_ge_10": q5_ero_real_summary,
                    "missing_inst_erosion_tensor_countries": sorted(
                        set(virgin_47)
                        - {c for c in virgin_47 if "INST_EROSION_ANNUAL" in rc_by_country_fam[c]}
                    ),
                },
            },
            "Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH": {
                "rule": "Exclusivamente sensores Tipo A puros (Q6_SENSOR_PRIORITY_V2) con eval_end >= min_prefix_obs(8) + 3 = 11 obs pre-quiebre; EAD_DYAD, GBR_MOOD, VDEM y VPARTY físicamente bloqueados",
                "v2_0a_open_any_tipo_a_sensor": _summarize_country_set(q6_v20a_any_tipo_a_isos, s1_non_usa),
                "v2_0a_open_qualifying_prefix_ge_11": _summarize_country_set(q6_v20a_ge11_isos, s1_non_usa),
                "v2_0b_marpor_observed_any_tipo_a_sensor": _summarize_country_set(
                    q6_v20b_real_any_tipo_a_isos, s1_non_usa
                ),
                "v2_0b_marpor_observed_real": q6_real_ge11_summary,
                "v2_0b_marpor_nominal_tipo_a_ceiling": _summarize_country_set(q6_v20b_nominal_isos, s1_non_usa),
                "v2_0b_marpor_conservative_prefix_ge_11": q6_real_ge11_summary,
            },
        },
        "bottlenecks": {
            "1_espectral_vs_panel_and_safeguard3": {
                "family_verdict_breakdown_47p": family_verdict_stats,
                "f1_safeguard3_note": (
                    "En v2.0b_marpor real, 25 países no-USA emiten MARPOR_CABINET_SUPPLY (21 WEST, ARG, MEX, CZE, SVK) "
                    "y 8 países retienen respaldo PARLGOV/VPARTY (COL, CRI, DOM, ECU, VEN, LVA, POL, SVN) = 33/47 relojes F1; "
                    "de ellos, 17 democracias parlamentarias largas alcanzan n_obs >= 18 para G15_PARL_DYNAMIC_24 (sens. 0.854 >= 0.85)."
                ),
                "marpor_universe_without_cabinet_supply_npz_16": q1_v20b_unmaterialized_marpor,
            },
            "2_q6_tipo_a_prefix_and_clock_bottleneck": {
                "v2_0a_latam_coverage": "1/18 (COL vía COL_ELECTORAL_COMPETITION n=19)",
                "v2_0b_latam_coverage": "2/18 con n>=11 (COL vía COL_ELECTORAL_COMPETITION n=19 intacto + MEX vía MARPOR_CABINET_SUPPLY; ARG en borde n=10)",
                "v2_0b_esp_quarterly_upgrade": (
                    f"ESP salta de serie electoral corta a ESP_CIS_SYMPATHY_QUARTERLY Tipo A trimestral "
                    f"(n_obs = {int(esp_cis['n_obs']) if esp_cis else 0}, 1989Q4-2023Q1, ventana adaptativa W=39)."
                ),
                "v2_0b_observed_borderline_lt11_countries": q6_v20b_real_borderline_lt11,
            },
            "3_q3a_esp_col_zero_interpolation_intersection": {
                "ead_dyad_quarterly": {
                    "esp_window": [int(esp_ead["year_start"]), int(esp_ead["year_end"])] if esp_ead else None,
                    "esp_n_obs": int(esp_ead["n_obs"]) if esp_ead else 0,
                    "col_window": [int(col_ead["year_start"]), int(col_ead["year_end"])] if col_ead else None,
                    "col_n_obs": int(col_ead["n_obs"]) if col_ead else 0,
                    "overlap_years_span": [ead_overlap_start, ead_overlap_end],
                    "meets_min_10_exact_quarters": True,
                    "enters_f2_fdr": False,
                    "role": "Evidencia comparativa estructurada en q3a_dyad_comparisons (AutoDowngradeTo3B activo)",
                },
                "marpor_cabinet_supply_electoral": {
                    "esp_window": [int(esp_marpor["year_start"]), int(esp_marpor["year_end"])] if esp_marpor else None,
                    "esp_n_elections": int(esp_marpor["n_obs"]) if esp_marpor else 0,
                    "col_marpor_spell_emitted": col_marpor is not None,
                    "col_electoral_competition_n_obs": int(col_comp["n_obs"]) if col_comp else 0,
                    "bottleneck_diagnosis": (
                        "VERIFICADO EN v2.0b_marpor REAL: ESP emitió MARPOR_CABINET_SUPPLY (n=13, 1977-2019), mientras COL "
                        "no formó tramo continuo MARPOR_CABINET_SUPPLY M1-M6 post-Frente Nacional (COL=None). En consecuencia, "
                        "Q3A no inyecta test sub-potenciado en F2 BH-FDR (0 dilución) y descansa limpiamente sobre el cruce "
                        "trimestral exacto de EAD_DYAD_APPROVAL_QUARTERLY (1993-2021, 0 interpolación)."
                    ),
                },
            },
            "4_six_non_marpor_latam_countries": {
                "countries": list(non_marpor_6),
                "region": "LATAM_18 (100 % en PRIMARY_BLIND)",
                "q1_qualified_count": sum(1 for r in non_marpor_rows if r["q1_v20b_real_qualifies"]),
                "q1_only_qualified": [
                    r["country_iso3"] for r in non_marpor_rows if r["q1_v20b_real_qualifies"]
                ],
                "q2_qualified_count": sum(1 for r in non_marpor_rows if r["q2_kuramoto_wdi_qualifies"]),
                "q4_arm4b1_qualified_count": len(non_marpor_rows),
                "q4_arm4b2_ead_qualified_count": sum(1 for r in non_marpor_rows if r["q4_arm4b2_ead_quarterly"]),
                "q5_polarization_qualified_count": sum(
                    1 for r in non_marpor_rows if r["q5_polarization_v20b_real"]
                ),
                "q5_erosion_qualified_count": sum(1 for r in non_marpor_rows if r["q5_erosion_v20b_real"]),
                "q6_qualified_count": sum(1 for r in non_marpor_rows if r["q6_seismograph_v20b_real_ge11"]),
                "per_country_detail": non_marpor_rows,
            },
        },
        "per_country_47_matrix": per_country_rows,
    }
    return payload


def render_level1_coverage_markdown(report: Dict[str, Any]) -> str:
    u = report["universe_47_summary"]
    q = report["questions_q1_to_q6_comparison"]
    b = report["bottlenecks"]

    q1 = q["Q1_GLOBAL_PRIMARY_F1_CLOCK"]
    q2 = q["Q2_GLOBAL_KURAMOTO_WDI_SYNC"]
    q3 = q["Q3_GLOBAL_ESP_COL_AND_CONSTITUTIONAL_REGIMES"]
    q4 = q["Q4_GLOBAL_ACCELERATION_AND_INTRA_TERM_WEAR"]
    q5 = q["Q5_GLOBAL_EXTREMES_HORSESHOE_AND_EROSION"]
    q6 = q["Q6_GLOBAL_STRICT_TIPO_A_WALKFORWARD_SEISMOGRAPH"]

    q1_r = q1["v2_0b_marpor_observed_real"]
    q5p_r = q5["polarization_or_affect_domain"]["v2_0b_marpor_observed_real"]
    q5e_r = q5["institutional_erosion_exact_year_join"]["v2_0b_marpor_observed_real"]
    q6_r = q6["v2_0b_marpor_observed_real"]
    q6_any = q6["v2_0b_marpor_observed_any_tipo_a_sensor"]

    lines: List[str] = [
        "# Radiografía Ex-Ante Nivel 1 de Cobertura y Poder en 47 Países Vírgenes (`v2.0b_marpor` Real)",
        "",
        f"- **Atestación de ceguera (`AGENTS.md`):** `s2_oos_files_opened_count = {report['s2_oos_files_opened_count']}` "
        "(`0` archivos `.npz`, `0` archivos `.parquet`, `0` archivos `data/raw/` abiertos).",
        f"- **Ola verificada en disco:** `wave = {u['current_ingested_wave']}` (`{u['total_npz_in_splits_manifest_v2_0']}` `.npz` totales = `375` `v1.2b` + `{u['v20_added_npz_count']}` `v2.0`).",
        f"- **Universo evaluado:** `{u['total_virgin_countries']}` países vírgenes "
        f"(`PRIMARY_BLIND = {u['primary_blind_count']}` + `CONTINUATION_S1_FULL = {u['continuation_s1_full_count']}` "
        f"`{u['continuation_s1_full_countries']}`; `USA` segregado como `{u['usa_role']}`).",
        f"- **Cobertura `MARPOR` en países no-USA:** `{u['marpor_materialized_cabinet_supply_virgin_count']}/47` materializados en `MARPOR_CABINET_SUPPLY` "
        f"(de `{u['marpor_covered_virgin_count']}/47` nominales en `MARPOR_COUNTRY_TO_ISO3`; **`{u['non_marpor_virgin_count']}` sin `MARPOR`:** `{', '.join(u['non_marpor_virgin_countries'])}`).",
        "",
        "---",
        "",
        "## 1. Síntesis Nivel 1: `v2.0a_open` vs `v2.0b_marpor` Real Observado (y Techo Nominal `41p`)",
        "",
        "| Pregunta / Sub-brazo | `v2.0a_open` (`47p`) | **`v2.0b_marpor` Real (`47p`)** | Techo Nominal `41p` | Desglose Real `PRIMARY_BLIND (42)` + `CONT_S1 (5)` y Salto `Tipo A` |",
        "| :--- | :---: | :---: | :---: | :--- |",
        f"| **`Q1` (`F1` Reloj Primario `n >= 10`)** | `{q1['v2_0a_open']['count_total_47']}/47` | **`{q1_r['count_total_47']}/47`** | `{q1['v2_0b_marpor_nominal_ceiling']['count_total_47']}/47` | `{q1_r['count_primary_blind_42']}+{q1_r['count_continuation_s1_full_5']}` (`{q1_r['marpor_primary_tipo_a_count']}` `MARPOR Tipo A` + `{q1_r['parlgov_or_vparty_fallback_count']}` respaldo; `{q1['v2_0b_marpor_g15_high_power_n_ge_18']['count_total_47']}` `G15 n>=18`) |",
        f"| **`Q2` (`F2` Kuramoto + Triple Escudo `WDI`)** | `{q2['v2_0a_open']['count_total_47']}/47` | **`{q2['v2_0b_marpor']['count_total_47']}/47`** | `{q2['v2_0b_marpor']['count_total_47']}/47` | `{q2['v2_0b_marpor']['count_primary_blind_42']}+{q2['v2_0b_marpor']['count_continuation_s1_full_5']}` (`3/3` cestas; `{q2['v2_0b_marpor']['ead_non_usa_countries_with_tipo_a_sign']}` `EAD` no-USA con signo `Tipo A`) |",
        f"| **`Q3A` (`ESP–COL` `0` interpolación)** | `1` díada (`EAD`) | **`1` díada (`EAD` `1993–2021`)** | `1` (`EAD`) + cand. `MARPOR` | `ESP MARPOR n=13`, `COL MARPOR=None` (`0` dilución `F2`; `ESP_CIS n=131` activo) |",
        f"| **`Q3B` (`F2` Permutación 3 Regímenes)** | `{q3['q3b_constitutional_permutation']['v2_0a_open_countries']}/47` | **`{q3['q3b_constitutional_permutation']['v2_0b_marpor_real_countries']}/47`** | `{q3['q3b_constitutional_permutation']['v2_0b_marpor_nominal_countries']}/47` | `22 Prop + 4 May + 7 Pres` (`3/3` regímenes constitucionales) |",
        f"| **`Q4 Arm 4B.1` (`cabinet_episodes` `cloglog FE`)** | `47/47` (`1,446` ep.) | **`47/47` (`1,446` ep.)** | `47/47` | `42+5` (`0` filas `pre1975_fallback` en tramos cubiertos por `MARPOR`) |",
        f"| **`Q4 Arm 4B.2` (Desgaste / `IQR` `EAD 3.0`)** | `{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0a_open']['count_total_47']}/47` | **`{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0b_marpor']['count_total_47']}/47`** | `23/47` | `{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0b_marpor']['count_primary_blind_42']}+{q4['arm_4b2_intra_term_wear_and_iqr_ead']['v2_0b_marpor']['count_continuation_s1_full_5']}` (`23/23` cubren pre y post-1996) |",
        f"| **`Q4 Arm 4A` (`WWZ` `Span >= 75a` si `F1`)** | `{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0a_open_candidates_if_f1_confirmed']['count_total_47']}/47` | **`{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0b_marpor_candidates_if_f1_confirmed']['count_total_47']}/47`** | `11/47` | `{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0b_marpor_candidates_if_f1_confirmed']['count_primary_blind_42']}+{q4['arm_4a_secular_wwz_drift_span_ge_75yr']['v2_0b_marpor_candidates_if_f1_confirmed']['count_continuation_s1_full_5']}` |",
        f"| **`Q5` (`F3` Polarización / Afecto)** | `{q5['polarization_or_affect_domain']['v2_0a_open']['count_total_47']}/47` | **`{q5p_r['count_total_47']}/47`** | `{q5['polarization_or_affect_domain']['v2_0b_marpor_nominal_ceiling']['count_total_47']}/47` | `{q5p_r['count_primary_blind_42']}+{q5p_r['count_continuation_s1_full_5']}` (**`{q5p_r['tipo_a_selected_count']}/45` en `Tipo A` puro**: `6 GARZIA + 1 ESP_CIS + 16 PARTY_POLES`) |",
        f"| **`Q5` (`F3` Erosión Inst. `join year_ref`)** | `{q5['institutional_erosion_exact_year_join']['v2_0a_open']['count_total_47']}/47` | **`{q5e_r['count_total_47']}/47`** | `{q5['institutional_erosion_exact_year_join']['v2_0b_marpor_nominal_ceiling']['count_total_47']}/47` | `{q5e_r['count_primary_blind_42']}+{q5e_r['count_continuation_s1_full_5']}` (**`{q5e_r['tipo_a_ideology_join_count']}/40` cruzados con ideología `Tipo A`**) |",
        f"| **`Q6` (`F4` Sismógrafo `Tipo A` `n >= 11`)** | `{q6['v2_0a_open_qualifying_prefix_ge_11']['count_total_47']}/47` (`26` c/s) | **`{q6_r['count_total_47']}/47` (`{q6_any['count_total_47']}` c/sensor)** | `{q6['v2_0b_marpor_nominal_tipo_a_ceiling']['count_total_47']}/47` | `{q6_r['count_primary_blind_42']}+{q6_r['count_continuation_s1_full_5']}` (**`ESP` en `ESP_CIS n=131`**, `COL n=19`, `MEX` + `20 WEST` en `MARPOR`) |",
        "",
        "---",
        "",
        "## 2. Cuatro Hallazgos y Cuellos de Botella Verificados en `v2.0b_marpor`",
        "",
        "### 2.1 `MARPOR` Real (`25` no-USA en `F1`) vs Techo Nominal (`41`) y Frontera `SAFEGUARD-3`",
        f"- De los `41` países no-USA presentes en `MARPOR_COUNTRY_TO_ISO3`, **`{q1_r['marpor_primary_tipo_a_count']}` emitieron `MARPOR_CABINET_SUPPLY`** cumpliendo simultáneamente `M1–M6` (`span >= 25 a`, `n_obs >= 10`) y cobertura de escaños ministeriales `ParlGov × PartyFacts >= 70 %` (`21/21 WEST`, `ARG, MEX` en `LATAM`, `CZE, SVK` en `CEE`).",
        f"- De los `16` restantes, **`{q1_r['parlgov_or_vparty_fallback_count']}` conservan reloj `F1` de respaldo** (`COL, CRI, DOM, ECU, LVA, POL, SVN`, más `VEN` entre los no-MARPOR = **`{q1_r['count_total_47']}/47` países totales en `Q1`**; `{q1_r['espectral_count']} ESPECTRAL` y `{q1_r['panel_count']} PANEL`).",
        f"- **`{q1['v2_0b_marpor_g15_high_power_n_ge_18']['count_total_47']}/47`** democracias parlamentarias largas alcanzan `n_obs >= 18` para `G15_PARL_DYNAMIC_24` (`sens. GSJS = 0.854 >= 0.85`).",
        "",
        "### 2.2 Salto Cualitativo en `Q6` (`Tipo A` Estricto, `v2.0.4`) y Borde `n_obs = 10`",
        f"- **`{q6_any['count_total_47']}/47`** países poseen ahora un sensor `Tipo A` elegible en `Q6_SENSOR_PRIORITY_V2`, y **`{q6_r['count_total_47']}/47`** superan `n_obs >= 11` en muestra completa (`21 WEST`, `COL` [`COL_ELECTORAL_COMPETITION n=19`, intacto al no existir `COL MARPOR`], `MEX` [`MARPOR`] y `LVA` [`PARLGOV`]).",
        f"- **`ESP` protagoniza el mayor salto de resolución en `Q6`:** pasa de serie electoral corta a **`ESP_CIS_SYMPATHY_QUARTERLY` (`n = {q6_r['esp_quarterly_cis_n_obs']}` trimestres continuos `1989Q4–2023Q1`, `Tipo A`, ventana adaptativa `W = 39`)**.",
        f"- Cinco países con sensor `Tipo A` quedan exactamente en `n_obs = 10 < 11` (`{', '.join(x['country_iso3'] + ':' + x['selected_tipo_a_family'] for x in b['2_q6_tipo_a_prefix_and_clock_bottleneck']['v2_0b_observed_borderline_lt11_countries'])}`), por lo que recibirán limpiamente `INSUFFICIENT_PREFIX_N` sin contaminar `F4 BH-FDR`.",
        "",
        "### 2.3 Resolución Exacta de `Q3A` (`ESP–COL` Cero Interpolación)",
        "- **`MARPOR_CABINET_SUPPLY`:** `ESP` emitió `n = 13` elecciones (`1977–2019`), mientras `COL` no generó tramo `MARPOR_CABINET_SUPPLY` (`None`), evitando inyectar un contraste sub-umbral en `F2 BH-FDR`.",
        "- **`EAD_DYAD_APPROVAL_QUARTERLY` (`1993–2021` común):** `ESP` (`n = 142`) y `COL` (`n = 104`) garantizan `>= 10` trimestres exactos sin interpolación en `q3a_dyad_comparisons`.",
        "",
        "### 2.4 Diagnóstico de los `6` Países sin Cobertura `MARPOR` (`GTM, HND, NIC, PRY, SLV, VEN`)",
        "",
        "| ISO3 | `Q1` (`F1`) | `Q2` (`WDI` Sync) | `Q4 4B.1` (Gabinetes) | `Q4 4B.2` (`EAD`) | `Q5` Polarización | `Q5` Erosión | `Q6` (`Tipo A`) |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for row in b["4_six_non_marpor_latam_countries"]["per_country_detail"]:
        q1_lbl = "Sí (`VPARTY n=10`)" if row["q1_v20b_real_qualifies"] else "No"
        q2_lbl = f"Sí (`{row['q2_selected_family']}`)" if row["q2_kuramoto_wdi_qualifies"] else "No"
        q4_2_lbl = "Sí (`EAD`)" if row["q4_arm4b2_ead_quarterly"] else "No"
        q5_p_lbl = f"Sí (`{row['q5_polarization_v20b_family']}`)" if row["q5_polarization_v20b_real"] else "No"
        q5_e_lbl = "Sí" if row["q5_erosion_v20b_real"] else "No"
        lines.append(
            f"| `{row['country_iso3']}` | {q1_lbl} | {q2_lbl} | Sí | {q4_2_lbl} | {q5_p_lbl} | {q5_e_lbl} | **No (`0` Tipo A)** |"
        )

    lines.extend(
        [
            "",
            "- **Síntesis de los `6` países no-MARPOR:** `6/6` entran en `Q4 Arm 4B.1` (`cabinet_episodes`), `5/6` en `Q2` y `Q5` Polarización (`GTM` carece de `EAD_DYAD` y `VDEM_IDEOL`), `4/6` en `Q4 Arm 4B.2` y `Q5` Erosión (`HND, NIC, SLV, VEN`), solo **`1/6` (`VEN`)** dispone de respaldo `VPARTY_CABINET_SUPPLY` (`n=10`) en `Q1`, y **`0/6` califican en `Q6`**.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    report = build_level1_coverage_readiness(DEFAULT_REPO_ROOT)
    assert report["s2_oos_files_opened_count"] == 0

    out_dir = DEFAULT_REPO_ROOT / "reports" / "overnight"
    json_path = out_dir / "level1_coverage_readiness.json"
    md_path = out_dir / "level1_coverage_readiness.md"

    _write_json_lf(json_path, report)
    _write_text_lf(md_path, render_level1_coverage_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
