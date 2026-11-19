"""Agregados macro-regionales anuales con control de sesgo de composición (Spec v1.0 §4.4)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.core.splits import CEE_8, LATAM_18, WEST_22

REGION_BLOCK_MEMBERS: Dict[str, Tuple[str, ...]] = {
    "WEST_DEM": WEST_22,
    "LATAM_DEM": LATAM_18,
}


def compute_annual_regional_aggregate(
    df_annual: pd.DataFrame,
    *,
    region_id: str,
    channel_vars: Sequence[str],
    rc_lookup: Mapping[Tuple[str, int], bool],
    pop_lookup: Optional[Mapping[Tuple[str, int], float]] = None,
    weighting: str = "EQW",  # "EQW" | "POPW"
    basket_mode: str = "UNBALANCED_RC",  # "UNBALANCED_RC" | "BALANCED_POST1950" | "BALANCED_POST1980"
    min_countries_per_year: int = 2,
) -> Dict[str, Any]:
    """
    Construye un agregado macro-regional estrictamente sobre canales anuales nativos (cero LOCF):
      - `WEST_DEM` usa exclusivamente `WEST_22` (prohibido incluir `CEE_8`).
      - `LATAM_DEM` usa exclusivamente `LATAM_18`.
      - `UNBALANCED_RC`: en cada año `t` promedia los países del bloque con `RC(t)==True` y dato real.
      - `BALANCED_POST1950` / `BALANCED_POST1980`: identifica la canasta fija de países que mantienen
        `RC(t)==True` y dato completo en TODOS los años `[start_yr, max_yr]`, manteniendo constante
        `n_countries(t)` para eliminar sesgos de composición por olas de democratización.
      - Propaga analíticamente `se_agg(t) = sqrt(sum_c w_{c,t}^2 * se_{c,t}^2)`.
    """
    if region_id not in REGION_BLOCK_MEMBERS:
        raise ValueError(f"region_id inválido '{region_id}'. Use {list(REGION_BLOCK_MEMBERS)}.")
    if weighting not in {"EQW", "POPW"}:
        raise ValueError(f"weighting inválido '{weighting}'. Use 'EQW' o 'POPW'.")
    if weighting == "POPW" and pop_lookup is None:
        raise ValueError("weighting='POPW' requiere pop_lookup.")

    allowed_members = set(REGION_BLOCK_MEMBERS[region_id])
    # Defensa explícita: ningún país CEE_8 puede colarse en WEST_DEM
    if region_id == "WEST_DEM" and (allowed_members & set(CEE_8)):
        raise AssertionError("Violación §4.4: CEE_8 no puede pertenecer a WEST_DEM.")

    sub = df_annual[
        df_annual["country_iso3"].isin(allowed_members)
        & df_annual["variable"].isin(channel_vars)
    ].copy()
    if sub.empty:
        raise ValueError(f"Sin datos anuales para {region_id} en canales {list(channel_vars)}.")

    # Pivotear por (country_iso3, year_ref) verificando presencia simultánea de todos los canales
    piv_val = sub.pivot_table(index=["country_iso3", "year_ref"], columns="variable", values="value", aggfunc="first")
    piv_se = sub.pivot_table(index=["country_iso3", "year_ref"], columns="variable", values="se", aggfunc="first")
    piv_t = sub.groupby(["country_iso3", "year_ref"])["t_years"].first()

    # Filtrar solo filas con todos los canales observados y RC(c, t) == True
    valid_mask = piv_val[list(channel_vars)].notna().all(axis=1)
    rc_ok = [bool(rc_lookup.get((iso, int(yr)), False)) for iso, yr in piv_val.index]
    keep_idx = valid_mask & pd.Series(rc_ok, index=piv_val.index)

    if weighting == "POPW" and pop_lookup is not None:
        pop_ok = [
            (pop_lookup.get((iso, int(yr))) is not None)
            and math.isfinite(float(pop_lookup[(iso, int(yr))]))
            and float(pop_lookup[(iso, int(yr))]) > 0.0
            for iso, yr in piv_val.index
        ]
        keep_idx = keep_idx & pd.Series(pop_ok, index=piv_val.index)

    piv_val = piv_val.loc[keep_idx, list(channel_vars)]
    piv_se = piv_se.reindex(piv_val.index)[list(channel_vars)]
    piv_t = piv_t.reindex(piv_val.index)

    if piv_val.empty:
        raise ValueError(f"Ninguna observación cumple RC(t) para {region_id} ({basket_mode}, {weighting}).")

    all_years = sorted({int(yr) for _, yr in piv_val.index})
    max_yr = max(all_years)

    fixed_members: Optional[List[str]] = None
    if basket_mode == "UNBALANCED_RC":
        target_years = all_years
    elif basket_mode in {"BALANCED_POST1950", "BALANCED_POST1980"}:
        start_yr = 1950 if basket_mode == "BALANCED_POST1950" else 1980
        target_years = list(range(start_yr, max_yr + 1))
        by_country_years: Dict[str, set[int]] = {}
        for iso, yr in piv_val.index:
            if int(yr) >= start_yr:
                by_country_years.setdefault(str(iso), set()).add(int(yr))
        req_set = set(target_years)
        fixed_members = sorted(
            iso for iso, yset in by_country_years.items() if req_set.issubset(yset)
        )
        if len(fixed_members) < min_countries_per_year:
            raise ValueError(
                f"Canasta fija {basket_mode} en {region_id} tiene solo {len(fixed_members)} países continuos "
                f"(< {min_countries_per_year})."
            )
    else:
        raise ValueError(f"basket_mode desconocido '{basket_mode}'.")

    out_t: List[float] = []
    out_y: List[int] = []
    out_x: List[np.ndarray] = []
    out_se: List[np.ndarray] = []
    out_nc: List[int] = []

    for yr in target_years:
        try:
            yr_vals = piv_val.xs(yr, level="year_ref")
            yr_ses = piv_se.xs(yr, level="year_ref")
            yr_ts = piv_t.xs(yr, level="year_ref")
        except KeyError:
            continue

        if fixed_members is not None:
            yr_vals = yr_vals.loc[fixed_members]
            yr_ses = yr_ses.loc[fixed_members]
            yr_ts = yr_ts.loc[fixed_members]

        isos_t = list(yr_vals.index)
        if len(isos_t) < min_countries_per_year:
            continue

        if weighting == "EQW":
            raw_w = np.ones(len(isos_t), dtype=np.float64)
        else:
            assert pop_lookup is not None
            raw_w = np.asarray([float(pop_lookup[(iso, yr)]) for iso in isos_t], dtype=np.float64)

        w_sum = float(np.sum(raw_w))
        w = raw_w / w_sum
        # Verificación estricta: los pesos renormalizados suman 1.0
        if abs(float(np.sum(w)) - 1.0) > 1e-12:
            raise AssertionError("Pesos regionales no suman 1.0.")

        x_mat = yr_vals.to_numpy(dtype=np.float64)
        se_mat = yr_ses.to_numpy(dtype=np.float64)

        agg_x = np.sum(w[:, None] * x_mat, axis=0)
        agg_se = np.empty(len(channel_vars), dtype=np.float64)
        for j in range(len(channel_vars)):
            col_se = se_mat[:, j]
            if np.all(np.isfinite(col_se)):
                agg_se[j] = math.sqrt(float(np.sum((w * w) * (col_se * col_se))))
            else:
                agg_se[j] = math.nan

        out_y.append(int(yr))
        out_t.append(float(np.max(yr_ts.to_numpy(dtype=np.float64))))
        out_x.append(agg_x)
        out_se.append(agg_se)
        out_nc.append(len(isos_t))

    if len(out_y) < 2:
        raise ValueError(f"Agregado {region_id} ({basket_mode}, {weighting}) produjo menos de 2 años válidos.")

    nc_arr = np.ascontiguousarray(out_nc, dtype=np.int32)
    if fixed_members is not None and not np.all(nc_arr == len(fixed_members)):
        raise AssertionError("En canasta fija n_countries(t) debe permanecer constante en toda la ventana.")

    return {
        "region_id": region_id,
        "weighting": weighting,
        "basket_mode": basket_mode,
        "fixed_basket_members": fixed_members,
        "t_years": np.ascontiguousarray(out_t, dtype=np.float64),
        "year_ref": np.ascontiguousarray(out_y, dtype=np.int32),
        "state_raw": np.ascontiguousarray(np.vstack(out_x), dtype=np.float64),
        "state_se": np.ascontiguousarray(np.vstack(out_se), dtype=np.float64),
        "n_countries": nc_arr,
    }
