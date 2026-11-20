import logging
import time
import warnings
from typing import Any, Dict, Optional, Tuple

import numpy as np
from scipy.interpolate import UnivariateSpline

logger = logging.getLogger(__name__)


def fit_natural_cubic_on_knots(
    t_fit: np.ndarray,
    y_fit: np.ndarray,
    w_fit: np.ndarray,
    knots_all: np.ndarray,
    t_eval: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Construye y evalúa el Spline Cúbico Natural exacto (S''(t_0) = S''(t_end) = 0,
    Hastie, Tibshirani & Friedman ESL §5.2.1) sobre los mismos nodos interiores
    descubiertos por FITPACK y los pesos de Memoria Líquida `w_fit`.
    """
    te = t_fit if t_eval is None else np.ascontiguousarray(t_eval, dtype=np.float64)
    n_fit = len(t_fit)
    if n_fit < 2 or float(np.std(y_fit)) < 1e-15:
        val = float(np.mean(y_fit)) if n_fit > 0 else 0.0
        return (
            np.full(len(te), val, dtype=np.float64),
            np.zeros(len(te), dtype=np.float64),
            np.zeros(len(te), dtype=np.float64),
        )

    t0, t1 = float(t_fit[0]), float(t_fit[-1])
    span = max(t1 - t0, 1e-12)
    u_fit = (t_fit - t0) / span
    u_ev = (te - t0) / span
    ku = (np.asarray(knots_all, dtype=np.float64) - t0) / span

    if len(ku) <= 2:
        X_lin = np.column_stack((np.ones(n_fit, dtype=np.float64), u_fit))
        beta_lin, _, _, _ = np.linalg.lstsq(X_lin * w_fit[:, None], y_fit * w_fit, rcond=None)
        ys = float(beta_lin[0]) + float(beta_lin[1]) * u_ev
        dy = np.full(len(te), float(beta_lin[1]) / span, dtype=np.float64)
        d2y = np.zeros(len(te), dtype=np.float64)
        return (
            np.ascontiguousarray(ys, dtype=np.float64),
            dy,
            d2y,
        )

    denom = np.maximum(ku[-1] - ku[:-1], 1e-12)[None, :]

    diff_fit = np.maximum(0.0, u_fit[:, None] - ku[:-1][None, :])
    d_fit = (diff_fit ** 3) / denom
    n_extra_fit = d_fit[:, :-1] - d_fit[:, -1:]
    X_design = np.column_stack((np.ones(n_fit, dtype=np.float64), u_fit, n_extra_fit))
    beta, _, _, _ = np.linalg.lstsq(X_design * w_fit[:, None], y_fit * w_fit, rcond=None)

    diff_ev = np.maximum(0.0, u_ev[:, None] - ku[:-1][None, :])
    d_ev = (diff_ev ** 3) / denom
    d1_ev = 3.0 * (diff_ev ** 2) / denom
    d2_ev = 6.0 * diff_ev / denom

    n_extra_ev = d_ev[:, :-1] - d_ev[:, -1:]
    n1_ev = d1_ev[:, :-1] - d1_ev[:, -1:]
    n2_ev = d2_ev[:, :-1] - d2_ev[:, -1:]

    X_ev = np.column_stack((np.ones(len(te), dtype=np.float64), u_ev, n_extra_ev))
    ys = X_ev @ beta
    dy = (float(beta[1]) + n1_ev @ beta[2:]) / span
    d2y = (n2_ev @ beta[2:]) / (span ** 2)
    return (
        np.ascontiguousarray(ys, dtype=np.float64),
        np.ascontiguousarray(dy, dtype=np.float64),
        np.ascontiguousarray(d2y, dtype=np.float64),
    )


class ContinuousBlender:
    """
    Capa 2: Suavizado Topológico Invariante de Escala (KineTopus 2.0-Core — S1 WRSS_cubic).
    Transforma datos discretos ruidosos en variedades C^2 mediante:
      - Memoria Líquida estrictamente causal normalizada en media cuadrática (RMS = 1).
      - Polinomio cúbico ponderado P_3*(tau) resuelto por QR en soporte estandarizado tau
        (evitando mal condicionamiento de Vandermonde en índices globales grandes).
      - Factor de suavizado invariante s = eta * WRSS_cubic (defaults verificados en DEV:
        eta_r = 0.994 en canal 0, eta_v = 0.980 en canal 1), desacoplado de FFT.
      - Soporte dual de frontera: 'not-a-knot' (curvatura viva) y 'natural_launch' (S''(T)=0).
    """

    def __init__(
        self,
        tolerance: float = 0.5,
        eta_r: float = 0.994,
        eta_v: float = 0.980,
        bc_mode: str = "not-a-knot",
    ):
        if bc_mode not in ("not-a-knot", "natural_launch"):
            raise ValueError(f"bc_mode inválido '{bc_mode}'. Use 'not-a-knot' o 'natural_launch'.")
        self.tol = float(tolerance)
        self.eta_r = float(eta_r)
        self.eta_v = float(eta_v)
        self.bc_mode = bc_mode
        self._models: Dict[int, UnivariateSpline] = {}
        self._fit_data: Dict[int, Dict[str, np.ndarray]] = {}
        self._telemetry: Dict[int, Dict[str, Any]] = {}

    @staticmethod
    def compute_causal_liquid_weights(y: np.ndarray) -> np.ndarray:
        """
        Calcula pesos de Memoria Líquida estrictamente causales (cero look-ahead en [:30])
        con regularización homogénea invariante de escala, atenuación instantánea ante saltos
        extremos y normalización cuadrática RMS exacta:
            (1/N) * sum(w_i^2) == 1.0,   w(c * y) == w(y) para todo c > 0.
        """
        n = len(y)
        w = np.ones(n, dtype=np.float64)
        if n < 3 or float(np.std(y)) == 0.0:
            return w

        diff_y = np.diff(y)
        alpha = 2.0 / (30.0 + 1.0)
        sum_sq = 0.0
        d0_sq = 0.5 * (float(diff_y[0]) ** 2)
        run_sq = d0_sq
        if run_sq > 0.0:
            var_t = d0_sq
            w[0] = 1.0 / (np.sqrt(var_t) + 1e-6 * np.sqrt(run_sq))
        else:
            var_t = 0.0
            w[0] = 1.0

        for i in range(1, n):
            inst_var = 0.5 * (float(diff_y[i - 1]) ** 2)
            if i <= 30:
                sum_sq += inst_var
                run_sq = sum_sq / float(i)
                var_t = run_sq
            else:
                run_sq = alpha * inst_var + (1.0 - alpha) * run_sq
                var_t = alpha * inst_var + (1.0 - alpha) * var_t

            if run_sq > 0.0:
                var_floor = 1e-12 * run_sq
                eps_scale = 1e-6 * np.sqrt(run_sq)
                # Guardia reactiva instantánea ante salto extremo en la vela i
                eff_var = max(var_t, 0.25 * inst_var, var_floor)
                w[i] = 1.0 / (np.sqrt(eff_var) + eps_scale)
            else:
                w[i] = 1.0

        rms_w = float(np.sqrt(np.mean(w * w)))
        if rms_w > 0.0 and np.isfinite(rms_w):
            w = w / rms_w
        return np.ascontiguousarray(w, dtype=np.float64)

    @staticmethod
    def compute_wrss_cubic_qr(t: np.ndarray, y: np.ndarray, w: np.ndarray) -> Tuple[float, np.ndarray]:
        """
        Calcula WRSS_cubic = sum((w * (y - P_3*(tau)))^2) resolviendo mínimos cuadrados
        ponderados por QR sobre tau = (t - mean(t)) / std(t) bien condicionado.
        """
        n = len(y)
        if n <= 4:
            return 0.0, y.copy()
        t_mean = float(np.mean(t))
        t_std = max(float(np.std(t)), 1e-12)
        tau = (t - t_mean) / t_std
        V_tau = np.column_stack(
            (
                np.ones(n, dtype=np.float64),
                tau,
                tau * tau,
                tau * tau * tau,
            )
        )
        coeffs, _, _, _ = np.linalg.lstsq(V_tau * w[:, None], y * w, rcond=None)
        y_cubic = np.ascontiguousarray(V_tau @ coeffs, dtype=np.float64)
        wrss = float(np.sum((w * (y - y_cubic)) ** 2))
        return max(wrss, 0.0), y_cubic

    def fit(
        self,
        t: np.ndarray,
        y: np.ndarray,
        dominant_periods: Optional[np.ndarray] = None,
        feature_idx: int = 0,
        eta_override: Optional[float] = None,
    ) -> dict:
        """
        Ajusta la variedad C^2 invariante de escala sobre (t, y) en np.float64.
        `dominant_periods` se acepta por retrocompatibilidad de firma pero está desacoplado de `s`.
        """
        start_t = time.perf_counter()
        if not isinstance(y, np.ndarray) or y.dtype != np.float64:
            raise TypeError(f"Regla de RAM (16GB): El input `y` debe ser np.float64. Recibido {type(y)}")
        if not isinstance(t, np.ndarray) or t.dtype != np.float64:
            raise TypeError("Regla de RAM (16GB): El input `t` debe ser np.float64.")

        n = len(y)
        if n < 2:
            raise ValueError("ContinuousBlender requiere al menos 2 muestras para ajustar un spline.")

        deg_k = min(3, n - 1)
        w = self.compute_causal_liquid_weights(y)
        wrss_cubic, y_cubic = self.compute_wrss_cubic_qr(t, y, w)
        eta_base = float(eta_override) if eta_override is not None else (
            self.eta_r if feature_idx == 0 else self.eta_v
        )

        y_std = float(np.std(y))
        is_flat = y_std == 0.0 or not np.isfinite(y_std)
        w_mean_y = float(np.sum((w * w) * y) / max(float(np.sum(w * w)), 1e-30))
        wtss = float(np.sum((w * (y - w_mean_y)) ** 2))
        is_exact_cubic = (not is_flat) and (wrss_cubic <= max(1e-24, 1e-22 * wtss))
        high_snr_wave = False

        if is_flat:
            s_used = 1.0
        elif is_exact_cubic:
            s_used = 0.0
        elif n >= 6 and eta_override is None:
            d2 = np.diff(y, n=2)
            w_st = np.minimum(np.minimum(w[:-2], w[1:-1]), w[2:])
            s_noise = float(np.sum((w_st * d2) ** 2) / 6.0 * (float(n) / float(n - 2)))
            s_eff_noise = s_noise
            if n >= 8:
                d4 = np.diff(y, n=4)
                w_st4 = np.minimum(
                    np.minimum(np.minimum(w[:-4], w[1:-3]), np.minimum(w[2:-2], w[3:-1])),
                    w[4:],
                )
                s_noise_d4 = float(np.sum((w_st4 * d4) ** 2) / 70.0 * (float(n) / float(n - 4)))
                # En ondas suaves C^4 (ej. ciclos T >= 6 muestras), s_noise_d4 << s_noise,
                # mientras en procesos estocásticos rugosos (474 episodios DEV: min s4/s2 = 0.728) s4 ~ s2.
                if s_noise_d4 < 0.25 * s_noise:
                    s_eff_noise = s_noise_d4
            snr_thresh = 0.35 if feature_idx == 0 else 0.025
            if s_eff_noise < snr_thresh * wrss_cubic:
                high_snr_wave = True
                s_used = min(eta_base * wrss_cubic, max(1.15 * s_eff_noise, 1e-24 * max(wtss, 1.0)))
            else:
                s_used = eta_base * wrss_cubic
        else:
            s_used = eta_base * wrss_cubic

        def _fit_spline_quiet(s_val: float, k_deg: int) -> UnivariateSpline:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                return UnivariateSpline(t, y, w=w, s=s_val, k=k_deg)

        def _band_penalty(k_val: int, lo_k: int, hi_k: int) -> Tuple[int, int]:
            # Prioridad lexicográfica: (0 si k_val >= 1 else 1, distancia a [lo_k, hi_k])
            zero_pen = 1 if k_val == 0 else 0
            if k_val < lo_k:
                return (zero_pen, lo_k - k_val)
            if k_val > hi_k:
                return (zero_pen, k_val - hi_k)
            return (0, 0)

        try:
            spline = _fit_spline_quiet(s_used, deg_k)
            knots_all = np.asarray(spline.get_knots(), dtype=np.float64)
            n_int_knots = max(0, len(knots_all) - 2)

            # Control topológico suave anti-colapso / anti-explosión (solo si eta_override es None)
            if (
                eta_override is None
                and (not is_flat)
                and (not is_exact_cubic)
                and (not high_snr_wave)
                and deg_k == 3
                and n >= 120
            ):
                min_knots = 2 if n < 800 else 3
                max_knots = max(18, min(36, n // 50))
                eta_lo, eta_hi = 0.80, 0.9999
                eta_cur = eta_base
                best_pen = _band_penalty(n_int_knots, min_knots, max_knots)

                if n_int_knots < min_knots:
                    eta_hi = eta_cur
                    for _ in range(6):
                        eta_cur = 0.5 * (eta_lo + eta_hi)
                        s_try = eta_cur * wrss_cubic
                        sp_try = _fit_spline_quiet(s_try, 3)
                        k_try = max(0, len(sp_try.get_knots()) - 2)
                        cand_pen = _band_penalty(k_try, min_knots, max_knots)
                        if cand_pen <= best_pen:
                            best_pen = cand_pen
                            spline, s_used, n_int_knots = sp_try, s_try, k_try
                        if min_knots <= k_try <= max_knots:
                            break
                        elif k_try < min_knots:
                            eta_hi = eta_cur
                        else:
                            eta_lo = eta_cur
                elif n_int_knots > max_knots:
                    eta_lo = eta_cur
                    for _ in range(6):
                        eta_cur = 0.5 * (eta_lo + eta_hi)
                        s_try = eta_cur * wrss_cubic
                        sp_try = _fit_spline_quiet(s_try, 3)
                        k_try = max(0, len(sp_try.get_knots()) - 2)
                        cand_pen = _band_penalty(k_try, min_knots, max_knots)
                        if cand_pen <= best_pen:
                            best_pen = cand_pen
                            spline, s_used, n_int_knots = sp_try, s_try, k_try
                        if min_knots <= k_try <= max_knots:
                            break
                        elif k_try > max_knots:
                            eta_lo = eta_cur
                        else:
                            eta_hi = eta_cur

            knots_final = np.asarray(spline.get_knots(), dtype=np.float64)
            n_int_knots = max(0, len(knots_final) - 2)
            df_eff = int(min(n, n_int_knots + 4))

            self._models[feature_idx] = spline
            self._fit_data[feature_idx] = {
                "t": np.ascontiguousarray(t, dtype=np.float64),
                "y": np.ascontiguousarray(y, dtype=np.float64),
                "w": w,
                "knots": knots_final,
                "y_cubic": y_cubic,
            }

            y_smooth = np.ascontiguousarray(spline(t), dtype=np.float64)
            mse = float(np.mean((y - y_smooth) ** 2))
            runtime = (time.perf_counter() - start_t) * 1000.0

            telemetry = {
                "mse": mse,
                "runtime_ms": float(runtime),
                "s_used": float(s_used),
                "wrss_cubic": float(wrss_cubic),
                "n_interior_knots": int(n_int_knots),
                "df_eff": df_eff,
            }
            self._telemetry[feature_idx] = telemetry
            logger.info(
                f"Topología ajustada para feature {feature_idx}. s={s_used:.5g} | "
                f"knots={n_int_knots} | MSE={mse:.6f}"
            )
            return telemetry
        except Exception as e:
            logger.error(f"Fallo matemático al ajustar spline en feature {feature_idx}: {e}")
            raise

    def get_telemetry(self, feature_idx: int = 0) -> Dict[str, Any]:
        """Devuelve la telemetría completa del último ajuste para `feature_idx`."""
        return dict(self._telemetry.get(feature_idx, {}))

    def compute_natural_launch(
        self, feature_idx: int, t: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Evalúa la variedad C^2 con condición de frontera natural S''(t_0) = S''(t_end) = 0
        sobre los mismos nodos interiores descubiertos en `fit()`, suprimiendo el látigo Not-a-Knot.
        """
        if feature_idx not in self._fit_data:
            raise ValueError(f"Feature {feature_idx} no ha recibido fit().")
        fd = self._fit_data[feature_idx]
        return fit_natural_cubic_on_knots(fd["t"], fd["y"], fd["w"], fd["knots"], t_eval=t)

    def compute_continuous(
        self,
        feature_idx: int,
        t: np.ndarray,
        bc_mode: Optional[str] = None,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Evalúa posición y primera/segunda derivadas analíticas sobre la variedad continua.
        """
        if feature_idx not in self._models:
            raise ValueError(f"Feature {feature_idx} no ha recibido fit().")

        mode = self.bc_mode if bc_mode is None else bc_mode
        if mode == "natural_launch":
            return self.compute_natural_launch(feature_idx, t)
        if mode != "not-a-knot":
            raise ValueError(f"bc_mode inválido '{mode}'. Use 'not-a-knot' o 'natural_launch'.")

        spline = self._models[feature_idx]
        n = len(t)
        deg_k = spline._data[5] if hasattr(spline, "_data") and len(spline._data) > 5 else 3

        y_smooth = np.ascontiguousarray(spline(t), dtype=np.float64)
        dy_dt = (
            np.ascontiguousarray(spline.derivative(n=1)(t), dtype=np.float64)
            if deg_k >= 1
            else np.zeros(n, dtype=np.float64)
        )
        d2y_dt2 = (
            np.ascontiguousarray(spline.derivative(n=2)(t), dtype=np.float64)
            if deg_k >= 2
            else np.zeros(n, dtype=np.float64)
        )
        return y_smooth, dy_dt, d2y_dt2
