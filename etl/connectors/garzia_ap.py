"""Conector Garzia, Ferreira da Silva & Maye (2023) Longitudinal Affective Polarization (`CC0 1.0`).

Fuente abierta verificada: Harvard Dataverse `doi:10.7910/DVN/3D97LV` (`datafile 6933572`).
  - Emite staging limpio `Tipo A` (`pap_electorate`, `lap_electorate`) en `18` democracias `WEST_22`
    (incluyendo `ESP 1979–2019` y `GBR 1964–2019`).
  - Auto-ensambla el tensor `GARZIA_AFFECT_ELECTION` de 3 canales (`marpor_rile_center`,
    `pap_electorate`, `lap_electorate`, `Tipo A` puro) en cuanto `MARPOR` esté presente,
    SIN contaminar nunca el tensor `Tipo A` con `V-Party` (`Tipo B`) durante `v2.0a_open`.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from etl.core.io import fetch_open_url_cached

GARZIA_DATAVERSE_URL = "https://dataverse.harvard.edu/api/access/datafile/6933572"
GARZIA_FILENAME = "garzia_ap_6933572.tab"

# Etiquetas DDI oficiales verificadas directamente de Harvard Dataverse datafile 6933572
GARZIA_COUNTRY_TO_ISO3: Dict[int, str] = {
    1: "AUS",
    2: "BEL",
    3: "CAN",
    5: "DNK",
    7: "FIN",
    8: "FRA",
    9: "DEU",
    10: "GRC",
    14: "ITA",
    17: "NLD",
    18: "NZL",
    19: "NOR",
    20: "PRT",
    24: "ESP",
    25: "SWE",
    26: "CHE",
    27: "GBR",
    28: "USA",
}


def fetch_garzia_ap(project_root: Path, *, timeout_sec: int = 45) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "garzia"
    entry = fetch_open_url_cached(
        source_id="garzia_affective_polarization",
        group_id="garzia",
        title="Garzia, Ferreira da Silva & Maye (2023) Longitudinal Affective Polarization Dataset (CC0 1.0)",
        url=GARZIA_DATAVERSE_URL,
        dest_file=raw_dir / GARZIA_FILENAME,
        project_root=project_root,
        timeout_sec=timeout_sec,
    )
    return [entry]


def extract_garzia_staging_and_tensor(
    project_root: Path,
    countries: Sequence[str],
    *,
    marpor_poles_or_election_df: Optional[pd.DataFrame] = None,
    explicit_file: Optional[Path] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Devuelve `(df_staging_clean, df_tensor_3ch, meta)`:
      - `df_staging_clean`: tabla limpia `Tipo A` con `(country_iso3, year_ref, t_years, pap_electorate, lap_electorate)`.
      - `df_tensor_3ch`: tensor largo `GARZIA_AFFECT_ELECTION` (`marpor_rile_center`, `pap_electorate`,
        `lap_electorate`, `Tipo A` puro) ensamblado automáticamente cuando `marpor_poles_or_election_df`
        contiene `marpor_rile_center`. Vacío (sin contaminación `V-Party`) si `MARPOR` está offline.
    """
    tab_path = explicit_file if explicit_file is not None else (project_root / "data" / "raw" / "garzia" / GARZIA_FILENAME)
    if not tab_path.exists():
        return pd.DataFrame(), pd.DataFrame(), {"present": False, "status": "missing_raw_file"}

    raw = pd.read_csv(tab_path, sep="\t")
    if not {"COUNTRY", "YEAR", "PAP_electorate", "LAP_electorate"}.issubset(raw.columns):
        raise ValueError(f"Esquema inesperado en {tab_path.name}: {list(raw.columns)}")

    target_set = set(str(c).strip().upper() for c in countries)
    raw["country_int"] = pd.to_numeric(raw["COUNTRY"], errors="coerce").round().astype("Int64")
    raw["country_iso3"] = raw["country_int"].map(GARZIA_COUNTRY_TO_ISO3)
    raw["year_ref"] = pd.to_numeric(raw["YEAR"], errors="coerce").round().astype("Int64")
    raw["pap_electorate"] = pd.to_numeric(raw["PAP_electorate"], errors="coerce")
    raw["lap_electorate"] = pd.to_numeric(raw["LAP_electorate"], errors="coerce")

    sub = raw[raw["country_iso3"].isin(target_set) & raw["year_ref"].notna()].copy()
    sub = sub[sub["pap_electorate"].notna() | sub["lap_electorate"].notna()].copy()
    if sub.empty:
        return pd.DataFrame(), pd.DataFrame(), {"present": True, "staged_rows": 0}

    df_staging = (
        sub.groupby(["country_iso3", "year_ref"], as_index=False)
        .agg(
            pap_electorate=("pap_electorate", "mean"),
            lap_electorate=("lap_electorate", "mean"),
        )
        .sort_values(["country_iso3", "year_ref"])
        .reset_index(drop=True)
    )
    df_staging["year_ref"] = df_staging["year_ref"].astype(int)
    df_staging["t_years"] = df_staging["year_ref"].astype(float) + 0.5
    df_staging["causal_class"] = "A"
    df_staging["source_id"] = "garzia_affective_polarization"

    # Auto-ensamblaje estricto Tipo A cuando MARPOR esté presente (cero contaminación V-Party)
    if marpor_poles_or_election_df is None or marpor_poles_or_election_df.empty:
        meta = {
            "present": True,
            "status": "staged_awaiting_marpor_for_3ch_assembly",
            "staged_rows": int(len(df_staging)),
            "staged_countries_count": int(df_staging["country_iso3"].nunique()),
            "assembled_3ch_countries_count": 0,
            "vparty_contamination": False,
        }
        return df_staging, pd.DataFrame(), meta

    mp_center = marpor_poles_or_election_df[
        marpor_poles_or_election_df["variable"] == "marpor_rile_center"
    ].copy()
    if mp_center.empty:
        meta = {
            "present": True,
            "status": "staged_awaiting_marpor_for_3ch_assembly",
            "staged_rows": int(len(df_staging)),
            "staged_countries_count": int(df_staging["country_iso3"].nunique()),
            "assembled_3ch_countries_count": 0,
            "vparty_contamination": False,
        }
        return df_staging, pd.DataFrame(), meta

    mp_by_cy = (
        mp_center.groupby(["country_iso3", "year_ref"], as_index=False)
        .agg(
            marpor_rile_center=("value", "mean"),
            marpor_rile_se=("se", "mean"),
            marpor_t_years=("t_years", "mean"),
            n_parties=("n_parties", "max"),
        )
    )
    joined = df_staging.merge(mp_by_cy, on=["country_iso3", "year_ref"], how="inner")
    joined = joined.dropna(subset=["marpor_rile_center", "pap_electorate", "lap_electorate"]).reset_index(drop=True)

    rows: List[Dict[str, Any]] = []
    for r in joined.itertuples(index=False):
        t_use = float(r.marpor_t_years) if pd.notna(r.marpor_t_years) else float(r.t_years)
        for v_name, v_val, v_se in (
            ("marpor_rile_center", float(r.marpor_rile_center), float(r.marpor_rile_se) if pd.notna(r.marpor_rile_se) else math.nan),
            ("pap_electorate", float(r.pap_electorate), math.nan),
            ("lap_electorate", float(r.lap_electorate), math.nan),
        ):
            rows.append(
                {
                    "country_iso3": str(r.country_iso3),
                    "tensor_family": "GARZIA_AFFECT_ELECTION",
                    "source_id": "garzia_affective_polarization",
                    "clock": "electoral",
                    "variable": v_name,
                    "year_ref": int(r.year_ref),
                    "t_years": t_use,
                    "value": v_val,
                    "se": v_se,
                    "n_parties": int(r.n_parties) if pd.notna(r.n_parties) else 2,
                    "date_imputed": False,
                    "se_kind": "sampling_error",
                }
            )

    df_tensor = pd.DataFrame(rows)
    if not df_tensor.empty:
        df_tensor = df_tensor.sort_values(["country_iso3", "t_years", "variable"]).reset_index(drop=True)

    meta = {
        "present": True,
        "status": "assembled_3ch_tipo_a_with_marpor",
        "staged_rows": int(len(df_staging)),
        "staged_countries_count": int(df_staging["country_iso3"].nunique()),
        "assembled_3ch_rows": int(len(joined)),
        "assembled_3ch_countries_count": int(df_tensor["country_iso3"].nunique()) if not df_tensor.empty else 0,
        "vparty_contamination": False,
    }
    return df_staging, df_tensor, meta
