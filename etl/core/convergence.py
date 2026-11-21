"""Auditor de validez convergente inter-fuente con prioridad por eje ideológico y puente trans-reloj (Spec v1.1 §3.1)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

# Prioridad explícita de pares económicos para validar VDEM_IDEOL (eje económico Estado-mercado)
ECONOMIC_PEER_PRIORITY = {
    "ches_lrecon": 0,
    "marpor_econ": 1,
    "voteview_members": 2,
    "vparty_election": 3,
    "dpi_2020": 4,
}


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
      Evalúa la serie anual nativa exclusivamente en los años `year_ref` donde hubo elección/ola.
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
    target_ideology_axis: str = "general_lr",
    min_n: int = 8,
    min_r: float = 0.50,
) -> Dict[str, Any]:
    """
    Evalúa la validez convergente bajo la taxonomía tripartita de `DATA_QUALITY_SPEC v1.0` (§3.1):
      - Respeta alineación de eje ideológico (`economic_lr` vs `general_lr`): para `VDEM_IDEOL`
        (`economic_lr`) prioriza `CHES lrecon` y `MARPOR económico` antes que otros pares económicos,
        y **jamás** marca `CONSTRUCT_FAILED` por divergencia trans-eje económico vs cultural (`lrgen`/`rile`).
      - `CONSTRUCT_FAILED`: `static_party`, o solapamiento `n >= 8` en el **mismo eje y reloj** con `r < 0.50`
        (o inversión de signo severa `r <= -0.35` en el mismo eje económico trans-reloj).
      - `CONVERGENT_VALIDATED`: `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER` o `ANNUAL_CROSS_CLOCK`).
      - `SINGLE_ELECTORAL_SOURCE`: sin segundo par comparable con `n >= 8` en el mismo reloj/eje (o desfase
        entre stock institucional anual y campaña electoral sin inversión de signo), evitando auto-bloqueos.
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
            "ideology_axis": target_ideology_axis,
            "convergence_status": "CONSTRUCT_FAILED",
            "validation_mode": "STATIC_PARTY_PROHIBITED",
            "electoral_peer_status": "PROHIBITED_ANTI_BLAIR",
            "matched_peer_id": best_peer,
            "n_overlap": int(best_n),
            "pearson_r": round(best_r, 4) if best_r is not None else None,
            "primary_allowed": False,
        }

    # Caso especial: demanda ciudadana agregada (Stimson Policy Mood, eje public_mood_lr).
    # En un sistema acoplado termostático demanda-oferta, el humor ciudadano responde en contrafase a la élite
    # gobernante; solo debe validarse convergencia contra otra serie de opinión pública (public_mood_lr).
    if target_ideology_axis == "public_mood_lr":
        mood_peers = [
            p for p in electoral_peers
            if str(p.get("ideology_axis", "")) == "public_mood_lr"
            and str(p.get("source_id", "")) != target_source_id
            and p.get("ideology_kind") == "dynamic"
        ]
        if not mood_peers:
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "SINGLE_ELECTORAL_SOURCE",
                "validation_mode": "SINGLE_PUBLIC_MOOD_SURVEY_SERIES",
                "electoral_peer_status": "THERMOSTATIC_DEMAND_AXIS",
                "matched_peer_id": None,
                "n_overlap": 0,
                "pearson_r": None,
                "primary_allowed": True,
            }

    # Caso 1: Serie anual (VDEM_IDEOL, eje económico) -> priorizar estrictamente pares economic_lr (CHES lrecon / MARPOR econ)
    if target_clock == "annual":
        econ_matches: List[Tuple[int, int, float, str, bool]] = []
        cross_axis_matches: List[Tuple[int, float, str, bool]] = []
        max_small_n = 0

        for peer in electoral_peers:
            if peer.get("ideology_kind") != "dynamic":
                continue
            p_id = str(peer["source_id"])
            p_axis = str(peer.get("ideology_axis", "general_lr"))
            is_corrob = bool(peer.get("corroborative_only", False))
            yrs, xe, xa = match_electoral_to_annual_years(
                peer["year_ref"], peer["values"], target_year_ref, target_values
            )
            n_ov = len(yrs)
            if n_ov < min_n:
                max_small_n = max(max_small_n, n_ov)
                continue
            r_val = _pearson_r(xa, xe)
            if r_val is None:
                continue
            if p_axis == target_ideology_axis:
                prio = ECONOMIC_PEER_PRIORITY.get(p_id, 10)
                econ_matches.append((prio, n_ov, r_val, p_id, is_corrob))
            else:
                cross_axis_matches.append((n_ov, r_val, p_id, is_corrob))

        # 1a. Pares continuos del mismo eje que pasan (r >= 0.50) tienen máxima prioridad
        passing_cont_econ = [m for m in econ_matches if (not m[4]) and m[2] >= min_r]
        if passing_cont_econ:
            passing_cont_econ.sort(key=lambda item: (item[0], -item[2], -item[1]))
            _, n_ov, r_val, pid, _ = passing_cont_econ[0]
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "CONVERGENT_VALIDATED",
                "validation_mode": "ANNUAL_CROSS_CLOCK",
                "electoral_peer_status": "ECONOMIC_AXIS_VALIDATED",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": True,
            }

        # 1b. [v1.2 P0-2] Verificar inversión severa de signo (r <= -0.35, n >= 8) en cualquier par continuo
        #     del mismo eje ANTES de permitir que un par ordinal corroborative_only=True (DPI) valide.
        inverted_cont_econ = [m for m in econ_matches if (not m[4]) and m[2] <= -0.35]
        if inverted_cont_econ:
            inverted_cont_econ.sort(key=lambda item: (item[0], item[2]))
            _, n_ov, r_val, pid, _ = inverted_cont_econ[0]
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "CONSTRUCT_FAILED",
                "validation_mode": "ANNUAL_CROSS_CLOCK",
                "electoral_peer_status": "SAME_AXIS_SIGN_INVERSION",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": False,
            }

        # 1c. Sin inversión continua severa, un par corroborativo ordinal (DPI) con r >= 0.50 puede validar
        passing_corrob_econ = [m for m in econ_matches if m[4] and m[2] >= min_r]
        if passing_corrob_econ:
            passing_corrob_econ.sort(key=lambda item: (item[0], -item[2], -item[1]))
            _, n_ov, r_val, pid, _ = passing_corrob_econ[0]
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "CONVERGENT_VALIDATED",
                "validation_mode": "CORROBORATED_ORDINAL_DPI",
                "electoral_peer_status": "ECONOMIC_AXIS_VALIDATED",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": True,
            }

        # 1d. Si no hay par económico que pase pero un par general pasa con r >= 0.50 -> CONVERGENT_VALIDATED
        passing_gen = [m for m in cross_axis_matches if (not m[3]) and m[1] >= min_r]
        if passing_gen:
            passing_gen.sort(key=lambda item: (-item[1], -item[0]))
            n_ov, r_val, pid, _ = passing_gen[0]
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "CONVERGENT_VALIDATED",
                "validation_mode": "ANNUAL_CROSS_CLOCK",
                "electoral_peer_status": "GENERAL_AXIS_VALIDATED",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": True,
            }

        # 1e. Pares continuos del mismo eje subumbral (-0.35 < r < 0.50) -> SINGLE_ELECTORAL_SOURCE
        continuous_econ = [m for m in econ_matches if not m[4]]
        if continuous_econ:
            continuous_econ.sort(key=lambda item: (item[0], -item[2]))
            _, n_ov, r_val, pid, _ = continuous_econ[0]
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "SINGLE_ELECTORAL_SOURCE",
                "validation_mode": "SINGLE_ANNUAL_POLICY_STOCK",
                "electoral_peer_status": "CROSS_CLOCK_STOCK_VS_CAMPAIGN",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": True,
            }

        if econ_matches:
            econ_matches.sort(key=lambda item: (item[0], -item[2]))
            _, n_ov, r_val, pid, _ = econ_matches[0]
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "SINGLE_ELECTORAL_SOURCE",
                "validation_mode": "ORDINAL_CORROBORATION_SUBTHRESHOLD",
                "electoral_peer_status": "NO_CONTINUOUS_ELECTORAL_PEER_N8",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": True,
            }

        if cross_axis_matches:
            cross_axis_matches.sort(key=lambda item: -item[1])
            n_ov, r_val, pid, _ = cross_axis_matches[0]
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "SINGLE_ELECTORAL_SOURCE",
                "validation_mode": "CROSS_AXIS_NOT_COMPARABLE",
                "electoral_peer_status": "NO_ECONOMIC_PEER_WITH_N8",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": True,
            }

        return {
            "country_iso3": country_iso3,
            "source_id": target_source_id,
            "ideology_axis": target_ideology_axis,
            "convergence_status": "SINGLE_ELECTORAL_SOURCE",
            "validation_mode": "INSUFFICIENT_OVERLAP",
            "electoral_peer_status": "NO_PEER_WITH_N8",
            "matched_peer_id": None,
            "n_overlap": int(max_small_n),
            "pearson_r": None,
            "primary_allowed": True,
        }

    # Caso 2: Serie electoral o bienal -> Prioridad 1: par electoral dinámico por fecha exacta (mismo eje primero)
    same_axis_elec: List[Tuple[int, float, str]] = []
    cross_axis_elec: List[Tuple[int, float, str]] = []
    max_elec_small_n = 0

    for peer in electoral_peers:
        p_id = str(peer.get("source_id", ""))
        # Excluir sub-variantes de la misma fuente o pares puramente corroborativos ordinales (ej. DPI anual)
        if p_id == target_source_id or p_id.split("_")[0] == target_source_id.split("_")[0]:
            continue
        if bool(peer.get("corroborative_only", False)):
            continue
        if peer.get("ideology_kind") != "dynamic":
            continue
        _, xm, ym = match_by_exact_date(target_t_years, target_values, peer["t_years"], peer["values"])
        n_ov = len(xm)
        if n_ov >= min_n:
            r_val = _pearson_r(xm, ym)
            if r_val is not None:
                p_axis = str(peer.get("ideology_axis", target_ideology_axis))
                if p_axis == target_ideology_axis:
                    same_axis_elec.append((n_ov, r_val, p_id))
                else:
                    cross_axis_elec.append((n_ov, r_val, p_id))
        else:
            max_elec_small_n = max(max_elec_small_n, n_ov)

    if same_axis_elec:
        same_axis_elec.sort(key=lambda item: (item[1], item[0]), reverse=True)
        n_ov, r_val, pid = same_axis_elec[0]
        passed = r_val >= min_r
        return {
            "country_iso3": country_iso3,
            "source_id": target_source_id,
            "ideology_axis": target_ideology_axis,
            "convergence_status": "CONVERGENT_VALIDATED" if passed else "CONSTRUCT_FAILED",
            "validation_mode": "ELECTORAL_PEER",
            "electoral_peer_status": "MULTI_ELECTORAL_SAME_AXIS",
            "matched_peer_id": pid,
            "n_overlap": int(n_ov),
            "pearson_r": round(r_val, 4),
            "primary_allowed": bool(passed),
        }

    if cross_axis_elec:
        cross_axis_elec.sort(key=lambda item: (item[1], item[0]), reverse=True)
        n_ov, r_val, pid = cross_axis_elec[0]
        if r_val >= min_r:
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "CONVERGENT_VALIDATED",
                "validation_mode": "ELECTORAL_PEER",
                "electoral_peer_status": "MULTI_ELECTORAL_CROSS_AXIS_VALIDATED",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": True,
            }
        # Si es cruce trans-eje (ej. general_lr vs economic_lr) con r < 0.50, no marcar CONSTRUCT_FAILED aún;
        # seguir al puente anual o registrar divergencia trans-eje si r > -0.35
        if r_val <= -0.35:
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "CONSTRUCT_FAILED",
                "validation_mode": "ELECTORAL_PEER",
                "electoral_peer_status": "INVERTED_SIGN_FAILURE",
                "matched_peer_id": pid,
                "n_overlap": int(n_ov),
                "pearson_r": round(r_val, 4),
                "primary_allowed": False,
            }

    # [v1.2 P0-2] Pre-evaluar el puente continuo anual (VDEM_IDEOL) en el mismo eje ANTES de permitir
    # que un par ordinal corroborative_only=True (DPI) otorgue CONVERGENT_VALIDATED sobre una inversión severa.
    ann_bridge_n = 0
    ann_bridge_r: Optional[float] = None
    ann_same_axis = False
    if annual_vdem_peer is not None:
        yrs_br, xe_br, xa_br = match_electoral_to_annual_years(
            target_year_ref,
            target_values,
            annual_vdem_peer["year_ref"],
            annual_vdem_peer["values"],
        )
        ann_bridge_n = len(yrs_br)
        ann_same_axis = str(annual_vdem_peer.get("ideology_axis", "economic_lr")) == target_ideology_axis
        if ann_bridge_n >= min_n:
            ann_bridge_r = _pearson_r(xe_br, xa_br)
            if ann_same_axis and ann_bridge_r is not None and ann_bridge_r <= -0.35:
                return {
                    "country_iso3": country_iso3,
                    "source_id": target_source_id,
                    "ideology_axis": target_ideology_axis,
                    "convergence_status": "CONSTRUCT_FAILED",
                    "validation_mode": "ANNUAL_CROSS_CLOCK",
                    "electoral_peer_status": "SAME_AXIS_SIGN_INVERSION",
                    "matched_peer_id": str(annual_vdem_peer["source_id"]),
                    "n_overlap": int(ann_bridge_n),
                    "pearson_r": round(ann_bridge_r, 4),
                    "primary_allowed": False,
                }
            if ann_same_axis and ann_bridge_r is not None and ann_bridge_r >= min_r:
                return {
                    "country_iso3": country_iso3,
                    "source_id": target_source_id,
                    "ideology_axis": target_ideology_axis,
                    "convergence_status": "CONVERGENT_VALIDATED",
                    "validation_mode": "ANNUAL_CROSS_CLOCK",
                    "electoral_peer_status": "SINGLE_ELECTORAL_SOURCE",
                    "matched_peer_id": str(annual_vdem_peer["source_id"]),
                    "n_overlap": int(ann_bridge_n),
                    "pearson_r": round(ann_bridge_r, 4),
                    "primary_allowed": True,
                }

    # Respaldo unidireccional con pares ordinales corroborativos (ej. DPI execrlc en {-1, 0, +1}):
    # puede elevar a CONVERGENT_VALIDATED si n >= 8 y r >= 0.50 (solo tras descartar inversión continua),
    # pero JAMÁS dispara CONSTRUCT_FAILED.
    for peer in electoral_peers:
        if not bool(peer.get("corroborative_only", False)):
            continue
        if str(peer.get("ideology_axis", "")) != target_ideology_axis:
            continue
        yrs_c, xe_c, xa_c = match_electoral_to_annual_years(
            target_year_ref, target_values, peer["year_ref"], peer["values"]
        )
        if len(yrs_c) >= min_n:
            r_cor = _pearson_r(xe_c, xa_c)
            if r_cor is not None and r_cor >= min_r:
                return {
                    "country_iso3": country_iso3,
                    "source_id": target_source_id,
                    "ideology_axis": target_ideology_axis,
                    "convergence_status": "CONVERGENT_VALIDATED",
                    "validation_mode": "CORROBORATED_ORDINAL_DPI",
                    "electoral_peer_status": "SINGLE_ELECTORAL_CORROBORATED_BY_DPI",
                    "matched_peer_id": str(peer["source_id"]),
                    "n_overlap": int(len(yrs_c)),
                    "pearson_r": round(r_cor, 4),
                    "primary_allowed": True,
                }

    # Prioridad 2 restante (Ajuste C): Puente trans-reloj contra V-Dem anual (trans-eje o subumbral sin inversión)
    if annual_vdem_peer is not None and ann_bridge_n >= min_n:
        if ann_bridge_r is not None and ann_bridge_r >= min_r:
            return {
                "country_iso3": country_iso3,
                "source_id": target_source_id,
                "ideology_axis": target_ideology_axis,
                "convergence_status": "CONVERGENT_VALIDATED",
                "validation_mode": "ANNUAL_CROSS_CLOCK",
                "electoral_peer_status": "SINGLE_ELECTORAL_SOURCE",
                "matched_peer_id": str(annual_vdem_peer["source_id"]),
                "n_overlap": int(ann_bridge_n),
                "pearson_r": round(ann_bridge_r, 4),
                "primary_allowed": True,
            }
        return {
            "country_iso3": country_iso3,
            "source_id": target_source_id,
            "ideology_axis": target_ideology_axis,
            "convergence_status": "SINGLE_ELECTORAL_SOURCE",
            "validation_mode": "SINGLE_ELECTORAL_CROSS_CLOCK_SUBTHRESHOLD",
            "electoral_peer_status": "SINGLE_ELECTORAL_SOURCE",
            "matched_peer_id": str(annual_vdem_peer["source_id"]),
            "n_overlap": int(ann_bridge_n),
            "pearson_r": round(ann_bridge_r, 4) if ann_bridge_r is not None else None,
            "primary_allowed": True,
        }

    return {
        "country_iso3": country_iso3,
        "source_id": target_source_id,
        "ideology_axis": target_ideology_axis,
        "convergence_status": "SINGLE_ELECTORAL_SOURCE",
        "validation_mode": "NO_PEER_WITH_MIN_OVERLAP",
        "electoral_peer_status": "SINGLE_ELECTORAL_SOURCE",
        "matched_peer_id": None,
        "n_overlap": int(max_elec_small_n),
        "pearson_r": None,
        "primary_allowed": True,
    }
