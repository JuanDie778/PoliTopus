# PoliTopus Stage 2 Global — Post-Seal Deep-Dive (`3B+`) & Hooke/WSINDy Physical Law Synthesis

> [!IMPORTANT]
> **Etiqueta Epistémica Obligatoria:** `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`  
> **Inmutabilidad Criptográfica (`modifies_3a_or_3b_math = false`):** Este informe exploratorio post-sellado lee únicamente los JSON sellados de Cámara `3A` y `3B` (`s2_oos_files_opened_by_script = 0`). Ningún veredicto confirmatorio, `p`-valor ni `q`-valor `BH-FDR` de `Stage 2 Global` se altera.

## 0. Línea Base Sellada Inmutable y Trazabilidad

- **Veredictos confirmatorios sellados (`3A`, `47` países vírgenes, `0` `USA` en `BH-FDR`):** `Q1_GLOBAL=MATIZADA`, `Q2_GLOBAL=REFUTADA`, `Q3_GLOBAL=MATIZADA`, `Q4_GLOBAL=REFUTADA`, `Q5_GLOBAL=REFUTADA`, `Q6_GLOBAL=REFUTADA`
- **SHA-256 `PREREGISTRO_v2.0_GLOBAL.json`:** `6a2ed2fce314eefa62f66da1b7614afd988671007fbd7d8c8808b60b347f036c`
- **SHA-256 `3a_execution_receipt.json`:** `b385f5da11db9d46482dfcaddf3175cf7a0c95ef9e0ed8e0f4c3d1e7f3ba0f92`
- **SHA-256 `3b_emergence_scan.json`:** `a1c52c8a916481fe525cb530c0a86cf0a45e30b79cea5453297269fe429ebf9d`
- **Generador determinista:** `scripts/analyze_stage2_3b_plus.py` (`stage2_3b_plus_deep_dive_v1.0`, `0` dependencias externas, `RFC 8259`, `LF`).

---

## 1. Síntesis Física Hooke / WSINDy (`3A` + `3B.6` + Espejo `USA`) — `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`

### 1.1 Inventario Global de Regímenes Físicos Recuperados

| Estrato | Series | `HOOKE_DAMPED_OR_COUPLED_2D` | `NONLINEAR_DUFFING_OR_HOPF` | `OVERDAMPED_MARKOV_DRIFT_L0` | `SUBTHRESHOLD_N` |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `3A F1` (Relojes primarios vírgenes, 1D escalar) | `33` | `5` | `0` | `21` | `7` |
| `3B.6` (Pares conjugados trimestrales `EAD`, 2D) | `23` | `6` | `1` | `16` | `0` |
| `USA Stage 2` Benchmark (`3A` aislado, `0` FDR) | `24` | `1` | `0` | `22` | `1` |
| `USA Stage 2` Espejo `3B.6` (`EAD` + `EXEC`) | `2` | `0` | `0` | `2` | `0` |

### 1.2 Los `5` Relojes `F1` (`3A`) en Régimen `HOOKE_DAMPED_OR_COUPLED_2D` (`L1_DAMPED_2ND`)

| País | Familia | `N` | `p_GLS(BC)` | `q_BH` | Estado `F1` | Biblioteca | `BIC` | `T_ODE (yr)` | `bag_P(C)` | Términos E-SINDy | `L_z` | `Winding` | `|Im(λ_J)|` |
| :--- | :--- | ---: | ---: | :--- | :--- | :--- | ---: | ---: | ---: | :--- | ---: | ---: | ---: |
| `NOR` | `MARPOR_CABINET_SUPPLY` | 20 | 0.0030 | `0.0270` | `CONFIRMADO_ROBUSTO_DUAL` | `L1_DAMPED_2ND` | -2.2958 | 22.5453 | 1.0000 | `1, I, dI/dt` | -0.07330 | 3.4611 | 0.33044 |
| `NZL` | `MARPOR_CABINET_SUPPLY` | 26 | 0.2530 | `0.8409` | `NO_DETECTADO_SOBRE_FRONTERA` | `L1_DAMPED_2ND` | -2.1602 | 16.8826 | 1.0000 | `1, I, dI/dt` | +0.05714 | 0.5967 | 0.05096 |
| `DOM` | `VPARTY_CABINET_SUPPLY` | 12 | 0.1590 | `UNDERPOWERED` | `INCONCLUSO_BAJO_FRONTERA` | `L1_DAMPED_2ND` | -1.1626 | 20.6713 | 1.0000 | `1, I, dI/dt` | +0.10406 | 1.8573 | 0.23611 |
| `IRL` | `MARPOR_CABINET_SUPPLY` | 21 | 0.1170 | `UNDERPOWERED` | `INCONCLUSO_BAJO_FRONTERA` | `L1_DAMPED_2ND` | -0.6963 | 22.8979 | 1.0000 | `1, I, dI/dt` | -0.08104 | 4.3646 | 0.37213 |
| `GRC` | `MARPOR_CABINET_SUPPLY` | 16 | 0.8400 | `UNDERPOWERED` | `INCONCLUSO_BAJO_FRONTERA` | `L1_DAMPED_2ND` | -0.5486 | 17.7138 | 1.0000 | `1, I, dI/dt` | +0.08932 | 2.5492 | 0.43470 |

**Contraste cuantitativo `3A F1`: `HOOKE (5)` vs `L0 Markov (21)` vs `SUBTHRESHOLD_N (7)`:**

| Métrica (mediana `[min, max]`) | `HOOKE_DAMPED` (`n=5`) | `OVERDAMPED_L0` (`n=21`) | `SUBTHRESHOLD_N` (`n=7`) |
| :--- | :--- | :--- | :--- |
| `selected_bic` | `-1.1626` `[-2.2958, -0.5486]` | `0.0207` `[0.0000, 0.2503]` | `N/A` |
| `linear_period_yr` (`T_ODE`) | `20.6713` `[16.8826, 22.8979]` | `29.1470` `[15.2541, 47.5281]` | `N/A` |
| `bag_prob_complex` | `1.0000` `[1.0000, 1.0000]` | `1.0000` `[0.9333, 1.0000]` | `0.0000` |
| `|L_z|` | `0.08104` | `0.03404` | `0.01567` |
| `winding_turns` | `2.5492` | `1.2958` | `1.1615` |
| `jacobian_im_lambda_abs` | `0.33044` | `0.15483` | `0.17834` |
| `p_gls_bc` | `0.1590` (min `0.0030`) | `0.5900` (min `0.0870`) | `0.6590` (min `0.0392`) |

### 1.3 Los `6` Pares `HOOKE` (`L1_LINEAR`) y el `1` Par `NONLINEAR` (`L2_QUAD`) en `3B.6` (`23` Pares Trimestrales `EAD`)

| País | Régimen | Biblioteca | `BIC` | `N_eff` | `T_ODE (yr)` | `bag_P(C)` | `Im(λ_lin)` | `L_z` (sin suavizar) | `p_chir` | `L_z` (suavizado) | `p_suav` | Giro |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `CHE` | `NONLINEAR_DUFFING_OR_HOPF` | `L2_QUAD` | +8.1985 | 62.09 | 17.5396 | 1.0000 | 0.35823 | +0.61226 | 0.0200 | +0.60851 | 0.0200 | `CCW (+)` |
| `PRT` | `HOOKE_DAMPED_OR_COUPLED_2D` | `L1_LINEAR` | -1.3714 | 79.70 | 29.3511 | 0.9833 | 0.21407 | +0.42939 | 0.1000 | +0.39479 | 0.1600 | `CCW (+)` |
| `URY` | `HOOKE_DAMPED_OR_COUPLED_2D` | `L1_LINEAR` | -2.2732 | 50.97 | 24.2671 | 1.0000 | 0.25892 | +0.41378 | 0.1700 | +0.41522 | 0.1900 | `CCW (+)` |
| `SLV` | `HOOKE_DAMPED_OR_COUPLED_2D` | `L1_LINEAR` | -5.7948 | 102.44 | 29.5219 | 0.9167 | 0.21283 | +0.41029 | 0.2300 | +0.42485 | 0.1900 | `CCW (+)` |
| `DEU` | `HOOKE_DAMPED_OR_COUPLED_2D` | `L1_LINEAR` | +3.0236 | 58.34 | 27.8631 | 0.9333 | 0.22550 | +0.35886 | 0.1600 | +0.33606 | 0.2600 | `CCW (+)` |
| `ESP` | `HOOKE_DAMPED_OR_COUPLED_2D` | `L1_LINEAR` | -3.7163 | 94.25 | 22.5269 | 0.9500 | 0.27892 | -0.35167 | 0.1000 | -0.34485 | 0.1100 | `CW (-)` |
| `GBR` | `HOOKE_DAMPED_OR_COUPLED_2D` | `L1_LINEAR` | -12.9554 | 131.89 | 59.6944 | 0.8833 | 0.10526 | -0.18586 | 0.1200 | -0.18714 | 0.1500 | `CW (-)` |

**Contraste cuantitativo `3B.6`: `NONLINEAR (1)` vs `HOOKE (6)` vs `L0_OU_DIAG (16)`:**

| Métrica | `NONLINEAR` (`CHE`, `n=1`) | `HOOKE L1_LINEAR` (`n=6`) | `L0_OU_DIAG` (`n=16`) |
| :--- | :--- | :--- | :--- |
| `|L_z|` mediana `[min, max]` | `0.61226` | `0.38458` `[0.18586, 0.42939]` | `0.12667` `[0.01951, 0.45669]` |
| `bag_prob_complex` mediana `[min, max]` | `1.0000` | `0.9416` `[0.8833, 1.0000]` | `0.4416` `[0.1000, 0.9333]` |
| `T_ODE (yr)` mediana (finitos) | `17.5396` (`1/1`) | `28.6071` (`6/6`) | `72.9235` (`12/16`; `4` reales puros `Im=0`) |
| `p_chirality` mediana `[min, max]` | `0.0200` | `0.1400` `[0.1000, 0.2300]` | `0.6000` `[0.1300, 0.9600]` |

- **Términos activos E-SINDy en `3B.6` (todos los 7 pares Hooke/Nonlinear):** los `10` términos de la base conjugada 2D (`1_eq0..Y*r^2_eq1`) superan `inclusion_prob >= 0.60` en el ensamble de bagging (`p_inc = 0.667–1.000`), pero solo `L1_LINEAR` (`6` países) y `L2_QUAD` (`CHE`) superan la penalización `BIC` con `N_eff` compartido.

### 1.4 Espejo `USA` (`Stage 2 v2.0.4` vs `Stage 1 v1.2`) y Desbloqueo por Cadencia

- **Único Hooke en `USA` (`1/24`):** `USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1` (`USA_ANES_PARTY_AFFECT_LIKES`, `N=20`, `L1_DAMPED_2ND`, `BIC=-4.2773`, `T_ODE=12.7398 yr`, `bag_P(C)=1.0000`, `terms=['1', 'I', 'dI/dt']`, `L_z=-0.04604`, `winding=0.8242`, `|Im(λ_J)|=0.08317`) — **réplica bit a bit con `Stage 1 v1.2`** (`stage1_v12_exact_library_match = True`).
- **Espejo primario `F1` de `USA`:** `USA_MARPOR_CABINET_SUPPLY_RC_S1` (`N=23`, `p_GLS=0.6560`) permanece en `OVERDAMPED_MARKOV_DRIFT_L0` (`L0_OU1D`, `BIC=+0.0072`, `T_ODE=33.9277 yr`). Sus pares trimestrales (`USA_EAD_DYAD` y `USA_EXEC_APPROVAL`) y sus pares termostáticos (`USA_THERMOSTAT_BIENNIAL` `L_z=+0.24266`, `USA_MOOD_QUARTERLY` `L_z=-0.22129`, ambos con `bag_P(C) >= 0.90`) también permanecen en `L0_OU_DIAG` bajo BIC.
- **Desbloqueo por cadencia en países solapados (`16` países en ambos `3A` y `3B.6`):** los **5** países solapados que muestran Hooke/Nonlinear en `3B.6` (`CHE, DEU, ESP, GBR, PRT`) son TODOS `L0_OU1D` a cadencia electoral (`3A F1`), revelando que la física acoplada 2D se alisa en `L0` cuando el muestreo electoral (`3–4` años) submuestrea la retroalimentación trimestral.

### 1.5 Diagnóstico Físico: Dónde Emerge Hooke/2D y Por Qué Domina `L0`

- **Dónde emerge Hooke / termostato 2D:** Damped 2nd-order Hooke / coupled 2D thermostat dynamics emerge in two sharply delineated regimes: (1) Five F1 cabinet-supply clocks (NOR, NZL, IRL, GRC, DOM; 5/26 = 19.2% of N>=12 clocks) where causal one-step BIC strictly beats 1D Ornstein-Uhlenbeck (all 5 have selected_bic in [-2.2958, -0.5486] vs [0.0000, +0.2503] for all 21 L0 clocks), featuring shorter inertial periods (median T_ODE=20.67 yr vs 29.15 yr) and >2x stronger phase-space rotation (median jacobian_im_lambda_abs=0.3304 vs 0.1548; winding_turns=2.549 vs 1.296), anchored by NOR — the sole globally BH-FDR-confirmed cycle (p=0.003, q=0.027); (2) Seven quarterly 2D approval-stock conjugate pairs in 3B.6 (6 L1_LINEAR: DEU, ESP, GBR, PRT, SLV, URY; 1 L2_QUAD: CHE; 7/23 = 30.4%), which separate cleanly from the 16 L0_OU_DIAG pairs by >3x chirality (|L_z| median 0.3846 for Hooke and 0.6123 p=0.02 for CHE vs 0.1267 for L0) and >2x complex-eigenvalue stability (bag_prob_complex median 0.9416 and 1.0000 vs 0.4416); and (3) USA_ANES_PARTY_AFFECT_LIKES (L1_DAMPED_2ND, T_ODE=12.74 yr, selected_bic=-4.2773), reproduced bit-for-bit between Stage 1 v1.2 and Stage 2 v2.0.4.
- **Por qué domina `L0` en el resto:** Overdamped 1st-order Markov drift (L0) dominates 21/33 (63.6%) of F1 clocks, 16/23 (69.6%) of 3B.6 pairs, and 22/24 (91.7%) of USA benchmark tensors for three distinct dynamical and statistical reasons: (a) Cadence aliasing: all 5 countries appearing in both F1 and 3B.6 with Hooke/Nonlinear dynamics (CHE, DEU, ESP, GBR, PRT) collapse to L0_OU1D at 3-4 yr electoral cadence yet reveal coupled 2D linear/quadratic restoring dynamics at quarterly resolution (N_eff=58-132); (b) Weak off-diagonal restoring torque under exogenous shock dominance: in 2D conjugate space, 4/16 L0 pairs (ARG, AUS, COL, ECU) yield strictly real overdamped eigenvalues (im_lambda=0), while even high-bag_prob_complex L0 pairs (FRA, MEX, CHL; USA_THERMOSTAT_BIENNIAL, USA_MOOD_QUARTERLY) fail the shared-N_eff BIC parsimony hurdle because exogenous shocks swamp weak inertial curvature; and (c) Methodological distinction in 1D scalar mode: weak-form integration-by-parts naturally yields negative unpruned spring coefficients (making bag_prob_complex ~ 0.93-1.00 even on L0_OU1D clocks), so genuine 2nd-order Hooke recovery in 1D requires strictly negative causal predictive BIC gain over 1st-order OU.
- **Cautela sobre la única ley no lineal (`CHE L2_QUAD`):** CHE_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1 is the sole NONLINEAR_DUFFING_OR_HOPF (L2_QUAD) detection across all 48 countries (T_ODE=17.5396 yr, bag_prob_complex=1.0, L_z=+0.61226 p=0.02 unsmoothed, +0.60851 p=0.02 smoothed). However, it remains strictly exploratory (AutoDowngradeTo3B under N10_v2 FPR=0.052, Tipo B dyad-ratios) and faces an institutional rival explanation: Switzerland's permanent Magic Formula (Zauberformel) grand coalition compresses executive ideological stock variance, potentially inflating normalized quadratic cross-terms.

---

## 2. Asimetría de Rupturas `3B.4` (`Tipo A` vs `Tipo B` — Test Cuantitativo Little & Meng 2024) — `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`

- **Conteo crudo vs normalizado (`345` series `RC` vírgenes: `83` `Tipo A` vs `262` `Tipo B`):**
  - Series con ruptura: **`6/83` (`7.23%`) `Tipo A`** vs **`151/262` (`57.63%`) `Tipo B`** (razón de prevalencia **`7.97x`**).
  - Eventos `PELT-BIC`: **`20` `Tipo A` (`0.2410`/serie)** vs **`841` `Tipo B` (`3.2099`/serie)** — razón cruda **`42.05x`**, razón normalizada por serie **`13.32x`**.
  - Concentración extrema en `Tipo A`: `11/20` (`55.0%`) de todos los eventos `Tipo A` proceden de UNA sola serie trimestral (`ESP_CIS_SYMPATHY_QUARTERLY`); las otras **`82` series electorales `Tipo A`** suman solo **`9` eventos (`0.1098`/serie)**.

### 2.1 Comparación por Ventana Histórica (5 Ventanas — Test Little & Meng 2024)

| Ventana | Eventos `Tipo A` (Total) | `Tipo A` Electorales (`82` ser.) | `ESP_CIS` (`1` ser.) | Eventos `Tipo B` (`262` ser.) | Tasa `A` / 100 ser. | Tasa `B` / 100 ser. | Razón Norm. `B / A` | Cuota `Tipo B` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `pre_1989` | 8 | 8 | 0 | 329 | 9.64 | 125.57 | `13.03x` | 97.6% |
| `1989_1995` | 1 | 0 | 1 | 94 | 1.21 | 35.88 | `29.78x` | 99.0% |
| `1996_2007` | 5 | 1 | 4 | 185 | 6.02 | 70.61 | `11.72x` | 97.4% |
| `2008_2015` | 3 | 0 | 3 | 117 | 3.61 | 44.66 | `12.36x` | 97.5% |
| `2016_2026` | 3 | 0 | 3 | 116 | 3.61 | 44.27 | `12.25x` | 97.5% |

### 2.2 Descomposición Controlada por Cadencia (`Electoral` vs `Trimestral` vs `Anual`)

| Cadencia | Clase | Familias | Series | Con Ruptura (%) | Eventos | Eventos / Serie | Eventos / Serie c/Ruptura |
| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: |
| `annual` | `Tipo B` | `GBR_POLICY_MOOD_ANNUAL, INST_EROSION_ANNUAL, VDEM_IDEOL, VDEM_INST` | 152 | 128 (84.2%) | 669 | 4.4013 | 5.23 |
| `electoral` | `Tipo A` | `COL_ELECTORAL_COMPETITION, GARZIA_AFFECT_ELECTION, MARPOR_CABINET_SUPPLY, PARLGOV_COMPETITION, PARTY_POLES_MARPOR` | 82 | 5 (6.1%) | 9 | 0.1098 | 1.80 |
| `electoral` | `Tipo B` | `VPARTY_CABINET_SUPPLY, VPARTY_ELECTION, VPARTY_POLES` | 87 | 5 (5.8%) | 5 | 0.0575 | 1.00 |
| `quarterly` | `Tipo A` | `ESP_CIS_SYMPATHY_QUARTERLY` | 1 | 1 (100.0%) | 11 | 11.0000 | 11.00 |
| `quarterly` | `Tipo B` | `EAD_DYAD_APPROVAL_QUARTERLY` | 23 | 18 (78.3%) | 167 | 7.2609 | 9.28 |

- **Síntesis Little & Meng (2024):** Two-part decomposition: (1) The raw 841 vs 20 (42.05x) and series-normalized 3.210 vs 0.241 (13.32x) asymmetry is strongly confounded by sampling cadence and series length N: in matched electoral cadence, Tipo B V-Party (5/87 = 5.75% breaking, 0.057 events/series) actually breaks NO MORE OFTEN than Tipo A electoral series (5/82 = 6.10%, 0.110 events/series), while 666/861 (77.35%) of all breaks originate from 151 long-horizon annual V-Dem series (N~100-126) where PELT-BIC has vastly greater structural-break power than on N=10-30 election clocks. (2) However, even accounting for cadence, the 2016-2026 window displays a stark empirical divergence consistent with Little & Meng (2024): 116 Tipo B breaks (2020 is the #1 single break year globally with 38 breaks, 32 in V-Dem) and 33/33 (100%) Tipo B level anomalies in 2024-2025, versus 0 structural breaks across all 82 electoral Tipo A series in 2016-2026 (all 3 Tipo A breaks in 2016-2026 come solely from quarterly ESP_CIS_SYMPATHY_QUARTERLY).

**Las 6 series `Tipo A` con ruptura estructural detectada en `3B.4`:**

| País | Familia | `break_year` | `Delta BIC` | Años `PELT` multi-ruptura |
| :--- | :--- | ---: | ---: | :--- |
| `ESP` | `ESP_CIS_SYMPATHY_QUARTERLY` | 1996.625 | -134.4094 | `[1993, 1996, 1998, 2000, 2004, 2008, 2009, 2012, 2017, 2019, 2021]` |
| `CHE` | `PARLGOV_COMPETITION` | 1919.818 | -7.0533 | `[1919, 1939, 1971]` |
| `COL` | `COL_ELECTORAL_COMPETITION` | 1978.155 | -9.0189 | `[1974, 1998]` |
| `ISL` | `PARLGOV_COMPETITION` | 1987.314 | -9.2313 | `[1937, 1987]` |
| `DNK` | `PARLGOV_COMPETITION` | 1920.318 | -6.8871 | `[1920]` |
| `NOR` | `MARPOR_CABINET_SUPPLY` | 1973.689 | -8.3652 | `[1981]` |

---

## 3. Rotación de Subespacio `3B.3` (`rile` Económico vs `galtan` Cultural) — `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`

- **Tendencia secular universal:** **`21/23` (`91.3%`)** de los países vírgenes + `USA` (**`22/24` = `91.7%`**) presentan pendiente cultural `galtan` positiva (`mediana = +0.002944/año`; cuota mediana `galtan` pasando de `0.3091` histórica a `0.4027` post-2008).
- **Los `2` países con `cultural_exceeds_economic_post_2008 = True` (`NLD`, `MEX`):** NLD is the sole unambiguous cultural-majority rotation (post_2008_mean_galtan_share=0.54517, jump +0.23610 over full-history mean 0.30907, steep secular slope +0.005157/yr). MEX also triggers cultural_exceeds_economic_post_2008=True because mean(galtan_spread_post2008) > mean(rile_spread_post2008) across its 4 post-2008 elections, even though its election-by-election mean share is 0.48128 < 0.50 (a Jensen's-inequality ratio-of-means vs mean-of-ratios divergence) and its full-period slope is slightly negative (-0.000582/yr). AUT sits immediately below threshold (0.49113, slope +0.006181/yr), while NZL exhibits the steepest global cultural slope (+0.006645/yr, +0.06645/decade, jumping +0.18799 to 0.46665).

| Rango | País | `N` | `N>=2008` | `rile` medio | `galtan` medio | Cuota `galtan` | Cuota `post-2008` | `Delta` | Pendiente (`/año`) | Pendiente (`/déc.`) | `Cult > Econ (>=2008)` |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| 1 | `NZL` | 26 | 5 | 31.33 | 15.25 | 0.2787 | 0.4667 | +0.1880 | +0.006645 | +0.0664 | No |
| 2 | `AUT` | 22 | 4 | 31.11 | 18.22 | 0.3608 | 0.4911 | +0.1304 | +0.006181 | +0.0618 | No |
| 3 | `NLD` | 23 | 4 | 36.48 | 19.00 | 0.3091 | 0.5452 | +0.2361 | +0.005157 | +0.0516 | **Sí** |
| 4 | `SWE` | 24 | 4 | 54.15 | 22.16 | 0.2904 | 0.4337 | +0.1433 | +0.004856 | +0.0486 | No |
| 5 | `NOR` | 19 | 3 | 40.27 | 13.62 | 0.2529 | 0.3859 | +0.1330 | +0.004468 | +0.0447 | No |
| 6 | `ISL` | 24 | 5 | 48.80 | 15.99 | 0.2522 | 0.3438 | +0.0916 | +0.004416 | +0.0442 | No |
| 7 | `AUS` | 30 | 5 | 40.11 | 14.20 | 0.2336 | 0.3789 | +0.1454 | +0.004338 | +0.0434 | No |
| 8 | `IRL` | 21 | 3 | 33.97 | 16.02 | 0.3522 | 0.4539 | +0.1017 | +0.004213 | +0.0421 | No |
| 9 | `DEU` | 21 | 5 | 34.66 | 17.90 | 0.3055 | 0.4128 | +0.1073 | +0.004118 | +0.0412 | No |
| 10 | `FIN` | 21 | 3 | 55.86 | 25.68 | 0.3333 | 0.4537 | +0.1204 | +0.004111 | +0.0411 | No |
| 11 | `CAN` | 25 | 5 | 37.73 | 16.76 | 0.2943 | 0.3851 | +0.0907 | +0.003582 | +0.0358 | No |
| 12 | `LUX` | 16 | 2 | 33.08 | 17.52 | 0.3399 | 0.3596 | +0.0197 | +0.002944 | +0.0294 | No |
| 13 | `DNK` | 28 | 3 | 56.58 | 25.10 | 0.3006 | 0.4470 | +0.1464 | +0.002840 | +0.0284 | No |
| 14 | `CHE` | 19 | 3 | 54.14 | 29.39 | 0.3373 | 0.4027 | +0.0654 | +0.002817 | +0.0282 | No |
| 15 | `GBR` | 22 | 5 | 29.53 | 13.42 | 0.3288 | 0.4153 | +0.0864 | +0.002506 | +0.0251 | No |
| 16 | `ITA` | 19 | 3 | 32.96 | 13.24 | 0.2971 | 0.4017 | +0.1046 | +0.002285 | +0.0228 | No |
| 17 | `USA`* | 27 | 5 | 21.76 | 7.79 | 0.2335 | 0.3508 | +0.1173 | +0.002106 | +0.0211 | No |
| 18 | `FRA` | 18 | 3 | 51.64 | 23.90 | 0.3154 | 0.3718 | +0.0564 | +0.001743 | +0.0174 | No |
| 19 | `PRT` | 16 | 5 | 30.66 | 12.92 | 0.2984 | 0.3014 | +0.0030 | +0.000725 | +0.0073 | No |
| 20 | `BEL` | 23 | 3 | 35.65 | 23.08 | 0.4025 | 0.3915 | -0.0110 | +0.000644 | +0.0064 | No |
| 21 | `LVA` | 10 | 5 | 32.89 | 27.06 | 0.4750 | 0.4735 | -0.0015 | +0.000595 | +0.0060 | No |
| 22 | `ESP` | 16 | 7 | 30.45 | 16.13 | 0.3467 | 0.3625 | +0.0159 | +0.000491 | +0.0049 | No |
| 23 | `MEX` | 15 | 4 | 22.76 | 11.82 | 0.3655 | 0.4813 | +0.1158 | -0.000582 | -0.0058 | **Sí** |
| 24 | `GRC` | 18 | 7 | 39.90 | 14.01 | 0.2797 | 0.2268 | -0.0530 | -0.001364 | -0.0136 | No |

*Nota: `USA*` corresponde al espejo benchmark aislado (`BENCHMARK_CALIBRADO_POST_STAGE1`, fuera de los `23` vírgenes).*

---

## 4. Choques Extremos (`3B.5`), Acoplamientos Cruzados (`3B.1`) y Fricción Institucional (`3B.2`) — `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`

### 4.1 Top 15 Anomalías Globales de Nivel (`3B.5`, `|z| >= 2.5`; Total `216` vírgenes: `15` `Tipo A` vs `201` `Tipo B`)

- **Años pico de anomalías de nivel:** `2025` (`20`), `1990` (`15`), `2024` (`13`), `1945` (`9`), `2019` (`9`), `1991` (`8`). En **2024–2025**, **`33/33` (`100%`)** son `Tipo B` V-Dem (`0` `Tipo A`), replicado en `USA` (`2025` `USA_INST_EROSION_ANNUAL` `z=-7.6718`, `VDEM_INST` `z=-4.3373`).

| Rango | País | Año | `z_score` | Familia | Tensor |
| ---: | :--- | ---: | ---: | :--- | :--- |
| 1 | `DNK` | 1945 | -8.6510 | `VDEM_INST` | `DNK_VDEM_INST_RC_S2` |
| 2 | `LUX` | 1945 | -8.5377 | `VDEM_INST` | `LUX_VDEM_INST_RC_S2` |
| 3 | `NOR` | 1945 | -8.5207 | `VDEM_INST` | `NOR_VDEM_INST_RC_S2` |
| 4 | `IRL` | 1921 | -8.4256 | `VDEM_INST` | `IRL_VDEM_INST_RC_S1` |
| 5 | `NLD` | 1946 | -7.0741 | `VDEM_INST` | `NLD_VDEM_INST_RC_S2` |
| 6 | `DNK` | 1945 | -6.4402 | `INST_EROSION_ANNUAL` | `DNK_INST_EROSION_ANNUAL_RC_S2` |
| 7 | `ESP` | 1977 | -6.2670 | `VDEM_INST` | `ESP_VDEM_INST_RC_S2` |
| 8 | `LUX` | 2025 | -6.0231 | `INST_EROSION_ANNUAL` | `LUX_INST_EROSION_ANNUAL_RC_S2` |
| 9 | `NOR` | 1940 | -6.0138 | `INST_EROSION_ANNUAL` | `NOR_INST_EROSION_ANNUAL_RC_S1` |
| 10 | `ITA` | 1946 | -6.0028 | `VDEM_INST` | `ITA_VDEM_INST_RC_S2` |
| 11 | `NOR` | 1945 | -5.9638 | `INST_EROSION_ANNUAL` | `NOR_INST_EROSION_ANNUAL_RC_S2` |
| 12 | `ARG` | 1983 | -5.9036 | `VDEM_INST` | `ARG_VDEM_INST_RC_S6` |
| 13 | `PRT` | 1976 | -5.6029 | `VDEM_INST` | `PRT_VDEM_INST_RC_S3` |
| 14 | `PAN` | 1990 | -5.2383 | `VDEM_INST` | `PAN_VDEM_INST_RC_S3` |
| 15 | `IRL` | 1921 | -5.0351 | `INST_EROSION_ANNUAL` | `IRL_INST_EROSION_ANNUAL_RC_S1` |

### 4.2 Top 15 Choques Globales de Velocidad (`3B.5`, `|z_vel_mad| >= 3.0`; Total `351` vírgenes: `14` `Tipo A` vs `337` `Tipo B`)

- **Años pico de choques de velocidad:** `1990` (`14`), `1946` (`12`), `1991` (`12`), `2022` (`12`), `2020` (`10`), `2024` (`10`). El mayor choque `Tipo A` global es **`ESP 1996` (`ESP_CIS_SYMPATHY_QUARTERLY`, `z_vel=+7.2752`)**, seguido de `IRL 1927` (`-5.0038`), `ESP 2008` (`-4.7014`), `ESP 2000` (`-4.6364`) y `GRC 2012` (`-4.0069`).

| Rango | País | Año | `z_vel_mad` | Clase | Familia | Tensor |
| ---: | :--- | ---: | ---: | :---: | :--- | :--- |
| 1 | `CHE` | 1972 | +11.1400 | `Tipo B` | `VDEM_INST` | `CHE_VDEM_INST_RC_S1` |
| 2 | `NOR` | 1946 | +8.9962 | `Tipo B` | `VDEM_INST` | `NOR_VDEM_INST_RC_S2` |
| 3 | `LUX` | 1946 | +8.9868 | `Tipo B` | `VDEM_INST` | `LUX_VDEM_INST_RC_S2` |
| 4 | `DNK` | 1946 | +8.9858 | `Tipo B` | `VDEM_INST` | `DNK_VDEM_INST_RC_S2` |
| 5 | `IRL` | 1922 | +8.8215 | `Tipo B` | `VDEM_INST` | `IRL_VDEM_INST_RC_S1` |
| 6 | `NLD` | 1947 | +8.6948 | `Tipo B` | `VDEM_INST` | `NLD_VDEM_INST_RC_S2` |
| 7 | `IRL` | 1922 | +8.5897 | `Tipo B` | `INST_EROSION_ANNUAL` | `IRL_INST_EROSION_ANNUAL_RC_S1` |
| 8 | `CHE` | 1960 | -8.2949 | `Tipo B` | `VDEM_IDEOL` | `CHE_VDEM_IDEOL_RC_S1` |
| 9 | `ITA` | 1947 | +8.0994 | `Tipo B` | `VDEM_INST` | `ITA_VDEM_INST_RC_S2` |
| 10 | `CAN` | 1946 | -8.0862 | `Tipo B` | `VDEM_IDEOL` | `CAN_VDEM_IDEOL_RC_S1` |
| 11 | `PRT` | 1991 | -8.0627 | `Tipo B` | `EAD_DYAD_APPROVAL_QUARTERLY` | `PRT_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1` |
| 12 | `NZL` | 1935 | -8.0393 | `Tipo B` | `VDEM_IDEOL` | `NZL_VDEM_IDEOL_RC_S1` |
| 13 | `CAN` | 1921 | +8.0356 | `Tipo B` | `VDEM_INST` | `CAN_VDEM_INST_RC_S1` |
| 14 | `AUS` | 1902 | +8.0257 | `Tipo B` | `VDEM_INST` | `AUS_VDEM_INST_RC_S1` |
| 15 | `NLD` | 1968 | -7.8985 | `Tipo B` | `VDEM_IDEOL` | `NLD_VDEM_IDEOL_RC_S2` |

### 4.3 Acoplamientos Cruzados `3B.1`: Filtro Anti-Tautología (`22/140` Independientes)

- De `1008` pares evaluados (`140` con `q_exploratory <= 0.10`), **`84.3%` (`118` pares)** comparten ecosistema de datos (`EXACT_SHARED_CHANNEL_OR_VDEM_INST_EROSION = 55`, `SAME_DATASET = 22`, `MARPOR_ECOSYSTEM = 21`, `VDEM_ECOSYSTEM = 20`).
- Los **`22` acoplamientos genuinamente entre bases independientes** se concentran en `12` democracias `WEST` (top 12 abajo):

| País | Familia A | Familia B | `N_común` | `max_|CCF|` | `MI (nats)` | `q_exp` |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| `ESP` | `PARLGOV_COMPETITION` | `VPARTY_ELECTION` | 13 | 0.86333 | 0.68852 | 0.0720 |
| `ESP` | `PARLGOV_COMPETITION` | `VPARTY_POLES` | 13 | 0.86333 | 0.68852 | 0.0720 |
| `GRC` | `MARPOR_CABINET_SUPPLY` | `VPARTY_CABINET_SUPPLY` | 13 | 0.83399 | 0.41272 | 0.0720 |
| `GBR` | `INST_EROSION_ANNUAL` | `MARPOR_CABINET_SUPPLY` | 19 | 0.78408 | 0.54277 | 0.0720 |
| `NOR` | `MARPOR_CABINET_SUPPLY` | `VPARTY_CABINET_SUPPLY` | 12 | 0.76477 | 0.33782 | 0.0720 |
| `GBR` | `PARLGOV_COMPETITION` | `VPARTY_ELECTION` | 12 | 0.75282 | 0.24136 | 0.0720 |
| `GBR` | `PARLGOV_COMPETITION` | `VPARTY_POLES` | 12 | 0.75282 | 0.24136 | 0.0720 |
| `DNK` | `MARPOR_CABINET_SUPPLY` | `VPARTY_CABINET_SUPPLY` | 18 | 0.74759 | 0.40956 | 0.0720 |
| `ITA` | `MARPOR_CABINET_SUPPLY` | `VPARTY_POLES` | 13 | 0.74459 | 0.44472 | 0.0720 |
| `AUS` | `MARPOR_CABINET_SUPPLY` | `VPARTY_CABINET_SUPPLY` | 19 | 0.74177 | 0.43223 | 0.0720 |
| `ESP` | `MARPOR_CABINET_SUPPLY` | `VPARTY_CABINET_SUPPLY` | 13 | 0.73487 | 0.24549 | 0.0720 |
| `DNK` | `PARTY_POLES_MARPOR` | `VPARTY_ELECTION` | 18 | 0.73091 | 0.35213 | 0.0720 |

### 4.4 Fricción Institucional de Coalición/Minoría (`3B.2`, `speed_ratio_friction_over_unified`)

- **Resumen global (`158` series `OK` de `345`; `187` `null` bajo `G3-V2-RT17`):** mediana **`0.88488`**, media **`1.54320`** (fuerte asimetría derecha), con **`70/158` (`44.3%`) > 1.0** — la fricción de coalición/minoría **frena** la velocidad en la mayoría de series partidistas (`VPARTY` medianas `0.419–0.749`, `PARLGOV 0.879`) pero **amplifica** choques de erosión (`INST_EROSION_ANNUAL` mediana `1.2395`) y aprobación en transiciones (`MEX EAD 30.27303`).
- **Contraste espejo `USA` (`23/24` `OK`):** el gobierno dividido en `USA` acelera **`16/23` (`69.6%`)** series (mediana **`1.17441`**), pero se invierte en V-Dem (`VDEM_IDEOL 0.3336`, `USA_INST_EROSION 0.4836`, `VDEM_INST 0.5789`).

| Extremo | País | Familia | `n_fric` | `n_unif` | `v_fric` | `v_unif` | `ratio (fric/unif)` |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| Amplificador | `MEX` | `EAD_DYAD_APPROVAL_QUARTERLY` | 84 | 48 | 7.33818 | 0.24240 | **30.27303** |
| Amplificador | `CHL` | `VDEM_IDEOL` | 31 | 3 | 0.04170 | 0.00302 | **13.81528** |
| Amplificador | `PRT` | `VDEM_INST` | 34 | 13 | 0.02251 | 0.00273 | **8.24144** |
| Amplificador | `ESP` | `VDEM_INST` | 30 | 17 | 0.03928 | 0.00489 | **8.02632** |
| Amplificador | `ISL` | `INST_EROSION_ANNUAL` | 101 | 3 | 0.00501 | 0.00069 | **7.29421** |
| Amplificador | `CHL` | `VDEM_INST` | 31 | 3 | 0.01232 | 0.00190 | **6.49121** |
| Amplificador | `IRL` | `VDEM_INST` | 77 | 25 | 0.00721 | 0.00161 | **4.47652** |
| Amplificador | `ESP` | `INST_EROSION_ANNUAL` | 30 | 17 | 0.08398 | 0.01986 | **4.22918** |
| Amortiguador | `LVA` | `VDEM_IDEOL` | 31 | 3 | 0.05356 | 0.50211 | `0.10666` |
| Amortiguador | `CAN` | `GARZIA_AFFECT_ELECTION` | 5 | 5 | 0.31787 | 2.30669 | `0.13781` |
| Amortiguador | `LTU` | `INST_EROSION_ANNUAL` | 31 | 3 | 0.01767 | 0.11770 | `0.15009` |
| Amortiguador | `NOR` | `VDEM_INST` | 64 | 15 | 0.00940 | 0.06134 | `0.15322` |
| Amortiguador | `DOM` | `VPARTY_CABINET_SUPPLY` | 6 | 4 | 0.02035 | 0.11284 | `0.18033` |

---

## 5. Clústeres Transnacionales y Patrones Ocultos (`Unknown Unknowns`) — `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`

### `CLUSTER_1_CADENCE_UNLOCKING_OF_HOOKE_PHYSICS` — Quarterly Cadence Unlocks Coupled 2D Hooke/Nonlinear Physics Hidden at Electoral Cadence
- **Países clave:** `CHE, DEU, ESP, GBR, PRT`
- **Hallazgo (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`):** All 5 countries present in both 3A F1 and 3B.6 that recover coupled 2D dynamics in 3B.6 (CHE, DEU, ESP, GBR, PRT) appear as OVERDAMPED_MARKOV_DRIFT_L0 (L0_OU1D) at 3-4 yr electoral cadence (N=13-21) yet resolve into L1_LINEAR Hooke (DEU, ESP, GBR, PRT) or L2_QUAD nonlinear (CHE, L_z=+0.61226, p=0.02) at quarterly approval-stock resolution (N_eff=58-132). Conversely, the 5 F1 Hooke supply clocks (NOR, NZL, IRL, GRC, DOM) have no EAD quarterly counterpart in 3B.6.

### `CLUSTER_2_CHIRAL_POLARITY_BIFURCATION_3B6` — Opposite-Sign Chirality Bifurcation Among 3B.6 Coupled 2D Thermostats
- **Países clave:** `CHE, PRT, URY, SLV, DEU, ESP, GBR`
- **Hallazgo (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`):** Among the 7 Hooke/Nonlinear quarterly approval-stock pairs in 3B.6, five (CHE +0.61226, PRT +0.42939, URY +0.41378, SLV +0.41029, DEU +0.35886) rotate counterclockwise (L_z > 0, canonical Mueller-Wlezien honeymoon-erosion -> alternation -> stock-shift loop), whereas two (ESP -0.35167, GBR -0.18586; plus L0 near-miss FRA -0.45669, p_smoothed=0.05) rotate clockwise (L_z < 0), signaling inverted lead-lag under prolonged multi-term incumbencies and re-election rallies.

### `CLUSTER_3_FIVE_SYNCHRONIZED_GLOBAL_SHOCK_WAVES` — Five Synchronized Historical Shock Waves — Ending in a 100%-Tipo-B 2024-2025 V-Dem Tail
- **Países clave:** `DNK, LUX, NOR, NLD, ITA, HUN, PAN, BEL, DEU, USA`
- **Hallazgo (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`):** 3B.4 and 3B.5 recover five global shock waves: (i) 1945-1947 Post-WWII European democratic restoration (6 of Top 11 level anomalies and 5 of Top 9 velocity shocks: DNK/LUX/NOR 1945-1946, NLD/ITA 1946-1947); (ii) 1973-1983 Southern Europe/LATAM transitions (CHL 1973, PRT 1976, ESP 1977-1978, ECU 1979, ARG 1983); (iii) 1989-1991 Post-Cold War democratization (#2 break year 1990=27, #1 velocity year 1990=14); (iv) 2020 COVID-19 emergency executive shift (#1 structural break year globally with 38 breaks, 32 V-Dem); and (v) 2024-2025 V-Dem tail (#1 level-anomaly year 2025=20 virgin + 2 USA; 33/33 virgin 2024-2025 anomalies are 100% Tipo B V-Dem with 0 Tipo A hard-data level anomalies).

### `CLUSTER_4_NORTHWEST_VS_SOUTH_CULTURAL_CLEAVAGE_SPLIT` — Northwestern/Nordic/Anglosphere Cultural Rotation vs Southern Eurozone Economic Re-Anchoring
- **Países clave:** `NZL, AUT, NLD, SWE, NOR, ISL, AUS, IRL, DEU, FIN, GRC, ESP, PRT`
- **Hallazgo (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`):** 21/23 (91.3%) virgin PARTY_POLES_MARPOR countries plus USA exhibit positive secular galtan slopes, led by NZL (+0.006645/yr), AUT (+0.006181/yr), NLD (+0.005157/yr, post-2008 share 0.54517), and the Nordic/Anglosphere block (+0.0041 to +0.0049/yr). In stark contrast, Eurozone-crisis Southern Europe stayed economically anchored (GRC -0.001364/yr, post-2008 share falling to 0.22678; ESP +0.000491/yr; PRT +0.000725/yr), directly mirroring Hutter, Kriesi & Vidal (2018).

### `CLUSTER_5_VETO_PLAYER_DAMPING_VS_USA_DIVIDED_ACCELERATION` — Global Veto-Player Velocity Damping (Median 0.885) vs USA Divided-Government Acceleration (Median 1.174)
- **Países clave:** `MEX, CHL, PRT, ESP, ISL, GBR, CAN, NOR, NZL, USA`
- **Hallazgo (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`):** Across 158 virgin OK series in 3B.2, coalition/minority friction slows mean velocity more often than not (median ratio=0.88488, only 44.3% > 1.0), especially in party-ideology series (VPARTY medians 0.419-0.749, PARLGOV 0.879) consistent with veto-player policy inertia — while extreme right-tail amplifiers cluster in institutional erosion (median 1.240) and regime-transition approval volatility (MEX EAD 30.273, pre- vs post-1997 PRI hegemony). USA inverts this pattern: divided government accelerates 16/23 (69.6%) series (median 1.17441) EXCEPT V-Dem institutional/ideological scores (0.334-0.579).

### `CLUSTER_6_3B1_SHARED_BACKBONE_VS_CONVERGENT_VALIDITY` — 84.3% Shared-Backbone Dominance in 3B.1 vs 22 Genuine Cross-Dataset Validations (100% WEST)
- **Países clave:** `AUS, BEL, CAN, DNK, ESP, GBR, GRC, IRL, ITA, LUX, NOR, NZL`
- **Hallazgo (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`):** Of 140 pairs passing q_exploratory <= 0.10 in 3B.1, 118 (84.3%) share an underlying data ecosystem (55 exact shared-channel / VDEM_INST x INST_EROSION pairs). Filtering to the 22 genuinely independent cross-dataset couplings isolates 12 WEST democracies, confirming convergent validity between Tipo A MARPOR manifestos and Tipo B V-Party expert cabinet supply in GRC (0.834), NOR (0.765), DNK (0.748), AUS (0.742), ESP (0.735), and CAN (0.708), plus a rare Tipo A x Tipo B institutional link in GBR (INST_EROSION_ANNUAL x MARPOR_CABINET_SUPPLY, CCF=0.784, MI=0.543).

---

## 6. Entradas Listas para Cámara `3C` (Verificadas con DOIs Reales, `G3-V2-RT13`) — `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`

### `3B_PLUS_WSINDY_HOOKE_PHYSICAL_LAWS (5 F1 + 6 3B.6 + 1 USA Hooke; 1 CHE Nonlinear L2_QUAD)`
- **`question_ref`:** `CHAMBER_3B6_WSINDY_HOOKE` | **`claimed_3a_verdict`:** `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`
- **Resumen empírico inmutable:** Weak-SINDy/E-SINDy recovers HOOKE_DAMPED_OR_COUPLED_2D in 5/33 F1 virgin supply clocks (NOR BIC=-2.2958 T_ODE=22.5453 yr [sole Q1 BH-FDR confirmed cycle p=0.003 q=0.027], NZL BIC=-2.1602 T_ODE=16.8826 yr, DOM BIC=-1.1626 T_ODE=20.6713 yr, IRL BIC=-0.6963 T_ODE=22.8979 yr, GRC BIC=-0.5486 T_ODE=17.7138 yr), 6/23 quarterly 3B.6 EAD approval-stock pairs (DEU, ESP, GBR, PRT, SLV, URY; median |L_z|=0.38458, bag_prob_complex=0.8833-1.0000), and 1/24 USA mirror tensors (USA_ANES_PARTY_AFFECT_LIKES L1_DAMPED_2ND T_ODE=12.7398 yr, bit-for-bit match with Stage 1 v1.2), plus 1/23 NONLINEAR_DUFFING_OR_HOPF (CHE L2_QUAD, T_ODE=17.5396 yr, L_z=+0.61226 p=0.02 unsmoothed / +0.60851 p=0.02 smoothed). All 5 overlapping countries (CHE, DEU, ESP, GBR, PRT) are L0_OU1D at electoral cadence yet recover coupled 2D physics at quarterly cadence; L0 Markov drift dominates 21/33 F1, 16/23 3B.6, and 22/24 USA series.
- **Fuentes verificadas:**
  - `academic_doi`: `10.1137/20M1343166` — Messenger, D. A., & Bortz, D. M. (2021). Weak SINDy: Galerkin-Based Data-Driven Model Selection. Multiscale Modeling & Simulation, 19(3), 1474-1497.
  - `academic_doi`: `10.1098/rspa.2021.0904` — Fasel, U., Kutz, J. N., Brunton, B. W., & Brunton, S. L. (2022). Ensemble-SINDy: Robust sparse model discovery in the low-data, high-noise limit, with active learning and control. Proceedings of the Royal Society A, 478(2260), 20210904.
  - `academic_doi`: `10.1177/00104140241237481` — Martinez-Gallardo, C., Love, G. J., Hartlyn, J., Carlin, R. E., Hellwig, T., & Singer, M. M. (2025). Executive Approval Dynamics in Presidential and Parliamentary Democratic Regimes. Comparative Political Studies, 58(3), 526-561.
  - `academic_doi`: `10.1093/oso/9780192871664.003.0002` — Carlin, R. E., Hartlyn, J., Hellwig, T., Love, G. J., Martinez-Gallardo, C., & Singer, M. M. (2023). The Executive Approval Database: Conceptual and Empirical Bases. In Economics and Politics Revisited (pp. 32-53). Oxford University Press.
- **Explicaciones rivales y contradicciones (anti-cherry-picking):**
  - All 7 quarterly Hooke/Nonlinear recoveries in 3B.6 rely on Tipo B dyad-ratio Executive Approval Database series (EAD 3.0) auto-downgraded from confirmatory 3A under R-G2-V2-1 (N10_v2 FPR=0.052 > 0.050); bilateral forward-backward dyad-ratio estimation and zero-order-hold sign switching of executive stock D_8yr can artificially sharpen apparent 2D restoring loops and chirality.
  - The sole nonlinear L2_QUAD detection (CHE) occurs in Switzerland's permanent Magic Formula (Zauberformel) four-party grand coalition, where minimal variance in executive ideological stock can inflate standardized quadratic cross-terms without an authentic limit cycle or Hopf bifurcation; meanwhile, in 1D scalar F1 clocks, 4 of 5 Hooke detections (NZL, IRL, GRC, DOM) fail global BH-FDR spectral confirmation under overdamped CAR(2) nulls.

### `3B_PLUS_BREAK_ASYMMETRY_TIPO_A_VS_TIPO_B (20 Tipo A vs 841 Tipo B Breaks; 2024-2025 100% Tipo B Tail)`
- **`question_ref`:** `CHAMBER_3B4_3B5_BREAK_ASYMMETRY` | **`claimed_3a_verdict`:** `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`
- **Resumen empírico inmutable:** Across 345 virgin 47-country RC series (83 Tipo A, 262 Tipo B), PELT-BIC detects 157 breaking series (6/83 = 7.23% Tipo A vs 151/262 = 57.63% Tipo B, 7.97x prevalence ratio) and 861 break events (20 Tipo A = 0.2410/series vs 841 Tipo B = 3.2099/series, 13.32x normalized rate ratio; 11 of 20 Tipo A events come from single quarterly series ESP_CIS_SYMPATHY_QUARTERLY). Controlling for cadence, electoral Tipo B V-Party (5/87 = 5.75%, 0.057/series) matches electoral Tipo A (5/82 = 6.10%, 0.110/series), while 666/861 (77.35%) of events arise in 151 annual V-Dem series (N~100-126). Yet in 2016-2026, Tipo B records 116 breaks (2020 is peak year globally with 38 breaks, 32 V-Dem) and 33/33 (100%) of virgin 2024-2025 level anomalies (|z|>=2.5), versus 0 breaks across all 82 electoral Tipo A series.
- **Fuentes verificadas:**
  - `academic_doi`: `10.1017/S104909652300063X` — Little, A. T., & Meng, A. (2024). Measuring Democratic Backsliding. PS: Political Science & Politics, 57(2), 149-161.
  - `academic_doi`: `10.1017/S104909652300077X` — Knutsen, C. H., Marquardt, K. L., Seim, B., Coppedge, M., Edgell, A. B., Medzihorsky, J., Pemstein, D., Teorell, J., Gerring, J., & Lindberg, S. I. (2024). Conceptual and Measurement Issues in Assessing Democratic Backsliding. PS: Political Science & Politics, 57(2), 162-177.
  - `academic_doi`: `10.1080/01621459.2012.737745` — Killick, R., Fearnhead, P., & Eckley, I. A. (2012). Optimal Detection of Changepoints With a Linear Computational Cost. Journal of the American Statistical Association, 107(500), 1590-1598.
- **Explicaciones rivales y contradicciones (anti-cherry-picking):**
  - Cadence and sample-size mechanical confounder (Killick et al. 2012): PELT-BIC with min_seg=6 and penalty 3*ln(N) has vastly higher changepoint detection capacity on annual 126-year V-Dem panels than on 10-30 observation electoral manifesto series; when cadence is held constant at electoral frequency, Tipo B V-Party breaks at the same ~6% rate as Tipo A MARPOR/ParlGov.
  - Substantive defense of expert-coded indicators (Knutsen et al. 2024): institutional backsliding via judicial capture, media pressure, or executive aggrandizement (v2x_horacc, v2x_libdem) occurs continuously between elections and can erode checks and balances years before electoral vote shares or party manifestos register an abrupt discontinuous jump.

### `3B_PLUS_SUBSPACE_ROTATION_RILE_VS_GALTAN (21/23 Positive Cultural Slope; NLD/MEX Post-2008; South Europe Anchor)`
- **`question_ref`:** `CHAMBER_3B3_SUBSPACE_ROTATION` | **`claimed_3a_verdict`:** `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`
- **Resumen empírico inmutable:** Across 23 virgin PARTY_POLES_MARPOR countries plus USA (24 total), 21/23 virgin (91.3%) and 22/24 overall (91.7%) display positive secular galtan cultural share slopes (median +0.002944/yr, median share rising from 0.30907 full-history to 0.40266 post-2008). Steepest cultural rotations cluster in NZL (+0.006645/yr), AUT (+0.006181/yr, post-2008 0.49113), NLD (+0.005157/yr, post-2008 0.54517, sole unambiguous cultural majority), and Nordic/Anglosphere democracies (SWE, NOR, ISL, AUS, IRL, DEU, FIN). MEX also triggers cultural_exceeds_economic_post_2008=True via mean spread ratio despite mean share 0.48128 and slope -0.000582/yr. Southern Europe remains economically anchored (GRC -0.001364/yr to 0.22678; ESP +0.000491/yr; PRT +0.000725/yr); USA shows steady rise (+0.002106/yr, 0.23347 -> 0.35080).
- **Fuentes verificadas:**
  - `academic_doi`: `10.1177/001041402236310` — Hooghe, L., Marks, G., & Wilson, C. J. (2002). Does Left/Right Structure Party Positions on European Integration? Comparative Political Studies, 35(8), 965-989.
  - `academic_doi`: `10.1080/13501763.2017.1310279` — Hooghe, L., & Marks, G. (2018). Cleavage theory meets Europe's crises: Lipset, Rokkan, and the transnational cleavage. Journal of European Public Policy, 25(1), 109-135.
  - `academic_doi`: `10.1177/1354068817694503` — Hutter, S., Kriesi, H., & Vidal, G. (2018). Old versus new politics: The political spaces in Southern Europe in times of crises. Party Politics, 24(1), 10-22.
- **Explicaciones rivales y contradicciones (anti-cherry-picking):**
  - Manifesto salience-composition artifact: MARPOR scales measure quasi-sentence salience rather than pure voter policy intensity; the historical rise in galtan_share partly reflects long-run expansion of manifesto length and post-materialist issue categories (environment, multiculturalism, EU) entering party platforms rather than replacement of economic redistribution conflicts.
  - Persistence of economic dominance: despite 91.3% positive slopes, economic rile spread still exceeds cultural galtan spread post-2008 in 21/23 virgin countries (and USA), and in MEX the post-2008 flag reflects a Jensen's-inequality ratio-of-means artifact over only 4 elections rather than a monotonic secular cultural takeover.

