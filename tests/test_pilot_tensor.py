"""Verificación de invariantes físicas, memoria C_CONTIGUOUS y cero interpolación en .npz."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


def test_generated_pilot_tensors_invariants_and_zero_interpolation() -> None:
    root = Path(__file__).resolve().parents[1]
    canon_manifest_path = root / "data" / "canonical" / "pilot_canonical_manifest.json"
    staging_parquet_path = root / "data" / "staging" / "pilot_long.parquet"

    assert canon_manifest_path.exists(), "Debe ejecutarse run_pilot antes de validar tensores."
    assert staging_parquet_path.exists(), "Falta pilot_long.parquet en staging."

    manifest = json.loads(canon_manifest_path.read_text(encoding="utf-8"))
    tensors = manifest["tensors"]
    assert len(tensors) >= 10, "Se esperaban tensores para los 4 países piloto."

    df_stg = pd.read_parquet(staging_parquet_path)
    countries_found = set()

    for rec in tensors:
        npz_path = root / rec["relpath"]
        assert npz_path.exists(), f"No existe {npz_path}"
        countries_found.add(rec["country_iso3"])

        with np.load(npz_path, allow_pickle=False) as data:
            for key in ("t_years", "dt_prev", "state_raw", "state_unbounded", "state_se"):
                arr = data[key]
                assert arr.dtype == np.float64, f"{rec['spell_id']} {key} no es float64"
                assert arr.flags["C_CONTIGUOUS"], f"{rec['spell_id']} {key} no es C_CONTIGUOUS"

            t = data["t_years"]
            dt = data["dt_prev"]
            x = data["state_raw"]
            u = data["state_unbounded"]
            fl = data["exog_shock_flag"]
            meta = json.loads(str(data["metadata_json"]))

            assert len(t) >= 2
            assert np.all(np.diff(t) > 0.0), f"t_years no estrictamente creciente en {rec['spell_id']}"
            assert dt[0] == 0.0 and np.allclose(dt[1:], np.diff(t))
            assert x.shape == (len(t), 2)
            assert u.shape == x.shape
            assert fl.dtype == np.uint8 and len(fl) == len(t)
            assert np.all(np.isfinite(x)) and np.all(np.isfinite(u))

            # Cero interpolación: todo instante de t_years debe existir en pilot_long.parquet para ese país y familia
            sub_stg = df_stg[
                (df_stg["country_iso3"] == meta["country_iso3"])
                & (df_stg["tensor_family"] == meta["tensor_family"])
            ]
            valid_times = {round(float(v), 6) for v in sub_stg["t_years"].to_numpy()}
            for tv in t:
                assert round(float(tv), 6) in valid_times, (
                    f"Instante {tv} en {rec['spell_id']} no proviene de observaciones reales en staging."
                )

    assert countries_found == {"USA", "GBR", "ESP", "COL"}, (
        f"Los 4 países deben tener tensores canónicos; encontrados: {countries_found}"
    )
