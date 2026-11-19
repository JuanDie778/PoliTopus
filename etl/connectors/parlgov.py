"""Conector ParlGov v1.0: restringido estrictamente a votos, escaños, gabinetes y fechas Tipo A (Anti-Blair)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Sequence

import numpy as np
import pandas as pd

from etl.core.io import fetch_open_url_cached
from etl.core.timeaxis import parse_date_to_timeaxis

PARLGOV_ELECTION_URL = "https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_election.csv"
PARLGOV_PARTY_URL = "https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_party.csv"
PARLGOV_CABINET_URL = "https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_cabinet.csv"


def fetch_parlgov(project_root: Path) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "parlgov"
    return [
        fetch_open_url_cached(
            source_id="parlgov_election",
            group_id="parlgov",
            title="ParlGov view_election (Resultados electorales parlamentarios Tipo A)",
            url=PARLGOV_ELECTION_URL,
            dest_file=raw_dir / "view_election.csv",
            project_root=project_root,
        ),
        fetch_open_url_cached(
            source_id="parlgov_party",
            group_id="parlgov",
            title="ParlGov view_party (Metadatos e IDs cruzados CMP/CHES de partidos)",
            url=PARLGOV_PARTY_URL,
            dest_file=raw_dir / "view_party.csv",
            project_root=project_root,
        ),
        fetch_open_url_cached(
            source_id="parlgov_cabinet",
            group_id="parlgov",
            title="ParlGov view_cabinet (Composición de gabinetes Tipo A)",
            url=PARLGOV_CABINET_URL,
            dest_file=raw_dir / "view_cabinet.csv",
            project_root=project_root,
        ),
    ]


def load_parlgov_election_shares(
    project_root: Path,
    countries: Sequence[str],
) -> pd.DataFrame:
    """
    Devuelve las cuotas electorales parlamentarias `Tipo A` puras (`vote_share`, `seats`, `election_date`)
    enlazadas con los IDs externos (`chess`, `cmp`) de `view_party.csv` para cruce con fuentes dinámicas.
    PROHIBIDO exponer `left_right` como canal ideológico primario (`DATA_QUALITY_SPEC v1.0` §3.1).
    """
    raw_dir = project_root / "data" / "raw" / "parlgov"
    pe_path = raw_dir / "view_election.csv"
    pp_path = raw_dir / "view_party.csv"
    if not pe_path.exists() or not pp_path.exists():
        return pd.DataFrame()

    pe = pd.read_csv(pe_path)
    pp = pd.read_csv(pp_path)[["party_id", "cmp", "chess", "family_name_short"]].drop_duplicates("party_id")

    sub = pe[
        pe["country_name_short"].isin(set(countries))
        & (pe["election_type"] == "parliament")
    ].copy()
    if sub.empty:
        return pd.DataFrame()

    sub = sub.merge(pp, on="party_id", how="left")
    rows: List[Dict[str, Any]] = []
    for r in sub.itertuples(index=False):
        vs = getattr(r, "vote_share", math.nan)
        seats = getattr(r, "seats", math.nan)
        s_tot = getattr(r, "seats_total", math.nan)
        eff_share = (
            float(vs)
            if (pd.notna(vs) and float(vs) > 0.0)
            else (
                100.0 * float(seats) / float(s_tot)
                if (pd.notna(seats) and pd.notna(s_tot) and float(s_tot) > 0.0 and float(seats) > 0.0)
                else 0.0
            )
        )
        if eff_share <= 0.0:
            continue
        t_yr, yr_ref, imp = parse_date_to_timeaxis(str(r.election_date))
        rows.append(
            {
                "country_iso3": str(r.country_name_short),
                "election_id": int(r.election_id),
                "election_date": str(r.election_date)[:10],
                "year_ref": int(yr_ref),
                "t_years": float(t_yr),
                "date_imputed": bool(imp),
                "parlgov_party_id": int(r.party_id),
                "ches_party_id": int(r.chess) if pd.notna(r.chess) else None,
                "marpor_party_id": int(r.cmp) if pd.notna(r.cmp) else None,
                "party_name_short": str(r.party_name_short),
                "eff_vote_share": eff_share,
            }
        )
    return pd.DataFrame(rows)


def extract_parlgov_competition_long(
    project_root: Path,
    countries: Sequence[str],
) -> pd.DataFrame:
    """
    Extrae un tensor institucional observacional puramente `Tipo A` (`PARLGOV_COMPETITION`):
      - `enp_votes`: número efectivo de partidos electorales de Laakso-Taagepera (`1 / sum(p_i^2)`).
      - `top2_concentration`: cuota conjunta de los dos primeros partidos (`[0, 1]`).
    No utiliza ningún puntaje ideológico estático `left_right` (`ideology_kind = "none"`).
    """
    shares = load_parlgov_election_shares(project_root, countries)
    if shares.empty:
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for (iso, e_id), grp in shares.groupby(["country_iso3", "election_id"]):
        w = grp["eff_vote_share"].to_numpy(dtype=np.float64)
        n_p = len(w)
        if n_p < 2:
            continue
        p = np.sort(w / float(np.sum(w)))[::-1]
        enp = float(1.0 / max(float(np.sum(p * p)), 1e-12))
        top2 = float(np.sum(p[:2]))

        t_yr = float(grp["t_years"].iloc[0])
        yr_ref = int(grp["year_ref"].iloc[0])
        imp = bool(grp["date_imputed"].iloc[0])

        for var_name, val_out in (
            ("enp_votes", enp),
            ("top2_concentration", top2),
        ):
            rows.append(
                {
                    "country_iso3": str(iso),
                    "tensor_family": "PARLGOV_COMPETITION",
                    "source_id": "parlgov_election",
                    "clock": "electoral",
                    "variable": var_name,
                    "year_ref": yr_ref,
                    "t_years": t_yr,
                    "value": float(val_out),
                    "se": math.nan,
                    "n_parties": int(n_p),
                    "date_imputed": imp,
                    "se_kind": "none",
                }
            )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values(["country_iso3", "t_years", "variable"]).reset_index(drop=True)
