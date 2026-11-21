"""Conector Stimson Public Policy Mood (Mood5224.xlsx): serie Annual (staging) + USA_THERMOSTAT_BIENNIAL."""

from __future__ import annotations

import datetime as dt_mod
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from etl.connectors.exec_calendar import integrate_wh_exp_stock_zoh, wh_status_at_date
from etl.core.io import find_manual_files
from etl.core.timeaxis import congress_start_timeaxis, quarter_midpoint_timeaxis


def _discover_stimson_xlsx(project_root: Path) -> Optional[Path]:
    manual_dir = project_root / "data" / "raw" / "manual"
    matches = [p for p in find_manual_files(manual_dir, "*[Mm]ood*.*") if p.suffix.lower() in {".xlsx", ".xls"}]
    return sorted(matches)[-1] if matches else None


def _parse_strict_int_year(val: Any) -> Optional[int]:
    """Filtra estrictamente años enteros válidos (1900..2100), descartando cabeceras, NaN y la fila 'Average'."""
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val if 1900 <= val <= 2100 else None
    if isinstance(val, float):
        if val.is_integer() and 1900 <= int(val) <= 2100:
            return int(val)
        return None
    txt = str(val).strip()
    if txt.isdigit():
        yr = int(txt)
        return yr if 1900 <= yr <= 2100 else None
    return None


def extract_stimson_mood_long(
    project_root: Path,
    df_voteview: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Lee `Mood5224.xlsx` (hoja `Data`) extrayendo sin interpolar:
      1. `df_annual_1d` (`STIMSON_ANNUAL_1D`, `1952–2024`): `stimson_mood_lr_annual = 50.0 - Mood`
         (`< 0` liberal/izquierda, `> 0` conservador/derecha) para staging y catálogo.
      2. `df_thermostat_2d` (`USA_THERMOSTAT_BIENNIAL`, `1953–2024`, Congresos `83..118`):
         cruza por Congreso exacto (`FirstYear >= 1953`, donde `Mood5224` cubre ambos años del bienio)
         la serie nativa `Biennial` (`50.0 - Mood`) con `house_lr_center` de `Voteview` sobre el mismo
         reloj bienal congresual (`Tipo B`), respetando `S1_DEV` (`1953–1995`) y `S3_ERA` (`1996–2024`).
    """
    xlsx_path = _discover_stimson_xlsx(project_root)
    if xlsx_path is None or not xlsx_path.exists():
        return pd.DataFrame(), pd.DataFrame(), {"present": False}

    raw = pd.read_excel(xlsx_path, sheet_name="Data", header=None)

    # 1. Serie Annual (columnas 0 = Year, 1 = Annual)
    ann_rows: List[Dict[str, Any]] = []
    for idx in range(len(raw)):
        yr = _parse_strict_int_year(raw.iat[idx, 0])
        if yr is None:
            continue
        m_val = pd.to_numeric(raw.iat[idx, 1], errors="coerce")
        if pd.isna(m_val):
            continue
        ann_rows.append(
            {
                "country_iso3": "USA",
                "tensor_family": "STIMSON_ANNUAL_1D",
                "source_id": "stimson_mood",
                "clock": "annual",
                "variable": "stimson_mood_lr_annual",
                "year_ref": int(yr),
                "t_years": float(yr) + 0.5,
                "value": 50.0 - float(m_val),
                "se": math.nan,
                "n_parties": 2,
                "date_imputed": True,
                "se_kind": "none",
            }
        )

    df_ann = pd.DataFrame(ann_rows)
    if not df_ann.empty:
        df_ann = df_ann.sort_values("t_years").reset_index(drop=True)

    # 2. Serie Biennial nativa (columnas 3 = FirstYear, 4 = LastYear, 5 = Mood)
    biennial_by_first_yr: Dict[int, Tuple[int, float]] = {}
    for idx in range(len(raw)):
        if raw.shape[1] < 6:
            break
        fy = _parse_strict_int_year(raw.iat[idx, 3])
        ly = _parse_strict_int_year(raw.iat[idx, 4])
        if fy is None or ly is None or ly != fy + 1:
            continue
        # Mood5224 arranca en 1952; el 83.º Congreso (1953–1954) es el primer bienio completo
        if fy < 1953 or (fy - 1789) % 2 != 0:
            continue
        m_bi = pd.to_numeric(raw.iat[idx, 5], errors="coerce")
        if pd.isna(m_bi):
            continue
        biennial_by_first_yr[int(fy)] = (int(ly), 50.0 - float(m_bi))

    thermo_rows: List[Dict[str, Any]] = []
    if not df_voteview.empty and biennial_by_first_yr:
        vv_center = df_voteview[
            (df_voteview["country_iso3"] == "USA")
            & (df_voteview["variable"] == "house_lr_center")
        ].copy()
        vv_by_yr: Dict[int, Tuple[float, float, float]] = {}
        for r in vv_center.itertuples(index=False):
            vv_by_yr[int(r.year_ref)] = (float(r.t_years), float(r.value), float(r.se))

        for fy in sorted(biennial_by_first_yr.keys()):
            if fy not in vv_by_yr:
                continue
            _, mood_lr = biennial_by_first_yr[fy]
            c_num = (fy - 1789) // 2 + 1
            t_cong, yr_ref = congress_start_timeaxis(c_num)
            _, h_center, h_se = vv_by_yr[fy]

            thermo_rows.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "USA_THERMOSTAT_BIENNIAL",
                    "source_id": "stimson_mood",
                    "clock": "biennial",
                    "variable": "stimson_mood_lr",
                    "year_ref": int(yr_ref),
                    "t_years": float(t_cong),
                    "value": float(mood_lr),
                    "se": math.nan,
                    "n_parties": 2,
                    "date_imputed": False,
                    "se_kind": "hybrid_none_and_mad_se",
                }
            )
            thermo_rows.append(
                {
                    "country_iso3": "USA",
                    "tensor_family": "USA_THERMOSTAT_BIENNIAL",
                    "source_id": "voteview_members",
                    "clock": "biennial",
                    "variable": "house_lr_center",
                    "year_ref": int(yr_ref),
                    "t_years": float(t_cong),
                    "value": float(h_center),
                    "se": float(h_se),
                    "n_parties": 2,
                    "date_imputed": False,
                    "se_kind": "hybrid_none_and_mad_se",
                }
            )

    df_thermo = pd.DataFrame(thermo_rows)
    if not df_thermo.empty:
        df_thermo = df_thermo.sort_values(["t_years", "variable"]).reset_index(drop=True)

    meta = {
        "present": True,
        "filename": xlsx_path.name,
        "annual_rows": len(df_ann),
        "annual_years": (
            f"{int(df_ann['year_ref'].min())}–{int(df_ann['year_ref'].max())}" if not df_ann.empty else None
        ),
        "biennial_congresses_matched": len(df_thermo) // 2,
        "biennial_first_year_span": (
            f"{int(df_thermo['year_ref'].min())}–{int(df_thermo['year_ref'].max())}" if not df_thermo.empty else None
        ),
    }
    return df_ann, df_thermo, meta


def extract_stimson_v12a_long(
    project_root: Path,
    countries: Optional[Sequence[str]] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrae las dos familias de opinión pública acopladas al calendario ejecutivo (`Oleada v1.2a`):
      - `F4` (`USA_MACRO_POLITY_ANNUAL`, `1952–2024`, `annual`, Mixta `B, A, A`)
      - `F5` (`USA_MOOD_QUARTERLY`, `1958Q4–2024Q4`, `quarterly`, Mixta `B, A, A`)
    Filtra estrictamente filas numéricas con `pd.to_numeric(..., errors='coerce')` para descartar `'Average'`.
    """
    if countries is not None and "USA" not in set(countries):
        return pd.DataFrame(), {"present": False}

    xlsx_path = _discover_stimson_xlsx(project_root)
    if xlsx_path is None or not xlsx_path.exists():
        return pd.DataFrame(), {"present": False}

    raw = pd.read_excel(xlsx_path, sheet_name="Data", header=None)
    rows: List[Dict[str, Any]] = []

    # --- F4: USA_MACRO_POLITY_ANNUAL (columnas 0 = Year, 1 = Annual Mood) ---
    ann_yr_s = pd.to_numeric(raw.iloc[:, 0], errors="coerce")
    ann_val_s = pd.to_numeric(raw.iloc[:, 1], errors="coerce")
    mask_ann = ann_yr_s.notna() & ann_val_s.notna() & ann_yr_s.between(1900, 2100) & (ann_yr_s % 1.0 == 0.0)
    ann_yrs = ann_yr_s[mask_ann].astype(int).to_numpy(dtype=np.int32)
    ann_t = ann_yrs.astype(np.float64) + 0.5
    ann_mood_lr = 50.0 - ann_val_s[mask_ann].to_numpy(dtype=np.float64)

    if len(ann_yrs) > 0:
        ann_stock = integrate_wh_exp_stock_zoh(ann_t, seed_date=dt_mod.date(1933, 3, 4), half_life_yr=8.0)
        for idx_a, yr_val in enumerate(ann_yrs):
            yr_i = int(yr_val)
            st_wh = wh_status_at_date(dt_mod.date(yr_i, 7, 2))
            sign_wh = -1.0 if int(st_wh["party_code"]) == 100 else 1.0
            saw_val = float(st_wh["tenure_yr"]) * sign_wh
            for v_name, v_val in (
                ("stimson_mood_annual_lr", float(ann_mood_lr[idx_a])),
                ("exec_exp_stock_d8yr", float(ann_stock[idx_a])),
                ("exec_signed_tenure_sawtooth", float(saw_val)),
            ):
                rows.append(
                    {
                        "country_iso3": "USA",
                        "tensor_family": "USA_MACRO_POLITY_ANNUAL",
                        "source_id": "stimson_mood",
                        "clock": "annual",
                        "variable": v_name,
                        "year_ref": yr_i,
                        "t_years": float(ann_t[idx_a]),
                        "value": v_val,
                        "se": math.nan,
                        "n_parties": 2,
                        "date_imputed": True,
                        "se_kind": "hybrid_none_and_exact_count",
                    }
                )

    # --- F5: USA_MOOD_QUARTERLY (columnas 7 = Year, 8 = Quarter, 9 = Mood) ---
    q_count = 0
    q_le1995_series: List[Tuple[int, int, float, float]] = []
    if raw.shape[1] >= 10:
        q_yr_s = pd.to_numeric(raw.iloc[:, 7], errors="coerce")
        q_num_s = pd.to_numeric(raw.iloc[:, 8], errors="coerce")
        q_val_s = pd.to_numeric(raw.iloc[:, 9], errors="coerce")
        mask_q = (
            q_yr_s.notna()
            & q_num_s.notna()
            & q_val_s.notna()
            & q_yr_s.between(1900, 2100)
            & (q_yr_s % 1.0 == 0.0)
            & q_num_s.between(1, 4)
            & (q_num_s % 1.0 == 0.0)
        )
        q_yrs = q_yr_s[mask_q].astype(int).to_numpy(dtype=np.int32)
        q_nums = q_num_s[mask_q].astype(int).to_numpy(dtype=np.int32)
        q_mood_lr = 50.0 - q_val_s[mask_q].to_numpy(dtype=np.float64)
        q_t = np.asarray([quarter_midpoint_timeaxis(int(y), int(q))[0] for y, q in zip(q_yrs, q_nums)], dtype=np.float64)

        if len(q_yrs) > 0:
            q_stock = integrate_wh_exp_stock_zoh(q_t, seed_date=dt_mod.date(1933, 3, 4), half_life_yr=8.0)
            q_count = int(len(q_yrs))
            for idx_q in range(len(q_yrs)):
                yr_i = int(q_yrs[idx_q])
                q_i = int(q_nums[idx_q])
                d_mid = dt_mod.date(yr_i, q_i * 3 - 1, 15)
                st_wh = wh_status_at_date(d_mid)
                sign_wh = -1.0 if int(st_wh["party_code"]) == 100 else 1.0
                saw_q = float(st_wh["tenure_yr"]) * sign_wh
                if yr_i <= 1995:
                    q_le1995_series.append((yr_i, q_i, float(q_t[idx_q]), float(q_mood_lr[idx_q])))
                for v_name, v_val in (
                    ("stimson_mood_qtr_lr", float(q_mood_lr[idx_q])),
                    ("exec_exp_stock_qtr_d8yr", float(q_stock[idx_q])),
                    ("exec_signed_tenure_qtr_sawtooth", float(saw_q)),
                ):
                    rows.append(
                        {
                            "country_iso3": "USA",
                            "tensor_family": "USA_MOOD_QUARTERLY",
                            "source_id": "stimson_mood",
                            "clock": "quarterly",
                            "variable": v_name,
                            "year_ref": yr_i,
                            "t_years": float(q_t[idx_q]),
                            "value": v_val,
                            "se": math.nan,
                            "n_parties": 2,
                            "date_imputed": False,
                            "se_kind": "hybrid_none_and_exact_count",
                        }
                    )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["tensor_family", "t_years", "variable"]).reset_index(drop=True)
    return df_out, {
        "present": True,
        "f4_annual_obs": int(len(ann_yrs)),
        "f5_quarterly_obs": q_count,
        "f5_mood_qtr_le1995": q_le1995_series,
    }
