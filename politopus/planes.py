"""Registro declarativo preregistrado de planos 2D, guarda §8.1 de derivadas y filtro §8.2 `Tipo A`.

Cumple los tres mandatos estructurales del Pliego USA (§8.1–§8.3):
  1. §8.1 (`DerivativeGuardError`): ningún canal con `deterministic_counter == True` o
     `wsindy_derivative_allowed == False` puede entrar jamás en un plano proyectado para
     splines, geometría de fases o `Weak-SINDy / E-SINDy`.
  2. §8.2 (`tipo_a_plane_or_none`): en tensores de clase causal mixta (`F4`, `F5`), filtra
     exclusivamente canales con `channel_causal_classes[j] == 'A'` y `wsindy_derivative_allowed[j] == True`;
     si queda menos de 2 canales `Tipo A` derivables, declara `H1d` como `NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL`
     en lugar de contaminar el sismógrafo causal con canales `Tipo B` o dientes de sierra.
  3. §8.3 (`derived`): soporta combinaciones lineales exactas preregistradas con propagación
     analítica de error estándar para `F3a / F3b` (`I = 0.5*(dem_median + rep_median)`,
     `P = rep_p90 - dem_p10`).
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from politopus.data_access import PoliSeries, PoliTensorND


class DerivativeGuardError(PermissionError):
    """Bloqueo estricto (§8.1) contra derivación o WSINDy sobre contadores en diente de sierra."""


@dataclass(frozen=True)
class PlaneSpec:
    family: str
    plane_id: str
    channels: Optional[Tuple[str, str]]
    derived: Optional[Tuple[Tuple[Tuple[float, str], ...], Tuple[Tuple[float, str], ...]]]
    derived_names: Optional[Tuple[str, str]]
    pair_mode: str
    hypotheses: Tuple[str, ...]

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
            "channels": list(self.channels) if self.channels is not None else None,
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
        }


PLANE_REGISTRY_V12: Tuple[PlaneSpec, ...] = (
    # --- Familias legadas S1_DEV (v1.1 + v1.2) ---
    PlaneSpec(
        family="VDEM_IDEOL",
        plane_id="vdem_ideol_2d",
        channels=("vdem_econ_lr", "v2cacamps"),
        derived=None,
        derived_names=None,
        pair_mode="ideology_polarization",
        hypotheses=("H1a", "H1c"),
    ),
    PlaneSpec(
        family="VDEM_INST",
        plane_id="vdem_inst_2d",
        channels=("v2x_polyarchy", "v2cacamps"),
        derived=None,
        derived_names=None,
        pair_mode="institutional_polarization",
        hypotheses=("H1a",),
    ),
    PlaneSpec(
        family="VPARTY_ELECTION",
        plane_id="vparty_ideol_2d",
        channels=("vparty_lr_center", "vparty_lr_dispersion"),
        derived=None,
        derived_names=None,
        pair_mode="ideology_polarization",
        hypotheses=("H1a", "H1c"),
    ),
    PlaneSpec(
        family="VOTEVIEW_HOUSE",
        plane_id="voteview_house_legacy_2d",
        channels=("house_lr_center", "house_polarization"),
        derived=None,
        derived_names=None,
        pair_mode="ideology_polarization",
        hypotheses=("H1a", "H1c"),
    ),
    PlaneSpec(
        family="USA_THERMOSTAT_BIENNIAL",
        plane_id="usa_thermostat_biennial_2d",
        channels=("stimson_mood_lr", "house_lr_center"),
        derived=None,
        derived_names=None,
        pair_mode="conjugate_2d",
        hypotheses=("H1a", "H1b"),
    ),
    PlaneSpec(
        family="PARLGOV_COMPETITION",
        plane_id="parlgov_competition_2d",
        channels=("enp_votes", "top2_concentration"),
        derived=None,
        derived_names=None,
        pair_mode="competition_2d",
        hypotheses=("H1a", "H1d"),
    ),
    # --- Familias USA Gold-Standard Lab v1.2a + v1.2b (Tabla Q2 aprobada) ---
    PlaneSpec(
        family="USA_EXEC_COMPETITION_BIENNIAL",
        plane_id="f1_exec_stock_vs_house_margin",
        channels=("bipartisan_exec_stock_d8yr", "incumbent_wh_house_seat_margin"),
        derived=None,
        derived_names=None,
        pair_mode="conjugate_2d",
        hypotheses=("H1a", "H1b", "H1d"),
    ),
    PlaneSpec(
        family="USA_VOTEVIEW_BICAMERAL_BIENNIAL",
        plane_id="f2a_house_vs_senate_dim1",
        channels=("house_lr_center", "senate_lr_center"),
        derived=None,
        derived_names=None,
        pair_mode="ideology_kinematic",
        hypotheses=("H1a",),
    ),
    PlaneSpec(
        family="USA_VOTEVIEW_TRIFECTA_BIENNIAL",
        plane_id="f2b_supply_vs_pres_dim1",
        channels=("federal_supply_dim1", "pres_nominate_dim1"),
        derived=None,
        derived_names=None,
        pair_mode="ideology_kinematic",
        hypotheses=("H1a",),
    ),
    PlaneSpec(
        family="USA_PARTY_POLES_HOUSE",
        plane_id="f3a_house_poles_midpoint_spread",
        channels=None,
        derived=(
            ((0.5, "dem_median_dim1"), (0.5, "rep_median_dim1")),
            ((1.0, "rep_p90_dim1"), (-1.0, "dem_p10_dim1")),
        ),
        derived_names=("pole_midpoint_dim1", "pole_spread_p90_minus_p10"),
        pair_mode="ideology_polarization",
        hypotheses=("H1a", "H1c"),
    ),
    PlaneSpec(
        family="USA_PARTY_POLES_SENATE",
        plane_id="f3b_senate_poles_midpoint_spread",
        channels=None,
        derived=(
            ((0.5, "dem_median_dim1"), (0.5, "rep_median_dim1")),
            ((1.0, "rep_p90_dim1"), (-1.0, "dem_p10_dim1")),
        ),
        derived_names=("pole_midpoint_dim1", "pole_spread_p90_minus_p10"),
        pair_mode="ideology_polarization",
        hypotheses=("H1a", "H1c"),
    ),
    PlaneSpec(
        family="USA_MACRO_POLITY_ANNUAL",
        plane_id="f4_mood_annual_vs_exec_stock",
        channels=("stimson_mood_annual_lr", "exec_exp_stock_d8yr"),
        derived=None,
        derived_names=None,
        pair_mode="conjugate_2d",
        hypotheses=("H1a", "H1b"),
    ),
    PlaneSpec(
        family="USA_MOOD_QUARTERLY",
        plane_id="f5_mood_qtr_vs_exec_stock",
        channels=("stimson_mood_qtr_lr", "exec_exp_stock_qtr_d8yr"),
        derived=None,
        derived_names=None,
        pair_mode="conjugate_2d",
        hypotheses=("H1a", "H1b"),
    ),
    PlaneSpec(
        family="USA_HOUSE_POPVOTE_BIENNIAL",
        plane_id="f6_incumbent_vote_margin_vs_enp",
        channels=("incumbent_wh_house_vote_margin_2p", "enp_votes"),
        derived=None,
        derived_names=None,
        pair_mode="competition_2d",
        hypotheses=("H1a", "H1d"),
    ),
    PlaneSpec(
        family="USA_INST_EROSION_ANNUAL",
        plane_id="f7_libdem_vs_horacc",
        channels=("v2x_libdem", "v2x_horacc"),
        derived=None,
        derived_names=None,
        pair_mode="institutional_polarization",
        hypotheses=("H1a", "H1c_exploratory"),
    ),
    PlaneSpec(
        family="USA_EXEC_APPROVAL_QUARTERLY",
        plane_id="f8_gallup_approval_vs_exec_stock",
        channels=("gallup_net_approval", "exec_exp_stock_qtr_d8yr"),
        derived=None,
        derived_names=None,
        pair_mode="conjugate_2d",
        hypotheses=("H1a", "H1b", "H1d"),
    ),
    PlaneSpec(
        family="USA_PRES_ELECTION_INCUMBENCY",
        plane_id="f9_pres_pop_margin_vs_ev_share",
        channels=("incumbent_party_pop_vote_margin_2p", "incumbent_party_ev_share"),
        derived=None,
        derived_names=None,
        pair_mode="competition_2d",
        hypotheses=("H1a", "H1d"),
    ),
    PlaneSpec(
        family="USA_ANES_AFFECT_BIENNIAL",
        plane_id="f10_lr_self_vs_therm_affect",
        channels=("mean_lr_selfplacement", "affective_polarization_in_minus_out"),
        derived=None,
        derived_names=None,
        pair_mode="ideology_polarization",
        hypotheses=("H1a", "H1c", "H1d"),
    ),
    PlaneSpec(
        family="USA_ANES_PARTY_AFFECT_LIKES",
        plane_id="f10b_net_likes_vs_affective_pol",
        channels=("net_party_affect_dem_minus_rep", "affective_polarization_likes"),
        derived=None,
        derived_names=None,
        pair_mode="ideology_polarization",
        hypotheses=("H1a", "H1c", "H1d"),
    ),
)

PLANE_REGISTRY_BY_FAMILY: Dict[str, PlaneSpec] = {sp.family: sp for sp in PLANE_REGISTRY_V12}


def plane_registry_v12_canonical_list() -> List[Dict[str, Any]]:
    return [sp.to_canonical_dict() for sp in PLANE_REGISTRY_V12]


def plane_registry_v12_sha256() -> str:
    txt = json.dumps(plane_registry_v12_canonical_list(), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()


def get_plane_spec_for_family(family: str) -> PlaneSpec:
    fam = str(family).strip()
    if fam not in PLANE_REGISTRY_BY_FAMILY:
        raise KeyError(f"Familia '{fam}' no registrada en PLANE_REGISTRY_V12.")
    return PLANE_REGISTRY_BY_FAMILY[fam]


def _assert_derivative_allowed(ts: PoliTensorND, spec: PlaneSpec) -> List[int]:
    ch_index_map = {name: idx for idx, name in enumerate(ts.channel_names)}
    req_names = spec.constituent_channels()
    if not req_names:
        raise DerivativeGuardError(f"PlaneSpec '{spec.plane_id}' no declara canales constituyentes.")

    used_indices: List[int] = []
    for cname in req_names:
        if cname not in ch_index_map:
            raise KeyError(
                f"Canal '{cname}' de PlaneSpec '{spec.plane_id}' no existe en {ts.tensor_id} ({ts.channel_names})."
            )
        idx = ch_index_map[cname]
        if bool(ts.deterministic_counter[idx]) or not bool(ts.wsindy_derivative_allowed[idx]):
            raise DerivativeGuardError(
                f"Bloqueo §8.1 DerivativeGuardError: el canal '{cname}' en '{ts.tensor_id}' "
                f"(deterministic_counter={ts.deterministic_counter[idx]}, "
                f"wsindy_derivative_allowed={ts.wsindy_derivative_allowed[idx]}) "
                "tiene prohibida la derivación numérica y WSINDy."
            )
        used_indices.append(idx)
    return used_indices


def _eval_linear_combination(
    X: np.ndarray,
    X_raw: np.ndarray,
    se: np.ndarray,
    ch_index_map: Dict[str, int],
    terms: Sequence[Tuple[float, str]],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = X.shape[0]
    y_unb = np.zeros(n, dtype=np.float64)
    y_raw = np.zeros(n, dtype=np.float64)
    se_var = np.zeros(n, dtype=np.float64)
    any_se_finite = np.zeros(n, dtype=bool)
    all_se_finite = np.ones(n, dtype=bool)

    for weight, cname in terms:
        w = float(weight)
        j = ch_index_map[cname]
        y_unb += w * X[:, j]
        y_raw += w * X_raw[:, j]
        se_col = se[:, j]
        fin = np.isfinite(se_col)
        any_se_finite |= fin
        all_se_finite &= fin
        se_var += np.where(fin, (w * se_col) ** 2, 0.0)

    se_out = np.where(all_se_finite & any_se_finite, np.sqrt(np.maximum(se_var, 0.0)), np.nan)
    return y_unb, y_raw, se_out


def project_plane(ts: PoliTensorND, spec: Optional[PlaneSpec] = None) -> PoliSeries:
    """
    Proyecta de forma determinista un `PoliTensorND` (`D >= 2`) sobre su plano 2D preregistrado,
    verificando antes la guarda §8.1 (`DerivativeGuardError`) sobre todos los canales involucrados.
    """
    eff_spec = spec if spec is not None else get_plane_spec_for_family(ts.family)
    used_indices = _assert_derivative_allowed(ts, eff_spec)
    ch_index_map = {name: idx for idx, name in enumerate(ts.channel_names)}

    if eff_spec.channels is not None:
        c0, c1 = eff_spec.channels
        i0, i1 = ch_index_map[c0], ch_index_map[c1]
        X_2d = np.ascontiguousarray(ts.X[:, [i0, i1]], dtype=np.float64)
        X_raw_2d = np.ascontiguousarray(ts.X_raw[:, [i0, i1]], dtype=np.float64)
        se_2d = np.ascontiguousarray(ts.se[:, [i0, i1]], dtype=np.float64)
        out_names = (c0, c1)
    elif eff_spec.derived is not None:
        u0, r0, s0 = _eval_linear_combination(ts.X, ts.X_raw, ts.se, ch_index_map, eff_spec.derived[0])
        u1, r1, s1 = _eval_linear_combination(ts.X, ts.X_raw, ts.se, ch_index_map, eff_spec.derived[1])
        X_2d = np.ascontiguousarray(np.column_stack((u0, u1)), dtype=np.float64)
        X_raw_2d = np.ascontiguousarray(np.column_stack((r0, r1)), dtype=np.float64)
        se_2d = np.ascontiguousarray(np.column_stack((s0, s1)), dtype=np.float64)
        out_names = eff_spec.derived_names or ("derived_x0", "derived_x1")
    else:
        raise DerivativeGuardError(f"PlaneSpec inválida '{eff_spec.plane_id}'.")

    used_causal = {ts.channel_causal_classes[idx] for idx in used_indices}
    eff_causal = "B" if "B" in used_causal else "A"
    used_se_sems = sorted({ts.channel_se_semantics[idx] for idx in used_indices})
    eff_se_sem = used_se_sems[0] if len(used_se_sems) == 1 else ts.se_semantics

    meta_proj = dict(ts.meta)
    meta_proj["projected_plane_id"] = eff_spec.plane_id
    meta_proj["projected_constituent_channels"] = list(eff_spec.constituent_channels())
    meta_proj["derivative_guard_passed"] = True

    return PoliSeries(
        tensor_id=ts.tensor_id,
        relpath=ts.relpath,
        country_iso3=ts.country_iso3,
        family=ts.family,
        clock_type=ts.clock_type,
        causal_class=eff_causal,
        se_semantics=eff_se_sem,
        pair_mode=eff_spec.pair_mode,
        channel_names=out_names,
        t_years=ts.t_years,
        year_ref=ts.year_ref,
        X=X_2d,
        X_raw=X_raw_2d,
        se=se_2d,
        exog_shock_flag=ts.exog_shock_flag,
        meta=meta_proj,
        derivative_guard_passed=True,
        plane_id=eff_spec.plane_id,
    )


def tipo_a_plane_or_none(
    ts: PoliTensorND,
    spec: Optional[PlaneSpec] = None,
) -> Tuple[Optional[PoliSeries], str, Tuple[str, ...]]:
    """
    Filtro §8.2 por canal `Tipo A` para el sismógrafo causal `H1d`:
      - Si el plano principal `spec` usa exclusivamente canales `Tipo A` con `wsindy_derivative_allowed=True`,
        devuelve ese plano proyectado (`causal_class == 'A'`).
      - Si el tensor mezcla canales `Tipo B` y `Tipo A` (`F4`, `F5`), busca canales con
        `channel_causal_classes[j] == 'A'` y `wsindy_derivative_allowed[j] == True`.
        Si existen `< 2` tales canales (`F4` y `F5` solo tienen `1` stock ZOH útil porque el
        tercer canal es diente de sierra), devuelve `(None, 'NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL', ...)`.
      - Si existen `0` canales `Tipo A` derivables, devuelve `(None, 'SKIPPED_TIPO_B', ())`.
    """
    eff_spec = spec if spec is not None else get_plane_spec_for_family(ts.family)
    used_indices = _assert_derivative_allowed(ts, eff_spec)

    if all(ts.channel_causal_classes[idx] == "A" for idx in used_indices):
        proj = project_plane(ts, eff_spec)
        return proj, "OK_PRIMARY_PLANE", eff_spec.constituent_channels()

    tipo_a_deriv_indices = [
        j
        for j in range(len(ts.channel_names))
        if ts.channel_causal_classes[j] == "A"
        and bool(ts.wsindy_derivative_allowed[j])
        and not bool(ts.deterministic_counter[j])
    ]
    tipo_a_names = tuple(ts.channel_names[j] for j in tipo_a_deriv_indices)
    if len(tipo_a_deriv_indices) == 0:
        return None, "SKIPPED_TIPO_B", ()
    if len(tipo_a_deriv_indices) == 1:
        return None, "NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL", tipo_a_names

    c0, c1 = tipo_a_names[0], tipo_a_names[1]
    sub_spec = PlaneSpec(
        family=ts.family,
        plane_id=f"{eff_spec.plane_id}__tipo_a_subplane",
        channels=(c0, c1),
        derived=None,
        derived_names=None,
        pair_mode="competition_2d",
        hypotheses=("H1d",),
    )
    return project_plane(ts, sub_spec), "OK_SUBPLANE_TIPO_A", (c0, c1)


def compute_sawtooth_ccf_summary(
    ts: PoliTensorND,
    *,
    max_lag: int = 4,
) -> List[Dict[str, Any]]:
    """
    Diagnóstico NO diferencial permitido por §8.1 para canales con `deterministic_counter == True`
    (correlación cruzada rezagada `CCF` entre el contador de desgaste y el canal primario de opinión/voto,
    cero derivadas, cero splines y cero WSINDy).
    """
    counter_indices = [j for j, is_cnt in enumerate(ts.deterministic_counter) if bool(is_cnt)]
    if not counter_indices:
        return []

    ref_idx = next(
        (j for j in range(len(ts.channel_names)) if not bool(ts.deterministic_counter[j])),
        0,
    )
    y_ref = ts.X_raw[:, ref_idx]
    n = int(y_ref.size)
    results: List[Dict[str, Any]] = []

    for c_idx in counter_indices:
        c_arr = ts.X_raw[:, c_idx]
        ccf_by_lag: Dict[str, float] = {}
        for lag in range(-int(max_lag), int(max_lag) + 1):
            if lag < 0:
                a = c_arr[: n + lag]
                b = y_ref[-lag:]
            elif lag > 0:
                a = c_arr[lag:]
                b = y_ref[: n - lag]
            else:
                a = c_arr
                b = y_ref
            if a.size < 5:
                continue
            ac = a - float(np.mean(a))
            bc = b - float(np.mean(b))
            den = math.sqrt(float(np.dot(ac, ac) * np.dot(bc, bc)))
            r_val = float(np.dot(ac, bc) / den) if den > 1e-15 else 0.0
            ccf_by_lag[str(lag)] = round(r_val, 4)

        results.append(
            {
                "counter_channel": ts.channel_names[c_idx],
                "reference_channel": ts.channel_names[ref_idx],
                "ccf_by_lag": ccf_by_lag,
                "zero_lag_r": ccf_by_lag.get("0", 0.0),
                "derivatives_computed": False,
            }
        )
    return results
