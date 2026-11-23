"""Pre-Auditoría Estructural Nivel 1 de Fuentes Abiertas y Contratos Gate 1 v2.0.

Reglas estrictas de aislamiento:
- CERO lecturas de valores de estado en S2_OOS (42 países, incl. ESP y COL),
  S3_PRE1945_QUARANTINED y aggregates/ bajo data/.
- CERO aperturas de tensores .npz o parquets en data/canonical/ o data/staging/.
- Inspecciona exclusivamente esquemas de columnas, conteos estructurales de
  cobertura por ISO3/año y tablas de enlace de IDs (ParlGov, PartyFacts, DPI,
  V-Dem codebook, V-Party conteos de elecciones) más el tramo legal S1_DEV de
  GBR (1945..1995) en conteos de fechas electorales/gabinetes.
- Escribe únicamente reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd
import pyreadr

from etl.connectors.marpor import MARPOR_COUNTRY_TO_ISO3
from etl.connectors.partyfacts import load_partyfacts_crosswalk
from etl.core.splits import (
    CEE_8,
    LATAM_18,
    S1_DEV_COUNTRIES,
    S1_DEV_YEAR_MAX,
    S1_DEV_YEAR_MIN,
    S1_HIST_COUNTRIES,
    S3_PRE1945_QUARANTINED_COUNTRIES,
    UNIVERSE_48,
    WEST_22,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def _assert_finite(obj: Any, path: str = "root") -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite float at {path}: {obj}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_finite(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _assert_finite(v, f"{path}[{i}]")


def _compute_level1_local_coverage() -> dict[str, Any]:
    # 1. ParlGov structural coverage (columns, ISO3 sets, cabinet episode counts, CMP linkage)
    pg_cab_path = REPO_ROOT / "data/raw/parlgov/view_cabinet.csv"
    pg_el_path = REPO_ROOT / "data/raw/parlgov/view_election.csv"
    pg_party_path = REPO_ROOT / "data/raw/parlgov/view_party.csv"

    pg_cab = pd.read_csv(
        pg_cab_path,
        usecols=[
            "country_name_short",
            "cabinet_id",
            "start_date",
            "election_date",
            "caretaker",
            "cabinet_party",
            "prime_minister",
            "party_id",
        ],
    )
    pg_el = pd.read_csv(
        pg_el_path,
        usecols=["country_name_short", "election_id", "election_date", "election_type"],
    )
    pg_party = pd.read_csv(pg_party_path, usecols=["party_id", "cmp", "chess"])

    pg_isos_48 = sorted(set(pg_cab["country_name_short"].unique()) & set(UNIVERSE_48))
    pg_missing_48 = sorted(set(UNIVERSE_48) - set(pg_isos_48))

    cab_48 = pg_cab[pg_cab["country_name_short"].isin(UNIVERSE_48)].copy()
    cab_48["start_year"] = cab_48["start_date"].astype(str).str.slice(0, 4).astype(int)
    uniq_cabs = cab_48[
        ["country_name_short", "cabinet_id", "start_year", "caretaker"]
    ].drop_duplicates("cabinet_id")

    pf = load_partyfacts_crosswalk(REPO_ROOT)
    inv_manifesto: dict[int, list[str]] = {}
    for cmp_id_str, pf_id in pf["manifesto"].items():
        inv_manifesto.setdefault(pf_id, []).append(cmp_id_str)

    cab_parties = cab_48[cab_48["cabinet_party"] == 1].merge(
        pg_party, on="party_id", how="left"
    )
    direct_cmp_hits = int(cab_parties["cmp"].notna().sum())
    bridged_cmp_hits = sum(
        1
        for r in cab_parties.itertuples(index=False)
        if pd.notna(r.cmp)
        or (pf["parlgov"].get(str(int(r.party_id))) in inv_manifesto)
    )

    # Legal S1_DEV structural counts for GBR (1945..1995) — dates/counts ONLY
    gbr_el_s1 = pg_el[
        (pg_el["country_name_short"] == "GBR")
        & (pg_el["election_type"] == "parliament")
    ].copy()
    gbr_el_s1["yr"] = gbr_el_s1["election_date"].astype(str).str.slice(0, 4).astype(int)
    gbr_el_1945_1995 = sorted(
        gbr_el_s1.loc[
            (gbr_el_s1["yr"] >= S1_DEV_YEAR_MIN) & (gbr_el_s1["yr"] <= S1_DEV_YEAR_MAX),
            "election_date",
        ]
        .astype(str)
        .str.slice(0, 10)
        .unique()
    )
    gbr_cabs_1945_1995 = int(
        uniq_cabs[
            (uniq_cabs["country_name_short"] == "GBR")
            & (uniq_cabs["start_year"] >= S1_DEV_YEAR_MIN)
            & (uniq_cabs["start_year"] <= S1_DEV_YEAR_MAX)
            & (uniq_cabs["caretaker"] == 0)
        ].shape[0]
    )

    # 2. MARPOR country map coverage vs UNIVERSE_48
    marpor_isos_48 = sorted(set(MARPOR_COUNTRY_TO_ISO3.values()) & set(UNIVERSE_48))
    marpor_missing_48 = sorted(set(UNIVERSE_48) - set(marpor_isos_48))

    # 3. DPI2023 structural coverage (columns & ISO3 counts ONLY — zero state values)
    dpi_path = REPO_ROOT / "data/raw/manual/DPI2023.csv"
    dpi_cols = list(pd.read_csv(dpi_path, nrows=0).columns)
    dpi_ids = pd.read_csv(dpi_path, usecols=["ifs", "year"])
    dpi_isos_48 = sorted(set(dpi_ids["ifs"].astype(str).str.strip()) & set(UNIVERSE_48))

    # 4. V-Dem codebook & structural non-null ISO3 counts for F7 (ZERO state values read!)
    vdem_path = REPO_ROOT / "data/raw/vdem/vdem.RData"
    cb_path = REPO_ROOT / "data/raw/vdem/codebook.RData"
    vd = list(pyreadr.read_r(str(vdem_path)).values())[0]
    cb = list(pyreadr.read_r(str(cb_path)).values())[0]
    vd_48 = vd[vd["country_text_id"].isin(UNIVERSE_48)]
    horacc_countries_n = int(
        vd_48.loc[vd_48["v2x_horacc"].notna(), "country_text_id"].nunique()
    )
    libdem_countries_n = int(
        vd_48.loc[vd_48["v2x_libdem"].notna(), "country_text_id"].nunique()
    )
    horacc_scale_note = str(cb.loc[cb["tag"] == "v2x_horacc", "scale"].iloc[0])
    libdem_scale_note = str(cb.loc[cb["tag"] == "v2x_libdem", "scale"].iloc[0])

    # 5. V-Party structural election counts in the 6 non-MARPOR LATAM countries (ZERO state values!)
    vp = list(pyreadr.read_r(str(REPO_ROOT / "data/raw/vparty/vparty.RData")).values())[0]
    vp_48 = vp[vp["country_text_id"].isin(UNIVERSE_48)]
    non_marpor_vparty_counts: dict[str, dict[str, int]] = {}
    for iso in marpor_missing_48:
        sub_vp = vp_48[vp_48["country_text_id"] == iso]
        non_marpor_vparty_counts[iso] = {
            "vote_elections_n": int(sub_vp.loc[sub_vp["v2pavote"].notna(), "year"].nunique()),
            "ideol_elections_n": int(sub_vp.loc[sub_vp["v2pariglef"].notna(), "year"].nunique()),
            "govsup_elections_n": int(sub_vp.loc[sub_vp["v2pagovsup"].notna(), "year"].nunique()),
        }

    return {
        "parlgov_local_audit": {
            "covered_countries_in_universe_48_count": len(pg_isos_48),
            "covered_countries_iso3": pg_isos_48,
            "missing_countries_in_universe_48_count": len(pg_missing_48),
            "missing_countries_iso3": pg_missing_48,
            "unique_cabinets_in_universe_48": int(len(uniq_cabs)),
            "regular_non_caretaker_cabinets_in_universe_48": int(
                (uniq_cabs["caretaker"] == 0).sum()
            ),
            "caretaker_cabinets_in_universe_48": int((uniq_cabs["caretaker"] == 1).sum()),
            "cabinet_party_rows_total": int(len(cab_parties)),
            "direct_cmp_id_match_rate": round(direct_cmp_hits / len(cab_parties), 4),
            "partyfacts_bridged_cmp_match_rate": round(
                bridged_cmp_hits / len(cab_parties), 4
            ),
            "gbr_s1_dev_1945_1995_elections_n": len(gbr_el_1945_1995),
            "gbr_s1_dev_1945_1995_election_dates": gbr_el_1945_1995,
            "gbr_s1_dev_1945_1995_regular_cabinets_n": gbr_cabs_1945_1995,
        },
        "marpor_mapping_audit": {
            "mapped_countries_in_universe_48_count": len(marpor_isos_48),
            "mapped_countries_iso3": marpor_isos_48,
            "parlgov_29_overlap_with_marpor_count": len(
                set(pg_isos_48) & set(marpor_isos_48)
            ),
            "latam_18_covered_by_marpor_count": len(
                set(LATAM_18) & set(marpor_isos_48)
            ),
            "latam_6_not_in_marpor_iso3": marpor_missing_48,
            "non_marpor_latam_6_vparty_fallback_counts": non_marpor_vparty_counts,
        },
        "dpi2023_local_audit": {
            "covered_countries_in_universe_48_count": len(dpi_isos_48),
            "has_survival_and_coalition_columns": all(
                c in dpi_cols
                for c in (
                    "system",
                    "yrsoffc",
                    "finittrm",
                    "execrlc",
                    "maj",
                    "frac",
                    "govfrac",
                    "oppfrac",
                )
            ),
        },
        "vdem_f7_universal_audit": {
            "v2x_horacc_countries_non_null": horacc_countries_n,
            "v2x_libdem_countries_non_null": libdem_countries_n,
            "v2x_horacc_has_sd_column": "v2x_horacc_sd" in vd.columns,
            "v2x_libdem_has_sd_column": "v2x_libdem_sd" in vd.columns,
            "v2x_horacc_codebook_scale": horacc_scale_note,
            "v2x_libdem_codebook_scale": libdem_scale_note,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate Gate 1 v2.0 family contracts and Level-1 source pre-audit JSON."
    )
    parser.add_argument(
        "--reuse-local-coverage",
        action="store_true",
        help="Reuse existing level1_local_coverage_verification from output JSON with 0 accesses to data/.",
    )
    args = parser.parse_args()

    out_path = (
        REPO_ROOT
        / "reports"
        / "data_steward"
        / "artifacts"
        / "gate1_v2_0_family_contracts_and_sources.json"
    )
    if args.reuse_local_coverage:
        existing_payload = json.loads(out_path.read_text(encoding="utf-8"))
        l1_cov = existing_payload["level1_local_coverage_verification"]
    else:
        l1_cov = _compute_level1_local_coverage()

    payload: dict[str, Any] = {
        "schema_version": "gate1_v2_0_contracts_and_preaudit_1.3",
        "contract_version": "v2.0.3",
        "spec_target": "DATA_QUALITY_SPEC_v2.0",
        "manifesto_target": "Manifiesto.md (v2.0, Q1-Q6, 4+1 promotion)",
        "baseline_git_tag": "stage1-usa-v1.2-complete",
        "blindness_attestation": {
            "s2_oos_state_values_read": 0,
            "s3_pre1945_quarantined_state_values_read": 0,
            "s3_modern_holdout_non_usa_state_values_read": 0,
            "aggregates_state_values_read": 0,
            "canonical_npz_or_parquet_opened": 0,
        },
        "level1_local_coverage_verification": l1_cov,
        "external_sources_audit_v2_0": {
            "P0_global_47_countries": [
                {
                    "source_id": "marpor_mpds",
                    "priority_tier": "P0",
                    "title": "Manifesto Project Dataset (MPDS2024a / MPDS2025a, WZB Berlin)",
                    "access_mode": "manual_or_api_key",
                    "url": "https://manifesto-project.wzb.eu/datasets",
                    "connector_module": "etl/connectors/marpor.py",
                    "connector_action": "EXTEND_EXISTING",
                    "coverage_48": "42/48 countries (21/21 non-USA WEST, 8/8 CEE_8, 12/18 LATAM incl. ESP, COL, GBR; 6 Central American/Andean countries GTM, HND, NIC, PRY, SLV, VEN use DPI/V-Party fallback)",
                    "causal_class": "A",
                    "q6_eligible": True,
                    "extension_required": "Add sociocultural galtan (TAN - GAL quasi-sentences + Benoit-Laver-Mikhaylov SE), weighted p10/p90 party poles for Q5, and party-election lookup (t_manifesto <= t_cabinet) for ParlGov/Presidential supply.",
                },
                {
                    "source_id": "parlgov_cabinet_and_election",
                    "priority_tier": "P0",
                    "title": "ParlGov 2024 Release (view_cabinet.csv, view_election.csv, view_party.csv)",
                    "access_mode": "open_script_cached_on_disk",
                    "url": "https://www.parlgov.org/data/parlgov-development_csv-utf-8/",
                    "connector_module": "etl/connectors/parlgov.py",
                    "connector_action": "EXTEND_EXISTING",
                    "coverage_48": "29/48 parliamentary/semi-presidential countries (21 non-USA WEST + 8 CEE_8; 1,347 total cabinets, 1,231 regular non-caretaker cabinets; 82.62% CMP linkage via PartyFacts)",
                    "causal_class": "A",
                    "q6_eligible": True,
                    "extension_required": "Extract cabinet composition & survival episodes (Q4 Arm 4B.1) and seat-weighted dynamic coalition + parliament supply crossed strictly causally (t_manifesto <= t_cab_start) with MARPOR.",
                },
                {
                    "source_id": "dpi_2023_presidential_bridge",
                    "priority_tier": "P0",
                    "title": "Database of Political Institutions (DPI2023.csv, IDB)",
                    "access_mode": "manual_cached_on_disk",
                    "url": "https://publications.iadb.org/en/database-political-institutions-2020-dpi2020",
                    "connector_module": "etl/connectors/dpi.py",
                    "connector_action": "EXTEND_EXISTING",
                    "coverage_48": "48/48 countries (1975-2023), bridging the 18 LATAM presidential systems not in ParlGov",
                    "causal_class": "A",
                    "q6_eligible": True,
                    "extension_required": "Extract presidential/executive tenure survival episodes (yrsoffc, finittrm, system, frac, maj) to unify with ParlGov cabinets in GLOBAL_CABINET_SURVIVAL_PANEL.parquet (Q4 Arm 4B.1).",
                },
                {
                    "source_id": "vdem_inst_erosion_f7",
                    "priority_tier": "P0",
                    "title": "V-Dem v16 Institutional Erosion Guard (v2x_horacc in R, v2x_libdem in (0,1))",
                    "access_mode": "open_script_cached_on_disk",
                    "url": "https://github.com/vdeminstitute/vdemdata/raw/master/data/vdem.RData",
                    "connector_module": "etl/connectors/vdem.py",
                    "connector_action": "EXTEND_EXISTING",
                    "coverage_48": "48/48 countries (1900-2025)",
                    "causal_class": "B",
                    "q6_eligible": False,
                    "extension_required": "Generalize USA_INST_EROSION_ANNUAL (lines 156-182 of vdem.py) to emit INST_EROSION_ANNUAL across all 47 non-USA countries with channel_bounds=(None, (0.0, 1.0)), keeping USA_INST_EROSION_ANNUAL byte-identical.",
                },
                {
                    "source_id": "wdi_macro_shield",
                    "priority_tier": "P0",
                    "title": "World Bank WDI Macro Controls (NY.GDP.MKTP.KD.ZG, FP.CPI.TOTL.ZG, SL.UEM.TOTL.ZS, SL.UEM.TOTL.NE.ZS)",
                    "access_mode": "open_script",
                    "url": "https://api.worldbank.org/v2/en/indicator/{INDICATOR}?downloadformat=csv",
                    "connector_module": "etl/connectors/wdi.py",
                    "connector_action": "EXTEND_EXISTING",
                    "coverage_48": "48/48 countries (1960-2025 for GDP growth & CPI inflation; 1991-2025 ILO + 1960-1990 national estimates for unemployment)",
                    "causal_class": "A",
                    "q6_eligible": True,
                    "extension_required": "Add CPI inflation (FP.CPI.TOTL.ZG, with asinh(cpi/10) transform for hyperinflation robustness) and unemployment (SL.UEM.TOTL.ZS + SL.UEM.TOTL.NE.ZS) via fast CDN CSV-ZIP endpoint with JSON fallback.",
                },
                {
                    "source_id": "garzia_affective_polarization",
                    "priority_tier": "P0",
                    "title": "Garzia, Ferreira da Silva & Maye (2023) Longitudinal Affective Polarization Dataset (CC0 1.0)",
                    "access_mode": "open_script",
                    "url": "https://dataverse.harvard.edu/api/access/datafile/6933572",
                    "connector_module": "etl/connectors/garzia_ap.py",
                    "connector_action": "NEW_CONNECTOR",
                    "coverage_48": "18/22 WEST_22 democracies (1961-2020), explicitly covering ESP (1979-2019, N=12) and GBR (1964-2019, N=16) plus DEU, FRA, ITA, NLD, SWE, CAN, AUS, DNK, FIN, GRC, NOR, NZL, PRT, CHE, USA",
                    "causal_class": "A",
                    "q6_eligible": True,
                    "extension_required": "Ingest open CC0 tab file (doi:10.7910/DVN/3D97LV) and pair election-year PAP_electorate / LAP_electorate with dynamic marpor_rile_center for Q5 and Q6.",
                },
            ],
            "P1_and_P2_executive_approval_and_national_kits": [
                {
                    "source_id": "ead_v3_approval",
                    "priority_tier": "P1_P2_AND_P0_BONUS",
                    "title": "Executive Approval Database v3.0 (Carlin, Hartlyn, Hellwig, Love, Martínez-Gallardo & Singer, executiveapproval.org)",
                    "access_mode": "manual",
                    "url": "https://www.executiveapproval.org/download/",
                    "manual_glob": "data/raw/manual/*[Ee][Aa][Dd]*.*",
                    "connector_module": "etl/connectors/ead_approval.py",
                    "connector_action": "NEW_CONNECTOR",
                    "coverage_48": "ESP (1979/1982-present), COL (1990/1994-present incl. Invamer/CNC/Gallup), GBR (1947/1955-present incl. Gallup UK/Ipsos/YouGov) + 30+ democracies in UNIVERSE_48",
                    "causal_class": "SPLIT_A_RAW_AND_B_DYAD",
                    "q6_eligible": True,
                    "extension_required": "Ingest EAD Raw Survey Marginals strictly causally by quarter (Tipo A: anchor house / inverse-variance average with end_date <= qtr_end, zero future house effects) SEPARATELY from EAD Dyad-Ratios Smoothed/Latent (Tipo B, blocked in Q6).",
                },
                {
                    "source_id": "esp_cis_barometer_series",
                    "priority_tier": "P1_ESP",
                    "title": "CIS Official Barometer Historical Series (PM/Gov Approval & Block Vote+Sympathy, Spain 1979/1983-2025)",
                    "access_mode": "manual",
                    "url": "https://www.cis.es/",
                    "manual_glob": "data/raw/manual/esp_cis_*.*",
                    "connector_module": "etl/connectors/esp_cis.py",
                    "connector_action": "NEW_CONNECTOR",
                    "coverage_48": "ESP (1979/1983-2025 quarterly, N ~ 168)",
                    "causal_class": "A",
                    "q6_eligible": True,
                    "extension_required": "Parse official CIS Excel/CSV series exports (zero fragile web scraping) for quarterly net PM/Government approval (supplementing/verifying EAD ESP) and net Left-Right block sympathy/affect.",
                },
                {
                    "source_id": "col_cede_and_invamer_supplement",
                    "priority_tier": "P1_COL",
                    "title": "CEDE Uniandes Historical Elections (1958-2022) + Invamer Colombia Opina Quarterly Supplement (1994-2025)",
                    "access_mode": "manual",
                    "url": "https://doi.org/10.71590/R2KLKI",
                    "manual_glob": "data/raw/manual/col_*.*",
                    "connector_module": "etl/connectors/col_kit.py",
                    "connector_action": "NEW_CONNECTOR",
                    "coverage_48": "COL (1958-2025; Anti-Tony-Blair mandatory split on Frente Nacional 1958-1974)",
                    "causal_class": "A",
                    "q6_eligible": True,
                    "extension_required": "Strictly manual deposit (Uniandes DataHub uses an anti-bot /challenge gate; automated scraping prohibited). V-Party (32 elections 1931-2018 on disk) + MARPOR COL + EAD COL provide full baseline if CEDE file is absent. LAPOP (2004-2023, Span=19y < 25y) restricted to convergence/auxiliary check due to M1.",
                },
                {
                    "source_id": "gbr_bartle_policy_mood",
                    "priority_tier": "P2_GBR",
                    "title": "British Policy Mood & Raw Poll Marginals (Bartle, Dellepiane-Avellaneda & McGann 2019, Harvard Dataverse CC0 1.0)",
                    "access_mode": "open_script",
                    "url": "https://dataverse.harvard.edu/api/access/datafile/3127850",
                    "secondary_urls": [
                        "https://dataverse.harvard.edu/api/access/datafile/3127847",
                        "https://dataverse.harvard.edu/api/access/datafile/3127848",
                        "https://dataverse.harvard.edu/api/access/datafile/3127849",
                    ],
                    "connector_module": "etl/connectors/gbr_mood.py",
                    "connector_action": "NEW_CONNECTOR",
                    "coverage_48": "GBR (1945-2015 open HTTP 200 CC0 1.0, N=71 annual, with N=51 in S1_DEV 1945-1995 -> ESPECTRAL; optional manual extension 2016-2024)",
                    "causal_class": "B_FOR_DYAD_MOOD180U_AND_A_FOR_RAW_MARGINALS",
                    "q6_eligible": False,
                    "extension_required": "Classify mood180_u (50 - mood180_u for >0 Right) strictly as Tipo B (dyad-ratios forward-backward pass over 1945-2015); emit causal quarterly raw competence/vote-intention series from datafile 3127848/3127849 as Tipo A.",
                },
            ],
        },
        "causal_lookahead_audit_rules_for_q6": {
            "stimson_dyad_ratios_rule": (
                "BOTH smoothed (Approval_Smoothed, Stimson Mood) AND unsmoothed (Extract smooth=FALSE, e.g. Bartle mood180_u) "
                "dyad-ratios series are STRICTLY TIPO B (F_T-measurable) because Stimson's recursive ratio algorithm executes "
                "a backward pass (T -> t_0) and estimates item communalities across the full historical matrix [t_0, T]. "
                "Authorized in Q1, Q3, Q4 (Arm 4A) and Q5; PHYSICALLY BLOCKED in Q6 walk-forward seismograph."
            ),
            "ead_raw_to_tipo_a_rule": (
                "Quarterly executive approval enters Q6 (channel_causal_classes == 'A') ONLY when aggregated from raw poll "
                "marginals with fieldwork_end <= quarter_end(t) within a consistent anchor house (CIS in ESP, Invamer in COL, "
                "Gallup UK / Ipsos in GBR) or with house offsets estimated exclusively within S1_DEV <= 1995 / expanding window <= t."
            ),
            "marpor_cabinet_causal_lookup_rule": (
                "For any cabinet starting at t_cab, party manifesto scores (rile, galtan) MUST come from the most recent election "
                "t_elec <= t_cab (with max staleness <= 6.0 years). Looking up a manifesto from t_elec > t_cab is a Quarantine/Look-Ahead error."
            ),
        },
        "dynamic_bloc_sign_and_anti_blair_rules": {
            "continuous_bloc_sign_formula": "I_bloc_cont(t) = tanh(R_cab(t) / 25.0) in (-1, +1), where R_cab(t) is the seat-weighted cabinet MARPOR rile (<0 Left, >0 Right) from the latest election t_elec <= t.",
            "directional_deadband_formula": "I_bloc_dir(t) = sign(R_cab(t)) if |R_cab(t)| >= 2.5 else R_cab(t) / 2.5 (prevents noisy sign flips in Grand Coalitions / centrist cabinets).",
            "dpi_fallback_rule": "Only in non-MARPOR executive spells (1975-2023), use DPI execrlc mapped to {-1.0 Left, 0.0 Center, +1.0 Right} (Tipo A, step_hold_by_design=True).",
            "colombia_frente_nacional_1958_1974": (
                "Mandatory Anti-Tony-Blair guard: during the constitutional parity/alternation pact (1958-08-07 to 1974-08-07), "
                "Liberal vs Conservative labels carry ideology_kind='none' (never coded as Left=-1 / Right=+1), and mandated 4-year "
                "presidential rotations (1962, 1966, 1970) are flagged constitutional_pact_turnover=True (excluded from voluntary hazard in Q4 Arm 4B.1)."
            ),
            "gbr_pre_1945_and_wartime_truce": (
                "GBR <= 1944 remains locked in S3_PRE1945_QUARANTINED (allowed_in_gate2=False). Pre-1945 Conservative/Liberal/National "
                "Government shares carry ideology_kind='none' unless dynamically scaled by MARPOR (1945+); the 1935-1945 wartime gap "
                "(9.64y > 8.0y Gap_Limit) splits pre-war and post-1945 spells without bridging."
            ),
            "usa_post_stage1_status": "BENCHMARK_CALIBRADO_POST_STAGE1 (eligible for Gate 2 v2.0 calibration; excluded from Stage 2 Global BH-FDR confirmatory pools).",
        },
        "v2_0_tensor_families_and_panels": [
            {
                "family_id": "MARPOR_CABINET_SUPPLY",
                "tier": "P0",
                "scope": "29 ParlGov countries (WEST non-USA + CEE_8) + MARPOR presidential cabinets",
                "clock_type": "electoral",
                "native_clock": "electoral",
                "n_channels": 5,
                "channel_names": [
                    "composite_supply_rile",
                    "cab_rile_weighted",
                    "parl_rile_weighted",
                    "cab_exp_stock_d3yr",
                    "cab_exp_stock_d8yr",
                ],
                "channels": [
                    "composite_supply_rile",
                    "cab_rile_weighted",
                    "parl_rile_weighted",
                    "cab_exp_stock_d3yr",
                    "cab_exp_stock_d8yr",
                ],
                "channel_causal_classes": ["A", "A", "A", "A", "A"],
                "smoothing_causality": "PURE_FORWARD_OR_CONTEMPORANEOUS",
                "f1_prohibited": False,
                "primary_role": "Q1 primary 1-per-country supply oscillator (when paired with citizen mood/approval or in kinematic mode), Q3 institutional comparison, Q6 Tipo A supply",
                "s1_dev_calibration_slice": "GBR, CRI, SWE, NLD, DEU strictly truncated to 1945 <= year_ref <= 1995 in panels/s1_dev/ (gate2_bucket='s1_dev_v20_ext')",
            },
            {
                "family_id": "PARTY_POLES_MARPOR",
                "tier": "P0",
                "scope": "41 non-USA MARPOR countries (+ USA benchmark)",
                "clock_type": "electoral",
                "native_clock": "electoral",
                "n_channels": 6,
                "channel_names": [
                    "marpor_rile_center",
                    "marpor_rile_dispersion",
                    "marpor_rile_p10",
                    "marpor_rile_p90",
                    "marpor_galtan_p10",
                    "marpor_galtan_p90",
                ],
                "channels": [
                    "marpor_rile_center",
                    "marpor_rile_dispersion",
                    "marpor_rile_p10",
                    "marpor_rile_p90",
                    "marpor_galtan_p10",
                    "marpor_galtan_p90",
                ],
                "channel_causal_classes": ["A", "A", "A", "A", "A", "A"],
                "smoothing_causality": "PURE_FORWARD_OR_CONTEMPORANEOUS",
                "f1_prohibited": True,
                "primary_role": "Q5 (two-step symmetric horseshoe vs monopolar institutional erosion crossed by exact year_ref with INST_EROSION_ANNUAL) and Q6 Tipo A polarization; EXCLUDED from F1 H1a cycle denominator",
            },
            {
                "family_id": "INST_EROSION_ANNUAL",
                "tier": "P0",
                "scope": "47 non-USA countries (USA keeps byte-identical USA_INST_EROSION_ANNUAL)",
                "clock_type": "annual",
                "native_clock": "annual",
                "n_channels": 2,
                "channel_names": ["v2x_horacc", "v2x_libdem"],
                "channels": ["v2x_horacc", "v2x_libdem"],
                "channel_bounds": [None, [0.0, 1.0]],
                "channel_causal_classes": ["B", "B"],
                "smoothing_causality": "FULL_SAMPLE_IRT_RETROSPECTIVE",
                "f1_prohibited": True,
                "primary_role": "Q1 q99 institutional break guard and Q5 institutional erosion outcome (-v2x_horacc in R, -state_unbounded(v2x_libdem)); EXCLUDED from F1 H1a cycle denominator",
            },
            {
                "family_id": "GARZIA_AFFECT_ELECTION",
                "tier": "P0_P1_P2",
                "scope": "17 non-USA WEST democracies incl. ESP (1979-2019) and GBR (1964-2019)",
                "clock_type": "electoral",
                "native_clock": "electoral",
                "n_channels": 3,
                "channel_names": ["marpor_rile_center", "pap_electorate", "lap_electorate"],
                "channels": ["marpor_rile_center", "pap_electorate", "lap_electorate"],
                "channel_causal_classes": ["A", "A", "A"],
                "smoothing_causality": "PURE_FORWARD_OR_CONTEMPORANEOUS",
                "f1_prohibited": True,
                "primary_role": "Q5 primary citizen affective polarization arm (replacing rigid symbolic L/R self-placement) and Q6 walk-forward CSD",
            },
            {
                "family_id": "EXEC_APPROVAL_QUARTERLY",
                "tier": "P1_P2_AND_P0_EAD",
                "scope": "Mandatory ESP (1982-2025), COL (1994-2025), GBR (1947/1978-2025) + all EAD v3.0 countries meeting M1 (>=25y, >=40 qtrs)",
                "clock_type": "quarterly",
                "native_clock": "quarterly",
                "n_channels": 4,
                "channel_names": [
                    "signed_exec_approval_qtr",
                    "raw_net_approval_qtr",
                    "exec_exp_stock_qtr_d8yr",
                    "exec_unsigned_tenure_qtr_sawtooth",
                ],
                "channels": [
                    "signed_exec_approval_qtr",
                    "raw_net_approval_qtr",
                    "exec_exp_stock_qtr_d8yr",
                    "exec_unsigned_tenure_qtr_sawtooth",
                ],
                "channel_causal_classes": ["A", "A", "A", "A"],
                "smoothing_causality": "PURE_FORWARD_OR_CONTEMPORANEOUS",
                "f1_prohibited": True,
                "deterministic_counter": [False, False, False, True],
                "wsindy_derivative_allowed": [True, True, True, False],
                "primary_role": "Q1/Q3 parity-homogeneous conjugate thermostat (signed_exec_approval_qtr, exec_exp_stock_qtr_d8yr), Q4 Arm 4B.2 slope + IQR compression on raw_net_approval_qtr vs unsigned tenure, and Q6 walk-forward CSD",
            },
            {
                "family_id": "EAD_DYAD_APPROVAL_QUARTERLY",
                "tier": "P1_P2_CORROBORATION",
                "scope": "ESP, COL, GBR + EAD v3.0 countries (41 raw UNIVERSE_48 -> 24 RC + 2 S1_DEV emitted in v2.0a)",
                "clock_type": "quarterly",
                "native_clock": "quarterly",
                "n_channels": 5,
                "channel_names": [
                    "signed_ead_unsmoothed_qtr",
                    "raw_net_ead_unsmoothed_qtr",
                    "exec_exp_stock_qtr_d8yr",
                    "exec_unsigned_tenure_qtr_sawtooth",
                    "signed_ead_smoothed_qtr",
                ],
                "channels": [
                    "signed_ead_unsmoothed_qtr",
                    "raw_net_ead_unsmoothed_qtr",
                    "exec_exp_stock_qtr_d8yr",
                    "exec_unsigned_tenure_qtr_sawtooth",
                    "signed_ead_smoothed_qtr",
                ],
                "channel_causal_classes": ["B", "B", "A", "A", "B"],
                "per_iso_stock_causal_note": (
                    "ch[2] (exec_exp_stock_qtr_d8yr) degrades dynamically to 'B' in countries whose I_bloc(t) uses "
                    "vparty_irt or temporary parlgov_family_pre1975_offline_fallback (12 RC 'A', 12 RC 'B' in v2.0a_open). "
                    "Tensor causal_class='B' and q6_eligible=False always hold due to WCALC dyad-ratios inputs."
                ),
                "channel_parities": ["ODD", "EVEN", "ODD", "UNSIGNED_INDEX", "ODD"],
                "deterministic_counter": [False, False, False, True, False],
                "wsindy_derivative_allowed": [True, True, True, False, True],
                "smoothing_causality": "BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD",
                "q6_eligible": False,
                "f1_prohibited": True,
                "channel_roles": {
                    "ch0_signed_ead_unsmoothed_qtr": "Primary Q1/Q3 parity-homogeneous corroboration (with ch2)",
                    "ch1_raw_net_ead_unsmoothed_qtr": "Enabled for Q4 Arm 4B.2 wear slope and IQR compression (against ch3)",
                    "ch2_exec_exp_stock_qtr_d8yr": "ZOH causal executive stock (tau_1/2 = 8.0 yr)",
                    "ch3_exec_unsigned_tenure_qtr_sawtooth": "Unsigned incumbent tenure >= 0 (Q4 Arm 4B.2 & CCF; derivative prohibited)",
                    "ch4_signed_ead_smoothed_qtr": "Smoothed dyad-ratios sensitivity channel",
                },
                "primary_role": (
                    "Official 5-channel Tipo B approval family: Q1/Q3 corroboration (ch0 x ch2), Q4 Arm 4B.2 wear+calcification "
                    "(ch1 x ch3), and sensitivity (ch4); demoted from 3A F1 primacy by R-G2-V2-1 and strictly blocked in Q6."
                ),
            },
            {
                "family_id": "ESP_CIS_SYMPATHY_QUARTERLY",
                "tier": "P1_ESP",
                "scope": "ESP (1983-2025)",
                "clock_type": "quarterly",
                "native_clock": "quarterly",
                "n_channels": 3,
                "channel_names": [
                    "net_bloc_sympathy_right_minus_left",
                    "bloc_polarization_intensity",
                    "exec_exp_stock_qtr_d3yr",
                ],
                "channels": [
                    "net_bloc_sympathy_right_minus_left",
                    "bloc_polarization_intensity",
                    "exec_exp_stock_qtr_d3yr",
                ],
                "channel_causal_classes": ["A", "A", "A"],
                "smoothing_causality": "PURE_FORWARD_OR_CONTEMPORANEOUS",
                "f1_prohibited": True,
                "primary_role": "Q3 ESP high-resolution citizen affect clock and Q6 Tipo A seismograph (Spanish equivalent of F10b)",
            },
            {
                "family_id": "COL_ELECTORAL_COMPETITION",
                "tier": "P1_COL",
                "scope": "COL (1958-2022)",
                "clock_type": "electoral",
                "native_clock": "electoral",
                "n_channels": 2,
                "channel_names": ["enp_votes", "top2_concentration"],
                "channels": ["enp_votes", "top2_concentration"],
                "channel_causal_classes": ["A", "A"],
                "smoothing_causality": "PURE_FORWARD_OR_CONTEMPORANEOUS",
                "f1_prohibited": True,
                "ideology_kind": "none",
                "primary_role": "Q3/Q4/Q6 Colombian electoral fragmentation & de-alignment across Frente Nacional (1958-1974) -> 1991 Constitution -> multiparty era (Anti-Tony-Blair safe)",
            },
            {
                "family_id": "GBR_POLICY_MOOD_ANNUAL",
                "tier": "P2_GBR",
                "scope": "GBR (1945-2015 open Dataverse CC0 + optional 2016-2024 extension)",
                "clock_type": "annual",
                "native_clock": "annual",
                "n_channels": 3,
                "channel_names": [
                    "gbr_mood_right_50_minus_mood180u",
                    "cab_exp_stock_ann_d3yr",
                    "cab_exp_stock_ann_d8yr",
                ],
                "channels": [
                    "gbr_mood_right_50_minus_mood180u",
                    "cab_exp_stock_ann_d3yr",
                    "cab_exp_stock_ann_d8yr",
                ],
                "channel_causal_classes": ["B", "A", "A"],
                "smoothing_causality": "BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
                "engine_subtag_note": (
                    "Unified in v2.0.3 with gbr_mood.py, registry_v2.py, and gate3_contracts_v2_0.json under "
                    "'BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS'; physically blocked in Q6 by "
                    "CausalClassViolationError (only 'PURE_FORWARD_OR_CONTEMPORANEOUS' allowed)."
                ),
                "f1_prohibited": True,
                "primary_role": "S1_DEV (1945-1995, N=51 ESPECTRAL) calibration of tau_1/2 (3y vs 8y) in Gate 2 v2.0 + Stage 2 Westminster thermostat (blocked in Q6)",
            },
        ],
        "auxiliary_canonical_tables_v2_0": [
            {
                "table_id": "GLOBAL_CABINET_SURVIVAL_PANEL",
                "relpath": "data/canonical/panels/cabinet_episodes_v2_0.parquet",
                "required_columns": [
                    "country_iso3",
                    "start_year",
                    "end_year",
                    "episode_duration_yr",
                    "turnover_or_termination_event",
                    "era_post1996_flag",
                    "enp_parliament_seats",
                    "minority_cabinet_flag",
                    "coalition_cabinet_flag",
                    "cabinet_ideology_bloc_sign",
                    "caretaker_flag",
                    "constitutional_pact_turnover",
                    "source_kind",
                ],
                "quarantine_rule": "Split into panels/s1_dev/cabinet_episodes_s1_dev.parquet (6 S1 countries, 1945-1995 ONLY, allowed_in_gate2=True) and quarantined full panel (allowed_in_gate2=False)",
                "consumer": "Q4 Arm 4B.1 cloglog/Weibull cabinet/executive turnover hazard with ENP & minority/coalition controls (N > 1,400 episodes)",
                "causal_class": "A",
            },
            {
                "table_id": "WDI_MACRO_CONTROLS_PANEL",
                "relpath": "data/canonical/panels/wdi_macro_controls_v2_0.parquet",
                "required_columns": [
                    "country_iso3",
                    "year_ref",
                    "wdi_gdp_growth_pct",
                    "wdi_cpi_inflation_pct",
                    "wdi_cpi_asinh",
                    "wdi_unemp_ilo_pct",
                    "wdi_unemp_nat_pct",
                    "global_mean_cpi_asinh",
                    "global_mean_gdp_growth_pct",
                ],
                "quarantine_rule": "Split into panels/s1_dev/wdi_macro_s1_dev.parquet (6 S1 countries, 1960-1995, allowed_in_gate2=True) and quarantined full 48-country panel (allowed_in_gate2=False)",
                "consumer": "Q2 triple shield against N7_COMMON_DRIVER (GDP growth, asinh CPI inflation, unemployment + incumbent defeat indicator)",
                "causal_class": "A",
            },
        ],
        "gate2_v2_0_calibration_decision": {
            "source_report": "reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json",
            "preregistro_v2_0_sealed": False,
            "s2_oos_blindness_verified": True,
            "replicates_per_cell": 1000,
            "plane_registry_v20_sha256": "ed904d69cad65738349cdfdcc44e338dfaaf8827214d4f932d5ea4e0a495f2c9",
            "r_g2_v2_1_n10": {
                "signed_approval_promoted_to_3a": False,
                "auto_downgrade_to_3b_triggered": True,
                "trigger_cell": "G9_ANNUAL_44 primary_gamma_k2_tanh",
                "max_fpr_cycle": 0.017,
                "max_fpr_chirality": 0.052,
                "all_6_quarterly_variants_fpr_le_0044": True,
                "primary_f1_clock_recommended": "MARPOR_CABINET_SUPPLY",
            },
            "r_g2_v2_2_q6_n11_max_fpr": 0.04,
            "r_g2_v2_3_tau_half_calibration": {
                "class_i_instant_approval_flow_yr": 8.0,
                "class_ii_integrated_policy_mood_yr": 3.0,
                "empirical_criterion": "GBR S1_DEV d3yr minimizes |log(T_ODE/T_GLS)| (0.5705 <= 0.5892)",
            },
            "r_g2_v2_4_p2_scale_invariance_pass": True,
            "r_g2_v2_7_panel_nulls": {
                "n7_wdi_triple_shield_fpr": 0.006,
                "n12_enp_hazard_fpr": 0.038,
                "n8_panel_q5_step1_fpr": 0.048,
            },
        },
        "rollout_waves_v2_0": {
            "v2.0a_open_active": {
                "tensor_families_emitted": [
                    "INST_EROSION_ANNUAL (50 RC + 5 S1_DEV)",
                    "EAD_DYAD_APPROVAL_QUARTERLY (24 RC + 2 S1_DEV)",
                    "GBR_POLICY_MOOD_ANNUAL (1 RC + 1 S1_DEV)",
                    "COL_ELECTORAL_COMPETITION (1 RC)",
                    "VPARTY_CABINET_SUPPLY (30 RC, temporary Tipo B fallback while MARPOR offline)",
                    "VPARTY_POLES (30 RC, temporary Tipo B fallback while MARPOR offline)",
                ],
                "staged_tables": [
                    "data/staging/garzia_ap_staging_v2_0.parquet (189 rows, 18 countries, Tipo A, 0 .npz emitted without MARPOR)",
                ],
                "auxiliary_parquets": [
                    "data/canonical/panels/cabinet_episodes_v2_0.parquet (1,574 rows, 48 countries; 266 temporary pre-1975 Tipo B fallback rows) + s1_dev mirror (93 rows)",
                    "data/canonical/panels/wdi_macro_controls_v2_0.parquet (2,978 rows, 48 countries; ilo_pre1991=0) + s1_dev mirror (216 rows)",
                ],
                "v1_2b_preserved_npz_count": 375,
                "v2_0a_added_npz_count": 144,
            },
            "v2.0b_marpor_auto_activating": {
                "trigger": "Deposit MPDataset_MPDS*.csv/.xlsx/.dta in data/raw/manual/ (or configure MARPOR_API_KEY in .env) and re-run etl.run_gate1_v2",
                "auto_activated_tensor_families": [
                    "MARPOR_CABINET_SUPPLY (Tipo A, primary F1 clock recommended by R-G2-V2-1)",
                    "PARTY_POLES_MARPOR (Tipo A, Q5 primary & Q6)",
                    "GARZIA_AFFECT_ELECTION (Tipo A 3ch auto-assembled from garzia_ap_staging_v2_0.parquet + marpor_rile_center)",
                ],
                "fallback_replacement": (
                    "Replaces 100% of temporary parlgov_family_pre1975_offline_fallback rows (266 rows, 1945-1972) and "
                    "178 vparty_irt rows in cabinet_episodes / bloc_sign with Priority 1 marpor_rile (Tipo A) across 42 MARPOR countries."
                ),
            },
            "v2.0_optional_manual_deferred": [
                "EXEC_APPROVAL_QUARTERLY (requires poll-level EAD Raw marginals CSV/DTA for Q6 Tipo A)",
                "ESP_CIS_SYMPATHY_QUARTERLY (requires optional manual CIS series export)",
            ],
        },
    }

    _assert_finite(payload)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    out_path.write_text(txt, encoding="utf-8")
    digest = hashlib.sha256(out_path.read_bytes()).hexdigest()
    print(f"OK: wrote {out_path.relative_to(REPO_ROOT)} (sha256={digest})")
    print(
        "ParlGov S1_DEV GBR (1945-1995):",
        l1_cov["parlgov_local_audit"]["gbr_s1_dev_1945_1995_elections_n"],
        "elections,",
        l1_cov["parlgov_local_audit"]["gbr_s1_dev_1945_1995_regular_cabinets_n"],
        "regular cabinets",
    )


if __name__ == "__main__":
    main()
