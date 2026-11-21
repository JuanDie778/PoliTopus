"""Tests unitarios de Fase C (Gate 1 v1.2a): reloj quarterly, M3/M5 contadores, clase mixta, contratos y P1=B."""

from __future__ import annotations

import datetime as dt_mod
import json
from pathlib import Path

import numpy as np
import pytest

from etl.core.quality import evaluate_spell_quality_v1, m1_length_v1, m5_snr_neff_1d_v1
from etl.core.registry import (
    LEGACY_TENSOR_FAMILIES,
    TENSOR_FAMILIES,
    V12A_TENSOR_FAMILIES,
    V12B_TENSOR_FAMILIES,
    build_v12_wave_family_specs,
    load_v12_family_contracts_raw,
)
from etl.core.spells import GAP_LIMIT_BY_CLOCK, split_spells_v1
from etl.core.splits import (
    QuarantineViolationError,
    classify_observation_split,
    evaluate_tensor_quarantine,
    load_for_gate,
    write_splits_manifest_with_seal,
)
from etl.core.tensor import VALID_CLOCKS, save_poli_state_tensor_v1, verify_poli_state_tensor_v1
from etl.core.timeaxis import (
    presidential_election_date,
    presidential_term_inaug_date,
    quarter_midpoint_timeaxis,
    survey_midpoint_timeaxis,
)


def test_quarterly_clock_m1_m2_and_timeaxis_helpers() -> None:
    assert "quarterly" in VALID_CLOCKS
    assert GAP_LIMIT_BY_CLOCK["quarterly"] == 1.0

    t_q1, y_q1 = quarter_midpoint_timeaxis(1958, 4)
    assert t_q1 == pytest.approx(1958.875) and y_q1 == 1958

    # 1958Q4..1995Q4: N=149, Span=37.0y -> PANEL (< 45.0y)
    t_f5 = 1958.875 + 0.25 * np.arange(149, dtype=np.float64)
    m1_f5 = m1_length_v1(t_f5, clock="quarterly")
    assert m1_f5["m1_tier"] == "PANEL"
    assert m1_f5["min_top_tier_n"] == 120 and m1_f5["min_panel_n"] == 40

    # 1945Q3..1995Q4: N=202, Span=50.25y -> ESPECTRAL
    t_f8 = 1945.625 + 0.25 * np.arange(202, dtype=np.float64)
    assert m1_length_v1(t_f8, clock="quarterly")["m1_tier"] == "ESPECTRAL"

    # Corte natural de spell trimestral cuando brecha > 1.0 año (ej. FDR 1943Q1 -> 1944Q3 = 1.5y)
    t_gap = np.array([1942.625, 1942.875, 1943.125, 1944.625, 1944.875, 1945.125], dtype=np.float64)
    y_gap = np.array([1942, 1942, 1943, 1944, 1944, 1945], dtype=np.int32)
    sp = split_spells_v1(t_gap, y_gap, clock="quarterly", regime_ok_mask=np.ones(6, dtype=bool))
    assert len(sp) == 2 and list(sp[0]) == [0, 1, 2] and list(sp[1]) == [3, 4, 5]

    assert presidential_term_inaug_date(1933) == dt_mod.date(1933, 3, 4)
    assert presidential_term_inaug_date(1953) == dt_mod.date(1953, 1, 20)
    assert presidential_term_inaug_date(83) == dt_mod.date(1953, 1, 20)
    assert presidential_term_inaug_date(84) == dt_mod.date(1955, 1, 3)
    assert presidential_election_date(1992) == dt_mod.date(1992, 11, 3)

    _, yr_m, q_m = survey_midpoint_timeaxis("12/11/1952", "12/16/1952")
    assert yr_m == 1952 and q_m == 4


def test_m3_counter_exemption_m5_exact_count_and_mixed_causal_tensor(tmp_path: Path) -> None:
    yrs = np.arange(1952, 1996, dtype=np.int32)
    t = yrs.astype(np.float64) + 0.5
    mood = 8.0 * np.sin(2.0 * np.pi * (t - 1952.0) / 16.0)
    stock = np.cos(2.0 * np.pi * (t - 1952.0) / 16.0) * 0.6
    # Diente de sierra con tramos lineales exactos (Linear_Artifact_Ratio > 0.25)
    sawtooth = np.array([(i % 8) * (1.0 if (i // 8) % 2 == 0 else -1.0) for i in range(len(t))], dtype=np.float64)

    s5_exact = m5_snr_neff_1d_v1(t, sawtooth, None, se_semantics="exact_count", clock="annual")
    assert s5_exact["snr_status"] == "EXACT_DETERMINISTIC"
    assert s5_exact["snr_method"] == "exact_count"
    assert s5_exact["snr_db"] is None

    # Sin exención deterministic_counter, el diente de sierra falla M3
    q_no_ex, _ = evaluate_spell_quality_v1(
        t,
        yrs,
        np.column_stack([mood, stock, sawtooth]),
        np.full((len(t), 3), np.nan, dtype=np.float64),
        np.zeros(len(t), dtype=np.uint8),
        clock="annual",
        step_hold_by_design=False,
        channel_names=("mood", "stock", "saw"),
        channel_bounds=((-50.0, 50.0), (-1.0, 1.0), None),
        causal_class="B",
        causal_note="test",
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="hybrid",
        se_semantics="none",
        channel_se_semantics=("none", "exact_count", "exact_count"),
        channel_deterministic_counter=(False, False, False),
    )
    assert q_no_ex["m3"]["m3_pass"] is False
    assert q_no_ex["verdict"] == "RECHAZADO"

    # Con exención explícita en el canal saw, pasa M3 y alcanza PANEL (Span=43y < 45y)
    q_ex, arr_ex = evaluate_spell_quality_v1(
        t,
        yrs,
        np.column_stack([mood, stock, sawtooth]),
        np.full((len(t), 3), np.nan, dtype=np.float64),
        np.zeros(len(t), dtype=np.uint8),
        clock="annual",
        step_hold_by_design=False,
        channel_names=("mood", "stock", "saw"),
        channel_bounds=((-50.0, 50.0), (-1.0, 1.0), None),
        causal_class="B",
        causal_note="test",
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="hybrid",
        se_semantics="none",
        channel_se_semantics=("none", "exact_count", "exact_count"),
        channel_deterministic_counter=(False, False, True),
    )
    assert q_ex["m3"]["m3_pass"] is True
    assert q_ex["m3"]["exempted_counter_channels"] == ["saw"]
    assert q_ex["verdict"] == "PANEL"

    deriv_key = "wsindy" + "_derivative_allowed"
    # Intentar permitir derivada sobre un contador determinista debe fallar
    with pytest.raises(ValueError, match="deterministic_counter=True"):
        save_poli_state_tensor_v1(
            tmp_path / "bad_cnt.npz",
            t_years=arr_ex["t_years"],
            year_ref=arr_ex["year_ref"],
            state_raw=arr_ex["state_raw"],
            state_unbounded=arr_ex["state_unbounded"],
            state_se=arr_ex["state_se"],
            exog_shock_flag=arr_ex["exog_shock_flag"],
            metadata={
                "spell_id": "BAD_CNT",
                "country_iso3": "USA",
                "tensor_family": "USA_MACRO_POLITY_ANNUAL",
                "clock_type": "annual",
                "causal_class": "B",
                "channel_causal_classes": ["B", "A", "A"],
                "deterministic_counter": [False, False, True],
                deriv_key: [True, True, True],
                "ideology_kind": "dynamic",
                "is_ideology_primary": True,
                "split_visibility": "S1_DEV",
                "allowed_in_gate2": True,
                "quality": q_ex,
            },
        )

    # Clase causal global "A" con un canal "B" debe fallar por regla de clase mixta
    with pytest.raises(ValueError, match="clase causal mixta"):
        save_poli_state_tensor_v1(
            tmp_path / "bad_causal.npz",
            t_years=arr_ex["t_years"],
            year_ref=arr_ex["year_ref"],
            state_raw=arr_ex["state_raw"],
            state_unbounded=arr_ex["state_unbounded"],
            state_se=arr_ex["state_se"],
            exog_shock_flag=arr_ex["exog_shock_flag"],
            metadata={
                "spell_id": "BAD_CAUSAL",
                "country_iso3": "USA",
                "tensor_family": "USA_MACRO_POLITY_ANNUAL",
                "clock_type": "annual",
                "causal_class": "A",
                "channel_causal_classes": ["B", "A", "A"],
                "deterministic_counter": [False, False, True],
                deriv_key: [True, True, False],
                "ideology_kind": "dynamic",
                "is_ideology_primary": True,
                "split_visibility": "S1_DEV",
                "allowed_in_gate2": True,
                "quality": q_ex,
            },
        )

    ok_path = tmp_path / "USA_F4_OK.npz"
    save_poli_state_tensor_v1(
        ok_path,
        t_years=arr_ex["t_years"],
        year_ref=arr_ex["year_ref"],
        state_raw=arr_ex["state_raw"],
        state_unbounded=arr_ex["state_unbounded"],
        state_se=arr_ex["state_se"],
        exog_shock_flag=arr_ex["exog_shock_flag"],
        metadata={
            "spell_id": "USA_F4_OK",
            "country_iso3": "USA",
            "tensor_family": "USA_MACRO_POLITY_ANNUAL",
            "clock_type": "annual",
            "causal_class": "B",
            "channel_causal_classes": ["B", "A", "A"],
            "deterministic_counter": [False, False, True],
            deriv_key: [True, True, False],
            "ideology_kind": "dynamic",
            "is_ideology_primary": True,
            "split_visibility": "S1_DEV",
            "allowed_in_gate2": True,
            "quality": q_ex,
        },
    )
    meta_ok = verify_poli_state_tensor_v1(ok_path)
    assert meta_ok["spec_version"] == "v1.2"
    assert meta_ok["channel_causal_classes"] == ["B", "A", "A"]
    assert meta_ok[deriv_key] == [True, True, False]


def test_declarative_contracts_v12a_invariants(tmp_path: Path) -> None:
    assert len(LEGACY_TENSOR_FAMILIES) == 8
    assert len(V12A_TENSOR_FAMILIES) == 11
    assert len(TENSOR_FAMILIES) == len(LEGACY_TENSOR_FAMILIES) + len(V12A_TENSOR_FAMILIES) + len(V12B_TENSOR_FAMILIES)
    assert TENSOR_FAMILIES["USA_INST_EROSION_ANNUAL"].channel_bounds[0] is None
    assert TENSOR_FAMILIES["USA_PARTY_POLES_HOUSE"].channel_names == (
        "dem_median_dim1",
        "rep_median_dim1",
        "dem_p10_dim1",
        "rep_p90_dim1",
        "dem_iqr_dim2",
        "rep_iqr_dim2",
    )

    # Corromper Anti-Tony-Blair pre-1933 en copia temporal de contratos debe disparar ValueError
    raw = load_v12_family_contracts_raw()
    raw["families"]["USA_EXEC_COMPETITION_BIENNIAL"]["channels"][0]["ideology_kind"] = "dynamic"
    bad_p = tmp_path / "bad_contracts.json"
    bad_p.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="Anti-Tony-Blair pre-1933"):
        build_v12_wave_family_specs(contracts_path=bad_p)


def test_partition_p1_option_b_and_s1_long_dev_quarantine(tmp_path: Path) -> None:
    assert classify_observation_split("USA", 1860) == "S1_HIST_DEV"
    assert classify_observation_split("USA", 1960) == "S1_DEV"
    assert classify_observation_split("USA", 1996) == "S3_MODERN_HOLDOUT"
    assert classify_observation_split("GBR", 1920) == "S3_PRE1945_QUARANTINED"
    assert classify_observation_split("GBR", 1960) == "S1_DEV"
    assert classify_observation_split("ESP", 1932) == "S2_OOS"
    assert classify_observation_split("ESP", 1982) == "S2_OOS"
    assert classify_observation_split("ESP", 2004) == "S3_MODERN_HOLDOUT"

    yrs_usa_long = np.arange(1857, 1996, 2, dtype=np.int32)
    q_long = evaluate_tensor_quarantine("USA", yrs_usa_long, gate2_slice_mode="S1_LONG_DEV")
    assert q_long["allowed_in_gate2"] is True and q_long["split_visibility"] == "S1_LONG_DEV"

    # GBR <= 1995 con años < 1945 JAMÁS recibe permiso S1_LONG_DEV bajo P1=Opción B
    q_gbr_long = evaluate_tensor_quarantine("GBR", yrs_usa_long, gate2_slice_mode="S1_LONG_DEV")
    assert q_gbr_long["allowed_in_gate2"] is False

    # Verificar que write_splits_manifest_with_seal separa s1_dev_relpaths de s1_long_dev_relpaths
    s1_long_dir = tmp_path / "data" / "canonical" / "panels" / "s1_long_dev"
    usa_npz = s1_long_dir / "USA_F2A_S1LONG.npz"
    x = np.column_stack([np.linspace(-0.3, 0.3, len(yrs_usa_long)), np.linspace(0.1, 0.5, len(yrs_usa_long))])
    rec = save_poli_state_tensor_v1(
        usa_npz,
        t_years=yrs_usa_long.astype(np.float64) + 0.1,
        year_ref=yrs_usa_long,
        state_raw=x,
        state_unbounded=x.copy(),
        state_se=np.full_like(x, 0.03),
        exog_shock_flag=np.zeros(len(yrs_usa_long), dtype=np.uint8),
        metadata={
            "spell_id": "USA_F2A_S1LONG",
            "country_iso3": "USA",
            "tensor_family": "USA_VOTEVIEW_BICAMERAL_BIENNIAL",
            "clock_type": "biennial",
            "ideology_kind": "dynamic",
            "is_ideology_primary": True,
            "split_visibility": "S1_LONG_DEV",
            "allowed_in_gate2": True,
            "quality": {"verdict": "ESPECTRAL"},
        },
    )
    rec["relpath"] = usa_npz.relative_to(tmp_path).as_posix()
    rec["gate2_bucket"] = "s1_long_dev"

    man_p = tmp_path / "data" / "canonical" / "splits_manifest.json"
    write_splits_manifest_with_seal(man_p, [rec])
    man_data = json.loads(man_p.read_text(encoding="utf-8"))
    assert man_data["s1_dev_relpaths"] == []
    assert man_data["s1_long_dev_relpaths"] == [rec["relpath"]]
    assert man_data["gate2_authorized_relpaths"] == [rec["relpath"]]

    loaded = load_for_gate("G2", usa_npz, manifest_path=man_p, project_root=tmp_path)
    assert loaded["metadata"]["split_visibility"] == "S1_LONG_DEV"
    assert int(loaded["arrays"]["year_ref"].max()) == 1995
