# Informe de Calibración y Certificación de Oráculos — `Gate 2 v2.0` (`R-G2-V2-1..8`)

> **Estado del Prerregistro:** `PREREGISTRO_v2.0_GLOBAL.json` **NO SELLADO** (detención controlada para auditoría independiente y enchufe posterior de `MARPOR` `v2.0b`).  
> **Ceguera `S2_OOS`:** `0` tensores `S2_OOS` abiertos (`36` tensores autorizados en `S1_DEV` + `S1_LONG_DEV`, `max(year_ref) = 1995`, países = `CRI,DEU,GBR,NLD,SWE,USA`).

## Resumen Ejecutivo de Compuertas `Gate 2 v2.0`

- **Réplicas por celda de certificación:** `1000` (modo `full`, semilla maestra `20261120`)
- **SHA-256 `PLANE_REGISTRY_V20`:** `ed904d69cad65738349cdfdcc44e338dfaaf8827214d4f932d5ea4e0a495f2c9`
- **`R-G2-V2-1` (`N10_v2` + `AutoDowngradeTo3B`):** `max_fpr_cycle = 0.0170`, `max_fpr_chirality = 0.0520` → **`signed_approval_promoted_to_3a = False`** (`auto_downgrade_to_3b_triggered = True`, reloj primario F1 recomendado: `MARPOR_CABINET_SUPPLY`)
- **`R-G2-V2-2` (`N11_SECULAR_DRIFT_NONCRITICAL` Q6):** `max_fpr_q6 = 0.0400` → **`PASS`**
- **`R-G2-V2-4` (`P2_THERMOSTAT_V2_SCALED` invarianza de escala):** `max_zeta_drift = 1.39e-17`, `max_sigma_inf_drift = 8.88e-16` → **`PASS`**
- **`R-G2-V2-7` (Nulos de Panel `Q2/Q4/Q5`):** `N7_WDI = 0.0060` (vs crudo `0.7990`), `N12_ENP = 0.0380` (vs crudo `0.7310`), `N8_Panel Q5 = 0.0480` → **`PASS`**
- **`R-G2-V2-3` (Calibración `tau_1/2` en `USA + GBR S1_DEV <= 1995`):** Clase I = `8.0 a`, Clase II = `3.0 a` (`d3yr_minimizes_abs_log_T_ratio (0.5705 <= 0.5892)`)

## 1. Candado Duro `N10_ZOH_ALTERNATION_INDEPENDENT` v2.0 (`R-G2-V2-1`)

| Arquetipo | Variante | `N_rep` | `FPR Ciclo` (`IC95% Wilson`) | `FPR Quiralidad` (`IC95% Wilson`) | Cumple `<= 0.05` |
| :--- | :--- | ---: | :--- | :--- | :---: |
| `G9_ANNUAL_44` | `primary_gamma_k2_tanh` | 1000 | `0.0100` (`[0.0054, 0.0183]`) | `0.0520` (`[0.0399, 0.0676]`) | `AUTO_DOWNGRADE_3B` |
| `G10_QUARTERLY_149` | `primary_gamma_k2_tanh` | 1000 | `0.0160` (`[0.0099, 0.0258]`) | `0.0390` (`[0.0287, 0.0529]`) | `PASS` |
| `G11_QUARTERLY_196_IRR` | `primary_gamma_k2_tanh` | 1000 | `0.0170` (`[0.0106, 0.0271]`) | `0.0440` (`[0.0329, 0.0585]`) | `PASS` |
| `G13_QUARTERLY_168_BAROMETER` | `primary_gamma_k2_tanh` | 1000 | `0.0150` (`[0.0091, 0.0246]`) | `0.0350` (`[0.0253, 0.0483]`) | `PASS` |
| `G14_QUARTERLY_124_PRES_POLL` | `primary_gamma_k2_tanh` | 1000 | `0.0070` (`[0.0034, 0.0144]`) | `0.0200` (`[0.0130, 0.0307]`) | `PASS` |
| `G13_QUARTERLY_168_BAROMETER` | `sensitivity_exp_k1_tanh` | 1000 | `0.0060` (`[0.0027, 0.0130]`) | `0.0170` (`[0.0106, 0.0271]`) | `PASS` |
| `G14_QUARTERLY_124_PRES_POLL` | `sensitivity_gamma_k2_dpi_discrete` | 1000 | `0.0150` (`[0.0091, 0.0246]`) | `0.0400` (`[0.0295, 0.0540]`) | `PASS` |

## 2. Candado Anti-Deriva Secular `N11_SECULAR_DRIFT_NONCRITICAL` (`R-G2-V2-2`, `Q6`)

| Arquetipo | `N_rep` | `FPR Compuesto Q6` (`IC95% Wilson`) | `FPR Solo OU2D (sin N11)` | Estado |
| :--- | ---: | :--- | ---: | :---: |
| `G13_QUARTERLY_168_BAROMETER` | 1000 | `0.0220` (`[0.0146, 0.0331]`) | `0.0360` | `PASS` |
| `G14_QUARTERLY_124_PRES_POLL` | 1000 | `0.0340` (`[0.0244, 0.0471]`) | `0.0460` | `PASS` |
| `G15_PARL_DYNAMIC_24` | 1000 | `0.0400` (`[0.0295, 0.0540]`) | `0.0460` | `PASS` |
| `G1_ANNUAL_51` | 1000 | `0.0290` (`[0.0203, 0.0413]`) | `0.0360` | `PASS` |

## 3. Certificación de Nulos de Panel (`R-G2-V2-7`: `Q2`, `Q4`, `Q5`)

| Oráculo de Panel | `N_rep` | `FPR Sin Escudo / Crudo` | `FPR Con Escudo v2.0` (`IC95% Wilson`) | Estado |
| :--- | ---: | ---: | :--- | :---: |
| `N7_WDI_MACRO_RETROSPECTIVE` (`Q2`) | 1000 | `0.7990` | `0.0060` (`[0.0027, 0.0130]`) | `PASS` |
| `N12_MECHANICAL_ENP_HAZARD` (`Q4 Arm 4B.1`) | 1000 | `0.7310` | `0.0380` (`[0.0278, 0.0517]`) | `PASS` |
| `N8_PANEL_MONOTONE_COUPLED` (`Q5 Paso 1`) | 1000 | `N/A` | `0.0480` (`[0.0364, 0.0631]`) | `PASS` |

## 4. Invarianza de Escala y Frontera de Potencia `P2_THERMOSTAT_V2_SCALED` (`G13..G15`)

| Arquetipo | Régimen | `N_rep` | `Sens. Ciclo` (`IC95% Wilson`) | `Sens. Quiralidad` (`IC95% Wilson`) | Error rel. mediano `T` |
| :--- | :--- | ---: | :--- | :--- | ---: |
| `G13_QUARTERLY_168_BAROMETER` | `GSJS` | 1000 | `0.9130` (`[0.8939, 0.9289]`) | `1.0000` (`[0.9962, 1.0000]`) | `0.0674` |
| `G13_QUARTERLY_168_BAROMETER` | `MEAN_SE2` | 1000 | `0.9170` (`[0.8983, 0.9325]`) | `0.9990` (`[0.9944, 0.9998]`) | `0.0674` |
| `G14_QUARTERLY_124_PRES_POLL` | `GSJS` | 1000 | `0.9160` (`[0.8972, 0.9316]`) | `0.9970` (`[0.9912, 0.9990]`) | `0.0674` |
| `G15_PARL_DYNAMIC_24` | `GSJS` | 1000 | `0.8540` (`[0.8308, 0.8745]`) | `0.9950` (`[0.9883, 0.9979]`) | `0.0702` |

## 5. Calibración Empírica `tau_1/2` (`USA` + `GBR S1_DEV <= 1995`, Cero `S2_OOS`)

| Etiqueta | Tensor | Clase | `tau_1/2` | `N` | `T_GLS` (`p`) | `T_ODE` | `|log(T_ODE/T_GLS)|` | Fase (`deg`) | Doble Int. Anti-fase | `L_z` (`p`) |
| :--- | :--- | :--- | ---: | ---: | :--- | ---: | ---: | ---: | :---: | :--- |
| `GBR_MOOD_S1DEV_x_STOCK_D3YR` | `GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `3.0` | 51 | `28.57y` (`0.845`) | `50.55y` | `0.5705` | `-126.6°` | `False` | `-0.2085` (`0.195`) |
| `GBR_MOOD_S1DEV_x_STOCK_D8YR` | `GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `8.0` | 51 | `28.57y` (`0.635`) | `51.50y` | `0.5892` | `-109.2°` | `False` | `-0.2250` (`0.195`) |
| `USA_MOOD_x_DIRECT_HOUSE_SUPPLY_TAU0` | `USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `0.0` | 22 | `13.59y` (`0.820`) | `32.01y` | `0.8569` | `+25.2°` | `False` | `+0.1409` (`0.390`) |
| `USA_F4_MOOD_ANNUAL_x_STOCK_D8YR` | `USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `8.0` | 44 | `14.36y` (`0.010`) | `309.62y` | `3.0707` | `-136.2°` | `False` | `-0.0933` (`0.665`) |
| `USA_F5_MOOD_QTR_x_STOCK_D8YR` | `USA_USA_MOOD_QUARTERLY_S1DEV_S1` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `8.0` | 149 | `14.81y` (`0.015`) | `32.14y` | `0.7751` | `-138.7°` | `False` | `-0.2739` (`0.170`) |
| `USA_EAD_SIGNED_SMOOTH_x_STOCK_D8YR` | `USA_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `8.0` | 194 | `14.97y` (`0.005`) | `36.67y` | `0.8956` | `+151.2°` | `True` | `+0.2863` (`0.120`) |
| `USA_EAD_SIGNED_UNSMOOTH_x_STOCK_D8YR` | `USA_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `8.0` | 194 | `14.97y` (`0.005`) | `35.77y` | `0.8710` | `+149.6°` | `True` | `+0.2973` (`0.100`) |
| `GBR_EAD_SIGNED_SMOOTH_x_STOCK_D8YR` | `GBR_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `8.0` | 191 | `28.29y` (`0.415`) | `32.54y` | `0.1402` | `-159.2°` | `True` | `-0.2438` (`0.125`) |
| `GBR_EAD_SIGNED_UNSMOOTH_x_STOCK_D8YR` | `GBR_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `8.0` | 191 | `28.29y` (`0.415`) | `33.03y` | `0.1551` | `-159.9°` | `True` | `-0.2360` (`0.180`) |

## 6. Calibración Sismógrafo `Q6` (`seismograph_v2`) y Bloqueo `G3-V2-RT14` en `S1_DEV`

### 6.1 Bloqueo `CausalClassViolationError` Verificado sobre `Tipo B` / *Dyad-Ratios* en `S1_DEV`

| Tensor `S1_DEV` | País | Familia | `smoothing_causality` | Bloqueado (`CausalClassViolationError`) |
| :--- | :---: | :--- | :--- | :---: |
| `GBR_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1` | `GBR` | `EAD_DYAD_APPROVAL_QUARTERLY` | `BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD` | **`True`** |
| `GBR_GBR_POLICY_MOOD_ANNUAL_S1DEV_S1` | `GBR` | `GBR_POLICY_MOOD_ANNUAL` | `BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS` | **`True`** |
| `USA_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV_S1` | `USA` | `EAD_DYAD_APPROVAL_QUARTERLY` | `BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD` | **`True`** |

### 6.2 Diagnóstico `Q6` sobre Tensores `Tipo A` Autorizados (`USA` + `S1_DEV <= 1995`)

| Tensor | País | Familia | `N` | Prefijos | `tau_2d` | `p_OU2D` | `p_N11` | `p_comp` | Alerta `Q6` |
| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `DEU_PARLGOV_COMPETITION_S1DEV_S2` | `DEU` | `PARLGOV_COMPETITION` | 13 | 6 | `+0.2000` | `0.4550` | `0.4800` | `0.4800` | `False` |
| `GBR_PARLGOV_COMPETITION_S1DEV_S2` | `GBR` | `PARLGOV_COMPETITION` | 14 | 4 | `-0.3333` | `0.7950` | `0.8600` | `0.8600` | `False` |
| `NLD_PARLGOV_COMPETITION_S1DEV_S2` | `NLD` | `PARLGOV_COMPETITION` | 15 | 8 | `-0.2857` | `0.8550` | `0.8650` | `0.8650` | `False` |
| `SWE_PARLGOV_COMPETITION_S1DEV_S1` | `SWE` | `PARLGOV_COMPETITION` | 16 | 9 | `-0.7222` | `0.9700` | `0.9700` | `0.9700` | `False` |
| `USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1` | `USA` | `USA_ANES_PARTY_AFFECT_LIKES` | 17 | 10 | `-0.1111` | `0.9350` | `0.9250` | `0.9350` | `False` |
| `USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2` | `USA` | `USA_EXEC_APPROVAL_QUARTERLY` | 196 | 43 | `-0.0742` | `0.6650` | `0.6250` | `0.6650` | `False` |
| `USA_USA_EXEC_COMPETITION_BIENNIAL_S1LONG_S1` | `USA` | `USA_EXEC_COMPETITION_BIENNIAL` | 70 | 11 | `+0.0909` | `0.4700` | `0.3300` | `0.4700` | `False` |
| `USA_USA_HOUSE_POPVOTE_BIENNIAL_S1LONG_S1` | `USA` | `USA_HOUSE_POPVOTE_BIENNIAL` | 48 | 8 | `-0.2143` | `0.6950` | `0.6350` | `0.6950` | `False` |
| `USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1` | `USA` | `USA_PRES_ELECTION_INCUMBENCY` | 42 | 5 | `+0.6000` | `0.1800` | `0.1450` | `0.1800` | `False` |

## 7. Hashes SHA-256 de los 4 Módulos Aditivos `v2.0` (Base para Futuro Sello `v2.0`)

| Módulo | SHA-256 |
| :--- | :--- |
| `politopus/panel_fe_v2.py` | `c7cbaccd6ab0c7ffc5df946001e0629686bc2daef253af92ae5beaf445ca96df` |
| `politopus/planes_v2.py` | `cc24594f0eb609396cd3e3f7073c04725055850e8c1d1f0b95c0c17651ecdc19` |
| `politopus/seismograph_v2.py` | `39bf942b4bfe939d0641d6e5c5ac290459b640c9489fcd52beed8a61348b0b79` |
| `politopus/sync_v2.py` | `7009570f492a7d2361def475f3152950c025e7921e5916cde4998c547c5a3053` |
