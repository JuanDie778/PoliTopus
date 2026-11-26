# PoliTopus Diagnostic Studio — Shared API & Mathematical Fidelity Contract (`v1.0`)

> **Inmutabilidad estricta:** `app/` vive 100 % fuera de `politopus/`. Ningún archivo en `politopus/`, `data/canonical/`, `docs/PREREGISTRO_*.json`, `reports/gate3_stage1_usa/`, `reports/gate3_stage2_global/`, `pyproject.toml` o `uv.lock` puede ser modificado.

---

## 1. Endpoints HTTP (`ThreadingHTTPServer`, `127.0.0.1:8765`)

- `GET /` -> sirve `app/static/index.html`
- `GET /static/<file>` -> sirve archivos estáticos de `app/static/` (`styles.css`, `charts.js`, `app.js`)
- `GET /api/health` -> estado del servidor, verificación de puente `engine_bridge` y versión
- `GET /api/catalog` -> catálogo completo de series canónicas (`585` `.npz`), presets **"Series Óptimas"**, filtros (países, familias, cadencias, clases causales) y presets de **"Oráculos Sintéticos"**
- `GET /api/series?tensor_id=<ID>` -> datos crudos completos de un tensor `.npz` (o `GET /api/series?oracle_id=<OID>&seed=<INT>&r_cycles=<FLOAT>&zeta=<FLOAT>&n_obs=<INT>&span_yr=<FLOAT>`)
- `POST /api/analyze` -> ejecuta el motor congelado real `politopus/` sobre el tensor (o oráculo) y el tramo `[t_start, t_end]` seleccionado, en modo **Canónico Exacto** o **Afinación en Vivo**
- `GET /api/physics-b/catalog` -> catálogo aislado de la pestaña **"Física B"** (estrictamente `{ESP, GBR, NOR, USA}` + `4` oráculos sintéticos `v3.0`, con `virgin_44_locked: true` y `non_sandbox_files_opened_count: 0`)
- `GET /api/physics-b/inspect?target=<ESP|GBR|NOR|USA|ORACLE_ID>&seed=<INT>` -> devuelve las 4 vistas interactivas de Física B (`marpor_forcing`, `within_term_wear`, `alternation_hazard`, `vote_loss`, `pre_post_1996_contrast`, `firewall_audit`). **Cualquier país fuera de `{ESP, GBR, NOR, USA}` devuelve HTTP `403 Forbidden` (`SANDBOX_FIREWALL_BLOCKED`) con `non_sandbox_files_opened_count == 0`.**

---

## 2. Esquema JSON de `GET /api/catalog`

```json
{
  "total_tensors": 585,
  "countries": ["ARG", "AUS", "..."],
  "families": ["EAD_DYAD_APPROVAL_QUARTERLY", "..."],
  "clocks": ["quarterly", "biennial", "annual", "electoral"],
  "presets": [
    {
      "id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
      "kind": "canonical",
      "title": "USA · Aprobación Ejecutiva Gallup (Trimestral, N=313)",
      "badge": "Tipo A · ESPECTRAL · N=313",
      "group": "USA_OPTIMAS",
      "why": "Serie trimestral continua más larga de EE. UU. (1945–2025, 313 obs); ideal para validar intuición de ciclos presidenciales y desgaste.",
      "recommended_window": [1945.0, 2025.0],
      "tensor_id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
      "country_iso3": "USA",
      "family": "USA_EXEC_APPROVAL_QUARTERLY",
      "clock_type": "quarterly",
      "causal_class": "A",
      "n_obs": 313,
      "year_start": 1945,
      "year_end": 2025
    }
  ],
  "oracle_presets": [
    {
      "oracle_id": "P1_DAMPED",
      "title": "Oráculo P1 · Oscilador Armónico Amortiguado 2D (Verdad Conocida)",
      "description": "Ciclo real con amortiguamiento conocido (T = span/r_cycles, L_z > 0). Sirve como calibrador visual para comprobar cómo responde PoliTopus cuando SÍ hay ciclo.",
      "default_params": {"n_obs": 120, "span_yr": 60.0, "r_cycles": 3.2, "zeta": 0.08, "regime": "GSJS_OPT", "seed": 20261120}
    },
    {
      "oracle_id": "P2_THERMOSTAT",
      "title": "Oráculo P2 · Termostato Wlezien Acoplado (Mood -> Policy)",
      "description": "Retroalimentación termostática ciudadana-élite con liderazgo causal (L_z > 0).",
      "default_params": {"n_obs": 120, "span_yr": 60.0, "r_cycles": 3.2, "zeta": 0.08, "regime": "GSJS_OPT", "seed": 20261120}
    },
    {
      "oracle_id": "P3_HOPF",
      "title": "Oráculo P3 · Ciclo Límite No Lineal Hopf / Stuart-Landau",
      "description": "Órbita límite autosostenida no lineal (L3_HOPF) para verificar detección de no linealidad.",
      "default_params": {"n_obs": 120, "span_yr": 60.0, "r_cycles": 3.2, "zeta": 0.0, "regime": "GSJS_OPT", "seed": 20261120}
    },
    {
      "oracle_id": "N2_OU1D",
      "title": "Oráculo Nulo N2 · Ruido Rojo Ornstein-Uhlenbeck (Sin Ciclo)",
      "description": "Deriva markoviana pura L0 sin oscilador. Muestra cómo se ve una serie sin ciclo real.",
      "default_params": {"n_obs": 120, "span_yr": 60.0, "r_cycles": 3.2, "zeta": 0.5, "regime": "GSJS_OPT", "seed": 20261120}
    }
  ],
  "tensors": [
    {
      "tensor_id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
      "relpath": "data/canonical/by_country/USA/USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2.npz",
      "country_iso3": "USA",
      "family": "USA_EXEC_APPROVAL_QUARTERLY",
      "clock_type": "quarterly",
      "regime_rule": "RC",
      "verdict": "ESPECTRAL",
      "split_visibility": "MIXED_S1_AND_S3_QUARANTINED",
      "n_obs": 313,
      "n_channels": 3,
      "year_start": 1945,
      "year_end": 2025,
      "t_start": 1945.25,
      "t_end": 2025.0,
      "is_rc_full": true,
      "stage2_tag": "USA_BENCHMARK | L0_OU_DIAG"
    }
  ]
}
```

---

## 3. Esquema JSON de `GET /api/series`

```json
{
  "kind": "canonical",
  "tensor_id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
  "country_iso3": "USA",
  "family": "USA_EXEC_APPROVAL_QUARTERLY",
  "clock_type": "quarterly",
  "causal_class": "A",
  "verdict": "ESPECTRAL",
  "se_semantics": "sampling_error",
  "n_obs": 313,
  "t_min": 1945.25,
  "t_max": 2025.0,
  "span_yr": 79.75,
  "t_years": [1945.25, "..."],
  "year_ref": [1945, "..."],
  "dt_prev": [0.0, 0.25, "..."],
  "exog_shock_flag": [0, 0, "..."],
  "channels": [
    {
      "index": 0,
      "name": "gallup_net_approval",
      "causal_class": "A",
      "se_semantics": "sampling_error",
      "deterministic_counter": false,
      "wsindy_derivative_allowed": true,
      "logit_applied": false,
      "snr_db": 18.143,
      "n_eff_raw": 28.259,
      "values_raw": [12.4, "..."],
      "values_unbounded": [12.4, "..."],
      "se": [3.1, "..."]
    }
  ],
  "canonical_plane": {
    "plane_id": "f8_gallup_approval_vs_exec_stock",
    "pair_mode": "conjugate_2d",
    "channel_names": ["gallup_net_approval", "exec_exp_stock_qtr_d8yr"],
    "is_derived": false,
    "hypotheses": ["H1a", "H1b", "H1d"]
  },
  "quality_summary": {
    "m1_tier": "ESPECTRAL",
    "m2_grid_class": "irregular",
    "m2_mean_dt_yr": 0.2556,
    "m2_max_gap_yr": 0.75,
    "m2_cv_dt": 0.1647,
    "m5_min_snr_db": 18.143,
    "m5_min_n_eff_raw": 3.162
  },
  "context_overlays": {
    "cabinet_episodes": [
      {
        "episode_id": "DPI_USA_1977_1",
        "start_t": 1977.0,
        "end_t": 1981.0,
        "bloc_sign": -1.0,
        "turnover": true,
        "divided_gov": false,
        "coalition": false,
        "minority": false,
        "source_kind": "DPI"
      }
    ],
    "pelt_breaks": {
      "primary_break_year": 1973.5,
      "delta_bic": -18.4,
      "multi_break_years": [1966, 1973, 1994, 2006]
    },
    "sealed_reference": {
      "source": "STAGE2_3A | STAGE2_3B6 | STAGE2_USA_BENCHMARK | STAGE1_USA | NONE",
      "summary": {}
    }
  },
  "oracle_truth": null
}
```
*(Nota: todos los `NaN`/`Inf` se serializan como `null` JSON estricto RFC 8259.)*

---

## 4. Esquema JSON de `POST /api/analyze`

### Request Body
```json
{
  "kind": "canonical",
  "tensor_id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
  "oracle": null,
  "t_start": 1945.25,
  "t_end": 2025.0,
  "canonical_mode": true,
  "surrogate_speed": "canonical",
  "overrides": {
    "use_raw_instead_of_unbounded": false,
    "custom_channels": null,
    "pair_mode": null,
    "noise_regime": "GSJS",
    "spline_lambda_scale": 1.0,
    "wsindy_min_nobs": 28,
    "wsindy_n_test_funcs": 28,
    "wsindy_support_frac": 0.16,
    "wsindy_stlsq_thresholds": [0.05, 0.14, 0.28],
    "gls_min_cycles_in_span": 1.75,
    "gls_nyquist_factor": 0.55,
    "compute_wwz": true,
    "run_exploratory_extremes": true
  }
}
```
- `surrogate_speed`: `"canonical"` (usa `199/249/60` exactos de `Gate2Config`) o `"fast"` (`49/49/40` para exploración ágil mientras se mueven sliders).
- Si `canonical_mode == true` y no hay recorte de ventana ni cambios de hiperparámetros ni `surrogate_speed == "fast"`, `mode_badge` devuelve `"CANONICO_EXACTO"`; si se recortó la ventana `[t_start, t_end]` pero `Gate2Config` sigue canónico, devuelve `"CANONICO_RECORTADO"`; si se modificó cualquier perilla o `custom_channels` o `surrogate_speed == "fast"`, devuelve `"MODO_AJUSTE"`.

### Response Body
```json
{
  "meta": {
    "tensor_id": "...",
    "mode_badge": "CANONICO_EXACTO",
    "is_window_cropped": false,
    "modified_params": [],
    "runtime_ms": 182.4,
    "n_obs": 313,
    "span_yr": 79.75,
    "t_start": 1945.25,
    "t_end": 2025.0,
    "plane_id": "f8_gallup_approval_vs_exec_stock",
    "pair_mode": "conjugate_2d",
    "axis_labels": ["gallup_net_approval", "exec_exp_stock_qtr_d8yr"],
    "causal_class": "A",
    "bridge_mode": "live_verified",
    "warnings": []
  },
  "verdict": {
    "cycle_detected": false,
    "regime_class": "OVERDAMPED_OR_RED_NOISE",
    "wsindy_physical_regime": "OVERDAMPED_MARKOV_DRIFT_L0",
    "selected_library": "L0_OU_DIAG",
    "selected_bic": 0.1097,
    "p_gls": 0.04,
    "gls_peak_period_yr": 16.0,
    "wsindy_linear_period_yr": 22.5,
    "lz_trap_conjugate": -0.22129,
    "lz_trap_observed_xy": -0.22129,
    "chirality_p_value": 0.175,
    "winding_turns": 2.41,
    "conic_type": "ELIPSE",
    "poincare_regime": "ESTABLE_ESPIRAL",
    "sampson_residual": 0.124,
    "bag_prob_complex": 0.9167,
    "horseshoe_detected": false,
    "horseshoe_gamma": 0.0,
    "horseshoe_p_value": 1.0,
    "neff_residual_shared": 64.2
  },
  "engine_raw": {
    "decision": {},
    "gls": {},
    "wwz": {},
    "geometry": {},
    "wsindy": {},
    "extremes": {}
  },
  "series_overlay": {
    "t_years": [1945.25, "..."],
    "x0_raw": ["..."],
    "x1_raw": ["..."],
    "x0_detrended": ["..."],
    "x1_detrended": ["..."],
    "x0_smooth": ["..."],
    "x1_smooth": ["..."],
    "dx0_dt": ["..."],
    "dx1_dt": ["..."],
    "ode_1step_t": ["..."],
    "ode_1step_x0": ["..."],
    "ode_1step_x1": ["..."],
    "ode_1step_residual_x0": ["..."],
    "ode_1step_r2": 0.842
  },
  "phase_portrait": {
    "plane_kind": "observed_conjugate_xy",
    "u_label": "gallup_net_approval (detrend + spline)",
    "v_label": "exec_exp_stock_qtr_d8yr (detrend + spline)",
    "t_years": ["..."],
    "u_raw_norm": ["..."],
    "v_raw_norm": ["..."],
    "u_smooth_norm": ["..."],
    "v_smooth_norm": ["..."],
    "du_dt": ["..."],
    "dv_dt": ["..."],
    "conic_curve": {"x": ["..."], "y": ["..."], "conic_type": "ELIPSE", "sampson_residual": 0.12},
    "jacobian_2x2": [[-0.12, -0.31], [0.28, -0.09]],
    "jacobian_eigenvalues": [{"re": -0.105, "im": 0.294}, {"re": -0.105, "im": -0.294}],
    "vector_field": {
      "grid_x": ["..."],
      "grid_y": ["..."],
      "vx": ["..."],
      "vy": ["..."],
      "speed": ["..."]
    }
  },
  "symbolic_odes": {
    "mode": "conjugate_2d",
    "selected_library": "L0_OU_DIAG",
    "selected_threshold": 0.14,
    "selected_latex": ["\\frac{dX}{dt} = -0.214 X", "\\frac{dY}{dt} = -0.118 Y"],
    "selected_plain": ["dX/dt = -0.214*X", "dY/dt = -0.118*Y"],
    "selected_coefficients": {"eq0": {"1": 0.0, "X": -0.214}, "eq1": {"1": 0.0, "Y": -0.118}},
    "candidate_models": [
      {
        "library": "L0_OU_DIAG",
        "proposed_library": "L0_OU_DIAG",
        "threshold": 0.14,
        "k_params": 2,
        "rss": 14.2,
        "bic": 0.1097,
        "is_selected": true,
        "latex": ["..."],
        "plain": ["..."]
      }
    ],
    "inclusion_probabilities": {"X_eq0": 0.95},
    "active_esindy_terms": ["X_eq0"]
  },
  "spectral": {
    "freqs_cpy": ["..."],
    "periods_yr": ["..."],
    "power_obs": ["..."],
    "z_obs_smooth": ["..."],
    "z_null_mean": ["..."],
    "z_null_q95": ["..."],
    "ratio_obs": ["..."],
    "peak_freq_cpy": 0.0625,
    "peak_period_yr": 16.0,
    "p_value": 0.04,
    "wwz": {
      "available": true,
      "tau_years": ["..."],
      "periods_yr": ["..."],
      "z_matrix": [["..."]],
      "ridge_period_yr": ["..."],
      "wwz_max": 12.4,
      "coi_valid_fraction": 0.72
    }
  },
  "horseshoe": {
    "evaluated": true,
    "i_norm": ["..."],
    "p_norm": ["..."],
    "t_years": ["..."],
    "curve_i": ["..."],
    "curve_p": ["..."],
    "vertex_ic": -0.12,
    "gamma_d2p_di2": 0.737,
    "t_hac": 2.48,
    "lind_mehlum_two_poles": true,
    "p_value": 0.08,
    "horseshoe_detected": false
  },
  "sealed_comparison": {
    "available": true,
    "source": "STAGE2_USA_BENCHMARK",
    "sealed_values": {}
  },
  "diagnostic_hints": [
    "Lista breve de pistas físicas objetivas generadas a partir de los resultados reales (ej. submuestreo N<28, diferencia L0 vs L1 por BIC, brecha T_GLS vs T_ODE, signos de paridad)."
  ]
}
```
