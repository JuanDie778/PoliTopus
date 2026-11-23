"""Registro aditivo `PLANE_REGISTRY_V20` con paridad partidista explícita (`ParityMismatchError`) y guarda de derivadas.

Preserva intacto `politopus/planes.py` (`PLANE_REGISTRY_V12`, `Stage 1 USA`) y cumple `R-G2-V2-5`,
`G3-V2-RT5` y `G3-V2-RT18`:
  1. `ParityMismatchError`: en cualquier proyección primaria `conjugate_2d`, ambos canales
     constituyentes deben declarar `parity == 'ODD'`. Cualquier mezcla `('EVEN', 'ODD')` o
     `('ODD', 'EVEN')` (ej. `raw_net_approval_qtr x exec_exp_stock_qtr_d8yr`) lanza
     `ParityMismatchError` en tiempo de importación y en preflight/proyección.
  2. `DerivativeGuardError`: ningún canal con `deterministic_counter == True` o
     `wsindy_derivative_allowed == False` (ej. `exec_unsigned_tenure_qtr_sawtooth`) puede
     entrar en un plano proyectado para splines, geometría de fases o `Weak-SINDy`.
  3. Cero importación de `pandas`, `pyarrow` o `etl` (100 % compatible con AST de cuarentena).
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from politopus.data_access import PoliSeries, PoliTensorND
from politopus.planes import (
    PLANE_REGISTRY_BY_FAMILY as PLANE_REGISTRY_V12_BY_FAMILY,
    DerivativeGuardError,
    PlaneSpec,
    project_plane as project_plane_v12,
)

ALLOWED_CHANNEL_PARITIES = frozenset({"ODD", "EVEN", "UNSIGNED_INDEX"})


class ParityMismatchError(ValueError):
    """Bloqueo estricto (`R-G2-V2-5` / `G3-V2-RT18`) contra mezcla de paridad `EVEN x ODD` en `conjugate_2d`."""


def validate_conjugate_parity(
    channel_parities: Sequence[str],
    *,
    pair_mode: str,
    plane_id: str = "",
) -> None:
    """Valida que toda paridad esté en `{'ODD', 'EVEN', 'UNSIGNED_INDEX'}` y que `conjugate_2d` sea `('ODD', 'ODD')`."""
    par_t = tuple(str(p).strip().upper() for p in channel_parities)
    if len(par_t) != 2 or any(p not in ALLOWED_CHANNEL_PARITIES for p in par_t):
        raise ParityMismatchError(
            f"Paridades de canal inválidas en plano '{plane_id}': {par_t}; "
            f"permitidas: {sorted(ALLOWED_CHANNEL_PARITIES)}."
        )
    if str(pair_mode).strip() == "conjugate_2d" and par_t != ("ODD", "ODD"):
        raise ParityMismatchError(
            f"Bloqueo R-G2-V2-5 ParityMismatchError en plano conjugado '{plane_id}': "
            f"pair_mode='conjugate_2d' exige paridad homogénea ('ODD', 'ODD'); recibido {par_t}."
        )


@dataclass(frozen=True)
class PlaneSpecV2:
    """Especificación declarativa `v2.0` de un plano 2D con paridad y clase de acoplamiento explícitas."""

    family: str
    plane_id: str
    channels: Optional[Tuple[str, str]]
    derived: Optional[Tuple[Tuple[Tuple[float, str], ...], Tuple[Tuple[float, str], ...]]]
    derived_names: Optional[Tuple[str, str]]
    channel_parities: Tuple[str, str]
    coupling_class: str
    smoothing_causality: str
    pair_mode: str
    hypotheses: Tuple[str, ...]

    def __post_init__(self) -> None:
        validate_conjugate_parity(
            self.channel_parities,
            pair_mode=self.pair_mode,
            plane_id=self.plane_id,
        )

    def constituent_channels(self) -> Tuple[str, ...]:
        if self.channels is not None:
            return self.channels
        if self.derived is not None:
            seen: List[str] = []
            for axis_terms in self.derived:
                for _, cname in axis_terms:
                    if cname not in seen:
                        seen.append(cname)
            return tuple(seen)
        return ()

    def to_canonical_dict(self) -> Dict[str, Any]:
        return {
            "channel_parities": list(self.channel_parities),
            "channels": list(self.channels) if self.channels is not None else None,
            "coupling_class": self.coupling_class,
            "derived": (
                [[[float(w), str(c)] for w, c in ax] for ax in self.derived]
                if self.derived is not None
                else None
            ),
            "derived_names": list(self.derived_names) if self.derived_names is not None else None,
            "family": self.family,
            "hypotheses": list(self.hypotheses),
            "pair_mode": self.pair_mode,
            "plane_id": self.plane_id,
            "smoothing_causality": self.smoothing_causality,
        }


# Registro canónico oficial de las 9 familias v2.0 (1:1 con gate3_contracts_v2_0.json)
PLANE_REGISTRY_V20: Tuple[PlaneSpecV2, ...] = (
    PlaneSpecV2(
        family="MARPOR_CABINET_SUPPLY",
        plane_id="v2_marpor_cabinet_supply_2d",
        channels=("composite_supply_rile", "parl_rile_weighted"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="KINEMATIC_DYNAMIC_SUPPLY",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_kinematic",
        hypotheses=("H1a", "H1d"),
    ),
    PlaneSpecV2(
        family="PARTY_POLES_MARPOR",
        plane_id="v2_party_poles_marpor_2d",
        channels=("marpor_rile_center", "marpor_rile_dispersion"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "EVEN"),
        coupling_class="IDEOLOGY_POLARIZATION_POLES",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_polarization",
        hypotheses=("H1c", "H1d"),
    ),
    PlaneSpecV2(
        family="INST_EROSION_ANNUAL",
        plane_id="v2_inst_erosion_horacc_libdem_2d",
        channels=("v2x_horacc", "v2x_libdem"),
        derived=None,
        derived_names=None,
        channel_parities=("UNSIGNED_INDEX", "UNSIGNED_INDEX"),
        coupling_class="INSTITUTIONAL_GUARD_F7",
        smoothing_causality="FULL_SAMPLE_IRT_RETROSPECTIVE",
        pair_mode="institutional_polarization",
        hypotheses=("Q1_F7_GUARD", "H1c_JOIN_OUTCOME"),
    ),
    PlaneSpecV2(
        family="GARZIA_AFFECT_ELECTION",
        plane_id="v2_garzia_rile_vs_pap_2d",
        channels=("marpor_rile_center", "pap_electorate"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "EVEN"),
        coupling_class="IDEOLOGY_AFFECT_CITIZEN",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_polarization",
        hypotheses=("H1c", "H1d"),
    ),
    PlaneSpecV2(
        family="EXEC_APPROVAL_QUARTERLY",
        plane_id="v2_exec_signed_approval_vs_stock_d8yr",
        channels=("signed_exec_approval_qtr", "exec_exp_stock_qtr_d8yr"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="CLASS_I_INSTANT_APPROVAL_FLOW_X_SLOW_STOCK",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="conjugate_2d",
        hypotheses=("H1a", "H1b", "H1d"),
    ),
    PlaneSpecV2(
        family="EAD_DYAD_APPROVAL_QUARTERLY",
        plane_id="v2_ead_dyad_unsmoothed_vs_stock_d8yr",
        channels=("signed_ead_unsmoothed_qtr", "exec_exp_stock_qtr_d8yr"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="CLASS_I_CORROBORATION_DYAD_B",
        smoothing_causality="BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD",
        pair_mode="conjugate_2d",
        hypotheses=("Q1_Q3_SECONDARY_CORROBORATION",),
    ),
    PlaneSpecV2(
        family="ESP_CIS_SYMPATHY_QUARTERLY",
        plane_id="v2_esp_cis_sympathy_vs_intensity_2d",
        channels=("net_bloc_sympathy_right_minus_left", "bloc_polarization_intensity"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "EVEN"),
        coupling_class="IDEOLOGY_AFFECT_CITIZEN",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_polarization",
        hypotheses=("H1c", "H1d"),
    ),
    PlaneSpecV2(
        family="COL_ELECTORAL_COMPETITION",
        plane_id="v2_col_electoral_competition_2d",
        channels=("enp_votes", "top2_concentration"),
        derived=None,
        derived_names=None,
        channel_parities=("UNSIGNED_INDEX", "UNSIGNED_INDEX"),
        coupling_class="COMPETITION_NON_IDEOLOGICAL",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="competition_2d",
        hypotheses=("Q3_Q4_COMPETITION", "H1d"),
    ),
    PlaneSpecV2(
        family="GBR_POLICY_MOOD_ANNUAL",
        plane_id="v2_gbr_mood_vs_cab_stock_d3yr",
        channels=("gbr_mood_right_50_minus_mood180u", "cab_exp_stock_ann_d3yr"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="CLASS_II_INTEGRATED_POLICY_MOOD_X_FAST_OR_DIRECT_SUPPLY",
        smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
        pair_mode="conjugate_2d",
        hypotheses=("H1a_CORROBORATION", "H1b"),
    ),
)

# Planos secundarios de calibración tau_1/2 y respaldos Tipo B en ola v2.0a_open
SECONDARY_AND_FALLBACK_PLANES_V20: Tuple[PlaneSpecV2, ...] = (
    PlaneSpecV2(
        family="EAD_DYAD_APPROVAL_QUARTERLY",
        plane_id="v2_ead_dyad_smoothed_vs_stock_d8yr",
        channels=("signed_ead_smoothed_qtr", "exec_exp_stock_qtr_d8yr"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="CLASS_I_CORROBORATION_DYAD_B",
        smoothing_causality="BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD",
        pair_mode="conjugate_2d",
        hypotheses=("Q1_Q3_SECONDARY_CORROBORATION",),
    ),
    PlaneSpecV2(
        family="GBR_POLICY_MOOD_ANNUAL",
        plane_id="v2_gbr_mood_vs_cab_stock_d8yr",
        channels=("gbr_mood_right_50_minus_mood180u", "cab_exp_stock_ann_d8yr"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="CLASS_II_INTEGRATED_POLICY_MOOD_X_SLOW_BASELINE",
        smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
        pair_mode="conjugate_2d",
        hypotheses=("TAU_HALF_CALIBRATION_DIAGNOSTIC",),
    ),
    PlaneSpecV2(
        family="VPARTY_CABINET_SUPPLY",
        plane_id="v2_vparty_cabinet_supply_2d",
        channels=("vparty_composite_supply_lr", "vparty_parl_lr_weighted"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="KINEMATIC_FALLBACK_TYPE_B",
        smoothing_causality="FULL_SAMPLE_IRT_RETROSPECTIVE",
        pair_mode="ideology_kinematic",
        hypotheses=("H1a_FALLBACK_V20A",),
    ),
    PlaneSpecV2(
        family="VPARTY_POLES",
        plane_id="v2_vparty_poles_2d",
        channels=("vparty_lr_center", "vparty_lr_dispersion"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "EVEN"),
        coupling_class="IDEOLOGY_POLARIZATION_FALLBACK_TYPE_B",
        smoothing_causality="FULL_SAMPLE_IRT_RETROSPECTIVE",
        pair_mode="ideology_polarization",
        hypotheses=("H1c_FALLBACK_V20A",),
    ),
)

PLANE_REGISTRY_V20_BY_FAMILY: Dict[str, PlaneSpecV2] = {sp.family: sp for sp in PLANE_REGISTRY_V20}
FALLBACK_PLANES_BY_FAMILY: Dict[str, PlaneSpecV2] = {
    sp.family: sp for sp in SECONDARY_AND_FALLBACK_PLANES_V20 if sp.family not in PLANE_REGISTRY_V20_BY_FAMILY
}
ALL_PLANES_V20_BY_ID: Dict[str, PlaneSpecV2] = {
    sp.plane_id: sp for sp in (PLANE_REGISTRY_V20 + SECONDARY_AND_FALLBACK_PLANES_V20)
}


def plane_registry_v20_canonical_list() -> List[Dict[str, Any]]:
    return [sp.to_canonical_dict() for sp in PLANE_REGISTRY_V20]


def plane_registry_v20_sha256() -> str:
    txt = json.dumps(plane_registry_v20_canonical_list(), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()


def get_plane_spec_v2(family: str) -> PlaneSpecV2 | PlaneSpec:
    """Devuelve `PlaneSpecV2` para familias v2.0 (o respaldo `v2.0a`), o `PlaneSpec` legado v1.2."""
    fam = str(family).strip()
    if fam in PLANE_REGISTRY_V20_BY_FAMILY:
        return PLANE_REGISTRY_V20_BY_FAMILY[fam]
    if fam in FALLBACK_PLANES_BY_FAMILY:
        return FALLBACK_PLANES_BY_FAMILY[fam]
    if fam in PLANE_REGISTRY_V12_BY_FAMILY:
        return PLANE_REGISTRY_V12_BY_FAMILY[fam]
    raise KeyError(f"Familia '{fam}' no registrada en PLANE_REGISTRY_V20 ni PLANE_REGISTRY_V12.")


def _assert_derivative_and_parity_v2(ts: PoliTensorND, spec: PlaneSpecV2) -> List[int]:
    ch_index_map = {name: idx for idx, name in enumerate(ts.channel_names)}
    req_names = spec.constituent_channels()
    if not req_names:
        raise DerivativeGuardError(f"PlaneSpecV2 '{spec.plane_id}' no declara canales constituyentes.")

    validate_conjugate_parity(spec.channel_parities, pair_mode=spec.pair_mode, plane_id=spec.plane_id)
    meta_parities = ts.meta.get("channel_parities")

    used_indices: List[int] = []
    tensor_selected_parities: List[str] = []
    for cname in req_names:
        if cname not in ch_index_map:
            raise KeyError(
                f"Canal '{cname}' de PlaneSpecV2 '{spec.plane_id}' ausente en '{ts.tensor_id}' ({ts.channel_names})."
            )
        idx = ch_index_map[cname]
        if bool(ts.deterministic_counter[idx]) or not bool(ts.wsindy_derivative_allowed[idx]):
            raise DerivativeGuardError(
                f"Bloqueo G3-V2-RT5 DerivativeGuardError: el canal '{cname}' en '{ts.tensor_id}' "
                f"(deterministic_counter={ts.deterministic_counter[idx]}, "
                f"wsindy_derivative_allowed={ts.wsindy_derivative_allowed[idx]}) "
                "tiene prohibida la derivación numérica y WSINDy."
            )
        used_indices.append(idx)
        if isinstance(meta_parities, (list, tuple)) and idx < len(meta_parities):
            tensor_selected_parities.append(str(meta_parities[idx]).strip().upper())

    if len(tensor_selected_parities) == 2 and spec.channels is not None:
        validate_conjugate_parity(
            tensor_selected_parities,
            pair_mode=spec.pair_mode,
            plane_id=f"{spec.plane_id}@{ts.tensor_id}",
        )
    return used_indices


def project_plane_v2(ts: PoliTensorND, spec: PlaneSpecV2 | PlaneSpec) -> PoliSeries:
    """Proyecta un `PoliTensorND` a `PoliSeries` 2D validando `ParityMismatchError` y `DerivativeGuardError`."""
    if isinstance(spec, PlaneSpec):
        return project_plane_v12(ts, spec)

    used_indices = _assert_derivative_and_parity_v2(ts, spec)
    ch_index_map = {name: idx for idx, name in enumerate(ts.channel_names)}
    n_obs = int(ts.t_years.size)

    if spec.channels is not None:
        i0 = ch_index_map[spec.channels[0]]
        i1 = ch_index_map[spec.channels[1]]
        X_2d = np.column_stack((ts.X[:, i0], ts.X[:, i1]))
        Xr_2d = np.column_stack((ts.X_raw[:, i0], ts.X_raw[:, i1]))
        se_2d = np.column_stack((ts.se[:, i0], ts.se[:, i1]))
        ch_names = spec.channels
        proj_causal_ch = (ts.channel_causal_classes[i0], ts.channel_causal_classes[i1])
        proj_se_sem = (ts.channel_se_semantics[i0], ts.channel_se_semantics[i1])
    elif spec.derived is not None and spec.derived_names is not None:
        axes_x: List[np.ndarray] = []
        axes_xr: List[np.ndarray] = []
        axes_se: List[np.ndarray] = []
        for terms in spec.derived:
            x_acc = np.zeros(n_obs, dtype=np.float64)
            xr_acc = np.zeros(n_obs, dtype=np.float64)
            var_acc = np.zeros(n_obs, dtype=np.float64)
            all_se_ok = True
            for w_val, cname in terms:
                j = ch_index_map[cname]
                x_acc = x_acc + float(w_val) * ts.X[:, j]
                xr_acc = xr_acc + float(w_val) * ts.X_raw[:, j]
                se_col = ts.se[:, j]
                if not np.any(np.isfinite(se_col)):
                    all_se_ok = False
                else:
                    var_acc = var_acc + (float(w_val) ** 2) * np.where(np.isfinite(se_col), se_col * se_col, np.nan)
            axes_x.append(x_acc)
            axes_xr.append(xr_acc)
            axes_se.append(np.sqrt(np.maximum(var_acc, 0.0)) if all_se_ok else np.full(n_obs, math.nan))
        X_2d = np.column_stack(axes_x)
        Xr_2d = np.column_stack(axes_xr)
        se_2d = np.column_stack(axes_se)
        ch_names = spec.derived_names
        used_c = [ts.channel_causal_classes[idx] for idx in used_indices]
        c_eff = "B" if "B" in used_c else "A"
        proj_causal_ch = (c_eff, c_eff)
        proj_se_sem = (ts.se_semantics, ts.se_semantics)
    else:
        raise ValueError(f"PlaneSpecV2 '{spec.plane_id}' incompleto.")

    eff_causal = "B" if "B" in set(proj_causal_ch) else "A"
    eff_se_sem = (
        proj_se_sem[0]
        if proj_se_sem[0] == proj_se_sem[1]
        else ("sampling_error" if "sampling_error" in proj_se_sem else proj_se_sem[0])
    )
    meta_out = dict(ts.meta)
    meta_out["projected_plane_id"] = spec.plane_id
    meta_out["projected_channel_names"] = list(ch_names)
    meta_out["projected_channel_causal_classes"] = list(proj_causal_ch)
    meta_out["projected_channel_parities"] = list(spec.channel_parities)
    meta_out["coupling_class"] = spec.coupling_class
    meta_out["smoothing_causality"] = str(ts.meta.get("smoothing_causality", spec.smoothing_causality))
    meta_out["derivative_guard_passed"] = True
    meta_out["parity_guard_passed"] = True

    return PoliSeries(
        tensor_id=ts.tensor_id,
        relpath=ts.relpath,
        country_iso3=ts.country_iso3,
        family=ts.family,
        clock_type=ts.clock_type,
        causal_class=eff_causal,
        se_semantics=eff_se_sem,
        pair_mode=spec.pair_mode,
        channel_names=(str(ch_names[0]), str(ch_names[1])),
        t_years=np.ascontiguousarray(ts.t_years, dtype=np.float64),
        year_ref=np.ascontiguousarray(ts.year_ref, dtype=np.int32),
        X=np.ascontiguousarray(X_2d, dtype=np.float64),
        X_raw=np.ascontiguousarray(Xr_2d, dtype=np.float64),
        se=np.ascontiguousarray(se_2d, dtype=np.float64),
        exog_shock_flag=np.ascontiguousarray(ts.exog_shock_flag, dtype=np.uint8),
        meta=meta_out,
        derivative_guard_passed=True,
        plane_id=spec.plane_id,
    )
