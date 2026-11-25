# Apéndice Metodológico y de Replicación Abierta: Validación en Oráculos Sintéticos (`Gate 2 v2.0.4`), Radiografía `47` Países (`v2.0b_marpor`) y Recibos Criptográficos de `Stage 2 Global` (`PoliTopus v2.0.4`)

> **Trazabilidad de Fuentes (100 % Verificada en Artefactos JSON Sellados):** Las secciones `A.1–A.4` documentan la calibración y radiografía pre-apertura auditadas con **cero lecturas en `S2_OOS`** (`s2_oos_files_opened_count == 0`), mientras la sección `A.5` incorpora los recibos `SHA-256` definitivos del disparo único sellado de **`Stage 2 Global` (`47` países vírgenes, `0` `USA` en `BH-FDR`)** y la síntesis exploratoria `3B+`.
> 1. `reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json` (`sha256: e7829a3a0f6c…`, `schema_version = "gate2_v2_0_calibration_v2.0"`, `master_seed = 20261120`, `n_replicates_per_cell = 1000`, `plane_registry_v20_sha256 = "fc253ff78bd9daaf9ac7716cf07e638ca5599578d70c778bcae37f9dcbc04a77"`, `seismograph_v2_sha256 = "a618687652e6…"`, `s2_oos_tensors_accessed = 0`).
> 2. `reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.json` (`sha256: edaee793060d…`, `schema_version = "gate2_v2_0_power_and_benchmark_v1.0"`, `wave_task = "W1-A"`, `master_seed = 20261120`, `n_replicates_per_cell = 1000`, `workers_used = 4`, `elapsed_seconds = 2473.7`, `s2_oos_files_opened_count = 0`).
> 3. `reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.json` (`sha256: 2c79318040d0…`, `schema_version = "gate2_v2_0_sensitivity_sweep_v1.0"`, `wave_task = "W2-A"`, `master_seed = 20261120`, `workers_used = 4`, `elapsed_seconds = 2302.8`, `s2_oos_files_opened_count = 0`, `s2_oos_tensors_accessed = 0`).
> 4. `reports/overnight/level1_coverage_readiness.json` (`schema_version = "level1_coverage_readiness_v1.1"`, `task_id = "W1-B_V2_0B_SYNCED"`, `current_ingested_wave = "v2.0b_marpor"`, `s2_oos_files_opened_count = 0`, `npz_files_opened_count = 0`, `parquet_files_opened_count = 0`, `raw_data_files_opened_count = 0`).
> 5. `reports/overnight/perf_benchmark_47p.json` (`schema_version = "perf_benchmark_47p_v1.0"`, `task_id = "W2-B"`, `s2_oos_files_opened_count = 0`, `synthetic_bundle_only = true`).
> 6. `reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json` (`schema_version = "data_steward_gate1_v2_0b_certification_1.0"`, `s2_oos_state_values_read = 0`, `375/375` tensores `v1.2b` intactos bit a bit, `210` tensores `v2.0` verificados, Red Team `V1–V20` = `20/20 PASS_ZERO_LEAKS`).

---

## A.1 Control Maestro de Falsos Positivos (`N1..N12` + `N10_v2` + `N11`) con IC 95 % de Wilson

### A.1.1 Herencia Inmutable `v1.2` (`N1..N6`, `N9`) y Certificación Aditiva `Gate 2 v2.0.4` (`N7`, `N8`, `N10_v2`, `N11`, `N12`)
Por mandato de inmutabilidad (`AGENTS.md` §2), los `16` módulos de motor `v1.2` y sus umbrales base contra ruido coloreado continuo y subrogados de fase (`N1..N6` y `N9`, sellados en `docs/PREREGISTRO_v1.2_USA.json`) permanecen congelados bit a bit sin recalibración oportunista. Sobre esa base intacta, `Gate 2 v2.0.4` (`1,000` réplicas Monte Carlo por celda, `master_seed = 20261120`) somete los `4` módulos aditivos `v2.0` (`planes_v2.py`, `seismograph_v2.py`, `sync_v2.py`, `panel_fe_v2.py`) a los cinco oráculos nulos adversarios que gobiernan `Stage 2 Global`: **`N7_WDI_MACRO_RETROSPECTIVE`**, **`N8_PANEL_MONOTONE_COUPLED`**, **`N10_ZOH_ALTERNATION_INDEPENDENT` (`v2.0`)**, **`N11_SECULAR_DRIFT_NONCRITICAL`** y **`N12_MECHANICAL_ENP_HAZARD`**.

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

### A.1.3 Tabla A.1b — Matriz Maestra de Nulos `N1..N12` (`N7`, `N8`, `N11 v2.0.4`, `N12` en Calibración y Benchmark)

| Familia Nula | Pregunta / Arquetipo | Fuente JSON | `N_rep` | Baseline Clásico / Sin Escudo (`IC 95 % Wilson`) | Motor `PoliTopus v2.0.4` (`Hits / FPR`) | `IC 95 % Wilson (PoliTopus v2.0.4)` | Estado `<= 0.050` |
| :--- | :--- | :--- | ---: | :--- | :---: | :---: | :---: |
| **`N1..N6, N9`** *(Base `v1.2`: `CAR(2)` / `OU 2D` / `IAAFT`)* | `Q1, Q3, Q5` (`G1..G12`) | Sello congelado `v1.2` (`16` módulos intactos) | — | — | Inmutable (`Stage 1` verificado) | — | `FROZEN_PASS` |
| **`N7_WDI_MACRO_RETROSPECTIVE`** | `Q2` Panel (`Calibración`) | `calibrated_thresholds.json` | `1000` | Crudo: **`0.799`** · Solo máscara WDI: `0.059` | **`0.006`** | `[0.00275, 0.01303]` | `PASS` |
| **`N7_WDI_MACRO_RETROSPECTIVE`** | `Q2` `G16_GLOBAL_PANEL_47` (`K=0`, `m=6`, `GSJS`) | `power_and_benchmark.json` | `1000` | Kuramoto crudo: **`0.805`** (`[0.77930, 0.82837]`) · WDI masked: `0.067` (`[0.05310, 0.08421]`) | **`3` (`0.003`)** | `[0.00102, 0.00878]` | `PASS` |
| **`N8_PANEL_MONOTONE_COUPLED`** | `Q5` Paso 1 (`Calibración`, `0` viol. higiene) | `calibrated_thresholds.json` | `1000` | — | **`0.048`** | `[0.03639, 0.06307]` | `PASS` |
| **`N8_PANEL_MONOTONE_COUPLED`** | `Q5` Panel `18p × 30a` (`Benchmark`, `0` viol.) | `power_and_benchmark.json` | `1000` | OLS cuadrático ingenuo: **`0.130`** (`[0.11056, 0.15227]`) | Paso 1: **`42` (`0.042`)** · Simétrica falsa: **`0` (`0.000`)** | Paso 1: `[0.03122, 0.05628]` · Sim.: `[0.00000, 0.00383]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G13_QUARTERLY_168_BAROMETER` (`Calib.`) | `calibrated_thresholds.json` | `1000` | Solo `OU2D` (sin `N11`): `0.059` | **`46` (`0.046`)** | `[0.03466, 0.06081]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G14_QUARTERLY_124_PRES_POLL` (`Calib.`) | `calibrated_thresholds.json` | `1000` | Solo `OU2D` (sin `N11`): `0.057` | **`42` (`0.042`)** | `[0.03122, 0.05628]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G15_PARL_DYNAMIC_24` (`Calib.`) | `calibrated_thresholds.json` | `1000` | Solo `OU2D` (sin `N11`): `0.041` | **`27` (`0.027`)** | `[0.01862, 0.03900]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G1_ANNUAL_51` (`Calib.`) | `calibrated_thresholds.json` | `1000` | Solo `OU2D` (sin `N11`): `0.056` | **`41` (`0.041`)** | `[0.03036, 0.05515]` | `PASS` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G13_QUARTERLY_168_BAROMETER` (`Bench.`) | `power_and_benchmark.json` | `1000` | `Scheffer 1D` crudo: **`0.097`** (`[0.08017, 0.11692]`) · detrended: **`0.060`** (`[0.04690, 0.07647]`) | **`54` (`0.054`)** *(2,000-rep pooled `= 0.0500`)* | `[0.04162, 0.06979]` | `PASS_POOLED` |
| **`N11_SECULAR_DRIFT_NONCRITICAL`** | `Q6` `G15_PARL_DYNAMIC_24` (`Bench.`) | `power_and_benchmark.json` | `1000` | `Scheffer 1D` crudo: `0.018` (`[0.01142, 0.02827]`) · detrended: `0.021` (`[0.01378, 0.03189]`) | **`37` (`0.037`)** | `[0.02696, 0.05058]` | `PASS` |
| **`N12_MECHANICAL_ENP_HAZARD`** | `Q4 4B.1` `47p / 564 ep.` (`Calibración`) | `calibrated_thresholds.json` | `1000` | Cloglog crudo sin `ENP`: **`0.731`** | **`0.038`** *(det. ENP: `0.901`)* | `[0.02781, 0.05173]` | `PASS` |
| **`N12_MECHANICAL_ENP_HAZARD`** | `Q4 4B.1` `47p / 564 ep.` (`Bench.`, $\Delta\mathrm{ENP}=1.6$) | `power_and_benchmark.json` | `1000` | Cloglog sin `ENP`: **`0.776`** (`[0.74913, 0.80076]`, sesgo `+0.88086`, RMSE `0.95211`) | **`25` (`0.025`)** *(sesgo `+0.05567`, RMSE `0.45164`)* | `[0.01699, 0.03665]` | `PASS` |

---

## A.2 Fronteras de Potencia Positiva (`P2`, `P5`, `P5b_Hopf`, `P6..P8`) frente a *Baselines* Clásicos

### A.2.1 `P2_THERMOSTAT_V2_SCALED` (`Q1` — Invarianza de Escala y Sensibilidad en `G13..G15`)
La reparametrización $(a_m, a_p, Q) \propto \omega_d / \omega_{\mathrm{ref}}$ ($\omega_{\mathrm{ref}} = 0.4021238597\text{ rad/a}$) mantiene constantes $\zeta_{\mathrm{eff}} = 0.07439713$ (`max_zeta_drift = 1.3877787807814457e-17`) y $\operatorname{diag}(\Sigma_\infty) = [2.211517, 1.764847]$ (`max_sigma_inf_drift = 8.881784197001252e-16`) en los seis horizontes auditados (`30.0, 42.0, 50.0, 78.0, 120.0, 196.0` años; `gate2_v2_0_calibrated_thresholds.json` §`p2_thermostat_v2_certification`).

| Arquetipo (`design_id`) | Régimen de Ruido | `N_rep` | Sensibilidad Ciclo (`IC 95 % Wilson`) | Sensibilidad Quiralidad (`IC 95 % Wilson`) | Error Rel. Mediano `T` | Supera Frontera `0.85` |
| :--- | :---: | ---: | :---: | :---: | :---: | :---: |
| `G13_QUARTERLY_168_BAROMETER` | `GSJS` | `1000` | **`0.913`** (`[0.89391, 0.92893]`) | **`1.000`** (`[0.99617, 1.00000]`) | `0.0674` | `PASS` |
| `G13_QUARTERLY_168_BAROMETER` | `MEAN_SE2` | `1000` | **`0.917`** (`[0.89826, 0.93254]`) | **`0.999`** (`[0.99436, 0.99982]`) | `0.0674` | `PASS` |
| `G14_QUARTERLY_124_PRES_POLL` | `GSJS` | `1000` | **`0.916`** (`[0.89717, 0.93164]`) | **`0.997`** (`[0.99122, 0.99898]`) | `0.0674` | `PASS` |
| `G15_PARL_DYNAMIC_24` | `GSJS` | `1000` | **`0.854`** (`[0.83076, 0.87453]`) | **`0.995`** (`[0.98835, 0.99786]`) | `0.0702` | `PASS` |

### A.2.2 `P6_KURAMOTO_WDI_COUPLED` (`Q2`), `P7_CLOGLOG_ERA_ACCEL` (`Q4`) y `P8_PANEL_HORSESHOE` (`Q5`) vs. *Baselines* Clásicos

| Oráculo Positivo y Escenario (`1,000` réplicas/celda) | Régimen / Diseño | Potencia `PoliTopus v2.0.4` (`IC 95 % Wilson`) | Tasa Aparente Baseline Clásico (`IC 95 % Wilson`) | Diagnóstico Cuantitativo Cara a Cara (`power_and_benchmark.json`) |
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

### A.2.3 `P5_CRITICAL_SLOWING_DOWN` y `P5b_HOPF_CRITICAL_SLOWING_DOWN` (`Q6 v2.0.4`) vs. `Scheffer 1D`

| Oráculo / Arquetipo (`design_id`) | Intensidad (`Re lambda_max`) | Ruido | `seismograph_v2` `v2.0.4` (`IC 95 %`) | `Scheffer 1D Detrended` (`IC 95 %`) | `Scheffer 1D Crudo` (`IC 95 %`) | Media `tau_re_lambda_2d` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `P5` · `G13_QUARTERLY_168_BAROMETER` | `weak` (`-0.60 -> -0.22`) | `GSJS` | `0.053` (`[0.04076, 0.06867]`) | `0.080` (`[0.06475, 0.09847]`) | `0.158` (`[0.13671, 0.18191]`) | **`+0.0675`** |
| `P5` · `G13_QUARTERLY_168_BAROMETER` | `moderate` (`-0.60 -> -0.12`) | `GSJS` | `0.068` (`[0.05399, 0.08530]`) | `0.099` (`[0.08200, 0.11907]`) | `0.177` (`[0.15459, 0.20188]`) | **`+0.0998`** |
| `P5` · `G13_QUARTERLY_168_BAROMETER` | `strong` (`-0.60 -> -0.06`) | `GSJS` | **`0.079`** (`[0.06385, 0.09737]`) | `0.121` (`[0.10222, 0.14268]`) | `0.174` (`[0.15176, 0.19873]`) | **`+0.0981`** |
| `P5` · `G13_QUARTERLY_168_BAROMETER` | `strong` (`-0.60 -> -0.06`) | `MEAN_SE2` | **`0.064`** (`[0.05044, 0.08090]`) | `0.144` (`[0.12360, 0.16712]`) | `0.246` (`[0.22031, 0.27363]`) | **`+0.0846`** |
| `P5` · `G15_PARL_DYNAMIC_24` | `weak` (`-0.60 -> -0.22`) | `GSJS` | `0.050` (`[0.03813, 0.06531]`) | `0.023` (`[0.01537, 0.03428]`) | `0.022` (`[0.01457, 0.03309]`) | **`+0.1861`** |
| `P5` · `G15_PARL_DYNAMIC_24` | `moderate` (`-0.60 -> -0.12`) | `GSJS` | `0.049` (`[0.03726, 0.06419]`) | `0.031` (`[0.02192, 0.04367]`) | `0.026` (`[0.01780, 0.03782]`) | **`+0.2040`** |
| `P5` · `G15_PARL_DYNAMIC_24` | `strong` (`-0.60 -> -0.06`) | `GSJS` | **`0.059`** (`[0.04602, 0.07536]`) | `0.038` (`[0.02781, 0.05173]`) | `0.027` (`[0.01862, 0.03900]`) | **`+0.2060`** |
| `P5` · `G15_PARL_DYNAMIC_24` | `strong` (`-0.60 -> -0.06`) | `MEAN_SE2` | **`0.044`** (`[0.03294, 0.05855]`) | `0.032` (`[0.02276, 0.04482]`) | `0.026` (`[0.01780, 0.03782]`) | **`+0.2073`** |
| **`P5b_Hopf` · `G13_QUARTERLY_168_BAROMETER`** | `hopf_strong` (`-0.60 -> -0.06`, $\omega=0.45$) | `GSJS` | **`0.247`** (`[0.22126, 0.27467]`) | `0.227` (`[0.20210, 0.25399]`) | `0.322` (`[0.29376, 0.35160]`) | **`+0.2651`** |
| **`P5b_Hopf` · `G15_PARL_DYNAMIC_24`** | `hopf_strong` (`-0.60 -> -0.06`, $\omega=0.45$) | `GSJS` | **`0.037`** (`[0.02696, 0.05058]`) | `0.005` (`[0.00214, 0.01165]`) | `0.005` (`[0.00214, 0.01165]`) | **`+0.1392`** |

> **Corrección física verificada en `v2.0.4` (`03895f3`, `seismograph_v2.py`):** Regresar diferencias hacia atrás contemporáneas $(X_m - X_{m-1})/\Delta t_m$ sobre $X_m$ estimaba $(I - e^{A\Delta t})/\Delta t \approx -A$, invirtiendo el signo de $\operatorname{Re}(\lambda_{\max})$ tanto en bifurcaciones reales como de Hopf. En `v2.0.4`, la regresión causal rezagada de $V_m$ sobre el estado previo $X_{m-1}$ (con Ridge $10^{-6}(W-1)$, núcleo compartido con `OU 2D`/`N11` y ventana trimestral $\min(48, \operatorname{round}(0.30 n))$) estima $(e^{A\Delta t} - I)/\Delta t \approx A < 0$, recuperando $\bar{\tau}_{\operatorname{Re}\lambda,2D} > 0$ en **`10/10` (`100 %`)** de las celdas positivas y superando a `Scheffer 1D detrended` tanto en `G15 P5 strong` (`0.059` vs. `0.038`) como en `G13 P5b_Hopf` (**`0.247` vs. `0.227`**) sin violar el escudo `N11` ($\max \mathrm{FPR} = 0.046 \le 0.050$).

### A.2.4 Sensibilidad Extendida `S1_DEV <= 1995` + `USA` y Fronteras `MEAN_SE2` (`W2-A`: `gate2_v2_0_sensitivity_sweep.json`)

Ejecutado a escala completa (`2,302.8 s`, `--workers 4`, `BLAS = 1`, `master_seed = 20261120`, `36` tensores autorizados en `{CRI, DEU, GBR, NLD, SWE, USA}` con `max_year_ref_loaded = 1995` y `s2_oos_tensors_accessed = 0`; previo a la adición de `+8` tensores `S1_DEV` `MARPOR` en `82c2860`), el barrido `W2-A` certifica cuatro bloques de robustez:

1. **Bloque 1 — Cota pesimista `MEAN_SE2` frente a ruido empírico `GSJS` (`1,000` réplicas/celda):**
   - **`Q2` (`P6_KURAMOTO_WDI_COUPLED`, `G16_GLOBAL_PANEL_47`, `m = 6`):** La potencia del Triple Escudo `WDI` pasa de **`0.265`** (`[0.23858, 0.29322]`) a **`0.226`** (`[0.20115, 0.25294]`, $\Delta = -0.039$) en `K = 0.15`; de **`0.921`** (`[0.90263, 0.93615]`) a **`0.787`** (`[0.76055, 0.81125]`, $\Delta = -0.134$) en `K = 0.35`; y de **`0.998`** (`[0.99274, 0.99945]`) a **`0.969`** (`[0.95633, 0.97808]`, $\Delta = -0.029$) en `K = 0.60`.
   - **`Q6` (`P5_CRITICAL_SLOWING_DOWN` en `v2.0.4`):** Las tasas de alerta y $\bar{\tau}_{2D} > 0$ se mantienen estables entre `GSJS` y `MEAN_SE2` en `G13 moderate` (`0.079 -> 0.062`, $\Delta = -0.017$), `G13 strong` (`0.062 -> 0.051`, $\Delta = -0.011$), `G15 moderate` (`0.044 -> 0.052`, $\Delta = +0.008$) y `G15 strong` (`0.039 -> 0.049`, $\Delta = +0.010$).
2. **Bloque 2 — Barrido de vida media $\tau_{1/2} \in \{1.0, 2.0, 3.0, 5.0, 8.0, 12.0\}\text{ a}$ en `S1_DEV <= 1995`:** Verificando la fidelidad de la deconvolución ZOH en memoria frente al canal nativo (`gbr_d3_deconvolution_pearson_r = 0.999992`), la Tabla A.2d confirma que en **`GBR_MOOD_ANNUAL_S1DEV`** (`N = 51`, Clase II) **`tau_half_yr = 3.0`** minimiza $|\log(T_{\mathrm{ODE}}/T_{\mathrm{GLS}})| = \mathbf{0.5705}$ sin anti-fase (`-126.63°`), mientras en flujos instantáneos de Clase I (`GBR_EAD_UNSMOOTH_S1DEV` `N = 191` y `USA_EAD_UNSMOOTH_S1DEV` `N = 194`) **`tau_half_yr = 8.0`** elimina el apilamiento de frontera (`0.0000` en `GBR`, `0.0309` en `USA`, `m6_logit_applied = false`).

| Serie `S1_DEV <= 1995` (Clase) | $\tau_{1/2} = 1.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 2.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 3.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 5.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 8.0\text{ a}$ (`|log R| / M6`) | $\tau_{1/2} = 12.0\text{ a}$ (`|log R| / M6`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `GBR_MOOD_ANNUAL_S1DEV` (`II`, `N=51`) | `1.2393` / `0.6275` | `1.1471` / `0.3529` | **`0.5705`** / `0.1373` | `0.6181` / `0.0000` | `0.5892` / `0.0000` | `0.5778` / `0.0000` |
| `USA_F4_MOOD_ANNUAL_S1DEV` (`II`, `N=44`) | `1.6084` / `0.5909` | `2.2930` / `0.2500` | `3.1620` / `0.1136` | `null` / `0.0227` | `3.0707` / `0.0227` | `2.5630` / `0.0227` |
| `USA_F5_MOOD_QTR_S1DEV` (`II`, `N=149`) | `null` / `0.5302` | `1.3339` / `0.2752` | `1.0208` / `0.1074` | `0.9861` / `0.0000` | `0.7751` / `0.0000` | `0.6882` / `0.0000` |
| `GBR_EAD_UNSMOOTH_S1DEV` (`I`, `N=191`) | `0.6248` / `0.6283` | `0.3673` / `0.3508` | `0.2586` / `0.1571` | `0.1643` / `0.0000` | **`0.1551` / `0.0000`** | `0.1453` / `0.0000` |
| `USA_EAD_UNSMOOTH_S1DEV` (`I`, `N=194`) | `0.5886` / `0.6082` | `0.5863` / `0.3351` | `0.6219` / `0.1804` | `0.7810` / `0.0773` | **`0.8710` / `0.0309`** | `0.9745` / `0.0000` |

*Tabla A.2d. Barrido de $|\log(T_{\mathrm{ODE}}/T_{\mathrm{GLS}})|$ y masa de frontera `boundary_mass` (`M6`) en `S1_DEV <= 1995` (`gate2_v2_0_sensitivity_sweep.json` §`block2_tau_half_s1dev_sweep`).*

3. **Bloque 3 — Robustez del tamaño de ventana `window_obs ∈ {6, 8, 10, 12, 16}` en `Q6 v2.0.4`:**
   - **Especificidad empírica en `S1_DEV <= 1995`:** En la ventana canónica (`W = 8` / `48` trimestres), los `9` tensores `Tipo A` autorizados registran **`0/9` falsas alertas** (`min p_value_composite = 0.230`). En toda la rejilla multi-ventana (`45` evaluaciones: `38 OK` + `7 INSUFFICIENT_PREFIX_N`), se observa **`1/38` alerta (`2.6 %` $\le \alpha = 0.05$)** únicamente bajo ventana no canónica `W = 12` en `USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1` (`p_comp = 0.025` frente a `0.580` en `W = 8`).
   - **Compromiso de horizonte en `P5` (`200` réplicas/ventana):** En `G15_PARL_DYNAMIC_24`, aumentar `W` acorta monótonamente el horizonte máximo de alerta temprana desde `56.134 a` (`W = 6`, alerta `0.065`) hasta **`49.503 a`** (`W = 8`, $\bar{\tau}_{2D} = +0.2209$), `42.335 a` (`W = 10`, alerta `0.065`), `36.815 a` (`W = 12`, alerta `0.055`) y **`21.304 a`** (`W = 16`, alerta `0.045`), mientras en `G13` la regla adaptativa trimestral `W = 48` sostiene un horizonte de `29.50 a` con tasas `0.060–0.105` ($\bar{\tau}_{2D} \in [+0.1021, +0.1084]$).
4. **Bloque 4 — Mapa paramétrico de `N10_v2` (`9` puntos $\times$ `500` réplicas en `G9_ANNUAL_44` vs. `G13_QUARTERLY_168_BAROMETER`):** Revela el mecanismo físico exacto de `AutoDowngradeTo3B` (`mean_excess_chir_fpr_g9_minus_g13 = +0.0135`): sin luna de miel ni desgaste (`h_0 = 0, beta_w = 0`), `FPR_chir <= 0.036` en ambos relojes; cuando una luna de miel rápida ($\tau_h = 0.75\text{ a} < \Delta t_{\mathrm{anual}} = 1.0\text{ a}$) coexiste con desgaste o relevos frecuentes, el submuestreo anual infla la quiralidad aparente en `G9` respecto a `G13` ($\Delta t = 0.25\text{ a} < \tau_h$), según detalla la Tabla A.2e.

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

## A.3 Cobertura Verificada Nivel 1 en los `47` Países Vírgenes (`v2.0b_marpor` Real vs. `v2.0a_open`)

Auditada exclusivamente sobre metadatos Nivel 1 del manifiesto real `splits_manifest_v2_0.json` (`sha256: 666e4b1c…`, `reports/overnight/level1_coverage_readiness.json`, `0` `.npz` y `0` `.parquet` abiertos), la bóveda global comprende **`47` países no-USA** (`42` `PRIMARY_BLIND` + `5` `CONTINUATION_S1_FULL`: `CRI, DEU, GBR, NLD, SWE`; `USA` segregado como `BENCHMARK_CALIBRADO_POST_STAGE1`). De los `41` países no-USA en `MARPOR_COUNTRY_TO_ISO3`, **`25` materializaron `MARPOR_CABINET_SUPPLY`** cumpliendo simultáneamente `M1–M6` (`span >= 25 a`, `n_obs >= 10`) y cobertura `ParlGov × PartyFacts >= 70 %` de escaños (`21/21 WEST`, `ARG, MEX`, `CZE, SVK`), a los que se suman **`23` países no-USA en `PARTY_POLES_MARPOR`**, **`6` no-USA en `GARZIA_AFFECT_ELECTION` (`3ch Tipo A`)** y **`ESP` en `ESP_CIS_SYMPATHY_QUARTERLY` (`n = 131` trimestres `Tipo A`)**.

| Pregunta / Brazo Confirmatorio | Línea Base `v2.0a_open` (`/47`) | **`v2.0b_marpor` Real Observado (`/47` · `WEST/LATAM/CEE`)** | Techo Nominal `41p` (`/47`) | Diagnóstico Nivel 1 Verificado (`level1_coverage_readiness.json`) |
| :--- | :---: | :---: | :---: | :--- |
| **`Q1` (`F1` `<= 1` reloj/país)** | `32/47` (`20 ESP`, `12 PAN`) | **`33/47`** (`21 / 7 / 5`; `20 ESPECTRAL`, `13 PANEL`) | `42/47` | **`25` `MARPOR_CABINET_SUPPLY` (`Tipo A`)** + `8` respaldo (`COL, CRI, DOM, ECU, VEN, LVA, POL, SVN`); **`17/47`** en alta potencia `G15` (`n >= 18`) |
| **`Q2` (`Kuramoto + Escudo WDI`)** | `43/47` (`19 / 17 / 7`) | **`43/47`** (`19 / 17 / 7`; `3/3` cestas activas) | `43/47` | Faltan solo `4` (`GTM, HUN, ISL, LUX`); `31` países no-USA en `EAD_DYAD` llevan ahora signo ejecutivo `Tipo A` (`MARPOR`/`DPI`) |
| **`Q3A` (`ESP`–`COL` cero interp.)** | `EAD_DYAD` (`1993–2021`) | **`EAD_DYAD` (`ESP n=142` $\cap$ `COL n=104`, `1993–2021`)** | `EAD` + cand. `MARPOR` | `ESP MARPOR n=13` (`1977–2019`) y `COL MARPOR = None`: evita inyectar test sub-umbral en `F2 BH-FDR` (`0` dilución) |
| **`Q3B` (`Permutación Constit.`)** | `32/47` (`21 / 4 / 7`) | **`33/47`** (`22 Prop / 4 May / 7 Pres`) | `42/47` | Cobertura completa de los `3/3` regímenes constitucionales |
| **`Q4 Arm 4B.1` (`Supervivencia`)** | `47/47` (`1,446` ep.) | **`47/47`** (`21 / 18 / 8`; `1,446` ep. competitivos) | `47/47` | **`0` filas `parlgov_family_pre1975_offline_fallback`** en eras cubiertas por `MARPOR` (solo `2` interinos `1945` en `GBR/NLD` excluidos por `not caretaker_flag`) |
| **`Q4 Arm 4B.2` (`Desgaste / IQR`)** | `23/47` (`9 / 13 / 1`) | **`23/47`** (`9 / 13 / 1`; `23/23` cubren pre y post-1996) | `23/47` | `Arm 4A` (`WWZ` $\ge 75\text{ a}$ condicional a `F1`) dispone de `8/47` relojes `F1` largos observados |
| **`Q5` (`Polarización / Afecto`)** | `44/47` (`20 / 17 / 7`) | **`45/47`** (`21 / 17 / 7`; ausentes `GTM, HUN`) | `46/47` | **`23/45` en `Tipo A` puro** (`6 GARZIA` + **`1 ESP_CIS n=131`** + `16 PARTY_POLES_MARPOR`) + `22 VDEM_IDEOL` |
| **`Q5` (`Erosión año exacto F7`)** | `39/47` (`20 / 13 / 6`) | **`40/47`** (`20 / 14 / 6`) | `42/47` | **`26/40` cruzados con ideología `Tipo A`** (`25 MARPOR_CABINET_SUPPLY` + `1 PARTY_POLES` [`LVA`]) + `14 VDEM_IDEOL` |
| **`Q6` (`Sismógrafo Tipo A`, `n >= 11`)** | `23/47` (`26` c/sensor) | **`24/47` (`21 / 2 / 1`) de `29/47` c/sensor `Tipo A`** | `41/47` | **`ESP` salta a `ESP_CIS_SYMPATHY_QUARTERLY` (`n=131`, `W=39`)**, `COL n=19` intacto, `MEX` + `20 WEST` en `MARPOR`; `5` en borde `n=10` (`ARG, CZE, POL, SVK, SVN`) |

---

## A.4 Protocolo Paso a Paso de Replicación Abierta, Sellos `SHA-256` y Licencias

### A.4.1 Reproducción Determinista Paso a Paso (`Python 3.12` + `uv`)
1. **Sincronización exacta del entorno virtual:**
   ```powershell
   uv sync --locked
   ```
2. **Fijación de determinismo algebraico (`1` hilo BLAS) y ejecución de las `10` suites obligatorias de `AGENTS.md` §4 (`70` tests):**
   ```powershell
   $env:OMP_NUM_THREADS="1"; $env:OPENBLAS_NUM_THREADS="1"; $env:MKL_NUM_THREADS="1"; $env:NUMEXPR_NUM_THREADS="1"
   .venv\Scripts\pytest.exe tests/test_gate1_v12b_anes.py tests/test_gate1_v20_global.py tests/test_gate2_v20_oracles_and_calibration.py tests/test_gate2_v20_power_frontiers.py tests/test_gate2_v20_sensitivity.py tests/test_gate2_ast_quarantine.py tests/test_gate3_v20_redteam.py tests/test_v20b_marpor_e2e_rehearsal.py tests/test_gate3_v20_edge_cases_and_perf.py tests/test_figures_svg_generator.py -q
   ```
3. **Verificación en 1 clic de hashes criptográficos, convergencia `4-way v2.0.3`, radiografía Nivel 1, figuras `.svg` y ceguera `S2_OOS`:**
   ```powershell
   .venv\Scripts\python.exe scripts/verify_reproducibility.py
   .venv\Scripts\python.exe scripts/audit_level1_coverage_readiness.py
   .venv\Scripts\python.exe -m scripts.figures.build_all_figures --workers 1
   .venv\Scripts\python.exe -m politopus.runners.run_gate3_v2 --dry-run
   ```
   *(Nota de gobernanza: `--seal-prereg-v2` y `--execute-stage2-global --workers 4` están reservados exclusivamente para el acto único de apertura con autorización humana explícita).*
4. **Presupuesto empírico y proyectado de tiempo y memoria para `Stage 2 Global` (`perf_benchmark_47p.json`):** En medición real a `1` hilo (`BLAS = 1`, Python `3.12.16` `win32`) sobre un bundle sintético completo de **`47` países** (`191` tensores `RC`, `41` relojes `F1`, `863` episodios de gabinete) con `b_base = b_max = 99`, la ejecución íntegra (`3A + 3B + reporte`) tardó **`347.578 s`** (`3A = 283.382 s`, `3B = 63.885 s`, escalado `47p/12p = 3.57×`), con un pico RSS de sistema operativo de **`170.621 MB`** (`tracemalloc = 17.592 MB`). Para el disparo maestro `Stage 2` (`b_base = 999`, `b_max = 4,999`, umbral `p <= 0.05`), la proyección analítica bajo tasas de escalado del `5 % / 25 % / 100 %` estima **`59.34 / 97.51 / 240.63 min`** con `--workers 1` (`0.347 GB` RAM pico) y **`33.73 / 54.80 / 133.84 min`** con `--workers 4`, alcanzando una RAM pico proyectada de solo **`0.617 GB`** (**`15.383 GB` de margen libre** bajo el presupuesto de `16.0 GB` y muy por debajo del tope contractual de `3.5 GB`).

### A.4.2 Censo y Sellos `SHA-256` Auditados de `Gate 1 v2.0b_marpor` (`audit_gate1_v2_0b_certification.json`)
- **Manifiestos y contratos sellados:**
  - `splits_manifest.json` (`v1.2b`, `375/375` `.npz` verificados bit a bit por `V20`): `963cb58b34c8197d3916d4b1c1f9799a1f0e143ce4a1a86f66be4df9c5d0505d`.
  - `splits_manifest_v2_0.json` (`wave = "v2.0b_marpor"`, `585` `.npz` totales = `375` `v1.2b` + `210` añadidos en `v2.0`; `44` autorizados en `Gate 2`): `666e4b1c7b90389193b27d9b703295b9a9155e2fe9b291e9dd76db8c49fba546`.
  - `gate1_raw_manifest_v2_0.json`: `c4caa056fff618e1b1821fbbdbeb77855c3100cbbb4aeebdc4d643ab061662ac`.
  - `gate1_canonical_manifest_v2_0.json`: `5b6e2959990d08b1d61909fda6f14b28f7e62ffc3b09c9c8d9a1fd60e121a247`.
  - `gate1_v2_0_audit.json`: `4ff629236c70fd4dd6307b3aaaa612e4a43fa1f7ecfd3327ca3a560d04d99ecc`.
  - `gate3_contracts_v2_0.json` (`gate3_contracts_v2.0.3`): `12ba26dbf7dc4c7a459b49e6a89bb47eff0be340f17869745a04f5915b535c8b`.
- **Higiene certificada de conectores y paneles (`20/20` vectores `V1–V20` en `PASS_ZERO_LEAKS`):**
  - `MARPOR MPDS2025a`: `31` `.npz` en `MARPOR_CABINET_SUPPLY` (`26 RC + 5 s1_dev`, `5ch Tipo A`) y `27` `.npz` en `PARTY_POLES_MARPOR` (`24 RC + 3 s1_dev`, `6ch Tipo A`).
  - `ESP_CIS_SYMPATHY_QUARTERLY`: `1` `.npz` `RC` (`ESP_ESP_CIS_SYMPATHY_QUARTERLY_RC_S1.npz`, `sha256: 46c98f64198c…`, `131` trimestres continuos `1989Q4–2023Q1` = `33.25 a`, `3ch Tipo A`, `PANEL`, `0` interpolación, `51/52` etiquetas partidistas cruzadas dinámicamente con `MARPOR`).
  - `GARZIA_AFFECT_ELECTION`: `139` filas ensambladas `3ch Tipo A` en `16` países (`7` `.npz` `RC` emitidos: `2 ESPECTRAL` [`DEU, GBR`] + `5 PANEL` [`AUS, CAN, NOR, SWE, USA`], `0` contaminación con `V-Party`).
  - `EAD 3.0`: `4,718` trimestres observados retenidos (`1,481` imputados descartados de `6,199`), `26` `.npz` emitidos (`24 RC + 2 s1_dev`, `100 %` clase `B` y `q6_eligible = False`).
  - `cabinet_episodes_v2_0.parquet`: `1,574` filas en `48` países (`1,446` competitivos no-USA, `116` `caretaker_rows`, `3` filas del Frente Nacional colombiano `1962/1966/1970`); espejo `s1_dev/` con `93` episodios (`82 marpor_rile + 9 dpi_execrlc + 2 caretaker 1945`).
  - `wdi_macro_controls_v2_0.parquet`: `2,978` filas en `48` países (`1960–2025`), `0` valores no-nulos de `wdi_unemp_ilo_pct` antes de `1991`; espejo `s1_dev/` con `216` filas (`1960–1995`).

### A.4.3 Licencias Abiertas (`CC BY-SA 4.0`) y Exclusión Legal de Crudos Manuales
- **Código, oráculos sintéticos y artefactos derivados (`CC BY-SA 4.0`):** El motor analítico `PoliTopus`, los generadores de oráculos (`oracles/`), los pliegos de prerregistro y los recibos agregados de auditoría se publican para replicación científica abierta en compatibilidad con la licencia **`CC BY-SA 4.0`** que rige fuentes troncales comparadas (*p. ej.*, `V-Dem` / `V-Party` `CC BY-SA 4.0`, `ParlGov` `CC BY-SA` y Banco Mundial `WDI` `CC BY 4.0`).
- **Exclusión estricta de archivos crudos manuales en Git (`data/raw/manual/`):** En cumplimiento de las licencias de terceros y de `AGENTS.md` §1.6, los ficheros fuente obtenidos mediante registro académico o extracción oficial manual —específicamente **`ANES`**, **`CIS España`** (`esp_cis_official_series_1978_2026.csv` y `.zip`), **`DPI2023`**, **`EAD 3.0`** (`Quarterly_11282023.csv`), **`MARPOR`** (`MPDataset_MPDS2025a_stata14.dta`) y **`Mood5224`** (`Stimson`), así como cualquier credencial `.env`— están **físicamente excluidos del control de versiones**. Los replicadores externos deben obtener dichos archivos de sus depositarios institucionales oficiales, alojarlos en `data/raw/manual/` y verificar la coincidencia exacta de sus sumas `SHA-256` contra `gate1_raw_manifest_v2_0.json` antes de regenerar los tensores canónicos.

---

## A.5 Registro Criptográfico Sellado y Síntesis `3B+` de `Stage 2 Global` (`47` Países Vírgenes)

### A.5.1 Recibos Criptográficos `SHA-256` de `Stage 2 Global` (`PREREGISTRO`, `3A`, `3B`, `3C`, `INFORME` y `3B+`)

| Artefacto Sellado (`Stage 2 Global`) | Rol Epistémico / Verificación | `SHA-256` Exacto |
| :--- | :--- | :--- |
| `docs/PREREGISTRO_v2.0_GLOBAL.json` | Prerregistro inmutable (`wave = "v2.0b_marpor"`, `contracts = 12ba26db…`) | `6a2ed2fce314eefa62f66da1b7614afd988671007fbd7d8c8808b60b347f036c` |
| `reports/gate3_stage2_global/chamber_3a/3a_execution_receipt.json` | Recibo `3A` (`STAGE2_GLOBAL_47`, `usa_excluded_from_stage2_fdr = True`, `44` cortes `Gate 2` omitidos) | `b385f5da11db9d46482dfcaddf3175cf7a0c95ef9e0ed8e0f4c3d1e7f3ba0f92` |
| `reports/gate3_stage2_global/chamber_3a/3a_spell_results.json` | `33` relojes primarios `F1` (`0` `USA`, `5` Hooke `L1`, `21` `L0`, `7` `SubN`) | `3f6cdb54d4445b694b83aa499ce70ddf240cf6dce0aed3a9757672fe355e78e4` |
| `reports/gate3_stage2_global/chamber_3a/3a_fdr_ledger.json` | Libro mayor `BH-FDR` (`115` pruebas activas + `22` `underpowered_registry`, `0` `USA`) | `79b6ad5f64239c856986d8ac4671cbd7d96d706950122a97c00e9437e916b47f` |
| `reports/gate3_stage2_global/chamber_3a/3a_manifesto_verdicts.json` | Veredictos `3A`: `Q1=MATIZADA`, `Q2=REFUTADA`, `Q3=MATIZADA`, `Q4=REFUTADA`, `Q5=REFUTADA`, `Q6=REFUTADA` | `841937fe3d0194fb3b43eeb2394627131bc0f82bfa7dc197beafdaa8fec83cb7` |
| `reports/gate3_stage2_global/chamber_3a/3a_usa_post_stage1_benchmark.json` | Espejo aislado `USA` (`24` `RC`, `18` `R2` excluidos, `included_in_stage2_fdr = False`) | `3d22943b943ed159c328c50b99f676b71c1c947361d77c7b24bacd02b95cad89` |
| `reports/gate3_stage2_global/chamber_3a/3a_redteam_v2.json` | Certificación Red Team `G3-V2-RT1..RT18` (`18/18 PASS_ZERO_VIOLATIONS`) | `c79255d1ec08a5b86e0a14807b5b6be6d5424354400cf74d3ef0207019588d9b` |
| `reports/gate3_stage2_global/chamber_3b/3b_emergence_scan.json` | Escaneo exploratorio `3B.1–3B.6` + espejo `USA` (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`) | `a1c52c8a916481fe525cb530c0a86cf0a45e30b79cea5453297269fe429ebf9d` |
| `reports/gate3_stage2_global/chamber_3c/3c_context_triangulation.json` | Triangulación `3C` (`19` entradas validadas `G3-V2-RT13`, `modifies_3a_or_3b_math = False`) | `2f1e6e0df3d60d743ee2f329941bcb11864928129aa5a5bf3eb52905d2452175` |
| `reports/gate3_stage2_global/INFORME_STAGE2_GLOBAL.md` | Informe tripartito sellado (`validated_3c = True`, `0` decimales sin respaldo en Parte I) | `a807bf6196e517895db2575d1f1d34fa55520b877cb738d5a34713216e9bff5e` |
| `reports/gate3_stage2_global/chamber_3b/3b_deep_dive_post_seal.json` | Síntesis `3B+` post-sello (`scripts/analyze_stage2_3b_plus.py`, determinista `PYTHONHASHSEED`) | `a0f5f885bbc46ed4298f5ad8f843bcc2f3d55231c44f36ccd1393204b455b9f7` |
| `reports/gate3_stage2_global/chamber_3b/3b_deep_dive_post_seal.md` | Memoria narrativa `3B+` (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`) | `2cf3d791e6422ab76ef7d480c3cbe5430e03687bd5a47a52b2f31b968325187c` |

### A.5.2 Síntesis Cuantitativa `3B+` (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`) y Verificación Post-Apertura
- **Leyes físicas `WSINDy` / Hooke (`3A F1` + `3B.6` + `USA`):**
  - En `3A F1` (`33` relojes), los `5` sistemas `HOOKE_DAMPED_OR_COUPLED_2D / L1_DAMPED_2ND` (`NOR`, `NZL`, `DOM`, `IRL`, `GRC`) son exactamente los `5` relojes con `BIC` causal estrictamente negativo (`[-2.2958, -0.5486]` frente a `[0.0000, +0.2503]` en los `21` `L0_OU1D`), doblando las medianas de $|\operatorname{Im}(\lambda_J)|$ (`0.3304` vs. `0.1548`) y *winding* (`2.5492` vs. `1.2958`).
  - En `3B.6` (`23` pares trimestrales `EAD 3.0`), `6` pares recuperan `L1_LINEAR` (`PRT`, `URY`, `SLV`, `DEU`, `ESP`, `GBR`; mediana $|L_z| = 0.3846$ vs. `0.1267` en `16` `L0_OU_DIAG`) y **`CHE`** es el único sistema `NONLINEAR_DUFFING_OR_HOPF / L2_QUAD` del universo de `48` países ($T_{\mathrm{ODE}} = 17.54\text{ a}$, $L_z = +0.61226$, $p = 0.02$). Los `5/5` países presentes en ambos dominios (`CHE, DEU, ESP, GBR, PRT`) desbloquean física `2D` solo al pasar de cadencia electoral a trimestral (`N_eff = 58–132`). En `USA`, únicamente `USA_ANES_PARTY_AFFECT_LIKES` (`1/24`) recupera `L1_DAMPED_2ND` ($T_{\mathrm{ODE}} = 12.74\text{ a}$, coincidencia exacta con `Stage 1`).
- **Control de cadencia en la asimetría `3B.4` (`Tipo A` vs. `Tipo B`):** Sobre `345` series `RC` vírgenes (`83` `Tipo A`, `262` `Tipo B`), la razón bruta de `841` vs. `20` eventos (`42.05×`, o `13.32×` normalizada por serie) responde conjuntamente a cadencia (`V-Party` electoral `Tipo B` rompe al `5.75 %`, equiparable al `6.10 %` de `MARPOR`/`ParlGov` `Tipo A`, mientras `151` series anuales `V-Dem` aportan `666/861 = 77.35 %` de rupturas) y a la cola `2024–2025` (`33/33 = 100 %` anomalías de nivel en `Tipo B` frente a `0` rupturas en `82` series electorales `Tipo A`).
- **Rotación cultural (`3B.3`), anti-tautología (`3B.1`) y fricción (`3B.2`):** `21/23` países `PARTY_POLES_MARPOR` vírgenes (`+ USA`: `22/24 = 91.7 %`) presentan pendiente `galtan` positiva (mediana `+0.002944/a`, cuota mediana `0.3091 → 0.4027`, máximo `NLD = 0.5452` post-2008). En `3B.1`, solo `22/140` (`15.7 %`) pares significativos cruzan fuentes independientes; en `3B.2`, la mediana de razón de velocidad bajo fricción es `0.8849` global (`158` evaluables) frente a `1.1744` en `USA`.
- **Replicación del Atlas Visual Completo (`fig01`–`fig10` + `index.html`) y Nota Post-C1:**
  ```powershell
  # Regenera fig07-fig10 y actualiza index.html (preservando fig01-fig06 intactos bit a bit)
  .venv\Scripts\python.exe -m scripts.figures.build_stage2_figures --workers 1
  .venv\Scripts\pytest.exe tests/test_figures_svg_generator.py -q
  # Re-compila y verifica el sello de INFORME_STAGE2_GLOBAL.md (validated_3c == True)
  .venv\Scripts\python.exe -m politopus.runners.run_gate3_v2 --chamber compile-report
  ```
  *(Nota post-C1: dado que `docs/PREREGISTRO_v2.0_GLOBAL.json` y `reports/gate3_stage2_global/` existen legítimamente tras la apertura autorizada, las `7` guardas pre-sello `PREREGISTRO_v2.0_GLOBAL.json == False` distribuidas en las `10` suites de `AGENTS.md` §4 —`test_gate2_v20_full_calibration_artifacts_verified_and_unsealed`, `test_gate2_v20_power_and_benchmark_full_artifacts_verified`, `test_gate2_v20_sensitivity_sweep_full_artifacts_verified`, `test_rt1_rt2_rt3_rt4_prereg_sealing_wave_and_retuning_locks`, `test_cli_dry_run_and_synthetic_stage2_3a_3b_compile_end_to_end`, `test_v20b_marpor_end_to_end_rehearsal_in_tmp_path` y `test_level1_coverage_readiness_synced_to_v20b_manifest`— están diseñadas para bloquear únicamente antes del sello, mientras las comprobaciones de inmutabilidad `Stage 1`, los `20` módulos congelados, la convergencia `4-way`, el determinismo `PYTHONHASHSEED`, `run_gate3_v2_redteam()` `18/18` y el resto de las suites siguen siendo verificables al `100 %`).*
