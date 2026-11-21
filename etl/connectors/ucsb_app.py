"""Conector UCSB American Presidency Project (Oleada v1.2a): F8 Gallup trimestral y F9 voto presidencial incumbente."""

from __future__ import annotations

import datetime as dt_mod
import html as html_mod
import math
import re
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.exec_calendar import integrate_wh_exp_stock_zoh, wh_status_at_date
from etl.core.io import compute_sha256, find_manual_files, write_json_lf
from etl.core.timeaxis import (
    parse_date_to_timeaxis,
    presidential_election_date,
    quarter_midpoint_timeaxis,
    survey_midpoint_timeaxis,
)

UCSB_MANDATES_URL = "https://www.presidency.ucsb.edu/statistics/data/presidential-election-mandates"
UCSB_ELECTION_YEAR_URL_TMPL = "https://www.presidency.ucsb.edu/statistics/elections/{year}"
UCSB_APPROVAL_URL_TMPL = "https://www.presidency.ucsb.edu/statistics/data/{slug}"

UCSB_GALLUP_SLUGS: Tuple[str, ...] = (
    "franklin-d-roosevelt-public-approval",
    "harry-s-truman-public-approval",
    "dwight-d-eisenhower-public-approval",
    "john-f-kennedy-public-approval",
    "lyndon-b-johnson-public-approval",
    "richard-m-nixon-public-approval",
    "gerald-r-ford-public-approval",
    "jimmy-carter-public-approval",
    "ronald-reagan-public-approval",
    "george-bush-public-approval",
    "william-j-clinton-public-approval",
    "george-w-bush-public-approval",
    "barack-obama-public-approval",
    "donald-j-trump-public-approval",
    "joseph-r-biden-public-approval",
)

PRES_ELECTION_YEARS: Tuple[int, ...] = tuple(range(1828, 2025, 4))

COALITION_PARTY_ALIASES: Dict[str, Tuple[str, ...]] = {
    "NAT_REP": ("national-republican", "national republican"),
    "DEM": ("democratic", "democrat"),
    "WHIG": ("whig",),
    "REP": ("republican", "national union"),
}


def _fetch_html_cached(url: str, dest: Path, *, timeout_sec: float = 30.0) -> bool:
    if dest.exists() and dest.stat().st_size > 256:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (PoliTopus Academic ETL; +https://www.presidency.ucsb.edu)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = resp.read()
        if len(data) > 256:
            dest.write_bytes(data)
            return True
    except Exception:
        return False
    return False


def _strip_html_cell(raw_cell: str) -> str:
    no_tags = re.sub(r"<[^>]+>", " ", raw_cell, flags=re.S)
    unesc = html_mod.unescape(no_tags)
    return re.sub(r"\s+", " ", unesc).strip()


def _extract_first_table_rows(html_text: str) -> List[List[str]]:
    tables = re.findall(r"<table\b.*?</table>", html_text, flags=re.S | re.I)
    if not tables:
        return []
    rows_out: List[List[str]] = []
    for tr in re.findall(r"<tr\b.*?</tr>", tables[0], flags=re.S | re.I):
        cells = [_strip_html_cell(c) for c in re.findall(r"<t[hd]\b.*?</t[hd]>", tr, flags=re.S | re.I)]
        if any(cells):
            rows_out.append(cells)
    return rows_out


def fetch_ucsb_app(project_root: Path) -> List[Dict[str, Any]]:
    """
    Descarga o reutiliza en caché local (`data/raw/ucsb_app/`) las tablas estáticas de UCSB APP
    para `F8` (`ucsb_app_gallup`, 15 administraciones) y `F9` (`ucsb_app_popvote`, `mandates` + 50 elecciones),
    sellando bundles JSON deterministas para `gate1_raw_manifest.json`.
    """
    raw_base = project_root / "data" / "raw" / "ucsb_app"
    app_dir = raw_base / "approval"
    el_dir = raw_base / "elections"
    app_dir.mkdir(parents=True, exist_ok=True)
    el_dir.mkdir(parents=True, exist_ok=True)

    # 1. Gallup approval pages
    gallup_files: List[Dict[str, Any]] = []
    gallup_ok = True
    for slug in UCSB_GALLUP_SLUGS:
        dest = app_dir / f"{slug}.html"
        url = UCSB_APPROVAL_URL_TMPL.format(slug=slug)
        ok = _fetch_html_cached(url, dest)
        if ok and dest.exists():
            gallup_files.append(
                {
                    "slug": slug,
                    "url": url,
                    "relpath": dest.relative_to(project_root).as_posix(),
                    "bytes": dest.stat().st_size,
                    "sha256": compute_sha256(dest),
                }
            )
        else:
            gallup_ok = False

    gallup_bundle_path = raw_base / "ucsb_app_gallup_bundle.json"
    if gallup_files:
        write_json_lf(
            gallup_bundle_path,
            {
                "source_id": "ucsb_app_gallup",
                "slug_count": len(gallup_files),
                "files": gallup_files,
            },
        )
        gallup_entry = {
            "source_id": "ucsb_app_gallup",
            "group_id": "ucsb_app",
            "title": "UCSB American Presidency Project — Gallup Presidential Job Approval Archive (15 slugs)",
            "url": "https://www.presidency.ucsb.edu/statistics/data/presidential-job-approval",
            "status": "cached_or_downloaded" if gallup_ok else "partial_cache",
            "local_relpath": gallup_bundle_path.relative_to(project_root).as_posix(),
            "bytes": sum(int(f["bytes"]) for f in gallup_files),
            "sha256": compute_sha256(gallup_bundle_path),
        }
    else:
        gallup_entry = {
            "source_id": "ucsb_app_gallup",
            "group_id": "ucsb_app",
            "title": "UCSB APP Gallup Approval Archive",
            "url": "https://www.presidency.ucsb.edu/statistics/data/presidential-job-approval",
            "status": "missing_manual_or_offline",
            "local_relpath": None,
            "bytes": 0,
            "sha256": None,
        }

    # 2. Presidential elections: mandates + 50 per-election pages (1828..2024)
    pop_files: List[Dict[str, Any]] = []
    mandates_dest = raw_base / "presidential-election-mandates.html"
    pop_ok = _fetch_html_cached(UCSB_MANDATES_URL, mandates_dest)
    if pop_ok and mandates_dest.exists():
        pop_files.append(
            {
                "page": "mandates",
                "url": UCSB_MANDATES_URL,
                "relpath": mandates_dest.relative_to(project_root).as_posix(),
                "bytes": mandates_dest.stat().st_size,
                "sha256": compute_sha256(mandates_dest),
            }
        )

    for yr in PRES_ELECTION_YEARS:
        e_dest = el_dir / f"election_{yr}.html"
        e_url = UCSB_ELECTION_YEAR_URL_TMPL.format(year=yr)
        ok_y = _fetch_html_cached(e_url, e_dest)
        if ok_y and e_dest.exists():
            pop_files.append(
                {
                    "page": f"election_{yr}",
                    "url": e_url,
                    "relpath": e_dest.relative_to(project_root).as_posix(),
                    "bytes": e_dest.stat().st_size,
                    "sha256": compute_sha256(e_dest),
                }
            )
        else:
            pop_ok = False

    pop_bundle_path = raw_base / "ucsb_app_popvote_bundle.json"
    if pop_files:
        write_json_lf(
            pop_bundle_path,
            {
                "source_id": "ucsb_app_popvote",
                "page_count": len(pop_files),
                "files": pop_files,
            },
        )
        pop_entry = {
            "source_id": "ucsb_app_popvote",
            "group_id": "ucsb_app",
            "title": "UCSB American Presidency Project — Presidential Popular & Electoral Vote (1828–2024)",
            "url": UCSB_MANDATES_URL,
            "status": "cached_or_downloaded" if pop_ok else "partial_cache",
            "local_relpath": pop_bundle_path.relative_to(project_root).as_posix(),
            "bytes": sum(int(f["bytes"]) for f in pop_files),
            "sha256": compute_sha256(pop_bundle_path),
        }
    else:
        pop_entry = {
            "source_id": "ucsb_app_popvote",
            "group_id": "ucsb_app",
            "title": "UCSB APP Presidential Vote Archive",
            "url": UCSB_MANDATES_URL,
            "status": "missing_manual_or_offline",
            "local_relpath": None,
            "bytes": 0,
            "sha256": None,
        }

    return [gallup_entry, pop_entry]


def _parse_float_num(txt: str) -> Optional[float]:
    cleaned = txt.replace("%", "").replace(",", "").strip()
    if not cleaned or cleaned.lower() in {"nd", "n/a", "na", "--", "-"}:
        return None
    try:
        val = float(cleaned)
        return val if math.isfinite(val) else None
    except ValueError:
        return None


def extract_ucsb_gallup_quarterly_long(
    project_root: Path,
    countries: Sequence[str],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrae `F8` (`USA_EXEC_APPROVAL_QUARTERLY`, `1941–2025`, `quarterly`, `Tipo A`):
      - Asigna cada encuesta Gallup al trimestre calendario de su punto medio `(start + end)/2`.
      - Calcula `gallup_net_approval = mean(Approve - Disapprove)` y
        `se_t = max(std_intra_quarter / sqrt(k), sqrt(1 / (4 * 1000 * k)) * 100)`.
      - Acopla `exec_exp_stock_qtr_d8yr` (ZOH causal desde `1933-03-04`) y
        `exec_signed_tenure_qtr_sawtooth` (`tenure >= 0` incumbente en `F8`, `ideology_kind='none'`).
    """
    if "USA" not in set(countries):
        return pd.DataFrame(), {"present": False}

    app_dir = project_root / "data" / "raw" / "ucsb_app" / "approval"
    manual_dir = project_root / "data" / "raw" / "manual"

    poll_records: List[Tuple[int, int, float]] = []
    seen_polls: set[Tuple[str, str, str, float, float]] = set()
    skipped_rows = 0

    html_files = [app_dir / f"{slug}.html" for slug in UCSB_GALLUP_SLUGS if (app_dir / f"{slug}.html").exists()]
    if html_files:
        for h_path in html_files:
            slug = h_path.stem
            table_rows = _extract_first_table_rows(h_path.read_text(encoding="utf-8", errors="replace"))
            for cells in table_rows:
                if len(cells) < 4:
                    continue
                if "start" in cells[0].lower() or "approv" in cells[2].lower():
                    continue
                app_v = _parse_float_num(cells[2])
                dis_v = _parse_float_num(cells[3])
                if app_v is None or dis_v is None:
                    skipped_rows += 1
                    continue
                try:
                    _, yr_m, q_m = survey_midpoint_timeaxis(cells[0], cells[1])
                except ValueError:
                    skipped_rows += 1
                    continue
                key = (slug, cells[0].strip(), cells[1].strip(), app_v, dis_v)
                if key in seen_polls:
                    continue
                seen_polls.add(key)
                poll_records.append((int(yr_m), int(q_m), float(app_v - dis_v)))
    else:
        manual_csvs = find_manual_files(manual_dir, "*ucsb*approval*.csv")
        if not manual_csvs:
            return pd.DataFrame(), {"present": False}
        df_m = pd.read_csv(sorted(manual_csvs)[-1])
        for r in df_m.itertuples(index=False):
            _, yr_m, q_m = survey_midpoint_timeaxis(getattr(r, "start_date"), getattr(r, "end_date"))
            poll_records.append((int(yr_m), int(q_m), float(getattr(r, "approve")) - float(getattr(r, "disapprove"))))

    if not poll_records:
        return pd.DataFrame(), {"present": False}

    by_yq: Dict[Tuple[int, int], List[float]] = {}
    for yr_m, q_m, net_v in poll_records:
        if yr_m >= 1933:
            by_yq.setdefault((yr_m, q_m), []).append(net_v)

    sorted_yqs = sorted(by_yq.keys())
    q_t_arr = np.asarray([quarter_midpoint_timeaxis(y, q)[0] for (y, q) in sorted_yqs], dtype=np.float64)
    q_stock_arr = integrate_wh_exp_stock_zoh(q_t_arr, seed_date=dt_mod.date(1933, 3, 4), half_life_yr=8.0)

    rows: List[Dict[str, Any]] = []
    f8_le1995_net: List[Tuple[int, int, float, float]] = []

    for idx, (yr_i, q_i) in enumerate(sorted_yqs):
        vals = np.asarray(by_yq[(yr_i, q_i)], dtype=np.float64)
        k = len(vals)
        net_mean = float(np.mean(vals))
        std_intra = float(np.std(vals, ddof=1)) if k >= 2 else 0.0
        se_emp = std_intra / math.sqrt(float(k)) if k >= 2 else 0.0
        se_binom = math.sqrt(1.0 / (4.0 * 1000.0 * float(k))) * 100.0
        se_comb = max(se_emp, se_binom)

        d_mid = dt_mod.date(yr_i, q_i * 3 - 1, 15)
        ten_yr = float(wh_status_at_date(d_mid)["tenure_yr"])
        t_q = float(q_t_arr[idx])

        if yr_i <= 1995:
            f8_le1995_net.append((yr_i, q_i, t_q, net_mean))

        for v_name, v_val, v_se in (
            ("gallup_net_approval", net_mean, float(se_comb)),
            ("exec_exp_stock_qtr_d8yr", float(q_stock_arr[idx]), math.nan),
            ("exec_signed_tenure_qtr_sawtooth", ten_yr, math.nan),
        ):
            rows.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "USA_EXEC_APPROVAL_QUARTERLY",
                    "source_id": "ucsb_app_gallup",
                    "clock": "quarterly",
                    "variable": v_name,
                    "year_ref": int(yr_i),
                    "t_years": t_q,
                    "value": v_val,
                    "se": v_se,
                    "n_parties": 2,
                    "date_imputed": False,
                    "se_kind": "sampling_error",
                }
            )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["t_years", "variable"]).reset_index(drop=True)

    return df_out, {
        "present": True,
        "polls_parsed": len(poll_records),
        "skipped_incomplete_rows": skipped_rows,
        "quarters_total": len(sorted_yqs),
        "f8_le1995_net": f8_le1995_net,
    }


def _parse_mandates_winners(mandates_path: Path) -> Dict[int, float]:
    if not mandates_path.exists():
        return {}
    rows = _extract_first_table_rows(mandates_path.read_text(encoding="utf-8", errors="replace"))
    winners_pop_pct: Dict[int, float] = {}
    for cells in rows:
        if len(cells) < 5:
            continue
        yr_txt = cells[1].strip()
        if yr_txt.isdigit():
            yr = int(yr_txt)
            pop_pct = _parse_float_num(cells[2])
            if yr >= 1828 and pop_pct is not None:
                winners_pop_pct[yr] = pop_pct
    return winners_pop_pct


def extract_ucsb_pres_elections_long(
    project_root: Path,
    countries: Sequence[str],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrae `F9` (`USA_PRES_ELECTION_INCUMBENCY`, `1828–2024`, `electoral`, `Tipo A`, `ideology_kind='none'`):
      Lee las 50 páginas por elección `statistics/elections/{1828..2024}` (con verificación cruzada contra
      `presidential-election-mandates`) para obtener exactamente el voto popular y electoral del partido
      incumbente en la Casa Blanca frente al retador principal (incluyendo 1860 y 1912 donde el incumbente fue 3.º).
    """
    if "USA" not in set(countries):
        return pd.DataFrame(), {"present": False}

    raw_base = project_root / "data" / "raw" / "ucsb_app"
    el_dir = raw_base / "elections"
    mandates_winners = _parse_mandates_winners(raw_base / "presidential-election-mandates.html")

    rows: List[Dict[str, Any]] = []
    f9_le1995_records: List[Dict[str, Any]] = []
    excluded_elections: List[Dict[str, Any]] = []
    mandates_cross_checked = 0

    for yr in PRES_ELECTION_YEARS:
        e_path = el_dir / f"election_{yr}.html"
        if not e_path.exists():
            excluded_elections.append({"year": yr, "reason": "missing_election_html"})
            continue

        table_rows = _extract_first_table_rows(e_path.read_text(encoding="utf-8", errors="replace"))
        cand_rows: List[Dict[str, Any]] = []
        for raw_cells in table_rows:
            cells = [c.strip() for c in raw_cells if c.strip() and c.strip() not in {">", "*"}]
            if not cells:
                continue
            first_up = cells[0].upper()
            if first_up in {"PARTY", "PRESIDENTIAL"}:
                continue
            if first_up == "STATE" or any(c.upper().startswith("TOTAL VOTE") for c in cells[:3]):
                break
            if len(cells) < 5:
                continue
            pop_pct = _parse_float_num(cells[-1])
            pop_cnt = _parse_float_num(cells[-2])
            ev_pct = _parse_float_num(cells[-3])
            ev_cnt = _parse_float_num(cells[-4])
            if pop_pct is None or ev_cnt is None:
                continue
            cand_rows.append(
                {
                    "party": cells[0].strip(),
                    "party_norm": cells[0].strip().lower(),
                    "nominee": cells[1].strip() if len(cells) > 1 else "",
                    "ev_votes": float(ev_cnt),
                    "ev_pct": float(ev_pct) if ev_pct is not None else 0.0,
                    "pop_votes": float(pop_cnt) if pop_cnt is not None else float(pop_pct),
                    "pop_pct": float(pop_pct),
                }
            )

        if len(cand_rows) < 2:
            excluded_elections.append({"year": yr, "reason": "fewer_than_2_candidates_parsed"})
            continue

        d_elec = presidential_election_date(yr)
        t_yr, yr_ref, _ = parse_date_to_timeaxis(d_elec, fallback_year=yr)
        wh_st = wh_status_at_date(d_elec)
        coal_key = str(wh_st["coalition_key"])
        tenure_pre = float(wh_st["tenure_yr"])

        aliases = COALITION_PARTY_ALIASES.get(coal_key, ())
        inc_matches = [c for c in cand_rows if c["party_norm"] in aliases]
        if not inc_matches:
            excluded_elections.append({"year": yr, "coalition": coal_key, "reason": "incumbent_party_alias_not_found"})
            continue

        inc_cand = max(inc_matches, key=lambda c: c["pop_votes"])
        other_cands = [c for c in cand_rows if c is not inc_cand]
        main_challenger = max(other_cands, key=lambda c: c["pop_votes"])

        denom_2p = inc_cand["pop_votes"] + main_challenger["pop_votes"]
        if denom_2p <= 0.0:
            continue
        inc_pop_margin_2p = 100.0 * (inc_cand["pop_votes"] - main_challenger["pop_votes"]) / denom_2p

        tot_ev = sum(c["ev_votes"] for c in cand_rows)
        inc_ev_share = (100.0 * inc_cand["ev_votes"] / tot_ev) if tot_ev > 0.0 else float(inc_cand["ev_pct"])

        if yr in mandates_winners:
            winner_ev = max(cand_rows, key=lambda c: c["ev_votes"])
            # En todas las elecciones salvo 1876/1888/2000/2016 (ganador EV != max pop), winner_ev['pop_pct'] coincide con mandates
            if abs(winner_ev["pop_pct"] - mandates_winners[yr]) <= 0.6:
                mandates_cross_checked += 1

        if yr_ref <= 1995:
            f9_le1995_records.append(
                {
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "coalition_key": coal_key,
                    "inc_pop_margin_2p": float(inc_pop_margin_2p),
                    "inc_ev_share": float(inc_ev_share),
                    "tenure_pre_elec": tenure_pre,
                }
            )

        for v_name, v_val in (
            ("incumbent_party_pop_vote_margin_2p", float(inc_pop_margin_2p)),
            ("incumbent_party_ev_share", float(inc_ev_share)),
            ("incumbent_wh_tenure_yr_pre_elec", tenure_pre),
        ):
            rows.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "USA_PRES_ELECTION_INCUMBENCY",
                    "source_id": "ucsb_app_popvote",
                    "clock": "electoral",
                    "variable": v_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": v_val,
                    "se": math.nan,
                    "n_parties": int(len(cand_rows)),
                    "date_imputed": False,
                    "se_kind": "none",
                }
            )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["t_years", "variable"]).reset_index(drop=True)

    return df_out, {
        "present": not df_out.empty,
        "elections_emitted": len(df_out) // 3 if not df_out.empty else 0,
        "elections_le1995": len(f9_le1995_records),
        "excluded_elections": excluded_elections,
        "mandates_cross_checked_n": mandates_cross_checked,
        "f9_le1995_records": f9_le1995_records,
    }
