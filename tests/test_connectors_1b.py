"""Tests de conectores Fase 1B: CHES post-2019 (ESP 2023 / GBR 2024), empalme WDI+Maddison y parser MPDS/MARPOR."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from etl.connectors.ches import extract_ches_election_long
from etl.connectors.maddison import load_maddison_lookups, merge_macro_lookups
from etl.connectors.marpor import extract_marpor_long
from etl.connectors.wdi import load_wdi_lookups


def test_ches_election_connector_includes_esp_2023_and_gbr_2024() -> None:
    root = Path(__file__).resolve().parents[1]
    df, meta = extract_ches_election_long(root, ["ESP", "GBR", "DEU", "SWE", "NLD"])
    assert not df.empty

    added = meta["post_parlgov_elections_added"]
    assert "ESP" in added and added["ESP"]["election_date"] == "2023-07-23"
    assert "GBR" in added and added["GBR"]["election_date"] == "2024-07-04"
    assert "NLD" in added and added["NLD"]["election_date"] == "2023-11-22"

    esp_years = sorted(df[df["country_iso3"] == "ESP"]["year_ref"].unique())
    gbr_years = sorted(df[df["country_iso3"] == "GBR"]["year_ref"].unique())
    assert 2023 in esp_years
    assert 2024 in gbr_years
    # Ninguna elección previa al cierre real de campo de la 1.ª ola CHES (2000-06-30) recibe olas futuras
    assert int(df["year_ref"].min()) >= 2000
    # Tanto ESP (2023-07-23) como GBR (2024-07-04) ocurrieron antes del cierre de campo de CHES 2024 (2024-12-15),
    # por lo que ambos se reclasifican honestamente a Tipo B contra fugas sub-anuales
    assert "ESP" in meta["countries_reclassified_tipo_b"]
    assert "GBR" in meta["countries_reclassified_tipo_b"]


def test_wdi_and_maddison_unit_alignment_1960() -> None:
    root = Path(__file__).resolve().parents[1]
    wdi_pop, wdi_gdp = load_wdi_lookups(root)
    mad_pop, mad_gdp = load_maddison_lookups(root)

    # Verificar que Maddison pop * 1000 coincide en orden de magnitud exacto con WDI SP.POP.TOTL en 1960
    assert ("USA", 1960) in wdi_pop and ("USA", 1960) in mad_pop
    ratio_usa = mad_pop[("USA", 1960)] / wdi_pop[("USA", 1960)]
    assert 0.99 < ratio_usa < 1.01

    pop_m, gdp_m = merge_macro_lookups(
        wdi_pop=wdi_pop,
        wdi_gdp_growth=wdi_gdp,
        maddison_pop=mad_pop,
        maddison_gdp_growth=mad_gdp,
    )
    # Cobertura secular continua en USA desde el siglo XIX hasta 2025
    assert ("USA", 1850) in pop_m and ("USA", 2025) in pop_m
    assert ("USA", 1932) in gdp_m and gdp_m[("USA", 1932)] < -2.0


def test_marpor_mpds_csv_parser_and_presvote_se(tmp_path: Path) -> None:
    csv_path = tmp_path / "MPDataset_MPDS2025a_mock.csv"
    df_mock = pd.DataFrame(
        [
            {
                "country": 152,  # COL
                "countryname": "Colombia",
                "edate": "29/05/2022",
                "date": 202205,
                "party": 152110,
                "pervote": None,
                "presvote": 40.3,
                "absseat": None,
                "totseats": None,
                "rile": -22.0,
                "total": 400,
                "per104": 5.0,
                "per201": 5.0,
                "per103": 16.0,
                "per504": 16.0,
            },
            {
                "country": 152,
                "countryname": "Colombia",
                "edate": "29/05/2022",
                "date": 202205,
                "party": 152610,
                "pervote": None,
                "presvote": 28.2,
                "absseat": None,
                "totseats": None,
                "rile": 18.0,
                "total": 350,
                "per104": 14.0,
                "per201": 14.0,
                "per103": 5.0,
                "per504": 5.0,
            },
        ]
    )
    # Completar el resto de columnas RILE con 0.0 para activar Benoit-Laver-Mikhaylov SE
    from etl.connectors.marpor import RILE_LEFT_COLS, RILE_RIGHT_COLS

    for col in RILE_RIGHT_COLS + RILE_LEFT_COLS:
        if col not in df_mock.columns:
            df_mock[col] = 0.0
    df_mock.to_csv(csv_path, index=False)

    out = extract_marpor_long(tmp_path, ["COL"], explicit_file=csv_path)
    assert len(out) == 2
    row_c = out[out["variable"] == "marpor_rile_center"].iloc[0]
    assert row_c["country_iso3"] == "COL"
    assert row_c["year_ref"] == 2022
    assert row_c["value"] < 0.0  # 40.3% en -22.0 supera a 28.2% en +18.0
    assert row_c["se"] > 0.0
