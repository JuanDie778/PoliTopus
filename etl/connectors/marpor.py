"""Conector dual MARPOR / MPDS v1.0: soporta CSV/XLSX/DTA manual en data/raw/manual/ + API autenticada (.env)."""

from __future__ import annotations

import base64
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.core.io import (
    USER_AGENT,
    compute_sha256,
    find_manual_files,
    has_credential,
    load_secret_credential,
)
from etl.core.timeaxis import parse_date_to_timeaxis

MARPOR_LIST_VERSIONS_URL = "https://manifesto-project.wzb.eu/api/v1/list_core_versions"
MARPOR_GET_CORE_URL = "https://manifesto-project.wzb.eu/api/v1/get_core"
MARPOR_MANUAL_GLOB = "*MPDS*.*"

# Mapeo oficial de códigos numéricos `country` de MARPOR hacia ISO3 (cubre 42 de los 48 países)
MARPOR_COUNTRY_TO_ISO3: Dict[int, str] = {
    11: "SWE", 12: "NOR", 13: "DNK", 14: "FIN", 15: "ISL",
    21: "BEL", 22: "NLD", 23: "LUX",
    31: "FRA", 32: "ITA", 33: "ESP", 34: "GRC", 35: "PRT",
    41: "DEU", 42: "AUT", 43: "CHE",
    51: "GBR", 53: "IRL",
    61: "USA", 62: "CAN", 63: "AUS", 64: "NZL",
    82: "CZE", 83: "EST", 86: "HUN", 87: "LVA", 88: "LTU", 92: "POL", 96: "SVK", 97: "SVN",
    150: "ARG", 151: "BOL", 152: "COL", 153: "CRI", 154: "ECU", 155: "CHL",
    160: "PAN", 162: "URY", 168: "DOM", 171: "MEX", 179: "PER", 180: "BRA",
}

RILE_RIGHT_COLS = (
    "per104", "per201", "per203", "per305", "per401", "per402", "per407",
    "per414", "per505", "per601", "per603", "per605", "per606",
)
RILE_LEFT_COLS = (
    "per103", "per105", "per106", "per107", "per202", "per403", "per404",
    "per406", "per412", "per413", "per504", "per506", "per701",
)
GALTAN_TAN_COLS = ("per601", "per603", "per605", "per608")
GALTAN_GAL_COLS = ("per501", "per503", "per602", "per604", "per607", "per705", "per706")
CABINET_MATCH_SEAT_THRESHOLD = 0.70


def _discover_local_mpds_file(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    raw_marpor = project_root / "data" / "raw" / "marpor"
    for folder in (manual_dir, raw_marpor):
        matches = find_manual_files(folder, MARPOR_MANUAL_GLOB)
        valid = [p for p in matches if p.suffix.lower() in {".csv", ".xlsx", ".dta"}]
        if valid:
            # Preferir la versión alfabéticamente más reciente (ej. MPDS2026a > MPDS2025a > MPDS2024a)
            return sorted(valid)[-1]
    return None


def fetch_marpor(project_root: Path, *, timeout_sec: int = 20) -> List[Dict[str, Any]]:
    """
    Estrategia dual sin bloqueo de red:
      1. Si ya existe `MPDataset_MPDS*.csv/.xlsx/.dta` en `data/raw/manual/` o `data/raw/marpor/`,
         lo sella con SHA-256 inmediatamente (`ingested_manual` o `downloaded`).
      2. Si no existe archivo local y `MARPOR_API_KEY` está configurada en `.env`, intenta descargar
         la última versión `MPDS` vía API oficial (sin imprimir jamás el valor de la clave).
      3. Si falta la clave o el servidor WZB da timeout, registra estado limpio (`deferred_api_key` o
         `network_unreachable`) sin bloquear el resto del ETL.
    """
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    existing = _discover_local_mpds_file(project_root)
    if existing is not None:
        is_manual = "manual" in existing.parts
        return [
            {
                "source_id": "marpor_mpds",
                "group_id": "marpor",
                "title": "Manifesto Project Dataset / MARPOR (WZB Berlin, Europa + América Latina)",
                "access_mode": "manual_or_api_key",
                "status": "ingested_manual" if is_manual else "downloaded",
                "http_status": None if is_manual else 200,
                "url": MARPOR_LIST_VERSIONS_URL,
                "local_relpath": existing.relative_to(project_root).as_posix(),
                "bytes": existing.stat().st_size,
                "sha256": compute_sha256(existing),
                "checked_at_utc": now_iso,
                "cache_reused": True,
                "note": f"Dataset oficial MPDS detectado localmente ({existing.name}) y verificado con SHA-256.",
            }
        ]

    if not has_credential("MARPOR_API_KEY", project_root):
        return [
            {
                "source_id": "marpor_mpds",
                "group_id": "marpor",
                "title": "Manifesto Project Dataset / MARPOR (WZB Berlin, Europa + América Latina)",
                "access_mode": "manual_or_api_key",
                "status": "deferred_api_key",
                "http_status": None,
                "url": MARPOR_LIST_VERSIONS_URL,
                "local_relpath": None,
                "bytes": 0,
                "sha256": None,
                "checked_at_utc": now_iso,
                "cache_reused": False,
                "note": (
                    "Sin MARPOR_API_KEY en .env ni CSV manual MPDataset_MPDS*.csv en data/raw/manual/. "
                    "Puede depositarse manualmente antes de cerrar Fase 1C."
                ),
            }
        ]

    secret_key = load_secret_credential("MARPOR_API_KEY", project_root)
    assert secret_key is not None
    raw_dir = project_root / "data" / "raw" / "marpor"
    raw_dir.mkdir(parents=True, exist_ok=True)

    try:
        req_v = urllib.request.Request(MARPOR_LIST_VERSIONS_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req_v, timeout=timeout_sec) as resp_v:
            v_json = json.loads(resp_v.read().decode("utf-8"))
        datasets = v_json.get("datasets", v_json) if isinstance(v_json, dict) else v_json
        version_ids: List[str] = []
        if isinstance(datasets, list):
            for item in datasets:
                if isinstance(item, dict) and item.get("id"):
                    version_ids.append(str(item["id"]))
                elif isinstance(item, str):
                    version_ids.append(item)
        target_ver = sorted([v for v in version_ids if v.startswith("MPDS")])[-1] if version_ids else "MPDS2025a"

        qs = urllib.parse.urlencode({"key": target_ver, "kind": "xlsx"})
        req_core = urllib.request.Request(
            f"{MARPOR_GET_CORE_URL}?{qs}",
            headers={"User-Agent": USER_AGENT, "Authorization": f"Bearer {secret_key}", "API_KEY": secret_key},
        )
        with urllib.request.urlopen(req_core, timeout=max(timeout_sec, 60)) as resp_c:
            body = json.loads(resp_c.read().decode("utf-8"))
        b64_str = body.get("content") or (body.get("data", {}) if isinstance(body.get("data"), dict) else {}).get("content")
        if not b64_str:
            raise ValueError("Respuesta API MARPOR sin nodo base64 'content'.")
        dest = raw_dir / f"MPDataset_{target_ver}.xlsx"
        dest.write_bytes(base64.b64decode(b64_str))
        return [
            {
                "source_id": "marpor_mpds",
                "group_id": "marpor",
                "title": f"Manifesto Project Dataset ({target_ver})",
                "access_mode": "manual_or_api_key",
                "status": "downloaded",
                "http_status": 200,
                "url": MARPOR_LIST_VERSIONS_URL,
                "local_relpath": dest.relative_to(project_root).as_posix(),
                "bytes": dest.stat().st_size,
                "sha256": compute_sha256(dest),
                "checked_at_utc": now_iso,
                "cache_reused": False,
                "note": f"Descargado vía API autenticada ({target_ver}) y sellado con SHA-256.",
            }
        ]
    except urllib.error.HTTPError as exc:
        return [
            {
                "source_id": "marpor_mpds",
                "group_id": "marpor",
                "title": "Manifesto Project Dataset / MARPOR (WZB Berlin)",
                "access_mode": "manual_or_api_key",
                "status": "http_error",
                "http_status": int(exc.code),
                "url": MARPOR_LIST_VERSIONS_URL,
                "local_relpath": None,
                "bytes": 0,
                "sha256": None,
                "checked_at_utc": now_iso,
                "cache_reused": False,
                "note": f"API MARPOR devolvió HTTP {exc.code}; deposite MPDataset_MPDS*.csv en data/raw/manual/.",
            }
        ]
    except Exception as exc:  # noqa: BLE001
        return [
            {
                "source_id": "marpor_mpds",
                "group_id": "marpor",
                "title": "Manifesto Project Dataset / MARPOR (WZB Berlin)",
                "access_mode": "manual_or_api_key",
                "status": "network_unreachable",
                "http_status": None,
                "url": MARPOR_LIST_VERSIONS_URL,
                "local_relpath": None,
                "bytes": 0,
                "sha256": None,
                "checked_at_utc": now_iso,
                "cache_reused": False,
                "note": f"Servidor WZB inalcanzable desde esta red ({type(exc).__name__}); listo para CSV manual en data/raw/manual/.",
            }
        ]


def load_mpds_dataframe(mpds_path: Path) -> pd.DataFrame:
    suf = mpds_path.suffix.lower()
    if suf == ".csv":
        return pd.read_csv(mpds_path, low_memory=False)
    if suf == ".xlsx":
        return pd.read_excel(mpds_path)
    if suf == ".dta":
        return pd.read_stata(mpds_path, convert_categoricals=False)
    raise ValueError(f"Extensión MPDS no soportada: {mpds_path.name}")


def extract_marpor_long(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
) -> pd.DataFrame:
    """
    Extrae `MARPOR_ELECTION` (`Tipo A` puro) desde cualquier archivo oficial `MPDataset_MPDS*`:
      - `marpor_rile_center`: índice izquierda-derecha `rile` (`[-100, +100]`, `< 0` izq, `> 0` der)
        ponderado por `pervote` (con respaldo a `presvote` < 990 en sistemas presidenciales y `absseat/totseats`).
      - `marpor_rile_dispersion`: desviación estándar ponderada de `rile` en la elección.
      - Error estándar analítico multinomial de Benoit, Laver & Mikhaylov (AJPS 2009) propagado a `state_se`.
    """
    mpds_path = explicit_file if explicit_file is not None else _discover_local_mpds_file(project_root)
    if mpds_path is None or not mpds_path.exists():
        return pd.DataFrame()

    df = load_mpds_dataframe(mpds_path)
    df["iso3"] = df["country"].map(MARPOR_COUNTRY_TO_ISO3)
    sub = df[df["iso3"].isin(set(countries)) & df["rile"].notna()].copy()
    if sub.empty:
        return pd.DataFrame()

    has_r_cols = all(c in sub.columns for c in RILE_RIGHT_COLS) and all(c in sub.columns for c in RILE_LEFT_COLS)
    if has_r_cols and "total" in sub.columns:
        r_sum = sub[list(RILE_RIGHT_COLS)].fillna(0.0).sum(axis=1)
        l_sum = sub[list(RILE_LEFT_COLS)].fillna(0.0).sum(axis=1)
        tot_qs = pd.to_numeric(sub["total"], errors="coerce")
        num_var = np.maximum(100.0 * (r_sum + l_sum) - (sub["rile"] ** 2), 0.0)
        sub["rile_party_se"] = np.where(tot_qs > 0, np.sqrt(num_var / tot_qs), np.nan)
    else:
        sub["rile_party_se"] = np.nan

    rows: List[Dict[str, Any]] = []
    for (iso, edate_val), grp in sub.groupby(["iso3", "edate"]):
        weights: List[float] = []
        riles: List[float] = []
        ses: List[float] = []

        for r in grp.itertuples(index=False):
            rv = float(r.rile)
            pv = getattr(r, "pervote", math.nan)
            prv = getattr(r, "presvote", math.nan)
            ab_s = getattr(r, "absseat", math.nan)
            tot_s = getattr(r, "totseats", math.nan)

            w_val = 0.0
            if pd.notna(pv) and 0.0 < float(pv) <= 100.0:
                w_val = float(pv)
            elif pd.notna(prv) and 0.0 < float(prv) < 990.0:
                w_val = float(prv)
            elif pd.notna(ab_s) and pd.notna(tot_s) and float(tot_s) > 0.0 and float(ab_s) > 0.0:
                w_val = 100.0 * float(ab_s) / float(tot_s)

            if w_val <= 0.0:
                continue
            weights.append(w_val)
            riles.append(rv)
            sp = getattr(r, "rile_party_se", math.nan)
            ses.append(float(sp) if pd.notna(sp) else math.nan)

        n_p = len(riles)
        if n_p < 2:
            continue

        w_arr = np.asarray(weights, dtype=np.float64)
        w_norm = w_arr / float(np.sum(w_arr))
        x_arr = np.asarray(riles, dtype=np.float64)
        se_arr = np.asarray(ses, dtype=np.float64)

        center = float(np.sum(w_norm * x_arr))
        disp = math.sqrt(max(float(np.sum(w_norm * ((x_arr - center) ** 2))), 0.0))

        if np.all(np.isfinite(se_arr)):
            se_center = math.sqrt(float(np.sum((w_norm * w_norm) * (se_arr * se_arr))))
            if disp > 1e-8:
                d_dx = w_norm * (x_arr - center) / disp
                se_disp = math.sqrt(float(np.sum((d_dx * d_dx) * (se_arr * se_arr))))
            else:
                se_disp = float(np.mean(se_arr))
        else:
            se_center = math.nan
            se_disp = math.nan

        date_int = getattr(grp.iloc[0], "date", None)
        fb_yr = int(int(date_int) // 100) if pd.notna(date_int) and int(date_int) > 100000 else None
        t_yr, yr_ref, imp = parse_date_to_timeaxis(str(edate_val), fallback_year=fb_yr)

        for var_name, val_out, se_out in (
            ("marpor_rile_center", center, se_center),
            ("marpor_rile_dispersion", disp, se_disp),
        ):
            rows.append(
                {
                    "country_iso3": str(iso),
                    "tensor_family": "MARPOR_ELECTION",
                    "source_id": "marpor_mpds",
                    "clock": "electoral",
                    "variable": var_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": float(val_out),
                    "se": float(se_out),
                    "n_parties": int(n_p),
                    "date_imputed": bool(imp),
                    "se_kind": "benoit_laver_mikhaylov_se",
                }
            )

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out = (
        out.groupby(
            ["country_iso3", "tensor_family", "source_id", "clock", "variable", "year_ref", "t_years", "se_kind"],
            as_index=False,
        )
        .agg({"value": "mean", "se": "mean", "n_parties": "max", "date_imputed": "any"})
        .sort_values(["country_iso3", "t_years", "variable"])
        .reset_index(drop=True)
    )
    return out


def extract_marpor_economic_peers(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
) -> Dict[str, List[tuple[float, int, float]]]:
    """
    Extrae el sub-eje económico puro `markeco - planeco` (`< 0` planificación/izquierda, `> 0` mercado/derecha)
    por país-elección para validación convergente prioritaria frente a `VDEM_IDEOL`.
    """
    mpds_path = explicit_file if explicit_file is not None else _discover_local_mpds_file(project_root)
    if mpds_path is None or not mpds_path.exists():
        return {}
    df = load_mpds_dataframe(mpds_path)
    if "markeco" not in df.columns or "planeco" not in df.columns:
        return {}
    df["iso3"] = df["country"].map(MARPOR_COUNTRY_TO_ISO3)
    sub = df[df["iso3"].isin(set(countries)) & df["markeco"].notna() & df["planeco"].notna()].copy()
    if sub.empty:
        return {}

    peers_by_iso: Dict[str, List[tuple[float, int, float]]] = {}
    for (iso, edate_val), grp in sub.groupby(["iso3", "edate"]):
        weights: List[float] = []
        econ_vals: List[float] = []
        for r in grp.itertuples(index=False):
            pv = getattr(r, "pervote", math.nan)
            prv = getattr(r, "presvote", math.nan)
            ab_s = getattr(r, "absseat", math.nan)
            tot_s = getattr(r, "totseats", math.nan)
            w_val = 0.0
            if pd.notna(pv) and 0.0 < float(pv) <= 100.0:
                w_val = float(pv)
            elif pd.notna(prv) and 0.0 < float(prv) < 990.0:
                w_val = float(prv)
            elif pd.notna(ab_s) and pd.notna(tot_s) and float(tot_s) > 0.0 and float(ab_s) > 0.0:
                w_val = 100.0 * float(ab_s) / float(tot_s)
            if w_val <= 0.0:
                continue
            weights.append(w_val)
            econ_vals.append(float(r.markeco) - float(r.planeco))
        if len(econ_vals) < 2:
            continue
        w_arr = np.asarray(weights, dtype=np.float64)
        wn = w_arr / float(np.sum(w_arr))
        ev = float(np.sum(wn * np.asarray(econ_vals, dtype=np.float64)))
        date_int = getattr(grp.iloc[0], "date", None)
        fb_yr = int(int(date_int) // 100) if pd.notna(date_int) and int(date_int) > 100000 else None
        t_yr, yr_ref, _ = parse_date_to_timeaxis(str(edate_val), fallback_year=fb_yr)
        peers_by_iso.setdefault(str(iso), []).append((float(t_yr), int(yr_ref), ev))
    return peers_by_iso


def fetch_marpor_v2(project_root: Path, *, timeout_sec: int = 8) -> List[Dict[str, Any]]:
    """
    Wrapper `v2.0` sobre `fetch_marpor`:
      - Si existe `MPDataset_MPDS*.csv/.xlsx/.dta` en `data/raw/manual/` o `data/raw/marpor/`,
        se activa automáticamente al 100 % (`status = "ingested_manual"` / `"downloaded"`).
      - Si no existe CSV local (y `manifesto-project.wzb.eu` está caído por timeout o sin clave),
        registra limpiamente `status = "deferred_network_timeout"` sin bloquear el pipeline `v2.0a`.
    """
    existing = _discover_local_mpds_file(project_root)
    if existing is not None:
        return fetch_marpor(project_root, timeout_sec=timeout_sec)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    res = fetch_marpor(project_root, timeout_sec=timeout_sec)
    if res and res[0].get("status") in {"downloaded", "ingested_manual"}:
        return res
    return [
        {
            "source_id": "marpor_mpds",
            "group_id": "marpor",
            "title": "Manifesto Project Dataset / MARPOR (WZB Berlin, Europa + América Latina)",
            "access_mode": "manual_or_api_key",
            "status": "deferred_network_timeout",
            "http_status": None,
            "url": MARPOR_LIST_VERSIONS_URL,
            "local_relpath": None,
            "bytes": 0,
            "sha256": None,
            "checked_at_utc": now_iso,
            "cache_reused": False,
            "note": (
                "Contingencia v2.0a_open activa: manifesto-project.wzb.eu sin respuesta / sin MPDataset_MPDS* local. "
                "Depositar MPDataset_MPDS*.csv/.xlsx/.dta en data/raw/manual/ activa v2.0b_marpor al 100 % sin cambios de código."
            ),
        }
    ]


def _weighted_quantile_mpds(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    order = np.argsort(values)
    v = values[order]
    w = weights[order]
    cdf = np.cumsum(w) / max(float(np.sum(w)), 1e-12)
    return float(np.interp(float(q), cdf, v))


def _compute_mpds_party_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Calcula `rile_party_se`, `galtan` y `galtan_party_se` (Benoit-Laver-Mikhaylov multinomial)."""
    out = df.copy()
    tot_qs = pd.to_numeric(out["total"], errors="coerce") if "total" in out.columns else pd.Series(np.nan, index=out.index)

    has_r = all(c in out.columns for c in RILE_RIGHT_COLS) and all(c in out.columns for c in RILE_LEFT_COLS)
    if has_r:
        r_sum = out[list(RILE_RIGHT_COLS)].apply(pd.to_numeric, errors="coerce").fillna(0.0).sum(axis=1)
        l_sum = out[list(RILE_LEFT_COLS)].apply(pd.to_numeric, errors="coerce").fillna(0.0).sum(axis=1)
        if "rile" not in out.columns:
            out["rile"] = r_sum - l_sum
        num_var = np.maximum(100.0 * (r_sum + l_sum) - (pd.to_numeric(out["rile"], errors="coerce") ** 2), 0.0)
        out["rile_party_se"] = np.where(tot_qs > 0, np.sqrt(num_var / tot_qs), np.nan)
    else:
        out["rile_party_se"] = np.nan

    has_gt = all(c in out.columns for c in GALTAN_TAN_COLS) and all(c in out.columns for c in GALTAN_GAL_COLS)
    if has_gt:
        tan_sum = out[list(GALTAN_TAN_COLS)].apply(pd.to_numeric, errors="coerce").fillna(0.0).sum(axis=1)
        gal_sum = out[list(GALTAN_GAL_COLS)].apply(pd.to_numeric, errors="coerce").fillna(0.0).sum(axis=1)
        out["galtan"] = tan_sum - gal_sum
        gt_var = np.maximum(100.0 * (tan_sum + gal_sum) - (out["galtan"] ** 2), 0.0)
        out["galtan_party_se"] = np.where(tot_qs > 0, np.sqrt(gt_var / tot_qs), np.nan)
    elif "galtan" in out.columns:
        out["galtan"] = pd.to_numeric(out["galtan"], errors="coerce")
        out["galtan_party_se"] = np.nan
    else:
        out["galtan"] = np.nan
        out["galtan_party_se"] = np.nan

    return out


def _effective_mpds_weight(r: Any) -> float:
    pv = getattr(r, "pervote", math.nan)
    prv = getattr(r, "presvote", math.nan)
    ab_s = getattr(r, "absseat", math.nan)
    tot_s = getattr(r, "totseats", math.nan)
    if pd.notna(pv) and 0.0 < float(pv) <= 100.0:
        return float(pv)
    if pd.notna(prv) and 0.0 < float(prv) < 990.0:
        return float(prv)
    if pd.notna(ab_s) and pd.notna(tot_s) and float(tot_s) > 0.0 and float(ab_s) > 0.0:
        return 100.0 * float(ab_s) / float(tot_s)
    return 0.0


def extract_party_poles_marpor_v2(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
) -> pd.DataFrame:
    """
    Extrae `PARTY_POLES_MARPOR` (`D = 6`, `Tipo A` puro, `clock = electoral`):
      `marpor_rile_center`, `marpor_rile_dispersion`, `marpor_rile_p10`, `marpor_rile_p90`,
      `marpor_galtan_p10`, `marpor_galtan_p90`.
    """
    mpds_path = explicit_file if explicit_file is not None else _discover_local_mpds_file(project_root)
    if mpds_path is None or not mpds_path.exists():
        return pd.DataFrame()

    df = _compute_mpds_party_scores(load_mpds_dataframe(mpds_path))
    df["iso3"] = df["country"].map(MARPOR_COUNTRY_TO_ISO3)
    sub = df[df["iso3"].isin(set(countries)) & df["rile"].notna()].copy()
    if sub.empty:
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for (iso, edate_val), grp in sub.groupby(["iso3", "edate"]):
        w_list: List[float] = []
        r_list: List[float] = []
        r_se_list: List[float] = []
        gt_w_list: List[float] = []
        gt_list: List[float] = []
        gt_se_list: List[float] = []

        for r in grp.itertuples(index=False):
            wv = _effective_mpds_weight(r)
            if wv <= 0.0:
                continue
            w_list.append(wv)
            r_list.append(float(r.rile))
            r_se = getattr(r, "rile_party_se", math.nan)
            r_se_list.append(float(r_se) if pd.notna(r_se) else math.nan)

            gtv = getattr(r, "galtan", math.nan)
            if pd.notna(gtv):
                gt_w_list.append(wv)
                gt_list.append(float(gtv))
                gse = getattr(r, "galtan_party_se", math.nan)
                gt_se_list.append(float(gse) if pd.notna(gse) else math.nan)

        n_p = len(r_list)
        if n_p < 2 or len(gt_list) < 2:
            continue

        w_arr = np.asarray(w_list, dtype=np.float64)
        wn = w_arr / float(np.sum(w_arr))
        x_arr = np.asarray(r_list, dtype=np.float64)
        se_arr = np.asarray(r_se_list, dtype=np.float64)

        center = float(np.sum(wn * x_arr))
        disp = math.sqrt(max(float(np.sum(wn * ((x_arr - center) ** 2))), 0.0))
        r_p10 = _weighted_quantile_mpds(x_arr, wn, 0.10)
        r_p90 = _weighted_quantile_mpds(x_arr, wn, 0.90)

        gw_arr = np.asarray(gt_w_list, dtype=np.float64)
        gwn = gw_arr / float(np.sum(gw_arr))
        gx_arr = np.asarray(gt_list, dtype=np.float64)
        gse_arr = np.asarray(gt_se_list, dtype=np.float64)
        gt_p10 = _weighted_quantile_mpds(gx_arr, gwn, 0.10)
        gt_p90 = _weighted_quantile_mpds(gx_arr, gwn, 0.90)

        if np.all(np.isfinite(se_arr)):
            se_center = math.sqrt(float(np.sum((wn * wn) * (se_arr * se_arr))))
            se_disp = (
                math.sqrt(float(np.sum(((wn * (x_arr - center) / disp) ** 2) * (se_arr * se_arr))))
                if disp > 1e-8
                else float(np.mean(se_arr))
            )
            se_rpole = float(np.median(se_arr))
        else:
            se_center = se_disp = se_rpole = math.nan

        se_gtpole = float(np.median(gse_arr)) if np.all(np.isfinite(gse_arr)) else math.nan

        date_int = getattr(grp.iloc[0], "date", None)
        fb_yr = int(int(date_int) // 100) if pd.notna(date_int) and int(date_int) > 100000 else None
        t_yr, yr_ref, imp = parse_date_to_timeaxis(str(edate_val), fallback_year=fb_yr)

        for v_name, v_val, v_se in (
            ("marpor_rile_center", center, se_center),
            ("marpor_rile_dispersion", disp, se_disp),
            ("marpor_rile_p10", r_p10, se_rpole),
            ("marpor_rile_p90", r_p90, se_rpole),
            ("marpor_galtan_p10", gt_p10, se_gtpole),
            ("marpor_galtan_p90", gt_p90, se_gtpole),
        ):
            rows.append(
                {
                    "country_iso3": str(iso),
                    "tensor_family": "PARTY_POLES_MARPOR",
                    "source_id": "marpor_mpds",
                    "clock": "electoral",
                    "variable": v_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": float(v_val),
                    "se": float(v_se),
                    "n_parties": int(n_p),
                    "date_imputed": bool(imp),
                    "se_kind": "benoit_laver_mikhaylov_se",
                }
            )

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    return (
        out.groupby(
            ["country_iso3", "tensor_family", "source_id", "clock", "variable", "year_ref", "t_years", "se_kind"],
            as_index=False,
        )
        .agg({"value": "mean", "se": "mean", "n_parties": "max", "date_imputed": "any"})
        .sort_values(["country_iso3", "t_years", "variable"])
        .reset_index(drop=True)
    )


def build_marpor_party_election_lookup(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
) -> Dict[int, List[Tuple[float, int, float, float]]]:
    """
    Construye el índice causal `{cmp_party_id: [(t_elec, year_ref, rile, rile_se), ...]}` ordenado
    por `t_elec` ascendente para cruzar gabinetes `ParlGov` con manifiestos `t_elec <= t_cab`.
    """
    mpds_path = explicit_file if explicit_file is not None else _discover_local_mpds_file(project_root)
    if mpds_path is None or not mpds_path.exists():
        return {}
    df = _compute_mpds_party_scores(load_mpds_dataframe(mpds_path))
    if "party" not in df.columns or "rile" not in df.columns:
        return {}
    df["iso3"] = df["country"].map(MARPOR_COUNTRY_TO_ISO3)
    sub = df[df["iso3"].isin(set(countries)) & df["rile"].notna() & df["party"].notna()].copy()
    if sub.empty:
        return {}

    lookup: Dict[int, List[Tuple[float, int, float, float]]] = {}
    for r in sub.itertuples(index=False):
        pid = int(r.party)
        date_int = getattr(r, "date", None)
        fb_yr = int(int(date_int) // 100) if pd.notna(date_int) and int(date_int) > 100000 else None
        t_yr, yr_ref, _ = parse_date_to_timeaxis(str(r.edate), fallback_year=fb_yr)
        se_v = getattr(r, "rile_party_se", math.nan)
        lookup.setdefault(pid, []).append(
            (float(t_yr), int(yr_ref), float(r.rile), float(se_v) if pd.notna(se_v) else math.nan)
        )
    for pid in lookup:
        lookup[pid].sort(key=lambda item: item[0])
    return lookup


def lookup_causal_party_manifesto(
    cmp_id: int,
    t_cabinet: float,
    party_lookup: Dict[int, List[Tuple[float, int, float, float]]],
    *,
    max_staleness_yr: float = 6.0,
    forbid_future_only_strict: bool = False,
) -> Optional[Tuple[float, float, float]]:
    """
    Devuelve `(t_elec, rile, rile_se)` del manifiesto más reciente con `0 <= t_cabinet - t_elec <= max_staleness_yr`.
    Si `forbid_future_only_strict=True` y todos los manifiestos del partido son futuros (`t_elec > t_cabinet`),
    lanza `LookAheadViolationError` (vector Red Team V16/V20).
    """
    from etl.core.bloc_sign import LookAheadViolationError

    recs = party_lookup.get(int(cmp_id))
    if not recs:
        return None
    best: Optional[Tuple[float, float, float]] = None
    has_future = False
    for t_el, _, rile_v, se_v in recs:
        if t_el > float(t_cabinet) + 1e-6:
            has_future = True
            continue
        age = float(t_cabinet) - float(t_el)
        if 0.0 <= age <= float(max_staleness_yr) + 1e-6:
            best = (float(t_el), float(rile_v), float(se_v))
    if best is None and has_future and forbid_future_only_strict:
        raise LookAheadViolationError(
            f"Fuga look-ahead MARPOR×ParlGov: cmp_id={cmp_id} solo tiene manifiestos con t_elec > t_cab ({t_cabinet:.4f})."
        )
    return best


def resolve_parlgov_cabinet_marpor_rile(
    cabinet_party_specs: Sequence[Tuple[int, Optional[int], float]],
    t_cabinet: float,
    party_lookup: Dict[int, List[Tuple[float, int, float, float]]],
    *,
    partyfacts_parlgov_to_cmp: Optional[Dict[int, List[int]]] = None,
    seat_match_threshold: float = CABINET_MATCH_SEAT_THRESHOLD,
    max_staleness_yr: float = 6.0,
    strict_future_error: bool = False,
) -> Tuple[Optional[float], Optional[float], Optional[float], float]:
    """
    Resuelve `(cab_rile_weighted, cab_rile_se, latest_manifesto_t, matched_seat_fraction)` para un
    gabinete `ParlGov` usando enlace directo `cmp` y puente `ParlGov -> PartyFacts -> MARPOR`,
    exigiendo cobertura `>= seat_match_threshold` (`0.70`) y `0 <= t_cab - t_elec <= 6.0` yr.
    """
    pf_map = partyfacts_parlgov_to_cmp or {}
    tot_w = sum(max(float(w), 0.0) for _, _, w in cabinet_party_specs)
    if tot_w <= 0.0:
        return None, None, None, 0.0

    matched_w: List[float] = []
    matched_r: List[float] = []
    matched_se: List[float] = []
    matched_t: List[float] = []

    for pg_pid, direct_cmp, w_seat in cabinet_party_specs:
        if w_seat <= 0.0:
            continue
        cand_cmps: List[int] = []
        if direct_cmp is not None:
            cand_cmps.append(int(direct_cmp))
        for bridged in pf_map.get(int(pg_pid), []):
            if int(bridged) not in cand_cmps:
                cand_cmps.append(int(bridged))

        hit: Optional[Tuple[float, float, float]] = None
        for cid in cand_cmps:
            hit = lookup_causal_party_manifesto(
                cid,
                t_cabinet,
                party_lookup,
                max_staleness_yr=max_staleness_yr,
                forbid_future_only_strict=strict_future_error,
            )
            if hit is not None:
                break
        if hit is not None:
            t_el, r_v, se_v = hit
            matched_w.append(float(w_seat))
            matched_r.append(float(r_v))
            matched_se.append(float(se_v))
            matched_t.append(float(t_el))

    frac = float(sum(matched_w)) / tot_w
    if frac < float(seat_match_threshold) - 1e-9 or not matched_w:
        return None, None, None, frac

    w_arr = np.asarray(matched_w, dtype=np.float64)
    wn = w_arr / float(np.sum(w_arr))
    r_arr = np.asarray(matched_r, dtype=np.float64)
    se_arr = np.asarray(matched_se, dtype=np.float64)

    cab_rile = float(np.sum(wn * r_arr))
    cab_se = (
        math.sqrt(float(np.sum((wn * wn) * (se_arr * se_arr))))
        if np.all(np.isfinite(se_arr))
        else math.nan
    )
    return cab_rile, cab_se, float(max(matched_t)), frac


def build_parlgov_to_cmp_via_partyfacts(project_root: Path) -> Dict[int, List[int]]:
    """Construye mapa puente `parlgov_party_id -> [cmp_party_id, ...]` vía `PartyFacts`."""
    from etl.connectors.partyfacts import load_partyfacts_crosswalk

    pf = load_partyfacts_crosswalk(project_root)
    pf_to_cmps: Dict[int, List[int]] = {}
    for cmp_str, pf_id in pf.get("manifesto", {}).items():
        if cmp_str.isdigit():
            pf_to_cmps.setdefault(int(pf_id), []).append(int(cmp_str))

    pg_to_cmps: Dict[int, List[int]] = {}
    for pg_str, pf_id in pf.get("parlgov", {}).items():
        if pg_str.isdigit() and int(pf_id) in pf_to_cmps:
            pg_to_cmps[int(pg_str)] = sorted(set(pf_to_cmps[int(pf_id)]))
    return pg_to_cmps


def extract_marpor_cabinet_supply_v2(
    project_root: Path,
    countries: Sequence[str],
    *,
    explicit_file: Optional[Path] = None,
    parlgov_cabinets_df: Optional[pd.DataFrame] = None,
    partyfacts_parlgov_to_cmp: Optional[Dict[int, List[int]]] = None,
) -> pd.DataFrame:
    """
    Extrae `MARPOR_CABINET_SUPPLY` (`D = 5`, `Tipo A` puro, `clock = electoral`):
      `composite_supply_rile`, `cab_rile_weighted`, `parl_rile_weighted`,
      `cab_exp_stock_d3yr`, `cab_exp_stock_d8yr`.
    - En los `29` países parlamentarios/semipresidenciales cubiertos por `ParlGov`: cruza
      `ParlGov × PartyFacts × MARPOR` con umbral `>= 70 %` escaños y `0 <= t_cab - t_elec <= 6.0` yr.
    - En sistemas presidenciales cubiertos por `MARPOR` (ej. `12` de `LATAM_18` + `USA`):
      calcula `cab_rile_weighted` desde el candidato/partido ganador (`presvote` o mayor `pervote`)
      y `parl_rile_weighted` desde el voto legislativo (`pervote`), con
      `composite_supply_rile = 0.5 * (cab_rile_weighted + parl_rile_weighted)`.
    """
    from etl.connectors.parlgov import extract_parlgov_cabinet_episodes_v2
    from etl.core.bloc_sign import (
        MARPOR_TANH_SCALE,
        integrate_piecewise_zoh_stock,
        is_col_frente_nacional,
        is_gbr_pre_1945,
        is_usa_pre_1933,
    )

    mpds_path = explicit_file if explicit_file is not None else _discover_local_mpds_file(project_root)
    if mpds_path is None or not mpds_path.exists():
        return pd.DataFrame()

    party_lookup = build_marpor_party_election_lookup(project_root, countries, explicit_file=mpds_path)
    if not party_lookup:
        return pd.DataFrame()

    pg_df = (
        parlgov_cabinets_df
        if parlgov_cabinets_df is not None
        else extract_parlgov_cabinet_episodes_v2(project_root, countries)
    )
    pf_bridge = (
        partyfacts_parlgov_to_cmp
        if partyfacts_parlgov_to_cmp is not None
        else build_parlgov_to_cmp_via_partyfacts(project_root)
    )

    rows: List[Dict[str, Any]] = []
    parlgov_isos: set[str] = set()

    # 1. Países parlamentarios / semipresidenciales vía ParlGov × PartyFacts × MARPOR
    if pg_df is not None and not pg_df.empty:
        reg_pg = pg_df[~pg_df["caretaker_flag"].astype(bool)].copy()
        for iso, g_iso in reg_pg.groupby("country_iso3"):
            iso_s = str(iso)
            if iso_s not in set(countries):
                continue
            # Agrupar por elección parlamentaria tomando el primer gabinete regular post-elección
            elec_obs: List[Dict[str, Any]] = []
            for _, g_el in g_iso.sort_values("start_t_years").groupby("election_id", sort=False):
                first_cab = g_el.iloc[0]
                t_cab = float(first_cab["start_t_years"])
                yr_ref = int(first_cab["start_year"])
                if iso_s == "GBR" and is_gbr_pre_1945(t_cab, year_ref=yr_ref):
                    continue
                if iso_s == "COL" and is_col_frente_nacional(t_cab, year_ref=yr_ref):
                    continue
                cab_r, cab_se, _, frac_cab = resolve_parlgov_cabinet_marpor_rile(
                    first_cab["cabinet_party_specs"],
                    t_cab,
                    party_lookup,
                    partyfacts_parlgov_to_cmp=pf_bridge,
                    seat_match_threshold=CABINET_MATCH_SEAT_THRESHOLD,
                )
                parl_r, parl_se, _, frac_parl = resolve_parlgov_cabinet_marpor_rile(
                    first_cab["parl_party_specs"],
                    t_cab,
                    party_lookup,
                    partyfacts_parlgov_to_cmp=pf_bridge,
                    seat_match_threshold=0.50,
                )
                if cab_r is None or parl_r is None:
                    continue
                comp_r = 0.5 * (float(cab_r) + float(parl_r))
                comp_se = (
                    0.5 * math.sqrt(float(cab_se) ** 2 + float(parl_se) ** 2)
                    if (cab_se is not None and parl_se is not None and math.isfinite(cab_se) and math.isfinite(parl_se))
                    else math.nan
                )
                elec_obs.append(
                    {
                        "t_years": float(first_cab["election_t_years"]),
                        "cab_start_t": t_cab,
                        "cab_end_t": float(g_el["end_t_years"].max()),
                        "year_ref": int(math.floor(float(first_cab["election_t_years"]))),
                        "comp_r": comp_r,
                        "cab_r": float(cab_r),
                        "parl_r": float(parl_r),
                        "comp_se": comp_se,
                        "cab_se": float(cab_se) if cab_se is not None else math.nan,
                        "parl_se": float(parl_se) if parl_se is not None else math.nan,
                        "n_parties": int(len(first_cab["parl_party_specs"])),
                        "frac_cab": frac_cab,
                        "frac_parl": frac_parl,
                    }
                )
            if len(elec_obs) < 2:
                continue
            parlgov_isos.add(iso_s)
            elec_obs.sort(key=lambda d: d["t_years"])
            t_vec = np.asarray([d["t_years"] for d in elec_obs], dtype=np.float64)
            spells: List[Tuple[float, float, float]] = []
            for i, rec in enumerate(elec_obs):
                ta = rec["t_years"]
                tb = elec_obs[i + 1]["t_years"] if (i + 1 < len(elec_obs)) else max(rec["cab_end_t"], ta + 4.0)
                spells.append((ta, tb, math.tanh(rec["cab_r"] / MARPOR_TANH_SCALE)))
            s_d3 = integrate_piecewise_zoh_stock(t_vec, spells, half_life_yr=3.0, seed_t=float(t_vec[0]))
            s_d8 = integrate_piecewise_zoh_stock(t_vec, spells, half_life_yr=8.0, seed_t=float(t_vec[0]))

            for i, rec in enumerate(elec_obs):
                for v_name, v_val, v_se in (
                    ("composite_supply_rile", rec["comp_r"], rec["comp_se"]),
                    ("cab_rile_weighted", rec["cab_r"], rec["cab_se"]),
                    ("parl_rile_weighted", rec["parl_r"], rec["parl_se"]),
                    ("cab_exp_stock_d3yr", float(s_d3[i]), math.nan),
                    ("cab_exp_stock_d8yr", float(s_d8[i]), math.nan),
                ):
                    rows.append(
                        {
                            "country_iso3": iso_s,
                            "tensor_family": "MARPOR_CABINET_SUPPLY",
                            "source_id": "marpor_mpds",
                            "clock": "electoral",
                            "variable": v_name,
                            "year_ref": int(rec["year_ref"]),
                            "t_years": float(rec["t_years"]),
                            "value": float(v_val),
                            "se": float(v_se),
                            "n_parties": int(rec["n_parties"]),
                            "date_imputed": False,
                            "se_kind": "benoit_laver_mikhaylov_se",
                        }
                    )

    # 2. Países presidenciales en MARPOR no cubiertos por ParlGov (LATAM_18 + USA)
    pres_isos = set(countries) - parlgov_isos
    if pres_isos:
        df_mp = _compute_mpds_party_scores(load_mpds_dataframe(mpds_path))
        df_mp["iso3"] = df_mp["country"].map(MARPOR_COUNTRY_TO_ISO3)
        sub_p = df_mp[df_mp["iso3"].isin(pres_isos) & df_mp["rile"].notna()].copy()
        for iso_s, g_iso in sub_p.groupby("iso3"):
            elec_obs_p: List[Dict[str, Any]] = []
            for edate_val, grp in g_iso.groupby("edate"):
                date_int = getattr(grp.iloc[0], "date", None)
                fb_yr = int(int(date_int) // 100) if pd.notna(date_int) and int(date_int) > 100000 else None
                t_yr, yr_ref, imp = parse_date_to_timeaxis(str(edate_val), fallback_year=fb_yr)
                if iso_s == "COL" and is_col_frente_nacional(t_yr, year_ref=yr_ref):
                    continue
                if iso_s == "USA" and is_usa_pre_1933(t_yr, year_ref=yr_ref):
                    continue

                w_leg: List[float] = []
                r_leg: List[float] = []
                se_leg: List[float] = []
                best_pres_w = -1.0
                best_pres_r = math.nan
                best_pres_se = math.nan

                for r in grp.itertuples(index=False):
                    wv = _effective_mpds_weight(r)
                    if wv <= 0.0:
                        continue
                    rv = float(r.rile)
                    sv = float(r.rile_party_se) if pd.notna(getattr(r, "rile_party_se", math.nan)) else math.nan
                    w_leg.append(wv)
                    r_leg.append(rv)
                    se_leg.append(sv)
                    prv = getattr(r, "presvote", math.nan)
                    pw = float(prv) if (pd.notna(prv) and 0.0 < float(prv) < 990.0) else wv
                    if pw > best_pres_w:
                        best_pres_w = pw
                        best_pres_r = rv
                        best_pres_se = sv

                if len(r_leg) < 2 or not math.isfinite(best_pres_r):
                    continue
                wa = np.asarray(w_leg, dtype=np.float64)
                wn = wa / float(np.sum(wa))
                ra = np.asarray(r_leg, dtype=np.float64)
                sa = np.asarray(se_leg, dtype=np.float64)
                parl_r = float(np.sum(wn * ra))
                parl_se = math.sqrt(float(np.sum((wn * wn) * (sa * sa)))) if np.all(np.isfinite(sa)) else math.nan
                cab_r = float(best_pres_r)
                cab_se = float(best_pres_se)
                comp_r = 0.5 * (cab_r + parl_r)
                comp_se = (
                    0.5 * math.sqrt(cab_se * cab_se + parl_se * parl_se)
                    if (math.isfinite(cab_se) and math.isfinite(parl_se))
                    else math.nan
                )
                elec_obs_p.append(
                    {
                        "t_years": float(t_yr),
                        "year_ref": int(yr_ref),
                        "comp_r": comp_r,
                        "cab_r": cab_r,
                        "parl_r": parl_r,
                        "comp_se": comp_se,
                        "cab_se": cab_se,
                        "parl_se": parl_se,
                        "n_parties": int(len(r_leg)),
                        "date_imputed": bool(imp),
                    }
                )
            if len(elec_obs_p) < 2:
                continue
            elec_obs_p.sort(key=lambda d: d["t_years"])
            t_vec = np.asarray([d["t_years"] for d in elec_obs_p], dtype=np.float64)
            spells_p: List[Tuple[float, float, float]] = []
            for i, rec in enumerate(elec_obs_p):
                ta = rec["t_years"]
                tb = elec_obs_p[i + 1]["t_years"] if (i + 1 < len(elec_obs_p)) else (ta + 4.0)
                spells_p.append((ta, tb, math.tanh(rec["cab_r"] / MARPOR_TANH_SCALE)))
            s_d3 = integrate_piecewise_zoh_stock(t_vec, spells_p, half_life_yr=3.0, seed_t=float(t_vec[0]))
            s_d8 = integrate_piecewise_zoh_stock(t_vec, spells_p, half_life_yr=8.0, seed_t=float(t_vec[0]))

            for i, rec in enumerate(elec_obs_p):
                for v_name, v_val, v_se in (
                    ("composite_supply_rile", rec["comp_r"], rec["comp_se"]),
                    ("cab_rile_weighted", rec["cab_r"], rec["cab_se"]),
                    ("parl_rile_weighted", rec["parl_r"], rec["parl_se"]),
                    ("cab_exp_stock_d3yr", float(s_d3[i]), math.nan),
                    ("cab_exp_stock_d8yr", float(s_d8[i]), math.nan),
                ):
                    rows.append(
                        {
                            "country_iso3": str(iso_s),
                            "tensor_family": "MARPOR_CABINET_SUPPLY",
                            "source_id": "marpor_mpds",
                            "clock": "electoral",
                            "variable": v_name,
                            "year_ref": int(rec["year_ref"]),
                            "t_years": float(rec["t_years"]),
                            "value": float(v_val),
                            "se": float(v_se),
                            "n_parties": int(rec["n_parties"]),
                            "date_imputed": bool(rec["date_imputed"]),
                            "se_kind": "benoit_laver_mikhaylov_se",
                        }
                    )

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    return (
        out.groupby(
            ["country_iso3", "tensor_family", "source_id", "clock", "variable", "year_ref", "t_years", "se_kind"],
            as_index=False,
        )
        .agg({"value": "mean", "se": "mean", "n_parties": "max", "date_imputed": "any"})
        .sort_values(["country_iso3", "t_years", "variable"])
        .reset_index(drop=True)
    )
