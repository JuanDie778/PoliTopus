"""Orquestador punta a punta del ETL Piloto (USA, GBR, ESP, COL)."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from etl.pilot.download import download_all_pilot_sources
from etl.pilot.extract import build_pilot_staging
from etl.pilot.quality import evaluate_spell_quality
from etl.pilot.report import write_pilot_report
from etl.pilot.sources import PILOT_COUNTRIES, PILOT_SOURCES
from etl.pilot.spells import split_spells
from etl.pilot.tensor import (
    build_exog_shock_flags,
    save_poli_state_tensor,
    write_canonical_manifest,
)

TENSOR_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "tensor_family": "VDEM_ANNUAL",
        "source_id": "vdem_annual",
        "channels": ("v2cacamps", "v2x_polyarchy"),
        "bounds": (None, (0.0, 1.0)),
        "gap_limit_yr": 3.0,
        "se_kind": "posterior_sd",
    },
    {
        "tensor_family": "VPARTY_ELECTION",
        "source_id": "vparty_election",
        "channels": ("vparty_lr_center", "vparty_lr_dispersion"),
        "bounds": (None, None),
        "gap_limit_yr": 10.0,
        "se_kind": "posterior_propagated",
    },
    {
        "tensor_family": "PARLGOV_ELECTION",
        "source_id": "parlgov_election",
        "channels": ("parlgov_lr_center", "parlgov_dalton_pol"),
        "bounds": ((0.0, 10.0), (0.0, 1.0)),
        "gap_limit_yr": 10.0,
        "se_kind": "none",
    },
    {
        "tensor_family": "VOTEVIEW_HOUSE",
        "source_id": "voteview_members",
        "channels": ("dem_median_dim1", "rep_median_dim1"),
        "bounds": ((-1.0, 1.0), (-1.0, 1.0)),
        "gap_limit_yr": 6.0,
        "se_kind": "derived_mad_se",
    },
)


def _pivot_country_tensor_frame(
    df_long: pd.DataFrame,
    tensor_family: str,
    country_iso3: str,
    channels: Tuple[str, str],
) -> Optional[pd.DataFrame]:
    sub = df_long[
        (df_long["tensor_family"] == tensor_family)
        & (df_long["country_iso3"] == country_iso3)
        & (df_long["variable"].isin(channels))
    ].copy()
    if sub.empty:
        return None

    c0, c1 = channels
    f0 = sub[sub["variable"] == c0][["t_years", "year_ref", "value", "se", "v2x_regime", "date_imputed"]].rename(
        columns={"value": "val_0", "se": "se_0"}
    )
    f1 = sub[sub["variable"] == c1][["t_years", "value", "se"]].rename(
        columns={"value": "val_1", "se": "se_1"}
    )
    merged = pd.merge(f0, f1, on="t_years", how="inner").sort_values("t_years").reset_index(drop=True)
    # Si existieran colisiones exactas de t_years al micro-día, promediar limpiamente para mantener Δt > 0
    if merged["t_years"].duplicated().any():
        merged = (
            merged.groupby("t_years", as_index=False)
            .agg(
                {
                    "year_ref": "first",
                    "val_0": "mean",
                    "se_0": "mean",
                    "val_1": "mean",
                    "se_1": "mean",
                    "v2x_regime": "first",
                    "date_imputed": "any",
                }
            )
            .sort_values("t_years")
            .reset_index(drop=True)
        )
    return merged if len(merged) >= 2 else None


def run_pilot_pipeline(project_root: Optional[Path] = None) -> Dict[str, Any]:
    root = (project_root or Path(__file__).resolve().parents[2]).resolve()

    # 1. Descarga reproducible y manifiesto SHA-256
    raw_manifest = download_all_pilot_sources(root)
    raw_sha_by_id = {s["source_id"]: s["sha256"] for s in raw_manifest["sources"]}
    spec_by_id = {s.source_id: s for s in PILOT_SOURCES}

    # 2. Extracción a formato largo en staging (cero interpolación)
    df_long, staging_manifest = build_pilot_staging(root)

    # 3. Limpiar directorio de tensores piloto previos para garantizar determinismo exacto
    pilot_canon_dir = root / "data" / "canonical" / "pilot"
    pilot_canon_dir.mkdir(parents=True, exist_ok=True)
    for old_npz in pilot_canon_dir.glob("*.npz"):
        old_npz.unlink()

    canonical_records: List[Dict[str, Any]] = []
    spell_telemetry: List[Dict[str, Any]] = []

    for tspec in TENSOR_SPECS:
        tfam = tspec["tensor_family"]
        sid = tspec["source_id"]
        src_spec = spec_by_id[sid]
        ch_pair: Tuple[str, str] = tspec["channels"]
        b_pair = tspec["bounds"]
        gap_lim = float(tspec["gap_limit_yr"])

        for iso in PILOT_COUNTRIES:
            wide = _pivot_country_tensor_frame(df_long, tfam, iso, ch_pair)
            if wide is None:
                continue

            t_all = np.ascontiguousarray(wide["t_years"].to_numpy(dtype=np.float64))
            x_all = np.ascontiguousarray(
                np.column_stack(
                    (
                        wide["val_0"].to_numpy(dtype=np.float64),
                        wide["val_1"].to_numpy(dtype=np.float64),
                    )
                ),
                dtype=np.float64,
            )
            se_all = np.ascontiguousarray(
                np.column_stack(
                    (
                        wide["se_0"].to_numpy(dtype=np.float64),
                        wide["se_1"].to_numpy(dtype=np.float64),
                    )
                ),
                dtype=np.float64,
            )
            reg_vals = wide["v2x_regime"].to_numpy(dtype=np.float64)
            stg_times = set(t_all.tolist())

            for rule_tag, reg_thr in (("R1", 1.0), ("R2", 2.0)):
                reg_ok = np.isfinite(reg_vals) & (reg_vals >= reg_thr)
                idx_spells = split_spells(t_all, gap_limit_yr=gap_lim, regime_ok=reg_ok, min_points=2)

                for s_num, idx_arr in enumerate(idx_spells, start=1):
                    spell_id = f"{iso}_{tfam}_{rule_tag}_S{s_num}"
                    t_sub = t_all[idx_arr]
                    x_sub = x_all[idx_arr]
                    se_sub = se_all[idx_arr]
                    fl_sub = build_exog_shock_flags(t_sub)

                    q_metrics, clean_arrays = evaluate_spell_quality(
                        t_sub,
                        x_sub,
                        se_sub,
                        fl_sub,
                        channel_names=ch_pair,
                        channel_bounds=b_pair,
                        causal_class=src_spec.causal_class,
                        causal_note=src_spec.causal_note,
                        se_kind=tspec["se_kind"],
                    )

                    meta_obj = {
                        "spell_id": spell_id,
                        "country_iso3": iso,
                        "tensor_family": tfam,
                        "regime_rule": rule_tag,
                        "regime_threshold": reg_thr,
                        "channels": list(ch_pair),
                        "source_ids": [sid],
                        "raw_sha256": {sid: raw_sha_by_id.get(sid)},
                        "causal_class": src_spec.causal_class,
                        "quality": q_metrics,
                    }

                    npz_path = pilot_canon_dir / f"{spell_id}.npz"
                    rec = save_poli_state_tensor(
                        npz_path,
                        t_years=clean_arrays["t_years"],
                        state_raw=clean_arrays["state_raw"],
                        state_unbounded=clean_arrays["state_unbounded"],
                        state_se=clean_arrays["state_se"],
                        exog_shock_flag=clean_arrays["exog_shock_flag"],
                        metadata=meta_obj,
                        staging_timestamps=stg_times,
                    )
                    rec_rel = dict(rec)
                    rec_rel["relpath"] = npz_path.relative_to(root).as_posix()
                    canonical_records.append(rec_rel)

                    spell_telemetry.append(
                        {
                            "spell_id": spell_id,
                            "country_iso3": iso,
                            "tensor_family": tfam,
                            "regime_rule": rule_tag,
                            "channels": list(ch_pair),
                            "t_start": rec_rel["t_start"],
                            "t_end": rec_rel["t_end"],
                            "npz_relpath": rec_rel["relpath"],
                            "npz_sha256": rec_rel["sha256"],
                            "quality": q_metrics,
                        }
                    )

    write_canonical_manifest(root / "data" / "canonical" / "pilot_canonical_manifest.json", canonical_records)

    telemetry = {
        "study": "PoliTopus ETL Pilot (Vertical Slice: USA, GBR, ESP, COL)",
        "spec_version": "DATA_QUALITY_SPEC v0.1",
        "source_specs": [asdict(s) for s in PILOT_SOURCES],
        "raw_manifest": raw_manifest,
        "staging_manifest": staging_manifest,
        "canonical_tensor_count": len(canonical_records),
        "spells": spell_telemetry,
    }

    metrics_out = root / "reports" / "etl_pilot" / "quality_metrics.json"
    metrics_out.parent.mkdir(parents=True, exist_ok=True)
    metrics_out.write_text(json.dumps(telemetry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    write_pilot_report(telemetry, root / "reports" / "etl_pilot_report.md")
    return telemetry


if __name__ == "__main__":
    out = run_pilot_pipeline()
    print(
        f"ETL Piloto completado: {out['canonical_tensor_count']} tensores auditados -> reports/etl_pilot_report.md"
    )
