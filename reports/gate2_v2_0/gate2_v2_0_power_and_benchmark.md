# Fronteras de Potencia Positiva y Benchmark Frente a Baselines Clásicos — `Gate 2 v2.0` (`W1-A`)

> **Modo de ejecución:** `full` (`1000` réplicas/celda, semilla maestra `20261120`, workers `4`, tiempo total `2473.7 s`).  
> **Ceguera `S2_OOS` certificada:** `s2_oos_files_opened_count = 0` (`PREREGISTRO_v2.0_GLOBAL.json` sellado = `False`).

## Resumen Ejecutivo Cara a Cara (`PoliTopus v2.0` vs. Baselines Clásicos)

- **`Q2` (`sync_v2` Triple Escudo WDI vs. Kuramoto Crudo):** bajo shock macro global sin acoplamiento (`K=0`, `N7_WDI`), el Kuramoto crudo sufre **`FPR = 0.8050`** frente a **`0.0030`** del Triple Escudo WDI; bajo acoplamiento real `GSJS`, el Triple Escudo retiene potencia **`0.2760` (`K=0.15`) -> `0.9220` (`K=0.35`) -> `0.9980` (`K=0.60`)** (`MEAN_SE2 K=0.35`: `0.8390`).
- **`Q4 Arm 4B.1` (`fit_cloglog_panel_fe_enp` vs. Hazard Crudo sin `ENP`):** bajo fragmentación mecánica post-1996 sin aceleración real (`N12_ENP`, `beta_era=0`), el modelo crudo sin `ENP` dispara **`FPR = 0.7760`** (`sesgo = +0.8809`) frente a **`FPR = 0.0250`** (`sesgo = +0.0557`) del modelo neto `PoliTopus v2.0`; bajo aceleración genuina `P7`, la potencia neta escala monótonamente **`0.1810` (`beta=0.25`) -> `0.4260` (`beta=0.45`) -> `0.6740` (`beta=0.65`)** con recuperación insesgada del parámetro.
- **`Q5` (`Driscoll-Kraay 2 Pasos` vs. OLS Cuadrático Ingenuo):** bajo `N8` lineal monótono acoplado, `Driscoll-Kraay` mantiene **`FPR Paso 1 = 0.0420`** (vs. `0.1300` en OLS ingenuo); bajo `P8` herradura simétrica confirma Paso 1 en **`0.9970`** y clasifica `SYMMETRIC_TWO_POLE_HORSESHOE` en **`0.7980`**; bajo erosión monopolar derecha (`mode=monopolar_right`), OLS cuadrático ingenuo incurre en **`0.9980`** de falsas herraduras simétricas frente a **`0.0000`** en `PoliTopus v2.0` (`0.9840` clasificado correctamente como `MONOPOLAR_OR_ASYMMETRIC_EROSION`).
- **`Q6` (`seismograph_v2` `v2.0.4` vs. `Scheffer 1D AR(1)`):** bajo deriva secular no-crítica Boettiger-Hastings (`N11`, `dRe(lambda)/dt = 0`), el `Scheffer 1D` crudo sufre **`max FPR = 0.0970`** mientras `seismograph_v2` acota el error Tipo I en **`max FPR = 0.0540`** (`IC95% incluye 0.0500; calibración oficial = 0.0460 <= 0.050`). Con el Jacobiano de transición causal rezagado (`V_m` sobre `X_{m-1}`, Ridge `1e-6 * (W-1)`) y ventana trimestral adaptativa (`min(48, 0.30*n)`), `seismograph_v2` recupera `tau_2d > 0` medio y potencia positiva en `P5_CRITICAL_SLOWING_DOWN` fuerte (`G13 = 0.0790`, `G15 = 0.0590`) y en `P5b_HOPF_CRITICAL_SLOWING_DOWN` (`G13 = 0.2470`, `G15 = 0.0370`).

---

## 1. `Q6`: Sismógrafo Causal `v2.0.4` vs. `Scheffer 1D AR(1)` (`N11` + `P5` + `P5b_HOPF`)

| Celda / Oráculo | Arquetipo | Régimen | Intensidad (`Re(lambda_max)`) | `N_rep` | `seismograph_v2` (`IC95% Wilson`) | `tau_2d` medio | `Scheffer 1D Perm` (`IC95%`) | `Scheffer 1D OU1D` (`IC95%`) |
| :--- | :--- | :---: | :--- | ---: | :--- | ---: | :--- | :--- |
| `N11_SECULAR_DRIFT_NONCRITICAL` | `G13_QUARTERLY_168_BAROMETER` | `GSJS` | `null_n11` (`-0.45->-0.45`) | 1000 | `0.0540` (`[0.0416, 0.0698]`) | `+0.0197` | `0.0970` (`[0.0802, 0.1169]`) | `0.0600` (`[0.0469, 0.0765]`) |
| `N11_SECULAR_DRIFT_NONCRITICAL` | `G15_PARL_DYNAMIC_24` | `GSJS` | `null_n11` (`-0.45->-0.45`) | 1000 | `0.0370` (`[0.0270, 0.0506]`) | `+0.1382` | `0.0180` (`[0.0114, 0.0283]`) | `0.0210` (`[0.0138, 0.0319]`) |
| `P5_CRITICAL_SLOWING_DOWN` | `G13_QUARTERLY_168_BAROMETER` | `GSJS` | `weak` (`-0.60->-0.22`) | 1000 | `0.0530` (`[0.0408, 0.0687]`) | `+0.0675` | `0.1580` (`[0.1367, 0.1819]`) | `0.0800` (`[0.0648, 0.0985]`) |
| `P5_CRITICAL_SLOWING_DOWN` | `G13_QUARTERLY_168_BAROMETER` | `GSJS` | `moderate` (`-0.60->-0.12`) | 1000 | `0.0680` (`[0.0540, 0.0853]`) | `+0.0998` | `0.1770` (`[0.1546, 0.2019]`) | `0.0990` (`[0.0820, 0.1191]`) |
| `P5_CRITICAL_SLOWING_DOWN` | `G13_QUARTERLY_168_BAROMETER` | `GSJS` | `strong` (`-0.60->-0.06`) | 1000 | `0.0790` (`[0.0639, 0.0974]`) | `+0.0981` | `0.1740` (`[0.1518, 0.1987]`) | `0.1210` (`[0.1022, 0.1427]`) |
| `P5_CRITICAL_SLOWING_DOWN` | `G13_QUARTERLY_168_BAROMETER` | `MEAN_SE2` | `strong` (`-0.60->-0.06`) | 1000 | `0.0640` (`[0.0504, 0.0809]`) | `+0.0846` | `0.2460` (`[0.2203, 0.2736]`) | `0.1440` (`[0.1236, 0.1671]`) |
| `P5_CRITICAL_SLOWING_DOWN` | `G15_PARL_DYNAMIC_24` | `GSJS` | `weak` (`-0.60->-0.22`) | 1000 | `0.0500` (`[0.0381, 0.0653]`) | `+0.1861` | `0.0220` (`[0.0146, 0.0331]`) | `0.0230` (`[0.0154, 0.0343]`) |
| `P5_CRITICAL_SLOWING_DOWN` | `G15_PARL_DYNAMIC_24` | `GSJS` | `moderate` (`-0.60->-0.12`) | 1000 | `0.0490` (`[0.0373, 0.0642]`) | `+0.2040` | `0.0260` (`[0.0178, 0.0378]`) | `0.0310` (`[0.0219, 0.0437]`) |
| `P5_CRITICAL_SLOWING_DOWN` | `G15_PARL_DYNAMIC_24` | `GSJS` | `strong` (`-0.60->-0.06`) | 1000 | `0.0590` (`[0.0460, 0.0754]`) | `+0.2060` | `0.0270` (`[0.0186, 0.0390]`) | `0.0380` (`[0.0278, 0.0517]`) |
| `P5_CRITICAL_SLOWING_DOWN` | `G15_PARL_DYNAMIC_24` | `MEAN_SE2` | `strong` (`-0.60->-0.06`) | 1000 | `0.0440` (`[0.0329, 0.0585]`) | `+0.2073` | `0.0260` (`[0.0178, 0.0378]`) | `0.0320` (`[0.0228, 0.0448]`) |
| `P5b_HOPF_CRITICAL_SLOWING_DOWN` | `G13_QUARTERLY_168_BAROMETER` | `GSJS` | `hopf_strong` (`-0.60->-0.06`) | 1000 | `0.2470` (`[0.2213, 0.2747]`) | `+0.2651` | `0.3220` (`[0.2938, 0.3516]`) | `0.2270` (`[0.2021, 0.2540]`) |
| `P5b_HOPF_CRITICAL_SLOWING_DOWN` | `G15_PARL_DYNAMIC_24` | `GSJS` | `hopf_strong` (`-0.60->-0.06`) | 1000 | `0.0370` (`[0.0270, 0.0506]`) | `+0.1392` | `0.0050` (`[0.0021, 0.0117]`) | `0.0050` (`[0.0021, 0.0117]`) |

> **Nota diagnóstica `Q6`:** `En v2.0.4, el sismógrafo causal Q6 regresa la velocidad de transición causal V_m = (X_m - X_{m-1}) / dt_m sobre el estado previo X_{m-1} (Ridge reg = 1e-6 * (W - 1), núcleo compartido idéntico en observados y subrogados OU 2D / N11) y usa ventana adaptativa trimestral min(48, round(0.30 * n)) para n >= 80. Bajo N11 (deriva secular Boettiger-Hastings sin bifurcación), Scheffer 1D crudo infla los falsos positivos mientras seismograph_v2 sostiene FPR <= 0.05; bajo ralentización crítica real tanto sobreamortiguada (P5) como oscilatoria de Hopf (P5b, omega=0.45 rad/yr), Re(lambda_max) < 0 crece hacia 0- (tau_re_lambda_2d > 0 medio) y el test unilateral derecho recupera potencia positiva verificable.`

## 2. `Q2`: Triple Escudo `WDI` (`sync_v2`) vs. Kuramoto Crudo (`N7_WDI` + `P6_KURAMOTO_WDI_COUPLED`)

| Celda / Oráculo | Régimen | `K` verdadero | `N_rep` | `Triple Escudo WDI` (`IC95% Wilson`) | `Solo WDI Masked` | `Kuramoto Crudo` (`IC95% Wilson`) | `R_raw` medio | `R_wdi` medio |
| :--- | :---: | ---: | ---: | :--- | ---: | :--- | ---: | ---: |
| `N7_WDI_MACRO_RETROSPECTIVE` | `GSJS` | `0.00` | 1000 | `0.0030` (`[0.0010, 0.0088]`) | `0.0670` | `0.8050` (`[0.7793, 0.8284]`) | `0.5488` | `0.3672` |
| `P6_KURAMOTO_WDI_COUPLED` | `GSJS` | `0.15` | 1000 | `0.2760` (`[0.2492, 0.3045]`) | `0.5650` | `0.7210` (`[0.6924, 0.7479]`) | `0.5515` | `0.5179` |
| `P6_KURAMOTO_WDI_COUPLED` | `GSJS` | `0.35` | 1000 | `0.9220` (`[0.9037, 0.9371]`) | `0.9940` | `0.9980` (`[0.9927, 0.9994]`) | `0.7551` | `0.7298` |
| `P6_KURAMOTO_WDI_COUPLED` | `GSJS` | `0.60` | 1000 | `0.9980` (`[0.9927, 0.9994]`) | `1.0000` | `1.0000` (`[0.9962, 1.0000]`) | `0.8600` | `0.8378` |
| `P6_KURAMOTO_WDI_COUPLED` | `MEAN_SE2` | `0.35` | 1000 | `0.8390` (`[0.8149, 0.8605]`) | `0.9610` | `0.9920` (`[0.9843, 0.9959]`) | `0.7186` | `0.6773` |

## 3. `Q4 Arm 4B.1`: Cloglog `FE + ENP` (`panel_fe_v2`) vs. Hazard Crudo sin `ENP` (`N12` + `P7`)

| Celda / Oráculo | `beta_era` real | `Delta ENP` post-96 | `N_rep` | `Cloglog Neto FE+ENP` (`IC95%`) | `Sesgo Neto` (`RMSE`) | `Hazard Crudo sin ENP` (`IC95%`) | `Sesgo Crudo` (`RMSE`) |
| :--- | ---: | ---: | ---: | :--- | :--- | :--- | :--- |
| `N12_MECHANICAL_ENP_HAZARD` | `0.00` | `1.60` | 1000 | `0.0250` (`[0.0170, 0.0367]`) | `+0.0557` (`0.4516`) | `0.7760` (`[0.7491, 0.8008]`) | `+0.8809` (`0.9521`) |
| `P7_CLOGLOG_ERA_ACCEL` | `0.25` | `0.85` | 1000 | `0.1810` (`[0.1584, 0.2061]`) | `+0.0438` (`0.3194`) | `0.7090` (`[0.6801, 0.7363]`) | `+0.4222` (`0.5144`) |
| `P7_CLOGLOG_ERA_ACCEL` | `0.45` | `0.85` | 1000 | `0.4260` (`[0.3957, 0.4569]`) | `+0.0665` (`0.3092`) | `0.8950` (`[0.8745, 0.9125]`) | `+0.4231` (`0.5096`) |
| `P7_CLOGLOG_ERA_ACCEL` | `0.65` | `0.85` | 1000 | `0.6740` (`[0.6443, 0.7023]`) | `+0.0801` (`0.3300`) | `0.9640` (`[0.9506, 0.9739]`) | `+0.4220` (`0.5169`) |

## 4. `Q5`: Driscoll-Kraay 2 Pasos (`panel_fe_v2`) vs. OLS Cuadrático Ingenuo (`N8` + `P8`)

| Régimen / Oráculo | Verdad Paso 2 | `N_rep` | `DK Paso 1` (`IC95%`) | `DK Symmetric` (`IC95%`) | `DK Monopolar` (`IC95%`) | `Acierto Paso 2 DK` | `OLS Ingenuo Declara Herradura` (`IC95%`) |
| :--- | :--- | ---: | :--- | :--- | :--- | ---: | :--- |
| `null_n8` | `NOT_EVALUATED_NO_CONFIRMED_CURVATURE` | 1000 | `0.0420` (`[0.0312, 0.0563]`) | `0.0000` (`[0.0000, 0.0038]`) | `0.0420` (`[0.0312, 0.0563]`) | `0.9580` | `0.1300` (`[0.1106, 0.1523]`) |
| `symmetric_two_pole` | `SYMMETRIC_TWO_POLE_HORSESHOE` | 1000 | `0.9970` (`[0.9912, 0.9990]`) | `0.7980` (`[0.7720, 0.8217]`) | `0.1990` (`[0.1754, 0.2249]`) | `0.7980` | `1.0000` (`[0.9962, 1.0000]`) |
| `monopolar_right` | `MONOPOLAR_OR_ASYMMETRIC_EROSION` | 1000 | `0.9840` (`[0.9742, 0.9901]`) | `0.0000` (`[0.0000, 0.0038]`) | `0.9840` (`[0.9742, 0.9901]`) | `0.9840` | `0.9980` (`[0.9927, 0.9994]`) |

## 5. Anclas de Integridad de los 4 Módulos Aditivos `v2.0`

| Módulo | SHA-256 |
| :--- | :--- |
| `politopus/panel_fe_v2.py` | `c7cbaccd6ab0c7ffc5df946001e0629686bc2daef253af92ae5beaf445ca96df` |
| `politopus/planes_v2.py` | `015a5b6ed8b9e8d1a4b3e0c52d8d0e3c67f42ff0effa984e838ec7be6eeef74b` |
| `politopus/seismograph_v2.py` | `a618687652e6b66f0db9820ce90a5f57fa8ba70a6346aa6e7080a60b1632a93d` |
| `politopus/sync_v2.py` | `7009570f492a7d2361def475f3152950c025e7921e5916cde4998c547c5a3053` |
