"""Conector V-Dem anual v1.0: incorpora canal ideológico direccional nativo (v2clstown) + institucional."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import pandas as pd
import pyreadr

from etl.core.io import fetch_open_url_cached
from etl.core.spells import build_country_year_regime_masks
from etl.core.timeaxis import parse_date_to_timeaxis

VDEM_RDATA_URL = "https://github.com/vdeminstitute/vdemdata/raw/master/data/vdem.RData"
VDEM_CODEBOOK_URL = "https://github.com/vdeminstitute/vdemdata/raw/master/data/codebook.RData"


def fetch_vdem(project_root: Path) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "vdem"
    e1 = fetch_open_url_cached(
        source_id="vdem_annual",
        group_id="vdem",
        title="V-Dem Country-Year Dataset (vdeminstitute/vdemdata oficial)",
        url=VDEM_RDATA_URL,
        dest_file=raw_dir / "vdem.RData",
        project_root=project_root,
    )
    e2 = fetch_open_url_cached(
        source_id="vdem_codebook",
        group_id="vdem",
        title="V-Dem Official Codebook Metadata (vdemdata)",
        url=VDEM_CODEBOOK_URL,
        dest_file=raw_dir / "codebook.RData",
        project_root=project_root,
    )
    return [e1, e2]


def extract_vdem_long_and_lookups(
    project_root: Path,
    countries: Sequence[str],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrae dos familias anuales nativas sin interpolar ni aplicar LOCF (Ajuste Sistémico A):
      1. `VDEM_IDEOL`: `(v2clstown, v2cacamps)` — dirección económica izquierda-derecha (`<0` estatista/izquierda,
         `>0` pro-mercado/derecha, `1789–2025` con `posterior_sd` nativo) emparejada con polarización hostil (`1900–2025`).
      2. `VDEM_INST`: `(v2x_polyarchy, v2cacamps)` — calidad democrática procedimental + polarización (`1900–2025`).
    Además construye los diccionarios maestros `rc_map`, `r2_map`, `transition_map` y `conflict_map`.
    """
    vdem_path = project_root / "data" / "raw" / "vdem" / "vdem.RData"
    cb_path = project_root / "data" / "raw" / "vdem" / "codebook.RData"

    vd = list(pyreadr.read_r(str(vdem_path)).values())[0]
    cb = list(pyreadr.read_r(str(cb_path)).values())[0]

    sub = vd[vd["country_text_id"].isin(set(countries))].copy()
    sub["year_int"] = sub["year"].astype(int)
    sub = sub.sort_values(["country_text_id", "year_int"]).reset_index(drop=True)

    regime_tuples: List[Tuple[str, int, float, float, float]] = []
    conflict_lookup: Dict[Tuple[str, int], bool] = {}
    ideol_annual_lookup: Dict[Tuple[str, int], float] = {}

    for r in sub.itertuples(index=False):
        iso = str(r.country_text_id)
        yr = int(r.year_int)
        reg = float(r.v2x_regime) if pd.notna(getattr(r, "v2x_regime", math.nan)) else math.nan
        pol = float(r.v2x_polyarchy) if pd.notna(getattr(r, "v2x_polyarchy", math.nan)) else math.nan
        lex = float(r.e_lexical_index) if pd.notna(getattr(r, "e_lexical_index", math.nan)) else math.nan
        regime_tuples.append((iso, yr, reg, pol, lex))

        cw = getattr(r, "e_civil_war", math.nan)
        mi = getattr(r, "e_miinterc", math.nan)
        is_conf = (pd.notna(cw) and float(cw) >= 1.0) or (pd.notna(mi) and float(mi) >= 1.0)
        conflict_lookup[(iso, yr)] = bool(is_conf)

        v_own = getattr(r, "v2clstown", math.nan)
        v_uni = getattr(r, "v2dlunivl", math.nan)
        if pd.notna(v_own) and pd.notna(v_uni):
            ideol_annual_lookup[(iso, yr)] = 0.5 * (float(v_own) - float(v_uni))
        elif pd.notna(v_own):
            ideol_annual_lookup[(iso, yr)] = float(v_own)

    rc_map, r2_map, transition_map = build_country_year_regime_masks(regime_tuples)

    rows: List[Dict[str, Any]] = []
    # Familia 1: VDEM_IDEOL (dirección económica Estado-mercado/bienestar anual nativa + polarización)
    valid_ideol = sub.dropna(subset=["v2clstown", "v2dlunivl", "v2cacamps"])
    for r in valid_ideol.itertuples(index=False):
        iso = str(r.country_text_id)
        yr = int(r.year_int)
        t_yr, yr_ref, imp = parse_date_to_timeaxis(
            getattr(r, "historical_date", None), fallback_year=yr, annual_anchor="year_end"
        )
        econ_lr = 0.5 * (float(r.v2clstown) - float(r.v2dlunivl))
        sd_own = getattr(r, "v2clstown_sd", math.nan)
        sd_uni = getattr(r, "v2dlunivl_sd", math.nan)
        econ_se = (
            0.5 * math.sqrt(float(sd_own) ** 2 + float(sd_uni) ** 2)
            if (pd.notna(sd_own) and pd.notna(sd_uni))
            else math.nan
        )
        for var_name, val, sd_val in (
            ("vdem_econ_lr", econ_lr, econ_se),
            ("v2cacamps", r.v2cacamps, getattr(r, "v2cacamps_sd", math.nan)),
        ):
            rows.append(
                {
                    "country_iso3": iso,
                    "tensor_family": "VDEM_IDEOL",
                    "source_id": "vdem_annual",
                    "clock": "annual",
                    "variable": var_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": float(val),
                    "se": float(sd_val) if pd.notna(sd_val) else math.nan,
                    "n_parties": 2,
                    "date_imputed": bool(imp),
                    "se_kind": "posterior_sd",
                }
            )

    # Familia 2: VDEM_INST (democracia procedimental + polarización)
    valid_inst = sub.dropna(subset=["v2x_polyarchy", "v2cacamps"])
    for r in valid_inst.itertuples(index=False):
        iso = str(r.country_text_id)
        yr = int(r.year_int)
        t_yr, yr_ref, imp = parse_date_to_timeaxis(
            getattr(r, "historical_date", None), fallback_year=yr, annual_anchor="year_end"
        )
        for var_name, val, sd_val in (
            ("v2x_polyarchy", r.v2x_polyarchy, getattr(r, "v2x_polyarchy_sd", math.nan)),
            ("v2cacamps", r.v2cacamps, getattr(r, "v2cacamps_sd", math.nan)),
        ):
            rows.append(
                {
                    "country_iso3": iso,
                    "tensor_family": "VDEM_INST",
                    "source_id": "vdem_annual",
                    "clock": "annual",
                    "variable": var_name,
                    "year_ref": int(yr_ref),
                    "t_years": float(t_yr),
                    "value": float(val),
                    "se": float(sd_val) if pd.notna(sd_val) else math.nan,
                    "n_parties": 2,
                    "date_imputed": bool(imp),
                    "se_kind": "posterior_sd",
                }
            )

    # Familia 3 (Spec v1.2a F7): USA_INST_EROSION_ANNUAL (solo USA, ancla year + 0.5, v2x_horacc no acotada + v2x_libdem)
    if "USA" in set(countries) and {"v2x_horacc", "v2x_libdem"}.issubset(sub.columns):
        usa_erosion = sub[sub["country_text_id"] == "USA"].dropna(subset=["v2x_horacc", "v2x_libdem"]).sort_values("year_int")
        for r in usa_erosion.itertuples(index=False):
            yr = int(r.year_int)
            t_mid = float(yr) + 0.5
            lib_sd = getattr(r, "v2x_libdem_sd", math.nan)
            for var_name, val, sd_val in (
                ("v2x_horacc", float(r.v2x_horacc), math.nan),
                ("v2x_libdem", float(r.v2x_libdem), float(lib_sd) if pd.notna(lib_sd) else math.nan),
            ):
                rows.append(
                    {
                        "country_iso3": "USA",
                        "tensor_family": "USA_INST_EROSION_ANNUAL",
                        "source_id": "vdem_annual",
                        "clock": "annual",
                        "variable": var_name,
                        "year_ref": yr,
                        "t_years": t_mid,
                        "value": val,
                        "se": sd_val,
                        "n_parties": 2,
                        "date_imputed": True,
                        "se_kind": "hybrid_none_and_irt_level_se",
                    }
                )

    cb_rel = (
        str(cb[cb["tag"] == "v2x_polyarchy"]["datarelease"].iloc[0])
        if "datarelease" in cb.columns and len(cb[cb["tag"] == "v2x_polyarchy"])
        else "unknown"
    )

    df_out = pd.DataFrame(rows)
    lookups = {
        "vdem_release": cb_rel,
        "rc_map": rc_map,
        "r2_map": r2_map,
        "transition_map": transition_map,
        "conflict_map": conflict_lookup,
        "ideol_annual_lookup": ideol_annual_lookup,
    }
    return df_out, lookups


def extract_vdem_inst_erosion_v2_long(
    project_root: Path,
    countries: Sequence[str],
    *,
    exclude_usa_for_canonical: bool = True,
    year_min: int = 1900,
) -> pd.DataFrame:
    """
    Generaliza `F7` (`INST_EROSION_ANNUAL`: `v2x_horacc` no acotada en R, `v2x_libdem` en (0, 1),
    ancla `year + 0.5`, `Tipo B`, `1900–2025`) a todos los países solicitados (`48/48` junto con
    `USA_INST_EROSION_ANNUAL` de `v1.2b` preservado byte a byte).
    """
    vdem_path = project_root / "data" / "raw" / "vdem" / "vdem.RData"
    if not vdem_path.exists():
        return pd.DataFrame()
    vd = list(pyreadr.read_r(str(vdem_path)).values())[0]
    if not {"v2x_horacc", "v2x_libdem"}.issubset(vd.columns):
        return pd.DataFrame()

    target_set = set(countries)
    if exclude_usa_for_canonical:
        target_set.discard("USA")

    sub = vd[vd["country_text_id"].isin(target_set)].copy()
    sub["year_int"] = sub["year"].astype(int)
    sub = (
        sub[sub["year_int"] >= int(year_min)]
        .dropna(subset=["v2x_horacc", "v2x_libdem"])
        .sort_values(["country_text_id", "year_int"])
        .reset_index(drop=True)
    )

    rows: List[Dict[str, Any]] = []
    for r in sub.itertuples(index=False):
        iso = str(r.country_text_id)
        yr = int(r.year_int)
        t_mid = float(yr) + 0.5
        lib_sd = getattr(r, "v2x_libdem_sd", math.nan)
        for var_name, val, sd_val in (
            ("v2x_horacc", float(r.v2x_horacc), math.nan),
            ("v2x_libdem", float(r.v2x_libdem), float(lib_sd) if pd.notna(lib_sd) else math.nan),
        ):
            rows.append(
                {
                    "country_iso3": iso,
                    "tensor_family": "INST_EROSION_ANNUAL",
                    "source_id": "vdem_annual",
                    "clock": "annual",
                    "variable": var_name,
                    "year_ref": yr,
                    "t_years": t_mid,
                    "value": val,
                    "se": sd_val,
                    "n_parties": 2,
                    "date_imputed": True,
                    "se_kind": "hybrid_none_and_irt_level_se",
                }
            )

    df_out = pd.DataFrame(rows)
    if df_out.empty:
        return df_out
    return df_out.sort_values(["country_iso3", "t_years", "variable"]).reset_index(drop=True)
