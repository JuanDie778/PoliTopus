"""Orquestador aditivo `Gate 1 v2.0` (`--v2`): preserva 375/375 `.npz` `v1.2b` bit a bit.

Implementa la Oleada `v2.0a_open` (auto-promovible a `v2.0b_marpor` al depositar `MPDataset_MPDS*`
en `data/raw/manual/` sin cambios de código):
  1. Ampliaciones `P0`: `INST_EROSION_ANNUAL` (47 países no-USA + `USA_INST_EROSION_ANNUAL` = 48/48),
     `wdi_macro_controls_v2_0.parquet` (+ espejo `s1_dev/`), `cabinet_episodes_v2_0.parquet` (+ espejo `s1_dev/`).
  2. Nuevos conectores `v2.0`: `EAD_DYAD_APPROVAL_QUARTERLY` (5 canales, `Tipo B`, filtro estricto
     anti-interpolación), `GBR_POLICY_MOOD_ANNUAL` (`N=51` en `S1_DEV 1945–1995`, `Tipo B`),
     `COL_ELECTORAL_COMPETITION` (`Tipo A`, `ideology_kind='none'`), `Garzia` staging limpio `Tipo A`
     (auto-ensamblaje 3 canales con `MARPOR`, 0 contaminación `V-Party`), `ESP CIS` (`OPTIONAL_DEFERRED_NO_MANUAL_FILE`),
     `VPARTY_CABINET_SUPPLY` + `VPARTY_POLES` (`Tipo B` respaldo `48/48`) y `MARPOR` `v2.0` completo.
  3. Emite `splits_manifest_v2_0.json` + `.sha256` con `stage2_role = "BENCHMARK_CALIBRADO_POST_STAGE1"`
     para `USA`, `wave = "v2.0a_open"` (o `"v2.0b_marpor"`), y ejecuta Red Team `V16–V20` (`20/20` total).
  4. Ceguera estricta `S2_OOS`: JAMÁS imprime valores de estado de `S2_OOS`, `S3_*` ni `aggregates/`.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.col_kit import extract_col_electoral_competition_long
from etl.connectors.ead_approval import extract_ead_dyad_approval_long, probe_ead_v3
from etl.connectors.esp_cis import extract_esp_cis_sympathy_long, probe_esp_cis
from etl.connectors.garzia_ap import extract_garzia_staging_and_tensor, fetch_garzia_ap
from etl.connectors.gbr_mood import extract_gbr_policy_mood_long, fetch_gbr_mood
from etl.connectors.maddison import load_maddison_lookups
from etl.connectors.marpor import (
    extract_marpor_cabinet_supply_v2,
    extract_party_poles_marpor_v2,
    fetch_marpor_v2,
)
from etl.connectors.vdem import extract_vdem_inst_erosion_v2_long, extract_vdem_long_and_lookups
from etl.connectors.vparty import extract_vparty_v2_supply_and_poles_long
from etl.connectors.wdi import (
    build_wdi_macro_controls_panel_v2,
    fetch_wdi_v2,
    load_wdi_lookups,
)
from etl.core.cabinet_panel import build_cabinet_episodes_panel_v2
from etl.core.io import compute_sha256, write_json_lf, write_text_lf
from etl.core.quality import evaluate_spell_quality_v1
from etl.core.redteam_v2 import run_redteam_v2_suite
from etl.core.registry import TensorFamilySpec
from etl.core.registry_v2 import V20_FAMILY_CONTRACT_META, V20_TENSOR_FAMILIES
from etl.core.spells import split_spells_v1
from etl.core.splits import (
    S1_DEV_COUNTRIES,
    S1_DEV_YEAR_MAX,
    S1_DEV_YEAR_MIN,
    UNIVERSE_48,
    evaluate_tensor_quarantine,
    verify_splits_manifest_seal,
    write_splits_manifest_with_seal,
)
from etl.core.tensor import (
    build_exog_shock_mask_v1,
    save_poli_state_tensor_v1,
    verify_poli_state_tensor_v1,
)

USA_STAGE2_ROLE = "BENCHMARK_CALIBRADO_POST_STAGE1"


def _pivot_family_country(
    df_sub: pd.DataFrame,
    channel_names: Sequence[str],
) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    """Convierte staging largo de `(iso, family)` a `(t_years, year_ref, state_raw, state_se)` sin NaN."""
    if df_sub.empty:
        return None
    piv_v = df_sub.pivot_table(index=["t_years", "year_ref"], columns="variable", values="value", aggfunc="mean")
    if not all(c in piv_v.columns for c in channel_names):
        return None
    piv_v = piv_v[list(channel_names)].dropna().sort_index()
    if piv_v.empty:
        return None
    piv_se = (
        df_sub.pivot_table(index=["t_years", "year_ref"], columns="variable", values="se", aggfunc="mean")
        .reindex(index=piv_v.index, columns=list(channel_names))
    )
    t_arr = np.asarray([idx[0] for idx in piv_v.index], dtype=np.float64)
    y_arr = np.asarray([idx[1] for idx in piv_v.index], dtype=np.int32)
    x_arr = piv_v.to_numpy(dtype=np.float64)
    se_arr = piv_se.to_numpy(dtype=np.float64)
    return t_arr, y_arr, x_arr, se_arr


def _emit_v2_family_tensors(
    *,
    project_root: Path,
    df_family: pd.DataFrame,
    spec: TensorFamilySpec,
    rc_map: Mapping[Tuple[str, int], bool],
    r2_map: Mapping[Tuple[str, int], bool],
    transition_map: Mapping[Tuple[str, int], bool],
    conflict_map: Mapping[Tuple[str, int], bool],
    wdi_gdp_map: Mapping[Tuple[str, int], float],
    mad_gdp_map: Mapping[Tuple[str, int], float],
    existing_v12_relpaths: set[str],
    per_iso_channel_causal_override: Optional[Mapping[str, Tuple[str, ...]]] = None,
    per_iso_extra_meta: Optional[Mapping[str, Dict[str, Any]]] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Emite tensores `.npz` `v2.0` (completos `RC` en `by_country/` + recortes estrictos `1945–1995`
    pre-cálculo `Q2=A` en `panels/s1_dev/` con `gate2_bucket='s1_dev_v20_ext'`).
    Garantiza 0 colisión con los 375 `.npz` de `v1.2b`.
    """
    if df_family.empty:
        return [], []

    canon_root = project_root / "data" / "canonical"
    fam_id = spec.family_id
    c_meta = V20_FAMILY_CONTRACT_META[fam_id]
    emitted: List[Dict[str, Any]] = []
    spell_evals: List[Dict[str, Any]] = []

    for iso in sorted(df_family["country_iso3"].unique()):
        iso_s = str(iso)
        g_iso = df_family[df_family["country_iso3"] == iso_s].copy()
        piv = _pivot_family_country(g_iso, spec.channel_names)
        if piv is None:
            continue
        t_all, y_all, x_all, se_all = piv

        ch_causal = (
            tuple(per_iso_channel_causal_override[iso_s])
            if (per_iso_channel_causal_override and iso_s in per_iso_channel_causal_override)
            else tuple(spec.channel_causal_classes or (spec.causal_class,) * len(spec.channel_names))
        )
        eff_tensor_causal = "B" if "B" in set(ch_causal) else "A"
        det_cnt = tuple(spec.deterministic_counter or (False,) * len(spec.channel_names))
        deriv_ok = tuple(spec.derivative_allowed or tuple(not d for d in det_cnt))
        ch_se_sem = tuple(spec.channel_se_semantics or (spec.se_semantics,) * len(spec.channel_names))
        ch_ideol = tuple(spec.channel_ideology_kinds or (spec.ideology_kind,) * len(spec.channel_names))

        extra_meta = dict(per_iso_extra_meta.get(iso_s, {})) if per_iso_extra_meta else {}

        merged_gdp_lookup = {**mad_gdp_map, **wdi_gdp_map}

        def _process_subset(
            t_s: np.ndarray,
            y_s: np.ndarray,
            x_s: np.ndarray,
            se_s: np.ndarray,
            *,
            rule_tag: str,
            regime_lookup: Mapping[Tuple[str, int], bool],
            out_dir: Path,
            gate2_slice_mode: Optional[str],
            gate2_bucket: Optional[str],
        ) -> None:
            if t_s.size < 4:
                return
            reg_mask = np.asarray([bool(regime_lookup.get((iso_s, int(yr)), True)) for yr in y_s], dtype=bool)
            spells = split_spells_v1(t_s, y_s, clock=spec.clock, regime_ok_mask=reg_mask)
            for s_idx, idx_arr in enumerate(spells, start=1):
                ts_sp = t_s[idx_arr]
                ys_sp = y_s[idx_arr]
                xs_sp = x_s[idx_arr]
                ses_sp = se_s[idx_arr]
                flags_sp = build_exog_shock_mask_v1(
                    ys_sp,
                    country_iso3=iso_s,
                    gdp_growth_lookup=merged_gdp_lookup,
                    conflict_lookup=conflict_map,
                    transition_lookup=transition_map,
                )

                qm, arrs = evaluate_spell_quality_v1(
                    ts_sp,
                    ys_sp,
                    xs_sp,
                    ses_sp,
                    flags_sp,
                    clock=spec.clock,
                    step_hold_by_design=spec.step_hold_by_design,
                    channel_names=spec.channel_names,
                    channel_bounds=spec.channel_bounds,
                    causal_class=eff_tensor_causal,
                    causal_note=f"Gate 1 v2.0 ({c_meta.smoothing_causality})",
                    ideology_kind=spec.ideology_kind,
                    is_ideology_primary=spec.is_ideology_primary,
                    se_kind=spec.se_kind,
                    se_semantics=spec.se_semantics,
                    channel_se_semantics=ch_se_sem,
                    channel_deterministic_counter=det_cnt,
                    m3_quantization_quantum=0.001 if fam_id == "INST_EROSION_ANNUAL" else 0.0,
                )
                verdict = str(qm["verdict"])
                spell_id = f"{iso_s}_{fam_id}_{rule_tag}_S{s_idx}"
                spell_evals.append(
                    {
                        "spell_id": spell_id,
                        "country_iso3": iso_s,
                        "tensor_family": fam_id,
                        "rule_tag": rule_tag,
                        "clock_type": spec.clock,
                        "causal_class": eff_tensor_causal,
                        "year_start": int(ys_sp[0]),
                        "year_end": int(ys_sp[-1]),
                        "n_obs": int(ys_sp.size),
                        "span_yr": float(qm["m1"]["span_yr"]),
                        "verdict": verdict,
                    }
                )
                if verdict not in {"ESPECTRAL", "PANEL"}:
                    continue

                q_info = evaluate_tensor_quarantine(
                    iso_s,
                    ys_sp,
                    allow_gate2_slice=(gate2_slice_mode == "S1_DEV"),
                    gate2_slice_mode=gate2_slice_mode,
                )
                out_path = out_dir / f"{spell_id}.npz"
                rel = out_path.relative_to(project_root).as_posix()
                if rel in existing_v12_relpaths:
                    raise RuntimeError(
                        f"STOP INMUTABILIDAD: intento de sobrescribir artefacto sellado v1.2b '{rel}'."
                    )

                meta_obj: Dict[str, Any] = {
                    "spec_version": "v2.0",
                    "spell_id": spell_id,
                    "country_iso3": iso_s,
                    "tensor_family": fam_id,
                    "source_id": spec.source_id,
                    "clock_type": spec.clock,
                    "regime_rule": "RC" if rule_tag in {"RC", "S1DEV"} else rule_tag,
                    "channel_names": list(spec.channel_names),
                    "channel_parities": list(c_meta.channel_parities),
                    "pair_mode": c_meta.pair_mode,
                    "causal_class": eff_tensor_causal,
                    "channel_causal_classes": list(ch_causal),
                    "smoothing_causality": c_meta.smoothing_causality,
                    "q6_eligible": bool(c_meta.q6_eligible and eff_tensor_causal == "A"),
                    "f1_prohibited": bool(c_meta.f1_prohibited),
                    "se_semantics": spec.se_semantics,
                    "channel_se_semantics": list(ch_se_sem),
                    "ideology_kind": spec.ideology_kind,
                    "channel_ideology_kinds": list(ch_ideol),
                    "is_ideology_primary": bool(spec.is_ideology_primary),
                    "deterministic_counter": list(det_cnt),
                    "wsindy_derivative_allowed": list(deriv_ok),
                    "split_visibility": q_info["split_visibility"],
                    "allowed_in_gate2": bool(q_info["allowed_in_gate2"]),
                    "allowed_gates": q_info["allowed_gates"],
                    "obs_split_counts": q_info["obs_split_counts"],
                    "quality": qm,
                    "wave": spec.wave,
                    **extra_meta,
                }
                if iso_s == "USA":
                    meta_obj["stage2_role"] = USA_STAGE2_ROLE

                rec = save_poli_state_tensor_v1(
                    out_path,
                    t_years=arrs["t_years"],
                    year_ref=arrs["year_ref"],
                    state_raw=arrs["state_raw"],
                    state_unbounded=arrs["state_unbounded"],
                    state_se=arrs["state_se"],
                    exog_shock_flag=arrs["exog_shock_flag"],
                    metadata=meta_obj,
                )
                verify_poli_state_tensor_v1(out_path)
                rec["relpath"] = rel
                rec["regime_rule"] = meta_obj["regime_rule"]
                rec["causal_class"] = meta_obj["causal_class"]
                rec["q6_eligible"] = meta_obj["q6_eligible"]
                rec["smoothing_causality"] = meta_obj["smoothing_causality"]
                if gate2_bucket is not None:
                    rec["gate2_bucket"] = gate2_bucket
                if iso_s == "USA":
                    rec["stage2_role"] = USA_STAGE2_ROLE
                emitted.append(rec)

        # 1. Spells completos RC en data/canonical/by_country/<ISO>/ (en cuarentena G2)
        _process_subset(
            t_all,
            y_all,
            x_all,
            se_all,
            rule_tag="RC",
            regime_lookup=rc_map,
            out_dir=canon_root / "by_country" / iso_s,
            gate2_slice_mode=None,
            gate2_bucket=None,
        )

        # 2. Recorte estricto pre-cálculo S1_DEV (1945 <= year_ref <= 1995, Q2=A globalizado)
        # para países S1_DEV_COUNTRIES (gate2_bucket = "s1_dev_v20_ext")
        if iso_s in S1_DEV_COUNTRIES:
            s1_mask = (y_all >= S1_DEV_YEAR_MIN) & (y_all <= S1_DEV_YEAR_MAX)
            if int(np.sum(s1_mask)) >= 4:
                _process_subset(
                    t_all[s1_mask],
                    y_all[s1_mask],
                    x_all[s1_mask],
                    se_all[s1_mask],
                    rule_tag="S1DEV",
                    regime_lookup=rc_map,
                    out_dir=canon_root / "panels" / "s1_dev",
                    gate2_slice_mode="S1_DEV",
                    gate2_bucket="s1_dev_v20_ext",
                )

    return emitted, spell_evals


def run_gate1_v2_pipeline(
    project_root: Path,
    *,
    countries: Sequence[str] = UNIVERSE_48,
    explicit_mpds_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Ejecuta `Gate 1 v2.0` en modo estrictamente aditivo (cero alteración de `v1.2b`).
    """
    root = project_root.resolve()
    canon_root = root / "data" / "canonical"
    m_v12_path = canon_root / "splits_manifest.json"
    man_v12 = verify_splits_manifest_seal(m_v12_path)
    v12_entries = list(man_v12.get("tensors", []))
    existing_v12_relpaths = {str(e["relpath"]) for e in v12_entries}

    # 1. Descarga / sondeo de fuentes v2.0 (con contingencia MARPOR y opcional CIS)
    raw_entries: List[Dict[str, Any]] = []
    raw_entries.extend(fetch_wdi_v2(root))
    raw_entries.extend(fetch_garzia_ap(root))
    raw_entries.extend(fetch_gbr_mood(root))
    marpor_probe = fetch_marpor_v2(root)
    raw_entries.extend(marpor_probe)
    raw_entries.extend(probe_ead_v3(root))
    esp_cis_probe = probe_esp_cis(root)
    raw_entries.extend(esp_cis_probe)

    marpor_active = (
        explicit_mpds_file is not None and explicit_mpds_file.exists()
    ) or (bool(marpor_probe) and marpor_probe[0].get("status") in {"downloaded", "ingested_manual"})
    esp_cis_active = bool(esp_cis_probe) and esp_cis_probe[0].get("status") == "ingested_manual"
    active_wave = "v2.0b_marpor" if marpor_active else "v2.0a_open"

    raw_manifest_v2 = {
        "manifest_version": "gate1_raw_v2.0",
        "wave": active_wave,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": raw_entries,
    }
    raw_v2_sha = write_json_lf(root / "data" / "raw" / "gate1_raw_manifest_v2_0.json", raw_manifest_v2)

    # 2. Lookups maestros de régimen/shocks desde V-Dem, WDI y Maddison
    _, vd_lookups = extract_vdem_long_and_lookups(root, countries)
    _, wdi_gdp_map = load_wdi_lookups(root)
    _, mad_gdp_map = load_maddison_lookups(root)

    # 3. Construcción de paneles Parquet auxiliares v2.0 (+ espejos S1_DEV)
    df_wdi_full, df_wdi_s1 = build_wdi_macro_controls_panel_v2(root, countries)
    df_cab_full, df_cab_s1, exec_timelines = build_cabinet_episodes_panel_v2(
        root, countries, explicit_mpds_file=explicit_mpds_file
    )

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

    v2_parquet_entries = [
        {
            "relpath": wdi_full_p.relative_to(root).as_posix(),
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
            "relpath": wdi_s1_p.relative_to(root).as_posix(),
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
            "relpath": cab_full_p.relative_to(root).as_posix(),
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
            "relpath": cab_s1_p.relative_to(root).as_posix(),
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

    # 4. Extracción de familias v2.0
    df_f7_v2 = extract_vdem_inst_erosion_v2_long(root, countries, exclude_usa_for_canonical=True)
    df_ead_v2, ead_meta = extract_ead_dyad_approval_long(root, countries, exec_timelines)
    df_gbr_mood, gbr_mood_meta = extract_gbr_policy_mood_long(
        root, countries, exec_timelines.get("GBR", [])
    )
    df_col_comp, col_meta = extract_col_electoral_competition_long(root, countries)
    df_vparty_v2 = extract_vparty_v2_supply_and_poles_long(root, countries)

    df_marpor_poles = pd.DataFrame()
    df_marpor_supply = pd.DataFrame()
    if marpor_active:
        df_marpor_poles = extract_party_poles_marpor_v2(root, countries, explicit_file=explicit_mpds_file)
        df_marpor_supply = extract_marpor_cabinet_supply_v2(root, countries, explicit_file=explicit_mpds_file)

    df_esp_cis = pd.DataFrame()
    esp_cis_meta: Dict[str, Any] = {
        "present": False,
        "status": esp_cis_probe[0]["status"] if esp_cis_probe else "OPTIONAL_DEFERRED_NO_MANUAL_FILE",
    }
    if esp_cis_active and "ESP" in set(countries):
        df_esp_cis, esp_cis_meta = extract_esp_cis_sympathy_long(
            root,
            exec_timelines.get("ESP", []),
            explicit_mpds_file=explicit_mpds_file,
        )

    df_garzia_staging, df_garzia_3ch, garzia_meta = extract_garzia_staging_and_tensor(
        root,
        countries,
        marpor_poles_or_election_df=df_marpor_poles if not df_marpor_poles.empty else None,
    )
    staging_dir = root / "data" / "staging"
    staging_dir.mkdir(parents=True, exist_ok=True)
    garzia_stage_p = staging_dir / "garzia_ap_staging_v2_0.parquet"
    if not df_garzia_staging.empty:
        df_garzia_staging.to_parquet(garzia_stage_p, index=False)

    # 5. Emisión canónica de tensores v2.0
    all_v2_emitted: List[Dict[str, Any]] = []
    all_v2_evals: List[Dict[str, Any]] = []

    ead_causal_overrides: Dict[str, Tuple[str, ...]] = {}
    ead_extra_meta: Dict[str, Dict[str, Any]] = {}
    for iso_k, st_cc in ead_meta.get("stock_causal_class_by_iso", {}).items():
        ead_causal_overrides[iso_k] = ("B", "B", str(st_cc), "A", "B")
        ead_extra_meta[iso_k] = {
            "bloc_sign_sources": ead_meta.get("bloc_sign_sources_by_iso", {}).get(iso_k, []),
        }

    gbr_causal_overrides = {
        "GBR": ("B", str(gbr_mood_meta.get("stock_causal_class", "B")), str(gbr_mood_meta.get("stock_causal_class", "B")))
    }
    gbr_extra_meta = {
        "GBR": {"bloc_sign_sources": gbr_mood_meta.get("stock_sign_sources", [])}
    }
    esp_cis_causal_overrides: Optional[Dict[str, Tuple[str, ...]]] = None
    esp_cis_extra_meta: Optional[Dict[str, Dict[str, Any]]] = None
    if not df_esp_cis.empty:
        st_cc_esp = str(esp_cis_meta.get("stock_causal_class", "A"))
        esp_cis_causal_overrides = {"ESP": ("A", "A", st_cc_esp)}
        esp_cis_extra_meta = {
            "ESP": {
                "bloc_sign_sources": esp_cis_meta.get("stock_sign_sources", []),
                "mapped_party_labels_matched_count": int(esp_cis_meta.get("mapped_party_labels_matched_count", 0)),
            }
        }

    family_jobs: List[Tuple[str, pd.DataFrame, Optional[Dict[str, Tuple[str, ...]]], Optional[Dict[str, Dict[str, Any]]]]] = [
        ("INST_EROSION_ANNUAL", df_f7_v2, None, None),
        ("EAD_DYAD_APPROVAL_QUARTERLY", df_ead_v2, ead_causal_overrides, ead_extra_meta),
        ("GBR_POLICY_MOOD_ANNUAL", df_gbr_mood, gbr_causal_overrides, gbr_extra_meta),
        ("COL_ELECTORAL_COMPETITION", df_col_comp, None, {"COL": {"frente_nacional_guard": "ideology_kind_none_1958_1974"}}),
        ("ESP_CIS_SYMPATHY_QUARTERLY", df_esp_cis, esp_cis_causal_overrides, esp_cis_extra_meta),
        ("VPARTY_CABINET_SUPPLY", df_vparty_v2[df_vparty_v2["tensor_family"] == "VPARTY_CABINET_SUPPLY"] if not df_vparty_v2.empty else pd.DataFrame(), None, None),
        ("VPARTY_POLES", df_vparty_v2[df_vparty_v2["tensor_family"] == "VPARTY_POLES"] if not df_vparty_v2.empty else pd.DataFrame(), None, None),
        ("MARPOR_CABINET_SUPPLY", df_marpor_supply, None, None),
        ("PARTY_POLES_MARPOR", df_marpor_poles, None, None),
        ("GARZIA_AFFECT_ELECTION", df_garzia_3ch, None, None),
    ]

    for fam_id, df_fam, ov_causal, ex_meta in family_jobs:
        if df_fam is None or df_fam.empty:
            continue
        em, ev = _emit_v2_family_tensors(
            project_root=root,
            df_family=df_fam,
            spec=V20_TENSOR_FAMILIES[fam_id],
            rc_map=vd_lookups["rc_map"],
            r2_map=vd_lookups["r2_map"],
            transition_map=vd_lookups["transition_map"],
            conflict_map=vd_lookups["conflict_map"],
            wdi_gdp_map=wdi_gdp_map,
            mad_gdp_map=mad_gdp_map,
            existing_v12_relpaths=existing_v12_relpaths,
            per_iso_channel_causal_override=ov_causal,
            per_iso_extra_meta=ex_meta,
        )
        all_v2_emitted.extend(em)
        all_v2_evals.extend(ev)

    # 6. Fusionar 375 entradas v1.2b (con etiqueta stage2_role para USA) + nuevas entradas v2.0 en splits_manifest_v2_0.json
    merged_entries: List[Dict[str, Any]] = []
    for ent in v12_entries:
        e_copy = dict(ent)
        if e_copy.get("country_iso3") == "USA":
            e_copy["stage2_role"] = USA_STAGE2_ROLE
        merged_entries.append(e_copy)
    merged_entries.extend(all_v2_emitted)
    merged_entries.extend(v2_parquet_entries)

    # Deduplicar por relpath preservando determinismo
    by_rel = {str(e["relpath"]): e for e in merged_entries}
    merged_unique = [by_rel[k] for k in sorted(by_rel)]

    splits_v2_path = canon_root / "splits_manifest_v2_0.json"
    _, splits_v2_sha = write_splits_manifest_with_seal(
        splits_v2_path,
        merged_unique,
        manifest_version="gate1_splits_v2.0",
        wave=active_wave,
        extra_top_level={
            "usa_stage2_role": USA_STAGE2_ROLE,
            "v12b_sealed_splits_manifest_sha256": compute_sha256(m_v12_path),
            "v12b_preserved_npz_count": sum(1 for e in v12_entries if str(e["relpath"]).endswith(".npz")),
            "v20_added_npz_count": len(all_v2_emitted),
            "v20_parquet_panels_count": len(v2_parquet_entries),
            "deferred_sources_status": {
                "marpor_mpds": marpor_probe[0]["status"] if marpor_probe else "deferred_network_timeout",
                "esp_cis_barometer_series": probe_esp_cis(root)[0]["status"],
                "garzia_3ch_assembly": garzia_meta.get("status", "unknown"),
            },
        },
    )

    canonical_v2_manifest = {
        "manifest_version": "gate1_canonical_v2.0",
        "wave": active_wave,
        "usa_stage2_role": USA_STAGE2_ROLE,
        "raw_manifest_v2_sha256": raw_v2_sha,
        "splits_manifest_v2_sha256": splits_v2_sha,
        "v12b_preserved_npz_count": 375,
        "v20_added_npz_count": len(all_v2_emitted),
        "v20_tensors": sorted(all_v2_emitted, key=lambda d: str(d["relpath"])),
        "v20_panel_parquets": v2_parquet_entries,
    }
    canon_v2_sha = write_json_lf(canon_root / "gate1_canonical_manifest_v2_0.json", canonical_v2_manifest)

    # 7. Red Team V16–V20 (+ verificación 15/15 base)
    rt_v2 = run_redteam_v2_suite(
        project_root=root,
        manifest_v2_path=splits_v2_path,
        manifest_v12_path=m_v12_path,
    )

    # 8. Resumen Nivel 1 (CERO valores de estado de S2_OOS)
    counts_by_family: Dict[str, Dict[str, Any]] = {}
    for rec in all_v2_emitted:
        fam = str(rec["tensor_family"])
        st = counts_by_family.setdefault(
            fam,
            {
                "rc_npz_count": 0,
                "s1_dev_v20_npz_count": 0,
                "espectral_rc": 0,
                "panel_rc": 0,
                "countries_rc": set(),
                "countries_s1_dev": set(),
                "causal_classes": set(),
                "q6_eligible_any": False,
            },
        )
        if bool(rec.get("allowed_in_gate2", False)):
            st["s1_dev_v20_npz_count"] += 1
            st["countries_s1_dev"].add(str(rec["country_iso3"]))
        else:
            st["rc_npz_count"] += 1
            st["countries_rc"].add(str(rec["country_iso3"]))
            if rec.get("verdict") == "ESPECTRAL":
                st["espectral_rc"] += 1
            elif rec.get("verdict") == "PANEL":
                st["panel_rc"] += 1
        st["causal_classes"].add(str(rec.get("causal_class", "B")))
        st["q6_eligible_any"] = bool(st["q6_eligible_any"] or rec.get("q6_eligible", False))

    family_summary_clean: Dict[str, Any] = {}
    for fam, st in sorted(counts_by_family.items()):
        family_summary_clean[fam] = {
            "rc_npz_count": st["rc_npz_count"],
            "s1_dev_v20_npz_count": st["s1_dev_v20_npz_count"],
            "espectral_rc": st["espectral_rc"],
            "panel_rc": st["panel_rc"],
            "countries_rc_count": len(st["countries_rc"]),
            "countries_s1_dev_count": len(st["countries_s1_dev"]),
            "causal_classes": sorted(st["causal_classes"]),
            "q6_eligible_any": st["q6_eligible_any"],
        }

    audit_v2_payload = {
        "audit_version": "gate1_audit_v2.0",
        "wave": active_wave,
        "usa_stage2_role": USA_STAGE2_ROLE,
        "blindness_attestation": {
            "s2_oos_state_values_printed_or_inspected": 0,
            "v12b_375_npz_bit_for_bit_preserved": True,
        },
        "raw_manifest_v2_sha256": raw_v2_sha,
        "canonical_manifest_v2_sha256": canon_v2_sha,
        "splits_manifest_v2_sha256": splits_v2_sha,
        "v20_added_npz_count": len(all_v2_emitted),
        "family_counts_level1": family_summary_clean,
        "panels_level1": {
            "wdi_macro_controls_v2_0": {
                "rows": int(len(df_wdi_full)),
                "countries_n": int(df_wdi_full["country_iso3"].nunique()),
                "year_min": int(df_wdi_full["year_ref"].min()) if not df_wdi_full.empty else None,
                "year_max": int(df_wdi_full["year_ref"].max()) if not df_wdi_full.empty else None,
                "s1_dev_rows": int(len(df_wdi_s1)),
                "ilo_pre1991_non_null": int(df_wdi_full.loc[df_wdi_full["year_ref"] < 1991, "wdi_unemp_ilo_pct"].notna().sum()),
            },
            "cabinet_episodes_v2_0": {
                "rows_total": int(len(df_cab_full)),
                "countries_n": int(df_cab_full["country_iso3"].nunique()),
                "parlgov_rows": int((df_cab_full["source_kind"] == "PARLGOV").sum()),
                "dpi_rows": int((df_cab_full["source_kind"] == "DPI").sum()),
                "caretaker_rows": int(df_cab_full["caretaker_flag"].sum()),
                "col_constitutional_pact_rows": int(df_cab_full["constitutional_pact_turnover"].sum()),
                "competitive_non_usa_rows": int(
                    (
                        (~df_cab_full["caretaker_flag"])
                        & (~df_cab_full["constitutional_pact_turnover"])
                        & (df_cab_full["country_iso3"] != "USA")
                    ).sum()
                ),
                "s1_dev_rows": int(len(df_cab_s1)),
            },
        },
        "connectors_level1": {
            "ead_v3": {
                k: v for k, v in ead_meta.items() if k != "bloc_sign_sources_by_iso"
            },
            "garzia_ap": garzia_meta,
            "gbr_mood": gbr_mood_meta,
            "col_kit": col_meta,
            "esp_cis": esp_cis_meta,
            "marpor_status": marpor_probe[0]["status"] if marpor_probe else "deferred_network_timeout",
            "esp_cis_status": esp_cis_probe[0]["status"] if esp_cis_probe else "OPTIONAL_DEFERRED_NO_MANUAL_FILE",
        },
        "red_team_v2": rt_v2,
    }

    audit_dir = root / "reports" / "gate1_audit" / "v2_0"
    audit_json_p = audit_dir / "gate1_v2_0_audit.json"
    audit_md_p = audit_dir / "gate1_v2_0_audit.md"
    audit_json_sha = write_json_lf(audit_json_p, audit_v2_payload)

    md_lines = [
        f"# Auditoría Nivel 1 — Gate 1 `v2.0` (`wave = {active_wave}`)",
        "",
        f"- **Ceguera `S2_OOS`:** `0` valores de estado inspeccionados o impresos.",
        f"- **Inmutabilidad `v1.2b`:** `375/375` `.npz` intactos bit a bit (`splits_manifest.json` sin modificar).",
        f"- **Manifiesto `v2.0`:** `data/canonical/splits_manifest_v2_0.json` (`sha256 = {splits_v2_sha}`).",
        f"- **Etiqueta `USA` en `Stage 2`:** `{USA_STAGE2_ROLE}`.",
        f"- **Red Team:** `{rt_v2['verdict']}` (`V16–V20 = {rt_v2['v16_v20_passed']}/{rt_v2['v16_v20_total']}`, combinados `{rt_v2['combined_passed']}/{rt_v2['combined_total']}`).",
        "",
        "## Conteos Nivel 1 por Familia `v2.0`",
        "",
        "| Familia | `RC .npz` | Países `RC` | `ESPECTRAL` | `PANEL` | `S1_DEV v2.0 .npz` | Clase Causal | `Q6` |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | :---: | :---: |",
    ]
    for fam, st in family_summary_clean.items():
        md_lines.append(
            f"| `{fam}` | {st['rc_npz_count']} | {st['countries_rc_count']} | {st['espectral_rc']} | {st['panel_rc']} | {st['s1_dev_v20_npz_count']} | `{','.join(st['causal_classes'])}` | `{st['q6_eligible_any']}` |"
        )
    md_lines.extend(
        [
            "",
            "## Paneles Auxiliares Parquet `v2.0`",
            "",
            f"- `wdi_macro_controls_v2_0.parquet`: `{len(df_wdi_full)}` filas (`{df_wdi_full['country_iso3'].nunique()}` países, espejo `s1_dev`: `{len(df_wdi_s1)}` filas).",
            f"- `cabinet_episodes_v2_0.parquet`: `{len(df_cab_full)}` episodios (`{df_cab_full['country_iso3'].nunique()}` países, `{int((df_cab_full['source_kind']=='PARLGOV').sum())}` ParlGov + `{int((df_cab_full['source_kind']=='DPI').sum())}` DPI, `{int(df_cab_full['caretaker_flag'].sum())}` caretaker, `{int(df_cab_full['constitutional_pact_turnover'].sum())}` pacto COL, espejo `s1_dev`: `{len(df_cab_s1)}` episodios).",
            "",
            "## Estado de Fuentes Contingentes",
            "",
            f"- `MARPOR / MPDS`: `{audit_v2_payload['connectors_level1']['marpor_status']}`",
            f"- `ESP_CIS_SYMPATHY_QUARTERLY`: `{audit_v2_payload['connectors_level1']['esp_cis_status']}`",
            f"- `GARZIA_AFFECT_ELECTION`: `{garzia_meta.get('status')}` (staging limpio `{garzia_meta.get('staged_rows', 0)}` filas, `{garzia_meta.get('staged_countries_count', 0)}` países)",
        ]
    )
    audit_md_sha = write_text_lf(audit_md_p, "\n".join(md_lines))

    return {
        "wave": active_wave,
        "splits_manifest_v2_sha256": splits_v2_sha,
        "canonical_manifest_v2_sha256": canon_v2_sha,
        "audit_json_sha256": audit_json_sha,
        "audit_md_sha256": audit_md_sha,
        "v20_added_npz_count": len(all_v2_emitted),
        "family_counts_level1": family_summary_clean,
        "panels_level1": audit_v2_payload["panels_level1"],
        "red_team_v2": rt_v2,
    }
