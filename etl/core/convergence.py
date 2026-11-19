"""Auditor de validez convergente inter-fuente y puente trans-reloj sin auto-bloqueo (Spec v1.0 §3.1)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np


def _pearson_r(x: np.ndarray, y: np.ndarray) -> Optional[float]:
    if len(x) < 2 or len(y) != len(x):
        return None
    xc = x - float(np.mean(x))
    yc = y - float(np.mean(y))
    denom = math.sqrt(float(np.dot(xc, xc) * np.dot(yc, yc)))
    if denom <= 1e-15:
        return 0.0
    return float(np.dot(xc, yc) / denom)


def match_by_exact_date(
    t_a: np.ndarray,
    val_a: np.ndarray,
    t_b: np.ndarray,
    val_b: np.ndarray,
    *,
    max_tol_days: float = 15.0,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Empareja dos series electorales/olas por fecha exacta (`|t_a - t_b| <= max_tol_days / 365.25`)
    sin reutilizar observaciones ni interpolar.
    Devuelve `(t_matched, x_matched, y_matched)`.
    """
    ta = np.asarray(t_a, dtype=np.float64)
    xa = np.asarray(val_a, dtype=np.float64)
    tb = np.asarray(t_b, dtype=np.float64)
    yb = np.asarray(val_b, dtype=np.float64)

    tol_yr = float(max_tol_days) / 365.25
    used_b: set[int] = set()
    t_out: List[float] = []
    x_out: List[float] = []
    y_out: List[float] = []

    for i in range(len(ta)):
        if not (math.isfinite(ta[i]) and math.isfinite(xa[i])):
            continue
        best_j = -1
        best_diff = tol_yr + 1.0
        for j in range(len(tb)):
            if j in used_b or not (math.isfinite(tb[j]) and math.isfinite(yb[j])):
                continue
            diff = abs(float(ta[i]) - float(tb[j]))
            if diff <= tol_yr and diff < best_diff:
                best_diff = diff
                best_j = j
        if best_j >= 0:
            used_b.add(best_j)
            t_out.append(float(ta[i]))
            x_out.append(float(xa[i]))
            y_out.append(float(yb[best_j]))

    return (
        np.asarray(t_out, dtype=np.float64),
        np.asarray(x_out, dtype=np.float64),
        np.asarray(y_out, dtype=np.float64),
    )


def match_electoral_to_annual_years(
    year_elec: np.ndarray,
    val_elec: np.ndarray,
    year_ann: np.ndarray,
    val_ann: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Puente trans-reloj sin interpolación (Spec v1.0 §3.1 Ajuste C):
      Evalúa la serie anual nativa exclusivamente en los años `year_ref` donde hubo elección.
      Si un año tuvo dos elecciones (ej. GBR 1974, ESP 2019), promedia solo las elecciones de ese año.
    """
    ye = np.asarray(year_elec, dtype=np.int32)
    ve = np.asarray(val_elec, dtype=np.float64)
    ya = np.asarray(year_ann, dtype=np.int32)
    va = np.asarray(val_ann, dtype=np.float64)

    elec_by_yr: Dict[int, List[float]] = {}
    for yr, v in zip(ye, ve):
        if math.isfinite(float(v)):
            elec_by_yr.setdefault(int(yr), []).append(float(v))

    ann_by_yr: Dict[int, float] = {}
    for yr, v in zip(ya, va):
        if math.isfinite(float(v)):
            ann_by_yr[int(yr)] = float(v)

    common_yrs = sorted(set(elec_by_yr) & set(ann_by_yr))
    yrs_out = np.asarray(common_yrs, dtype=np.int32)
    x_out = np.asarray([float(np.mean(elec_by_yr[y])) for y in common_yrs], dtype=np.float64)
    y_out = np.asarray([ann_by_yr[y] for y in common_yrs], dtype=np.float64)
    return yrs_out, x_out, y_out


def evaluate_series_convergence(
    *,
    country_iso3: str,
    target_source_id: str,
    target_clock: str,
    target_t_years: np.ndarray,
    target_year_ref: np.ndarray,
    target_values: np.ndarray,
    target_ideology_kind: str,
    electoral_peers: Sequence[Dict[str, Any]],
    annual_vdem_peer: Optional[Dict[str, Any]] = None,
    min_n: int = 8,
    min_r: float = 0.50,
) -> Dict[str, Any]:
    """
    Evalúa la validez convergente bajo la taxonomía tripartita de `DATA_QUALITY_SPEC v1.0` (§3.1):
      - `CONSTRUCT_FAILED`: `static_party` o solapamiento comparable `n >= 8` con `r < 0.50` -> bloqueado.
      - `CONVERGENT_VALIDATED`: `n >= 8` y `r >= 0.50` (sub-modo `ELECTORAL_PEER` o `ANNUAL_CROSS_CLOCK`).
      - `SINGLE_ELECTORAL_SOURCE`: sin par electoral con `n >= 8` (y sin fallo en el mismo eje);
        evita auto-bloquear a América Latina cuando falta `MARPOR` manual.
    """
    if target_ideology_kind == "static_party":
        best_r = None
        best_n = 0
        best_peer = None
        for peer in electoral_peers:
            if peer.get("source_id") == target_source_id or peer.get("ideology_kind") != "dynamic":
                continue
            _, xm, ym = match_by_exact_date(target_t_years, target_values, peer["t_years"], peer["values"])
            if len(xm) > best_n:
                best_n = len(xm)
                best_r = _pearson_r(xm, ym)
                best_peer = peer["source_id"]
        return {
            "country_iso3": country_iso3,
            "source_id": target_source_id,
            "convergence_status": "CONSTRUCT_FAILED",
            "validation_mode": "STATIC_PARTY_PROHIBITED",
            "electoral_peer_status": "PROHIBITED_ANTI_BLAIR",
            "matched_peer_id": best_peer,
            "n_overlap": int(best_n),
            "pearson_r": round(best_r, 4) if best_r is not None else None,
            "primary_allowed": False,
        }

    # Caso 1: Serie objetivo es anual (ej. V-Dem anual v2clstown) -> cruzar contra pares electorales en year_ref
    if target_clock == "annual":
        best_peer_res: Optional[Tuple[int, float, str]] = None
        max_small_n = 0
        for peer in electoral_peers:
            if peer.get("ideology_kind") != "dynamic":
                continue
            yrs, xe, xa = match_electoral_to_annual_years(
                peer["year_ref"], peer["values"], target_year_ref, target_values
            )
            n_ov = len(yrs)
            if n_ov >= min_n:
                r_val = _pearson_r(xa, xe)
                if r_val is not None and (best_peer_res is None or r_val > best_peer_res[1]):
                    best_peer_res = (n_ov, r_val, str(peer["source_id"]))
            else:
                max_small_n = max(max_small_n, n_ov)

        if best_peer_res is not None:
            n_ov, r_val, pid = best_peer_res
            if r_val >= min_r:
                return {
                    "country_iso3": country_iso3,
                    "source_id": target_source_id,
                    "convergence_status": "CONVERGENT_VALIDATED",
                    "validation_mode": "ANNUAL_CROSS_CLOCK",
                    "electoral_peer_status": "CROSS_VALIDATED_WITH_ELECTORAL",
                    "matched_peer_id": pid,
                    "n_overlap": int(n_ov),
                    "pearson_r": round(r_val, 4),
                    "primary_allowed": True,
                }
            # Si V-Dem económico anual difiere de un índice general cultural-partidista sin otro par anual,
            # verificar si existe otro par electoral o si es discrepancia de sub-eje; según §3.1 n>=8 y r<0.50:
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "convergence_status": "CONSTRUCT_FAILED",
                "validation_mode": "ANNUAL_CROSS_CLOCK",
                "electoral_peer_status": "LOW_CROSS_CLOCK_CORRELATION",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": False,
            }

        return {
            "country_iso3": country_iso3,
            "source_id": target_source_id,
            "convergence_status": "SINGLE_ELECTORAL_SOURCE",
            "validation_mode": "INSUFFICIENT_OVERLAP",
            "electoral_peer_status": "NO_PEER_WITH_N8",
            "matched_peer_id": None,
            "n_overlap": int(max_small_n),
            "pearson_r": None,
            "primary_allowed": True,
        }

    # Caso 2: Serie objetivo es electoral o bienal -> Prioridad 1: par electoral dinámico por fecha exacta
    elec_candidates: List[Tuple[int, float, str]] = []
    max_elec_small_n = 0
    for peer in electoral_peers:
        if peer.get("source_id") == target_source_id or peer.get("ideology_kind") != "dynamic":
            continue
        _, xm, ym = match_by_exact_date(target_t_years, target_values, peer["t_years"], peer["values"])
        n_ov = len(xm)
        if n_ov >= min_n:
            r_val = _pearson_r(xm, ym)
            if r_val is not None:
                elec_candidates.append((n_ov, r_val, str(peer["source_id"])))
        else:
            max_elec_small_n = max(max_elec_small_n, n_ov)

    if elec_candidates:
        # Elegir el par electoral con mejor r entre los que superan n >= 8
        elec_candidates.sort(key=lambda item: (item[1], item[0]), reverse=True)
        n_ov, r_val, pid = elec_candidates[0]
        passed = r_val >= min_r
        return {
            "country_iso3": country_iso3,
            "source_id": target_source_id,
            "convergence_status": "CONVERGENT_VALIDATED" if passed else "CONSTRUCT_FAILED",
            "validation_mode": "ELECTORAL_PEER",
            "electoral_peer_status": "MULTI_ELECTORAL_SOURCE",
            "matched_peer_id": pid,
            "n_overlap": int(n_ov),
            "pearson_r": round(r_val, 4),
            "primary_allowed": bool(passed),
        }

    # Prioridad 2 (Ajuste C): Sin segundo par electoral con n >= 8 -> Puente trans-reloj contra V-Dem anual
    if annual_vdem_peer is not None:
        yrs, xe, xa = match_electoral_to_annual_years(
            target_year_ref,
            target_values,
            annual_vdem_peer["year_ref"],
            annual_vdem_peer["values"],
        )
        n_cross = len(yrs)
        if n_cross >= min_n:
            r_cross = _pearson_r(xe, xa)
            if r_cross is not None and r_cross >= min_r:
                return {
                    "country_iso3": country_iso3,
                    "source_id": target_source_id,
                    "convergence_status": "CONVERGENT_VALIDATED",
                    "validation_mode": "ANNUAL_CROSS_CLOCK",
                    "electoral_peer_status": "SINGLE_ELECTORAL_SOURCE",
                    "matched_peer_id": str(annual_vdem_peer["source_id"]),
                    "n_overlap": int(n_cross),
                    "pearson_r": round(r_cross, 4),
                    "primary_allowed": True,
                }
            # Si solo existe una fuente electoral (ej. V-Party general_lr en país clientelar/cultural)
            # y el único cruce disponible es trans-eje contra propiedad estatal v2clstown con r < 0.50,
            # ¿es CONSTRUCT_FAILED o SINGLE_ELECTORAL_SOURCE si comparten eje económico?
            same_axis = annual_vdem_peer.get("ideology_axis") == "economic_lr" and bool(
                annual_vdem_peer.get("strict_same_axis_failure", False)
            )
            if same_axis:
                return {
                    "country_iso3": country_iso3,
                    "source_id": target_source_id,
                    "convergence_status": "CONSTRUCT_FAILED",
                    "validation_mode": "ANNUAL_CROSS_CLOCK",
                    "electoral_peer_status": "SINGLE_ELECTORAL_SOURCE",
                    "matched_peer_id": str(annual_vdem_peer["source_id"]),
                    "n_overlap": int(n_cross),
                    "pearson_r": round(r_cross, 4) if r_cross is not None else None,
                    "primary_allowed": False,
                }
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "convergence_status": "SINGLE_ELECTORAL_SOURCE",
                "validation_mode": "SINGLE_ELECTORAL_CROSS_AXIS_UNVERIFIED",
                "electoral_peer_status": "SINGLE_ELECTORAL_SOURCE",
                "matched_peer_id": str(annual_vdem_peer["source_id"]),
                "n_overlap": int(n_cross),
                "pearson_r": round(r_cross, 4) if r_cross is not None else None,
                "primary_allowed": True,
            }

    return {
        "country_iso3": country_iso3,
        "source_id": target_source_id,
        "convergence_status": "SINGLE_ELECTORAL_SOURCE",
        "validation_mode": "NO_PEER_WITH_MIN_OVERLAP",
        "electoral_peer_status": "SINGLE_ELECTORAL_SOURCE",
        "matched_peer_id": None,
        "n_overlap": int(max_elec_small_n),
        "pearson_r": None,
        "primary_allowed": True,
    }
