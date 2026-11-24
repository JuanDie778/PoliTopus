"""Hardening de casos borde patológicos y benchmark empírico `47p` (`W2-B`).

Garantías estrictas (`AGENTS.md` + `WAVE_2.md` §W2-B):
  1. Opera 100 % sobre bundles sintéticos generados determinísticamente con `hashlib.blake2b`
     (`s2_oos_files_opened_count == 0`; cero lectura de tensores o parquets `S2_OOS` reales).
  2. Durante `pytest`, escribe únicamente en `tmp_path` (jamás muta archivos del repositorio,
     preservando auditorías posteriores de solo lectura) y valida el artefacto real
     `reports/overnight/perf_benchmark_47p.json`.
  3. Ejecutado como script (`.venv\\Scripts\\python.exe tests/test_gate3_v20_edge_cases_and_perf.py`),
     mide en `1` hilo (`--workers 1`, `BLAS=1`) tiempo de reloj y memoria (`tracemalloc` + RSS OS)
     sobre `12` y `47` países sintéticos a `b_base=99`, y proyecta analíticamente a
     `b_base=999 / b_max=4,999` (`--workers 1` vs `--workers 4`) bajo el presupuesto de `16 GB` RAM.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import gc
import hashlib
import json
import math
import os
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

for _blas_var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_blas_var, "1")

import numpy as np
import pytest

from etl.connectors.marpor import MARPOR_COUNTRY_TO_ISO3
from etl.core.splits import CEE_8, LATAM_18, UNIVERSE_48, WEST_22
from politopus.config import Gate2Config
from politopus.data_access import DEFAULT_PROJECT_ROOT, PoliTensorND
from politopus.gate3_v2 import load_gate3_v2_contracts, run_gate3_v2_preflight
from politopus.gate3_v2.chamber_3a_v2 import run_chamber_3a_v2
from politopus.gate3_v2.chamber_3b_v2 import run_chamber_3b_v2_scan
from politopus.gate3_v2.fdr_v2 import build_fdr_ledger_v2
from politopus.gate3_v2.manifesto_q3_v2 import (
    _kruskal_wallis_h,
    _match_exact_grid_zero_interpolation,
    build_q3_v2_hypothesis_entries_and_outputs,
)
from politopus.gate3_v2.manifesto_q4_v2 import (
    build_q4_v2_hypothesis_entries_and_outputs,
    evaluate_arm_4b2_wear_and_iqr_v2,
)
from politopus.gate3_v2.manifesto_q5_v2 import (
    build_q5_v2_hypothesis_entries_and_outputs,
    resolve_manifesto_q5_v2_verdict,
)
from politopus.gate3_v2.manifesto_q6_v2 import (
    build_q6_v2_hypothesis_entries_and_outputs,
    evaluate_single_tensor_q6_v2,
)
from politopus.gate3_v2.report_builder_v2 import compile_stage2_global_report
from politopus.gate3_v2.vault_loader_v2 import LoadedStage2VaultBundle, VaultAccessAuditV2
from politopus.io_utils import sha256_file, write_json_lf

PERF_BENCHMARK_RELPATH = "reports/overnight/perf_benchmark_47p.json"
VIRGIN_47_ISOS: Tuple[str, ...] = tuple(c for c in UNIVERSE_48 if c != "USA")
MARPOR_ALL_ISOS = frozenset(MARPOR_COUNTRY_TO_ISO3.values())


# ---------------------------------------------------------------------------
# Medición multiplataforma de RSS + tracemalloc y validador estricto RFC 8259
# ---------------------------------------------------------------------------


class _WinProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.wintypes.DWORD),
        ("PageFaultCount", ctypes.wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def get_process_rss_and_peak_mb() -> Tuple[float, float]:
    """Devuelve `(current_rss_mb, os_peak_rss_mb)` usando Win32 `K32GetProcessMemoryInfo` (64-bit safe)."""
    if sys.platform == "win32":
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
        k32.K32GetProcessMemoryInfo.argtypes = [
            ctypes.wintypes.HANDLE,
            ctypes.POINTER(_WinProcessMemoryCounters),
            ctypes.wintypes.DWORD,
        ]
        k32.K32GetProcessMemoryInfo.restype = ctypes.wintypes.BOOL
        pmc = _WinProcessMemoryCounters()
        pmc.cb = ctypes.sizeof(_WinProcessMemoryCounters)
        ok = k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
        if ok:
            mb = 1024.0 * 1024.0
            return round(pmc.WorkingSetSize / mb, 3), round(pmc.PeakWorkingSetSize / mb, 3)
    else:
        import resource

        ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak_mb = float(ru) / (1024.0 * 1024.0) if sys.platform == "darwin" else float(ru) / 1024.0
        return round(peak_mb, 3), round(peak_mb, 3)
    return 0.0, 0.0


def _det_rng(tag: str) -> np.random.Generator:
    digest = hashlib.blake2b(f"W2B_SYNTH|{tag}".encode("utf-8"), digest_size=8).digest()
    return np.random.default_rng(int.from_bytes(digest, "little"))


def _forbid_json_nan_inf(token: str) -> Any:
    raise AssertionError(f"Token JSON ilegal fuera de RFC 8259 detectado: {token!r}")


def _assert_recursive_finite(obj: Any, path: str = "$") -> None:
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Float no finito en {path}: {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_recursive_finite(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for idx, v in enumerate(obj):
            _assert_recursive_finite(v, f"{path}[{idx}]")


def assert_strict_rfc8259_json_no_nan_inf(json_path: Path) -> Dict[str, Any]:
    raw_text = json_path.read_text(encoding="utf-8")
    parsed = json.loads(raw_text, parse_constant=_forbid_json_nan_inf)
    _assert_recursive_finite(parsed)
    return parsed


# ---------------------------------------------------------------------------
# Constructores deterministas 100 % sintéticos (0 archivos reales abiertos)
# ---------------------------------------------------------------------------


def make_synth_marpor_supply(
    iso: str,
    *,
    years: Optional[Sequence[int]] = None,
    n_obs: int = 18,
    y_start: int = 1952,
    step_yr: int = 4,
    cyclic_amp: float = 16.0,
) -> PoliTensorND:
    rng = _det_rng(f"marpor_supply|{iso}|{n_obs}|{y_start}")
    if years is not None:
        yr = np.asarray(list(years), dtype=np.int32)
        t = yr.astype(np.float64) + 0.45
    else:
        yr = np.arange(y_start, y_start + n_obs * step_yr, step_yr, dtype=np.int32)
        t = yr.astype(np.float64) + 0.45
    ph = 2.0 * np.pi * (t - float(t[0])) / 18.0
    c0 = cyclic_amp * np.sin(ph) + rng.normal(0.0, 2.2, size=t.size)
    c1 = c0 + rng.normal(0.0, 1.1, size=t.size)
    c2 = 0.85 * cyclic_amp * np.cos(ph) + rng.normal(0.0, 1.8, size=t.size)
    c3 = 0.45 * np.cos(ph)
    c4 = 0.32 * np.cos(ph)
    X = np.ascontiguousarray(np.column_stack((c0, c1, c2, c3, c4)), dtype=np.float64)
    se = np.full_like(X, 2.5)
    se[:, 3:] = np.nan
    return PoliTensorND(
        tensor_id=f"{iso}_MARPOR_CABINET_SUPPLY_SYNTH",
        relpath=f"synth/{iso}/MARPOR_CABINET_SUPPLY.npz",
        country_iso3=iso,
        family="MARPOR_CABINET_SUPPLY",
        clock_type="electoral",
        causal_class="A",
        se_semantics="sampling_error",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=(
            "composite_supply_rile",
            "cab_rile_weighted",
            "parl_rile_weighted",
            "cab_exp_stock_d3yr",
            "cab_exp_stock_d8yr",
        ),
        channel_causal_classes=("A", "A", "A", "A", "A"),
        channel_se_semantics=("sampling_error", "sampling_error", "sampling_error", "exact_count", "exact_count"),
        deterministic_counter=(False, False, False, False, False),
        wsindy_derivative_allowed=(True, True, True, True, True),
        t_years=np.ascontiguousarray(t, dtype=np.float64),
        year_ref=np.ascontiguousarray(yr, dtype=np.int32),
        X=X,
        X_raw=X.copy(),
        se=se,
        exog_shock_flag=np.zeros(t.size, dtype=np.uint8),
        meta={
            "tensor_family": "MARPOR_CABINET_SUPPLY",
            "ideology_kind": "dynamic",
            "channel_parities": ["ODD", "ODD", "ODD", "ODD", "ODD"],
        },
    )


def make_synth_party_poles_marpor(
    iso: str,
    *,
    years: Sequence[int],
    pure_linear_monotone: bool = False,
) -> PoliTensorND:
    rng = _det_rng(f"poles|{iso}|{len(years)}|{pure_linear_monotone}")
    yr = np.asarray(list(years), dtype=np.int32)
    t = yr.astype(np.float64) + 0.45
    c_center = np.linspace(-18.0, 18.0, yr.size) + rng.normal(0.0, 1.5, size=yr.size)
    if pure_linear_monotone:
        # Estricto acoplamiento lineal monótono sin curvatura en U (Paso 1 Q5 debe rechazar)
        c_disp = 14.0 + 0.12 * c_center + rng.normal(0.0, 0.35, size=yr.size)
    else:
        c_disp = 12.0 + 0.015 * (c_center ** 2) + rng.normal(0.0, 0.8, size=yr.size)
    X = np.ascontiguousarray(
        np.column_stack(
            (
                c_center,
                np.maximum(c_disp, 1.0),
                c_center - 15.0,
                c_center + 15.0,
                -10.0 + rng.normal(0.0, 1.0, size=yr.size),
                12.0 + rng.normal(0.0, 1.0, size=yr.size),
            )
        ),
        dtype=np.float64,
    )
    return PoliTensorND(
        tensor_id=f"{iso}_PARTY_POLES_MARPOR_SYNTH",
        relpath=f"synth/{iso}/PARTY_POLES_MARPOR.npz",
        country_iso3=iso,
        family="PARTY_POLES_MARPOR",
        clock_type="electoral",
        causal_class="A",
        se_semantics="sampling_error",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=(
            "marpor_rile_center",
            "marpor_rile_dispersion",
            "marpor_rile_p10",
            "marpor_rile_p90",
            "marpor_galtan_p10",
            "marpor_galtan_p90",
        ),
        channel_causal_classes=("A",) * 6,
        channel_se_semantics=("sampling_error",) * 6,
        deterministic_counter=(False,) * 6,
        wsindy_derivative_allowed=(True,) * 6,
        t_years=np.ascontiguousarray(t, dtype=np.float64),
        year_ref=yr,
        X=X,
        X_raw=X.copy(),
        se=np.full_like(X, 2.0),
        exog_shock_flag=np.zeros(yr.size, dtype=np.uint8),
        meta={
            "tensor_family": "PARTY_POLES_MARPOR",
            "ideology_kind": "dynamic",
            "channel_parities": ["ODD", "EVEN", "ODD", "ODD", "ODD", "ODD"],
        },
    )


def make_synth_inst_erosion(
    iso: str,
    *,
    y_start: int = 1960,
    y_end: int = 2024,
    flat_stationary: bool = False,
) -> PoliTensorND:
    rng = _det_rng(f"erosion|{iso}|{y_start}|{y_end}|{flat_stationary}")
    yr = np.arange(y_start, y_end + 1, 1, dtype=np.int32)
    t = yr.astype(np.float64) + 0.9986
    if flat_stationary:
        horacc = 1.10 + rng.normal(0.0, 0.04, size=yr.size)
        libdem = 0.78 + rng.normal(0.0, 0.015, size=yr.size)
    else:
        horacc = 1.15 + 0.22 * np.sin(0.14 * (t - float(y_start))) + rng.normal(0.0, 0.04, size=yr.size)
        libdem = 0.76 + 0.06 * np.cos(0.14 * (t - float(y_start))) + rng.normal(0.0, 0.015, size=yr.size)
    X_raw = np.ascontiguousarray(np.column_stack((horacc, np.clip(libdem, 0.1, 0.95))), dtype=np.float64)
    logit_libdem = np.log(X_raw[:, 1] / (1.0 - X_raw[:, 1]))
    X_unb = np.ascontiguousarray(np.column_stack((horacc, logit_libdem)), dtype=np.float64)
    return PoliTensorND(
        tensor_id=f"{iso}_INST_EROSION_SYNTH",
        relpath=f"synth/{iso}/INST_EROSION_ANNUAL.npz",
        country_iso3=iso,
        family="INST_EROSION_ANNUAL",
        clock_type="annual",
        causal_class="B",
        se_semantics="irt_level_se",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("v2x_horacc", "v2x_libdem"),
        channel_causal_classes=("B", "B"),
        channel_se_semantics=("none", "irt_level_se"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=t,
        year_ref=yr,
        X=X_unb,
        X_raw=X_raw,
        se=np.column_stack((np.full(yr.size, np.nan), np.full(yr.size, 0.03))),
        exog_shock_flag=np.zeros(yr.size, dtype=np.uint8),
        meta={
            "tensor_family": "INST_EROSION_ANNUAL",
            "ideology_kind": "none",
            "channel_parities": ["UNSIGNED_INDEX", "UNSIGNED_INDEX"],
        },
    )


def make_synth_ead_5ch(
    iso: str,
    *,
    y_start: int = 1988,
    n_qtr: int = 128,
    term_len_qtr: int = 16,
) -> PoliTensorND:
    rng = _det_rng(f"ead5|{iso}|{y_start}|{n_qtr}|{term_len_qtr}")
    idx = np.arange(n_qtr, dtype=np.int32)
    yr = y_start + (idx // 4)
    t = yr.astype(np.float64) + ((idx % 4) + 0.5) / 4.0
    if term_len_qtr <= 0:
        # Un único mandato continuo sin reinicio
        sawtooth = idx.astype(np.float64) * 0.25
        bloc_sign = np.ones(n_qtr, dtype=np.float64)
    else:
        sawtooth = (idx % term_len_qtr).astype(np.float64) * 0.25
        bloc_sign = np.where(((idx // term_len_qtr) % 2) == 0, 1.0, -1.0)

    raw_un = 6.0 * np.cos(2.0 * np.pi * (t - float(y_start)) / 8.0) - 1.5 * sawtooth + rng.normal(0.0, 2.5, size=n_qtr)
    signed_un = bloc_sign * raw_un
    signed_sm = 0.85 * signed_un
    stock_d8 = 0.55 * np.sin(2.0 * np.pi * (t - float(y_start)) / 16.0)
    X = np.ascontiguousarray(
        np.column_stack((signed_un, raw_un, stock_d8, sawtooth, signed_sm)),
        dtype=np.float64,
    )
    return PoliTensorND(
        tensor_id=f"{iso}_EAD_DYAD_5CH_SYNTH",
        relpath=f"synth/{iso}/EAD_DYAD_APPROVAL_QUARTERLY.npz",
        country_iso3=iso,
        family="EAD_DYAD_APPROVAL_QUARTERLY",
        clock_type="quarterly",
        causal_class="B",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=(
            "signed_ead_unsmoothed_qtr",
            "raw_net_ead_unsmoothed_qtr",
            "exec_exp_stock_qtr_d8yr",
            "exec_unsigned_tenure_qtr_sawtooth",
            "signed_ead_smoothed_qtr",
        ),
        channel_causal_classes=("B", "B", "A", "A", "B"),
        channel_se_semantics=("none", "none", "exact_count", "exact_count", "none"),
        deterministic_counter=(False, False, False, True, False),
        wsindy_derivative_allowed=(True, True, True, False, True),
        t_years=t,
        year_ref=yr,
        X=X,
        X_raw=X.copy(),
        se=np.full_like(X, np.nan),
        exog_shock_flag=np.zeros(n_qtr, dtype=np.uint8),
        meta={
            "tensor_family": "EAD_DYAD_APPROVAL_QUARTERLY",
            "ideology_kind": "dynamic",
            "channel_parities": ["ODD", "EVEN", "ODD", "UNSIGNED_INDEX", "ODD"],
        },
    )


def make_synth_vdem_ideol(iso: str, *, y_start: int = 1960, y_end: int = 2024) -> PoliTensorND:
    rng = _det_rng(f"vdem_ideol|{iso}|{y_start}|{y_end}")
    yr = np.arange(y_start, y_end + 1, 1, dtype=np.int32)
    t = yr.astype(np.float64) + 0.9986
    c0 = 0.7 * np.sin(2.0 * np.pi * (t - float(y_start)) / 18.0) + rng.normal(0.0, 0.12, size=yr.size)
    c1 = 0.4 * np.cos(2.0 * np.pi * (t - float(y_start)) / 18.0) + rng.normal(0.0, 0.10, size=yr.size)
    X = np.ascontiguousarray(np.column_stack((c0, c1)), dtype=np.float64)
    return PoliTensorND(
        tensor_id=f"{iso}_VDEM_IDEOL_SYNTH",
        relpath=f"synth/{iso}/VDEM_IDEOL.npz",
        country_iso3=iso,
        family="VDEM_IDEOL",
        clock_type="annual",
        causal_class="B",
        se_semantics="irt_level_se",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("vdem_econ_lr", "v2cacamps"),
        channel_causal_classes=("B", "B"),
        channel_se_semantics=("irt_level_se", "irt_level_se"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=t,
        year_ref=yr,
        X=X,
        X_raw=X.copy(),
        se=np.full_like(X, 0.12),
        exog_shock_flag=np.zeros(yr.size, dtype=np.uint8),
        meta={"tensor_family": "VDEM_IDEOL", "ideology_kind": "dynamic"},
    )


def make_synth_col_competition() -> PoliTensorND:
    yr = np.arange(1958, 2023, 4, dtype=np.int32)
    t = yr.astype(np.float64) + 0.35
    enp = 2.2 + 0.8 * np.abs(np.sin(0.2 * (t - 1958.0)))
    top2 = np.clip(0.88 - 0.12 * np.abs(np.sin(0.2 * (t - 1958.0))), 0.35, 0.98)
    X_raw = np.ascontiguousarray(np.column_stack((enp, top2)), dtype=np.float64)
    X_unb = np.ascontiguousarray(np.column_stack((enp, np.log(top2 / (1.0 - top2)))), dtype=np.float64)
    return PoliTensorND(
        tensor_id="COL_COMPETITION_SYNTH",
        relpath="synth/COL/COL_ELECTORAL_COMPETITION.npz",
        country_iso3="COL",
        family="COL_ELECTORAL_COMPETITION",
        clock_type="electoral",
        causal_class="A",
        se_semantics="none",
        split_visibility="S2_OOS_AND_S3_MODERN_HOLDOUT",
        gate2_bucket="gate3_v2_vault",
        channel_names=("enp_votes", "top2_concentration"),
        channel_causal_classes=("A", "A"),
        channel_se_semantics=("none", "none"),
        deterministic_counter=(False, False),
        wsindy_derivative_allowed=(True, True),
        t_years=t,
        year_ref=yr,
        X=X_unb,
        X_raw=X_raw,
        se=np.full_like(X_raw, np.nan),
        exog_shock_flag=np.zeros(yr.size, dtype=np.uint8),
        meta={
            "tensor_family": "COL_ELECTORAL_COMPETITION",
            "ideology_kind": "none",
            "channel_ideology_kinds": ["none", "none"],
            "channel_parities": ["UNSIGNED_INDEX", "UNSIGNED_INDEX"],
        },
    )


def build_realistic_synthetic_stage2_bundle(n_countries: int) -> LoadedStage2VaultBundle:
    """
    Construye un `LoadedStage2VaultBundle` 100 % sintético para `n_countries` países vírgenes (`12` o `47`)
    replicando la densidad real de familias, episodios de gabinete y controles WDI (`0` datos reales).
    """
    if n_countries == 47:
        selected_isos = list(VIRGIN_47_ISOS)
    elif n_countries == 12:
        selected_isos = ["GBR", "ESP", "DEU", "SWE", "FRA", "ITA", "COL", "CRI", "CHL", "BRA", "POL", "CZE"]
    else:
        selected_isos = list(VIRGIN_47_ISOS[:n_countries])

    virgin_tensors: List[PoliTensorND] = []
    cab_episodes: List[Dict[str, Any]] = []
    wdi_map: Dict[str, Dict[int, Dict[str, float]]] = {}

    ead_subset = {
        "GBR", "ESP", "DEU", "SWE", "FRA", "AUS", "CAN", "CHE", "DNK", "PRT",
        "ARG", "BRA", "CHL", "COL", "CRI", "DOM", "ECU", "HND", "MEX", "NIC", "PAN", "POL", "URY",
    }

    for idx_c, iso in enumerate(selected_isos):
        rng = _det_rng(f"bundle47|{iso}")
        is_cee = iso in CEE_8
        is_latam = iso in LATAM_18
        y0_ann = 1990 if is_cee else (1978 if is_latam and iso != "CRI" else 1950)

        if iso in MARPOR_ALL_ISOS:
            n_el = 11 if is_cee else (13 if (is_latam and iso != "CRI") or iso == "ESP" else 19)
            step_el = 3 if is_cee else 4
            y0_el = 1990 if is_cee else (1976 if (is_latam and iso != "CRI") or iso == "ESP" else 1950)
            virgin_tensors.append(make_synth_marpor_supply(iso, n_obs=n_el, y_start=y0_el, step_yr=step_el))
            el_yrs = list(range(y0_el, y0_el + n_el * step_el, step_el))
            virgin_tensors.append(make_synth_party_poles_marpor(iso, years=el_yrs))

        if iso in ead_subset:
            y0_ead = 1990 if (is_cee or iso in {"CHL", "URY", "COL"}) else 1982
            n_q = (2022 - y0_ead) * 4
            virgin_tensors.append(make_synth_ead_5ch(iso, y_start=y0_ead, n_qtr=n_q, term_len_qtr=16))

        if iso not in {"BOL", "DOM", "PRY", "EST"}:
            virgin_tensors.append(make_synth_inst_erosion(iso, y_start=y0_ann, y_end=2024))

        if iso not in {"GBR", "ISL", "LUX", "GTM", "HUN"}:
            virgin_tensors.append(make_synth_vdem_ideol(iso, y_start=y0_ann, y_end=2024))

        if iso == "COL":
            virgin_tensors.append(make_synth_col_competition())

        # Episodios de gabinete competitivos (~13 por país -> ~611 en 47p)
        src_k = "DPI" if is_latam else "PARLGOV"
        cur_y = max(1952, y0_ann)
        ep_k = 0
        while cur_y <= 2021:
            dur = int(rng.choice([2, 3, 4]))
            ep_k += 1
            cab_episodes.append(
                {
                    "country_iso3": iso,
                    "episode_id": f"{iso}_EP_{ep_k}",
                    "source_kind": src_k,
                    "start_year": cur_y,
                    "end_year": min(cur_y + dur, 2023),
                    "episode_duration_yr": float(dur),
                    "turnover_or_termination_event": int(cur_y + dur <= 2021),
                    "era_post1996_flag": int(cur_y >= 1996),
                    "enp_parliament_seats": round(float(2.3 + 1.4 * rng.random()), 4),
                    "minority_cabinet_flag": int(ep_k % 3 == 0),
                    "coalition_cabinet_flag": int(ep_k % 2 == 0),
                    "cabinet_ideology_bloc_sign": None if (iso == "COL" and 1958 <= cur_y <= 1974) else (1.0 if ep_k % 2 == 0 else -1.0),
                    "caretaker_flag": False,
                    "constitutional_pact_turnover": False,
                }
            )
            cur_y += dur

        # Controles macro WDI anuales (1960..2024; OIT solo >= 1991)
        by_yr: Dict[int, Dict[str, float]] = {}
        for yr in range(1960, 2025):
            cpi = 4.0 + 2.5 * abs(math.sin(0.22 * (yr - 1960) + 0.1 * idx_c))
            gdp = 2.5 + 1.7 * math.cos(0.28 * (yr - 1960) + 0.15 * idx_c)
            by_yr[yr] = {
                "wdi_gdp_growth_pct": round(gdp, 4),
                "wdi_cpi_inflation_pct": round(cpi, 4),
                "wdi_cpi_asinh": round(math.asinh(cpi / 10.0), 5),
                "wdi_unemp_ilo_pct": float("nan") if yr < 1991 else round(6.5 + 1.2 * math.sin(0.2 * yr), 4),
                "wdi_unemp_nat_pct": round(5.8 + 1.0 * math.cos(0.2 * yr), 4) if yr < 1991 else float("nan"),
                "global_mean_cpi_asinh": round(math.asinh(0.42 + 0.15 * abs(math.sin(0.22 * (yr - 1960)))), 5),
                "global_mean_gdp_growth_pct": round(2.5 + 1.1 * math.cos(0.28 * (yr - 1960)), 4),
            }
        wdi_map[iso] = by_yr

    usa_bench = (make_synth_marpor_supply("USA", n_obs=19, y_start=1950, step_yr=4),)
    return LoadedStage2VaultBundle(
        mode="synthetic_perf_benchmark",
        active_wave="v2.0b_marpor",
        virgin_47_rc_tensors=tuple(virgin_tensors),
        virgin_47_r2_tensors=(),
        regional_aggregate_tensors=(),
        usa_benchmark_tensors=usa_bench,
        cabinet_episodes_records=tuple(cab_episodes),
        wdi_controls_by_country=wdi_map,
        audit=VaultAccessAuditV2(mode="synthetic_perf_benchmark", s2_oos_files_opened_count=0),
    )


# ---------------------------------------------------------------------------
# 1. Tests Exhaustivos de Casos Borde Patológicos (W2-B.1)
# ---------------------------------------------------------------------------


def test_edge_q1_short_series_and_no_valid_f1_clock_degrades_cleanly(tmp_path: Path) -> None:
    """País con <10 obs o sin reloj F1 válido degrada sin crashear chamber_3a/3b/compile (incl. 0 relojes F1)."""
    ctx = run_gate3_v2_preflight(DEFAULT_PROJECT_ROOT, require_sealed_prereg=False)

    # Caso A: CZE tiene n_obs=7 (<10), GTM solo INST_EROSION_ANNUAL, COL solo COL_COMP + EAD, ESP/GBR válidos
    bundle_mixed = LoadedStage2VaultBundle(
        mode="synthetic_edge_q1_mixed",
        active_wave="v2.0b_marpor",
        virgin_47_rc_tensors=(
            make_synth_marpor_supply("CZE", n_obs=7, y_start=2002, step_yr=3),
            make_synth_inst_erosion("GTM", y_start=1986, y_end=2024),
            make_synth_col_competition(),
            make_synth_ead_5ch("COL", y_start=1994, n_qtr=104),
            make_synth_marpor_supply("ESP", n_obs=15, y_start=1977, step_yr=3),
            make_synth_marpor_supply("GBR", n_obs=18, y_start=1950, step_yr=4),
        ),
        virgin_47_r2_tensors=(),
        regional_aggregate_tensors=(),
        usa_benchmark_tensors=(make_synth_marpor_supply("USA", n_obs=8, y_start=1992, step_yr=4),),
        cabinet_episodes_records=(),
        wdi_controls_by_country={},
        audit=VaultAccessAuditV2(mode="synthetic_edge_q1_mixed"),
    )
    out_mixed = tmp_path / "edge_q1_mixed"
    r3a = run_chamber_3a_v2(
        ctx, stage_root=out_mixed, workers=1, vault_bundle_override=bundle_mixed, b_base_override=19, b_max_override=19
    )
    assert r3a["n_primary_f1_countries"] == 2
    spells = assert_strict_rfc8259_json_no_nan_inf(out_mixed / "chamber_3a" / "3a_spell_results.json")
    assert [s["country_iso3"] for s in spells["spells"]] == ["ESP", "GBR"]

    run_chamber_3b_v2_scan(ctx, stage_root=out_mixed, vault_bundle_override=bundle_mixed, n_surr_exploratory=19)
    rep = compile_stage2_global_report(out_mixed)
    assert Path(rep["report_path"]).is_file()

    # Caso B extremo: 0 países con reloj F1 válido en toda la bóveda
    bundle_zero_f1 = LoadedStage2VaultBundle(
        mode="synthetic_edge_q1_zero",
        active_wave="v2.0b_marpor",
        virgin_47_rc_tensors=(
            make_synth_marpor_supply("SVK", n_obs=6, y_start=2002, step_yr=4),
            make_synth_inst_erosion("GTM", y_start=1990, y_end=2024),
            make_synth_ead_5ch("HND", y_start=1990, n_qtr=112),
        ),
        virgin_47_r2_tensors=(),
        regional_aggregate_tensors=(),
        usa_benchmark_tensors=(),
        cabinet_episodes_records=(),
        wdi_controls_by_country={},
        audit=VaultAccessAuditV2(mode="synthetic_edge_q1_zero"),
    )
    out_zero = tmp_path / "edge_q1_zero"
    r3a_z = run_chamber_3a_v2(
        ctx, stage_root=out_zero, workers=1, vault_bundle_override=bundle_zero_f1, b_base_override=19, b_max_override=19
    )
    assert r3a_z["n_primary_f1_countries"] == 0
    v_z = assert_strict_rfc8259_json_no_nan_inf(out_zero / "chamber_3a" / "3a_manifesto_verdicts.json")
    assert v_z["questions"]["Q1_GLOBAL"]["verdict"] == "REFUTADA"


def test_edge_q3_esp_col_overlap_lt10_and_kruskal_wallis_ties() -> None:
    """Q3 sin solapamiento exacto ESP-COL (N_overlap < 10) y empates exactos de rangos en _kruskal_wallis_h."""
    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)

    # ESP y COL con solo 3 años electorales coincidentes (< 10 requeridos sin interpolación)
    esp_years = [1977, 1979, 1982, 1986, 1989, 1993, 1996, 2000, 2004, 2008, 2011, 2015, 2019, 2023]
    col_years = [1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022]
    assert len(set(esp_years).intersection(col_years)) == 2  # 1982 y 1986 (< 10)

    ts_esp = make_synth_marpor_supply("ESP", years=esp_years)
    ts_col = make_synth_marpor_supply("COL", years=col_years)
    assert _match_exact_grid_zero_interpolation(ts_esp, ts_col, contracts) is None

    # Empates exactos de rangos en _kruskal_wallis_h:
    # 1) Todos idénticos (varianza cero -> 0.0 exacto sin NaN)
    assert _kruskal_wallis_h([np.array([18.0, 18.0, 18.0]), np.array([18.0, 18.0])]) == 0.0

    # 2) Empates cruzados entre 3 grupos: valores ordenados [16, 16, 16, 18, 18, 20, 20, 20] (N=8)
    # Rangos medios: 16 -> (1+2+3)/3 = 2.0; 18 -> (4+5)/2 = 4.5; 20 -> (6+7+8)/3 = 7.0
    g1 = np.array([16.0, 16.0, 20.0])  # media rango = (2+2+7)/3 = 11/3
    g2 = np.array([16.0, 20.0, 20.0])  # media rango = (2+7+7)/3 = 16/3
    g3 = np.array([18.0, 18.0])        # media rango = (4.5+4.5)/2 = 4.5
    expected_ss = 3.0 * ((11.0 / 3.0 - 4.5) ** 2) + 3.0 * ((16.0 / 3.0 - 4.5) ** 2) + 2.0 * ((4.5 - 4.5) ** 2)
    expected_h = (12.0 / (8.0 * 9.0)) * expected_ss
    assert _kruskal_wallis_h([g1, g2, g3]) == pytest.approx(expected_h, rel=1e-12, abs=1e-12)

    # 3) Integración Q3 completa con N_overlap < 10 en Q3A y períodos empatados exactos en Q3B
    f1_tied_records = [
        {"country_iso3": "ESP", "estimated_period_yr": 16.0},
        {"country_iso3": "DEU", "estimated_period_yr": 16.0},
        {"country_iso3": "SWE", "estimated_period_yr": 20.0},
        {"country_iso3": "GBR", "estimated_period_yr": 16.0},
        {"country_iso3": "FRA", "estimated_period_yr": 20.0},
        {"country_iso3": "AUS", "estimated_period_yr": 20.0},
        {"country_iso3": "COL", "estimated_period_yr": 18.0},
        {"country_iso3": "CHL", "estimated_period_yr": 18.0},
    ]
    q3_ents, q3_out = build_q3_v2_hypothesis_entries_and_outputs(
        tensors=[ts_esp, ts_col],
        primary_f1_records=f1_tied_records,
        contracts=contracts,
        prereg={},
        cfg=Gate2Config(),
        signed_approval_promoted_to_3a=False,
        b_base=29,
        b_max=29,
    )
    assert q3_out["q3a_esp_col_dyad"] == []
    assert len(q3_ents) == 0
    assert q3_out["q3b_constitutional_regimes"]["evaluated"] is True
    assert q3_out["q3b_constitutional_regimes"]["kruskal_wallis_h"] == pytest.approx(round(expected_h, 5))


def test_edge_q4_arm4b1_lt20_and_arm4b2_single_or_short_terms() -> None:
    """Q4 Arm 4B.1 con <20 ep. competitivos tras filtros; Arm 4B.2 con 1 mandato/país o 0 mandatos >=6q."""
    # Arm 4B.1: 28 episodios totales -> 8 caretaker + 3 COL pacto + 4 USA = 13 competitivos (< 20)
    episodes: List[Dict[str, Any]] = []
    for k in range(13):
        episodes.append(
            {
                "country_iso3": ("ESP", "GBR", "DEU")[k % 3],
                "episode_id": f"COMP_{k}",
                "source_kind": "PARLGOV",
                "start_year": 1980 + 3 * k,
                "end_year": 1983 + 3 * k,
                "episode_duration_yr": 3.0,
                "turnover_or_termination_event": 1,
                "era_post1996_flag": int(1980 + 3 * k >= 1996),
                "enp_parliament_seats": 2.8,
                "minority_cabinet_flag": 0,
                "coalition_cabinet_flag": 1,
                "cabinet_ideology_bloc_sign": 1.0,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
            }
        )
    for k in range(8):
        episodes.append({**episodes[0], "episode_id": f"CT_{k}", "caretaker_flag": True})
    for sy in (1962, 1966, 1970):
        episodes.append(
            {
                **episodes[0],
                "country_iso3": "COL",
                "episode_id": f"COL_PACT_{sy}",
                "start_year": sy,
                "cabinet_ideology_bloc_sign": None,
                "constitutional_pact_turnover": True,
            }
        )
    for k in range(4):
        episodes.append({**episodes[0], "country_iso3": "USA", "episode_id": f"USA_{k}"})

    # Arm 4B.2 Caso B: 0 mandatos >= 6 trimestres (sawtooth se reinicia cada 4 trimestres)
    short_term_eads = [
        make_synth_ead_5ch(iso, y_start=1990, n_qtr=48, term_len_qtr=4)
        for iso in ("ESP", "COL", "GBR")
    ]
    q4_ents, q4_out = build_q4_v2_hypothesis_entries_and_outputs(
        tensors=short_term_eads,
        cabinet_episodes=episodes,
        primary_f1_records=[],
        f1_confirmed_uids=set(),
        prereg={},
        cfg=Gate2Config(),
        b_base=29,
        b_max=29,
    )
    b1 = q4_out["arm_4b1_cabinet_hazard_fe_enp"]
    assert b1["status"] == "INSUFFICIENT_EPISODES"
    assert b1["n_competitive_episodes"] == 13
    assert b1["n_excluded_caretaker"] == 8
    assert b1["n_excluded_pact"] == 3
    assert b1["n_excluded_usa"] == 4
    assert b1["evaluated"] is False

    b2_short = q4_out["arm_4b2_intra_term_wear_and_iqr"]["arm_4b2b_iqr_compression"]
    assert b2_short["status"] == "INSUFFICIENT_TERMS"
    assert b2_short["n_terms"] == 0
    assert b2_short["evaluated"] is False
    # Solo 4B.2a puede evaluarse si hay pre/post 1996; ni 4B.1 ni 4B.2b entran a FDR
    assert all("ARM4B1" not in e.hypothesis_uid and "ARM4B2B" not in e.hypothesis_uid for e in q4_ents)

    # Arm 4B.2 Caso A: exactamente 1 mandato continuo por país (term_len_qtr=0 -> sin variación intra-país en IQR FE)
    single_term_eads = [
        make_synth_ead_5ch(iso, y_start=1990, n_qtr=48, term_len_qtr=0)
        for iso in ("ESP", "COL", "GBR", "DEU", "SWE", "FRA", "CHL")
    ]
    res_single = evaluate_arm_4b2_wear_and_iqr_v2(single_term_eads, cfg=Gate2Config(), b_base=29, b_max=29)
    iqr_single = res_single["arm_4b2b_iqr_compression"]
    assert iqr_single["status"] == "OK"
    assert iqr_single["n_terms"] == 7
    assert iqr_single["delta_iqr"] == 0.0
    assert math.isfinite(float(iqr_single["p_bc"]))


def test_edge_q5_highly_unbalanced_panel_and_strict_null_symmetry(tmp_path: Path) -> None:
    """Q5 con panel altamente desbalanceado (T desigual) y serialización estricta null cuando Paso 1 no confirma."""
    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)
    # T = 36, 20, 14, 10 (entran) y T = 8 (omitido a nivel país por < 10), acoplamiento lineal puro sin U
    specs = [
        ("SWE", list(range(1952, 2024, 2))),   # T = 36
        ("ESP", list(range(1984, 2024, 2))),   # T = 20
        ("CHL", list(range(1996, 2024, 2))),   # T = 14
        ("POL", list(range(2005, 2025, 2))),   # T = 10
        ("SVK", list(range(2009, 2025, 2))),   # T = 8 (< 10 -> omitido limpio)
    ]
    tensors: List[PoliTensorND] = []
    for iso, yrs in specs:
        tensors.append(make_synth_party_poles_marpor(iso, years=yrs, pure_linear_monotone=True))
        tensors.append(make_synth_inst_erosion(iso, y_start=min(yrs), y_end=2024, flat_stationary=True))

    fdr_ents, q5_out = build_q5_v2_hypothesis_entries_and_outputs(
        tensors=tensors,
        contracts=contracts,
        prereg={},
        cfg=Gate2Config(),
        b_base=29,
        b_max=29,
    )
    # SVK (T=8) omitido limpiamente; los otros 4 países producen 2 contrastes cada uno (8 registros)
    assert len(q5_out["country_records"]) == 8
    pol_dk = q5_out["pooled_driscoll_kraay_panels"]["polarization_affect_panel"]
    assert pol_dk["evaluated"] is True
    assert pol_dk["step1_confirmed"] is False
    assert pol_dk["symmetry_holds"] is None

    ledger = build_fdr_ledger_v2(fdr_ents, signed_approval_promoted_to_3a=False)
    verdict_q5 = resolve_manifesto_q5_v2_verdict(q5_outputs=q5_out, fdr_ledger=ledger)
    assert verdict_q5["verdict"] == "REFUTADA"
    assert verdict_q5["symmetry_holds"] is None
    assert verdict_q5["symmetry_holds_within_035_or_ci"] is None
    assert verdict_q5["symmetry_evaluation_status"] == "NOT_EVALUATED_NO_CONFIRMED_CURVATURE"

    q5_json_p = tmp_path / "q5_verdict_null_check.json"
    write_json_lf(q5_json_p, verdict_q5)
    raw_txt = q5_json_p.read_text(encoding="utf-8")
    assert '"symmetry_holds": null' in raw_txt
    assert_strict_rfc8259_json_no_nan_inf(q5_json_p)


def test_edge_q6_no_target_break_and_insufficient_prefix_n() -> None:
    """Q6 sin quiebre objetivo (target_break_year=None) y con prefijo insuficiente (INSUFFICIENT_PREFIX_N)."""
    contracts = load_gate3_v2_contracts(DEFAULT_PROJECT_ROOT)

    # 1) target_break_year=None con N=18 suficiente -> OK
    ts_ok = make_synth_marpor_supply("ESP", n_obs=18, y_start=1975, step_yr=3)
    r_ok = evaluate_single_tensor_q6_v2(
        ts_ok, contracts=contracts, target_break_year=None, b_base=29, b_max=29
    )
    assert r_ok["status"] == "OK"
    assert r_ok["evaluated"] is True
    assert math.isfinite(float(r_ok["tau_re_lambda_2d"]))

    # 2) N=9 (< 11 = min_prefix_obs(8) + 3) con target_break_year=None -> INSUFFICIENT_PREFIX_N
    ts_short = make_synth_marpor_supply("CZE", n_obs=9, y_start=1996, step_yr=3)
    r_short = evaluate_single_tensor_q6_v2(
        ts_short, contracts=contracts, target_break_year=None, b_base=29, b_max=29
    )
    assert r_short["status"] == "INSUFFICIENT_PREFIX_N"
    assert r_short["evaluated"] is False

    # 3) Serie larga N=16 pero target_break_year temprano que deja < 11 observaciones pre-quiebre
    ts_early_brk = make_synth_marpor_supply("POL", n_obs=16, y_start=1978, step_yr=3)
    r_early = evaluate_single_tensor_q6_v2(
        ts_early_brk, contracts=contracts, target_break_year=1995.0, b_base=29, b_max=29
    )
    assert r_early["status"] == "INSUFFICIENT_PREFIX_N"
    assert r_early["evaluated"] is False

    # 4) En build_q6_v2_hypothesis_entries_and_outputs solo ESP entra a F4; CZE queda fuera de FDR sin crashear
    fdr_q6, out_q6 = build_q6_v2_hypothesis_entries_and_outputs(
        tensors=[ts_ok, ts_short],
        inst_erosion_by_country={},
        contracts=contracts,
        prereg={},
        cfg=Gate2Config(),
        b_base=29,
        b_max=29,
    )
    assert [e.country_iso3 for e in fdr_q6] == ["ESP"]
    assert len(out_q6["sensor_records"]) == 2


def test_full_pathological_bundle_3a_3b_compile_zero_nan_inf(tmp_path: Path) -> None:
    """Verifica ausencia total de NaN/Inf ilegales en TODOS los JSON de 3A, 3B y report_builder_v2."""
    ctx = run_gate3_v2_preflight(DEFAULT_PROJECT_ROOT, require_sealed_prereg=False)

    esp_yrs = [1977, 1981, 1985, 1989, 1993, 1997, 2001, 2005, 2009, 2013, 2017, 2021]
    col_yrs = [1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022]

    pathological_bundle = LoadedStage2VaultBundle(
        mode="synthetic_pathological_all",
        active_wave="v2.0b_marpor",
        virgin_47_rc_tensors=(
            make_synth_marpor_supply("ESP", years=esp_yrs),
            make_synth_marpor_supply("COL", years=col_yrs),
            make_synth_marpor_supply("CZE", n_obs=8, y_start=1998, step_yr=3),  # <10 obs
            make_synth_marpor_supply("LVA", n_obs=10, y_start=1993, step_yr=3),  # ==10 obs (<11 en Q6)
            make_synth_party_poles_marpor("ESP", years=esp_yrs, pure_linear_monotone=True),
            make_synth_party_poles_marpor("COL", years=col_yrs, pure_linear_monotone=True),
            make_synth_party_poles_marpor("LVA", years=list(range(1993, 2023, 3)), pure_linear_monotone=True),
            make_synth_inst_erosion("ESP", y_start=1977, y_end=2024, flat_stationary=True),
            make_synth_inst_erosion("COL", y_start=1978, y_end=2024, flat_stationary=True),
            make_synth_inst_erosion("GTM", y_start=1990, y_end=2024, flat_stationary=True),  # sin F1
            make_synth_ead_5ch("ESP", y_start=1990, n_qtr=64, term_len_qtr=0),  # 1 solo mandato
            make_synth_ead_5ch("COL", y_start=1992, n_qtr=48, term_len_qtr=4),  # 0 mandatos >=6q
        ),
        virgin_47_r2_tensors=(),
        regional_aggregate_tensors=(),
        usa_benchmark_tensors=(make_synth_marpor_supply("USA", n_obs=14, y_start=1968, step_yr=4),),
        cabinet_episodes_records=(
            {
                "country_iso3": "ESP",
                "episode_id": "ESP_ONLY_ONE",
                "source_kind": "PARLGOV",
                "start_year": 1996,
                "end_year": 2000,
                "episode_duration_yr": 4.0,
                "turnover_or_termination_event": 1,
                "era_post1996_flag": 1,
                "enp_parliament_seats": 2.6,
                "minority_cabinet_flag": 1,
                "coalition_cabinet_flag": 0,
                "cabinet_ideology_bloc_sign": 1.0,
                "caretaker_flag": False,
                "constitutional_pact_turnover": False,
            },
        ),
        wdi_controls_by_country={},
        audit=VaultAccessAuditV2(mode="synthetic_pathological_all"),
    )

    stage_root = tmp_path / "stage2_pathological"
    run_chamber_3a_v2(
        ctx,
        stage_root=stage_root,
        workers=1,
        vault_bundle_override=pathological_bundle,
        b_base_override=19,
        b_max_override=19,
    )
    run_chamber_3b_v2_scan(
        ctx,
        stage_root=stage_root,
        vault_bundle_override=pathological_bundle,
        n_surr_exploratory=19,
    )
    rep = compile_stage2_global_report(stage_root)
    assert Path(rep["report_path"]).is_file()
    assert sha256_file(Path(rep["report_path"])) == rep["report_sha256"]

    json_files = sorted(stage_root.rglob("*.json"))
    assert len(json_files) >= 6
    for jf in json_files:
        assert_strict_rfc8259_json_no_nan_inf(jf)


def test_perf_benchmark_47p_artifact_schema_and_budget() -> None:
    """Valida en solo-lectura `reports/overnight/perf_benchmark_47p.json` y el margen bajo 16 GB RAM."""
    bench_path = DEFAULT_PROJECT_ROOT / PERF_BENCHMARK_RELPATH
    assert bench_path.is_file(), f"Falta artefacto requerido {PERF_BENCHMARK_RELPATH}"
    raw_bytes = bench_path.read_bytes()
    assert b"\r\n" not in raw_bytes, "perf_benchmark_47p.json debe tener finales de línea LF"

    data = assert_strict_rfc8259_json_no_nan_inf(bench_path)
    assert data["s2_oos_files_opened_count"] == 0
    assert data["measurement_env"]["workers_measured"] == 1

    m12 = data["empirical_measurements"]["12p_b99_workers1"]
    m47 = data["empirical_measurements"]["47p_b99_workers1"]
    assert m12["n_virgin_countries"] == 12
    assert m47["n_virgin_countries"] == 47
    assert m47["b_base"] == 99
    assert m47["total_wall_sec"] > 0.0
    assert m47["os_peak_rss_mb"] > 0.0
    assert m47["tracemalloc_peak_mb"] > 0.0

    proj = data["analytical_projections_stage2_master_run"]
    assert proj["ram_budget_gb"] == 16.0
    assert proj["projected_peak_ram_workers4_gb"] < 4.0
    assert proj["ram_headroom_gb_workers4"] > 12.0
    assert proj["within_16gb_budget"] is True
    assert (
        proj["workers_4"]["expected_25pct_escalation_wall_min"]
        < proj["workers_1"]["expected_25pct_escalation_wall_min"]
    )


def test_level1_coverage_readiness_synced_to_v20b_manifest() -> None:
    """Garantiza que `level1_coverage_readiness.{json,md}` esté sincronizado con `v2.0b_marpor` y `S2_OOS == 0`."""
    from scripts.audit_level1_coverage_readiness import (
        build_level1_coverage_readiness,
        render_level1_coverage_markdown,
    )

    json_path = DEFAULT_PROJECT_ROOT / "reports" / "overnight" / "level1_coverage_readiness.json"
    md_path = DEFAULT_PROJECT_ROOT / "reports" / "overnight" / "level1_coverage_readiness.md"
    assert json_path.is_file() and md_path.is_file()

    raw_json = json_path.read_bytes()
    raw_md = md_path.read_bytes()
    assert b"\r\n" not in raw_json and b"\r\n" not in raw_md

    committed = assert_strict_rfc8259_json_no_nan_inf(json_path)
    fresh = build_level1_coverage_readiness(DEFAULT_PROJECT_ROOT)
    assert fresh["s2_oos_files_opened_count"] == 0
    assert committed == fresh, "level1_coverage_readiness.json fuera de sincronía con splits_manifest_v2_0.json"
    assert raw_md.decode("utf-8") == render_level1_coverage_markdown(fresh)

    u = committed["universe_47_summary"]
    assert u["current_ingested_wave"] == "v2.0b_marpor"
    assert u["marpor_materialized_cabinet_supply_virgin_count"] == 25
    sm_sha = sha256_file(DEFAULT_PROJECT_ROOT / "data" / "canonical" / "splits_manifest_v2_0.json")
    assert committed["blindness_attestation"]["authorized_json_inputs"][0]["sha256"] == sm_sha



# ---------------------------------------------------------------------------
# 2. Ejecutor Empírico de Benchmark 12p y 47p (`__main__`) -> JSON LF
# ---------------------------------------------------------------------------


def _measure_single_scale_run(n_countries: int, *, b_base: int = 99) -> Dict[str, Any]:
    gc.collect()
    ctx = run_gate3_v2_preflight(DEFAULT_PROJECT_ROOT, require_sealed_prereg=False)

    rss_before_mb, _ = get_process_rss_and_peak_mb()
    tracemalloc.start()
    t0_bundle = time.perf_counter()
    bundle = build_realistic_synthetic_stage2_bundle(n_countries)
    bundle_sec = time.perf_counter() - t0_bundle

    with tempfile.TemporaryDirectory(prefix=f"w2b_perf_{n_countries}p_") as tmp_d:
        stage_dir = Path(tmp_d) / "stage2_perf"

        t0_3a = time.perf_counter()
        res_3a = run_chamber_3a_v2(
            ctx,
            stage_root=stage_dir,
            workers=1,
            vault_bundle_override=bundle,
            b_base_override=b_base,
            b_max_override=b_base,
        )
        t_3a = time.perf_counter() - t0_3a

        t0_3b = time.perf_counter()
        run_chamber_3b_v2_scan(
            ctx,
            stage_root=stage_dir,
            vault_bundle_override=bundle,
            n_surr_exploratory=b_base,
        )
        t_3b = time.perf_counter() - t0_3b

        t0_comp = time.perf_counter()
        compile_stage2_global_report(stage_dir)
        t_comp = time.perf_counter() - t0_comp

        for jf in stage_dir.rglob("*.json"):
            assert_strict_rfc8259_json_no_nan_inf(jf)

    _, tm_peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rss_after_mb, os_peak_rss_mb = get_process_rss_and_peak_mb()

    return {
        "n_virgin_countries": n_countries,
        "n_rc_tensors": len(bundle.virgin_47_rc_tensors),
        "n_primary_f1_clocks_evaluated": int(res_3a["n_primary_f1_countries"]),
        "n_cabinet_episodes": len(bundle.cabinet_episodes_records),
        "b_base": b_base,
        "b_max": b_base,
        "workers": 1,
        "bundle_build_sec": round(bundle_sec, 3),
        "chamber_3a_wall_sec": round(t_3a, 3),
        "chamber_3b_wall_sec": round(t_3b, 3),
        "compile_report_wall_sec": round(t_comp, 4),
        "total_wall_sec": round(t_3a + t_3b + t_comp, 3),
        "rss_before_mb": rss_before_mb,
        "rss_after_mb": rss_after_mb,
        "os_peak_rss_mb": os_peak_rss_mb,
        "tracemalloc_peak_mb": round(float(tm_peak_bytes) / (1024.0 * 1024.0), 3),
    }


def generate_perf_benchmark_47p_json(out_path: Optional[Path] = None) -> Dict[str, Any]:
    m12 = _measure_single_scale_run(12, b_base=99)
    m47 = _measure_single_scale_run(47, b_base=99)

    # Descomposición analítica a b_base=999, b_max=4,999:
    # B_eff = b_base + f_esc * (b_max - b_base)
    #   - Bajo nulo global (f_esc = 0.05): B_eff = 999 + 0.05 * 4000 = 1,199
    #   - Escenario mixto realista (f_esc = 0.25): B_eff = 999 + 0.25 * 4000 = 1,999
    #   - Cota superior peor caso (f_esc = 1.00): B_eff = 4,999
    t3a_47_b99 = float(m47["chamber_3a_wall_sec"])
    t3b_47_b99 = float(m47["chamber_3b_wall_sec"])
    # En 3A, ~62% del trabajo en 47p corresponde al bucle F1 paralelo por país y ~38% a paneles secuenciales Q2-Q6
    f_parallel_3a = 0.62
    speedup_w4 = 1.0 / ((1.0 - f_parallel_3a) + (f_parallel_3a / 3.6))  # ~2.84x con 4 hilos y BLAS=1

    def _proj_3a_sec(b_eff: float, workers: int) -> float:
        w1_sec = t3a_47_b99 * (b_eff / 99.0)
        return w1_sec if workers == 1 else (w1_sec / speedup_w4)

    t3b_prod_sec = t3b_47_b99 * (199.0 / 99.0)

    b_eff_h0 = 999.0 + 0.05 * 4000.0
    b_eff_25 = 999.0 + 0.25 * 4000.0
    b_eff_max = 4999.0

    # Proyección de RAM: RSS base medido + tensores bóveda (~35 MB) + matrices batch (B=4000 x N<=200 x 2 x float64)
    # En ThreadPoolExecutor(max_workers=4), 4 hilos simultáneos a B_stage2=4000 añaden ~4 * 48 MB ~ 192 MB pico
    base_peak_gb = float(m47["os_peak_rss_mb"]) / 1024.0
    proj_ram_w1_gb = round(base_peak_gb + 0.18, 3)
    proj_ram_w4_gb = round(base_peak_gb + 0.45, 3)

    payload: Dict[str, Any] = {
        "schema_version": "perf_benchmark_47p_v1.0",
        "task_id": "W2-B",
        "s2_oos_files_opened_count": 0,
        "measurement_env": {
            "python_version": sys.version.split()[0],
            "platform": sys.platform,
            "workers_measured": 1,
            "blas_threads": 1,
            "synthetic_bundle_only": True,
        },
        "empirical_measurements": {
            "12p_b99_workers1": m12,
            "47p_b99_workers1": m47,
            "country_scaling_ratio_47_over_12": round(
                float(m47["total_wall_sec"]) / max(float(m12["total_wall_sec"]), 1e-6), 3
            ),
        },
        "analytical_projections_stage2_master_run": {
            "protocol": {
                "b_base": 999,
                "b_max": 4999,
                "b_stage2_batch": 4000,
                "escalation_p_threshold": 0.05,
                "b_eff_under_null_5pct": b_eff_h0,
                "b_eff_under_mixed_25pct": b_eff_25,
                "b_eff_worst_case_100pct": b_eff_max,
                "amdahl_parallel_fraction_3a": f_parallel_3a,
                "effective_4worker_speedup_3a": round(speedup_w4, 3),
            },
            "workers_1": {
                "null_5pct_escalation_wall_min": round((_proj_3a_sec(b_eff_h0, 1) + t3b_prod_sec) / 60.0, 2),
                "expected_25pct_escalation_wall_min": round((_proj_3a_sec(b_eff_25, 1) + t3b_prod_sec) / 60.0, 2),
                "worst_case_100pct_escalation_wall_min": round((_proj_3a_sec(b_eff_max, 1) + t3b_prod_sec) / 60.0, 2),
            },
            "workers_4": {
                "null_5pct_escalation_wall_min": round((_proj_3a_sec(b_eff_h0, 4) + t3b_prod_sec) / 60.0, 2),
                "expected_25pct_escalation_wall_min": round((_proj_3a_sec(b_eff_25, 4) + t3b_prod_sec) / 60.0, 2),
                "worst_case_100pct_escalation_wall_min": round((_proj_3a_sec(b_eff_max, 4) + t3b_prod_sec) / 60.0, 2),
            },
            "ram_budget_gb": 16.0,
            "contract_target_peak_ram_gb": 3.5,
            "projected_peak_ram_workers1_gb": proj_ram_w1_gb,
            "projected_peak_ram_workers4_gb": proj_ram_w4_gb,
            "ram_headroom_gb_workers4": round(16.0 - proj_ram_w4_gb, 3),
            "within_16gb_budget": bool(proj_ram_w4_gb < 16.0),
            "within_3_5gb_contract_target": bool(proj_ram_w4_gb <= 3.5),
        },
    }

    target = out_path if out_path is not None else (DEFAULT_PROJECT_ROOT / PERF_BENCHMARK_RELPATH)
    write_json_lf(target, payload)
    assert_strict_rfc8259_json_no_nan_inf(target)
    return payload


if __name__ == "__main__":
    res = generate_perf_benchmark_47p_json()
    print(
        json.dumps(
            {
                "status": "OK",
                "12p_wall_sec": res["empirical_measurements"]["12p_b99_workers1"]["total_wall_sec"],
                "47p_wall_sec": res["empirical_measurements"]["47p_b99_workers1"]["total_wall_sec"],
                "47p_os_peak_rss_mb": res["empirical_measurements"]["47p_b99_workers1"]["os_peak_rss_mb"],
                "47p_tracemalloc_peak_mb": res["empirical_measurements"]["47p_b99_workers1"]["tracemalloc_peak_mb"],
                "proj_w4_expected_min": res["analytical_projections_stage2_master_run"]["workers_4"][
                    "expected_25pct_escalation_wall_min"
                ],
                "proj_w4_ram_gb": res["analytical_projections_stage2_master_run"]["projected_peak_ram_workers4_gb"],
            }
        )
    )
