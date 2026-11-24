"""Conector `ESP_CIS_SYMPATHY_QUARTERLY` (series históricas oficiales CIS, `Tipo A`, `q6_eligible = True`).

Diseño estrictamente ciego a valores `S2_OOS` (construido únicamente desde el esquema Nivel 1):
  - Si no existe archivo manual `data/raw/manual/esp_cis_*.*`, registra el estado limpio
    `OPTIONAL_DEFERRED_NO_MANUAL_FILE` sin interrumpir el pipeline `Gate 1 v2.0`.
  - Cuando existe `data/raw/manual/esp_cis_*.*` + `MARPOR / MPDS`:
    1. Cruza por trimestre exacto SIN interpolación `vote_intention` e `ideology_scale_1_10`
       (`A.3.06.01.087`), agregando oleadas intra-trimestre ponderadas por `(N)`.
    2. `ch0` (`net_bloc_sympathy_right_minus_left` en `[-100, +100]`, `ODD`, `Tipo A`):
       balance partidista operacional de `vote_intention` ponderado dinámicamente por
       `MARPOR rile(t_e <= t)` vía `tanh(rile / 25.0)` mediante la tabla explícita
       `CIS_ESP_PARTY_TO_MARPOR_CODE` (Regla Anti-Tony-Blair + `LookAheadViolationError`
       si `t_e > t`), con error estándar multinomial desde `(N)`.
    3. `ch1` (`bloc_polarization_intensity` en `[0, 100]`, `EVEN`, `Tipo A`):
       cuota porcentual en extremos ideológicos (`1 Izquierda` + `2` + `9` + `10 Derecha`
       sobre válidos `1..10`) de `A.3.06.01.087` con error estándar binomial exacto desde `(N)`.
    4. `ch2` (`exec_exp_stock_qtr_d3yr` en `[-1, +1]`, `ODD`, `Tipo A`):
       stock causal ZOH (`tau_1/2 = 3.0 a`) integrado desde `exec_timeline_esp` (`MARPOR`).
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.connectors.marpor import build_marpor_party_election_lookup
from etl.core.bloc_sign import (
    MARPOR_TANH_SCALE,
    LookAheadViolationError,
    integrate_piecewise_zoh_stock,
)
from etl.core.io import compute_sha256, find_manual_files
from etl.core.timeaxis import parse_date_to_timeaxis, quarter_midpoint_timeaxis

_CIS_MM_YYYY_RE = re.compile(r"^(\d{1,2})-(\d{4})$")

# Tabla explícita CIS España (`vote_intention`) -> código oficial de partido MARPOR (country=33).
# CERO signos ideológicos fijos: el peso de cada partido proviene dinámicamente de tanh(rile(t_e<=t)/25.0).
CIS_ESP_PARTY_TO_MARPOR_CODE: Dict[str, int] = {
    "PSOE": 33320,
    "P.S.O.E": 33320,
    "PP": 33610,
    "A.P": 33610,
    "VOX": 33710,
    "Ciudadanos": 33420,
    "U.C.D": 33430,
    "CDS": 33512,
    "UPyD": 33440,
    "IU": 33220,
    "IU (ICV en Cataluña)": 33220,
    "IU/ICV": 33220,
    "P.C.E. (P.S.U.C)": 33220,
    "IC-V": 33220,
    "IC-EV": 33220,
    "IU (Unidad Popular)": 33020,
    "Podemos": 33210,
    "Unidas Podemos": 33025,
    "Unidos Podemos/Unidas Podemos": 33025,
    "Sumar": 33021,
    "Más País": 33230,
    "CiU": 33611,
    "CIU": 33611,
    "C.D.C": 33911,
    "Convergència(CDC)/PDeCAT/JxCat": 33912,
    "JxCat": 33912,
    "Junts": 33912,
    "ERC": 33905,
    "EAJ-PNV": 33902,
    "PNV": 33902,
    "P.N.V": 33902,
    "EH Bildu": 33095,
    "Amaiur": 33092,
    "EA": 33903,
    "BNG": 33908,
    "CC": 33907,
    "CCa": 33907,
    "CCa-NC": 33907,
    "CHA": 33909,
    "CUP": 33915,
    "FAC": 33612,
    "Geroa Bai": 33091,
    "PA": 33906,
    "PAR": 33904,
    "PRC": 33913,
    "Teruel Existe": 33916,
    "UPN": 33910,
    "En Comú Podem": 33096,
    "En Marea": 33097,
    "Compromís-Equo": 33093,
    "Compromís-Podemos": 33098,
    "Compromís/Més Compromís": 33914,
}

# Alias de continuidad electoral para etiquetas CIS compuestas (evaluados causalmente con t_e <= t)
CIS_ESP_PARTY_MARPOR_ALIASES: Dict[str, Tuple[int, ...]] = {
    "Convergència(CDC)/PDeCAT/JxCat": (33912, 33911, 33611),
    "C.D.C": (33911, 33611),
    "JxCat": (33912, 33911),
    "Junts": (33912, 33911),
    "Unidas Podemos": (33025, 33210, 33220),
    "Unidos Podemos/Unidas Podemos": (33025, 33210, 33220),
    "IU (Unidad Popular)": (33020, 33220),
    "Compromís/Més Compromís": (33914, 33098, 33093),
    "Compromís-Podemos": (33098, 33093),
}

CIS_IDEOLOGY_VALID_LABELS = frozenset(
    {"1 Izquierda", "2", "3", "4", "5", "6", "7", "8", "9", "10 Derecha"}
)
CIS_IDEOLOGY_EXTREME_LABELS = frozenset({"1 Izquierda", "2", "9", "10 Derecha"})


def discover_esp_cis_manual_file(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    matches = [
        p
        for p in find_manual_files(manual_dir, "esp_cis_*.*")
        if p.suffix.lower() in {".csv", ".xlsx", ".xls", ".dta"}
    ]
    return sorted(matches)[-1] if matches else None


def probe_esp_cis(project_root: Path) -> List[Dict[str, Any]]:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cis_path = discover_esp_cis_manual_file(project_root)
    if cis_path is None or not cis_path.exists():
        return [
            {
                "source_id": "esp_cis_barometer_series",
                "group_id": "esp_cis",
                "title": "CIS Official Barometer Historical Series (Spain, Optional Manual)",
                "access_mode": "manual",
                "status": "OPTIONAL_DEFERRED_NO_MANUAL_FILE",
                "http_status": None,
                "url": "https://www.cis.es/",
                "local_relpath": None,
                "bytes": 0,
                "sha256": None,
                "checked_at_utc": now_iso,
                "cache_reused": False,
                "note": "ESP_CIS_SYMPATHY_QUARTERLY omitida limpiamente (sin archivo manual esp_cis_*.* en data/raw/manual/).",
            }
        ]
    return [
        {
            "source_id": "esp_cis_barometer_series",
            "group_id": "esp_cis",
            "title": "CIS Official Barometer Historical Series (Spain, Manual)",
            "access_mode": "manual",
            "status": "ingested_manual",
            "http_status": None,
            "url": "https://www.cis.es/",
            "local_relpath": cis_path.relative_to(project_root).as_posix(),
            "bytes": cis_path.stat().st_size,
            "sha256": compute_sha256(cis_path),
            "checked_at_utc": now_iso,
            "cache_reused": True,
            "note": f"Archivo manual CIS detectado ({cis_path.name}).",
        }
    ]


def _parse_cis_numeric(raw_val: Any) -> Optional[float]:
    """Parsea formatos numéricos oficiales del CIS (`#,#`, `,#`, `(#)`, `#`, `-`)."""
    if raw_val is None or (isinstance(raw_val, float) and math.isnan(raw_val)):
        return None
    s = str(raw_val).strip()
    if not s or s in {"-", "--", "N.A.", "NA", "nan", "None"}:
        return None
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1].strip()
    s = s.replace(",", ".")
    if s.startswith("."):
        s = "0" + s
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def _parse_cis_mm_yyyy(date_raw: Any) -> Optional[Tuple[int, int, int, float]]:
    """Devuelve `(year, month, quarter, t_wave)` para cadenas `MM-YYYY` del CIS."""
    if date_raw is None:
        return None
    m = _CIS_MM_YYYY_RE.match(str(date_raw).strip())
    if not m:
        return None
    mm = int(m.group(1))
    yy = int(m.group(2))
    if not (1 <= mm <= 12 and 1900 <= yy <= 2100):
        return None
    qtr = (mm - 1) // 3 + 1
    t_wave = float(yy) + (float(mm) - 0.5) / 12.0
    return (yy, mm, qtr, t_wave)


def _build_esp_party_lookup_from_df(marpor_df: pd.DataFrame) -> Dict[int, List[Tuple[float, int, float, float]]]:
    """Construye índice causal `{cmp_id: [(t_elec, year_ref, rile, rile_se), ...]}` para `ESP` desde DataFrame."""
    if marpor_df.empty or "party" not in marpor_df.columns or "rile" not in marpor_df.columns:
        return {}
    df = marpor_df.copy()
    if "country" in df.columns:
        c_num = pd.to_numeric(df["country"], errors="coerce")
        df = df[c_num == 33].copy()
    elif "iso3" in df.columns:
        df = df[df["iso3"].astype(str).str.upper() == "ESP"].copy()
    df = df[df["rile"].notna() & df["party"].notna()].copy()
    if df.empty:
        return {}

    lookup: Dict[int, List[Tuple[float, int, float, float]]] = {}
    for r in df.itertuples(index=False):
        pid = int(round(float(r.party)))
        edate_val = getattr(r, "edate", None)
        date_int = getattr(r, "date", None)
        fb_yr = int(int(date_int) // 100) if pd.notna(date_int) and int(date_int) > 100000 else None
        t_yr, yr_ref, _ = parse_date_to_timeaxis(str(edate_val), fallback_year=fb_yr)
        se_v = getattr(r, "rile_party_se", math.nan)
        lookup.setdefault(pid, []).append(
            (float(t_yr), int(yr_ref), float(r.rile), float(se_v) if pd.notna(se_v) else math.nan)
        )
    for pid in lookup:
        lookup[pid].sort(key=lambda item: item[0])
    return lookup


def lookup_esp_party_causal_rile(
    party_label: str,
    t_eval: float,
    party_lookup: Mapping[int, Sequence[Tuple[float, int, float, float]]],
    *,
    max_staleness_yr: float = 6.0,
    forbid_future_only_strict: bool = False,
) -> Optional[Tuple[int, float, float, float]]:
    """
    Resuelve de forma estrictamente causal `(cmp_code, t_elec, rile, tanh(rile/25.0))` para una
    etiqueta partidista CIS en `t_eval` (`0 <= t_eval - t_elec <= max_staleness_yr`).
    Lanza `LookAheadViolationError` si `forbid_future_only_strict=True` y solo existen manifiestos
    futuros (`t_elec > t_eval`).
    """
    lbl = str(party_label).strip()
    if lbl not in CIS_ESP_PARTY_TO_MARPOR_CODE:
        return None

    cands: Tuple[int, ...] = CIS_ESP_PARTY_MARPOR_ALIASES.get(lbl, (CIS_ESP_PARTY_TO_MARPOR_CODE[lbl],))
    best: Optional[Tuple[int, float, float, float]] = None
    has_future = False

    for cid in cands:
        recs = party_lookup.get(int(cid))
        if not recs:
            continue
        for t_el, _, rile_v, _ in recs:
            if float(t_el) > float(t_eval) + 1e-6:
                has_future = True
                continue
            age = float(t_eval) - float(t_el)
            if 0.0 <= age <= float(max_staleness_yr) + 1e-6:
                if best is None or float(t_el) > best[1]:
                    w_dyn = math.tanh(float(rile_v) / MARPOR_TANH_SCALE)
                    best = (int(cid), float(t_el), float(rile_v), float(w_dyn))

    if best is None and has_future and forbid_future_only_strict:
        raise LookAheadViolationError(
            f"Fuga look-ahead ESP CIS×MARPOR: '{lbl}' (codes={cands}) solo tiene manifiestos con t_elec > {t_eval:.4f}."
        )
    return best


def extract_esp_cis_sympathy_long(
    project_root: Path,
    exec_timeline_esp: Sequence[Mapping[str, Any]],
    marpor_df: Optional[pd.DataFrame] = None,
    *,
    explicit_cis_file: Optional[Path] = None,
    explicit_mpds_file: Optional[Path] = None,
    max_staleness_yr: float = 6.0,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Construye el tensor largo `ESP_CIS_SYMPATHY_QUARTERLY` (`D = 3`, `Tipo A`, `q6_eligible = True`,
    `clock = quarterly`, cero interpolación, cero impresión de valores numéricos de `ESP`):
      - `ch0`: `net_bloc_sympathy_right_minus_left` en `[-100, +100]` (`ODD`, `sampling_error`).
      - `ch1`: `bloc_polarization_intensity` en `[0, 100]` (`EVEN`, `sampling_error`).
      - `ch2`: `exec_exp_stock_qtr_d3yr` en `[-1, +1]` (`ODD`, `exact_count`, `se = NaN`).
    """
    cis_path = explicit_cis_file if explicit_cis_file is not None else discover_esp_cis_manual_file(project_root)
    if cis_path is None or not cis_path.exists():
        return pd.DataFrame(), {"present": False, "status": "OPTIONAL_DEFERRED_NO_MANUAL_FILE"}

    if marpor_df is not None:
        party_lookup = _build_esp_party_lookup_from_df(marpor_df)
    else:
        party_lookup = build_marpor_party_election_lookup(
            project_root, ["ESP"], explicit_file=explicit_mpds_file
        )

    if not party_lookup:
        return pd.DataFrame(), {
            "present": True,
            "filename": cis_path.name,
            "status": "awaiting_marpor_for_dynamic_party_weights",
        }

    # Construir trayectoria causal ZOH (tau_1/2 = 3.0 a) desde exec_timeline_esp
    zoh_spells: List[Tuple[float, float, float]] = []
    timeline_causal_classes: set[str] = set()
    timeline_sources: set[str] = set()
    for ep in exec_timeline_esp:
        sg = ep.get("cabinet_ideology_bloc_sign", math.nan)
        sg_f = float(sg) if (sg is not None and pd.notna(sg) and math.isfinite(float(sg))) else math.nan
        sa = float(ep["start_t_years"])
        sb = float(ep["end_t_years"])
        if sb > sa:
            zoh_spells.append((sa, sb, sg_f))
            if math.isfinite(sg_f):
                timeline_causal_classes.add(str(ep.get("bloc_sign_causal_class", "A")))
                timeline_sources.add(str(ep.get("bloc_sign_source", "marpor_rile")))

    valid_sign_eps = [sp for sp in zoh_spells if math.isfinite(sp[2])]
    if not valid_sign_eps:
        return pd.DataFrame(), {
            "present": True,
            "filename": cis_path.name,
            "status": "missing_exec_timeline_esp",
        }

    seed_t = float(min(sp[0] for sp in valid_sign_eps))
    max_ep_end_t = float(max(sp[1] for sp in valid_sign_eps))
    stock_causal_class = "B" if ("B" in timeline_causal_classes or not timeline_causal_classes) else "A"

    req_cols = ["series_group", "series_code", "study_code", "date_raw", "category_label", "value_raw"]
    raw_df = pd.read_csv(cis_path, usecols=req_cols, dtype=str, low_memory=False)
    raw_df["series_group"] = raw_df["series_group"].astype(str).str.strip()
    raw_df["category_label"] = raw_df["category_label"].astype(str).str.strip()

    # ------------------------------------------------------------------
    # 1. ch0: vote_intention -> balance partidista dinámico MARPOR (t_e <= t_wave)
    # ------------------------------------------------------------------
    vi_df = raw_df[raw_df["series_group"] == "vote_intention"].copy()
    vi_qtr_waves: Dict[Tuple[int, int], List[Tuple[float, float, float, int]]] = {}
    vi_waves_parsed = 0
    vi_mapped_party_labels_used: set[str] = set()

    for (_, _, date_raw), grp in vi_df.groupby(["series_code", "study_code", "date_raw"], sort=True):
        parsed = _parse_cis_mm_yyyy(date_raw)
        if parsed is None:
            continue
        yr, _, qtr, t_wave = parsed

        n_rows = grp[grp["category_label"] == "(N)"]["value_raw"].tolist()
        n_w = _parse_cis_numeric(n_rows[0]) if n_rows else None
        if n_w is None or n_w <= 0.0:
            continue

        shares: List[float] = []
        weights_s: List[float] = []
        matched_codes: set[int] = set()

        for row in grp.itertuples(index=False):
            lbl = str(row.category_label)
            if lbl not in CIS_ESP_PARTY_TO_MARPOR_CODE:
                continue
            pct = _parse_cis_numeric(row.value_raw)
            if pct is None or pct <= 0.0:
                continue
            hit = lookup_esp_party_causal_rile(
                lbl,
                t_wave,
                party_lookup,
                max_staleness_yr=max_staleness_yr,
                forbid_future_only_strict=False,
            )
            if hit is None:
                continue
            cid, _, _, w_dyn = hit
            shares.append(float(pct))
            weights_s.append(float(w_dyn))
            matched_codes.add(int(cid))
            vi_mapped_party_labels_used.add(lbl)

        sum_p = float(sum(shares))
        if len(matched_codes) < 2 or sum_p <= 0.0:
            continue

        r_arr = np.asarray(shares, dtype=np.float64) / sum_p
        s_arr = np.asarray(weights_s, dtype=np.float64)
        mu_w = float(np.sum(r_arr * s_arr))
        ch0_w = float(np.clip(100.0 * mu_w, -100.0, 100.0))
        var_s = max(float(np.sum(r_arr * (s_arr * s_arr)) - mu_w * mu_w), 0.0)
        n_eff = max(float(n_w) * min(sum_p / 100.0, 1.0), 1.0)
        se_ch0_w = 100.0 * math.sqrt(var_s / n_eff)

        vi_qtr_waves.setdefault((yr, qtr), []).append((float(n_w), ch0_w, se_ch0_w, len(matched_codes)))
        vi_waves_parsed += 1

    ch0_by_qtr: Dict[Tuple[int, int], Tuple[float, float, int]] = {}
    for q_key, w_list in vi_qtr_waves.items():
        nw_arr = np.asarray([x[0] for x in w_list], dtype=np.float64)
        alpha = nw_arr / float(np.sum(nw_arr))
        vals = np.asarray([x[1] for x in w_list], dtype=np.float64)
        ses = np.asarray([x[2] for x in w_list], dtype=np.float64)
        y_q = float(np.clip(np.sum(alpha * vals), -100.0, 100.0))
        se_q = math.sqrt(max(float(np.sum((alpha * alpha) * (ses * ses))), 0.0))
        n_p_q = max(int(x[3]) for x in w_list)
        ch0_by_qtr[q_key] = (y_q, se_q, n_p_q)

    # ------------------------------------------------------------------
    # 2. ch1: ideology_scale_1_10 (A.3.06.01.087) -> cuota en extremos {1, 2, 9, 10} / {1..10}
    # ------------------------------------------------------------------
    id_df = raw_df[raw_df["series_group"] == "ideology_scale_1_10"].copy()
    id_qtr_waves: Dict[Tuple[int, int], List[Tuple[float, float, float]]] = {}
    id_waves_parsed = 0

    for (_, _, date_raw), grp in id_df.groupby(["series_code", "study_code", "date_raw"], sort=True):
        parsed = _parse_cis_mm_yyyy(date_raw)
        if parsed is None:
            continue
        yr, _, qtr, _ = parsed

        val_map: Dict[str, float] = {}
        for row in grp.itertuples(index=False):
            v_num = _parse_cis_numeric(row.value_raw)
            if v_num is not None:
                val_map[str(row.category_label)] = float(v_num)

        n_tot = val_map.get("(N)")
        if n_tot is None or n_tot <= 0.0:
            continue

        valid_vals = [val_map.get(lbl, 0.0) for lbl in CIS_IDEOLOGY_VALID_LABELS]
        valid_sum = float(sum(valid_vals))
        if valid_sum <= 0.0:
            continue

        ext_sum = float(sum(val_map.get(lbl, 0.0) for lbl in CIS_IDEOLOGY_EXTREME_LABELS))
        p_ext = float(np.clip(ext_sum / valid_sum, 0.0, 1.0))
        ch1_w = 100.0 * p_ext

        n_valid = val_map.get("N")
        if n_valid is not None and n_valid > 0.0:
            n_denom = float(n_valid)
        elif valid_sum < 99.5:
            n_denom = max(float(n_tot) * (valid_sum / 100.0), 1.0)
        else:
            n_denom = float(n_tot)
        se_ch1_w = 100.0 * math.sqrt(max(p_ext * (1.0 - p_ext), 0.0) / n_denom)

        id_qtr_waves.setdefault((yr, qtr), []).append((float(n_tot), ch1_w, se_ch1_w))
        id_waves_parsed += 1

    ch1_by_qtr: Dict[Tuple[int, int], Tuple[float, float]] = {}
    for q_key, w_list in id_qtr_waves.items():
        nw_arr = np.asarray([x[0] for x in w_list], dtype=np.float64)
        alpha = nw_arr / float(np.sum(nw_arr))
        vals = np.asarray([x[1] for x in w_list], dtype=np.float64)
        ses = np.asarray([x[2] for x in w_list], dtype=np.float64)
        y_q = float(np.clip(np.sum(alpha * vals), 0.0, 100.0))
        se_q = math.sqrt(max(float(np.sum((alpha * alpha) * (ses * ses))), 0.0))
        ch1_by_qtr[q_key] = (y_q, se_q)

    # ------------------------------------------------------------------
    # 3. Intersección exacta por trimestre (CERO interpolación) + ch2 ZOH (tau_1/2 = 3.0 a)
    # ------------------------------------------------------------------
    common_qtrs_all = sorted(set(ch0_by_qtr.keys()) & set(ch1_by_qtr.keys()))
    if not common_qtrs_all:
        return pd.DataFrame(), {
            "present": True,
            "filename": cis_path.name,
            "status": "no_overlapping_quarters",
            "vote_intention_quarters": len(ch0_by_qtr),
            "ideology_scale_quarters": len(ch1_by_qtr),
        }

    # Mantener únicamente trimestres cubiertos por la línea ejecutiva observada (cero extrapolación post-ParlGov)
    emitted_qtrs: List[Tuple[int, int, float, int]] = []
    for yr, qtr in common_qtrs_all:
        t_q, yr_ref = quarter_midpoint_timeaxis(yr, qtr)
        if seed_t - 1e-6 <= t_q <= max_ep_end_t + 1e-6:
            emitted_qtrs.append((yr, qtr, float(t_q), int(yr_ref)))

    if not emitted_qtrs:
        return pd.DataFrame(), {
            "present": True,
            "filename": cis_path.name,
            "status": "no_quarters_within_exec_timeline",
            "cis_intersection_quarters_total": len(common_qtrs_all),
        }

    t_vec = np.asarray([item[2] for item in emitted_qtrs], dtype=np.float64)
    stock_d3 = integrate_piecewise_zoh_stock(t_vec, zoh_spells, half_life_yr=3.0, seed_t=seed_t)

    rows: List[Dict[str, Any]] = []
    for i, (yr, qtr, t_q, yr_ref) in enumerate(emitted_qtrs):
        st_v = float(stock_d3[i])
        if not math.isfinite(st_v):
            continue
        ch0_v, ch0_se, n_p = ch0_by_qtr[(yr, qtr)]
        ch1_v, ch1_se = ch1_by_qtr[(yr, qtr)]
        st_clipped = float(np.clip(st_v, -1.0, 1.0))

        for var_name, val_out, se_out in (
            ("net_bloc_sympathy_right_minus_left", ch0_v, ch0_se),
            ("bloc_polarization_intensity", ch1_v, ch1_se),
            ("exec_exp_stock_qtr_d3yr", st_clipped, math.nan),
        ):
            rows.append(
                {
                    "country_iso3": "ESP",
                    "tensor_family": "ESP_CIS_SYMPATHY_QUARTERLY",
                    "source_id": "esp_cis_barometer_series",
                    "clock": "quarterly",
                    "variable": var_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_q),
                    "value": float(val_out),
                    "se": float(se_out),
                    "n_parties": int(n_p),
                    "date_imputed": False,
                    "se_kind": "sampling_error",
                }
            )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["country_iso3", "t_years", "variable"]).reset_index(drop=True)

    n_emitted_q = int(len(df_out) // 3) if not df_out.empty else 0
    meta = {
        "present": True,
        "filename": cis_path.name,
        "status": "ingested_tipo_a_with_marpor" if n_emitted_q > 0 else "empty_after_alignment",
        "vote_intention_waves_parsed": int(vi_waves_parsed),
        "ideology_scale_waves_parsed": int(id_waves_parsed),
        "vote_intention_quarters": len(ch0_by_qtr),
        "ideology_scale_quarters": len(ch1_by_qtr),
        "cis_intersection_quarters_total": len(common_qtrs_all),
        "cis_intersection_qtr_range": [
            f"{common_qtrs_all[0][0]}Q{common_qtrs_all[0][1]}",
            f"{common_qtrs_all[-1][0]}Q{common_qtrs_all[-1][1]}",
        ],
        "emitted_quarters_within_exec_timeline": n_emitted_q,
        "emitted_qtr_range": (
            [f"{emitted_qtrs[0][0]}Q{emitted_qtrs[0][1]}", f"{emitted_qtrs[-1][0]}Q{emitted_qtrs[-1][1]}"]
            if n_emitted_q > 0
            else []
        ),
        "mapped_party_labels_matched_count": len(vi_mapped_party_labels_used),
        "stock_causal_class": stock_causal_class,
        "stock_sign_sources": sorted(timeline_sources),
        "zero_interpolation": True,
        "anti_tony_blair_dynamic_marpor": True,
    }
    return df_out, meta
