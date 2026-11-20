"""
KineTopus 2.0-Core — Capa 4A: TopologyDiagnostics (`APROBADO_ORO` + `S5`)
========================================================================
Extrae sin censura ni amortiguamiento artificial:
  1. Espectro crudo del Jacobiano J_raw (autovalores, traza, det, discriminante,
     período orbital T_orb, acoplamiento Lotka-Volterra y taxonomía de Poincaré).
  2. Sismógrafo Espectral Pre-Ruptura (`CSD_25d`: variación y percentil causal de
     Re(lambda_max) en las 25 sesiones previas).
  3. Ajuste Cónico Directo de Fitzgibbon (Elipse Orbital Cerrada vs Hipérbola de Eyección)
     y Quiralidad Institucional del Momento Angular L_z = V*r_dot - r*V_dot.
  4. Tensión Multi-Lente Adimensional (`S5`): spread(2000v, 1000v, 500v) / sigma_252(t),
     con fallback limpio y determinista cuando len(df) < 2000.
  5. Reconstrucción causal de precio re-anclada por régimen (`Terminal_Cliff% = 0%` en t=T).

100% vectorizado en `numpy.float64` contiguo (Regla 16GB RAM, cero pandas en hot loops).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from src.quant_engine.blender import ContinuousBlender
from src.quant_engine.nervous import RegimeShiftDetector


def reconstruct_regime_anchored_price(
    raw_price: np.ndarray,
    r_smooth: np.ndarray,
    shift_indices: Sequence[int],
    disable_returns: bool = False,
    disable_norm: bool = False,
    anchor_mode: str = "terminal",
) -> np.ndarray:
    """
    Reconstruye de forma causal y por tramos la variedad continua nominal P_tilde(t)
    sobre cada régimen CUSUM `[s_i, e_i)`, aceptando indistintamente índices interiores
    `shift_indices` o fronteras completas `filtered_boundaries` de `build_effective_boundaries`:
      - `anchor_mode="terminal"` (default UI / empalme de conos): fija la constante de
        integración `C_i = ln P(e_i - 1) - cum_r[-1]`, preservando exactamente
        `d(ln P_tilde)/dt = r_smooth` en el interior de cada tramo y garantizando
        `Terminal_Cliff% = 0.0%` en `t = T`.
      - `anchor_mode="ols_center"` (paridad exacta con `compute_nominal_smooth` y tensión
        estructural multi-lente `S5`): fija `C_i* = mean(ln P[s_i:e_i] - cum_r)` por mínimos
        cuadrados en log-precio sobre cada tramo, evitando sesgo vertical ante picos/valles
        en los extremos del régimen.
      - Si `disable_returns=True` o `disable_norm=True`, `r_smooth` ya habita en el espacio
        de nivel directo y se retorna como copia contigua `np.float64`.
    """
    if anchor_mode not in ("terminal", "ols_center"):
        raise ValueError(
            f"anchor_mode inválido '{anchor_mode}'. Use 'terminal' u 'ols_center'."
        )

    if disable_returns or disable_norm:
        return np.ascontiguousarray(r_smooth.copy(), dtype=np.float64)

    p = np.ascontiguousarray(raw_price, dtype=np.float64)
    rs = np.ascontiguousarray(r_smooth, dtype=np.float64)
    if len(p) != len(rs):
        raise ValueError("Incongruencia dimensional entre raw_price y r_smooth.")
    n = len(p)
    if n == 0:
        return np.array([], dtype=np.float64)

    out = np.empty(n, dtype=np.float64)
    valid_shifts = sorted(set(int(s) for s in shift_indices if 0 < int(s) < n))
    bounds = [0] + valid_shifts + [n]
    log_p = np.log(np.maximum(p, 1e-8))

    for idx_b in range(len(bounds) - 1):
        s_i, e_i = bounds[idx_b], bounds[idx_b + 1]
        if e_i <= s_i:
            continue
        if e_i - s_i == 1:
            out[s_i] = p[s_i]
            continue

        cum_r = np.zeros(e_i - s_i, dtype=np.float64)
        cum_r[1:] = np.cumsum(rs[s_i + 1 : e_i])

        if anchor_mode == "ols_center":
            c_const = float(np.mean(log_p[s_i:e_i] - cum_r))
        else:
            # Re-anclaje exacto al cierre del régimen (t=T en el régimen vigente -> Cliff 0%)
            c_const = float(log_p[e_i - 1] - cum_r[-1])

        out[s_i:e_i] = np.exp(np.clip(cum_r + c_const, -50.0, 50.0))

    return np.ascontiguousarray(out, dtype=np.float64)


class TopologyDiagnostics:
    """
    Diagnóstico Espectral y Geométrico de Caja Blanca sobre el espacio de fase (r, V).
    Opera siempre sobre el Jacobiano crudo J_raw sin amortiguamiento artificial.
    """

    @staticmethod
    def classify_poincare_regime(
        re_max: float,
        re_min: float,
        im_abs: float,
        tol: float = 1e-9,
    ) -> str:
        if abs(re_max) <= tol and abs(re_min) <= tol and im_abs <= tol:
            return "ECUACION_NULA"
        if im_abs > tol:
            if re_max < -tol:
                return "FOCO_ESPIRAL_ESTABLE"
            if re_max > tol:
                return "FOCO_ESPIRAL_INESTABLE"
            return "CENTRO_NEUTRO"
        if re_max < -tol and re_min < -tol:
            return "NODO_ATRACTOR_ESTABLE"
        if re_max <= tol and re_min < -tol:
            return "NODO_ATRACTOR_ESTABLE"
        if re_min < -tol and re_max > tol:
            return "PUNTO_DE_SILLA"
        if re_max > tol and re_min >= -tol:
            return "NODO_REPULSOR_INESTABLE"
        return "CENTRO_NEUTRO"

    @classmethod
    def analyze_jacobian_matrix(
        cls,
        J_raw: np.ndarray,
        coupling_01_norm: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Analiza analíticamente en O(1) un Jacobiano 2x2 J_raw (invariante de escala)."""
        J = np.ascontiguousarray(J_raw, dtype=np.float64)
        if J.shape != (2, 2) or not np.all(np.isfinite(J)):
            return {
                "J_raw": [[0.0, 0.0], [0.0, 0.0]],
                "trace": 0.0,
                "det": 0.0,
                "discriminant": 0.0,
                "re_lambda_max": 0.0,
                "re_lambda_min": 0.0,
                "re_lambda_observable": 0.0,
                "im_lambda_abs": 0.0,
                "orbital_period": None,
                "is_spiral_focus": False,
                "is_lotka_volterra": False,
                "is_hurwitz_stable": False,
                "phase_regime": "ECUACION_NULA",
            }

        tr = float(J[0, 0] + J[1, 1])
        det = float(J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0])
        disc = float(tr * tr - 4.0 * det)

        if disc < -1e-12:
            re_max = 0.5 * tr
            re_min = 0.5 * tr
            im_abs = 0.5 * math.sqrt(-disc)
            period_orb: Optional[float] = float(2.0 * math.pi / im_abs) if im_abs > 1e-6 else None
            is_spiral = True
        else:
            root = math.sqrt(max(0.0, disc))
            re_max = 0.5 * (tr + root)
            re_min = 0.5 * (tr - root)
            im_abs = 0.0
            period_orb = None
            is_spiral = False

        # Observabilidad de Kalman invariante de escala para el canal primario (C = [1, 0]):
        # En pares anisotrópicos (|X| << |Y|), J[0, 1] crudo puede ser < 1e-12 aun con acoplamiento O(1).
        if coupling_01_norm is not None:
            coupled_01 = abs(float(coupling_01_norm)) > 1e-12
        else:
            coupled_01 = (
                abs(float(J[0, 1])) > 1e-12
                or abs(float(J[0, 1]) * float(J[1, 0])) > 1e-20
            )
        re_obs_max = re_max if coupled_01 else float(J[0, 0])

        is_lv = bool((float(J[0, 1]) * float(J[1, 0])) < -1e-12)
        regime = cls.classify_poincare_regime(re_max, re_min, im_abs)

        return {
            "J_raw": J.tolist(),
            "trace": tr,
            "det": det,
            "discriminant": disc,
            "re_lambda_max": float(re_max),
            "re_lambda_min": float(re_min),
            "re_lambda_observable": float(re_obs_max),
            "im_lambda_abs": float(im_abs),
            "orbital_period": period_orb,
            "is_spiral_focus": is_spiral,
            "is_lotka_volterra": is_lv,
            "is_hurwitz_stable": bool(re_obs_max < -1e-9),
            "phase_regime": regime,
        }

    @classmethod
    def extract_raw_jacobian(
        cls,
        x_scaled: np.ndarray,
        x_dot_scaled: np.ndarray,
        has_volume: bool = True,
    ) -> Dict[str, Any]:
        """
        Estima sin censura ni poda el operador lineal local dX/dt = c + J_raw X
        en coordenadas internamente estandarizadas y re-escaladas por semejanza exacta
        J_raw = D * J_tilde * D^{-1} en float64, preservando invarianza de escala total
        incluso en pares micro-escala (1e-9) o anisotrópicos (|X| ~ 1e-6, |Y| ~ 1e6).
        """
        xs = np.ascontiguousarray(x_scaled, dtype=np.float64)
        xds = np.ascontiguousarray(x_dot_scaled, dtype=np.float64)
        n = len(xs)
        if (
            n < 5
            or xs.ndim != 2
            or xs.shape[1] < 2
            or not np.all(np.isfinite(xs))
            or not np.all(np.isfinite(xds))
        ):
            return cls.analyze_jacobian_matrix(
                np.zeros((2, 2), dtype=np.float64), coupling_01_norm=0.0
            )

        mu0 = float(np.mean(xs[:, 0]))
        sig0 = float(np.std(xs[:, 0]))
        mu1 = float(np.mean(xs[:, 1]))
        sig1 = float(np.std(xs[:, 1]))
        tol0 = max(1e-30, 1e-14 * abs(mu0))
        tol1 = max(1e-30, 1e-14 * abs(mu1))

        if sig0 <= tol0:
            return cls.analyze_jacobian_matrix(
                np.zeros((2, 2), dtype=np.float64), coupling_01_norm=0.0
            )

        z0 = (xs[:, 0] - mu0) / sig0
        zd0 = xds[:, 0] / sig0

        if not has_volume or sig1 <= tol1:
            theta_1d = np.column_stack((np.ones(n, dtype=np.float64), z0))
            beta_r, _, _, _ = np.linalg.lstsq(theta_1d, zd0, rcond=None)
            J = np.array([[float(beta_r[1]), 0.0], [0.0, 0.0]], dtype=np.float64)
            return cls.analyze_jacobian_matrix(J, coupling_01_norm=0.0)

        z1 = (xs[:, 1] - mu1) / sig1
        zd = np.column_stack((zd0, xds[:, 1] / sig1))
        theta_z = np.column_stack((np.ones(n, dtype=np.float64), z0, z1))
        # Regularización adimensional infinitesimal (1e-9 * N) solo sobre pendientes [z0, z1]
        reg = np.diag([0.0, 1e-9 * float(n), 1e-9 * float(n)])
        G_z = theta_z.T @ theta_z + reg
        RHS_z = theta_z.T @ zd
        try:
            W_z = np.linalg.solve(G_z, RHS_z)  # shape (3, 2)
        except np.linalg.LinAlgError:
            W_z, _, _, _ = np.linalg.lstsq(theta_z, zd, rcond=None)

        J_tilde = np.ascontiguousarray(W_z[1:3, :].T, dtype=np.float64)
        J_raw = np.array(
            [
                [float(J_tilde[0, 0]), float(J_tilde[0, 1]) * (sig0 / sig1)],
                [float(J_tilde[1, 0]) * (sig1 / sig0), float(J_tilde[1, 1])],
            ],
            dtype=np.float64,
        )
        return cls.analyze_jacobian_matrix(
            J_raw, coupling_01_norm=abs(float(J_tilde[0, 1]))
        )

    @classmethod
    def compute_csd_seismograph(
        cls,
        r_smooth: np.ndarray,
        v_smooth: np.ndarray,
        r_dot: np.ndarray,
        v_dot: np.ndarray,
        subwindow: int = 60,
        late_sessions: int = 25,
        r_raw: Optional[np.ndarray] = None,
        v_raw: Optional[np.ndarray] = None,
        eta_r: float = 0.994,
        eta_v: float = 0.980,
    ) -> Dict[str, Any]:
        """
        Sismógrafo Pre-Ruptura (`CSD_25d` — Critical Slowing Down):
        Evalúa de forma estrictamente causal la trayectoria reciente de Re(lambda_max(J_raw)).
        Cuando `r_raw` (y `v_raw`) están disponibles, ajusta variedades causales de prefijo
        en cada corte `e_pos` (cero fuga temporal desde `> e_pos` y paridad exacta borde-a-borde
        entre la línea base `[-60..-26]` y las últimas `25` sesiones).
        """
        n = len(r_smooth)
        w_len = min(subwindow, max(20, n // 3))
        if n < w_len + 10:
            return {
                "csd_available": False,
                "re_lambda_25d_mean": 0.0,
                "re_lambda_early_mean": 0.0,
                "csd_delta_25d": 0.0,
                "repulsor_pct_25d": 0.0,
                "csd_percentile": 50.0,
            }

        use_prefix_causal = (
            r_raw is not None
            and len(r_raw) == n
            and (v_raw is None or len(v_raw) == n)
        )
        has_vol_base = bool(
            float(np.std(v_raw if (use_prefix_causal and v_raw is not None) else v_smooth)) > 1e-12
        )

        lookback = min(n - w_len, 70 if use_prefix_causal else 120)
        stride_csd = 5 if use_prefix_causal else 2
        end_positions = list(range(n - lookback, n + 1, stride_csd))
        if end_positions[-1] != n:
            end_positions.append(n)

        re_series: List[float] = []
        pos_series: List[int] = []

        for e_pos in end_positions:
            if use_prefix_causal:
                fit_start = max(0, e_pos - max(250, 3 * w_len))
                r_fit = np.ascontiguousarray(r_raw[fit_start:e_pos], dtype=np.float64).copy()
                if len(r_fit) > 1 and r_fit[0] == 0.0:
                    r_fit[0] = r_fit[1]
                t_fit = np.arange(len(r_fit), dtype=np.float64)
                bl_c = ContinuousBlender(eta_r=eta_r, eta_v=eta_v)
                bl_c.fit(t_fit, r_fit, feature_idx=0)
                rs_c, rd_c, _ = bl_c.compute_continuous(0, t_fit)
                if has_vol_base and v_raw is not None:
                    v_fit = np.ascontiguousarray(v_raw[fit_start:e_pos], dtype=np.float64)
                    if float(np.std(v_fit)) > 1e-12:
                        bl_c.fit(t_fit, v_fit, feature_idx=1)
                        vs_c, vd_c, _ = bl_c.compute_continuous(1, t_fit)
                    else:
                        vs_c = np.zeros_like(rs_c)
                        vd_c = np.zeros_like(rd_c)
                else:
                    vs_c = np.zeros_like(rs_c)
                    vd_c = np.zeros_like(rd_c)

                seg_len = min(w_len, len(rs_c))
                r_sl = rs_c[-seg_len:] * 100.0
                rd_sl = rd_c[-seg_len:] * 100.0
                v_sub = vs_c[-seg_len:]
                vd_sub = vd_c[-seg_len:]
            else:
                s_pos = e_pos - w_len
                r_sl = r_smooth[s_pos:e_pos] * 100.0
                rd_sl = r_dot[s_pos:e_pos] * 100.0
                v_sub = v_smooth[s_pos:e_pos]
                vd_sub = v_dot[s_pos:e_pos]

            sig_v = float(np.std(v_sub))
            if has_vol_base and sig_v > 1e-8:
                v_sl = (v_sub - float(np.mean(v_sub))) / sig_v
                vd_sl = vd_sub / sig_v
            else:
                v_sl = np.zeros_like(r_sl)
                vd_sl = np.zeros_like(rd_sl)

            rep_j = cls.extract_raw_jacobian(
                np.column_stack((r_sl, v_sl)),
                np.column_stack((rd_sl, vd_sl)),
                has_volume=has_vol_base and sig_v > 1e-8,
            )
            re_series.append(float(rep_j["re_lambda_max"]))
            pos_series.append(e_pos)

        re_arr = np.asarray(re_series, dtype=np.float64)
        pos_arr = np.asarray(pos_series, dtype=np.int64)

        late_mask = pos_arr > (n - late_sessions)
        early_mask = (pos_arr <= (n - late_sessions)) & (pos_arr >= (n - 2 * late_sessions - 10))

        late_vals = re_arr[late_mask] if np.any(late_mask) else re_arr[-min(5, len(re_arr)) :]
        early_vals = re_arr[early_mask] if np.any(early_mask) else re_arr[: max(1, len(re_arr) // 2)]

        late_mean = float(np.mean(late_vals))
        early_mean = float(np.mean(early_vals))
        repulsor_pct = float(np.mean(late_vals >= 0.0) * 100.0)
        cur_val = float(re_arr[-1])
        pct_rank = float(np.mean(re_arr <= cur_val) * 100.0)

        return {
            "csd_available": True,
            "re_lambda_25d_mean": late_mean,
            "re_lambda_early_mean": early_mean,
            "csd_delta_25d": float(late_mean - early_mean),
            "repulsor_pct_25d": repulsor_pct,
            "csd_percentile": pct_rank,
        }

    @staticmethod
    def fit_conic_fitzgibbon(x: np.ndarray, y: np.ndarray) -> Dict[str, Any]:
        """
        Ajuste algebraico directo de cónicas (Fitzgibbon, Pilu & Fisher 1999) + SVD general
        con normalización isotrópica de Hartley para clasificar:
          - ELIPSE_ORBITAL_CERRADA (b^2 - 4ac < 0 y bajo residuo ortogonal de Sampson)
          - HIPERBOLA_EYECCION_BALISTICA (b^2 - 4ac > 0)
          - PARABOLA_O_TRANSICION
        """
        n = len(x)
        if n < 8 or not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
            return {
                "conic_type": "DEGENERADO",
                "discriminant_b2_4ac": 0.0,
                "sampson_residual": 1.0,
                "ellipse_sampson": 1.5,
                "eccentricity": 1.0,
                "aspect_ratio": 0.0,
            }

        mx, my = float(np.mean(x)), float(np.mean(y))
        sx, sy = float(np.std(x)), float(np.std(y))
        if sx <= max(1e-30, 1e-13 * abs(mx)) or sy <= max(1e-30, 1e-13 * abs(my)):
            return {
                "conic_type": "DEGENERADO",
                "discriminant_b2_4ac": 0.0,
                "sampson_residual": 1.0,
                "ellipse_sampson": 1.5,
                "eccentricity": 1.0,
                "aspect_ratio": 0.0,
            }
        xn = (x - mx) / sx
        yn = (y - my) / sy

        D = np.column_stack((xn * xn, xn * yn, yn * yn, xn, yn, np.ones(n, dtype=np.float64)))
        try:
            _, _, vt = np.linalg.svd(D, full_matrices=False)
            p_gen = vt[-1, :]
        except np.linalg.LinAlgError:
            return {
                "conic_type": "DEGENERADO",
                "discriminant_b2_4ac": 0.0,
                "sampson_residual": 1.0,
                "ellipse_sampson": 1.5,
                "eccentricity": 1.0,
                "aspect_ratio": 0.0,
            }

        a_g, b_g, c_g, d_g, e_g, _ = [float(v) for v in p_gen]
        disc_gen = b_g * b_g - 4.0 * a_g * c_g
        alg_gen = D @ p_gen
        grad_norm = np.sqrt((2.0 * a_g * xn + b_g * yn + d_g) ** 2 + (b_g * xn + 2.0 * c_g * yn + e_g) ** 2) + 1e-8
        sampson_gen = float(np.median(np.abs(alg_gen) / grad_norm))

        D1, D2 = D[:, :3], D[:, 3:]
        S1 = D1.T @ D1
        S2 = D1.T @ D2
        S3 = D2.T @ D2 + np.eye(3, dtype=np.float64) * 1e-9
        C1 = np.array([[0.0, 0.0, 2.0], [0.0, -1.0, 0.0], [2.0, 0.0, 0.0]], dtype=np.float64)

        ellipse_sampson = 1.5
        ecc = 0.99
        aspect = 0.05
        try:
            T_mat = -np.linalg.solve(S3, S2.T)
            M_pre = np.linalg.solve(C1, S1 + S2 @ T_mat)
            eigvals, eigvecs = np.linalg.eig(M_pre)
            eigvecs = np.real(eigvecs)
            cond = 4.0 * eigvecs[0, :] * eigvecs[2, :] - eigvecs[1, :] ** 2
            pos_idx = np.where(cond > 1e-12)[0]
            if len(pos_idx) > 0:
                best_i = pos_idx[int(np.argmin(np.abs(eigvals[pos_idx])))]
                a1 = eigvecs[:, best_i] / math.sqrt(float(cond[best_i]))
                p_ell = np.concatenate([a1, T_mat @ a1])
                ae, be, ce, de, ee, _ = [float(v) for v in p_ell]
                alg_e = D @ p_ell
                gn_e = np.sqrt((2.0 * ae * xn + be * yn + de) ** 2 + (be * xn + 2.0 * ce * yn + ee) ** 2) + 1e-8
                ellipse_sampson = float(np.median(np.abs(alg_e) / gn_e))
                q_eigs = np.sort(np.abs(np.linalg.eigvalsh(np.array([[ae, 0.5 * be], [0.5 * be, ce]]))))
                ratio_sq = float(np.clip(q_eigs[0] / max(float(q_eigs[1]), 1e-12), 0.0, 1.0))
                aspect = math.sqrt(ratio_sq)
                ecc = math.sqrt(max(0.0, 1.0 - ratio_sq))
        except Exception:
            pass

        if disc_gen < -1e-4 and ellipse_sampson < 0.55:
            conic_type = "ELIPSE_ORBITAL_CERRADA"
        elif disc_gen > 1e-4:
            conic_type = "HIPERBOLA_EYECCION_BALISTICA"
        else:
            conic_type = "PARABOLA_O_TRANSICION"

        return {
            "conic_type": conic_type,
            "discriminant_b2_4ac": float(disc_gen),
            "sampson_residual": float(min(sampson_gen, ellipse_sampson)),
            "ellipse_sampson": float(ellipse_sampson),
            "eccentricity": float(ecc),
            "aspect_ratio": float(aspect),
        }

    @classmethod
    def compute_phase_geometry(
        cls,
        r_smooth: np.ndarray,
        v_smooth: np.ndarray,
        r_dot: Optional[np.ndarray] = None,
        v_dot: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        """
        Evalúa la geometría cónica de Fitzgibbon y la Quiralidad Institucional del
        Momento Angular L_z = V*r_dot - r*V_dot sobre el régimen vigente.
        """
        n = len(r_smooth)
        mean_r = float(np.mean(r_smooth)) if n > 0 else 0.0
        mean_v = float(np.mean(v_smooth)) if n > 0 else 0.0
        std_r = float(np.std(r_smooth)) if n > 1 else 0.0
        std_v = float(np.std(v_smooth)) if n > 1 else 0.0
        if (
            n < 10
            or not np.all(np.isfinite(r_smooth))
            or not np.all(np.isfinite(v_smooth))
            or std_r <= max(1e-30, 1e-13 * abs(mean_r))
            or std_v <= max(1e-30, 1e-13 * abs(mean_v))
        ):
            return {
                "conic_type": "DEGENERADO",
                "sampson_residual": 1.0,
                "eccentricity": 1.0,
                "lz_mean": 0.0,
                "lz_instant": 0.0,
                "lz_persistence": 0.5,
                "chirality_label": "NEUTRA_SIN_VOLUMEN",
                "winding_turns": 0.0,
            }

        rn = (r_smooth - mean_r) / std_r
        vn = (v_smooth - mean_v) / std_v
        conic = cls.fit_conic_fitzgibbon(vn, rn)

        if r_dot is not None and v_dot is not None and len(r_dot) == n and len(v_dot) == n:
            rdn = r_dot / std_r
            vdn = v_dot / std_v
            lz_series = vn * rdn - rn * vdn
        else:
            lz_series = vn[:-1] * np.diff(rn) - rn[:-1] * np.diff(vn)

        lz_mean = float(np.mean(lz_series))
        lz_inst = float(lz_series[-1])
        pos_f = float(np.mean(lz_series > 0.0))
        neg_f = float(np.mean(lz_series < 0.0))
        lz_pers = float(max(pos_f, neg_f))

        angles = np.arctan2(rn, vn)
        d_theta = (np.diff(angles) + np.pi) % (2.0 * np.pi) - np.pi
        winding = float(np.sum(np.abs(d_theta)) / (2.0 * np.pi))

        if lz_mean > 1e-6:
            chirality = "ANTIHORARIA_VOLUMEN_LIDER"
        elif lz_mean < -1e-6:
            chirality = "HORARIA_VOLUMEN_TARDIO"
        else:
            chirality = "NEUTRA"

        return {
            "conic_type": conic["conic_type"],
            "discriminant_b2_4ac": conic["discriminant_b2_4ac"],
            "sampson_residual": conic["sampson_residual"],
            "eccentricity": conic["eccentricity"],
            "lz_mean": lz_mean,
            "lz_instant": lz_inst,
            "lz_persistence": lz_pers,
            "chirality_label": chirality,
            "winding_turns": winding,
        }

    @staticmethod
    def compute_multilens_tension(
        close: np.ndarray,
        log_returns: Optional[np.ndarray] = None,
        eta_r: float = 0.994,
    ) -> Dict[str, Any]:
        """
        Tensión Multi-Lente Adimensional (`S5`):
            S_tilde_t = spread_pct(2000v, 1000v, 500v) / sigma_252_pct(t)
        Incluye fallback limpio y determinista cuando len(close) < 2000:
          - N >= 2000: [2000, 1000, 500] (`is_fallback=False`)
          - 1200 <= N < 2000: [N, 1000, 500] (`is_fallback=True`, `adaptive_3lens`)
          - 600 <= N < 1200: [N, max(300, N//2), max(150, N//4)] (`is_fallback=True`)
          - 60 <= N < 600: [N, max(30, N//2)] (`is_fallback=True`)
          - N < 60: retorno neutro sin excepción (`insufficient_history`).
        """
        p = np.ascontiguousarray(close, dtype=np.float64)
        n = len(p)
        if n < 60 or not np.all(np.isfinite(p)) or np.any(p <= 0.0):
            return {
                "tension_s5": 0.0,
                "spread_pct": 0.0,
                "sigma_252_pct": 0.0,
                "lenses_used": [],
                "is_fallback": True,
                "fallback_mode": "insufficient_history",
            }

        if log_returns is not None and len(log_returns) == n:
            lr = np.ascontiguousarray(log_returns, dtype=np.float64)
        else:
            lr = np.zeros(n, dtype=np.float64)
            lr[1:] = np.log(p[1:] / p[:-1])

        if n >= 2000:
            lenses = [2000, 1000, 500]
            is_fb = False
            fb_mode = "canonical_2000_1000_500"
        elif n >= 1200:
            lenses = [n, 1000, 500]
            is_fb = True
            fb_mode = f"adaptive_3lens_{n}_1000_500"
        elif n >= 600:
            lenses = [n, max(300, n // 2), max(150, n // 4)]
            is_fb = True
            fb_mode = "adaptive_3lens_sub1200"
        else:
            lenses = [n, max(30, n // 2)]
            is_fb = True
            fb_mode = "adaptive_2lens_short"

        # Deduplicate preserving descending order
        unique_lenses: List[int] = []
        for lw in lenses:
            if lw not in unique_lenses and lw >= 20:
                unique_lenses.append(int(lw))

        lens_terminals: List[float] = []
        for lw in unique_lenses:
            p_w = p[-lw:]
            r_w = lr[-lw:].copy()
            if len(r_w) > 1 and lw == n and log_returns is None:
                r_w[0] = r_w[1]
            t_w = np.arange(lw, dtype=np.float64)
            bl = ContinuousBlender(eta_r=eta_r)
            bl.fit(t_w, r_w, feature_idx=0)
            r_sm, _, _ = bl.compute_continuous(0, t_w)
            shifts = RegimeShiftDetector(threshold=5.0, drift=0.8).detect(r_w, r_sm)["shift_indices"]
            nom_w = reconstruct_regime_anchored_price(
                p_w, r_sm, shifts, anchor_mode="ols_center"
            )
            lens_terminals.append(float(nom_w[-1]))

        ref_mid = lens_terminals[min(1, len(lens_terminals) - 1)]
        spread_pct = (
            (max(lens_terminals) - min(lens_terminals)) / max(abs(ref_mid), 1e-8) * 100.0
            if len(lens_terminals) >= 2
            else 0.0
        )

        r_tail = lr[1:][-min(252, max(1, n - 1)) :]
        sig_daily = float(np.std(r_tail, ddof=1)) if len(r_tail) >= 2 else 0.0
        sig_252_pct = sig_daily * math.sqrt(252.0) * 100.0
        tension_s5 = float(spread_pct / max(sig_252_pct, 1e-8)) if sig_252_pct > 1e-8 else 0.0

        return {
            "tension_s5": tension_s5,
            "spread_pct": float(spread_pct),
            "sigma_252_pct": float(sig_252_pct),
            "lenses_used": unique_lenses,
            "is_fallback": is_fb,
            "fallback_mode": fb_mode,
        }
