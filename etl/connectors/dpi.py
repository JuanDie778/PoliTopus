"""Conector Database of Political Institutions (DPI2023.csv): orientación económica ejecutiva Tipo A."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.core.io import find_manual_files

EXECRLC_MAP: Dict[str, float] = {
    "left": -1.0,
    "center": 0.0,
    "right": 1.0,
    "3": -1.0,  # codificación numérica clásica DPI si apareciera: 1=Right, 2=Center, 3=Left
    "2": 0.0,
    "1": 1.0,
}


def _discover_dpi_file(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    matches = [p for p in find_manual_files(manual_dir, "*DPI*.*") if p.suffix.lower() in {".csv", ".dta", ".xlsx"}]
    return sorted(matches)[-1] if matches else None


def _parse_dpi_year(raw_yr: Any) -> Optional[int]:
    """Parsea `year` desde strings `'YYYY-01-01'` o enteros `YYYY`."""
    if raw_yr is None or (isinstance(raw_yr, float) and math.isnan(raw_yr)):
        return None
    if isinstance(raw_yr, (int, float)) and not isinstance(raw_yr, bool):
        yr = int(raw_yr)
        return yr if 1900 <= yr <= 2100 else None
    txt = str(raw_yr).strip()
    if len(txt) >= 4 and txt[:4].isdigit():
        yr = int(txt[:4])
        return yr if 1900 <= yr <= 2100 else None
    return None


def _map_execrlc(raw_val: Any) -> float:
    """Mapea `execrlc` a `{-1.0, 0.0, +1.0}`, convirtiendo `'0'`, `'-999'` e indefinidos en `NaN`."""
    if raw_val is None or (isinstance(raw_val, float) and math.isnan(raw_val)):
        return math.nan
    txt = str(raw_val).strip().lower()
    if txt in {"", "0", "0.0", "-999", "-999.0", "na", "nan", "none"}:
        return math.nan
    if txt in EXECRLC_MAP:
        return EXECRLC_MAP[txt]
    return math.nan


def extract_dpi_execrlc(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
) -> Tuple[pd.DataFrame, Dict[str, List[Tuple[float, int, float]]], Dict[str, Any]]:
    """
    Extrae `execrlc` desde `DPI2023.csv` (`1975–2023`, `Tipo A`, `step_hold_by_design=True`):
      1. `df_staging_collapsed`: puntos genuinos de cambio tras colapsar escalones `LOCF` consecutivos
         (preservando `M3` en `gate1_long.parquet` y cobertura en `DATA_CATALOG.md`).
      2. `annual_corroboration_peers`: serie anual observada `(t_years, year_ref, val)` por `ISO3`
         para usarse en `convergence.py` exclusivamente como par diagnóstico `corroborative_only=True`
         (puede elevar a `CONVERGENT_VALIDATED` si `n >= 8` y `r >= 0.50`, sin disparar `CONSTRUCT_FAILED`).
    """
    dpi_path = explicit_file if explicit_file is not None else _discover_dpi_file(project_root)
    if dpi_path is None or not dpi_path.exists():
        return pd.DataFrame(), {}, {"present": False}

    suf = dpi_path.suffix.lower()
    if suf == ".csv":
        df = pd.read_csv(dpi_path, low_memory=False)
    elif suf == ".dta":
        df = pd.read_stata(dpi_path, convert_categoricals=True)
    else:
        df = pd.read_excel(dpi_path)

    if "ifs" not in df.columns or "year" not in df.columns or "execrlc" not in df.columns:
        return pd.DataFrame(), {}, {"present": False, "error": "missing_columns"}

    target_set = set(countries)
    df["iso3"] = df["ifs"].astype(str).str.strip()
    sub = df[df["iso3"].isin(target_set)].copy()
    sub["year_int"] = [(_parse_dpi_year(v) or -1) for v in sub["year"]]
    sub["exec_lr"] = [_map_execrlc(v) for v in sub["execrlc"]]
    sub = sub[(sub["year_int"] >= 1900) & sub["exec_lr"].notna()].sort_values(["iso3", "year_int"]).reset_index(drop=True)

    staging_rows: List[Dict[str, Any]] = []
    peers_by_iso: Dict[str, List[Tuple[float, int, float]]] = {}
    raw_valid_rows = int(len(sub))

    for iso, grp in sub.groupby("iso3"):
        iso_str = str(iso)
        prev_val: Optional[float] = None
        prev_yr: Optional[int] = None

        for r in grp.itertuples(index=False):
            yr = int(r.year_int)
            val = float(r.exec_lr)
            t_yr = float(yr) + 0.5
            peers_by_iso.setdefault(iso_str, []).append((t_yr, yr, val))

            # Colapso M3 de escalones consecutivos idénticos (step_hold_by_design=True)
            is_step_repeat = (prev_val is not None) and (prev_yr is not None) and ((yr - prev_yr) == 1) and (abs(val - prev_val) <= 1e-12)
            if not is_step_repeat:
                staging_rows.append(
                    {
                        "country_iso3": iso_str,
                        "tensor_family": "DPI_EXEC_1D",
                        "source_id": "dpi_2020",
                        "clock": "annual",
                        "variable": "dpi_execrlc_lr",
                        "year_ref": yr,
                        "t_years": t_yr,
                        "value": val,
                        "se": math.nan,
                        "n_parties": 2,
                        "date_imputed": True,
                        "se_kind": "none",
                    }
                )
            prev_val = val
            prev_yr = yr

    df_out = pd.DataFrame(staging_rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["country_iso3", "t_years"]).reset_index(drop=True)

    # Filtrar pares de corroboración donde exista variabilidad real (std > 0)
    clean_peers: Dict[str, List[Tuple[float, int, float]]] = {}
    for iso_str, pts in peers_by_iso.items():
        vals = np.asarray([p[2] for p in pts], dtype=np.float64)
        if len(vals) >= 4 and float(np.std(vals)) > 1e-8:
            clean_peers[iso_str] = pts

    meta = {
        "present": True,
        "filename": dpi_path.name,
        "raw_valid_country_years": raw_valid_rows,
        "collapsed_step_events": int(len(df_out)),
        "countries_covered": int(df_out["country_iso3"].nunique()) if not df_out.empty else 0,
    }
    return df_out, clean_peers, meta


def load_dpi_execrlc_annual_lookup(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
) -> Dict[Tuple[str, int], float]:
    """Devuelve `{(ISO3, year): execrlc in {-1.0, 0.0, +1.0}}` desde `DPI2023.csv` (`1975–2023`)."""
    dpi_path = explicit_file if explicit_file is not None else _discover_dpi_file(project_root)
    if dpi_path is None or not dpi_path.exists():
        return {}
    df = pd.read_csv(dpi_path, low_memory=False) if dpi_path.suffix.lower() == ".csv" else pd.read_excel(dpi_path)
    if not {"ifs", "year", "execrlc"}.issubset(df.columns):
        return {}
    target_set = set(countries)
    df["iso3"] = df["ifs"].astype(str).str.strip()
    sub = df[df["iso3"].isin(target_set)].copy()
    out: Dict[Tuple[str, int], float] = {}
    for r in sub.itertuples(index=False):
        yr = _parse_dpi_year(r.year)
        val = _map_execrlc(r.execrlc)
        if yr is not None and math.isfinite(val):
            out[(str(r.iso3), int(yr))] = float(val)
    return out


def _clean_dpi_num(val: Any) -> float:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return math.nan
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return math.nan
    if not math.isfinite(fv) or fv <= -900.0:
        return math.nan
    return fv


def extract_dpi_executive_episodes_v2(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
    include_col_frente_nacional_guard_episodes: bool = True,
) -> pd.DataFrame:
    """
    Extrae episodios ejecutivos desde `DPI2023.csv` (`1975–2023`) usando `yrsoffc`, `finittrm`,
    `system`, `frac`, `maj`, `govfrac`, `gov2seat`, `allhouse` y `execrlc`.
    Cubre los `18` sistemas presidenciales de `LATAM_18` (+ `USA`), e incorpora los episodios
    constitucionales del Frente Nacional de Colombia (`1958–1974`) con
    `constitutional_pact_turnover = True` en `1962, 1966, 1970` y `cabinet_ideology_bloc_sign = NaN`
    (`ideology_kind = "none"`).
    """
    dpi_path = explicit_file if explicit_file is not None else _discover_dpi_file(project_root)
    if dpi_path is None or not dpi_path.exists():
        return pd.DataFrame()

    df = pd.read_csv(dpi_path, low_memory=False)
    if not {"ifs", "year", "yrsoffc"}.issubset(df.columns):
        return pd.DataFrame()

    target_set = set(countries)
    df["iso3"] = df["ifs"].astype(str).str.strip()
    sub = df[df["iso3"].isin(target_set)].copy()
    sub["year_int"] = [(_parse_dpi_year(v) or -1) for v in sub["year"]]
    sub = sub[sub["year_int"] >= 1900].sort_values(["iso3", "year_int"]).reset_index(drop=True)

    rows: List[Dict[str, Any]] = []

    # Guardas constitucionales explícitas del Frente Nacional COL (1958–1974)
    # Rotaciones constitucionales pactadas en 1962, 1966 y 1970 (ideology_kind='none')
    if include_col_frente_nacional_guard_episodes and "COL" in target_set:
        fn_spells = (
            ("COL_FN_1958_1962", 1958, 1962, 1958.5973, 1962.5973, False),  # Lleras Camargo (inicio pacto)
            ("COL_FN_1962_1966", 1962, 1966, 1962.5973, 1966.5973, True),   # Valencia (rotación pactada 1962)
            ("COL_FN_1966_1970", 1966, 1970, 1966.5973, 1970.5973, True),   # Lleras Restrepo (rotación pactada 1966)
            ("COL_FN_1970_1974", 1970, 1974, 1970.5973, 1974.5973, True),   # Pastrana Borrero (rotación pactada 1970)
        )
        for ep_id, sy, ey, st, et, is_pact_rot in fn_spells:
            rows.append(
                {
                    "country_iso3": "COL",
                    "episode_id": ep_id,
                    "source_kind": "DPI",
                    "year_ref": int(sy),
                    "start_year": int(sy),
                    "end_year": int(ey),
                    "start_t_years": float(st),
                    "end_t_years": float(et),
                    "episode_duration_yr": float(et - st),
                    "turnover_or_termination_event": True,
                    "era_post1996_flag": False,
                    "enp_parliament_seats": 2.0,
                    "minority_cabinet_flag": False,
                    "coalition_cabinet_flag": True,
                    "divided_gov_flag": False,
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": bool(is_pact_rot),
                    "dpi_execrlc_raw": math.nan,
                    "exec_party_label": "FRENTE_NACIONAL_PARITY",
                }
            )

    for iso, grp in sub.groupby("iso3", sort=True):
        grp_s = grp.sort_values("year_int").reset_index(drop=True)
        if grp_s.empty:
            continue

        # Segmentar en episodios ejecutivos cuando yrsoffc se reinicia (<= prev) o cambia execme
        ep_chunks: List[List[Any]] = []
        cur_chunk: List[Any] = []
        prev_yro: Optional[float] = None
        prev_exec: Optional[str] = None
        prev_yr: Optional[int] = None

        for r in grp_s.itertuples(index=False):
            yr = int(r.year_int)
            yro = _clean_dpi_num(getattr(r, "yrsoffc", math.nan))
            ex_name = str(getattr(r, "execme", "") or "").strip()
            new_ep = False
            if not cur_chunk:
                new_ep = True
            else:
                if prev_yr is not None and (yr - prev_yr) > 1:
                    new_ep = True
                elif math.isfinite(yro) and prev_yro is not None and math.isfinite(prev_yro) and yro <= prev_yro:
                    new_ep = True
                elif ex_name and prev_exec and ex_name != prev_exec and ex_name not in {"-999", "0", "NA"} and prev_exec not in {"-999", "0", "NA"}:
                    new_ep = True

            if new_ep and cur_chunk:
                ep_chunks.append(cur_chunk)
                cur_chunk = []
            cur_chunk.append(r)
            prev_yro = yro
            prev_exec = ex_name
            prev_yr = yr

        if cur_chunk:
            ep_chunks.append(cur_chunk)

        max_iso_yr = int(grp_s["year_int"].max())
        for idx_ep, chunk in enumerate(ep_chunks):
            sy = int(chunk[0].year_int)
            last_yr = int(chunk[-1].year_int)
            is_last_chunk = idx_ep == (len(ep_chunks) - 1) and last_yr >= max_iso_yr
            ey = last_yr + 1 if not is_last_chunk else last_yr
            dur = max(float(last_yr - sy + 1), 1.0)
            terminated = not is_last_chunk

            fracs = [_clean_dpi_num(getattr(r, "frac", math.nan)) for r in chunk]
            fracs_ok = [f for f in fracs if math.isfinite(f) and 0.0 <= f < 0.99]
            enp_seats = float(1.0 / (1.0 - float(np.median(fracs_ok)))) if fracs_ok else math.nan

            majs = [_clean_dpi_num(getattr(r, "maj", math.nan)) for r in chunk]
            majs_ok = [m for m in majs if math.isfinite(m)]
            allh = [_clean_dpi_num(getattr(r, "allhouse", math.nan)) for r in chunk]
            allh_ok = [a for a in allh if math.isfinite(a)]
            minority = bool(
                (majs_ok and float(np.median(majs_ok)) < 0.50)
                or (allh_ok and float(np.median(allh_ok)) < 0.50)
            )

            gfracs = [_clean_dpi_num(getattr(r, "govfrac", math.nan)) for r in chunk]
            g2s = [_clean_dpi_num(getattr(r, "gov2seat", math.nan)) for r in chunk]
            coalition = bool(
                any(math.isfinite(gf) and gf > 1e-6 for gf in gfracs)
                or any(math.isfinite(gs) and gs > 0.0 for gs in g2s)
            )

            rlcs = [_map_execrlc(getattr(r, "execrlc", None)) for r in chunk]
            rlcs_ok = [v for v in rlcs if math.isfinite(v)]
            exec_rlc = float(rlcs_ok[0]) if rlcs_ok else math.nan

            # Colombia Frente Nacional guard adicional si apareciera algún año <= 1974
            is_col_pact = bool(str(iso) == "COL" and sy in {1962, 1966, 1970})
            if str(iso) == "COL" and 1958 <= sy <= 1974:
                exec_rlc = math.nan

            ex_lbl = str(getattr(chunk[0], "execme", "") or "").strip() or f"DPI_EXEC_{idx_ep}"
            rows.append(
                {
                    "country_iso3": str(iso),
                    "episode_id": f"DPI_{iso}_{sy}_{idx_ep + 1}",
                    "source_kind": "DPI",
                    "year_ref": int(sy),
                    "start_year": int(sy),
                    "end_year": int(ey),
                    "start_t_years": float(sy),
                    "end_t_years": float(sy) + dur,
                    "episode_duration_yr": dur,
                    "turnover_or_termination_event": bool(terminated),
                    "era_post1996_flag": bool(sy >= 1996),
                    "enp_parliament_seats": enp_seats,
                    "minority_cabinet_flag": minority,
                    "coalition_cabinet_flag": coalition,
                    "divided_gov_flag": bool(minority),
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": is_col_pact,
                    "dpi_execrlc_raw": exec_rlc,
                    "exec_party_label": ex_lbl,
                }
            )

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    return out.sort_values(["country_iso3", "start_t_years", "episode_id"]).reset_index(drop=True)
