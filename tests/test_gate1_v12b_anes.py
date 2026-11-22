"""Tests unitarios y empíricos de la Oleada v1.2b (ANES CDF: F10 contractual + addendum F10b)."""

from __future__ import annotations

from pathlib import Path
import numpy as np

from etl.connectors.anes import extract_anes_cdf_long, probe_anes_cdf
from etl.core.io import compute_sha256
from etl.core.quality import evaluate_spell_quality_v1
from etl.core.registry import (
    ADDENDUM_V12B_JSON_PATH,
    CONTRACTS_V12_JSON_PATH,
    TENSOR_FAMILIES,
    V12B_TENSOR_FAMILIES,
)
from etl.core.tensor import build_exog_shock_mask_v1

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_v12b_contracts_and_f10b_metadata_invariants() -> None:
    import json

    assert ADDENDUM_V12B_JSON_PATH.exists()
    add_raw = json.loads(ADDENDUM_V12B_JSON_PATH.read_text(encoding="utf-8"))
    assert add_raw["families"]["USA_ANES_PARTY_AFFECT_LIKES"]["global_year_range"] == [1952, 2004]
    assert "USA_ANES_AFFECT_BIENNIAL" in V12B_TENSOR_FAMILIES
    assert "USA_ANES_PARTY_AFFECT_LIKES" in V12B_TENSOR_FAMILIES
    assert "USA_MARPOR_PLATFORMS" not in V12B_TENSOR_FAMILIES  # F11 omitido limpiamente mientras no exista MPDS CSV
    assert "USA_ANES_PARTY_AFFECT_LIKES" in TENSOR_FAMILIES

    f10b = V12B_TENSOR_FAMILIES["USA_ANES_PARTY_AFFECT_LIKES"]
    assert f10b.contract_code == "F10b"
    assert f10b.causal_class == "A"
    assert f10b.ideology_kind == "none"
    assert f10b.is_ideology_primary is False
    assert f10b.channel_ideology_kinds == ("none", "none", "none")
    assert f10b.channel_causal_classes == ("A", "A", "A")
    assert f10b.derivative_allowed == (True, True, True)
    assert f10b.le1995_slice_mode == "V12_S1_DEV"
    assert compute_sha256(CONTRACTS_V12_JSON_PATH) == "76d6878031fb7588671a4e4b7089708d9b3e2613a5ff8d3e7eb3df92072c596d"

    spec_md = PROJECT_ROOT / "docs" / "DATA_QUALITY_SPEC.md"
    spec_sha_file = PROJECT_ROOT / "docs" / "DATA_QUALITY_SPEC_v1.2.sha256"
    assert spec_sha_file.read_text(encoding="utf-8").strip().split()[0] == compute_sha256(spec_md)
    spec_txt = spec_md.read_text(encoding="utf-8")
    for required_clause in (
        "### 4.4",
        "WEST_22",
        "LATAM_18",
        "CEE_8",
        "BALANCED_POST1950",
        "exog_shock_flag",
        "vdem_econ_lr",
        "F8.exec_signed_tenure_qtr_sawtooth",
    ):
        assert required_clause in spec_txt, f"Falta cláusula normativa restaurada '{required_clause}' en DATA_QUALITY_SPEC.md"

    catalog_txt = (PROJECT_ROOT / "docs" / "DATA_CATALOG.md").read_text(encoding="utf-8")
    assert "F8.exec_signed_tenure_qtr_sawtooth" in catalog_txt
    assert "ideology_kind='none'" in catalog_txt


def test_anes_cdf_semantics_weights_and_m1_m6_verdicts() -> None:
    import pandas as pd
    from etl.connectors.anes import discover_anes_cdf_csv

    probed = probe_anes_cdf(PROJECT_ROOT)
    assert len(probed) == 1
    assert probed[0]["source_id"] == "anes_cdf"
    assert probed[0]["status"] == "ingested_manual"
    assert len(str(probed[0]["sha256"])) == 64

    df, meta = extract_anes_cdf_long(PROJECT_ROOT, ["USA"])
    assert meta["present"] is True
    assert not df.empty

    # 1. Separación de signo de VCF0322 por PID7 y filtro Q2=A estrictamente <= 1995
    csv_p = discover_anes_cdf_csv(PROJECT_ROOT)
    assert csv_p is not None
    raw_sem = pd.read_csv(csv_p, usecols=["VCF0004", "VCF0301", "VCF0322"], low_memory=False).apply(
        pd.to_numeric, errors="coerce"
    )
    raw_le95 = raw_sem[
        (raw_sem["VCF0004"] <= 1995)
        & raw_sem["VCF0322"].between(-10.0, 10.0)
        & raw_sem["VCF0301"].isin([1, 2, 3, 4, 5, 6, 7])
    ]
    for k in range(1, 8):
        exp_m = round(float(raw_le95[raw_le95["VCF0301"] == k]["VCF0322"].mean()), 4)
        assert float(meta["pid7_mean_vcf0322"][str(k)]) == exp_m
    pid_means = [float(meta["pid7_mean_vcf0322"][str(k)]) for k in range(1, 8)]
    assert pid_means[0] > 2.0 and pid_means[-1] < -2.0
    assert all(m > 1.0 for m in pid_means[0:3])
    assert abs(pid_means[3]) < 0.25
    assert all(m < -1.0 for m in pid_means[4:7])
    tier5 = [
        pid_means[0],
        0.5 * (pid_means[1] + pid_means[2]),
        pid_means[3],
        0.5 * (pid_means[4] + pid_means[5]),
        pid_means[6],
    ]
    for idx in range(len(tier5) - 1):
        assert tier5[idx] > tier5[idx + 1], f"No monótono por bloque partidista: {tier5}"
    assert float(meta["vcf0322_component_max_abs_diff"]) == 0.0

    # 2. n_resp >= 200 en todas las olas emitidas
    assert all(int(n) >= 200 for n in meta["f10_min_n_resp_by_wave"].values())
    assert all(int(n) >= 200 for n in meta["f10b_min_n_resp_by_wave"].values())

    # 3. Fallback a VCF0009z ocurre únicamente en olas >= 1996 (cero impacto en S1_DEV <= 1995)
    fallback_yrs = meta["fallback_waves_vcf0009z"]
    assert len(fallback_yrs) >= 1
    assert all(int(y) >= 1996 for y in fallback_yrs)
    for yr_str, w_col in meta["weight_var_by_wave"].items():
        if int(yr_str) <= 1995:
            assert w_col == "VCF0009x"

    # 4. F10 <= 1995: 9 olas (1978–1994, Span=16y) -> RECHAZADO por M1; global 1978–2024 (18 olas) -> ESPECTRAL
    f10_spec = V12B_TENSOR_FAMILIES["USA_ANES_AFFECT_BIENNIAL"]
    df_f10 = df[df["tensor_family"] == "USA_ANES_AFFECT_BIENNIAL"]
    piv_f10_v = df_f10.pivot_table(index=["t_years", "year_ref"], columns="variable", values="value")[list(f10_spec.channel_names)].sort_index()
    piv_f10_se = df_f10.pivot_table(index=["t_years", "year_ref"], columns="variable", values="se")[list(f10_spec.channel_names)].sort_index()
    t_f10 = np.asarray([idx[0] for idx in piv_f10_v.index], dtype=np.float64)
    y_f10 = np.asarray([idx[1] for idx in piv_f10_v.index], dtype=np.int32)
    x_f10 = piv_f10_v.to_numpy(dtype=np.float64)
    se_f10 = piv_f10_se.to_numpy(dtype=np.float64)
    fl_f10 = build_exog_shock_mask_v1(y_f10, country_iso3="USA")

    m95_f10 = y_f10 <= 1995
    assert int(np.sum(m95_f10)) == 9
    q_f10_95, _ = evaluate_spell_quality_v1(
        t_f10[m95_f10],
        y_f10[m95_f10],
        x_f10[m95_f10],
        se_f10[m95_f10],
        fl_f10[m95_f10],
        clock=f10_spec.clock,
        step_hold_by_design=False,
        channel_names=f10_spec.channel_names,
        channel_bounds=f10_spec.channel_bounds,
        causal_class="A",
        causal_note="test",
        ideology_kind=f10_spec.ideology_kind,
        is_ideology_primary=f10_spec.is_ideology_primary,
        se_kind="sampling_error",
        se_semantics="sampling_error",
    )
    assert q_f10_95["verdict"] == "RECHAZADO"
    assert q_f10_95["m1"]["m1_tier"] == "RECHAZADO"

    q_f10_full, _ = evaluate_spell_quality_v1(
        t_f10,
        y_f10,
        x_f10,
        se_f10,
        fl_f10,
        clock=f10_spec.clock,
        step_hold_by_design=False,
        channel_names=f10_spec.channel_names,
        channel_bounds=f10_spec.channel_bounds,
        causal_class="A",
        causal_note="test",
        ideology_kind=f10_spec.ideology_kind,
        is_ideology_primary=f10_spec.is_ideology_primary,
        se_kind="sampling_error",
        se_semantics="sampling_error",
    )
    assert len(y_f10) == 18
    assert q_f10_full["verdict"] == "ESPECTRAL"

    # 5. F10b <= 1995: 17 olas (1952–1994, Span=42y) -> PANEL; global 1952–2004 (20 olas, Span=52y) -> ESPECTRAL
    f10b_spec = V12B_TENSOR_FAMILIES["USA_ANES_PARTY_AFFECT_LIKES"]
    df_f10b = df[df["tensor_family"] == "USA_ANES_PARTY_AFFECT_LIKES"]
    piv_b_v = df_f10b.pivot_table(index=["t_years", "year_ref"], columns="variable", values="value")[list(f10b_spec.channel_names)].sort_index()
    piv_b_se = df_f10b.pivot_table(index=["t_years", "year_ref"], columns="variable", values="se")[list(f10b_spec.channel_names)].sort_index()
    t_b = np.asarray([idx[0] for idx in piv_b_v.index], dtype=np.float64)
    y_b = np.asarray([idx[1] for idx in piv_b_v.index], dtype=np.int32)
    x_b = piv_b_v.to_numpy(dtype=np.float64)
    se_b = piv_b_se.to_numpy(dtype=np.float64)
    fl_b = build_exog_shock_mask_v1(y_b, country_iso3="USA")

    m95_b = y_b <= 1995
    assert int(np.sum(m95_b)) == 17
    q_b_95, _ = evaluate_spell_quality_v1(
        t_b[m95_b],
        y_b[m95_b],
        x_b[m95_b],
        se_b[m95_b],
        fl_b[m95_b],
        clock=f10b_spec.clock,
        step_hold_by_design=False,
        channel_names=f10b_spec.channel_names,
        channel_bounds=f10b_spec.channel_bounds,
        causal_class="A",
        causal_note="test",
        ideology_kind=f10b_spec.ideology_kind,
        is_ideology_primary=f10b_spec.is_ideology_primary,
        se_kind="sampling_error",
        se_semantics="sampling_error",
    )
    assert q_b_95["verdict"] == "PANEL"
    assert q_b_95["m3"]["m3_pass"] is True

    q_b_full, _ = evaluate_spell_quality_v1(
        t_b,
        y_b,
        x_b,
        se_b,
        fl_b,
        clock=f10b_spec.clock,
        step_hold_by_design=False,
        channel_names=f10b_spec.channel_names,
        channel_bounds=f10b_spec.channel_bounds,
        causal_class="A",
        causal_note="test",
        ideology_kind=f10b_spec.ideology_kind,
        is_ideology_primary=f10b_spec.is_ideology_primary,
        se_kind="sampling_error",
        se_semantics="sampling_error",
    )
    assert len(y_b) == 20
    assert q_b_full["verdict"] == "ESPECTRAL"
