# Apéndice Metodológico y de Replicación Abierta: Validación en Oráculos Sintéticos (`Gate 2 v2.0`), Radiografía *Ex-Ante* de `47` Países y Protocolo Reproducible (`PoliTopus v2.0.3`)

> **Trazabilidad de Fuentes (100 % Verificada en Artefactos JSON Commiteados):** Todas las tablas, intervalos de confianza y conteos de este apéndice provienen exclusivamente de seis artefactos auditados en la rama `overnight/v2.0.3-hardening`, generados con **cero lecturas en `S2_OOS`** (`s2_oos_files_opened_count == 0`):
> 1. `reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json` (`schema_version = "gate2_v2_0_calibration_v2.0"`, `master_seed = 20261120`, `n_replicates_per_cell = 1000`, `plane_registry_v20_sha256 = "fc253ff78bd9daaf9ac7716cf07e638ca5599578d70c778bcae37f9dcbc04a77"`, `s2_oos_tensors_accessed = 0`).
> 2. `reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.json` (`schema_version = "gate2_v2_0_power_and_benchmark_v1.0"`, `wave_task = "W1-A"`, `master_seed = 20261120`, `n_replicates_per_cell = 1000`, `workers_used = 4`, `elapsed_seconds = 2794.113`, `s2_oos_files_opened_count = 0`).
> 3. `reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.json` (`schema_version = "gate2_v2_0_sensitivity_sweep_v1.0"`, `wave_task = "W2-A"`, `master_seed = 20261120`, `workers_used = 4`, `elapsed_seconds = 3981.7`, `s2_oos_files_opened_count = 0`, `s2_oos_tensors_accessed = 0`).
> 4. `reports/overnight/level1_coverage_readiness.json` (`schema_version = "level1_coverage_readiness_v1.0"`, `task_id = "W1-B"`, `s2_oos_files_opened_count = 0`, `npz_files_opened_count = 0`, `parquet_files_opened_count = 0`, `raw_data_files_opened_count = 0`).
> 5. `reports/overnight/perf_benchmark_47p.json` (`schema_version = "perf_benchmark_47p_v1.0"`, `task_id = "W2-B"`, `s2_oos_files_opened_count = 0`, `synthetic_bundle_only = true`).
> 6. `reports/data_steward/artifacts/audit_gate1_v2_0a_certification.json` (`schema_version = "data_steward_gate1_v2_0a_certification_1.0"`, `s2_oos_state_values_read = 0`, `375/375` tensores `v1.2b` intactos bit a bit, Red Team `V1–V20` = `20/20 PASS_ZERO_LEAKS`).

---

## A.1 Control Maestro de Falsos Positivos (`N1..N12` + `N10_v2` + `N11`) con IC 95 % de Wilson

### A.1.1 Herencia Inmutable `v1.2` (`N1..N6`, `N9`) y Certificación Aditiva `Gate 2 v2.0` (`N7`, `N8`, `N10_v2`, `N11`, `N12`)
Por mandato de inmutabilidad (`AGENTS.md` §2), los `16` módulos de motor `v1.2` y sus umbrales base contra ruido coloreado continuo y subrogados de fase (`N1..N6` y `N9`, sellados en `docs/PREREGISTRO_v1.2_USA.json`) permanecen congelados bit a bit sin recalibración oportunista. Sobre esa base intacta, `Gate 2 v2.0` (`1,000` réplicas Monte Carlo por celda, `master_seed = 20261120`) somete los `4` módulos aditivos `v2.0` (`planes_v2.py`, `seismograph_v2.py`, `sync_v2.py`, `panel_fe_v2.py`) a los cinco oráculos nulos adversarios que gobiernan `Stage 2 Global`: **`N7_WDI_MACRO_RETROSPECTIVE`**, **`N8_PANEL_MONOTONE_COUPLED`**, **`N10_ZOH_ALTERNATION_INDEPENDENT` (`v2.0`)**, **`N11_SECULAR_DRIFT_NONCRITICAL`** y **`N12_MECHANICAL_ENP_HAZARD`**.

### A.1.2 Tabla A.1a — Candado Duro `N10_ZOH_ALTERNATION_INDEPENDENT` (`v2.0`, `R-G2-V2-1`)
 Evalúa si multiplicar una trayectoria mecánica de luna de miel + desgaste intra-mandato + ruido `OU` por relevos independientes $I_{\mathrm{bloc}}(t) = \tanh(R_{\mathrm{cab}}/25)$ e integrarla en `exec_exp_stock_qtr_d8yr` induce ciclos `H1a` o quiralidad `H1b` espurios (`gate2_v2_0_calibrated_thresholds.json` §`n10_v2_certification`).

| Arquetipo (`design_id`) | Variante Generadora | Celda Primaria | `N_rep` | Hits / `FPR Ciclo` | `IC 95 % Wilson (Ciclo)` | Hits / `FPR Quiralidad` | `IC 95 % Wilson (Quiralidad)` | Dictamen (`<= 0.050`) |
| :--- | :--- | :---: | ---: | :---: | :---: | :---: | :---: | :---: |
| `G9_ANNUAL_44` | `primary_gamma_k2_tanh` | `True` | `1000` | `10` (`0.010`) | `[0.00544, 0.01831]` | **`52` (`0.052`)** | **`[0.03987, 0.06756]`** | **`AUTO_DOWNGRADE_3B`** |
| `G10_QUARTERLY_149` | `primary_gamma_k2_tanh` | `True` | `1000` | `16` (`0.016`) | `[0.00987, 0.02583]` | `39` (`0.039`) | `[0.02866, 0.05287]` | `PASS` |
| `G11_QUARTERLY_196_IRR` | `primary_gamma_k2_tanh` | `True` | `1000` | `17` (`0.017`) | `[0.01064, 0.02706]` | `44` (`0.044`) | `[0.03294, 0.05855]` | `PASS` |
| `G13_QUARTERLY_168_BAROMETER` | `primary_gamma_k2_tanh` | `True` | `1000` | `15` (`0.015`) | `[0.00911, 0.02460]` | `35` (`0.035`) | `[0.02527, 0.04829]` | `PASS` |
| `G14_QUARTERLY_124_PRES_POLL` | `primary_gamma_k2_tanh` | `True` | `1000` | `7` (`0.007`) | `[0.00339, 0.01438]` | `20` (`0.020`) | `[0.01298, 0.03069]` | `PASS` |
| `G13_QUARTERLY_168_BAROMETER` | `sensitivity_exp_k1_tanh` | `False` | `1000` | `6` (`0.006`) | `[0.00275, 0.01303]` | `17` (`0.017`) | `[0.01064, 0.02706]` | `PASS` |
| `G14_QUARTERLY_124_PRES_POLL` | `sensitivity_gamma_k2_dpi_discrete` | `False` | `1000` | `15` (`0.015`) | `[0.00911, 0.02460]` | `40` (`0.040`) | `[0.02951, 0.05401]` | `PASS` |

> **Consecuencia vinculante (`auto_downgrade_to_3b_triggered = true`):** Aunque todas las rejillas trimestrales (`G10..G14`) cumplen $\mathrm{FPR} \le 0.044$, el exceso marginal en `G9_ANNUAL_44` (`0.052 > 0.050`) fija automáticamente `signed_approval_promoted_to_3a = false` y asigna `MARPOR_CABINET_SUPPLY` como único reloj primario `F1` recomendado en `Cámara 3A`.

### A.1.3 Tabla A.1b — Matriz Maestra de Nulos `N1..N12` (`N7`, `N8`, `N11`, `N12` en Calibración y Benchmark)

| Familia Nula | Pregunta / Arquetipo | Fuente JSON | `N_rep` | Baseline Clásico / Sin Escudo (`IC 95 % Wilson`) | Motor `PoliTopus v2.0` (`Hits / FPR`) | `IC 95 % Wilson (PoliTopus v2.0)` | Estado `<= 0.050` |
| :--- | :--- | :--- | ---: | :--- | :---: | :---: | :---: |
| **`N1..N6, N9`** *(Base `v1.2`: `CAR(2)` / `OU 2D` / `IAAFT`)* | `Q1, Q3, Q5` (`G1..G12`) | Sello congelado `v1.2` (`16` módulos intactos) | — | — | Inmutable (`Stage 1` verificado) | — | `FROZEN_PASS` |
| **`N7_WDI_MACRO_RETROSPECTIVE`** | `Q2` Panel (`Calibración`) | `calibrated_thresholds.json` | `1000` | Crudo: **`0.799`** · Solo máscara WDI: `0.059` | **`0.006`** | `[0.00275, 0.01303]` | `PASS` |
| **`N7_WDI_MACRO_RETROSPECTIVE`** | `Q2` `G16_GLOBAL_PANEL_47` (`K=0`, `m=6`, `GSJS`) | `power_and_benchmark.json` | `1000` | Kuramoto crudo: **`0.805`** (`[0.77930, 0.82837]`) · WDI masked: `0.067` (`[0.05310, 0.08421]`) | **`3` (`0.003`)** | `[0.00102, 0.00878]` | `PASS` |
| **`N8_PANEL_MONOTONE_COUPLED`** | `Q5` Paso 1 (`Calibración`, `0` viol. higiene) | `calibrated_thresholds.json` | `1000` | — | **`0.048`** | `[0.03639, 0.06307]` | `PASS` |
| **`N8_PANEL_MONOTONE_COUPLED`** | `Q5` Panel `18p × 30a` (`Benchmark`, `0` viol.) | `power_and_benchmark.json` | `1000` | OLS cuadrático ingenuo: **`0.130`** (`[0.11056, 0.15227]`) | Paso 1: **`42` (`0.042`)** · Simétrica falsa: **`0` (`0.000`)** | Paso 1: `[0.03122, 0.05628]` · Sim.: `[0.00000, 0.00383]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G13_QUARTERLY_168_BAROMETER` (`Calib.`) | `calibrated_thresholds.json` | `1000` | Solo `OU2D` (sin `N11`): `0.036` | **`22` (`0.022`)** | `[0.01457, 0.03309]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G14_QUARTERLY_124_PRES_POLL` (`Calib.`) | `calibrated_thresholds.json` | `1000` | Solo `OU2D` (sin `N11`): `0.046` | **`34` (`0.034`)** | `[0.02443, 0.04714]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G15_PARL_DYNAMIC_24` (`Calib.`) | `calibrated_thresholds.json` | `1000` | Solo `OU2D` (sin `N11`): `0.046` | **`40` (`0.040`)** | `[0.02951, 0.05401]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G1_ANNUAL_51` (`Calib.`) | `calibrated_thresholds.json` | `1000` | Solo `OU2D` (sin `N11`): `0.036` | **`29` (`0.029`)** | `[0.02027, 0.04134]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G13_QUARTERLY_168_BAROMETER` (`Bench.`) | `power_and_benchmark.json` | `1000` | `Scheffer 1D` crudo: **`0.097`** (`[0.08017, 0.11692]`) · detrended: **`0.060`** (`[0.04690, 0.07647]`) | **`27` (`0.027`)** *(OU2D: `0.043`)* | `[0.01862, 0.03900]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G15_PARL_DYNAMIC_24` (`Bench.`) | `power_and_benchmark.json` | `1000` | `Scheffer 1D` crudo: `0.018` (`[0.01142, 0.02827]`) · detrended: `0.021` (`[0.01378, 0.03189]`) | **`38` (`0.038`)** *(OU2D: `0.048`)* | `[0.02781, 0.05173]` | `PASS` |
| **`N12_MECHANICAL_ENP_HAZARD`** | `Q4 4B.1` `47p / 564 ep.` (`Calibración`) | `calibrated_thresholds.json` | `1000` | Cloglog crudo sin `ENP`: **`0.731`** | **`0.038`** *(det. ENP: `0.901`)* | `[0.02781, 0.05173]` | `PASS` |
| **`N12_MECHANICAL_ENP_HAZARD`** | `Q4 4B.1` `47p / 564 ep.` (`Bench.`, $\Delta\mathrm{ENP}=1.6$) | `power_and_benchmark.json` | `1000` | Cloglog sin `ENP`: **`0.776`** (`[0.74913, 0.80076]`, sesgo `+0.88086`, RMSE `0.95211`) | **`25` (`0.025`)** *(sesgo `+0.05567`, RMSE `0.45164`)* | `[0.01699, 0.03665]` | `PASS` |

---

## A.2 Fronteras de Potencia Positiva (`P2`, `P5..P8`) y Comparación Cara a Cara frente a *Baselines* Clásicos

### A.2.1 `P2_THERMOSTAT_V2_SCALED` (`Q1` — Invarianza de Escala y Sensibilidad en `G13..G15`)
La reparametrización $(a_m, a_p, Q) \propto \omega_d / \omega_{\mathrm{ref}}$ ($\omega_{\mathrm{ref}} = 0.4021238597\text{ rad/a}$) mantiene constantes $\zeta_{\mathrm{eff}} = 0.07439713$ (`max_zeta_drift = 1.3877787807814457e-17`) y $\operatorname{diag}(\Sigma_\infty) = [2.211517, 1.764847]$ (`max_sigma_inf_drift = 8.881784197001252e-16`) en los seis horizontes auditados (`30.0, 42.0, 50.0, 78.0, 120.0, 196.0` años; `gate2_v2_0_calibrated_thresholds.json` §`p2_thermostat_v2_certification`).

| Arquetipo (`design_id`) | Régimen de Ruido | `N_rep` | Sensibilidad Ciclo (`IC 95 % Wilson`) | Sensibilidad Quiralidad (`IC 95 % Wilson`) | Error Rel. Mediano `T` | Supera Frontera `0.85` |
| :--- | :---: | ---: | :---: | :---: | :---: | :---: |
| `G13_QUARTERLY_168_BAROMETER` | `GSJS` | `1000` | **`0.913`** (`[0.89391, 0.92893]`) | **`1.000`** (`[0.99617, 1.00000]`) | `0.0674` | `PASS` |
| `G13_QUARTERLY_168_BAROMETER` | `MEAN_SE2` | `1000` | **`0.917`** (`[0.89826, 0.93254]`) | **`0.999`** (`[0.99436, 0.99982]`) | `0.0674` | `PASS` |
| `G14_QUARTERLY_124_PRES_POLL` | `GSJS` | `1000` | **`0.916`** (`[0.89717, 0.93164]`) | **`0.997`** (`[0.99122, 0.99898]`) | `0.0674` | `PASS` |
| `G15_PARL_DYNAMIC_24` | `GSJS` | `1000` | **`0.854`** (`[0.83076, 0.87453]`) | **`0.995`** (`[0.98835, 0.99786]`) | `0.0702` | `PASS` |

### A.2.2 `P6_KURAMOTO_WDI_COUPLED` (`Q2`), `P7_CLOGLOG_ERA_ACCEL` (`Q4`) y `P8_PANEL_HORSESHOE` (`Q5`) vs. *Baselines* Clásicos

| Oráculo Positivo y Escenario (`1,000` réplicas/celda) | Régimen / Diseño | Potencia `PoliTopus v2.0` (`IC 95 % Wilson`) | Tasa Aparente Baseline Clásico (`IC 95 % Wilson`) | Diagnóstico Cuantitativo Cara a Cara (`power_and_benchmark.json`) |
| :--- | :--- | :---: | :---: | :--- |
| **`P6_KURAMOTO_WDI_COUPLED` (`K = 0.15`)** | `GSJS` · `G16` (`m=6`) | **`0.276`** (`[0.24919, 0.30452]`) | Kuramoto crudo: `0.721` (`[0.69240, 0.74791]`) | Kuramoto crudo inválido por `FPR = 0.805` en `K = 0`; Triple Escudo parte de `FPR = 0.003` (`WDI masked`: `0.565`) |
| **`P6_KURAMOTO_WDI_COUPLED` (`K = 0.35`)** | `GSJS` · `G16` (`m=6`) | **`0.922`** (`[0.90372, 0.93705]`) | Kuramoto crudo: `0.998` (`[0.99274, 0.99945]`) | Potencia neta `> 0.90` descontando shocks globales (`mean_r_wdi_masked = 0.7298`, `WDI masked = 0.994`) |
| **`P6_KURAMOTO_WDI_COUPLED` (`K = 0.35`)** | `MEAN_SE2` · `G16` (`m=6`) | **`0.839`** (`[0.81493, 0.86048]`) | Kuramoto crudo: `0.992` (`[0.98429, 0.99594]`) | Alta robustez bajo cota pesimista de error de medición (`mean_r_wdi_masked = 0.6773`, `WDI masked = 0.961`) |
| **`P6_KURAMOTO_WDI_COUPLED` (`K = 0.60`)** | `GSJS` · `G16` (`m=6`) | **`0.998`** (`[0.99274, 0.99945]`) | Kuramoto crudo: `1.000` (`[0.99617, 1.00000]`) | Saturación de potencia (`998/1000`) con inmunidad total a perturbaciones `WDI` (`mean_r_wdi_masked = 0.8378`) |
| **`P7_CLOGLOG_ERA_ACCEL` (`beta_era = 0.25`)** | `47p / 564 ep.` ($\Delta\mathrm{ENP}=0.85$) | **`0.181`** (`[0.15837, 0.20607]`) | Cloglog sin `ENP`: `0.709` (`[0.68009, 0.73631]`) | Sesgo neto `+0.04381` (RMSE `0.31944`) vs. sesgo crudo inflado **`+0.42217`** (RMSE `0.51441`); det. `ENP = 0.989` |
| **`P7_CLOGLOG_ERA_ACCEL` (`beta_era = 0.45`)** | `47p / 564 ep.` ($\Delta\mathrm{ENP}=0.85$) | **`0.426`** (`[0.39569, 0.45687]`) | Cloglog sin `ENP`: `0.895` (`[0.87446, 0.91251]`) | Sesgo neto `+0.06647` (RMSE `0.30916`) vs. sesgo crudo **`+0.42314`** (RMSE `0.50962`); det. `ENP = 0.995` |
| **`P7_CLOGLOG_ERA_ACCEL` (`beta_era = 0.65`)** | `47p / 564 ep.` ($\Delta\mathrm{ENP}=0.85$) | **`0.674`** (`[0.64433, 0.70234]`) | Cloglog sin `ENP`: `0.964` (`[0.95056, 0.97388]`) | Sesgo neto `+0.08011` (RMSE `0.32999`) vs. sesgo crudo **`+0.42196`** (RMSE `0.51691`); det. `ENP = 0.992` |
| **`P8_PANEL_HORSESHOE` (`symmetric_two_pole`)** | `18p × 30a` (Paso 1 $\to$ Paso 2) | Paso 1: **`0.997`** (`[0.99122, 0.99898]`) · Régimen exacto: **`0.798`** (`[0.77200, 0.82172]`) | OLS cuadrático: `1.000` (`[0.99617, 1.00000]`) | Precisión condicional Paso 2 = `0.8004` (`dk_monopolar_rate = 0.199`); OLS carece de discriminación de simetría |
| **`P8_PANEL_HORSESHOE` (`monopolar_right`)** | `18p × 30a` (Paso 1 $\to$ Paso 2) | Paso 1: **`0.984`** (`[0.97417, 0.99013]`) · Régimen exacto: **`0.984`** *(Falsa herradura: **`0.000`**)* | OLS cuadrático (falsa herradura): **`0.998`** (`[0.99274, 0.99945]`) | **Ventaja decisiva:** OLS cuadrático confunde el `99.8 %` de erosiones monopolares con herraduras simétricas; `PoliTopus` `0.0 %` (`[0.00000, 0.00383]`, Paso 2 cond. = `1.000`) |

### A.2.3 `P5_CRITICAL_SLOWING_DOWN` (`Q6`) vs. `Scheffer 1D` y Diagnóstico Estructural Sin Maquillaje

| Arquetipo (`design_id`) | Intensidad (`Re lambda_max`) | Ruido | `seismograph_v2` (`IC 95 % Wilson`) | `Scheffer 1D Detrended` (`IC 95 % Wilson`) | `Scheffer 1D Crudo` (`IC 95 % Wilson`) | Media `tau_re_lambda_2d` / `tau_scheffer` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `G13_QUARTERLY_168_BAROMETER` | `weak` (`-0.60 -> -0.22`) | `GSJS` | `0.023` (`[0.01537, 0.03428]`) | `0.080` (`[0.06475, 0.09847]`) | `0.158` (`[0.13671, 0.18191]`) | `-0.0504` / `+0.1282` |
| `G13_QUARTERLY_168_BAROMETER` | `moderate` (`-0.60 -> -0.12`) | `GSJS` | `0.033` (`[0.02359, 0.04598]`) | `0.099` (`[0.08200, 0.11907]`) | `0.177` (`[0.15459, 0.20188]`) | `-0.0318` / `+0.1742` |
| `G13_QUARTERLY_168_BAROMETER` | `strong` (`-0.60 -> -0.06`) | `GSJS` | `0.017` (`[0.01064, 0.02706]`) | `0.121` (`[0.10222, 0.14268]`) | `0.174` (`[0.15176, 0.19873]`) | `-0.0533` / `+0.1760` |
| `G13_QUARTERLY_168_BAROMETER` | `strong` (`-0.60 -> -0.06`) | `MEAN_SE2` | `0.015` (`[0.00911, 0.02460]`) | `0.144` (`[0.12360, 0.16712]`) | `0.246` (`[0.22031, 0.27363]`) | `-0.0497` / `+0.2217` |
| `G15_PARL_DYNAMIC_24` | `weak` (`-0.60 -> -0.22`) | `GSJS` | `0.030` (`[0.02109, 0.04250]`) | `0.023` (`[0.01537, 0.03428]`) | `0.022` (`[0.01457, 0.03309]`) | `-0.1915` / `+0.2798` |
| `G15_PARL_DYNAMIC_24` | `moderate` (`-0.60 -> -0.12`) | `GSJS` | `0.030` (`[0.02109, 0.04250]`) | `0.031` (`[0.02192, 0.04367]`) | `0.026` (`[0.01780, 0.03782]`) | `-0.1933` / `+0.2365` |
| `G15_PARL_DYNAMIC_24` | `strong` (`-0.60 -> -0.06`) | `GSJS` | `0.025` (`[0.01699, 0.03665]`) | `0.038` (`[0.02781, 0.05173]`) | `0.027` (`[0.01862, 0.03900]`) | `-0.1983` / `+0.2522` |
| `G15_PARL_DYNAMIC_24` | `strong` (`-0.60 -> -0.06`) | `MEAN_SE2` | `0.022` (`[0.01457, 0.03309]`) | `0.032` (`[0.02276, 0.04482]`) | `0.026` (`[0.01780, 0.03782]`) | `-0.1977` / `+0.2925` |

> **Límite estructural documentado *ex-ante* (`gate2_v2_0_power_and_benchmark.json` §`diagnostic_note`):** Mientras `Scheffer 1D` incumple el control de falsos positivos bajo deriva secular `N11` en `G13` (`0.097` crudo; `0.060` detrended) y `seismograph_v2` preserva $\mathrm{FPR} \le 0.038$, en bifurcaciones puramente sobreamortiguadas sin parte imaginaria ($\operatorname{Re}\lambda_{\max}: -0.60 \to -0.06$, $\operatorname{Im}\lambda = 0$) la regresión contemporánea de diferencias hacia atrás $(X_m - X_{m-1})/\Delta t$ sobre $X_m$ dentro del extractor congelado `extract_raw_jacobian` estima $(1 - e^{\lambda \Delta t})/\Delta t > 0$, magnitud que decrece hacia $0^+$ conforme $\lambda \to 0^-$ ($\bar{\tau}_{\operatorname{Re}\lambda,2D} \in [-0.1983, -0.0318]$), dejando conservadoramente inactivo el test unilateral derecho congelado frente a nodos silla reales puros (a diferencia de pérdidas de amortiguamiento oscilatorias tipo Hopf).

### A.2.4 Sensibilidad Extendida `S1_DEV <= 1995` + `USA` y Fronteras `MEAN_SE2` (`W2-A`: `gate2_v2_0_sensitivity_sweep.json`)

Ejecutado a escala completa (`3,981.7 s`, `--workers 4`, `BLAS = 1`, `master_seed = 20261120`, `36` tensores autorizados en `{CRI, DEU, GBR, NLD, SWE, USA}` con `max_year_ref_loaded = 1995` y `s2_oos_tensors_accessed = 0`), el barrido `W2-A` audita cuatro dimensiones de robustez estructural:

1. **Bloque 1 — Cota pesimista `MEAN_SE2` frente a ruido empírico `GSJS` (`1,000` réplicas/celda):**
   - **`Q2` (`P6_KURAMOTO_WDI_COUPLED`, `G16_GLOBAL_PANEL_47`, `m = 6`):** La potencia del Triple Escudo `WDI` pasa de **`0.265`** (`[0.23858, 0.29322]`) a **`0.226`** (`[0.20115, 0.25294]`, $\Delta = -0.039$) en acoplamiento débil `K = 0.15`; de **`0.921`** (`[0.90263, 0.93615]`) a **`0.787`** (`[0.76055, 0.81125]`, $\Delta = -0.134$) en `K = 0.35`; y de **`0.998`** (`[0.99274, 0.99945]`) a **`0.969`** (`[0.95633, 0.97808]`, $\Delta = -0.029$) en `K = 0.60`.
   - **`Q6` (`P5_CRITICAL_SLOWING_DOWN` sobreamortiguado):** Las tasas de alerta permanecen estables entre `GSJS` y `MEAN_SE2` en `G13 moderate` (`0.034 -> 0.026`, $\Delta = -0.008$), `G13 strong` (`0.023 -> 0.013`, $\Delta = -0.010$), `G15 moderate` (`0.020 -> 0.025`, $\Delta = +0.005$) y `G15 strong` (`0.035 -> 0.032`, $\Delta = -0.003$).
2. **Bloque 2 — Barrido de vida media $\tau_{1/2} \in \{1.0, 2.0, 3.0, 5.0, 8.0, 12.0\}\text{ a}$ en `S1_DEV <= 1995`:** Verificando la fidelidad de la deconvolución ZOH en memoria frente al canal nativo (`gbr_d3_deconvolution_pearson_r = 0.999992`), la Tabla A.2d confirma la partición física entre Clase II y Clase I. En **`GBR_MOOD_ANNUAL_S1DEV`** (`N = 51`, Clase II), **`tau_half_yr = 3.0`** alcanza el mínimo global estricto de $|\log(T_{\mathrm{ODE}}/T_{\mathrm{GLS}})| = \mathbf{0.5705}$ en toda la rejilla sin bandera de anti-fase (`-126.63°`). En cambio, en flujos instantáneos de Clase I (`GBR_EAD_UNSMOOTH_S1DEV` `N = 191` y `USA_EAD_UNSMOOTH_S1DEV` `N = 194`), vidas medias cortas (`1.0–3.0 a`) provocan saturación severa en los bordes (`boundary_mass = 0.6283 -> 0.1571` en `GBR` y `0.6082 -> 0.1804` en `USA`, activando `m6_logit_applied = true`), mientras **`tau_half_yr = 8.0`** elimina el apilamiento de frontera (`0.0000` en `GBR`, `0.0309` en `USA`, `m6_logit_applied = false`).

| Serie `S1_DEV <= 1995` (Clase) | $\tau_{1/2} = 1.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 2.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 3.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 5.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 8.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 12.0\text{ a}$ (`|log R| / M6`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `GBR_MOOD_ANNUAL_S1DEV` (`II`, `N=51`) | `1.2393` / `0.6275` | `1.1471` / `0.3529` | **`0.5705`** / `0.1373` | `0.6181` / `0.0000` | `0.5892` / `0.0000` | `0.5778` / `0.0000` |
| `USA_F4_MOOD_ANNUAL_S1DEV` (`II`, `N=44`) | `1.6084` / `0.5909` | `2.2930` / `0.2500` | `3.1620` / `0.1136` | `null` / `0.0227` | `3.0707` / `0.0227` | `2.5630` / `0.0227` |
| `USA_F5_MOOD_QTR_S1DEV` (`II`, `N=149`) | `null` / `0.5302` | `1.3339` / `0.2752` | `1.0208` / `0.1074` | `0.9861` / `0.0000` | `0.7751` / `0.0000` | `0.6882` / `0.0000` |
| `GBR_EAD_UNSMOOTH_S1DEV` (`I`, `N=191`) | `0.6248` / `0.6283` | `0.3673` / `0.3508` | `0.2586` / `0.1571` | `0.1643` / `0.0000` | **`0.1551` / `0.0000`** | `0.1453` / `0.0000` |
| `USA_EAD_UNSMOOTH_S1DEV` (`I`, `N=194`) | `0.5886` / `0.6082` | `0.5863` / `0.3351` | `0.6219` / `0.1804` | `0.7810` / `0.0773` | **`0.8710` / `0.0309`** | `0.9745` / `0.0000` |

*Tabla A.2d. Barrido de $|\log(T_{\mathrm{ODE}}/T_{\mathrm{GLS}})|$ y masa de frontera `boundary_mass` (`M6`) en `S1_DEV <= 1995` (`gate2_v2_0_sensitivity_sweep.json` §`block2_tau_half_s1dev_sweep`).*

3. **Bloque 3 — Robustez del tamaño de ventana `window_obs ∈ {6, 8, 10, 12, 16}` en `Q6`:**
   - **Especificidad empírica en `S1_DEV <= 1995`:** En las **`45` evaluaciones** (`9` tensores `Tipo A` $\times$ `5` ventanas: `38 OK` y `7 INSUFFICIENT_PREFIX_N` en series parlamentarias cortas con `W >= 12`), el sismógrafo produjo **`0` falsas alertas espurias** (`min p_value_composite = 0.065` en `USA_PRES_ELECTION_INCUMBENCY` para `W = 6`; `>= 0.150` en los otros `8` tensores).
   - **Compromiso de horizonte en `P5` (`200` réplicas/ventana):** En `G15_PARL_DYNAMIC_24`, aumentar `W` acorta monótonamente el horizonte máximo de alerta temprana desde `56.134 a` (`W = 6`, `19` prefijos, alerta `0.035`) hasta **`49.503 a`** (`W = 8`, `17` prefijos, alerta `0.030`), `42.335 a` (`W = 10`, alerta `0.030`), `36.815 a` (`W = 12`, alerta `0.040`) y **`21.304 a`** (`W = 16`, `9` prefijos, alerta `0.020`), validando `W = 8` como punto óptimo parlamentario (mientras en `G13` el piso trimestral de `24` obs mantiene el horizonte en `35.5–37.5 a` con tasas `0.010–0.030`).
4. **Bloque 4 — Mapa paramétrico de `N10_v2` (`9` puntos $\times$ `500` réplicas en `G9_ANNUAL_44` vs. `G13_QUARTERLY_168_BAROMETER`):** Revela el mecanismo físico exacto de `AutoDowngradeTo3B` (`mean_excess_chir_fpr_g9_minus_g13 = +0.0135`): bajo alternancia ZOH pura sin luna de miel ni desgaste (`h_0 = 0, beta_w = 0`), `FPR_chir <= 0.036` en ambos relojes (`0.026` en `G9`, `0.036` en `G13`). Cuando una luna de miel rápida ($\tau_h = 0.75\text{ a} < \Delta t_{\mathrm{anual}} = 1.0\text{ a}$) coexiste con desgaste lineal o relevos frecuentes, el submuestreo anual suaviza las esquinas de transición frente a $D_8(t)$ e infla sistemáticamente la quiralidad aparente en `G9` respecto a `G13` ($\Delta t = 0.25\text{ a} < \tau_h$), según detalla la Tabla A.2e.

| Punto Paramétrico (`point_id`, `500` reps) | `(h_0, beta_w, lambda_turn)` | `G9` `FPR Ciclo` (`IC 95 %`) | `G9` `FPR Quiralidad` (`IC 95 %`) | `G13` `FPR Ciclo` (`IC 95 %`) | `G13` `FPR Quiralidad` (`IC 95 %`) | Exceso $\Delta\mathrm{Chir}$ (`G9 - G13`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `pure_zoh_no_honeymoon_no_wear` | `(0.00, 0.00, 0.14)` | `0.004` (`[0.00110, 0.01447]`) | `0.026` (`[0.01526, 0.04397]`) | `0.014` (`[0.00680, 0.02861]`) | `0.036` (`[0.02289, 0.05618]`) | `-0.010` |
| `low_wear` | `(0.85, 0.05, 0.14)` | `0.006` (`[0.00204, 0.01749]`) | `0.024` (`[0.01378, 0.04148]`) | `0.002` (`[0.00035, 0.01124]`) | `0.030` (`[0.01826, 0.04890]`) | `-0.006` |
| `slow_turnover` | `(0.85, 0.14, 0.09)` | `0.006` (`[0.00204, 0.01749]`) | `0.020` (`[0.01090, 0.03642]`) | `0.018` (`[0.00950, 0.03385]`) | `0.038` (`[0.02446, 0.05858]`) | `-0.018` |
| `high_honeymoon` | `(1.35, 0.14, 0.14)` | `0.010` (`[0.00428, 0.02319]`) | `0.038` (`[0.02446, 0.05858]`) | `0.014` (`[0.00680, 0.02861]`) | `0.032` (`[0.01979, 0.05134]`) | `+0.006` |
| `canonical_default` | `(0.85, 0.14, 0.14)` | `0.014` (`[0.00680, 0.02861]`) | **`0.048`** (`[0.03247, 0.07043]`) | `0.014` (`[0.00680, 0.02861]`) | `0.030` (`[0.01826, 0.04890]`) | **`+0.018`** |
| `fast_turnover` | `(0.85, 0.14, 0.22)` | `0.018` (`[0.00950, 0.03385]`) | **`0.070`** (`[0.05076, 0.09580]`) | `0.006` (`[0.00204, 0.01749]`) | `0.044` (`[0.02923, 0.06572]`) | **`+0.026`** |
| `low_honeymoon` | `(0.35, 0.14, 0.14)` | `0.022` (`[0.01233, 0.03896]`) | **`0.076`** (`[0.05587, 0.10260]`) | `0.010` (`[0.00428, 0.02319]`) | `0.042` (`[0.02763, 0.06335]`) | **`+0.034`** |
| `combined_high_honeymoon_wear` | `(1.35, 0.24, 0.18)` | `0.028` (`[0.01675, 0.04645]`) | **`0.084`** (`[0.06274, 0.11160]`) | `0.022` (`[0.01233, 0.03896]`) | `0.066` (`[0.04738, 0.09124]`) | **`+0.018`** |
| `high_wear` | `(0.85, 0.24, 0.14)` | `0.028` (`[0.01675, 0.04645]`) | **`0.104`** (`[0.08019, 0.13384]`) | `0.032` (`[0.01979, 0.05134]`) | `0.074` (`[0.05416, 0.10033]`) | **`+0.030`** |

*Tabla A.2e. Mapa paramétrico `N10_v2` entre muestreo anual `G9` y trimestral `G13` (`gate2_v2_0_sensitivity_sweep.json` §`block4_n10_v2_parametric_map`).*

---

## A.3 Cobertura Esperada *Ex-Ante* en los `47` Países Vírgenes (`v2.0a_open` vs. `v2.0b_marpor`)

Auditada exclusivamente sobre metadatos Nivel 1 (`reports/overnight/level1_coverage_readiness.json`, `0` `.npz` y `0` `.parquet` abiertos), la bóveda global comprende **`47` países no-USA** (`42` `PRIMARY_BLIND` + `5` `CONTINUATION_S1_FULL`: `CRI, DEU, GBR, NLD, SWE`; `USA` segregado como `BENCHMARK_CALIBRADO_POST_STAGE1`), de los cuales `41` pertenecen al universo `MARPOR` (`21 WEST_21_NON_USA`, `12 LATAM_18`, `8 CEE_8`) y `6` países latinoamericanos carecen de `MARPOR` (`GTM, HND, NIC, PRY, SLV, VEN`, todos en `PRIMARY_BLIND`).

| Pregunta / Brazo Confirmatorio | Ola `v2.0a_open` (`/47` · `WEST/LATAM/CEE`) | Ola `v2.0b_marpor` Techo Nominal (`/47` · `WEST/LATAM/CEE`) | Ola `v2.0b_marpor` Piso Conservador (`/47`) | Cuellos de Botella y Diagnósticos Nivel 1 (`level1_coverage_readiness.json`) |
| :--- | :---: | :---: | :---: | :--- |
| **`Q1` (`F1` `<= 1` reloj/país)** | **`32/47`** (`21 / 7 / 4`; `20 ESPECTRAL`, `12 PANEL`) | **`42/47`** (`21 / 13 / 8`; `41 MARPOR + 1 VPARTY [VEN]`) | **`36/47`** (`n>=10`: `21/10/5`) · **`19/47`** (`G15 n>=18`: `18/1/0`) | `5` sin reloj `F1` (`GTM, HND, NIC, PRY, SLV`); `SAFEGUARD-3` (`sens >= 0.85`) retiene `~19` democracias largas en alta potencia espectral y desvía tercera ola a `PANEL` |
| **`Q2` (`Kuramoto + Escudo WDI`)** | **`43/47`** (`19 / 17 / 7`; `38 PB + 5 CS1`) | **`43/47`** (`19 / 17 / 7`; `3/3` cestas activas) | **`43/47`** | Faltan solo `4` (`GTM, HUN, ISL, LUX`); `v2.0b` actualiza signos `Tipo B` en `EAD_DYAD` a `Tipo A` `MARPOR` $\tanh(R_{\mathrm{cab}}/25)$ |
| **`Q3A` (`ESP`–`COL` cero interp.)** | `EAD_DYAD` activo (`1993–2021`, fuera de `F2 FDR`) | Candidato `F2`: `MARPOR_CABINET_SUPPLY` | Riesgo `matched = None` en `F2` | `EAD_DYAD` tiene `ESP n=142` y `COL n=104` (`>=10` trimestres exactos, `3B.6`/estructurado), pero `MARPOR` (`ESP ~15` vs `COL 12` elecciones post-1974) suma solo `~2–5 < 10` años electorales idénticos |
| **`Q3B` (`Permutación Constit.`)** | **`32/47`** (`21 Prop / 4 May / 7 Pres`) | **`42/47`** (`25 Prop / 4 May / 13 Pres`) | **`36/47`** (`22 Prop / 4 May / 10 Pres`) | Cobertura equilibrada de los tres regímenes constitucionales al incorporar `MARPOR` |
| **`Q4 Arm 4B.1` (`Supervivencia`)** | **`47/47`** (`21 / 18 / 8`; `1,446` ep. competitivos) | **`47/47`** (`21 / 18 / 8`) | **`47/47`** | Cobertura plena (`42 PB + 5 CS1`); `MARPOR` eleva `266` filas `1945–1972` de respaldo familiar `Tipo B` a `Tipo A` |
| **`Q4 Arm 4B.2` (`Desgaste / IQR`)** | **`23/47`** (`9 / 13 / 1`; `2 ESPECTRAL`, `21 PANEL`) | **`23/47`** (`9 / 13 / 1`) | **`23/47`** (`23/23` cubren pre y post-1996) | `Arm 4A` (`WWZ` $\ge 75\text{ a}$ condicional a `F1`) dispone de `11/47` candidatos (`11 WEST`) |
| **`Q5` (`Polarización / Afecto`)** | **`44/47`** (`20 / 17 / 7`) | **`46/47`** (`21 / 17 / 8`) | **`46/47`** (`n>=10`) | `v2.0b` desbloquea los `18` países en *staging* de `GARZIA_AFFECT_ELECTION` (`3ch Tipo A`); ausente solo `GTM` |
| **`Q5` (`Erosión año exacto F7`)** | **`39/47`** (`20 / 13 / 6`) | **`42/47`** (`21 / 14 / 7`) | **`41/47`** (`21 / 13 / 7`) | `INST_EROSION_ANNUAL` disponible en `43/47` (ausente en `BOL, DOM, EST, PRY`) |
| **`Q6` (`Sismógrafo Tipo A`, `N_pref>=11`)** | **`23/47`** (`21 / 1 [COL] / 1 [LVA]`; `26` con sensor `Tipo A`) | **`41/47`** (`21 / 12 / 8`) | **`31/47`** (`21 / 9 / 1`) | `10` democracias jóvenes (`CHL, PAN, PER, CZE, EST, HUN, LTU, POL, SVK, SVN`) rondan `8–10 < 11` elecciones; `0/6` elegibles entre los `6` países no-`MARPOR` |

---

## A.4 Protocolo Paso a Paso de Replicación Abierta, Sellos `SHA-256` y Licencias

### A.4.1 Reproducción Determinista Paso a Paso (`Python 3.12` + `uv`)
1. **Sincronización exacta del entorno virtual:**
   ```powershell
   uv sync --locked
   ```
2. **Fijación de determinismo algebraico (`1` hilo BLAS) y ejecución de la suite completa de contratos, oráculos, sensibilidad, casos borde, cuarentena `AST` y Red Team:**
   ```powershell
   $env:OMP_NUM_THREADS="1"; $env:OPENBLAS_NUM_THREADS="1"; $env:MKL_NUM_THREADS="1"; $env:NUMEXPR_NUM_THREADS="1"
   .venv\Scripts\pytest.exe tests/test_gate1_v12b_anes.py tests/test_gate1_v20_global.py tests/test_gate2_v20_oracles_and_calibration.py tests/test_gate2_v20_power_frontiers.py tests/test_gate2_v20_sensitivity.py tests/test_gate2_ast_quarantine.py tests/test_gate3_v20_redteam.py tests/test_v20b_marpor_e2e_rehearsal.py tests/test_gate3_v20_edge_cases_and_perf.py -q
   ```
3. **Verificación en 1 clic de hashes criptográficos, convergencia `4-way v2.0.3`, determinismo entre procesos (`PYTHONHASHSEED`) y ceguera `S2_OOS`:**
   ```powershell
   .venv\Scripts\python.exe scripts/verify_reproducibility.py
   .venv\Scripts\python.exe scripts/audit_level1_coverage_readiness.py
   .venv\Scripts\python.exe -m politopus.runners.run_gate3_v2 --dry-run
   ```
   *(Nota de gobernanza: `--seal-prereg-v2` y `--execute-stage2-global` están reservados exclusivamente para el acto único de apertura tras depositar `MARPOR` `v2.0b` con autorización humana).*
4. **Presupuesto empírico y proyectado de tiempo y memoria para `Stage 2 Global` (`perf_benchmark_47p.json`):** En medición real a `1` hilo (`BLAS = 1`, Python `3.12.16` `win32`) sobre un bundle sintético completo de **`47` países** (`191` tensores `RC`, `41` relojes `F1`, `863` episodios de gabinete) con `b_base = b_max = 99`, la ejecución íntegra (`3A + 3B + reporte`) tardó **`347.578 s`** (`3A = 283.382 s`, `3B = 63.885 s`, escalado `47p/12p = 3.57×` frente a `97.35 s` en `12p`), con un pico RSS de sistema operativo de **`170.621 MB`** (`tracemalloc = 17.592 MB`). Para el disparo maestro `Stage 2` (`b_base = 999`, `b_max = 4,999`, umbral de escalado `p <= 0.05`), la proyección analítica bajo tasas de escalado del `5 % / 25 % / 100 %` estima **`59.34 / 97.51 / 240.63 min`** con `--workers 1` (`0.347 GB` RAM pico) y **`33.73 / 54.80 / 133.84 min`** con `--workers 4`, alcanzando una RAM pico proyectada de solo **`0.617 GB`** (**`15.383 GB` de margen libre** bajo el presupuesto de `16.0 GB` y muy por debajo del tope contractual de `3.5 GB`).

### A.4.2 Censo y Sellos `SHA-256` Auditados de `Gate 1 v2.0a` (`audit_gate1_v2_0a_certification.json`)
- **Manifiestos sellados:**
  - `splits_manifest.json` (`v1.2b`, `375/375` `.npz` verificados bit a bit por `V20`): `963cb58b34c8197d3916d4b1c1f9799a1f0e143ce4a1a86f66be4df9c5d0505d`.
  - `splits_manifest_v2_0.json` (`519` `.npz` totales = `375` `v1.2b` + `144` añadidos en `v2.0a`; `36` autorizados en `Gate 2`): `7c61743cda759bf4b513a70bfd1a37fe647f89615fc50d7c442b2a64d2d19ac4`.
  - `raw_manifest_v2_0.json`: `ad8573ac80886091f5c2d7861d793eff06186e5267d4f99188217edece0dd58c`.
  - `canonical_manifest_v2_0.json`: `4113d96b6be533bb17c1a2b5e93b8d1434660e8f7db13a009828d818af2c3d1d`.
  - `gate1_v2_0_audit.json`: `201760ee69cc0b9c20ce931418c264bd9e021059532adb652650fcaa162546b9`.
- **Higiene certificada de conectores y paneles (`20/20` vectores `V1–V20` en `PASS_ZERO_LEAKS`):**
  - `EAD 3.0`: de `6,199` filas crudas en `UNIVERSE_48`, se descartaron `1,481` filas imputadas y se retuvieron `4,718` trimestres observados (`26` `.npz` emitidos = `24 RC + 2 s1_dev`, `100 %` clase `B` y `q6_eligible = False`).
  - `cabinet_episodes_v2_0.parquet`: `1,574` filas en `48` países (`1,347 PARLGOV + 227 DPI`), `116` `caretaker_rows`, `3` filas del Frente Nacional colombiano (`1962/1966/1970`, `pact = True`, `sign = null`), y espejo `s1_dev/` con `93` episodios (`1945–1995`).
  - `wdi_macro_controls_v2_0.parquet`: `2,978` filas en `48` países (`1960–2025`), `0` valores no-nulos de `wdi_unemp_ilo_pct` antes de `1991` (`1,680` en `1991+` separados de `560` observaciones nacionales pre-1991), y espejo `s1_dev/` con `216` filas (`1960–1995`).
  - `GARZIA_AFFECT_ELECTION` (*staging*): `189` filas en `18` países (`100 %` `Tipo A`), `0` `.npz` emitidos sin `MARPOR` y `0` contaminación con `V-Party`.

### A.4.3 Licencias Abiertas (`CC BY-SA 4.0`) y Exclusión Legal de Crudos Manuales
- **Código, oráculos sintéticos y artefactos derivados (`CC BY-SA 4.0`):** El motor analítico `PoliTopus`, los generadores de oráculos (`oracles/`), los pliegos de prerregistro y los recibos agregados de auditoría se publican para replicación científica abierta en compatibilidad con la licencia **`CC BY-SA 4.0`** que rige fuentes troncales comparadas (*p. ej.*, `V-Dem` / `V-Party` `CC BY-SA 4.0`, `ParlGov` `CC BY-SA` y Banco Mundial `WDI` `CC BY 4.0`).
- **Exclusión estricta de archivos crudos manuales en Git (`data/raw/manual/`):** En cumplimiento de las licencias de terceros y de `AGENTS.md` §1.6, los ficheros fuente obtenidos mediante registro académico o descarga manual —específicamente **`ANES`**, **`DPI2023`**, **`EAD 3.0`** (`Quarterly_11282023.csv`), **`MARPOR`** (`MPDataset_MPDS*.csv`) y **`Mood5224`** (`Stimson` / `Bartle`), así como cualquier credencial `.env`— están **físicamente excluidos del control de versiones**. Los replicadores externos deben descargar dichos archivos directamente de sus depositarios institucionales oficiales, alojarlos en `data/raw/manual/` y verificar la coincidencia exacta de sus sumas `SHA-256` contra `raw_manifest_v2_0.json` antes de regenerar los tensores canónicos.
