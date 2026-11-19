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
from typing import Any, Dict, List, Optional, Sequence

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
