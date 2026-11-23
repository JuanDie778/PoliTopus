"""Conector ParlGov v1.0: restringido estrictamente a votos, escaños, gabinetes y fechas Tipo A (Anti-Blair)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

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


# Mapeo de familia partidista ÚNICAMENTE como respaldo degradado Tipo B en 1945..1974 cuando MARPOR
# está offline y DPI/V-Party aún no inician (jamás usado como canal ideológico primario ni Tipo A).
_PARLGOV_PRE1975_FAMILY_FALLBACK_SIGN: Dict[str, float] = {
    "com": -1.0,
    "soc": -1.0,
    "eco": -0.75,
    "lib": 0.0,
    "agr": 0.0,
    "chr": 0.5,
    "con": 1.0,
    "right": 1.0,
}


def extract_parlgov_cabinet_episodes_v2(
    project_root: Path,
    countries: Sequence[str],
    *,
    censor_year: float = 2023.5,
) -> pd.DataFrame:
    """
    Extrae episodios de gabinete desde `data/raw/parlgov/view_cabinet.csv` (`29` países de `UNIVERSE_48`)
    con composición exacta por escaños, bandera `caretaker_flag`, `enp_parliament_seats`,
    `minority_cabinet_flag`, `coalition_cabinet_flag` y lista serializada de partidos del gabinete
    (`cabinet_party_specs`) para cruce estrictamente causal con `MARPOR` / `PartyFacts`.
    PROHIBIDO usar la columna estática `left_right` de ParlGov.
    """
    raw_dir = project_root / "data" / "raw" / "parlgov"
    cab_path = raw_dir / "view_cabinet.csv"
    party_path = raw_dir / "view_party.csv"
    if not cab_path.exists() or not party_path.exists():
        return pd.DataFrame()

    # No leemos 'left_right' en absoluto (cumplimiento físico Regla Anti-Tony-Blair)
    cab = pd.read_csv(
        cab_path,
        usecols=[
            "country_name_short",
            "election_date",
            "start_date",
            "cabinet_name",
            "caretaker",
            "cabinet_party",
            "prime_minister",
            "seats",
            "election_seats_total",
            "party_name_short",
            "election_id",
            "cabinet_id",
            "party_id",
        ],
    )
    pp = pd.read_csv(party_path, usecols=["party_id", "cmp", "family_name_short"]).drop_duplicates("party_id")

    target_set = set(countries)
    sub = cab[cab["country_name_short"].isin(target_set)].copy()
    if sub.empty:
        return pd.DataFrame()
    sub = sub.merge(pp, on="party_id", how="left")

    # Resumir cada cabinet_id único por país
    ep_rows: List[Dict[str, Any]] = []
    for (iso, cab_id), grp in sub.groupby(["country_name_short", "cabinet_id"]):
        start_str = str(grp["start_date"].iloc[0])[:10]
        elec_str = str(grp["election_date"].iloc[0])[:10]
        t_start, yr_start, _ = parse_date_to_timeaxis(start_str)
        t_elec, yr_elec, _ = parse_date_to_timeaxis(elec_str, fallback_year=yr_start)
        caretaker = bool(int(grp["caretaker"].iloc[0]) == 1)

        # ENP parlamentario en escaños sobre todos los partidos con seats > 0
        seats_all = pd.to_numeric(grp["seats"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
        seats_pos = seats_all[seats_all > 0.0]
        tot_seats_col = pd.to_numeric(grp["election_seats_total"], errors="coerce").dropna()
        tot_seats = float(tot_seats_col.iloc[0]) if len(tot_seats_col) > 0 and float(tot_seats_col.iloc[0]) > 0 else float(np.sum(seats_pos))
        if seats_pos.size >= 1 and float(np.sum(seats_pos)) > 0.0:
            p_s = seats_pos / float(np.sum(seats_pos))
            enp_seats = float(1.0 / max(float(np.sum(p_s * p_s)), 1e-12))
        else:
            enp_seats = math.nan

        cab_grp = grp[grp["cabinet_party"] == 1]
        cab_seats = float(pd.to_numeric(cab_grp["seats"], errors="coerce").fillna(0.0).sum())
        n_cab_parties = int(cab_grp["party_id"].nunique())
        minority_flag = bool(tot_seats > 0.0 and (cab_seats / tot_seats) < 0.50)
        coalition_flag = bool(n_cab_parties >= 2)

        # Partido del primer ministro para detectar cambios de incumbencia en sawtooth
        pm_rows = cab_grp[cab_grp["prime_minister"] == 1]
        if not pm_rows.empty:
            pm_party_id = int(pm_rows["party_id"].iloc[0])
        elif not cab_grp.empty:
            pm_party_id = int(cab_grp.sort_values("seats", ascending=False)["party_id"].iloc[0])
        else:
            pm_party_id = -1

        # Lista de tuplas (parlgov_party_id, cmp_id_or_None, seats_float) para cruce MARPOR/PartyFacts
        cab_party_specs: List[tuple[int, Optional[int], float]] = []
        parl_party_specs: List[tuple[int, Optional[int], float]] = []
        fam_num = 0.0
        fam_den = 0.0
        for r in grp.itertuples(index=False):
            sv = float(r.seats) if pd.notna(r.seats) and float(r.seats) > 0.0 else 0.0
            cmp_id = int(r.cmp) if pd.notna(r.cmp) else None
            pid = int(r.party_id)
            if sv > 0.0:
                parl_party_specs.append((pid, cmp_id, sv))
            if int(r.cabinet_party) == 1:
                w_cab = sv if sv > 0.0 else 1.0
                cab_party_specs.append((pid, cmp_id, w_cab))
                fshort = str(getattr(r, "family_name_short", "") or "").strip().lower()
                if fshort in _PARLGOV_PRE1975_FAMILY_FALLBACK_SIGN:
                    fam_num += w_cab * _PARLGOV_PRE1975_FAMILY_FALLBACK_SIGN[fshort]
                    fam_den += w_cab

        pre1975_fam_sign = (fam_num / fam_den) if (1945 <= int(yr_start) <= 1974 and fam_den > 0.0) else math.nan

        ep_rows.append(
            {
                "country_iso3": str(iso),
                "episode_id": f"PARLGOV_{iso}_{int(cab_id)}",
                "cabinet_id": int(cab_id),
                "election_id": int(grp["election_id"].iloc[0]),
                "source_kind": "PARLGOV",
                "start_date": start_str,
                "election_date": elec_str,
                "year_ref": int(yr_start),
                "start_year": int(yr_start),
                "start_t_years": float(t_start),
                "election_t_years": float(t_elec),
                "enp_parliament_seats": enp_seats,
                "minority_cabinet_flag": minority_flag,
                "coalition_cabinet_flag": coalition_flag,
                "divided_gov_flag": bool(minority_flag or (math.isfinite(enp_seats) and enp_seats >= 3.5)),
                "caretaker_flag": caretaker,
                "constitutional_pact_turnover": False,
                "pm_party_id": pm_party_id,
                "cabinet_party_specs": cab_party_specs,
                "parl_party_specs": parl_party_specs,
                "pre1975_family_fallback_sign": pre1975_fam_sign,
            }
        )

    df_ep = pd.DataFrame(ep_rows)
    if df_ep.empty:
        return df_ep

    df_ep = df_ep.sort_values(["country_iso3", "start_t_years", "cabinet_id"]).reset_index(drop=True)

    # Calcular end_t_years, end_year, episode_duration_yr y turnover_or_termination_event por país
    end_t_list: List[float] = []
    end_yr_list: List[int] = []
    dur_list: List[float] = []
    term_list: List[bool] = []

    for _, g in df_ep.groupby("country_iso3", sort=False):
        ts = g["start_t_years"].to_numpy(dtype=np.float64)
        n_g = len(ts)
        for i in range(n_g):
            if i + 1 < n_g:
                t_end = float(ts[i + 1])
                terminated = True
            else:
                t_end = max(float(censor_year), float(ts[i]) + 0.25)
                terminated = False
            dur = max(t_end - float(ts[i]), 1.0 / 365.25)
            end_t_list.append(t_end)
            end_yr_list.append(int(math.floor(t_end)))
            dur_list.append(dur)
            term_list.append(terminated)

    df_ep["end_t_years"] = end_t_list
    df_ep["end_year"] = end_yr_list
    df_ep["episode_duration_yr"] = dur_list
    df_ep["turnover_or_termination_event"] = term_list
    df_ep["era_post1996_flag"] = df_ep["start_year"] >= 1996
    return df_ep
