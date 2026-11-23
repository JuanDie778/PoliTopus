"""Conector British Policy Mood (Bartle, Dellepiane-Avellaneda & McGann 2019, CC0 1.0).

Fuente abierta verificada: Harvard Dataverse `doi:10.7910/DVN/RKHLSH` (`datafile 3127850`).
  - `1945–2015` (`N = 71` años; `N = 51` años continuos en `S1_DEV 1945–1995 -> ESPECTRAL`).
  - Invierte `50.0 - mood180_u` -> `gbr_mood_right_50_minus_mood180u` (`< 0` izq, `> 0` der).
  - Empareja con `cab_exp_stock_ann_d3yr` (`tau_1/2 = 3.0 yr`) y `cab_exp_stock_ann_d8yr`
    (`tau_1/2 = 8.0 yr`) integrados causalmente sobre gabinetes post-1945 de `GBR`.
  - Clasificación estricta `Tipo B`, `smoothing_causality = "BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS"`,
    `q6_eligible = False` (físicamente bloqueado en `Q6`).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from etl.core.bloc_sign import integrate_piecewise_zoh_stock
from etl.core.io import fetch_open_url_cached

GBR_MOOD_DATAVERSE_URL = "https://dataverse.harvard.edu/api/access/datafile/3127850"
GBR_MOOD_FILENAME = "gbr_policy_mood_3127850.txt"


def fetch_gbr_mood(project_root: Path, *, timeout_sec: int = 45) -> List[Dict[str, Any]]:
    raw_dir = project_root / "data" / "raw" / "gbr_mood"
    entry = fetch_open_url_cached(
        source_id="gbr_bartle_policy_mood",
        group_id="gbr_mood",
        title="British Policy Mood 1945–2015 (Bartle, Dellepiane-Avellaneda & McGann 2019, CC0 1.0)",
        url=GBR_MOOD_DATAVERSE_URL,
        dest_file=raw_dir / GBR_MOOD_FILENAME,
        project_root=project_root,
        timeout_sec=timeout_sec,
    )
    return [entry]


def extract_gbr_policy_mood_long(
    project_root: Path,
    countries: Sequence[str],
    gbr_episodes: Optional[Sequence[Mapping[str, Any]]] = None,
    *,
    explicit_file: Optional[Path] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Extrae `GBR_POLICY_MOOD_ANNUAL` (`D = 3`, `annual`, `ancla year + 0.5`, `Tipo B`, `q6_eligible = False`):
      - `gbr_mood_right_50_minus_mood180u` = `50.0 - mood180_u`
      - `cab_exp_stock_ann_d3yr` (ZOH causal `tau_1/2 = 3.0 yr`)
      - `cab_exp_stock_ann_d8yr` (ZOH causal `tau_1/2 = 8.0 yr`)
    Verifica deterministamente el ancla cronológica `y1974 == 1` en el índice `29` (`1945 + 29 = 1974`).
    """
    if "GBR" not in set(str(c).strip().upper() for c in countries):
        return pd.DataFrame(), {"present": False, "skipped_country_scope": True}

    txt_path = explicit_file if explicit_file is not None else (project_root / "data" / "raw" / "gbr_mood" / GBR_MOOD_FILENAME)
    if not txt_path.exists():
        return pd.DataFrame(), {"present": False}

    raw = pd.read_csv(txt_path, sep="\t")
    if "mood180_u" not in raw.columns:
        raise ValueError(f"Falta columna 'mood180_u' en {txt_path.name}: {list(raw.columns)}")

    # Verificación criptográfica del ancla 1945..2015 mediante dummy y1974 en índice 29
    if "y1974" in raw.columns:
        y74_idx = raw.index[pd.to_numeric(raw["y1974"], errors="coerce") == 1].tolist()
        if y74_idx != [29]:
            raise ValueError(f"Ancla temporal inesperada en GBR Policy Mood: y1974==1 en {y74_idx} (esperado [29]).")

    years = np.arange(1945, 1945 + len(raw), dtype=np.int32)
    t_years = years.astype(np.float64) + 0.5
    mood_u = pd.to_numeric(raw["mood180_u"], errors="coerce").to_numpy(dtype=np.float64)
    mood_right = 50.0 - mood_u

    # Construir spells post-1945 para stocks causales d3yr y d8yr (prohibido <= 1944 por Anti-Tony-Blair)
    zoh_spells: List[Tuple[float, float, float]] = []
    stock_sources: set[str] = set()
    stock_causal: set[str] = set()
    if gbr_episodes:
        for ep in gbr_episodes:
            sa = float(ep["start_t_years"])
            sb = float(ep["end_t_years"])
            if sb <= 1945.0:
                continue
            sg = ep.get("cabinet_ideology_bloc_sign", math.nan)
            if sg is None or pd.isna(sg) or not math.isfinite(float(sg)):
                continue
            zoh_spells.append((max(1945.0, sa), max(1945.0, sb), float(sg)))
            stock_sources.add(str(ep.get("bloc_sign_source", "unknown")))
            stock_causal.add(str(ep.get("bloc_sign_causal_class", "B")))

    # Si falta cobertura inicial entre 1945.0 y el primer episodio (ej. Churchill caretaker antes de jul-1945)
    # y existe lab_govt en el propio archivo Bartle (1=Labour -> -1.0, 0=Conservative -> +1.0), cubrir inicio 1945.0
    if not zoh_spells and "lab_govt" in raw.columns:
        lg = pd.to_numeric(raw["lab_govt"], errors="coerce").to_numpy(dtype=np.float64)
        for yr, v in zip(years, lg):
            if math.isfinite(v):
                zoh_spells.append((float(yr), float(yr) + 1.0, -1.0 if v >= 0.5 else 1.0))
        stock_sources.add("bartle_lab_govt_fallback")
        stock_causal.add("B")
    elif zoh_spells and zoh_spells[0][0] > 1945.0:
        # Antes de la investidura de Attlee (1945-07-26), gobierno conservador caretaker de Churchill (mayo-jul 1945)
        zoh_spells.insert(0, (1945.0, zoh_spells[0][0], 1.0))

    stock_d3 = integrate_piecewise_zoh_stock(t_years, zoh_spells, half_life_yr=3.0, seed_t=1945.0)
    stock_d8 = integrate_piecewise_zoh_stock(t_years, zoh_spells, half_life_yr=8.0, seed_t=1945.0)

    rows: List[Dict[str, Any]] = []
    for i in range(len(years)):
        if not (math.isfinite(mood_right[i]) and math.isfinite(stock_d3[i]) and math.isfinite(stock_d8[i])):
            continue
        yr = int(years[i])
        tv = float(t_years[i])
        for v_name, v_val in (
            ("gbr_mood_right_50_minus_mood180u", float(mood_right[i])),
            ("cab_exp_stock_ann_d3yr", float(np.clip(stock_d3[i], -1.0, 1.0))),
            ("cab_exp_stock_ann_d8yr", float(np.clip(stock_d8[i], -1.0, 1.0))),
        ):
            rows.append(
                {
                    "country_iso3": "GBR",
                    "tensor_family": "GBR_POLICY_MOOD_ANNUAL",
                    "source_id": "gbr_bartle_policy_mood",
                    "clock": "annual",
                    "variable": v_name,
                    "year_ref": yr,
                    "t_years": tv,
                    "value": v_val,
                    "se": math.nan,
                    "n_parties": 2,
                    "date_imputed": True,
                    "se_kind": "none",
                }
            )

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["t_years", "variable"]).reset_index(drop=True)

    n_s1 = int(np.sum((years >= 1945) & (years <= 1995) & np.isfinite(mood_right) & np.isfinite(stock_d3)))
    meta = {
        "present": True,
        "filename": txt_path.name,
        "year_min": int(years[0]),
        "year_max": int(years[-1]),
        "n_years_total": int(len(years)),
        "n_years_s1_dev_1945_1995": n_s1,
        "stock_sign_sources": sorted(stock_sources),
        "stock_causal_class": "B" if ("B" in stock_causal or not stock_causal) else "A",
        "smoothing_causality": "BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
        "q6_eligible": False,
    }
    return df_out, meta
