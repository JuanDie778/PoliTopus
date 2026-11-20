"""Tests unitarios de DATA_QUALITY_SPEC v1.1: M5 por tipo de error, DEGENERATE_CHANNEL, Stimson y DPI."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from etl.connectors.dpi import extract_dpi_execrlc
from etl.connectors.stimson import extract_stimson_mood_long
from etl.connectors.voteview import extract_voteview_long
from etl.core.convergence import evaluate_series_convergence
from etl.core.quality import evaluate_spell_quality_v1, m5_snr_neff_1d_v1
from etl.core.splits import UNIVERSE_48

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_m5_v11_irt_semantics_and_degenerate_channel_split() -> None:
    # 1. Serie anual con se_semantics="irt_level_se" e incertidumbre transversal grande (_sd = 0.65):
    #    no debe producir SNR < 0 dB artificial; debe evaluar por GSJS temporal mientras preserva se_t.
    t_ann = np.arange(1950.0, 1996.0, 1.0, dtype=np.float64) + 0.5
    x_ann = 0.45 * np.sin(2.0 * np.pi * (t_ann - 1950.0) / 18.0)
    se_irt_large = np.full_like(x_ann, 0.65)
    res_irt_ann = m5_snr_neff_1d_v1(t_ann, x_ann, se_irt_large, se_semantics="irt_level_se")
    assert res_irt_ann["snr_status"] == "EVALUATED"
    assert res_irt_ann["snr_method"] == "gsjs_temporal"
    assert res_irt_ann["snr_db"] is not None and res_irt_ann["snr_db"] > 10.0

    # 2. Serie electoral con se_semantics="irt_level_se" (mean_dt ~ 4 años):
    #    etiqueta IRT_LEVEL_SE_ONLY sin rechazo espurio.
    t_elec = np.linspace(1970.5, 2018.5, 13, dtype=np.float64)
    x_elec = np.array([-0.5, -0.2, 0.3, 0.6, 0.2, -0.4, -0.6, 0.1, 0.5, 0.2, -0.3, -0.5, 0.4], dtype=np.float64)
    res_irt_el = m5_snr_neff_1d_v1(t_elec, x_elec, np.full_like(x_elec, 0.70), se_semantics="irt_level_se")
    assert res_irt_el["snr_status"] == "NO_EVALUABLE"
    assert res_irt_el["snr_method"] == "irt_level_se_only"
    assert res_irt_el["irt_level_se_only"] is True

    # 3. Separación explícita P1: Var(x) <= 1e-12 vs Flatline_Ratio >= 0.95 (con Var > 1e-12)
    x_const = np.full(51, -1.35, dtype=np.float64)
    y_51 = np.arange(1945, 1996, dtype=np.int32)
    t_51 = y_51.astype(np.float64) + 0.5
    q_zv, _ = evaluate_spell_quality_v1(
        t_51,
        y_51,
        np.column_stack([x_ann[:51] if len(x_ann) >= 51 else np.resize(x_ann, 51), x_const]),
        np.full((51, 2), 0.2, dtype=np.float64),
        np.zeros(51, dtype=np.uint8),
        clock="annual",
        step_hold_by_design=False,
        channel_names=("ch0", "ch1_const"),
        channel_bounds=(None, None),
        causal_class="B",
        causal_note="test_zv",
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="posterior_sd",
        se_semantics="irt_level_se",
    )
    assert q_zv["verdict"] == "RECHAZADO"
    assert q_zv["m5"]["degenerate_zero_var"] is True
    assert q_zv["m5"]["degenerate_high_flatline"] is False

    # Serie de 100 años donde solo cambia 2 veces (98/99 = 0.9899 >= 0.95, pero Var > 1e-12, tipo GBR 1900–2025)
    y_100 = np.arange(1900, 2000, dtype=np.int32)
    t_100 = y_100.astype(np.float64) + 0.5
    x_step2 = np.full(100, -1.40, dtype=np.float64)
    x_step2[96:] = -0.25
    x_dyn100 = np.sin(np.linspace(0.0, 12.0, 100))
    q_hf, _ = evaluate_spell_quality_v1(
        t_100,
        y_100,
        np.column_stack([x_dyn100, x_step2]),
        np.full((100, 2), 0.2, dtype=np.float64),
        np.zeros(100, dtype=np.uint8),
        clock="annual",
        step_hold_by_design=False,
        channel_names=("ch0", "ch1_almost_flat"),
        channel_bounds=(None, None),
        causal_class="B",
        causal_note="test_hf",
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="posterior_sd",
        se_semantics="irt_level_se",
    )
    assert q_hf["verdict"] == "RECHAZADO"
    assert q_hf["m5"]["degenerate_zero_var"] is False
    assert q_hf["m5"]["degenerate_high_flatline"] is True


def test_stimson_mood_connector_and_usa_thermostat_biennial() -> None:
    mood_file = REPO_ROOT / "data" / "raw" / "manual" / "Mood5224.xlsx"
    if not mood_file.exists():
        return

    df_vv = extract_voteview_long(REPO_ROOT, ("USA",))
    df_ann, df_thermo, meta = extract_stimson_mood_long(REPO_ROOT, df_vv)
    assert meta["present"] is True
    # Annual 1952..2024 = 73 años exactos (ignorando fila final 'Average')
    assert len(df_ann) == 73
    assert int(df_ann["year_ref"].min()) == 1952
    assert int(df_ann["year_ref"].max()) == 2024

    # Biennial 1953..2023 (Congresos 83..118 = 36 congresos * 2 canales = 72 filas, ignorando 'Average')
    assert meta["biennial_congresses_matched"] == 36
    assert len(df_thermo) == 72
    assert int(df_thermo["year_ref"].min()) == 1953
    assert int(df_thermo["year_ref"].max()) == 2023
    assert set(df_thermo["variable"].unique()) == {"stimson_mood_lr", "house_lr_center"}


def test_dpi_connector_and_corroborative_only_convergence() -> None:
    dpi_file = REPO_ROOT / "data" / "raw" / "manual" / "DPI2023.csv"
    if not dpi_file.exists():
        return

    df_dpi, peers, meta = extract_dpi_execrlc(REPO_ROOT, UNIVERSE_48)
    assert meta["present"] is True
    assert meta["countries_covered"] >= 45
    assert set(df_dpi["value"].unique()).issubset({-1.0, 0.0, 1.0})
    assert int(df_dpi["year_ref"].min()) == 1975
    assert int(df_dpi["year_ref"].max()) <= 2023
    assert "USA" in peers and "ESP" in peers and "COL" in peers

    # Verificar que un par corroborative_only=True NUNCA dispara CONSTRUCT_FAILED aunque tenga r negativo,
    # pero SÍ eleva a CONVERGENT_VALIDATED cuando n >= 8 y r >= 0.50.
    yrs = np.arange(1980, 2000, dtype=np.int32)
    t_yrs = yrs.astype(np.float64) + 0.5
    v_cont = np.linspace(-1.0, 1.0, len(yrs))
    dpi_pos = {
        "source_id": "dpi_2020",
        "ideology_kind": "dynamic",
        "ideology_axis": "economic_lr",
        "corroborative_only": True,
        "t_years": t_yrs,
        "year_ref": yrs,
        "values": np.where(yrs < 1990, -1.0, 1.0),
    }
    res_pos = evaluate_series_convergence(
        country_iso3="TST",
        target_source_id="vdem_annual",
        target_clock="annual",
        target_t_years=t_yrs,
        target_year_ref=yrs,
        target_values=v_cont,
        target_ideology_kind="dynamic",
        target_ideology_axis="economic_lr",
        electoral_peers=[dpi_pos],
    )
    assert res_pos["convergence_status"] == "CONVERGENT_VALIDATED"
    assert res_pos["validation_mode"] == "CORROBORATED_ORDINAL_DPI"

    dpi_neg = dict(dpi_pos)
    dpi_neg["values"] = np.where(yrs < 1990, 1.0, -1.0)
    res_neg = evaluate_series_convergence(
        country_iso3="TST",
        target_source_id="vdem_annual",
        target_clock="annual",
        target_t_years=t_yrs,
        target_year_ref=yrs,
        target_values=v_cont,
        target_ideology_kind="dynamic",
        target_ideology_axis="economic_lr",
        electoral_peers=[dpi_neg],
    )
    assert res_neg["convergence_status"] == "SINGLE_ELECTORAL_SOURCE"
    assert res_neg["primary_allowed"] is True
