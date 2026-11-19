"""Orquestador modular del ETL Gate 1 v1.0 (fases fetch/staging en 1B y emisión canonical/auditoría en 1C)."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List, Sequence

import pandas as pd

from etl.connectors.ches import extract_ches_election_long, fetch_ches, load_ches_la_2020_party_summary
from etl.connectors.maddison import fetch_maddison, load_maddison_lookups, merge_macro_lookups
from etl.connectors.manual import probe_manual_sources
from etl.connectors.marpor import extract_marpor_long, fetch_marpor
from etl.connectors.parlgov import extract_parlgov_competition_long, fetch_parlgov
from etl.connectors.partyfacts import fetch_partyfacts
from etl.connectors.vdem import extract_vdem_long_and_lookups, fetch_vdem
from etl.connectors.voteview import extract_voteview_long, fetch_voteview
from etl.connectors.vparty import extract_vparty_long, fetch_vparty
from etl.connectors.wdi import fetch_wdi, load_wdi_lookups
from etl.core.io import compute_sha256, write_json_lf
from etl.core.splits import CORE_40, UNIVERSE_48


def resolve_country_list(mode: str) -> Sequence[str]:
    if mode == "core":
        return CORE_40
    if mode == "all":
        return UNIVERSE_48
    raise ValueError(f"Modo de países inválido '{mode}'; use 'core' o 'all'.")


def run_fetch_and_staging(project_root: Path, *, countries_mode: str = "all") -> Dict[str, Any]:
    """Ejecuta todas las descargas abiertas reproducibles y extrae las tablas de staging verificadas."""
    countries = resolve_country_list(countries_mode)
    raw_dir = project_root / "data" / "raw"
    staging_dir = project_root / "data" / "staging"
    raw_dir.mkdir(parents=True, exist_ok=True)
    staging_dir.mkdir(parents=True, exist_ok=True)

    raw_manifest_path = raw_dir / "gate1_raw_manifest.json"
    prev_raw_by_id: Dict[str, Dict[str, Any]] = {}
    if raw_manifest_path.exists():
        import json

        prev_payload = json.loads(raw_manifest_path.read_text(encoding="utf-8"))
        for item in prev_payload.get("sources", []):
            prev_raw_by_id[str(item["source_id"])] = item

    raw_entries: List[Dict[str, Any]] = []
    for fetcher in (
        fetch_vdem,
        fetch_vparty,
        fetch_voteview,
        fetch_parlgov,
        fetch_ches,
        fetch_partyfacts,
        fetch_wdi,
        fetch_maddison,
        fetch_marpor,
        probe_manual_sources,
    ):
        for entry in fetcher(project_root):
            prev_e = prev_raw_by_id.get(str(entry["source_id"]))
            if (
                prev_e is not None
                and prev_e.get("status") == entry.get("status")
                and prev_e.get("sha256") == entry.get("sha256")
            ):
                entry["checked_at_utc"] = prev_e.get("checked_at_utc", entry["checked_at_utc"])
            raw_entries.append(entry)

    raw_manifest = {
        "manifest_version": "gate1_raw_v1.0",
        "countries_mode": countries_mode,
        "countries_count": len(countries),
        "sources": raw_entries,
    }
    raw_manifest_sha = write_json_lf(raw_manifest_path, raw_manifest)

    df_vdem, vdem_lookups = extract_vdem_long_and_lookups(project_root, countries)
    df_vparty = extract_vparty_long(project_root, countries)
    df_voteview = extract_voteview_long(project_root, countries)
    df_parlgov = extract_parlgov_competition_long(project_root, countries)
    df_ches, ches_meta = extract_ches_election_long(project_root, countries)
    df_marpor = extract_marpor_long(project_root, countries)
    df_ches_la = load_ches_la_2020_party_summary(project_root)

    wdi_pop, wdi_gdp = load_wdi_lookups(project_root)
    mad_pop, mad_gdp = load_maddison_lookups(project_root)
    pop_merged, gdp_merged = merge_macro_lookups(
        wdi_pop=wdi_pop,
        wdi_gdp_growth=wdi_gdp,
        maddison_pop=mad_pop,
        maddison_gdp_growth=mad_gdp,
    )

    frames = [f for f in (df_vdem, df_vparty, df_voteview, df_parlgov, df_ches, df_marpor) if not f.empty]
    df_all = (
        pd.concat(frames, ignore_index=True)
        .sort_values(["tensor_family", "country_iso3", "t_years", "variable"])
        .reset_index(drop=True)
    )

    staging_parquet = staging_dir / "gate1_long.parquet"
    df_all.to_parquet(staging_parquet, index=False)

    by_source_cov: Dict[str, Any] = {}
    for sid, grp in df_all.groupby("source_id"):
        by_source_cov[str(sid)] = {
            "countries_n": int(grp["country_iso3"].nunique()),
            "rows_n": int(len(grp)),
            "year_min": int(grp["year_ref"].min()),
            "year_max": int(grp["year_ref"].max()),
        }

    by_family_cov: Dict[str, Any] = {}
    for fid, grp in df_all.groupby("tensor_family"):
        by_family_cov[str(fid)] = {
            "countries_n": int(grp["country_iso3"].nunique()),
            "rows_n": int(len(grp)),
            "year_min": int(grp["year_ref"].min()),
            "year_max": int(grp["year_ref"].max()),
        }

    staging_manifest = {
        "manifest_version": "gate1_staging_v1.0",
        "raw_manifest_sha256": raw_manifest_sha,
        "parquet_relpath": staging_parquet.relative_to(project_root).as_posix(),
        "parquet_bytes": staging_parquet.stat().st_size,
        "parquet_sha256": compute_sha256(staging_parquet),
        "total_rows": int(len(df_all)),
        "vdem_release": vdem_lookups["vdem_release"],
        "macro_coverage": {
            "pop_country_years": len(pop_merged),
            "gdp_growth_country_years": len(gdp_merged),
        },
        "ches_la_2020_parties_n": int(len(df_ches_la)),
        "ches_post_parlgov": ches_meta.get("post_parlgov_elections_added", {}),
        "by_source": by_source_cov,
        "by_family": by_family_cov,
    }
    staging_manifest_sha = write_json_lf(staging_dir / "gate1_staging_manifest.json", staging_manifest)

    return {
        "raw_manifest": raw_manifest,
        "raw_manifest_sha256": raw_manifest_sha,
        "staging_manifest": staging_manifest,
        "staging_manifest_sha256": staging_manifest_sha,
        "df_long": df_all,
        "vdem_lookups": vdem_lookups,
        "pop_lookup": pop_merged,
        "gdp_growth_lookup": gdp_merged,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Orquestador ETL Gate 1 (PoliTopus v1.0)")
    parser.add_argument("--countries", choices=("core", "all"), default="all")
    parser.add_argument("--stage-only", action="store_true", help="Ejecuta solo descarga y staging (Fase 1B)")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    res = run_fetch_and_staging(root, countries_mode=args.countries)
    st = res["staging_manifest"]
    print(
        f"[Gate 1 Staging OK] countries_mode={args.countries} | rows={st['total_rows']:,} | "
        f"staging_sha256={st['parquet_sha256'][:12]} | manifest_sha256={res['staging_manifest_sha256'][:12]}"
    )


if __name__ == "__main__":
    main()
