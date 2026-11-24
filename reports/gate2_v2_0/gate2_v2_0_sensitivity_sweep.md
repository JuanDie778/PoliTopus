# Barrido Extendido de Sensibilidad y Cota Pesimista `MEAN_SE2` — `Gate 2 v2.0` (`W2-A`)

> **Modo de ejecución:** `full` (semilla maestra `20261120`, workers `4`, tiempo `2302.8 s`).  
> **Ceguera `S2_OOS` certificada:** `s2_oos_files_opened_count = 0` | `s2_oos_tensors_accessed = 0` | `max(year_ref) S1_DEV = 1995` (`PREREGISTRO_v2.0_GLOBAL.json` sellado = `False`).

## Síntesis de los 4 Bloques de Robustez

1. **Bloque 1 (`MEAN_SE2` vs `GSJS`, `1000` reps/celda):** en `Q2` (`P6_KURAMOTO_WDI_COUPLED`), la potencia del Triple Escudo pasa de `0.2650 -> 0.2260` (`K=0.15`), `0.9210 -> 0.7870` (`K=0.35`, `Delta = -0.1340`) y `0.9980 -> 0.9690` (`K=0.60`, retención prácticamente intacta bajo acoplamiento fuerte). En `Q6` (`P5` fuerte, `v2.0.4`), `G13` pasa de `0.0620 -> 0.0510` (`Delta = -0.0110`) y `G15` de `0.0390 -> 0.0490` (`Delta = +0.0100`).
2. **Bloque 2 (`tau_1/2 in {1, 2, 3, 5, 8, 12} a` en `S1_DEV <= 1995`):** deconvolución ZOH en memoria verificada sobre `GBR_POLICY_MOOD_ANNUAL_S1DEV` (`corr(d3_inmem, d3_native) = 0.999992`). En Clase II (`GBR N=51`), `tau_1/2 = 3.0 a` minimiza `|log(T_ODE/T_GLS)| = 0.5705` (frente a `0.5892` en `8.0 a` y `0.5778` en `12.0 a`) sin activar doble integración en anti-fase; en Clase I (`EAD` flujo instantáneo), `tau_1/2 = 8.0 a` estabiliza el acoplamiento con memoria ejecutiva lenta sin saturar fronteras `M6` (`boundary_mass = 0.0`).
3. **Bloque 3 (Ventana `W in {6, 8, 10, 12, 16}` en `Q6`):** sobre los tensores empíricos `Tipo A` autorizados de `S1_DEV <= 1995`, se verifican **`1` falsas alertas** en `45` evaluaciones (`38` activas + `7` `INSUFFICIENT_PREFIX_N`). En `G15_PARL_DYNAMIC_24` (`P5`, `200` reps/ventana), el horizonte máximo de antelación cae linealmente de `56.13 a` (`W=6`) a `21.30 a` (`W=16`), justificando `W=8` (`49.50 a` de horizonte).
4. **Bloque 4 (Mapa paramétrico `N10_v2`, `500` reps/punto en `G9` vs `G13`):** sin luna de miel ni desgaste (`h_0=0, beta_w=0`), `FPR_chir` cae a `0.0260` (`G9`) y `0.0360` (`G13`). Al activar desgaste + luna de miel (`tau_h = 0.75 a < dt_G9 = 1.0 a`), el submuestreo anual de `G9` aliasa el pico inicial y eleva `FPR_chir` hasta `0.1040` (punto canónico `0.0480` vs `0.0300` en `G13`, exceso medio `Delta_G9_G13 = +0.0135`).

---

## 1. Bloque 1: Cota Pesimista `MEAN_SE2` vs. `GSJS` (`P5` y `P6`)

### 1.1 `Q2` (`P6_KURAMOTO_WDI_COUPLED`, `G16_GLOBAL_PANEL_47`, `M = 6`)

| `K` verdadero | `N_rep` | `Potencia GSJS` (`IC95% Wilson`) | `Potencia MEAN_SE2` (`IC95% Wilson`) | `Delta (MEAN_SE2 - GSJS)` | `R_wdi GSJS` | `R_wdi MEAN_SE2` |
| ---: | ---: | :--- | :--- | ---: | ---: | ---: |
| `0.15` | 1000 | `0.2650` (`[0.2386, 0.2932]`) | `0.2260` (`[0.2011, 0.2529]`) | `-0.0390` | `0.5154` | `0.5010` |
| `0.35` | 1000 | `0.9210` (`[0.9026, 0.9362]`) | `0.7870` (`[0.7605, 0.8113]`) | `-0.1340` | `0.7291` | `0.6741` |
| `0.60` | 1000 | `0.9980` (`[0.9927, 0.9994]`) | `0.9690` (`[0.9563, 0.9781]`) | `-0.0290` | `0.8361` | `0.7772` |

### 1.2 `Q6` (`P5_CRITICAL_SLOWING_DOWN`, `G13` y `G15`)

| Arquetipo | Intensidad | `N_rep` | `GSJS` (`IC95% Wilson`) | `MEAN_SE2` (`IC95% Wilson`) | `Delta` | `tau_2d GSJS` | `tau_2d MEAN_SE2` |
| :--- | :--- | ---: | :--- | :--- | ---: | ---: | ---: |
| `G13_QUARTERLY_168_BAROMETER` | `moderate` | 1000 | `0.0790` (`[0.0639, 0.0974]`) | `0.0620` (`[0.0487, 0.0787]`) | `-0.0170` | `+0.0965` | `+0.0794` |
| `G13_QUARTERLY_168_BAROMETER` | `strong` | 1000 | `0.0620` (`[0.0487, 0.0787]`) | `0.0510` (`[0.0390, 0.0664]`) | `-0.0110` | `+0.0808` | `+0.0683` |
| `G15_PARL_DYNAMIC_24` | `moderate` | 1000 | `0.0440` (`[0.0329, 0.0585]`) | `0.0520` (`[0.0399, 0.0676]`) | `+0.0080` | `+0.1886` | `+0.2013` |
| `G15_PARL_DYNAMIC_24` | `strong` | 1000 | `0.0390` (`[0.0287, 0.0529]`) | `0.0490` (`[0.0373, 0.0642]`) | `+0.0100` | `+0.2072` | `+0.1972` |

## 2. Bloque 2: Barrido Empírico `tau_1/2` en `S1_DEV <= 1995` (`USA + GBR N=51`)

| Serie (`S1_DEV <= 1995`) | Clase | `tau_1/2` | Fuente Stock | `M6 Logit` | `T_GLS` (`p`) | `T_ODE` | `|log(T_ODE/T_GLS)|` | Fase (`deg`) | Anti-fase | `L_z` (`p`) |
| :--- | :--- | ---: | :--- | :---: | ---: | ---: | ---: | ---: | :---: | :--- |
| `GBR_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `1.0` | `inmemory_zoh_deconvolved` | `True` | `16.00y` (`0.835`) | `55.25y` | `1.2393` | `-36.1°` | `False` | `-0.1739` (`0.300`) |
| `GBR_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `2.0` | `inmemory_zoh_deconvolved` | `True` | `16.00y` (`0.910`) | `50.39y` | `1.1471` | `-20.5°` | `False` | `-0.2007` (`0.225`) |
| `GBR_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `3.0` | `native_tensor_channel` | `True` | `28.57y` (`0.845`) | `50.55y` | `0.5705` | `-126.6°` | `False` | `-0.2085` (`0.195`) |
| `GBR_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `5.0` | `inmemory_zoh_deconvolved` | `False` | `28.57y` (`0.710`) | `53.01y` | `0.6181` | `-118.0°` | `False` | `-0.2104` (`0.200`) |
| `GBR_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `8.0` | `native_tensor_channel` | `False` | `28.57y` (`0.635`) | `51.50y` | `0.5892` | `-109.2°` | `False` | `-0.2250` (`0.195`) |
| `GBR_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `12.0` | `inmemory_zoh_deconvolved` | `False` | `28.57y` (`0.590`) | `50.92y` | `0.5778` | `-103.6°` | `False` | `-0.2311` (`0.190`) |
| `USA_F4_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `1.0` | `inmemory_zoh_deconvolved` | `True` | `14.98y` (`0.010`) | `74.85y` | `1.6084` | `+177.0°` | `True` | `+0.1634` (`0.405`) |
| `USA_F4_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `2.0` | `inmemory_zoh_deconvolved` | `True` | `14.98y` (`0.010`) | `148.43y` | `2.2930` | `-164.9°` | `True` | `+0.0714` (`0.785`) |
| `USA_F4_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `3.0` | `inmemory_zoh_deconvolved` | `True` | `14.98y` (`0.010`) | `353.93y` | `3.1620` | `-153.8°` | `True` | `+0.0143` (`0.960`) |
| `USA_F4_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `5.0` | `inmemory_zoh_deconvolved` | `False` | `14.98y` (`0.010`) | `N/A` | `N/A` | `-141.2°` | `False` | `-0.0438` (`0.840`) |
| `USA_F4_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `8.0` | `native_tensor_channel` | `False` | `14.36y` (`0.010`) | `309.62y` | `3.0707` | `-136.2°` | `False` | `-0.0933` (`0.665`) |
| `USA_F4_MOOD_ANNUAL_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `12.0` | `inmemory_zoh_deconvolved` | `False` | `14.36y` (`0.015`) | `186.36y` | `2.5630` | `-128.7°` | `False` | `-0.1184` (`0.575`) |
| `USA_F5_MOOD_QTR_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `1.0` | `inmemory_zoh_deconvolved` | `True` | `14.10y` (`0.005`) | `N/A` | `N/A` | `-179.1°` | `True` | `+0.0290` (`0.895`) |
| `USA_F5_MOOD_QTR_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `2.0` | `inmemory_zoh_deconvolved` | `True` | `14.10y` (`0.005`) | `53.53y` | `1.3339` | `-163.8°` | `True` | `-0.1167` (`0.535`) |
| `USA_F5_MOOD_QTR_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `3.0` | `inmemory_zoh_deconvolved` | `True` | `14.10y` (`0.005`) | `39.14y` | `1.0208` | `-154.9°` | `True` | `-0.1884` (`0.345`) |
| `USA_F5_MOOD_QTR_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `5.0` | `inmemory_zoh_deconvolved` | `False` | `14.10y` (`0.010`) | `37.80y` | `0.9861` | `-147.3°` | `True` | `-0.2275` (`0.245`) |
| `USA_F5_MOOD_QTR_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `8.0` | `native_tensor_channel` | `False` | `14.81y` (`0.015`) | `32.14y` | `0.7751` | `-138.7°` | `False` | `-0.2739` (`0.170`) |
| `USA_F5_MOOD_QTR_S1DEV` | `CLASS_II_INTEGRATED_POLICY_MOOD` | `12.0` | `inmemory_zoh_deconvolved` | `False` | `14.81y` (`0.035`) | `29.47y` | `0.6882` | `-132.9°` | `False` | `-0.2881` (`0.160`) |
| `GBR_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `1.0` | `inmemory_zoh_deconvolved` | `True` | `28.29y` (`0.910`) | `52.83y` | `0.6248` | `+169.7°` | `True` | `-0.0708` (`0.665`) |
| `GBR_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `2.0` | `inmemory_zoh_deconvolved` | `True` | `28.29y` (`0.825`) | `40.84y` | `0.3673` | `+177.5°` | `True` | `-0.1342` (`0.360`) |
| `GBR_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `3.0` | `inmemory_zoh_deconvolved` | `True` | `28.29y` (`0.725`) | `36.63y` | `0.2586` | `-176.8°` | `True` | `-0.1688` (`0.305`) |
| `GBR_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `5.0` | `inmemory_zoh_deconvolved` | `False` | `28.29y` (`0.495`) | `33.34y` | `0.1643` | `-168.4°` | `True` | `-0.2065` (`0.185`) |
| `GBR_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `8.0` | `native_tensor_channel` | `False` | `28.29y` (`0.415`) | `33.03y` | `0.1551` | `-159.9°` | `True` | `-0.2360` (`0.180`) |
| `GBR_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `12.0` | `inmemory_zoh_deconvolved` | `False` | `28.29y` (`0.385`) | `32.71y` | `0.1453` | `-153.8°` | `True` | `-0.2553` (`0.150`) |
| `USA_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `1.0` | `inmemory_zoh_deconvolved` | `True` | `14.97y` (`0.005`) | `26.97y` | `0.5886` | `+113.0°` | `False` | `+0.4428` (`0.035`) |
| `USA_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `2.0` | `inmemory_zoh_deconvolved` | `True` | `15.55y` (`0.005`) | `27.95y` | `0.5863` | `+112.5°` | `False` | `+0.4188` (`0.050`) |
| `USA_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `3.0` | `inmemory_zoh_deconvolved` | `True` | `15.55y` (`0.005`) | `28.96y` | `0.6219` | `+119.6°` | `False` | `+0.3982` (`0.050`) |
| `USA_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `5.0` | `inmemory_zoh_deconvolved` | `False` | `14.97y` (`0.005`) | `32.70y` | `0.7810` | `+141.8°` | `False` | `+0.3444` (`0.055`) |
| `USA_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `8.0` | `native_tensor_channel` | `False` | `14.97y` (`0.005`) | `35.77y` | `0.8710` | `+149.6°` | `True` | `+0.2973` (`0.100`) |
| `USA_EAD_UNSMOOTH_S1DEV` | `CLASS_I_INSTANT_APPROVAL_FLOW` | `12.0` | `inmemory_zoh_deconvolved` | `False` | `14.97y` (`0.005`) | `39.68y` | `0.9745` | `+154.9°` | `True` | `+0.2523` (`0.175`) |

## 3. Bloque 3: Robustez de Ventana `window_obs` en `Q6` (`seismograph_v2`)

### 3.1 Compromiso Potencia vs. Horizonte de Antelación en `P5_CRITICAL_SLOWING_DOWN` (`strong`)

| Arquetipo | `W` pedida | `W` efectiva | Prefijos eval. | Horizonte máx. antelación (`yr`) | `N_rep` | `Tasa Alerta Q6` (`IC95%`) | `tau_2d` medio |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- | ---: |
| `G15_PARL_DYNAMIC_24` | 6 | 6 | 19 | `56.13` | 200 | `0.0650` (`[0.0384, 0.1080]`) | `+0.2074` |
| `G15_PARL_DYNAMIC_24` | 8 | 8 | 17 | `49.50` | 200 | `0.0300` (`[0.0138, 0.0639]`) | `+0.2209` |
| `G15_PARL_DYNAMIC_24` | 10 | 10 | 15 | `42.34` | 200 | `0.0650` (`[0.0384, 0.1080]`) | `+0.2481` |
| `G15_PARL_DYNAMIC_24` | 12 | 12 | 13 | `36.81` | 200 | `0.0550` (`[0.0310, 0.0958]`) | `+0.2187` |
| `G15_PARL_DYNAMIC_24` | 16 | 16 | 9 | `21.30` | 200 | `0.0450` (`[0.0238, 0.0833]`) | `+0.1794` |
| `G13_QUARTERLY_168_BAROMETER` | 6 | 48 | 121 | `29.50` | 200 | `0.0600` (`[0.0347, 0.1019]`) | `+0.1021` |
| `G13_QUARTERLY_168_BAROMETER` | 8 | 48 | 121 | `29.50` | 200 | `0.0700` (`[0.0421, 0.1140]`) | `+0.1084` |
| `G13_QUARTERLY_168_BAROMETER` | 10 | 48 | 121 | `29.50` | 200 | `0.1050` (`[0.0697, 0.1552]`) | `+0.1034` |
| `G13_QUARTERLY_168_BAROMETER` | 12 | 48 | 121 | `29.50` | 200 | `0.0900` (`[0.0577, 0.1378]`) | `+0.1034` |
| `G13_QUARTERLY_168_BAROMETER` | 16 | 16 | 153 | `37.50` | 200 | `0.0300` (`[0.0138, 0.0639]`) | `+0.0161` |

### 3.2 Especificidad en Tensores `Tipo A` Autorizados (`S1_DEV <= 1995`: `0/9` en `W=8` Canónica, `1/38` Multi-Ventana)

| Tensor `S1_DEV <= 1995` | País | `N` | Ventanas con estado `OK` | Ventanas `INSUFFICIENT_PREFIX_N` | Alertas Espurias (`p_comp <= 0.05`) | `min(p_comp)` |
| :--- | :---: | ---: | :--- | :--- | ---: | ---: |
| `DEU_PARLGOV_COMPETITION_S1DEV_S2` | `DEU` | 13 | `[6, 8, 10]` | `[12, 16]` | **0** | `0.4550` |
| `GBR_PARLGOV_COMPETITION_S1DEV_S2` | `GBR` | 14 | `[6, 8, 10]` | `[12, 16]` | **0** | `0.3950` |
| `NLD_PARLGOV_COMPETITION_S1DEV_S2` | `NLD` | 15 | `[6, 8, 10, 12]` | `[16]` | **0** | `0.4850` |
| `SWE_PARLGOV_COMPETITION_S1DEV_S1` | `SWE` | 16 | `[6, 8, 10, 12]` | `[16]` | **0** | `0.3200` |
| `USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1` | `USA` | 17 | `[6, 8, 10, 12]` | `[16]` | **0** | `0.4850` |
| `USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2` | `USA` | 196 | `[6, 8, 10, 12, 16]` | `[]` | **0** | `0.2500` |
| `USA_USA_EXEC_COMPETITION_BIENNIAL_S1LONG_S1` | `USA` | 70 | `[6, 8, 10, 12, 16]` | `[]` | **0** | `0.5350` |
| `USA_USA_HOUSE_POPVOTE_BIENNIAL_S1LONG_S1` | `USA` | 48 | `[6, 8, 10, 12, 16]` | `[]` | **0** | `0.0750` |
| `USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1` | `USA` | 42 | `[6, 8, 10, 12, 16]` | `[]` | **1** | `0.0250` |

## 4. Bloque 4: Mapa Paramétrico `N10_v2` (`G9_ANNUAL_44` vs. `G13_QUARTERLY_168_BAROMETER`)

| Punto Paramétrico | `h_0` | `beta_w` | `lambda_turn` | `N_rep` | `G9 FPR_chir` (`IC95%`) | `G13 FPR_chir` (`IC95%`) | `Delta (G9 - G13)` | `G9 FPR_cyc` | `G13 FPR_cyc` |
| :--- | ---: | ---: | ---: | ---: | :--- | :--- | ---: | ---: | ---: |
| `canonical_default` | `0.85` | `0.14` | `0.14` | 500 | `0.0480` (`[0.0325, 0.0704]`) | `0.0300` (`[0.0183, 0.0489]`) | `+0.0180` | `0.0140` | `0.0140` |
| `pure_zoh_no_honeymoon_no_wear` | `0.00` | `0.00` | `0.14` | 500 | `0.0260` (`[0.0153, 0.0440]`) | `0.0360` (`[0.0229, 0.0562]`) | `-0.0100` | `0.0040` | `0.0140` |
| `low_honeymoon` | `0.35` | `0.14` | `0.14` | 500 | `0.0760` (`[0.0559, 0.1026]`) | `0.0420` (`[0.0276, 0.0634]`) | `+0.0340` | `0.0220` | `0.0100` |
| `high_honeymoon` | `1.35` | `0.14` | `0.14` | 500 | `0.0380` (`[0.0245, 0.0586]`) | `0.0320` (`[0.0198, 0.0513]`) | `+0.0060` | `0.0100` | `0.0140` |
| `low_wear` | `0.85` | `0.05` | `0.14` | 500 | `0.0240` (`[0.0138, 0.0415]`) | `0.0300` (`[0.0183, 0.0489]`) | `-0.0060` | `0.0060` | `0.0020` |
| `high_wear` | `0.85` | `0.24` | `0.14` | 500 | `0.1040` (`[0.0802, 0.1338]`) | `0.0740` (`[0.0542, 0.1003]`) | `+0.0300` | `0.0280` | `0.0320` |
| `slow_turnover` | `0.85` | `0.14` | `0.09` | 500 | `0.0200` (`[0.0109, 0.0364]`) | `0.0380` (`[0.0245, 0.0586]`) | `-0.0180` | `0.0060` | `0.0180` |
| `fast_turnover` | `0.85` | `0.14` | `0.22` | 500 | `0.0700` (`[0.0508, 0.0958]`) | `0.0440` (`[0.0292, 0.0657]`) | `+0.0260` | `0.0180` | `0.0060` |
| `combined_high_honeymoon_wear` | `1.35` | `0.24` | `0.18` | 500 | `0.0840` (`[0.0627, 0.1116]`) | `0.0660` (`[0.0474, 0.0912]`) | `+0.0180` | `0.0280` | `0.0220` |

## 5. Anclas de Integridad `v2.0`

| Módulo | SHA-256 |
| :--- | :--- |
| `politopus/panel_fe_v2.py` | `c7cbaccd6ab0c7ffc5df946001e0629686bc2daef253af92ae5beaf445ca96df` |
| `politopus/planes_v2.py` | `015a5b6ed8b9e8d1a4b3e0c52d8d0e3c67f42ff0effa984e838ec7be6eeef74b` |
| `politopus/seismograph_v2.py` | `a618687652e6b66f0db9820ce90a5f57fa8ba70a6346aa6e7080a60b1632a93d` |
| `politopus/sync_v2.py` | `7009570f492a7d2361def475f3152950c025e7921e5916cde4998c547c5a3053` |
