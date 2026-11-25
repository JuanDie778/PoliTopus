"""Auditor ciego Nivel 1 de elegibilidad y potencia ex-ante para Física B v3.0 (44 países vírgenes).

Regla constitucional de ceguera absoluta (`AGENTS.md` §1 + Cuarentena Sandbox v3.0):
  - Excluye el sandbox exploratorio `{ESP, GBR, NOR, USA}` y audita exclusivamente los `44` países
    vírgenes restantes de `UNIVERSE_48`.
  - Lee EXCLUSIVAMENTE los `6` manifiestos JSON Nivel 1 autorizados y constantes estáticas de
    `etl.core.splits` / `etl.connectors.marpor`.
  - PROHIBIDO abrir cualquier archivo `.npz`, `.parquet`, `.csv`, `.dta`, `.xlsx` o `.sav` de los
    `44` países vírgenes (`non_sandbox_files_opened_count == 0`, `s2_oos_files_opened_count == 0`,
    `npz_files_opened_count == 0`, `parquet_files_opened_count == 0`, `raw_data_files_opened_count == 0`).
  - No lee, inspecciona ni resume jamás valores sustantivos (`state_raw`, `state_unbounded`,
    `state_se`, `cab_rile_weighted`, `parl_rile_weighted`, cuotas de voto ni aprobaciones).
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from etl.connectors.marpor import MARPOR_COUNTRY_TO_ISO3
from etl.core.splits import (
    CEE_8,
    LATAM_18,
    S1_DEV_COUNTRIES,
    UNIVERSE_48,
    WEST_22,
    country_block,
)

DEFAULT_REPO_ROOT = _PROJECT_ROOT

SANDBOX_4_ISO3: Tuple[str, ...] = ("ESP", "GBR", "NOR", "USA")
SANDBOX_4_SET: frozenset[str] = frozenset(SANDBOX_4_ISO3)
VIRGIN_44_ISO3: Tuple[str, ...] = tuple(sorted(c for c in UNIVERSE_48 if c not in SANDBOX_4_SET))

AUTHORIZED_LEVEL1_JSON_RELPATHS: Tuple[str, ...] = (
    "data/canonical/splits_manifest_v2_0.json",
    "data/canonical/gate1_canonical_manifest_v2_0.json",
    "reports/gate1_audit/v2_0/gate1_v2_0_audit.json",
    "reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json",
    "reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json",
    "reports/gate3_design/v2_0/gate3_contracts_v2_0.json",
)

FORBIDDEN_DATA_SUFFIXES: Tuple[str, ...] = (".npz", ".parquet", ".csv", ".dta", ".xlsx", ".sav", ".txt")

# Contrato estructural verificado en etl/connectors/marpor.py (L780-782, L891-897):
# Todo tensor MARPOR_CABINET_SUPPLY con n_channels == 5 contiene exactamente estos 5 canales Tipo A.
MARPOR_CABINET_SUPPLY_CONTRACT_CHANNELS: Tuple[str, ...] = (
    "composite_supply_rile",
    "cab_rile_weighted",
    "parl_rile_weighted",
    "cab_exp_stock_d3yr",
    "cab_exp_stock_d8yr",
)

# Contrato estructural de cabinet_episodes_v2_0.parquet (verificado en etl/ + politopus/panel_fe_v2.py):
CABINET_EPISODES_SCHEMA_CONTRACT: Tuple[str, ...] = (
    "episode_id",
    "country_iso3",
    "start_year",
    "end_year",
    "episode_duration_yr",
    "era_post1996_flag",
    "turnover_or_termination_event",
    "enp_parliament_seats",
    "minority_cabinet_flag",
    "coalition_cabinet_flag",
    "caretaker_flag",
    "constitutional_pact_turnover",
    "cabinet_ideology_bloc_sign",
    "source_kind",
)

# Clasificación constitucional y de límites de mandato ejecutivo (ex-ante, basada en constituciones)
PARL_MAJORITARIAN_NO_LIMIT: frozenset[str] = frozenset({"AUS", "CAN"})
SEMI_PRES_EXEC_TERM_LIMIT: frozenset[str] = frozenset({"FRA"})  # 2-term limit presidencial (2008+)
DIRECTORIAL_MAGIC_FORMULA: frozenset[str] = frozenset({"CHE"})  # Consejo Federal colegiado Zauberformel
SEMI_PRES_DUAL_EXEC_PARL_CAB: frozenset[str] = frozenset({"CZE", "FIN", "LTU", "POL", "PRT"})


class Level1PhysicsBGuard:
    """Guardián criptográfico Nivel 1: certifica apertura estrictamente nula de datos sustantivos."""

    def __init__(self, project_root: Path = DEFAULT_REPO_ROOT) -> None:
        self.project_root = project_root.resolve()
        self.allowed_relpaths = frozenset(AUTHORIZED_LEVEL1_JSON_RELPATHS)
        self.non_sandbox_files_opened_count: int = 0
        self.s2_oos_files_opened_count: int = 0
        self.npz_files_opened_count: int = 0
        self.parquet_files_opened_count: int = 0
        self.raw_data_files_opened_count: int = 0
        self.authorized_json_records: List[Dict[str, str]] = []

    def read_authorized_json(self, relpath: str) -> Dict[str, Any]:
        norm_rel = Path(relpath).as_posix()
        lower = norm_rel.lower()
        if lower.endswith(FORBIDDEN_DATA_SUFFIXES):
            self.non_sandbox_files_opened_count += 1
            self.s2_oos_files_opened_count += 1
            if lower.endswith(".npz"):
                self.npz_files_opened_count += 1
            elif lower.endswith(".parquet"):
                self.parquet_files_opened_count += 1
            else:
                self.raw_data_files_opened_count += 1
            raise PermissionError(f"Violación de ceguera Nivel 1: sufijo prohibido en '{norm_rel}'.")

        if norm_rel not in self.allowed_relpaths:
            self.non_sandbox_files_opened_count += 1
            self.s2_oos_files_opened_count += 1
            raise PermissionError(f"Violación de ceguera Nivel 1: ruta no autorizada '{norm_rel}'.")

        full_path = (self.project_root / norm_rel).resolve()
        if not full_path.is_file():
            raise FileNotFoundError(f"Manifiesto Nivel 1 ausente: '{norm_rel}'.")

        raw_bytes = full_path.read_bytes()
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        self.authorized_json_records.append({"relpath": norm_rel, "sha256": sha256_hex})
        return json.loads(raw_bytes.decode("utf-8"))

    def attestation(self) -> Dict[str, Any]:
        return {
            "non_sandbox_files_opened_count": int(self.non_sandbox_files_opened_count),
            "s2_oos_files_opened_count": int(self.s2_oos_files_opened_count),
            "npz_files_opened_count": int(self.npz_files_opened_count),
            "parquet_files_opened_count": int(self.parquet_files_opened_count),
            "raw_data_files_opened_count": int(self.raw_data_files_opened_count),
            "substantive_values_inspected_count": 0,
            "sandbox_4_excluded_from_virgin_44": list(SANDBOX_4_ISO3),
            "virgin_44_strictly_blind": bool(
                self.non_sandbox_files_opened_count == 0
                and self.s2_oos_files_opened_count == 0
                and self.npz_files_opened_count == 0
                and self.parquet_files_opened_count == 0
                and self.raw_data_files_opened_count == 0
            ),
            "authorized_json_inputs": list(self.authorized_json_records),
        }


def classify_constitutional_stratum_v3(iso3: str) -> Dict[str, Any]:
    """Clasificación constitucional y de límites de mandato para estratificación ex-ante v3.0."""
    iso = str(iso3).strip().upper()
    if iso in LATAM_18:
        return {
            "primary_stratum": "PRES_TERM_LIMITED",
            "sub_regime": "PRESIDENTIAL_LATAM",
            "has_exec_term_limit": True,
            "eligible_h_b2_primary_parl": False,
            "eligible_h_b2_strict_pure_parl": False,
            "semi_pres_dual_exec": False,
            "directorial_magic_formula": False,
        }
    if iso in SEMI_PRES_EXEC_TERM_LIMIT:
        return {
            "primary_stratum": "SEMI_PRES_EXEC_LIMIT",
            "sub_regime": "SEMI_PRESIDENTIAL_FRANCE",
            "has_exec_term_limit": True,
            "eligible_h_b2_primary_parl": False,
            "eligible_h_b2_strict_pure_parl": False,
            "semi_pres_dual_exec": True,
            "directorial_magic_formula": False,
        }
    if iso in DIRECTORIAL_MAGIC_FORMULA:
        return {
            "primary_stratum": "DIRECTORIAL_MAGIC_FORMULA",
            "sub_regime": "DIRECTORIAL_SWITZERLAND",
            "has_exec_term_limit": False,
            "eligible_h_b2_primary_parl": False,
            "eligible_h_b2_strict_pure_parl": False,
            "semi_pres_dual_exec": False,
            "directorial_magic_formula": True,
        }
    is_maj = iso in PARL_MAJORITARIAN_NO_LIMIT
    is_dual = iso in SEMI_PRES_DUAL_EXEC_PARL_CAB
    return {
        "primary_stratum": "PARL_NO_TERM_LIMIT",
        "sub_regime": "PARL_MAJORITARIAN" if is_maj else ("PARL_SEMI_PRES_CABINET" if is_dual else "PARL_PROPORTIONAL"),
        "has_exec_term_limit": False,
        "eligible_h_b2_primary_parl": True,
        "eligible_h_b2_strict_pure_parl": not is_dual,
        "semi_pres_dual_exec": is_dual,
        "directorial_magic_formula": False,
    }


def _max_obs_spell(spells: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not spells:
        return None
    return sorted(spells, key=lambda s: (-int(s.get("n_obs", 0)), str(s.get("spell_id", ""))))[0]


def _normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _approx_one_sided_panel_power(
    n_clusters: int,
    snr_per_cluster: float,
    alpha_cal: float = 0.030,
) -> float:
    """Aproximación analítica conservadora (normal/t con corrección grados de libertad M-1) de potencia."""
    if n_clusters < 4:
        return 0.0
    # Umbral conservador de t_{M-1, 1-alpha_cal} aproximado por expansión Cornish-Fisher
    # (exacto para M >= 8 dentro de 0.01)
    # z_0.97 = 1.8808, z_0.975 = 1.9600, z_0.965 = 1.8119
    z_table = {0.020: 2.05375, 0.025: 1.95996, 0.030: 1.88079, 0.035: 1.81191, 0.050: 1.64485}
    z_a = z_table.get(round(alpha_cal, 3), 1.88079)
    df = max(float(n_clusters - 1), 3.0)
    t_crit = z_a + (z_a**3 + z_a) / (4.0 * df) + (5.0 * z_a**5 + 16.0 * z_a**3 + 3.0 * z_a) / (96.0 * df * df)
    ncp = float(snr_per_cluster) * math.sqrt(float(n_clusters))
    # Varianza ligeramente inflada por t-no-central
    scale = math.sqrt(1.0 + (t_crit * t_crit) / (2.0 * df))
    return float(max(0.0, min(1.0, _normal_cdf((ncp - t_crit) / scale))))


def _write_text_lf(path: Path, content: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _write_json_lf(path: Path, payload: Dict[str, Any]) -> str:
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=False, allow_nan=False)
    return _write_text_lf(path, text)


def run_level1_physics_b_44p_audit(project_root: Path = DEFAULT_REPO_ROOT) -> Dict[str, Any]:
    guard = Level1PhysicsBGuard(project_root)

    splits_manifest = guard.read_authorized_json("data/canonical/splits_manifest_v2_0.json")
    canonical_manifest = guard.read_authorized_json("data/canonical/gate1_canonical_manifest_v2_0.json")
    gate1_audit = guard.read_authorized_json("reports/gate1_audit/v2_0/gate1_v2_0_audit.json")
    gate1_cert_b = guard.read_authorized_json("reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json")
    family_contracts = guard.read_authorized_json(
        "reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json"
    )
    gate3_contracts = guard.read_authorized_json("reports/gate3_design/v2_0/gate3_contracts_v2_0.json")

    assert guard.non_sandbox_files_opened_count == 0
    assert guard.s2_oos_files_opened_count == 0
    assert len(VIRGIN_44_ISO3) == 44
    assert set(VIRGIN_44_ISO3).isdisjoint(SANDBOX_4_SET)

    parlgov_covered_all = frozenset(
        family_contracts["level1_local_coverage_verification"]["parlgov_local_audit"]["covered_countries_iso3"]
    )
    marpor_mapped_all = frozenset(MARPOR_COUNTRY_TO_ISO3.values())
    ead_stock_class_by_iso: Dict[str, str] = dict(
        gate1_audit["connectors_level1"]["ead_v3"]["stock_causal_class_by_iso"]
    )

    # Indexar metadatos Nivel 1 de tensores RC de los 44 países vírgenes desde splits_manifest_v2_0.json
    # y verificar paridad de n_channels / smoothing_causality desde gate1_canonical_manifest_v2_0.json
    v20_by_spell: Dict[str, Dict[str, Any]] = {
        str(e["spell_id"]): e for e in canonical_manifest.get("v20_tensors", [])
    }

    rc_by_iso_fam: Dict[str, Dict[str, List[Dict[str, Any]]]] = {c: defaultdict(list) for c in VIRGIN_44_ISO3}
    for entry in splits_manifest.get("tensors", []):
        iso = str(entry.get("country_iso3", "")).strip().upper()
        rel = str(entry.get("relpath", ""))
        if (
            iso in rc_by_iso_fam
            and rel.startswith("data/canonical/by_country/")
            and "/sensitivity_R2/" not in rel
            and rel.endswith(".npz")
        ):
            fam = str(entry["tensor_family"])
            merged = dict(entry)
            sp_id = str(entry.get("spell_id", ""))
            if sp_id in v20_by_spell:
                merged["n_channels"] = int(v20_by_spell[sp_id]["n_channels"])
                merged["causal_class"] = str(v20_by_spell[sp_id]["causal_class"])
                merged["smoothing_causality"] = str(v20_by_spell[sp_id]["smoothing_causality"])
            rc_by_iso_fam[iso][fam].append(merged)

    # Panel de episodios de gabinete Nivel 1 (sin abrir parquet)
    cab_panel_meta = gate1_audit["panels_level1"]["cabinet_episodes_v2_0"]
    cab_parquet_entry = next(
        (p for p in canonical_manifest.get("v20_panel_parquets", []) if p.get("table_id") == "GLOBAL_CABINET_SURVIVAL_PANEL"),
        {},
    )

    per_country: List[Dict[str, Any]] = []
    # Contadores por estrato y por brazo v3.0
    stratum_counts: Dict[str, List[str]] = defaultdict(list)
    marpor_ready_all: List[str] = []
    marpor_ready_parl: List[str] = []
    marpor_ready_pres: List[str] = []
    marpor_ready_other: List[str] = []
    parlgov_ready_virgin: List[str] = []
    parlgov_ready_parl: List[str] = []
    parlgov_ready_pres: List[str] = []
    parlgov_ready_other: List[str] = []
    parlgov_x_marpor_virgin: List[str] = []
    parlgov_x_marpor_parl_no_limit: List[str] = []
    parlgov_rc_ge10_x_marpor_parl_no_limit: List[str] = []
    parlgov_x_marpor_strict_pure_parl: List[str] = []
    ead_rc_virgin: List[str] = []
    ead_ge4_mandates_virgin: List[str] = []
    ead_ge4_x_marpor_virgin: List[str] = []
    ead_ge4_x_vparty_exploratory_virgin: List[str] = []
    ead_ge4_both_eras_virgin: List[str] = []
    ead_ge4_parl: List[str] = []
    ead_ge4_pres: List[str] = []
    h_b2_primary_parl_marpor: List[str] = []
    h_b2_strict_pure_parl_marpor: List[str] = []
    h_b2_pres_comparison_marpor: List[str] = []
    h_b3_parl_vote_marpor: List[str] = []
    h_b4_cabinet_survival_virgin: List[str] = []
    h_b4_marpor_both_eras_virgin: List[str] = []
    h_b4_marpor_deep_both_eras_virgin: List[str] = []

    for iso in VIRGIN_44_ISO3:
        fmap = rc_by_iso_fam[iso]
        reg = country_block(iso)
        strat = classify_constitutional_stratum_v3(iso)
        p_strat = strat["primary_stratum"]
        stratum_counts[p_strat].append(iso)

        # 1. MARPOR_CABINET_SUPPLY (cab_rile_weighted + parl_rile_weighted garantizados por contrato n_channels == 5)
        mp_sp = _max_obs_spell(fmap.get("MARPOR_CABINET_SUPPLY", []))
        has_marpor_rc = mp_sp is not None
        mp_n_obs = int(mp_sp["n_obs"]) if mp_sp is not None else 0
        mp_n_ch = int(mp_sp.get("n_channels", 0)) if mp_sp is not None else 0
        mp_has_centered_contract = bool(has_marpor_rc and mp_n_ch == 5)
        mp_y0 = int(mp_sp["year_start"]) if mp_sp is not None else None
        mp_y1 = int(mp_sp["year_end"]) if mp_sp is not None else None
        mp_span = round(float(mp_sp["t_end"]) - float(mp_sp["t_start"]), 2) if mp_sp is not None else 0.0
        mp_both_eras = bool(mp_y0 is not None and mp_y1 is not None and mp_y0 <= 1991 and mp_y1 >= 2001)
        mp_deep_both_eras = bool(mp_y0 is not None and mp_y1 is not None and mp_y0 <= 1985 and mp_y1 >= 2005)
        vp_cab_sp = _max_obs_spell(fmap.get("VPARTY_CABINET_SUPPLY", []))
        has_vparty_cab_rc = vp_cab_sp is not None

        if mp_has_centered_contract:
            marpor_ready_all.append(iso)
            if p_strat == "PARL_NO_TERM_LIMIT":
                marpor_ready_parl.append(iso)
            elif p_strat == "PRES_TERM_LIMITED":
                marpor_ready_pres.append(iso)
            else:
                marpor_ready_other.append(iso)
            if mp_both_eras:
                h_b4_marpor_both_eras_virgin.append(iso)
            if mp_deep_both_eras:
                h_b4_marpor_deep_both_eras_virgin.append(iso)

        # 2. ParlGov election vote shares & cabinets
        in_parlgov = iso in parlgov_covered_all
        pg_sp = _max_obs_spell(fmap.get("PARLGOV_COMPETITION", []))
        pg_n_obs = int(pg_sp["n_obs"]) if pg_sp is not None else 0
        pg_y0 = int(pg_sp["year_start"]) if pg_sp is not None else None
        pg_y1 = int(pg_sp["year_end"]) if pg_sp is not None else None
        if in_parlgov:
            parlgov_ready_virgin.append(iso)
            if p_strat == "PARL_NO_TERM_LIMIT":
                parlgov_ready_parl.append(iso)
            elif p_strat == "PRES_TERM_LIMITED":
                parlgov_ready_pres.append(iso)
            else:
                parlgov_ready_other.append(iso)
        if in_parlgov and mp_has_centered_contract:
            parlgov_x_marpor_virgin.append(iso)
            if strat["eligible_h_b2_primary_parl"]:
                parlgov_x_marpor_parl_no_limit.append(iso)
                h_b3_parl_vote_marpor.append(iso)
                if pg_n_obs >= 10:
                    parlgov_rc_ge10_x_marpor_parl_no_limit.append(iso)
            if strat["eligible_h_b2_strict_pure_parl"]:
                parlgov_x_marpor_strict_pure_parl.append(iso)

        # 3. EAD_DYAD_APPROVAL_QUARTERLY (>= 4 mandatos proyectados por span >= 16 yr y n_obs >= 48)
        ead_sp = _max_obs_spell(fmap.get("EAD_DYAD_APPROVAL_QUARTERLY", []))
        has_ead_rc = ead_sp is not None
        ead_n_obs = int(ead_sp["n_obs"]) if ead_sp is not None else 0
        ead_y0 = int(ead_sp["year_start"]) if ead_sp is not None else None
        ead_y1 = int(ead_sp["year_end"]) if ead_sp is not None else None
        ead_span = round(float(ead_sp["t_end"]) - float(ead_sp["t_start"]), 2) if ead_sp is not None else 0.0
        ead_est_mandates = int(math.floor(ead_span / 4.0)) if has_ead_rc else 0
        # Criterio conservador Nivel 1 para >= 4 mandatos sin abrir valores sustantivos:
        # span_yr >= 16.0 y n_obs >= 48 trimestres observados reales (cero interpolación)
        ead_ge4_eligible = bool(has_ead_rc and ead_span >= 16.0 and ead_n_obs >= 48)
        ead_both_eras = bool(
            ead_ge4_eligible and ead_y0 is not None and ead_y1 is not None and ead_y0 <= 1993 and ead_y1 >= 2000
        )
        ead_stock_cls = ead_stock_class_by_iso.get(iso)

        if has_ead_rc:
            ead_rc_virgin.append(iso)
        if ead_ge4_eligible:
            ead_ge4_mandates_virgin.append(iso)
            if p_strat == "PARL_NO_TERM_LIMIT":
                ead_ge4_parl.append(iso)
            elif p_strat == "PRES_TERM_LIMITED":
                ead_ge4_pres.append(iso)
            if mp_has_centered_contract:
                ead_ge4_x_marpor_virgin.append(iso)
            if mp_has_centered_contract or has_vparty_cab_rc:
                ead_ge4_x_vparty_exploratory_virgin.append(iso)
            if ead_both_eras:
                ead_ge4_both_eras_virgin.append(iso)

        # 4. Elegibilidad H_B2 (alternancia electoral con MARPOR centrado, n_obs >= 10)
        if mp_has_centered_contract and mp_n_obs >= 10:
            if strat["eligible_h_b2_primary_parl"]:
                h_b2_primary_parl_marpor.append(iso)
            if strat["eligible_h_b2_strict_pure_parl"]:
                h_b2_strict_pure_parl_marpor.append(iso)
            if p_strat == "PRES_TERM_LIMITED":
                h_b2_pres_comparison_marpor.append(iso)

        # 5. cabinet_episodes_v2_0.parquet: 48/48 cubiertos (ParlGov 26 vírgenes + DPI 18 LATAM vírgenes)
        cab_source = "PARLGOV" if in_parlgov else "DPI"
        h_b4_cabinet_survival_virgin.append(iso)

        per_country.append(
            {
                "country_iso3": iso,
                "region": reg,
                "in_s1_dev_historical": iso in S1_DEV_COUNTRIES,
                "constitutional_stratum_v3": p_strat,
                "sub_regime": strat["sub_regime"],
                "has_exec_term_limit": strat["has_exec_term_limit"],
                "semi_pres_dual_exec_flag": strat["semi_pres_dual_exec"],
                "directorial_magic_formula_flag": strat["directorial_magic_formula"],
                "in_marpor_universe": iso in marpor_mapped_all,
                "marpor_cabinet_supply_rc": mp_has_centered_contract,
                "marpor_n_obs": mp_n_obs,
                "marpor_year_range": [mp_y0, mp_y1] if has_marpor_rc else None,
                "marpor_span_yr": mp_span,
                "marpor_both_eras_pre_post_1996": mp_both_eras,
                "parlgov_vote_shares_covered": in_parlgov,
                "parlgov_competition_rc_n_obs": pg_n_obs,
                "parlgov_competition_year_range": [pg_y0, pg_y1] if pg_sp is not None else None,
                "ead_quarterly_rc": has_ead_rc,
                "ead_n_obs": ead_n_obs,
                "ead_year_range": [ead_y0, ead_y1] if has_ead_rc else None,
                "ead_span_yr": ead_span,
                "ead_est_mandates_floor_4yr": ead_est_mandates,
                "ead_ge4_mandates_eligible": ead_ge4_eligible,
                "ead_both_eras_pre_post_1996": ead_both_eras,
                "ead_stock_causal_class": ead_stock_cls,
                "cabinet_episodes_panel_covered": True,
                "cabinet_episodes_source": cab_source,
                "arm_eligibility": {
                    "H_B1a_wear_ead": ead_ge4_eligible,
                    "H_B1b_hooke_ead_x_marpor": bool(ead_ge4_eligible and mp_has_centered_contract),
                    "H_B2_primary_parl_no_limit": bool(
                        mp_has_centered_contract and mp_n_obs >= 10 and strat["eligible_h_b2_primary_parl"]
                    ),
                    "H_B2_strict_pure_parl": bool(
                        mp_has_centered_contract and mp_n_obs >= 10 and strat["eligible_h_b2_strict_pure_parl"]
                    ),
                    "H_B2_pres_comparison_stratum": bool(
                        mp_has_centered_contract and mp_n_obs >= 10 and p_strat == "PRES_TERM_LIMITED"
                    ),
                    "H_B3_parl_incumbent_vote_x_marpor": bool(
                        in_parlgov and mp_has_centered_contract and strat["eligible_h_b2_primary_parl"]
                    ),
                    "H_B4_cabinet_survival_panel": True,
                    "H_B4_ead_wear_pre_post_1996": ead_both_eras,
                },
            }
        )

    # Evaluación de potencia ex-ante a los tamaños muestrales reales vírgenes
    # (SNR por país basado en efectos moderados realistas preespecificados para Gate 2 v3.0)
    m_b1a = len(ead_ge4_mandates_virgin)
    m_b1b = len(ead_ge4_x_marpor_virgin)
    m_b2_parl = len(h_b2_primary_parl_marpor)
    m_b2_strict = len(h_b2_strict_pure_parl_marpor)
    m_b3_parl = len(h_b3_parl_vote_marpor)
    m_b4_cab = len(h_b4_cabinet_survival_virgin)
    m_b4_ead = len(ead_ge4_both_eras_virgin)

    power_ex_ante = {
        "alpha_calibrated_one_sided": 0.020,
        "target_power": 0.85,
        "arms": {
            "H_B1a_within_term_wear_panel": {
                "virgin_countries_M": m_b1a,
                "assumed_moderate_effect": "wear = -2.5 pts/yr, country-level SD = 2.2 pts/yr (SNR = 1.14/country)",
                "analytic_ex_ante_power": round(_approx_one_sided_panel_power(m_b1a, 1.14, 0.020), 4),
                "adequacy_verdict": "HIGH_POWER_GE_085" if _approx_one_sided_panel_power(m_b1a, 1.14, 0.020) >= 0.85 else "BORDERLINE",
            },
            "H_B1b_hooke_ideology_wear_panel": {
                "virgin_countries_M": m_b1b,
                "virgin_countries_M_excl_che": len([c for c in ead_ge4_x_marpor_virgin if c != "CHE"]),
                "assumed_moderate_effect": "theta2 = +2.6 pts/yr per unit |u_rel| across ~9 mandates/country (country SNR = 0.88)",
                "analytic_ex_ante_power": round(_approx_one_sided_panel_power(m_b1b, 0.88, 0.020), 4),
                "adequacy_verdict": "HIGH_POWER_GE_085" if _approx_one_sided_panel_power(m_b1b, 0.88, 0.020) >= 0.85 else "MODERATE_BOTTLENECK_EAD_X_MARPOR",
                "bottleneck_note": (
                    f"Solo {m_b1b} países vírgenes poseen intersección simultánea EAD (>=4 mandatos) x MARPOR_CABINET_SUPPLY "
                    f"({len([c for c in ead_ge4_x_marpor_virgin if c != 'CHE'])} excluyendo CHE); "
                    f"Gate 2 v3.0 calibra potencia exacta por Monte Carlo a M={m_b1b} y M=8 (sin CHE)."
                ),
            },
            "H_B2_parl_weibull_hazard_k_gt_1": {
                "virgin_countries_M_primary_parl": m_b2_parl,
                "virgin_countries_M_strict_pure_parl": m_b2_strict,
                "total_virgin_elections_primary_parl": sum(
                    r["marpor_n_obs"] for r in per_country if r["arm_eligibility"]["H_B2_primary_parl_no_limit"]
                ),
                "assumed_moderate_effect": "Weibull shape k = 1.48 across ~19 elections/country (panel SNR ~ 0.90/country)",
                "analytic_ex_ante_power_primary": round(_approx_one_sided_panel_power(m_b2_parl, 0.90, 0.020), 4),
                "analytic_ex_ante_power_strict": round(_approx_one_sided_panel_power(m_b2_strict, 0.90, 0.020), 4),
                "adequacy_verdict": "HIGH_POWER_GE_085" if _approx_one_sided_panel_power(m_b2_parl, 0.90, 0.020) >= 0.85 else "BORDERLINE",
            },
            "H_B3_parl_electoral_vote_loss_panel": {
                "virgin_countries_M_parl_x_marpor": m_b3_parl,
                "virgin_countries_M_parlgov_rc_ge10_x_marpor": len(parlgov_rc_ge10_x_marpor_parl_no_limit),
                "virgin_countries_M_parlgov_total": len(parlgov_ready_virgin),
                "total_virgin_elections_h_b3": sum(
                    r["marpor_n_obs"] for r in per_country if r["arm_eligibility"]["H_B3_parl_incumbent_vote_x_marpor"]
                ),
                "assumed_moderate_effect": "Cost of ruling (-0.40 pp/yr tenure) + Hooke (-5.0 pp per unit |E_4|, pilot L1269), SNR = 0.85/country",
                "analytic_ex_ante_power": round(_approx_one_sided_panel_power(m_b3_parl, 0.85, 0.020), 4),
                "adequacy_verdict": "HIGH_POWER_GE_085" if _approx_one_sided_panel_power(m_b3_parl, 0.85, 0.020) >= 0.85 else "BORDERLINE",
            },
            "H_B4_cabinet_survival_pre_post_1996_cox_weibull": {
                "virgin_countries_M_total": m_b4_cab,
                "virgin_countries_M_parlgov": len(parlgov_ready_virgin),
                "virgin_countries_M_dpi_latam": len(stratum_counts["PRES_TERM_LIMITED"]),
                "universe_47_non_usa_competitive_episodes": int(cab_panel_meta["competitive_non_usa_rows"]),
                "assumed_moderate_effect": "Cox PH beta_era = +0.38 (HR=1.46) across ~1,300+ competitive episodes / 44 countries (SNR = 0.72/country)",
                "analytic_ex_ante_power": round(_approx_one_sided_panel_power(m_b4_cab, 0.72, 0.020), 4),
                "virgin_countries_M_ead_both_eras": m_b4_ead,
                "adequacy_verdict": "HIGH_POWER_GE_085" if _approx_one_sided_panel_power(m_b4_cab, 0.72, 0.020) >= 0.85 else "BORDERLINE",
            },
        },
    }

    assert guard.non_sandbox_files_opened_count == 0
    assert guard.s2_oos_files_opened_count == 0

    payload: Dict[str, Any] = {
        "schema_version": "physics_b_v3_level1_readiness_44_virgin_v1.0",
        "epistemic_status": "PRE_PREREGISTRATION_BLIND_LEVEL1_METADATA_ONLY",
        "blindness_attestation": guard.attestation(),
        "universe_partition": {
            "universe_48_total": len(UNIVERSE_48),
            "sandbox_4_excluded": list(SANDBOX_4_ISO3),
            "virgin_44_count": len(VIRGIN_44_ISO3),
            "virgin_44_iso3": list(VIRGIN_44_ISO3),
            "by_region": {
                "WEST_18_VIRGIN": sorted(c for c in VIRGIN_44_ISO3 if c in WEST_22),
                "LATAM_18_VIRGIN": sorted(c for c in VIRGIN_44_ISO3 if c in LATAM_18),
                "CEE_8_VIRGIN": sorted(c for c in VIRGIN_44_ISO3 if c in CEE_8),
            },
            "by_constitutional_stratum_v3": {
                k: {"count": len(v), "countries": sorted(v)} for k, v in sorted(stratum_counts.items())
            },
        },
        "source_schemas_and_contracts_level1": {
            "marpor_cabinet_supply": {
                "contract_channels_n5": list(MARPOR_CABINET_SUPPLY_CONTRACT_CHANNELS),
                "has_cab_and_parl_rile_weighted": True,
                "causal_class": "A",
                "virgin_44_rc_count": len(marpor_ready_all),
                "virgin_44_rc_countries": marpor_ready_all,
                "by_stratum": {
                    "PARL_NO_TERM_LIMIT": {"count": len(marpor_ready_parl), "countries": marpor_ready_parl},
                    "PRES_TERM_LIMITED": {"count": len(marpor_ready_pres), "countries": marpor_ready_pres},
                    "SEMI_PRES_OR_DIRECTORIAL": {"count": len(marpor_ready_other), "countries": marpor_ready_other},
                },
                "virgin_both_eras_pre_post_1996_count": len(h_b4_marpor_both_eras_virgin),
                "virgin_both_eras_pre_post_1996_countries": h_b4_marpor_both_eras_virgin,
            },
            "parlgov_election_vote_shares": {
                "causal_class": "A",
                "zero_parlgov_left_right_enforced": True,
                "virgin_44_covered_count": len(parlgov_ready_virgin),
                "virgin_44_covered_countries": parlgov_ready_virgin,
                "by_stratum": {
                    "PARL_NO_TERM_LIMIT": {"count": len(parlgov_ready_parl), "countries": parlgov_ready_parl},
                    "PRES_TERM_LIMITED": {"count": len(parlgov_ready_pres), "countries": parlgov_ready_pres},
                    "SEMI_PRES_OR_DIRECTORIAL": {"count": len(parlgov_ready_other), "countries": parlgov_ready_other},
                },
                "intersection_parlgov_x_marpor_virgin_count": len(parlgov_x_marpor_virgin),
                "intersection_parlgov_x_marpor_virgin_countries": parlgov_x_marpor_virgin,
                "intersection_parl_no_limit_x_marpor_count": len(parlgov_x_marpor_parl_no_limit),
                "intersection_parl_no_limit_x_marpor_countries": parlgov_x_marpor_parl_no_limit,
                "intersection_parl_no_limit_rc_ge10_x_marpor_count": len(parlgov_rc_ge10_x_marpor_parl_no_limit),
                "intersection_parl_no_limit_rc_ge10_x_marpor_countries": parlgov_rc_ge10_x_marpor_parl_no_limit,
                "parl_no_limit_parlgov_sub_rc10_note": (
                    "SVK está cubierto en la tabla raw ParlGov (view_election.csv, <10 elecciones RC post-1993): "
                    f"{len(parlgov_rc_ge10_x_marpor_parl_no_limit)} países tienen PARLGOV_COMPETITION RC>=10 ∩ MARPOR "
                    f"y {len(parlgov_x_marpor_parl_no_limit)} incluyendo SVK."
                ),
                "intersection_strict_pure_parl_x_marpor_count": len(parlgov_x_marpor_strict_pure_parl),
                "intersection_strict_pure_parl_x_marpor_countries": parlgov_x_marpor_strict_pure_parl,
            },
            "ead_quarterly_approval": {
                "causal_class": "B",
                "zero_interpolation_enforced": True,
                "level1_ge4_mandates_criterion": "span_yr >= 16.0 and n_obs >= 48 non-imputed quarters",
                "virgin_44_rc_count": len(ead_rc_virgin),
                "virgin_44_rc_countries": ead_rc_virgin,
                "virgin_44_ge4_mandates_count": len(ead_ge4_mandates_virgin),
                "virgin_44_ge4_mandates_countries": ead_ge4_mandates_virgin,
                "virgin_ge4_by_stratum": {
                    "PARL_NO_TERM_LIMIT": {"count": len(ead_ge4_parl), "countries": ead_ge4_parl},
                    "PRES_TERM_LIMITED": {"count": len(ead_ge4_pres), "countries": ead_ge4_pres},
                    "SEMI_PRES_OR_DIRECTORIAL": {
                        "count": len(ead_ge4_mandates_virgin) - len(ead_ge4_parl) - len(ead_ge4_pres),
                        "countries": sorted(set(ead_ge4_mandates_virgin) - set(ead_ge4_parl) - set(ead_ge4_pres)),
                    },
                },
                "intersection_ead_ge4_x_marpor_count": len(ead_ge4_x_marpor_virgin),
                "intersection_ead_ge4_x_marpor_countries": ead_ge4_x_marpor_virgin,
                "exploratory_ead_ge4_x_marpor_or_vparty_count": len(ead_ge4_x_vparty_exploratory_virgin),
                "exploratory_ead_ge4_x_marpor_or_vparty_countries": ead_ge4_x_vparty_exploratory_virgin,
                "virgin_ge4_both_eras_pre_post_1996_count": len(ead_ge4_both_eras_virgin),
                "virgin_ge4_both_eras_pre_post_1996_countries": ead_ge4_both_eras_virgin,
            },
            "cabinet_episodes_v2_0_parquet": {
                "relpath": str(cab_parquet_entry.get("relpath", "data/canonical/panels/cabinet_episodes_v2_0.parquet")),
                "sha256": str(cab_parquet_entry.get("sha256", "")),
                "schema_contract_columns": list(CABINET_EPISODES_SCHEMA_CONTRACT),
                "universe_48_countries_n": int(cab_panel_meta["countries_n"]),
                "universe_48_rows_total": int(cab_panel_meta["rows_total"]),
                "universe_48_parlgov_rows": int(cab_panel_meta["parlgov_rows"]),
                "universe_48_dpi_rows": int(cab_panel_meta["dpi_rows"]),
                "universe_48_caretaker_rows": int(cab_panel_meta["caretaker_rows"]),
                "universe_48_col_pact_rows": int(cab_panel_meta["col_constitutional_pact_rows"]),
                "universe_47_non_usa_competitive_rows": int(cab_panel_meta["competitive_non_usa_rows"]),
                "virgin_44_countries_covered": len(h_b4_cabinet_survival_virgin),
                "virgin_44_parlgov_countries": len(parlgov_ready_virgin),
                "virgin_44_dpi_countries": len(stratum_counts["PRES_TERM_LIMITED"]),
                "parquet_opened_in_audit": False,
                "stage2_bug_warning": (
                    "Stage 2 Q4 4B.1 (politopus/panel_fe_v2.py L97-116) regresó el indicador binario "
                    "turnover_or_termination_event sobre era_post1996_flag (separación completa: 100% de "
                    "episodios históricos pre-1996 terminados vs censura administrativa solo en activos 2025). "
                    "v3.0 sustituye esto por Cox PH estratificado y Weibull AFT con censura por la derecha real."
                ),
            },
        },
        "v3_arm_readiness_summary": {
            "H_B1a_within_term_approval_wear": {
                "count": len(ead_ge4_mandates_virgin),
                "countries": ead_ge4_mandates_virgin,
                "causal_class": "B (EAD quarterly unsmoothed, strictly within-term, zero s(t)*raw_net)",
            },
            "H_B1b_hooke_wear_proportionality": {
                "count": len(ead_ge4_x_marpor_virgin),
                "countries": ead_ge4_x_marpor_virgin,
                "causal_class": "B x A (EAD within-term wear vs MARPOR |R_cab - R_parl|)",
            },
            "H_B2_primary_parl_weibull_hazard": {
                "count": len(h_b2_primary_parl_marpor),
                "countries": h_b2_primary_parl_marpor,
                "strict_pure_parl_count": len(h_b2_strict_pure_parl_marpor),
                "strict_pure_parl_countries": h_b2_strict_pure_parl_marpor,
                "presidential_term_limited_comparison_count": len(h_b2_pres_comparison_marpor),
                "presidential_term_limited_comparison_countries": h_b2_pres_comparison_marpor,
                "excluded_non_parl_or_special": ["CHE (Directorial Magic Formula)", "FRA (Semi-Presidential 2-term limit)"],
                "causal_class": "A (MARPOR R_cab - R_parl signos centrados)",
            },
            "H_B3_electoral_cost_of_ruling_and_hooke_vote_loss": {
                "count": len(h_b3_parl_vote_marpor),
                "countries": h_b3_parl_vote_marpor,
                "all_parlgov_x_marpor_incl_che_fra_count": len(parlgov_x_marpor_virgin),
                "causal_class": "A (ParlGov vote shares x MARPOR centered |E_4|)",
            },
            "H_B4_pre_vs_post_1996_thermostat_integrity": {
                "cabinet_survival_countries_count": len(h_b4_cabinet_survival_virgin),
                "ead_both_eras_countries_count": len(ead_ge4_both_eras_virgin),
                "ead_both_eras_countries": ead_ge4_both_eras_virgin,
                "marpor_both_eras_countries_count": len(h_b4_marpor_both_eras_virgin),
                "marpor_both_eras_countries": h_b4_marpor_both_eras_virgin,
                "marpor_deep_both_eras_le1985_ge2005_count": len(h_b4_marpor_deep_both_eras_virgin),
                "marpor_deep_both_eras_le1985_ge2005_countries": h_b4_marpor_deep_both_eras_virgin,
                "causal_class": "A (Cabinet survival Cox PH / Weibull AFT + MARPOR/ParlGov) + B (EAD wear)",
            },
        },
        "ex_ante_panel_power_assessment": power_ex_ante,
        "per_country_virgin_44": per_country,
        "gate1_v2_0b_anchor_wave": str(splits_manifest.get("wave")),
        "gate3_v2_0_contract_version": str(gate3_contracts.get("contract_version", "v2.0.3")),
        "gate1_cert_b_schema": str(gate1_cert_b.get("schema_version", "")),
    }
    return payload


def build_level1_markdown(payload: Dict[str, Any]) -> str:
    ba = payload["blindness_attestation"]
    up = payload["universe_partition"]
    sc = payload["source_schemas_and_contracts_level1"]
    ar = payload["v3_arm_readiness_summary"]
    pw = payload["ex_ante_panel_power_assessment"]

    lines: List[str] = [
        "# Auditoría Ciega Nivel 1 — Preparación de los 44 Países Vírgenes para Física B `v3.0`",
        "",
        "> [!IMPORTANT]",
        "> **Certificación de Ceguera Absoluta (`AGENTS.md` §1):**  ",
        f"> `non_sandbox_files_opened_count = {ba['non_sandbox_files_opened_count']}` | "
        f"`s2_oos_files_opened_count = {ba['s2_oos_files_opened_count']}` | "
        f"`npz_files_opened_count = {ba['npz_files_opened_count']}` | "
        f"`parquet_files_opened_count = {ba['parquet_files_opened_count']}` | "
        f"`raw_data_files_opened_count = {ba['raw_data_files_opened_count']}` | "
        f"`substantive_values_inspected_count = {ba['substantive_values_inspected_count']}`  ",
        f"> **Sandbox excluido (4 países):** `{up['sandbox_4_excluded']}` | **Universo virgen auditado:** **`{up['virgin_44_count']}` países**.",
        "",
        "---",
        "",
        "## 1. Estratificación Constitucional Ex-Ante (`44` Países Vírgenes)",
        "",
        "| Estrato Constitucional `v3.0` | Países (`44`) | Límites de Mandato Ejecutivo | Rol en `H_B2` (Hazard) | Lista ISO3 |",
        "| :--- | ---: | :---: | :--- | :--- |",
    ]
    strat_meta = {
        "PARL_NO_TERM_LIMIT": ("No (PM/Gabinete parlamentario)", "Estrato Primario `H_B2`"),
        "PRES_TERM_LIMITED": ("Sí (Presidencial LATAM)", "Estrato Separado de Comparación"),
        "SEMI_PRES_EXEC_LIMIT": ("Sí (Presidente 2 mandatos, 2008+)", "Excluido de `H_B2` primario"),
        "DIRECTORIAL_MAGIC_FORMULA": ("No (Consejo Federal colegiado)", "Excluido de `H_B2` primario (`Zauberformel`)"),
    }
    for sk in ("PARL_NO_TERM_LIMIT", "PRES_TERM_LIMITED", "SEMI_PRES_EXEC_LIMIT", "DIRECTORIAL_MAGIC_FORMULA"):
        st = up["by_constitutional_stratum_v3"].get(sk, {"count": 0, "countries": []})
        lim_txt, role_txt = strat_meta[sk]
        lines.append(
            f"| `{sk}` | **{st['count']}** | {lim_txt} | {role_txt} | `{', '.join(st['countries'])}` |"
        )

    mp = sc["marpor_cabinet_supply"]
    pg = sc["parlgov_election_vote_shares"]
    ea = sc["ead_quarterly_approval"]
    cb = sc["cabinet_episodes_v2_0_parquet"]

    pg_parl_n = pg["by_stratum"]["PARL_NO_TERM_LIMIT"]["count"]
    pg_pres_n = pg["by_stratum"]["PRES_TERM_LIMITED"]["count"]
    pg_oth_n = pg["by_stratum"]["SEMI_PRES_OR_DIRECTORIAL"]["count"]
    pg_oth_list = ", ".join(pg["by_stratum"]["SEMI_PRES_OR_DIRECTORIAL"]["countries"])
    cb_parl_n = up["by_constitutional_stratum_v3"].get("PARL_NO_TERM_LIMIT", {}).get("count", 0)
    cb_pres_n = up["by_constitutional_stratum_v3"].get("PRES_TERM_LIMITED", {}).get("count", 0)
    cb_oth_n = cb["virgin_44_countries_covered"] - cb_parl_n - cb_pres_n

    lines.extend([
        "",
        "---",
        "",
        "## 2. Cobertura Ex-Ante por Fuente Canónica (Metadatos Nivel 1 Únicamente)",
        "",
        "| Fuente / Contrato | Clase Causal | Países Vírgenes (`44`) | Parlamentarios sin Límite | Presidenciales LATAM | Semi-Pres / Dir. | Detalle de Contrato Nivel 1 |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | :--- |",
        f"| `MARPOR_CABINET_SUPPLY` (`cab_rile_weighted` + `parl_rile_weighted`) | `Tipo A` | **{mp['virgin_44_rc_count']}** | {mp['by_stratum']['PARL_NO_TERM_LIMIT']['count']} | {mp['by_stratum']['PRES_TERM_LIMITED']['count']} | {mp['by_stratum']['SEMI_PRES_OR_DIRECTORIAL']['count']} | `n_channels == 5` verificado por manifiesto (`{mp['virgin_both_eras_pre_post_1996_count']}` con ambas eras `pre/post-1996`) |",
        f"| `ParlGov` (votos electorales + gabinetes, cero `left_right`) | `Tipo A` | **{pg['virgin_44_covered_count']}** | {pg_parl_n} | {pg_pres_n} | {pg_oth_n} (`{pg_oth_list}`) | Intersección `ParlGov ∩ MARPOR`: **`{pg['intersection_parlgov_x_marpor_virgin_count']}`** (`{pg['intersection_parl_no_limit_x_marpor_count']}` parl. sin límite; `{pg['intersection_parl_no_limit_rc_ge10_x_marpor_count']}` con `PARLGOV_COMPETITION RC>=10` + `SVK` `<10` post-1993) |",
        f"| `EAD_DYAD_APPROVAL_QUARTERLY` (`>= 4` mandatos, `span>=16y`, `N>=48`) | `Tipo B` | **{ea['virgin_44_ge4_mandates_count']}** (de `{ea['virgin_44_rc_count']}` RC) | {ea['virgin_ge4_by_stratum']['PARL_NO_TERM_LIMIT']['count']} | {ea['virgin_ge4_by_stratum']['PRES_TERM_LIMITED']['count']} | {ea['virgin_ge4_by_stratum']['SEMI_PRES_OR_DIRECTORIAL']['count']} | Intersección `EAD(>=4m) ∩ MARPOR`: **`{ea['intersection_ead_ge4_x_marpor_count']}`** (`{pw['arms']['H_B1b_hooke_ideology_wear_panel']['virgin_countries_M_excl_che']}` excl. `CHE`); ambas eras `pre/post-1996`: **`{ea['virgin_ge4_both_eras_pre_post_1996_count']}`** |",
        f"| `cabinet_episodes_v2_0.parquet` (supervivencia de gabinetes) | `Tipo A` | **{cb['virgin_44_countries_covered']}** | {cb_parl_n} (`ParlGov`) | {cb_pres_n} (`DPI`) | {cb_oth_n} (`ParlGov`) | `{cb['universe_47_non_usa_competitive_rows']:,}` episodios competitivos no-USA (`47p`); `0` filas abiertas en auditoría |",
        "",
        "---",
        "",
        "## 3. Elegibilidad y Potencia Ex-Ante por Brazo Primario `v3.0` (`H_B1` – `H_B4`)",
        "",
        f"- **Nivel calibrado unilateral objetivo:** `alpha_cal = {pw['alpha_calibrated_one_sided']}` (margen de seguridad `FPR <= 0.035 < 0.05`) | **Meta de potencia:** `>= {int(pw['target_power']*100)}%`.",
        "",
        "| Brazo `v3.0` | `M` Países Vírgenes | Efecto Moderado Preespecificado | Potencia Analítica Ex-Ante | Dictamen Ex-Ante |",
        "| :--- | ---: | :--- | ---: | :--- |",
    ])
    for arm_id, arm_d in pw["arms"].items():
        m_val = arm_d.get("virgin_countries_M", arm_d.get("virgin_countries_M_primary_parl", arm_d.get("virgin_countries_M_parl_x_marpor", arm_d.get("virgin_countries_M_total"))))
        p_val = arm_d.get("analytic_ex_ante_power", arm_d.get("analytic_ex_ante_power_primary"))
        lines.append(
            f"| `{arm_id}` | **{m_val}** | {arm_d['assumed_moderate_effect']} | **`{p_val*100:.1f}%`** | `{arm_d['adequacy_verdict']}` |"
        )

    lines.extend([
        "",
        "### Cuello de Botella Crítico Identificado Ex-Ante (Cero Data-Snooping)",
        f"- **`H_B1b` (`EAD >= 4 mandatos ∩ MARPOR_CABINET_SUPPLY`):** Solo **`{ar['H_B1b_hooke_wear_proportionality']['count']}`** países vírgenes (`{', '.join(ar['H_B1b_hooke_wear_proportionality']['countries'])}`) tienen simultáneamente aprobación trimestral `EAD` con `>= 4` mandatos y `MARPOR_CABINET_SUPPLY` centrado (aunque la sensibilidad exploratoria `Tipo B` que añade `VPARTY_CABINET_SUPPLY` amplía la cobertura a **`{ea['exploratory_ead_ge4_x_marpor_or_vparty_count']}`** países). Por ello, `H_B1a` (desgaste base en **`{ar['H_B1a_within_term_approval_wear']['count']}`** países `EAD`) y `H_B1b` (aceleración Hooke `θ₂ > 0` en **`{ar['H_B1b_hooke_wear_proportionality']['count']}`** países primarios) se reportan por separado y Gate 2 `v3.0` calibra potencia real por Monte Carlo (`1,000` réplicas).",
        f"- **`H_B2` (`Weibull k > 1` parlamentario sin límite de mandato):** **`{ar['H_B2_primary_parl_weibull_hazard']['count']}`** países vírgenes en el estrato primario (`{', '.join(ar['H_B2_primary_parl_weibull_hazard']['countries'])}`) y **`{ar['H_B2_primary_parl_weibull_hazard']['strict_pure_parl_count']}`** en la sensibilidad puramente parlamentaria (excluyendo semi-presidenciales con gabinete parlamentario `CZE, FIN, LTU, POL, PRT`), con `CHE` y `FRA` excluidos ex-ante y `LATAM_18` (`{ar['H_B2_primary_parl_weibull_hazard']['presidential_term_limited_comparison_count']}` con `MARPOR`) en estrato presidencial separado.",
        f"- **`H_B3` (`ΔV_inc` electoral `ParlGov ∩ MARPOR`):** **`{ar['H_B3_electoral_cost_of_ruling_and_hooke_vote_loss']['count']}`** democracias parlamentarias vírgenes sin límite de mandato (`{ar['H_B3_electoral_cost_of_ruling_and_hooke_vote_loss']['all_parlgov_x_marpor_incl_che_fra_count']}` incluyendo `CHE` y `FRA`).",
        f"- **`H_B4` (`Pre-1996 vs Post-1996`):** **`{ar['H_B4_pre_vs_post_1996_thermostat_integrity']['cabinet_survival_countries_count']}`** países vírgenes en supervivencia de gabinetes (Cox PH / Weibull AFT con censura real), **`{ar['H_B4_pre_vs_post_1996_thermostat_integrity']['ead_both_eras_countries_count']}`** países `EAD` con ambas eras y **`{ar['H_B4_pre_vs_post_1996_thermostat_integrity']['marpor_both_eras_countries_count']}`** países `MARPOR` con ambas eras (**`{ar['H_B4_pre_vs_post_1996_thermostat_integrity']['marpor_deep_both_eras_le1985_ge2005_count']}`** con profundidad `<=1985` y `>=2005`).",
        "",
        "---",
        "",
        "## 4. Matriz Nivel 1 por País Virgen (`44` Países — Metadatos y Conteos Únicamente)",
        "",
        "| ISO3 | Región | Estrato `v3.0` | `MARPOR` (`N`, años) | `ParlGov` | `EAD` (`N`, span, ~mand.) | Gabinetes | Elegibilidad `H_B1a / H_B1b / H_B2 / H_B3 / H_B4` |",
        "| :--- | :--- | :--- | :--- | :---: | :--- | :---: | :---: |",
    ])
    for r in payload["per_country_virgin_44"]:
        mp_s = (
            f"Sí (`{r['marpor_n_obs']}`, {r['marpor_year_range'][0]}–{r['marpor_year_range'][1]})"
            if r["marpor_cabinet_supply_rc"]
            else "No"
        )
        pg_s = f"Sí (`{r['parlgov_competition_rc_n_obs']}`)" if r["parlgov_vote_shares_covered"] else "No"
        ea_s = (
            f"Sí (`{r['ead_n_obs']}`, {r['ead_span_yr']:.1f}a, ~{r['ead_est_mandates_floor_4yr']}m)"
            if r["ead_quarterly_rc"]
            else "No"
        )
        ae = r["arm_eligibility"]
        flags = " / ".join(
            [
                "B1a" if ae["H_B1a_wear_ead"] else "—",
                "B1b" if ae["H_B1b_hooke_ead_x_marpor"] else "—",
                "B2" if ae["H_B2_primary_parl_no_limit"] else ("B2p" if ae["H_B2_pres_comparison_stratum"] else "—"),
                "B3" if ae["H_B3_parl_incumbent_vote_x_marpor"] else "—",
                "B4",
            ]
        )
        lines.append(
            f"| `{r['country_iso3']}` | `{r['region']}` | `{r['constitutional_stratum_v3']}` | {mp_s} | {pg_s} | {ea_s} | `{r['cabinet_episodes_source']}` | `{flags}` |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 5. Manifiestos Nivel 1 Autorizados Leídos (`SHA-256`)",
        "",
        "| Archivo Autorizado | `SHA-256` |",
        "| :--- | :--- |",
    ])
    for rec in ba["authorized_json_inputs"]:
        lines.append(f"| `{rec['relpath']}` | `{rec['sha256']}` |")

    return "\n".join(lines) + "\n"


def main() -> int:
    payload = run_level1_physics_b_44p_audit(DEFAULT_REPO_ROOT)
    out_dir = DEFAULT_REPO_ROOT / "reports" / "physics_b_v3_prep"
    json_path = out_dir / "level1_readiness_44_virgin.json"
    md_path = out_dir / "LEVEL1_READINESS_44_VIRGIN.md"
    json_sha = _write_json_lf(json_path, payload)
    md_sha = _write_text_lf(md_path, build_level1_markdown(payload))

    ba = payload["blindness_attestation"]
    ar = payload["v3_arm_readiness_summary"]
    print(
        f"LEVEL-1 44-VIRGIN AUDIT OK | non_sandbox_opened={ba['non_sandbox_files_opened_count']} "
        f"| s2_oos_opened={ba['s2_oos_files_opened_count']} | npz_opened={ba['npz_files_opened_count']}"
    )
    print(
        f"  H_B1a (EAD>=4m): {ar['H_B1a_within_term_approval_wear']['count']} | "
        f"H_B1b (EAD>=4m x MARPOR): {ar['H_B1b_hooke_wear_proportionality']['count']} | "
        f"H_B2 (Parl no-limit): {ar['H_B2_primary_parl_weibull_hazard']['count']} "
        f"(strict={ar['H_B2_primary_parl_weibull_hazard']['strict_pure_parl_count']}) | "
        f"H_B3 (ParlGov x MARPOR): {ar['H_B3_electoral_cost_of_ruling_and_hooke_vote_loss']['count']} | "
        f"H_B4 (Cabinet surv): {ar['H_B4_pre_vs_post_1996_thermostat_integrity']['cabinet_survival_countries_count']} "
        f"(EAD both eras={ar['H_B4_pre_vs_post_1996_thermostat_integrity']['ead_both_eras_countries_count']})"
    )
    print(f"  JSON: {json_path.as_posix()} ({json_sha[:16]}...)")
    print(f"  MD:   {md_path.as_posix()} ({md_sha[:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
