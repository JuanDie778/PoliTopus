"""Resolvedor unificado y estrictamente causal de signo ideológico de bloque (`Gate 1 v2.0`).

Cascada jerárquica y Regla Anti-Tony-Blair (`PLIEGO_GATE1_V2_0_GLOBAL.md` §3.1):
  0. Guardas duras obligatorias:
     - `COL` durante el Frente Nacional (`1958-08-07` .. `1974-08-07`): `bloc_sign = None`, `ideology_kind = "none"`.
     - `GBR <= 1944`: `bloc_sign = None`, `ideology_kind = "none"`.
     - `USA <= 1932`: `bloc_sign = None`, `ideology_kind = "none"`.
  1. Prioridad 1 (`Tipo A`): `MARPOR` `tanh(R_cab(t_e <= t) / 25.0)` (`0 <= t - t_e <= 6.0` yr).
     Cualquier intento de enlazar un manifiesto futuro (`t_e > t`) lanza `LookAheadViolationError`.
  2. Prioridad 2 (`Tipo A`): `DPI2023.csv` `execrlc in {-1.0, 0.0, +1.0}` (`1975–2023`).
  3. Prioridad 3 (`Tipo B`): `V-Party` dinámico `tanh(v2pariglef_cab(t_e <= t) / 1.5)` usando
     `v2pagovsup in {0, 1}`, estampando `bloc_sign_source = "vparty_irt"` y degradando
     `channel_causal_class` a `"B"`.
  4. Respaldos documentados únicamente para ventanas `1945–1974` donde faltan `MARPOR`, `DPI` y `V-Party`:
     - `USA >= 1933`: calendario ejecutivo constitucional `exec_calendar` (`Tipo A`).
     - `ParlGov` post-1945 (`1945 <= year <= 1974`) mientras `MARPOR` está offline (`v2.0a_open`):
       familia partidista ponderada por escaños degradada explícitamente a `Tipo B`
       (`bloc_sign_source = "parlgov_family_pre1975_offline_fallback"`), reemplazada al 100 %
       por Prioridad 1 en cuanto se deposite `MPDataset_MPDS*.csv`.
"""

from __future__ import annotations

import datetime as dt_mod
import math
from dataclasses import dataclass
from typing import Optional, Sequence, Tuple, Union

import numpy as np

from etl.core.timeaxis import date_to_fractional_year

COL_FN_START_DATE = dt_mod.date(1958, 8, 7)
COL_FN_END_DATE = dt_mod.date(1974, 8, 7)
COL_FN_START_T = date_to_fractional_year(COL_FN_START_DATE)
COL_FN_END_T = date_to_fractional_year(COL_FN_END_DATE)

MARPOR_TANH_SCALE = 25.0
VPARTY_TANH_SCALE = 1.5
MAX_MANIFESTO_STALENESS_YR = 6.0


class LookAheadViolationError(ValueError):
    """Violación de causalidad estricta: intento de usar manifiesto/elección posterior a t_eval."""


class AntiTonyBlairViolationError(ValueError):
    """Violación de la Regla Anti-Tony-Blair (COL Frente Nacional 1958–1974, GBR <= 1944, USA <= 1932)."""


@dataclass(frozen=True)
class BlocSignResolution:
    bloc_sign: Optional[float]
    bloc_sign_source: str
    channel_causal_class: str  # "A" | "B"
    ideology_kind: str  # "dynamic" | "none"
    guard_triggered: Optional[str] = None
    raw_score: Optional[float] = None
    source_t_years: Optional[float] = None


def _to_t_and_year(
    t_or_date: Union[float, int, dt_mod.date, dt_mod.datetime],
    year_ref: Optional[int] = None,
) -> Tuple[float, int]:
    if isinstance(t_or_date, dt_mod.datetime):
        d = t_or_date.date()
        t_val = date_to_fractional_year(d)
        yr = int(year_ref) if year_ref is not None else int(d.year)
        return float(t_val), yr
    if isinstance(t_or_date, dt_mod.date):
        t_val = date_to_fractional_year(t_or_date)
        yr = int(year_ref) if year_ref is not None else int(t_or_date.year)
        return float(t_val), yr
    t_val = float(t_or_date)
    yr = int(year_ref) if year_ref is not None else int(math.floor(t_val))
    return t_val, yr


def is_col_frente_nacional(
    t_or_date: Union[float, int, dt_mod.date, dt_mod.datetime],
    *,
    year_ref: Optional[int] = None,
) -> bool:
    if isinstance(t_or_date, dt_mod.datetime):
        d = t_or_date.date()
        return COL_FN_START_DATE <= d <= COL_FN_END_DATE
    if isinstance(t_or_date, dt_mod.date):
        return COL_FN_START_DATE <= t_or_date <= COL_FN_END_DATE
    t_val, _ = _to_t_and_year(t_or_date, year_ref=year_ref)
    return (COL_FN_START_T - 1e-6) <= t_val <= (COL_FN_END_T + 1e-6)


def is_gbr_pre_1945(
    t_or_date: Union[float, int, dt_mod.date, dt_mod.datetime],
    *,
    year_ref: Optional[int] = None,
) -> bool:
    t_val, yr = _to_t_and_year(t_or_date, year_ref=year_ref)
    return yr <= 1944 or t_val < 1945.0


def is_usa_pre_1933(
    t_or_date: Union[float, int, dt_mod.date, dt_mod.datetime],
    *,
    year_ref: Optional[int] = None,
) -> bool:
    t_val, yr = _to_t_and_year(t_or_date, year_ref=year_ref)
    return yr <= 1932 or t_val < 1933.0


def resolve_dynamic_bloc_sign(
    country_iso3: str,
    t_eval: Union[float, int, dt_mod.date, dt_mod.datetime],
    *,
    year_ref: Optional[int] = None,
    marpor_cab_rile: Optional[float] = None,
    marpor_manifesto_t: Optional[float] = None,
    dpi_execrlc: Optional[float] = None,
    vparty_cab_lr: Optional[float] = None,
    vparty_election_t: Optional[float] = None,
    usa_post1933_sign: Optional[float] = None,
    pre1975_parlgov_family_sign: Optional[float] = None,
    max_staleness_yr: float = MAX_MANIFESTO_STALENESS_YR,
) -> BlocSignResolution:
    """
    Resuelve de forma unificada y estrictamente causal el signo ideológico de bloque `I_bloc(t) in [-1, +1]`.
    """
    iso = str(country_iso3).strip().upper()
    t_val, yr = _to_t_and_year(t_eval, year_ref=year_ref)

    # 0. Guardas duras obligatorias Anti-Tony-Blair (prevalecen sobre cualquier fuente)
    if iso == "COL" and is_col_frente_nacional(t_eval, year_ref=yr):
        return BlocSignResolution(
            bloc_sign=None,
            bloc_sign_source="blocked_anti_blair_col_frente_nacional",
            channel_causal_class="A",
            ideology_kind="none",
            guard_triggered="COL_FRENTE_NACIONAL_1958_1974",
        )
    if iso == "GBR" and is_gbr_pre_1945(t_eval, year_ref=yr):
        return BlocSignResolution(
            bloc_sign=None,
            bloc_sign_source="blocked_anti_blair_gbr_pre1945",
            channel_causal_class="A",
            ideology_kind="none",
            guard_triggered="GBR_PRE_1945",
        )
    if iso == "USA" and is_usa_pre_1933(t_eval, year_ref=yr):
        return BlocSignResolution(
            bloc_sign=None,
            bloc_sign_source="blocked_anti_blair_usa_pre1933",
            channel_causal_class="A",
            ideology_kind="none",
            guard_triggered="USA_PRE_1933",
        )

    # 1. Prioridad 1 (Tipo A): MARPOR tanh(R_cab(t_e <= t) / 25.0)
    if marpor_cab_rile is not None and math.isfinite(float(marpor_cab_rile)):
        if marpor_manifesto_t is not None and math.isfinite(float(marpor_manifesto_t)):
            dt_m = float(t_val) - float(marpor_manifesto_t)
            if dt_m < -1e-6:
                raise LookAheadViolationError(
                    f"Fuga look-ahead MARPOR en {iso}: t_manifesto={marpor_manifesto_t:.4f} > t_eval={t_val:.4f}."
                )
            if dt_m <= float(max_staleness_yr) + 1e-6:
                s_val = math.tanh(float(marpor_cab_rile) / MARPOR_TANH_SCALE)
                return BlocSignResolution(
                    bloc_sign=float(s_val),
                    bloc_sign_source="marpor_rile",
                    channel_causal_class="A",
                    ideology_kind="dynamic",
                    raw_score=float(marpor_cab_rile),
                    source_t_years=float(marpor_manifesto_t),
                )
        else:
            s_val = math.tanh(float(marpor_cab_rile) / MARPOR_TANH_SCALE)
            return BlocSignResolution(
                bloc_sign=float(s_val),
                bloc_sign_source="marpor_rile",
                channel_causal_class="A",
                ideology_kind="dynamic",
                raw_score=float(marpor_cab_rile),
            )

    # 2. Prioridad 2 (Tipo A): DPI2023.csv execrlc in {-1.0, 0.0, +1.0}
    if dpi_execrlc is not None and math.isfinite(float(dpi_execrlc)):
        dv = float(dpi_execrlc)
        if dv in (-1.0, 0.0, 1.0):
            return BlocSignResolution(
                bloc_sign=dv,
                bloc_sign_source="dpi_execrlc",
                channel_causal_class="A",
                ideology_kind="dynamic",
                raw_score=dv,
            )

    # 3. Prioridad 3 (Tipo B): V-Party dinámico tanh(v2pariglef_cab / 1.5) usando v2pagovsup
    if vparty_cab_lr is not None and math.isfinite(float(vparty_cab_lr)):
        if vparty_election_t is not None and math.isfinite(float(vparty_election_t)):
            dt_v = float(t_val) - float(vparty_election_t)
            if dt_v < -1e-6:
                raise LookAheadViolationError(
                    f"Fuga look-ahead V-Party en {iso}: t_elec={vparty_election_t:.4f} > t_eval={t_val:.4f}."
                )
            if dt_v <= float(max_staleness_yr) + 1e-6:
                sv = math.tanh(float(vparty_cab_lr) / VPARTY_TANH_SCALE)
                return BlocSignResolution(
                    bloc_sign=float(sv),
                    bloc_sign_source="vparty_irt",
                    channel_causal_class="B",
                    ideology_kind="dynamic",
                    raw_score=float(vparty_cab_lr),
                    source_t_years=float(vparty_election_t),
                )
        else:
            sv = math.tanh(float(vparty_cab_lr) / VPARTY_TANH_SCALE)
            return BlocSignResolution(
                bloc_sign=float(sv),
                bloc_sign_source="vparty_irt",
                channel_causal_class="B",
                ideology_kind="dynamic",
                raw_score=float(vparty_cab_lr),
            )

    # 3b. Respaldo USA post-1933 determinista cuando faltan MARPOR/DPI (1933–1974)
    if iso == "USA" and yr >= 1933 and usa_post1933_sign is not None and math.isfinite(float(usa_post1933_sign)):
        return BlocSignResolution(
            bloc_sign=float(np.clip(float(usa_post1933_sign), -1.0, 1.0)),
            bloc_sign_source="usa_exec_calendar_post1933",
            channel_causal_class="A",
            ideology_kind="dynamic",
            raw_score=float(usa_post1933_sign),
        )

    # 4. Respaldo degradado Tipo B (estrictamente 1945..1974 cuando MARPOR está offline y V-Party/DPI aún no inician)
    if (
        1945 <= yr <= 1974
        and pre1975_parlgov_family_sign is not None
        and math.isfinite(float(pre1975_parlgov_family_sign))
    ):
        return BlocSignResolution(
            bloc_sign=float(np.clip(float(pre1975_parlgov_family_sign), -1.0, 1.0)),
            bloc_sign_source="parlgov_family_pre1975_offline_fallback",
            channel_causal_class="B",
            ideology_kind="dynamic",
            raw_score=float(pre1975_parlgov_family_sign),
        )

    return BlocSignResolution(
        bloc_sign=None,
        bloc_sign_source="unavailable",
        channel_causal_class="B",
        ideology_kind="none",
    )


def integrate_piecewise_zoh_stock(
    eval_t: np.ndarray,
    spells: Sequence[Tuple[float, float, float]],
    *,
    half_life_yr: float = 8.0,
    seed_t: Optional[float] = None,
) -> np.ndarray:
    """
    Integra analíticamente de forma estrictamente causal `dD/dt = -gamma * (D - I_bloc(t))`
    con `gamma = ln(2) / half_life_yr` sobre tramos `spells = [(t_start, t_end, i_bloc), ...]`
    ordenados cronológicamente (cero look-ahead).
    Si un tramo tiene `i_bloc` no finito (`NaN`), el stock decae hacia `0.0` (neutro).
    """
    t_arr = np.asarray(eval_t, dtype=np.float64)
    out = np.full(t_arr.shape, np.nan, dtype=np.float64)
    if t_arr.size == 0 or not spells:
        return out

    gamma = math.log(2.0) / max(float(half_life_yr), 1e-6)
    sorted_spells = sorted(
        [(float(a), float(b), float(u)) for a, b, u in spells if float(b) > float(a)],
        key=lambda x: x[0],
    )
    if not sorted_spells:
        return out

    t0 = float(seed_t) if seed_t is not None else float(sorted_spells[0][0])

    # Construir trayectoria exacta continua sobre la unión de nodos de spells y eval_t
    # Integración exacta paso a paso en orden cronológico
    order = np.argsort(t_arr)
    cur_t = t0
    cur_d = 0.0
    sp_idx = 0
    n_sp = len(sorted_spells)

    def _active_u_at(time_pt: float, idx_hint: int) -> Tuple[float, int, float]:
        idx = idx_hint
        while idx < n_sp and sorted_spells[idx][1] <= time_pt + 1e-12:
            idx += 1
        if idx >= n_sp:
            return 0.0, idx, float("inf")
        sa, sb, su = sorted_spells[idx]
        if time_pt < sa - 1e-12:
            return 0.0, idx, sa
        u_eff = su if math.isfinite(su) else 0.0
        return u_eff, idx, sb

    for pos in order:
        target_t = float(t_arr[pos])
        if target_t < t0 - 1e-9:
            out[pos] = np.nan
            continue
        while cur_t < target_t - 1e-12:
            u_eff, sp_idx, seg_end = _active_u_at(cur_t, sp_idx)
            nxt_t = min(target_t, seg_end)
            dt_seg = max(0.0, nxt_t - cur_t)
            if dt_seg > 0.0:
                cur_d = u_eff + (cur_d - u_eff) * math.exp(-gamma * dt_seg)
                cur_t = nxt_t
            else:
                cur_t = target_t
        out[pos] = cur_d
    return out


def compute_unsigned_tenure_sawtooth(
    eval_t: np.ndarray,
    incumbent_spells: Sequence[Tuple[float, float]],
) -> np.ndarray:
    """
    Calcula la duración acumulada en años `>= 0.0` (`ideology_kind='none'`, `deterministic_counter=True`)
    del titular/partido incumbente en cada fecha `eval_t`, reiniciando a `0.0` en cada alternancia.
    """
    t_arr = np.asarray(eval_t, dtype=np.float64)
    out = np.full(t_arr.shape, np.nan, dtype=np.float64)
    if t_arr.size == 0 or not incumbent_spells:
        return out

    sorted_sp = sorted(
        [(float(a), float(b)) for a, b in incumbent_spells if float(b) >= float(a)],
        key=lambda x: x[0],
    )
    if not sorted_sp:
        return out

    for i, tv in enumerate(t_arr):
        tf = float(tv)
        found = False
        for sa, sb in sorted_sp:
            if sa - 1e-9 <= tf <= sb + 1e-9:
                out[i] = max(0.0, tf - sa)
                found = True
                break
        if not found and tf > sorted_sp[-1][1]:
            # Extensión causal dentro del último mandato conocido hasta un máximo razonable (<= 4 yr)
            if (tf - sorted_sp[-1][1]) <= 4.0:
                out[i] = max(0.0, tf - sorted_sp[-1][0])
    return out
