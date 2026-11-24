"""Ensayo integral End-to-End de la oleada `v2.0b_marpor` en `tmp_path` (`W1-C`).

Garantías estrictas (`AGENTS.md` + `WAVE_1.md` §W1-C):
  1. Opera 100 % sobre un repositorio sandbox aislado en `tmp_path` (cero escritura en `data/`,
     `docs/` o `reports/` reales; cero lectura de tensores o datos crudos `S2_OOS` reales).
  2. Genera `MPDataset_MPDS2025a_rehearsal.csv` sintético realista multi-país (`WEST`: `GBR, ESP, DEU, SWE, FRA`;
     `LATAM`: `COL, CRI, CHL, URY`; `CEE`: `POL, CZE`, más `USA` para auditar segregación benchmark),
     incluyendo columnas `per*` para `RILE` + `GALTAN`, `edate`, `date`, `party`, `pervote`, `presvote`,
     `absseat`, `totseats`, `total`.
  3. Verifica ingesta `MARPOR` (`MARPOR_CABINET_SUPPLY`, `PARTY_POLES_MARPOR`) + auto-ensamblaje
     `GARZIA_AFFECT_ELECTION` `3ch` `Tipo A` + `cabinet_episodes` (`0` filas `parlgov_family_pre1975_offline_fallback`
     en gabinetes cubiertos por `MARPOR`) + `splits_manifest_v2_0.json` con `wave == "v2.0b_marpor"`.
  4. Ejecuta `seal_preregistro_v20(..., allow_wave_override=False)`, `verify_preregistro_v20_seal`,
     `run_chamber_3a_v2`, `run_chamber_3b_v2_scan` y `compile_stage2_global_report` (`b_base=49, b_max=99`,
     `1` hilo), verificando todos los invariantes confirmatorios y el sello `SHA-256` del informe final.
"""

from __future__ import annotations

import hashlib
import json
import math
import shutil
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd
import pytest

from etl.connectors.col_kit import extract_col_electoral_competition_long
from etl.connectors.ead_approval import extract_ead_dyad_approval_long, probe_ead_v3
from etl.connectors.garzia_ap import GARZIA_COUNTRY_TO_ISO3, extract_garzia_staging_and_tensor
from etl.connectors.gbr_mood import extract_gbr_policy_mood_long
from etl.connectors.marpor import (
    GALTAN_GAL_COLS,
    GALTAN_TAN_COLS,
    MARPOR_COUNTRY_TO_ISO3,
    RILE_LEFT_COLS,
    RILE_RIGHT_COLS,
    extract_marpor_cabinet_supply_v2,
    extract_party_poles_marpor_v2,
    fetch_marpor_v2,
)
from etl.connectors.wdi import build_wdi_macro_controls_panel_v2, load_wdi_lookups
from etl.core.cabinet_panel import build_cabinet_episodes_panel_v2
from etl.core.io import compute_sha256, write_json_lf
from etl.core.registry_v2 import V20_TENSOR_FAMILIES
from etl.core.splits import verify_splits_manifest_seal, write_splits_manifest_with_seal
from etl.run_gate1_v2 import USA_STAGE2_ROLE, _emit_v2_family_tensors
from politopus.data_access import DEFAULT_PROJECT_ROOT
from politopus.gate3_v2 import (
    FROZEN_ENGINE_MODULES_V20,
    CausalClassViolationError,
    run_gate3_v2_preflight,
    seal_preregistro_v20,
    verify_preregistro_v20_seal,
)
from politopus.gate3_v2.chamber_3a_v2 import run_chamber_3a_v2
from politopus.gate3_v2.chamber_3b_v2 import run_chamber_3b_v2_scan
from politopus.gate3_v2.manifesto_q6_v2 import evaluate_single_tensor_q6_v2
from politopus.gate3_v2.report_builder_v2 import compile_stage2_global_report
from politopus.gate3_v2.vault_loader_v2 import load_stage2_vault_bundle
from politopus.io_utils import sha256_file

VIRGIN_REHEARSAL_11: Tuple[str, ...] = (
    "GBR",
    "ESP",
    "DEU",
    "SWE",
    "FRA",
    "COL",
    "CRI",
    "CHL",
    "URY",
    "POL",
    "CZE",
)
ALL_REHEARSAL_COUNTRIES: Tuple[str, ...] = VIRGIN_REHEARSAL_11 + ("USA",)
PARLGOV_REHEARSAL_7: Tuple[str, ...] = ("GBR", "ESP", "DEU", "SWE", "FRA", "POL", "CZE")
PRES_REHEARSAL_5: Tuple[str, ...] = ("COL", "CRI", "CHL", "URY", "USA")

ISO3_TO_MARPOR_CODE: Dict[str, int] = {v: k for k, v in MARPOR_COUNTRY_TO_ISO3.items()}
ISO3_TO_GARZIA_CODE: Dict[str, int] = {v: k for k, v in GARZIA_COUNTRY_TO_ISO3.items()}


def _det_rng(label: str) -> np.random.Generator:
    digest = hashlib.blake2b(f"W1C_REHEARSAL|{label}".encode("utf-8"), digest_size=8).digest()
    seed_u64 = int.from_bytes(digest, "little")
    return np.random.default_rng(seed_u64)


def _copy_static_governance_anchors_to_sandbox(sandbox_root: Path) -> None:
    """Copia únicamente anclas constitucionales, contratos JSON y los 20 módulos `.py` congelados (0 datos S2_OOS)."""
    rel_files: List[str] = [
        "Manifiesto.md",
        "docs/PREREGISTRO_v1.2_USA.json",
        "docs/PREREGISTRO_v1.2_USA.sha256",
        "reports/gate3_design/v2_0/gate3_contracts_v2_0.json",
        "reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json",
        *FROZEN_ENGINE_MODULES_V20,
    ]
    for rel in rel_files:
        src = DEFAULT_PROJECT_ROOT / rel
        dst = sandbox_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)


def _election_years_for_iso(iso: str) -> List[int]:
    if iso in {"GBR", "DEU", "SWE", "FRA", "CRI", "USA"}:
        # 19 elecciones regulares (1950..2022) -> incluye pre-1975 y post-1996
        return list(range(1950, 2023, 4))
    if iso == "ESP":
        return [1977, 1979, 1982, 1986, 1989, 1993, 1996, 2000, 2004, 2008, 2011, 2015, 2016, 2019, 2023]
    if iso == "COL":
        # Incluye Frente Nacional (1962, 1966, 1970) + 12 elecciones competitivas post-1974 (1978..2022)
        return [1962, 1966, 1970] + list(range(1978, 2023, 4))
    if iso in {"CHL", "URY"}:
        # 12 elecciones competitivas (1985..2023 aprox cada ~3-4 años)
        return [1985, 1989, 1993, 1996, 1999, 2002, 2005, 2009, 2013, 2017, 2020, 2023]
    if iso in {"POL", "CZE"}:
        # 12 elecciones parlamentarias post-1990 (1990..2023 cada 3 años)
        return list(range(1990, 2024, 3))
    raise ValueError(f"País inesperado en ensayo: {iso}")


def _write_rehearsal_mpds_and_parlgov_and_partyfacts(sandbox_root: Path) -> Path:
    """
    Genera en `sandbox_root`:
      - `data/raw/manual/MPDataset_MPDS2025a_rehearsal.csv` (11 países vírgenes + USA)
      - `data/raw/parlgov/{view_party.csv, view_election.csv, view_cabinet.csv}` (7 países parlamentarios)
      - `data/raw/partyfacts/partyfacts-external-parties.csv` (puente explícito para POL y CZE sin cmp directo)
    """
    manual_dir = sandbox_root / "data" / "raw" / "manual"
    parlgov_dir = sandbox_root / "data" / "raw" / "parlgov"
    pf_dir = sandbox_root / "data" / "raw" / "partyfacts"
    manual_dir.mkdir(parents=True, exist_ok=True)
    parlgov_dir.mkdir(parents=True, exist_ok=True)
    pf_dir.mkdir(parents=True, exist_ok=True)

    all_per_cols = sorted(
        set(RILE_RIGHT_COLS) | set(RILE_LEFT_COLS) | set(GALTAN_TAN_COLS) | set(GALTAN_GAL_COLS)
    )

    mpds_rows: List[Dict[str, Any]] = []
    pg_party_rows: List[Dict[str, Any]] = []
    pg_elec_rows: List[Dict[str, Any]] = []
    pg_cab_rows: List[Dict[str, Any]] = []
    pf_rows: List[Dict[str, Any]] = []

    elec_id_seq = 1000
    cab_id_seq = 5000

    for idx_c, iso in enumerate(ALL_REHEARSAL_COUNTRIES):
        rng = _det_rng(f"mpds_{iso}")
        m_code = ISO3_TO_MARPOR_CODE[iso]
        cmp_left = m_code * 1000 + 320
        cmp_right = m_code * 1000 + 620
        cmp_center = m_code * 1000 + 420

        pg_left = (idx_c + 1) * 100 + 1
        pg_right = (idx_c + 1) * 100 + 2
        pg_center = (idx_c + 1) * 100 + 3

        if iso in PARLGOV_REHEARSAL_7:
            # En POL y CZE dejamos cmp vacío en view_party.csv para ejercitar también el puente PartyFacts
            use_pf_only = iso in {"POL", "CZE"}
            pg_party_rows.extend(
                [
                    {
                        "party_id": pg_left,
                        "cmp": math.nan if use_pf_only else cmp_left,
                        "chess": math.nan,
                        "family_name_short": "soc",
                    },
                    {
                        "party_id": pg_right,
                        "cmp": math.nan if use_pf_only else cmp_right,
                        "chess": math.nan,
                        "family_name_short": "con",
                    },
                    {
                        "party_id": pg_center,
                        "cmp": math.nan if use_pf_only else cmp_center,
                        "chess": math.nan,
                        "family_name_short": "lib",
                    },
                ]
            )
            if use_pf_only:
                for k_p, (pg_id, cmp_id) in enumerate(
                    ((pg_left, cmp_left), (pg_right, cmp_right), (pg_center, cmp_center)), start=1
                ):
                    pf_id = m_code * 100 + k_p
                    pf_rows.append({"dataset_key": "parlgov", "dataset_party_id": str(pg_id), "partyfacts_id": pf_id})
                    pf_rows.append({"dataset_key": "manifesto", "dataset_party_id": str(cmp_id), "partyfacts_id": pf_id})

        yrs = _election_years_for_iso(iso)
        if iso == "GBR":
            # Fila pre-1945 adicional para verificar que la guarda Anti-Tony-Blair pre-1945 la excluye
            yrs_mpds = [1935] + yrs
        else:
            yrs_mpds = list(yrs)

        for e_k, yr in enumerate(yrs_mpds):
            cyc = math.sin(2.0 * math.pi * float(yr - 1950) / 18.0 + 0.35 * idx_c)
            # Alternancia realista izquierda/derecha + modulación suave
            left_wins = (e_k % 2 == 0)
            v_left = 46.0 + 4.0 * cyc if left_wins else 34.0 + 3.0 * cyc
            v_right = 34.0 - 3.0 * cyc if left_wins else 47.0 - 4.0 * cyc
            v_center = max(6.0, 100.0 - v_left - v_right)

            # En GBR 1998 (~New Labour) probamos cambio dinámico de signo del partido laborista
            r_left = 3.5 if (iso == "GBR" and yr == 1998) else (-24.0 + 6.0 * cyc + float(rng.normal(0.0, 1.2)))
            r_right = 25.0 + 6.0 * cyc + float(rng.normal(0.0, 1.2))
            r_center = -2.0 + 4.0 * cyc + float(rng.normal(0.0, 0.8))

            party_specs = (
                (cmp_left, pg_left, "LEFT", v_left, r_left, 4.0, 16.0),
                (cmp_right, pg_right, "RIGHT", v_right, r_right, 17.0, 4.0),
                (cmp_center, pg_center, "CENT", v_center, r_center, 7.0, 12.0),
            )

            edate_mpds = f"15/06/{yr}"
            edate_iso = f"{yr}-06-15"
            date_int = yr * 100 + 6
            tot_seats = 300

            for cmp_id, _, _, pv, rile_v, tan_v, gal_v in party_specs:
                row = {c: 0.0 for c in all_per_cols}
                # Repartir RILE y GALTAN en columnas per* oficiales (per601 está en ambos; usamos per401/per404 y per608/per501)
                if rile_v >= 0.0:
                    row["per401"] = round(abs(rile_v) + 8.0, 4)
                    row["per404"] = 8.0
                else:
                    row["per401"] = 8.0
                    row["per404"] = round(abs(rile_v) + 8.0, 4)
                row["per608"] = round(tan_v, 4)
                row["per501"] = round(gal_v, 4)
                computed_rile = round(row["per401"] - row["per404"], 4)

                is_pres = iso in PRES_REHEARSAL_5
                pres_v = round(pv, 3) if is_pres else math.nan
                seats_i = max(1, int(round(tot_seats * (pv / 100.0))))

                mpds_rows.append(
                    {
                        **row,
                        "country": m_code,
                        "edate": edate_mpds,
                        "date": date_int,
                        "party": cmp_id,
                        "pervote": round(pv, 3),
                        "presvote": pres_v,
                        "absseat": seats_i,
                        "totseats": tot_seats,
                        "rile": computed_rile,
                        "markeco": round(row["per401"], 4),
                        "planeco": round(row["per404"], 4),
                        "total": 450,
                    }
                )

            if iso in PARLGOV_REHEARSAL_7 and yr >= 1945:
                elec_id_seq += 1
                cab_id_seq += 1
                c_start = f"{yr}-07-01"
                # Alternar gabinete mayoritario unipartidista vs coalición con socio centrista (fricción 3B.2)
                use_coalition = (e_k % 3 == 1)
                for _, pg_id, p_short, pv, _, _, _ in party_specs:
                    seats_i = max(1, int(round(tot_seats * (pv / 100.0))))
                    pg_elec_rows.append(
                        {
                            "country_name_short": iso,
                            "election_type": "parliament",
                            "election_id": elec_id_seq,
                            "election_date": edate_iso,
                            "party_id": pg_id,
                            "party_name_short": f"{iso}_{p_short}",
                            "vote_share": round(pv, 3),
                            "seats": seats_i,
                            "seats_total": tot_seats,
                        }
                    )
                    if left_wins:
                        in_cab = 1 if (pg_id == pg_left or (use_coalition and pg_id == pg_center)) else 0
                        is_pm = 1 if pg_id == pg_left else 0
                    else:
                        in_cab = 1 if (pg_id == pg_right or (use_coalition and pg_id == pg_center)) else 0
                        is_pm = 1 if pg_id == pg_right else 0
                    pg_cab_rows.append(
                        {
                            "country_name_short": iso,
                            "election_date": edate_iso,
                            "start_date": c_start,
                            "cabinet_name": f"{iso}_CAB_{yr}",
                            "caretaker": 0,
                            "cabinet_party": in_cab,
                            "prime_minister": is_pm,
                            "seats": seats_i,
                            "election_seats_total": tot_seats,
                            "party_name_short": f"{iso}_{p_short}",
                            "election_id": elec_id_seq,
                            "cabinet_id": cab_id_seq,
                            "party_id": pg_id,
                        }
                    )

    mpds_path = manual_dir / "MPDataset_MPDS2025a_rehearsal.csv"
    pd.DataFrame(mpds_rows).to_csv(mpds_path, index=False, lineterminator="\n")
    pd.DataFrame(pg_party_rows).to_csv(parlgov_dir / "view_party.csv", index=False, lineterminator="\n")
    pd.DataFrame(pg_elec_rows).to_csv(parlgov_dir / "view_election.csv", index=False, lineterminator="\n")
    pd.DataFrame(pg_cab_rows).to_csv(parlgov_dir / "view_cabinet.csv", index=False, lineterminator="\n")
    pd.DataFrame(pf_rows).to_csv(pf_dir / "partyfacts-external-parties.csv", index=False, lineterminator="\n")
    return mpds_path


def _write_rehearsal_dpi_garzia_ead_col_gbr_wdi(sandbox_root: Path) -> None:
    """Escribe fixtures sintéticos limpios para DPI, Garzia, EAD 3.0, COL CEDE, GBR Mood y WDI."""
    manual_dir = sandbox_root / "data" / "raw" / "manual"
    garzia_dir = sandbox_root / "data" / "raw" / "garzia"
    gbr_dir = sandbox_root / "data" / "raw" / "gbr_mood"
    wdi_dir = sandbox_root / "data" / "raw" / "wdi"
    for d in (manual_dir, garzia_dir, gbr_dir, wdi_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. DPI2023_rehearsal.csv (1975..2023 para todos los países presidenciales + respaldo parlamentario)
    dpi_rows: List[Dict[str, Any]] = []
    for idx_c, iso in enumerate(ALL_REHEARSAL_COUNTRIES):
        term_len = 4
        for yr in range(1975, 2024):
            term_idx = (yr - 1975) // term_len
            yro = (yr - 1975) % term_len + 1
            rlc = "Left" if (term_idx + idx_c) % 2 == 0 else "Right"
            dpi_rows.append(
                {
                    "ifs": iso,
                    "year": yr,
                    "yrsoffc": yro,
                    "execme": f"{iso}_EXEC_{term_idx}",
                    "execrlc": rlc,
                    "frac": 0.62 if (term_idx % 2 == 0) else 0.52,
                    "maj": 0.46 if (term_idx % 3 == 0) else 0.56,
                    "allhouse": 0 if (term_idx % 3 == 0) else 1,
                    "govfrac": 0.35 if (term_idx % 2 == 1) else 0.0,
                    "gov2seat": 25 if (term_idx % 2 == 1) else 0,
                }
            )
    pd.DataFrame(dpi_rows).to_csv(manual_dir / "DPI2023_rehearsal.csv", index=False, lineterminator="\n")

    # 2. Garzia AP (`garzia_ap_6933572.tab` para las 5 democracias WEST vírgenes + USA)
    garzia_rows: List[Dict[str, Any]] = []
    for iso in ("GBR", "ESP", "DEU", "SWE", "FRA", "USA"):
        g_code = ISO3_TO_GARZIA_CODE[iso]
        rng = _det_rng(f"garzia_{iso}")
        for yr in _election_years_for_iso(iso):
            if yr < 1960:
                continue
            pap = 2.4 + 0.6 * abs(math.sin(0.18 * (yr - 1960))) + float(rng.uniform(0.0, 0.25))
            lap = 2.1 + 0.5 * abs(math.cos(0.18 * (yr - 1960))) + float(rng.uniform(0.0, 0.25))
            garzia_rows.append(
                {
                    "COUNTRY": g_code,
                    "YEAR": yr,
                    "PAP_electorate": round(pap, 4),
                    "LAP_electorate": round(lap, 4),
                }
            )
    pd.DataFrame(garzia_rows).to_csv(
        garzia_dir / "garzia_ap_6933572.tab", sep="\t", index=False, lineterminator="\n"
    )

    # 3. EAD 3.0 Quarterly_rehearsal.csv (incluye filas imputadas con app_marginals_obs=0 y series semipres)
    ead_series_name = {
        "GBR": "United Kingdom",
        "ESP": "Spain",
        "DEU": "Germany",
        "SWE": "Sweden",
        "FRA": "France_Pres",
        "COL": "Colombia",
        "CRI": "Costa Rica",
        "CHL": "Chile",
        "URY": "Uruguay",
        "POL": "Poland_Exec",
        "CZE": "Czech Republic_Exec",
        "USA": "United States",
    }
    ead_rows: List[Dict[str, Any]] = []
    for idx_c, iso in enumerate(ALL_REHEARSAL_COUNTRIES):
        rng = _det_rng(f"ead_{iso}")
        y_start = 1990 if iso in {"CHL", "URY", "POL", "CZE"} else 1984
        for yr in range(y_start, 2022):
            for q in (1, 2, 3, 4):
                t_q = yr + (q - 0.5) / 4.0
                wave_v = 12.0 * math.sin(2.0 * math.pi * (t_q - 1984.0) / 8.0 + 0.4 * idx_c)
                app_u = float(np.clip(50.0 + wave_v + rng.normal(0.0, 2.5), 15.0, 85.0))
                dis_u = float(np.clip(45.0 - 0.8 * wave_v + rng.normal(0.0, 2.5), 10.0, 80.0))
                app_s = float(np.clip(50.0 + 0.9 * wave_v, 15.0, 85.0))
                dis_s = float(np.clip(45.0 - 0.75 * wave_v, 10.0, 80.0))
                ead_rows.append(
                    {
                        "qtr": f"{yr}Q{q}",
                        "Country": ead_series_name[iso],
                        "wb_code": iso,
                        "Approval_Not_Smoothed": round(app_u, 4),
                        "Disapproval_Not_Smoothed": round(dis_u, 4),
                        "Approval_Smoothed": round(app_s, 4),
                        "Disapproval_Smoothed": round(dis_s, 4),
                        "app_marginals_obs": 3,
                        "neg_marginals_obs": 3,
                    }
                )
        # Añadir 1 trimestre imputado (obs=0) fuera de rango para verificar que el filtro anti-interpolación lo elimina
        ead_rows.append(
            {
                "qtr": "2022Q1",
                "Country": ead_series_name[iso],
                "wb_code": iso,
                "Approval_Not_Smoothed": 50.0,
                "Disapproval_Not_Smoothed": 45.0,
                "Approval_Smoothed": 50.0,
                "Disapproval_Smoothed": 45.0,
                "app_marginals_obs": 0,
                "neg_marginals_obs": 0,
            }
        )
        # Para FRA añadir una serie señuelo France_PM que debe ser descartada por desambiguación
        if iso == "FRA":
            ead_rows.append(
                {
                    "qtr": "2000Q1",
                    "Country": "France_PM",
                    "wb_code": "FRA",
                    "Approval_Not_Smoothed": 20.0,
                    "Disapproval_Not_Smoothed": 75.0,
                    "Approval_Smoothed": 20.0,
                    "Disapproval_Smoothed": 75.0,
                    "app_marginals_obs": 4,
                    "neg_marginals_obs": 4,
                }
            )
    pd.DataFrame(ead_rows).to_csv(
        manual_dir / "EAD 3.0 Quarterly_rehearsal.csv", index=False, lineterminator="\n"
    )

    # 4. col_cede_rehearsal.csv (1958..2022 -> cubre Frente Nacional + era competitiva con ideology_kind='none')
    col_rows: List[Dict[str, Any]] = []
    for yr in range(1958, 2023, 4):
        s1 = 48.0 - 0.35 * (yr - 1958)
        s2 = 46.0 - 0.30 * (yr - 1958)
        s3 = max(4.0, 100.0 - s1 - s2)
        for p_idx, sh in enumerate((s1, s2, s3), start=1):
            col_rows.append({"year": yr, "party_code": p_idx, "vote_share": round(sh, 3)})
    pd.DataFrame(col_rows).to_csv(manual_dir / "col_cede_rehearsal.csv", index=False, lineterminator="\n")

    # 5. GBR Policy Mood (`gbr_policy_mood_3127850.txt`, 1945..2015)
    gbr_mood_path = gbr_dir / "gbr_policy_mood_3127850.txt"
    if gbr_mood_path.exists() is False:
        gbr_lines = ["year\tmood180_u"]
        for yr in range(1945, 2016):
            mv = 52.0 + 7.5 * math.sin(2.0 * math.pi * (yr - 1945) / 16.0)
            gbr_lines.append(f"{yr}\t{mv:.4f}")
        gbr_mood_path.write_text("\n".join(gbr_lines) + "\n", encoding="utf-8", newline="\n")

    # 6. WDI JSONs (`wdi_*_48.json`: 1960..2024; OIT `SL.UEM.TOTL.ZS` estrictamente solo 1991+)
    indicators = {
        "wdi_sp_pop_totl_48.json": lambda c_i, yr: 10_000_000.0 * (1.0 + 0.2 * c_i) * (1.01 ** (yr - 1960)),
        "wdi_ny_gdp_mktp_kd_zg_48.json": lambda c_i, yr: 2.6 + 1.8 * math.sin(0.35 * (yr - 1960) + 0.2 * c_i),
        "wdi_fp_cpi_totl_zg_48.json": lambda c_i, yr: 4.5 + 3.0 * abs(math.cos(0.25 * (yr - 1960) + 0.3 * c_i)),
        "wdi_sl_uem_totl_zs_48.json": lambda c_i, yr: (
            None if yr < 1991 else 6.8 + 1.5 * math.sin(0.3 * (yr - 1991) + 0.2 * c_i)
        ),
        "wdi_sl_uem_totl_ne_zs_48.json": lambda c_i, yr: (
            5.9 + 1.2 * math.cos(0.3 * (yr - 1960) + 0.2 * c_i) if yr < 1991 else None
        ),
    }
    for fname, val_fn in indicators.items():
        recs: List[Dict[str, Any]] = []
        for c_i, iso in enumerate(ALL_REHEARSAL_COUNTRIES):
            for yr in range(1960, 2025):
                val = val_fn(c_i, yr)
                if val is not None:
                    recs.append({"countryiso3code": iso, "date": str(yr), "value": round(float(val), 5)})
        write_json_lf(wdi_dir / fname, [{"page": 1}, recs])


def _build_synthetic_inst_erosion_long(countries: Sequence[str]) -> pd.DataFrame:
    """Genera `INST_EROSION_ANNUAL` sintético (`v2x_horacc`, `v2x_libdem`) para los países no-USA del ensayo."""
    rows: List[Dict[str, Any]] = []
    for idx_c, iso in enumerate(countries):
        if iso == "USA":
            continue
        rng = _det_rng(f"erosion_{iso}")
        y0 = 1990 if iso in {"POL", "CZE"} else (1985 if iso in {"CHL", "URY"} else (1977 if iso == "ESP" else 1950))
        for yr in range(y0, 2025):
            horacc = 1.15 + 0.28 * math.sin(0.16 * (yr - y0) + 0.3 * idx_c) + float(rng.normal(0.0, 0.03))
            libdem = float(
                np.clip(0.74 + 0.08 * math.cos(0.16 * (yr - y0) + 0.3 * idx_c) + rng.normal(0.0, 0.01), 0.15, 0.94)
            )
            t_yr = float(yr) + 0.9986
            rows.append(
                {
                    "country_iso3": iso,
                    "tensor_family": "INST_EROSION_ANNUAL",
                    "source_id": "vdem_annual",
                    "clock": "annual",
                    "variable": "v2x_horacc",
                    "year_ref": yr,
                    "t_years": t_yr,
                    "value": round(horacc, 5),
                    "se": math.nan,
                    "date_imputed": False,
                    "se_kind": "hybrid_none_and_irt_level_se",
                }
            )
            rows.append(
                {
                    "country_iso3": iso,
                    "tensor_family": "INST_EROSION_ANNUAL",
                    "source_id": "vdem_annual",
                    "clock": "annual",
                    "variable": "v2x_libdem",
                    "year_ref": yr,
                    "t_years": t_yr,
                    "value": round(libdem, 5),
                    "se": 0.025,
                    "date_imputed": False,
                    "se_kind": "hybrid_none_and_irt_level_se",
                }
            )
    return pd.DataFrame(rows)


def test_v20b_marpor_end_to_end_rehearsal_in_tmp_path(tmp_path: Path) -> None:
    # 0. Pre-condición inmutable en el repositorio real
    real_prereg = DEFAULT_PROJECT_ROOT / "docs" / "PREREGISTRO_v2.0_GLOBAL.json"
    real_stage2_dir = DEFAULT_PROJECT_ROOT / "reports" / "gate3_stage2_global"
    assert not real_prereg.exists()
    assert not real_stage2_dir.exists()

    sandbox_root = tmp_path / "sandbox_repo"
    _copy_static_governance_anchors_to_sandbox(sandbox_root)

    # 1. Preparar insumos sintéticos en sandbox_root (0 lectura de datos S2_OOS reales)
    mpds_csv = _write_rehearsal_mpds_and_parlgov_and_partyfacts(sandbox_root)
    _write_rehearsal_dpi_garzia_ead_col_gbr_wdi(sandbox_root)
    assert mpds_csv.name == "MPDataset_MPDS2025a_rehearsal.csv"

    # Verificar que sin MARPOR habría > 0 filas parlgov_family_pre1975_offline_fallback en gabinetes pre-1975
    empty_mpds = tmp_path / "nonexistent_mpds.csv"
    df_cab_offline, _, _ = build_cabinet_episodes_panel_v2(
        sandbox_root, ALL_REHEARSAL_COUNTRIES, explicit_mpds_file=empty_mpds
    )
    offline_pre75_n = int((df_cab_offline["bloc_sign_source"] == "parlgov_family_pre1975_offline_fallback").sum())
    assert offline_pre75_n > 0

    # Verificar que sin MARPOR, Garzia NO ensambla 3ch ni contamina con V-Party
    _, df_garzia_offline_3ch, garzia_offline_meta = extract_garzia_staging_and_tensor(
        sandbox_root, ALL_REHEARSAL_COUNTRIES, marpor_poles_or_election_df=None
    )
    assert df_garzia_offline_3ch.empty
    assert garzia_offline_meta["status"] == "staged_awaiting_marpor_for_3ch_assembly"
    assert garzia_offline_meta["vparty_contamination"] is False

    # 2. Activar autodetección MARPOR v2.0b_marpor en sandbox_root
    marpor_probe = fetch_marpor_v2(sandbox_root)
    assert len(marpor_probe) == 1
    assert marpor_probe[0]["status"] == "ingested_manual"
    active_wave = "v2.0b_marpor" if marpor_probe[0]["status"] in {"downloaded", "ingested_manual"} else "v2.0a_open"
    assert active_wave == "v2.0b_marpor"

    ead_probe = probe_ead_v3(sandbox_root)
    assert ead_probe[0]["status"] == "ingested_manual"

    # Construcción real de paneles WDI y cabinet_episodes con MARPOR activo
    _, wdi_gdp_map = load_wdi_lookups(sandbox_root)
    df_wdi_full, df_wdi_s1 = build_wdi_macro_controls_panel_v2(sandbox_root, ALL_REHEARSAL_COUNTRIES)
    assert int(df_wdi_full.loc[df_wdi_full["year_ref"] < 1991, "wdi_unemp_ilo_pct"].notna().sum()) == 0

    df_cab_full, df_cab_s1, exec_timelines = build_cabinet_episodes_panel_v2(
        sandbox_root, ALL_REHEARSAL_COUNTRIES
    )
    # Invariante clave W1-C: 0 filas parlgov_family_pre1975_offline_fallback en gabinetes cubiertos por MARPOR
    parlgov_covered = df_cab_full[df_cab_full["country_iso3"].isin(PARLGOV_REHEARSAL_7)]
    assert len(parlgov_covered) > 0
    assert int((parlgov_covered["bloc_sign_source"] == "parlgov_family_pre1975_offline_fallback").sum()) == 0
    assert set(parlgov_covered["bloc_sign_source"].unique()) == {"marpor_rile"}
    assert set(parlgov_covered["bloc_sign_causal_class"].unique()) == {"A"}

    # Verificar guarda Frente Nacional COL (1962, 1966, 1970)
    col_pact = df_cab_full[
        (df_cab_full["country_iso3"] == "COL") & (df_cab_full["start_year"].isin([1962, 1966, 1970]))
    ]
    assert len(col_pact) == 3
    assert bool(col_pact["constitutional_pact_turnover"].all()) is True
    assert bool(col_pact["cabinet_ideology_bloc_sign"].isna().all()) is True

    # Extracción real de familias v2.0b_marpor
    df_marpor_poles = extract_party_poles_marpor_v2(sandbox_root, ALL_REHEARSAL_COUNTRIES)
    df_marpor_supply = extract_marpor_cabinet_supply_v2(sandbox_root, ALL_REHEARSAL_COUNTRIES)
    assert set(df_marpor_poles["country_iso3"].unique()) == set(ALL_REHEARSAL_COUNTRIES)
    assert set(df_marpor_supply["country_iso3"].unique()) == set(ALL_REHEARSAL_COUNTRIES)
    # COL MARPOR_CABINET_SUPPLY excluye 1958-1974 y GBR excluye <=1944
    assert int(df_marpor_supply.loc[df_marpor_supply["country_iso3"] == "COL", "year_ref"].min()) >= 1978
    assert int(df_marpor_supply.loc[df_marpor_supply["country_iso3"] == "GBR", "year_ref"].min()) >= 1945

    # Auto-ensamblaje GARZIA_AFFECT_ELECTION 3ch Tipo A puro
    _, df_garzia_3ch, garzia_meta = extract_garzia_staging_and_tensor(
        sandbox_root, ALL_REHEARSAL_COUNTRIES, marpor_poles_or_election_df=df_marpor_poles
    )
    assert garzia_meta["status"] == "assembled_3ch_tipo_a_with_marpor"
    assert garzia_meta["vparty_contamination"] is False
    assert garzia_meta["assembled_3ch_countries_count"] == 6  # GBR, ESP, DEU, SWE, FRA + USA
    assert set(df_garzia_3ch["variable"].unique()) == {
        "marpor_rile_center",
        "pap_electorate",
        "lap_electorate",
    }

    df_ead_v2, ead_meta = extract_ead_dyad_approval_long(sandbox_root, ALL_REHEARSAL_COUNTRIES, exec_timelines)
    assert ead_meta["dropped_imputed_rows_count"] == len(ALL_REHEARSAL_COUNTRIES)
    assert ead_meta["semi_pres_disambiguation"]["FRA"] == "France_Pres"
    assert ead_meta["semi_pres_disambiguation"]["POL"] == "Poland_Exec"
    assert ead_meta["semi_pres_disambiguation"]["CZE"] == "Czech Republic_Exec"

    df_col_comp, col_meta = extract_col_electoral_competition_long(sandbox_root, ALL_REHEARSAL_COUNTRIES)
    assert col_meta["frente_nacional_anti_blair_safe"] is True
    assert col_meta["ideology_kind"] == "none"

    df_gbr_mood, gbr_mood_meta = extract_gbr_policy_mood_long(
        sandbox_root, ALL_REHEARSAL_COUNTRIES, exec_timelines.get("GBR", [])
    )
    df_erosion = _build_synthetic_inst_erosion_long(ALL_REHEARSAL_COUNTRIES)

    # Persistir paneles Parquet y emitir tensores .npz canónicos en sandbox_root
    canon_root = sandbox_root / "data" / "canonical"
    panels_dir = canon_root / "panels"
    s1_panels_dir = panels_dir / "s1_dev"
    panels_dir.mkdir(parents=True, exist_ok=True)
    s1_panels_dir.mkdir(parents=True, exist_ok=True)

    wdi_full_p = panels_dir / "wdi_macro_controls_v2_0.parquet"
    wdi_s1_p = s1_panels_dir / "wdi_macro_s1_dev.parquet"
    cab_full_p = panels_dir / "cabinet_episodes_v2_0.parquet"
    cab_s1_p = s1_panels_dir / "cabinet_episodes_s1_dev.parquet"
    df_wdi_full.to_parquet(wdi_full_p, index=False)
    df_wdi_s1.to_parquet(wdi_s1_p, index=False)
    df_cab_full.to_parquet(cab_full_p, index=False)
    df_cab_s1.to_parquet(cab_s1_p, index=False)

    ead_causal_overrides = {
        iso_k: ("B", "B", str(st_cc), "A", "B")
        for iso_k, st_cc in ead_meta.get("stock_causal_class_by_iso", {}).items()
    }
    gbr_causal_overrides = (
        {
            "GBR": (
                "B",
                str(gbr_mood_meta.get("stock_causal_class", "A")),
                str(gbr_mood_meta.get("stock_causal_class", "A")),
            )
        }
        if not df_gbr_mood.empty
        else None
    )

    emitted_entries: List[Dict[str, Any]] = []
    for fam_id, df_fam, ov_cc, ex_m in (
        ("MARPOR_CABINET_SUPPLY", df_marpor_supply, None, None),
        ("PARTY_POLES_MARPOR", df_marpor_poles, None, None),
        ("GARZIA_AFFECT_ELECTION", df_garzia_3ch, None, None),
        ("EAD_DYAD_APPROVAL_QUARTERLY", df_ead_v2, ead_causal_overrides, None),
        (
            "COL_ELECTORAL_COMPETITION",
            df_col_comp,
            None,
            {"COL": {"frente_nacional_guard": "ideology_kind_none_1958_1974"}},
        ),
        ("GBR_POLICY_MOOD_ANNUAL", df_gbr_mood, gbr_causal_overrides, None),
        ("INST_EROSION_ANNUAL", df_erosion, None, None),
    ):
        if df_fam.empty:
            continue
        em, _ = _emit_v2_family_tensors(
            project_root=sandbox_root,
            df_family=df_fam,
            spec=V20_TENSOR_FAMILIES[fam_id],
            rc_map={},
            r2_map={},
            transition_map={},
            conflict_map={},
            wdi_gdp_map=wdi_gdp_map,
            mad_gdp_map={},
            existing_v12_relpaths=set(),
            per_iso_channel_causal_override=ov_cc,
            per_iso_extra_meta=ex_m,
        )
        emitted_entries.extend(em)

    parquet_entries = [
        {
            "relpath": wdi_full_p.relative_to(sandbox_root).as_posix(),
            "sha256": compute_sha256(wdi_full_p),
            "artifact_kind": "parquet",
            "table_id": "WDI_MACRO_CONTROLS_PANEL",
            "rows": int(len(df_wdi_full)),
            "countries_n": int(df_wdi_full["country_iso3"].nunique()),
            "allowed_in_gate2": False,
            "split_visibility": "QUARANTINED_AGGREGATE_OR_PANEL",
            "wave": active_wave,
        },
        {
            "relpath": wdi_s1_p.relative_to(sandbox_root).as_posix(),
            "sha256": compute_sha256(wdi_s1_p),
            "artifact_kind": "parquet",
            "table_id": "WDI_MACRO_CONTROLS_PANEL_S1_DEV",
            "rows": int(len(df_wdi_s1)),
            "countries_n": int(df_wdi_s1["country_iso3"].nunique()),
            "allowed_in_gate2": True,
            "gate2_bucket": "s1_dev_v20_ext",
            "split_visibility": "S1_DEV",
            "wave": active_wave,
        },
        {
            "relpath": cab_full_p.relative_to(sandbox_root).as_posix(),
            "sha256": compute_sha256(cab_full_p),
            "artifact_kind": "parquet",
            "table_id": "GLOBAL_CABINET_SURVIVAL_PANEL",
            "rows": int(len(df_cab_full)),
            "countries_n": int(df_cab_full["country_iso3"].nunique()),
            "allowed_in_gate2": False,
            "split_visibility": "QUARANTINED_AGGREGATE_OR_PANEL",
            "wave": active_wave,
        },
        {
            "relpath": cab_s1_p.relative_to(sandbox_root).as_posix(),
            "sha256": compute_sha256(cab_s1_p),
            "artifact_kind": "parquet",
            "table_id": "GLOBAL_CABINET_SURVIVAL_PANEL_S1_DEV",
            "rows": int(len(df_cab_s1)),
            "countries_n": int(df_cab_s1["country_iso3"].nunique()),
            "allowed_in_gate2": True,
            "gate2_bucket": "s1_dev_v20_ext",
            "split_visibility": "S1_DEV",
            "wave": active_wave,
        },
    ]

    splits_v2_path = canon_root / "splits_manifest_v2_0.json"
    write_splits_manifest_with_seal(
        splits_v2_path,
        sorted(emitted_entries + parquet_entries, key=lambda d: str(d["relpath"])),
        manifest_version="gate1_splits_v2.0",
        wave=active_wave,
        extra_top_level={"usa_stage2_role": USA_STAGE2_ROLE},
    )
    man_loaded = verify_splits_manifest_seal(splits_v2_path)
    assert man_loaded["wave"] == "v2.0b_marpor"

    # 3. Sellado criptográfico sin override (allow_wave_override=False) + verificación
    seal_res = seal_preregistro_v20(sandbox_root, allow_wave_override=False)
    assert seal_res["sealed"] is True
    assert seal_res["active_wave"] == "v2.0b_marpor"
    assert seal_res["signed_approval_promoted_to_3a"] is False

    ver_res = verify_preregistro_v20_seal(sandbox_root)
    assert ver_res["verified"] is True
    assert ver_res["prereg"]["stage_contract"]["wave_override_used"] is False

    ctx = run_gate3_v2_preflight(sandbox_root, require_sealed_prereg=True)
    assert ctx.prereg_sealed is True
    assert ctx.frozen_modules_verified_count == 20

    # Verificar que la bóveda carga limpiamente desde disco en sandbox_root y bloquea EAD en Q6
    vault_bundle = load_stage2_vault_bundle(
        project_root=sandbox_root, mode="stage2_global", contracts=ctx.contracts
    )
    assert vault_bundle.active_wave == "v2.0b_marpor"
    assert vault_bundle.audit.gate2_slices_skipped_count > 0
    assert all(ts.country_iso3 != "USA" for ts in vault_bundle.virgin_47_rc_tensors)
    assert len(vault_bundle.usa_benchmark_tensors) >= 3

    garzia_rc = [ts for ts in vault_bundle.virgin_47_rc_tensors if ts.family == "GARZIA_AFFECT_ELECTION"]
    assert len(garzia_rc) == 5
    for g_ts in garzia_rc:
        assert g_ts.channel_names == ("marpor_rile_center", "pap_electorate", "lap_electorate")
        assert g_ts.causal_class == "A"
        assert g_ts.channel_causal_classes == ("A", "A", "A")

    ead_rc = [ts for ts in vault_bundle.virgin_47_rc_tensors if ts.family == "EAD_DYAD_APPROVAL_QUARTERLY"]
    assert len(ead_rc) == 11
    with pytest.raises(CausalClassViolationError):
        evaluate_single_tensor_q6_v2(ead_rc[0], contracts=ctx.contracts, b_base=19, b_max=19)

    # 4. Ejecución de Cámara 3A (workers=1, b_base=49, b_max=99) + Cámara 3B + Compilación Informe
    stage_out = sandbox_root / "reports" / "gate3_stage2_global"
    res_3a = run_chamber_3a_v2(
        ctx,
        stage_root=stage_out,
        workers=1,
        b_base_override=49,
        b_max_override=99,
    )
    assert res_3a["status"] == "SEALED_CHAMBER_3A_V2"
    assert res_3a["n_primary_f1_countries"] == 11

    spells_3a = json.loads((stage_out / "chamber_3a" / "3a_spell_results.json").read_text(encoding="utf-8"))
    fdr_3a = json.loads((stage_out / "chamber_3a" / "3a_fdr_ledger.json").read_text(encoding="utf-8"))
    verdicts_3a = json.loads((stage_out / "chamber_3a" / "3a_manifesto_verdicts.json").read_text(encoding="utf-8"))
    usa_bench_3a = json.loads(
        (stage_out / "chamber_3a" / "3a_usa_post_stage1_benchmark.json").read_text(encoding="utf-8")
    )

    # MARPOR_CABINET_SUPPLY entra como único reloj primario F1 en los 11 países; COL_ELECTORAL_COMPETITION fuera de F1
    f1_by_iso = {row["country_iso3"]: row["family"] for row in spells_3a["spells"]}
    assert set(f1_by_iso.keys()) == set(VIRGIN_REHEARSAL_11)
    assert set(f1_by_iso.values()) == {"MARPOR_CABINET_SUPPLY"}
    for uid, row in fdr_3a["by_uid"].items():
        assert row["country_iso3"] != "USA", f"USA infiltrado en FDR: {uid}"
        if row.get("fdr_family") == "F1":
            assert row["family_name"] == "MARPOR_CABINET_SUPPLY"
            assert row["family_name"] != "COL_ELECTORAL_COMPETITION"
        if row.get("fdr_family") == "F4":
            assert row["family_name"] != "EAD_DYAD_APPROVAL_QUARTERLY"

    # EAD entra en Q4 Arm 4B.2 y queda bloqueado en Q6
    q4_v = verdicts_3a["questions"]["Q4_GLOBAL"]
    assert q4_v["ead_dyad_enabled_in_arm_4b2"] is True
    arm_4b2 = q4_v["details"]["arm_4b2_intra_term_wear_and_iqr"]
    assert arm_4b2["status"] == "OK"
    assert set(arm_4b2["countries_by_family"]["EAD_DYAD_APPROVAL_QUARTERLY"]) == set(VIRGIN_REHEARSAL_11)
    assert arm_4b2["arm_4b2a_wear_slope"]["evaluated"] is True
    assert arm_4b2["arm_4b2b_iqr_compression"]["evaluated"] is True

    q6_v = verdicts_3a["questions"]["Q6_GLOBAL"]
    assert q6_v["ead_dyad_strictly_blocked_in_q6"] is True

    # USA segregado en benchmark post-Stage 1
    assert usa_bench_3a["epistemic_role"] == "BENCHMARK_CALIBRADO_POST_STAGE1"
    assert usa_bench_3a["included_in_stage2_fdr"] is False
    assert usa_bench_3a["n_tensors_evaluated"] >= 3

    # Cámara 3B
    res_3b = run_chamber_3b_v2_scan(ctx, stage_root=stage_out, n_surr_exploratory=49)
    assert res_3b["status"] == "SEALED_CHAMBER_3B_V2_SCAN"
    scan_3b = json.loads((stage_out / "chamber_3b" / "3b_emergence_scan.json").read_text(encoding="utf-8"))
    assert len(scan_3b["module_3b6_downgraded_approval_pairs"]["ead_dyad_records"]) == 11

    # Triangulación 3C válida + compilación y verificación SHA-256 de INFORME_STAGE2_GLOBAL.md
    c3c_dir = stage_out / "chamber_3c"
    c3c_dir.mkdir(parents=True, exist_ok=True)
    write_json_lf(
        c3c_dir / "3c_context_triangulation.json",
        {
            "modifies_3a_or_3b_math": False,
            "entries": [
                {
                    "target_id": "Q1_MARPOR_REHEARSAL",
                    "question_ref": "Q1_GLOBAL",
                    "claimed_3a_verdict": verdicts_3a["questions"]["Q1_GLOBAL"]["verdict"],
                    "convergent_or_contextual_sources": [
                        {
                            "source_kind": "academic_doi",
                            "identifier_or_url": "10.1111/j.1540-5907.2009.00383.x",
                            "title_or_description": "Benoit, Laver & Mikhaylov (2009) Treating Words as Data with Error",
                        }
                    ],
                    "rival_explanations_and_contradictions": [
                        "Deriva autorregresiva amortiguada OU/CAR(2) e inercia programática intra-bloque sin ciclo límite."
                    ],
                }
            ],
        },
    )

    rep_res = compile_stage2_global_report(stage_out)
    assert rep_res["validated_3c"] is True
    rep_path = Path(rep_res["report_path"])
    rep_sha_path = rep_path.with_suffix(".sha256")
    assert rep_path.is_file() and rep_sha_path.is_file()
    recorded_sha = rep_sha_path.read_text(encoding="utf-8").strip().split()[0]
    assert recorded_sha == sha256_file(rep_path) == rep_res["report_sha256"]

    # Post-condición inmutable en el repositorio real: 0 escrituras en docs/ o reports/gate3_stage2_global
    assert not real_prereg.exists()
    assert not real_stage2_dir.exists()
