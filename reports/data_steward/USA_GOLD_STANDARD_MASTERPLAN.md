# Plan Maestro Estratégico — Laboratorio Insignia EE. UU. y Hoja de Ruta País por País (`PoliTopus v1.2`)

> **Mandato:** Auditoría forense, arquitectura de datos y protocolo temporal pre-sellado antes de congelar `PREREGISTRO_v1.json`.  
> **Fuente única de cifras:** [usa_gold_lab_audit_v1_1.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/usa_gold_lab_audit_v1_1.json) generado por [run_usa_gold_lab_audit.py](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_usa_gold_lab_audit.py), [eda_s1_dev_v1_1.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/eda_s1_dev_v1_1.json), [s1dev_calibration.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate2/s1dev_calibration.json) y [gate2_oracle_report.md](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate2/gate2_oracle_report.md).  
> **Guardarraíl de cuarentena:** Todo análisis sustantivo (correlaciones, quiralidad $L_z$, medianas, `IQR`, extremos) se ejecuta estrictamente dentro de `S1_DEV` (`<= 1995`). `S2_OOS` (`42` países, incl. `ESP` y `COL`) y `1996–2026` permanecen intactos en bóveda ciega; en los `48` países solo se reporta cobertura estructural Nivel 1 y métricas oficiales de `Gate 1`.

---

## 1. Diagnóstico Forense: Por qué `USA` (`Gate 1 v1.1 → Gate 2C`) Pierde Hoy el Péndulo y la Asimetría

Mirar únicamente `house_lr_center` (`DW-NOMINATE dim1`) y `Mood` bienal en `1945–1995` subestima la dinámica real de EE. UU. por **cinco fallos acoplados** (tres de diseño de variables y dos de horizonte/criterio estadístico):

### 1.1 La Cámara (`House`) es un sensor estructuralmente sesgado frente al Ejecutivo y al Senado (`DPI2023` + `HSall_members.csv`)
- Entre `1945` y `1995` (`26` Congresos, `C79–C104`), el Partido Demócrata retuvo la mayoría de la Cámara en **`23/26` Congresos (`88.5%`)**, relegando a `house_lr_center` a un rango comprimido y asimétrico **`[-0.1434, +0.0621]`** (solo `3/26` puntos `> 0`: `1947`, `1953` y `1995`).
- En el mismo periodo (`1975–1995`), `DPI2023.csv` confirma **`90.48%` (`19/21` años) de gobierno dividido (`allhouse == 0`)**, mientras la Casa Blanca —el verdadero polo visible del desgaste del poder en la Etapa 1 del Manifiesto— protagonizó **`6` alternancias partidistas** (`11` administraciones, desde `Carter -0.504` hasta `Reagan +0.692` en `nominate_dim1`) y el Senado alternó **`6` mayorías republicanas vs. `20` demócratas** (`center_dim1 > 0` en `9/26` Congresos).
- **Prueba empírica del brazo perdido (`S1_DEV` `1952–1995`, `n=44` anuales):**
  - El termostato ciudadano en `Mood Annual` reacciona negativamente al partido presidencial (**`corr(PresParty_t, Mood_{t+1} - Mood_t) = -0.2097`**; pico rezagado **`r = -0.2736`** con la Presidencia liderando a `1` año, y **`corr(SignedTenure_t, Mood_t) = -0.3488`** a lag `0`).
  - A la inversa —el brazo de **representación electoral que faltaba en `House ↔ Mood`** (`r <= +0.2435`)—, cuando el ánimo ciudadano gira conservador en $t$, la Casa Blanca gira al mismo polo después: **`r(Mood_t, PresParty_{t+k}) = +0.2814` (`+2a`), `+0.3711` (`+3a`), `+0.4286` (`+4a`) y `+0.5802` (`+6a`)** (`+0.5894` contra `SignedTenure`).
  - Al sustituir `house_lr_center` solo por el **Vector Federal Ponderado** (`0.50·Pres + 0.25·Senate + 0.25·House`, `1953–1995`, `n=22`), la circulación antihoraria en el espacio de fases `(z_mood, z_supply)` salta de **`ΣL_z = +7.3993` (`66.7%` pasos `+L_z`)** a **`ΣL_z = +11.9283` (`+0.5680/paso`, `76.19%` o `16/21` pasos `+L_z`)**; e incluso usando exclusivamente el **reloj `Tipo A` puro** `(Mood Annual, Signed White House Tenure)` ya se obtiene **`ΣL_z = +7.0866`** (`+8.9158` bienal).

### 1.2 Ceguera ante `DW-NOMINATE dim2` y los extremos partidistas intrínsecos
- En `Voteview`, reducir cada partido a una sola media ponderada de Cámara borra las dos señales más informativas del Manifiesto:
  1. **Realineamiento cultural/racial (`dim2`):** la dispersión intercuartílica interna demócrata en `dim2` (`dem_iqr_dim2`) colapsa monotónicamente conforme el Sur conservador se realinea: **`0.9197` (`1945`) → `0.7500` (`1965`) → `0.5640` (`1995`)** en la Cámara (`0.7680 → 0.7110 → 0.6018` en el Senado).
  2. **Polarización asimétrica de polos (`dim1`):** entre `1945` y `1995`, tanto la mediana demócrata (`-0.2575 → -0.3805` en Cámara) como la republicana (`+0.2970 → +0.3845`, con cola `P90 +0.4870 → +0.5830`) se alejan del centro, llevando la brecha bipartidista de `0.4975` (`1947`) a `0.7650` (`1995`). En la Cámara dominada por demócratas, ese empuje de ambos extremos quedó enmascarado en `house_lr_center`.

### 1.3 Error de categoría en el test de herradura `H1c` sobre `USA_VOTEVIEW_HOUSE`
- En `Gate 2C`, `H1c` evalúa `P = rep_med - dem_med` en función cuadrática de **`I = house_lr_center`**, obteniendo **`gamma = -0.29315` (`p = 1.0`, `vertex_ic = +1.969` fuera de `[-1, +1]`, `lind_mehlum_two_poles = False`)**.
- **Diagnóstico:** el centro ponderado por escaños (`[-0.1434, +0.0621]`) nunca visita el polo derecho real, por lo que no puede probar si los dos polos ideológicos extremos generan hostilidad simétrica. La Pregunta 5 del Manifiesto debe evaluarse **a nivel de individuo/partido/votante** (ej. hostilidad afectiva en `ANES` según autoubicación `1..7`, o antipluralismo/dogmatismo discursivo frente al extremismo de cada partido en `V-Party`, `Voteview` + *Congressional Record*), no regresando la distancia interpartidista sobre la media de la Cámara.

### 1.4 Censura numérica de `Gate 2C`: `WSINDy` SÍ ve el ciclo de ~32 años en `USA_THERMOSTAT`, pero `GLS` y `N_min = 28` lo descartan
Los números exactos de [s1dev_calibration.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate2/s1dev_calibration.json) revelan una paradoja crítica:

| Tensor `USA` (`S1_DEV`) | `Span` / `N` | Techo `GLS` (`Span/1.75`) | `GLS` pico (`p`) | `WSINDy` Periodo (`prob_complex`) | `WSINDy` Estado (`Librería`) | Veredicto `Gate 2C` (`GSJS` / `MEAN_SE2`) |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `USA_USA_THERMOSTAT_BIENNIAL` | `42y` / `22` | **`24.00y`** | `13.58y` (`0.795`) | **`32.00y`** (`1.000`) | `WSINDY_SUBUMBRAL_N` (`L0_OU_DIAG`) | `INCONCLUSO_BAJO_FRONTERA` *(pese a `ELIPSE_ORBITAL_CERRADA`, `winding = 1.57`)* |
| `USA_VOTEVIEW_HOUSE` | `50y` / `26` | **`28.57y`** | `12.50y` (`0.855`) | **`28.67y`** (`0.883`) | `WSINDY_SUBUMBRAL_N` (`L0_OU1D`) | `NO_CICLO_SOBRE_FRONTERA` / `INCONCLUSO_NO_ROBUSTO_PESIMISTA` |
| `USA_VDEM_IDEOL` | `50y` / `51` | `28.57y` | `11.43y` (`0.980`) | `30.18y` (`0.883`) | `OK` (`L3_VDP_HOPF`) | `NO_CICLO_SOBRE_FRONTERA` / `INCONCLUSO_NO_ROBUSTO_PESIMISTA` |
| `USA_VDEM_INST` | `50y` / `51` | `28.57y` | `28.57y` (`0.700`) | `29.25y` (`0.983`) | `OK` (`L3_VDP_HOPF`) | `NO_CICLO_SOBRE_FRONTERA` / `INCONCLUSO_NO_ROBUSTO_PESIMISTA` |

- **Por qué falla el emparejamiento `GLS ↔ WSINDy`:** con `gls_min_cycles_in_span = 1.75`, en `42` años `GLS` no puede ni siquiera evaluar periodos mayores de **`24.00` años**, mientras `WSINDy` converge al **`100%`** (`bag_prob_complex = 1.0`, `complex_recovered = True`) en una órbita de **`32.00` años** (`ratio = 2.3559 > 1.65`). Incluso en `50` años (`Voteview`), el techo `28.57y` corta por `0.10` años la órbita lineal de `28.67y`! Peor aún: al tomar solo `22` y `26` bienios (`< wsindy_min_nobs = 28`), `WSINDy` queda degradado a `L0` sin poder probar términos no lineales (`L2/L3`) —problema que desaparece usando `Mood Annual` (`n=44` en `<= 1995`) o `Mood Quarterly` (`n=149`)— y el spline suavizado diluye la quiralidad (`p = 0.405` vs. `ΣL_z = +7.40` crudo).
- **Regla de potencia de `Gate 2A` (`gate2_oracle_report.md`):** cuando un ciclo de `T ≈ 25–30` años se observa solo en `42–50` años (`R_ciclos ≈ 1.5–1.9`), la potencia de detección en `G1_ANNUAL_51` / `G2_BIENNIAL_26` cae a **`3.0%–16.5%`**, mientras con **`R_ciclos >= 3.2`** (`~80–100+` años) sube a **`85.5%–95.0%`** manteniendo `FPR <= 0.04`.

### 1.5 Alerta de falsos positivos `Kuramoto Hilbert` en escaleras `VDEM_IDEOL`
- En `Gate 2C`, `VDEM_IDEOL` arroja **`R_geom(Hilbert) = 0.7620` (`p = 0.0033`)**, pero la sensibilidad **`WWZ` cae a `0.4785`**, por debajo del umbral nulo `q95 = 0.5424`. Cuando varios países comparten mesetas del `82%–91%` en la misma década, la transformada de Hilbert sobre spline puede sincronizar fases espurias donde una wavelet adaptativa (`WWZ`) no ve oscilación local coherente.

---

## 2. Arquitectura del "USA Gold-Standard Dataset" (`Tipo A` vs. `Tipo B`)

Construimos un banco multicapa de EE. UU. separando estrictamente **causalidad contemporánea (`Tipo A`)** y **medición retrospectiva/latente (`Tipo B`)**:

### 2.1 Inventario Completo: Tier 0 (Ya en disco hoy) vs. Tier 1 (4 Descargas Abiertas Puntuales)

| Tier | Familia Propuesta (`PoliStateTensor`) | Canales Clave `(ch0, ch1, ...)` | Reloj | Rango Histórico Disponible | Clase `M4` | Estado Actual | Esfuerzo | Impacto Científico |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- | :---: | :---: |
| **T0** | `USA_EXEC_FATIGUE_ANNUAL` | `pres_party_sign` (`-1/+1`), `signed_wh_tenure_yr`, `is_second_term_plus` | `annual` | `1789–2025` (`<=1995`: `207a`) | **`Tipo A`** | **En disco hoy** (`Voteview` + `DPI`) | **Bajo** | **Crítico (Etapas 1/4/5, Q4)** |
| **T0** | `USA_MACRO_POLITY_ANNUAL` | `mood_ann_lr` (`50-Mood`), `pres_party_sign` / `signed_wh_tenure_yr` | `annual` | `1952–2024` (`<=1995`: **`44a`**) | `Tipo B` / `A` | **En disco hoy** (`Mood5224.xlsx`) | **Bajo** | **Crítico (`N=44 >= 28` WSINDy)** |
| **T0** | `USA_MOOD_QUARTERLY` | `mood_qtr_lr` (`50-Mood`), `exec_approval_qtr` / `pres_quarter_tenure` | `quarterly` | `1958Q4–2024Q4` (`<=1995`: **`149q`**) | `Tipo B` / `A` | **En disco hoy** (`Mood` solo; `+Gallup` T1) | **Bajo** | **Alto (`149` pts intra-mandato)** |
| **T0** | `USA_VOTE_COMPETITION_BIENNIAL` | `house_rep_seat_share`, `house_rep_vote_share` *(V-Party/Clerk)*, `divided_gov_flag` | `biennial` | `1900–2019` (`<=1995`: `48` elec.) | **`Tipo A`** | **Parcial en disco** (`vparty` + `HSall`) | **Bajo** | **Alto (`H1d` Tipo A en USA)** |
| **T0** | `USA_VOTEVIEW_MULTIBRANCH` | `federal_supply_dim1`, `senate_lr_center`, `house_dim2_center`, `dem_iqr_dim2` | `biennial` | `1857–2025` (`<=1995`: **`70` C**) | `Tipo B` | **En disco hoy** (`HSall_members.csv`) | **Bajo** | **Crítico (138 años pre-1995 + `dim2`)** |
| **T0** | `USA_PARTY_POLES_EXTREMES` | `dem_med_dim1`, `rep_med_dim1`, `dem_p10_dim1`, `rep_p90_dim1`, `nokken_poole` | `biennial` | `1857–2025` (`<=1995`: **`70` C**) | `Tipo B` | **En disco hoy** (`HSall_members.csv`) | **Bajo** | **Alto (Asimetría de polos Q5)** |
| **T1-P1** | `USA_EXEC_APPROVAL_POPVOTE` | `gallup_net_approval_qtr` (UCSB APP), `pres_popvote_margin_2p` (UCSB/ICPSR/MEDSL) | `annual` / `qtr` | `Vote: 1824–2024`; `Gallup: 1945–2025` | **`Tipo A`** | **Descarga abierta** (UCSB APP + ICPSR/MEDSL) | **Bajo-Medio** | **Crítico (Desgaste puro Tipo A + Termómetro)** |
| **T1-P2** | `USA_ANES_AFFECTIVE_IDEOL` | `affect_pol_in_minus_out` (`VCF0218/0224`), `lib_con_therm` (`VCF0211/0212`), `self_lr` (`VCF0803`), curvatura por bin | `biennial` | `1948–2024` (Termóm. `1964/1968+`) | **`Tipo A`** | **Descarga abierta** (electionstudies.org CDF) | **Medio** | **Crítico (Único test verdadero H1c/Q5 en electorado)** |
| **T1-P3** | `USA_GAL_TAN_VS_ECON` | `cap_econ_mood` vs `cap_cultural_mood` (`CAP`); `marpor_econ_lr` vs `marpor_galtan` (plataformas pres.) | `annual` / `4y` | `CAP: 1952–2020+`; `MARPOR: 1920/1948–2020` | `B` (`CAP`) / **`A` (`MARPOR`)** | **Descarga abierta** (`comparativeagendas.net`, API `MARPOR`) | **Medio** | **Alto (Rompe ceguera GAL-TAN en EE. UU.)** |
| **T1-P4** | `USA_CONG_RECORD_TEXT` | Índice de partidismo discursivo (*Gentzkow-Shapiro-Taddy*), rigidez léxica/entropía por partido (`Dem` vs `Rep`) | `biennial` | `1873–2016` (`C43–C114`) | **`Tipo A`** | **Descarga abierta** (`data.stanford.edu`) | **Medio-Alto** | **Muy Alto (Dogmatismo textual simétrico Q5 en 122a pre-1995)** |

### 2.2 Verificación de `Nokken-Poole` vs. `DW-NOMINATE` (ya en disco)
- Aunque `DW-NOMINATE` supone deriva lineal suave de carrera (`Tipo B` estricto), `HSall_members.csv` incluye **`nokken_poole_dim1` y `nokken_poole_dim2`**, que estiman cada Congreso **con votos de ese único bienio** fijando solo ejes globales. En `S1_DEV` (`1945–1995`), `center_dim1` y `center_np1` correlacionan al **`r = +0.9843` (`House`) y `r = +0.9685` (`Senate`)**, con volatilidad de primer paso casi idéntica (`std(Δ) = 0.0481` vs `0.0475` en House). Mantener ambos permite validar que las oscilaciones legislativas no son artefactos del modelo de carrera de Poole-Rosenthal.

---

## 3. Minería Forense del Disco Actual (`V-Dem` + `Codebook` + `V-Party`)

### 3.1 Qué hay (y qué no hay) dentro de `vdem.RData` (`28,092 × 4,618`) y `codebook.RData`
Inspección directa en `S1_DEV` (`1945–1995`, `6` países incl. `GBR`):

| Bloque `V-Dem` | Variables auditadas | Cobertura Global | `Flatline` mediano (`máx`) en `S1_DEV` | `GBR` no degenerado | Veredicto técnico |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Polarización social contemporánea** | `v2smpolsoc`, `v2smpolhate` | **`2000–2025`** | `N/A` (`0` obs en `S1_DEV`) | `False` | **No utilizable** en `S1_DEV` ni ciclos largos; solo análisis moderno en `Gate 3`. |
| **Ítems expertos individuales (cultura, deliberación, polarización)** | `v2clstown` (`92.7%`), `v2dlunivl` (`92.0%`), `v2cacamps` (`86.0%`), `v2dlreason` (`92.0%`), `v2dlcountr` (`92.7%`), `v2dlconslt` (`92.7%`), `v2clrelig` (`96.0%`), `v2caviol` (`75.1%`), `v2xpe_exlsocgr` (`77.0%`), `v2x_jucon` (`95.7%`), `v2xlg_legcon` (`86.0%`) | `1789/1900–2025` | **`70.0% – 98.0%`** (`USA` `v2clstown = 96.0%`) | Varios `False` | **Descartados para derivadas/EDOs.** Solo sirven como indicadores de nivel o régimen lento. *(Incluso `v2clstown` pre-1900 tiene `96%` flatline posguerra en USA).* |
| **Índices compuestos de *accountability* e institucionales** | `v2x_accountability` (`2.0%`), `v2x_horacc` (`3.1%`), `v2x_diagacc` (`5.2%`), `v2x_veracc` (`7.0%`), `v2x_partipdem` (`34.0%`), `v2x_egaldem` (`35.0%`), `v2x_libdem` (`38.0%`), `v2x_polyarchy` (`39.7%`), `v2x_delibdem` (`40.0%`), `v2x_gender` (`46.0%`) | `1789/1900–2025` | **`2.0% – 46.0%`** (`USA 2%–10%`) | **`True` (`6/6` países)** | **Único filón sano en `V-Dem`:** ideales para medir **erosión institucional** (eje vertical de `Q5` y sismógrafo estructural), especialmente `v2x_horacc` / `v2x_diagacc` / `v2x_libdem`. |
| **Índices *stock* acumulados** | `v2x_polyarchy_stock`, `v2x_libdem_stock`, `v2x_egaldem_stock` | `1790/1901–2025` | `0.0%` | `True` | **Prohibidos para cinemática:** son integrales con tasa de depreciación fija que imponen memoria exponencial artificial (*Slutsky-Yule*). |

### 3.2 Auditoría Estructural Nivel 1 de `VPARTY_ELECTION` (`48` países) y Chequeo `USA S1_DEV`
1. **Fenómeno de "dos velocidades" en `vparty.RData` (`11,898 × 384`):**
   - Las variables observacionales `Tipo A` (**`v2pavote`** `5,101` filas, **`v2paseatshare`** `5,542` filas en nuestros `48` países) arrancan en **`1900–2019`**, con **`46/48` países teniendo observaciones anteriores a `1970`** (`COL 1931+`, `ARG 1912+`, `CRI 1902+`, `USA 1900+`). Hoy ese tramo `1900–1969` se desperdicia porque `extract_vparty_long` filtra `v2pariglef`!
   - Las variables ideológicas y culturales de expertos (`v2pariglef`, `v2xpa_antiplural`, `v2xpa_popul`, `v2paculsup`, `v2parelig`, `v2paimmig`, `v2palgbt`, `v2paminor`, `v2paviol`) solo existen entre **`1970` y `2019`** (`min_year` global `1965`, `1970` en los 48 países) y **terminan en `2019`** (sin cubrir `2020–2026`).
2. **Balance `Gate 1 v1.1` en `RC` (`47` tramos totales, `30` países aceptados):**
   - `11` `ESPECTRAL` (`AUS, AUT, BEL, CAN, COL, DNK, FIN, ISL, NLD, SWE, USA`; mediana aceptados: `span = 45.85y`, `n = 14`).
   - `19` `PANEL` (incluye `ESP 1977–2019 n=14`, `DEU 1972–2017 n=13`, `GBR 1970–2019 n=13`, `CRI 1970–2018 n=13`).
   - `17` `RECHAZADO`: `100%` por `M1` (`Span < 25y` o `N < 10`) en democracias pos-1985/1990 cortadas por el techo `2019` (`CEE_7` excepto `LVA`/`POL`, más `BOL, BRA, CHL, HND, NIC, PAN, PER, PRY, SLV, URY`).
   - **Por qué `VPARTY_ELECTION` tiene `0` tensores en `S1_DEV` (`1945–1995`):** al cortar en `1995`, los `6` países solo acumulan `1970–1994` (`Span = 21.81y–24.01y < 25.0y`, con `n = 6..13`), reprobando `M1 PANEL`.
   - **Convergencia (`48` filas):** `26 CONVERGENT_VALIDATED` (`25` vs `vdem_annual` + `3` vía `DPI` menos solapes), `20 SINGLE_ELECTORAL_SOURCE` y `2 CONSTRUCT_FAILED` (`LUX -0.6771`, `GTM -0.6369`). Persiste el bug `[P0]` donde `HUN vparty_election` obtuvo `CONVERGENT_VALIDATED` vía `DPI` (`r=+0.5386`) pese a su inversión `-0.7155` con `vdem_annual`.
3. **Resolución partidista en `USA` (`S1_DEV 1970–1994`, `n=13`):** la ideología por partido de `V-Party` sufre también rigidez escalonada: `Dem v2paculsup` (supremacía cultural) está **`100%` congelado en `1.142` (`1` valor en `13` elecciones)** y `v2pariglef` cambia solo `3` veces (`Flatline = 75.0%` en ambos partidos); `v2xpa_popul` es más móvil (`33%–42%`). Sirve mejor para **cortes transversales de antipluralismo/cultura por partido (`H1c`)** que para derivadas temporales rápidas.

---

## 4. Protocolo Limpio de Ventanas Temporales (`Spec v1.2` Anti-*p-hacking*)

Para resolver la estrechez de `42–50` años (`~1.5` ciclos) en EE. UU. sin tocar ni contaminar el contraste ciego del siglo XXI, proponemos sustituir la mezcla actual dentro de `S3_ERA` (`< 1945` junto con `>= 1996`) por una **arquitectura de bóveda asimétrica en `Spec v1.2`**:

### 4.1 Desacoplar el Pasado Lejano de la Bóveda Contemporánea
1. **`S1_HIST_DEV` (`year_ref <= 1995` en países laboratorio como `USA`, con validación interna por bloques):**
   - Habilita **`1857–1995` en EE. UU.** (`70` Congresos en `Voteview`, `138` años, `R_ciclos >= 4.6` para `T = 25–30y`) e incluso **`1824/1828–1995`** para voto popular presidencial y fatiga ejecutiva (`42` elecciones presidenciales), multiplicando la potencia espectral de `<17%` a **`>85%`**.
   - **Control anti-*overfitting* interno:** calibrar en un sub-bloque interno (ej. `1857–1944`, `N=44` Congresos, o *rolling origin* dentro de `<= 1995`) y validar antes de `Gate 3` en el otro (`1945–1995`, donde vive el termostato de Stimson `1952–1995`), **sin mirar jamás `>= 1996`**.
2. **`S3_MODERN_HOLDOUT` (`1996–2026` en los `48` países) — Bóveda Sagrada Intocable:**
   - Mantiene **`100%` ciegos los últimos `30` años (`1996–2026`)**, garantizando validez genuina *out-of-sample* para **Q1** (giro reciente a la derecha), **Q2** (sincronización digital), **Q3** (`ESP` vs `COL` modernas) y **Q4** (aceleración en el siglo XXI).
3. **Regla de Oro para evaluar `S3_MODERN_HOLDOUT` en `Gate 3` (Sin Amputar la Órbita):**
   - **Nunca** evaluar `1996–2026` como un segmento aislado de `30` años (un único ciclo no permite estimar `T` ni `Re(λ)`). En `Gate 3`, una vez congelado `PREREGISTRO_v1.2.sha256`, se evalúa la **continuación de la trayectoria completa `[t_0..2026]`** en tres pruebas ciegas pre-especificadas: (i) **predicción de fase fuera de muestra** de la EDO congelada pre-1995 sobre `1996–2026`; (ii) **contraste de deriva de periodo `WWZ` (`pre-1995` vs `1996–2026`)** para **Q4**; y (iii) **sismógrafo *walk-forward* `Tipo A`** sobre quiebres `>= 1996`.

### 4.2 Tres Ajustes Imprescindibles a `Gate 2` antes de `PREREGISTRO_v1.2`
1. **Alinear horizonte `GLS ↔ WSINDy`:** no exigir `Period_GLS ≈ Period_ODE` cuando `Period_ODE > Span / gls_min_cycles_in_span`; o bajar `gls_min_cycles_in_span` de `1.75` a `1.35` en series `>= 42y` con `N >= 40` (como `Mood Annual n=44`) o trabajar en `S1_HIST_DEV >= 90` años (`N=70`).
2. **Redefinir `H1c` al nivel correcto:** sustituir la regresión `P vs I_chamber_mean` por pruebas **intra-distribución / partidistas** (curvatura de termómetro afectivo sobre escala `1..7` en `ANES`, o curvatura `antipluralismo/dogmatismo` vs `extremismo` en polos partidistas).
3. **Añadir oráculo nulo `N9_STEP_IRT` en `Gate 2A`:** simular series escalonadas `AR(1)` con `85%` de *flatline* para blindar `Kuramoto Hilbert` y el spline contra falsos positivos de fase sincronizada (`R_geom = 0.762` vs `WWZ = 0.479`).

---

## 5. Matriz Maestra: Etapas y Preguntas del Manifiesto ↔ Variables EE. UU.

| Pregunta / Etapa de `Manifiesto.md` | Par Conjugado / Tensor Multivariado en EE. UU. | Clase Causal | Prueba Matemática Exacta (Pre-registrada) |
| :--- | :--- | :---: | :--- |
| **Etapas 1–2** (*Hegemonía, agotamiento y atracción por lo ausente*) | `(signed_wh_tenure_yr, d(50 - Mood)/dt)` + `(Gallup Net Approval, SignedTenure)` | `Tipo A` / `B` | Correlación con rezago (`CCF -4..-1`), pendiente de desgaste intra-mandato (`d(Approval)/dt < 0` tras año 2) y giro contrario de `Mood` con `lag 1–4a`. |
| **Etapas 3–5** (*Fractura, cambio de hegemonía y reversión cíclica*) | **`(Mood Annual/Qtr, Federal_Supply_dim1)`** y par causal puro **`(Gallup_Approval + SignedTenure, Pres_PopVote_Margin)`** | `B+B` y **`Tipo A` puro** | Órbita 2D con quiralidad `L_z > 0` (`p < 0.05` vs `IAAFT`/OU), recuperación `WSINDy/E-SINDy` de ciclo amortiguado/Hopf sobre `n >= 44` (`Annual`) y `n >= 70` (`1857+`). |
| **Q1** (*¿Ruptura inédita o restauración cíclica?*) | Modelo congelado pre-1995 en `(Voteview 1857–1995)` y `(Mood + Gallup + PopVote 1952–1995)` proyectado sobre `1996–2025` | `Tipo A` (previsión) + `Tipo B` (fase) | Error de fase y distancia al atractor orbital `pre-1995`: contrastar si `2016–2025` cae dentro del ciclo límite/banda de desgaste o exhibe innovación fuera del atractor (`p < 0.05`). |
| **Q2** (*¿Acoplamiento de fase entre democracias?*) | En Etapa 2: Kuramoto **`WWZ` + Hilbert** sobre pares de flujo real (**`USA CAP/Stimson Mood` ↔ `GBR British Policy Mood` ↔ `DEU/ESP/SWE/NLD` `MARPOR` + `ParlSpeech`**), prohibiendo usar `VDEM_IDEOL` escalonado como única prueba. | `Tipo B` / `A` | `R_WWZ(t)` pre-1995 vs `1996–2025` contra `N7_COMMON_DRIVER` (shocks macro WDI/Maddison enmascarados) y `N9_STEP_IRT`. |
| **Q4** (*¿Aceleración del periodo $T$ en el siglo XXI?*) | `USA_VOTEVIEW_MULTIBRANCH` (`1857–2025`), `Pres_PopVote` (`1828–2024`), `Gallup_Qtr` (`1945–2025`) y `Mood_Qtr` (`1958Q4–2024Q4`) | `Tipo A` / `B` | Deriva temporal de frecuencia instantánea `WWZ` + **tiempo medio entre alternancias presidenciales / duración de coalición (`hazard rate` `Tipo A`)** pre-1995 vs `1996–2025`. |
| **Q5 & Corolario §4** (*¿Similitud geométrica y patología de extremos?*) | 1) **`ANES`**: `Affective Polarization (in - out)` vs `VCF0803 (1..7)`<br>2) **`Congressional Record`**: partidismo/dogmatismo discursivo vs `|Voteview dim1|`<br>3) **`V-Party` / `V-Dem`**: `v2xpa_antiplural` vs `|v2pariglef|` + `v2x_horacc`/`v2x_libdem` | **`Tipo A`** (`ANES`, `Texto`) / `B` | Test `Lind-Mehlum` de curvatura en U ($\partial^2 H / \partial I^2 > 0$, vértice dentro del soporte interior) y **índice de asimetría izquierda vs derecha** (`|dH/dI|_-` vs `|dH/dI|_+`). |

---

## 6. Plantilla Estándar "4-Channel National Kit" y Hoja de Ruta País por País (Etapa 2)

Una vez validado el ecosistema en EE. UU., replicaremos en cada país prioritario un **Kit Nacional de 4 Relojes Estandarizados** (eliminando la dependencia de las escaleras de `V-Dem`):
1. **A1 — Reloj Ejecutivo y Desgaste en el Poder (`Tipo A` puro):** partido/orientación del Ejecutivo, días/años continuos en el poder del mismo bloque y margen de voto popular (`ParlGov view_cabinet` + registros electorales).
2. **A2 — Demanda Ciudadana (`Mood` / Encuestas):** serie continua de ánimo político o autoubicación ideológica (`1–10` / `liberal-conservador`) + polarización afectiva.
3. **A3 — Oferta Programática y Discursiva de Élite (`Tipo A`):** `MARPOR/MPDS` (`econ` vs `GAL-TAN`, con `SE` de Benoit-Laver-Mikhaylov) + polarización/rigidez textual parlamentaria (`ParlSpeech V2` / diarios de sesiones).
4. **A4 — Competición e Integridad Institucional:** `ParlGov` (`ENP`, `Top2`, volatilidad de Pedersen) + índices `V-Dem` de baja meseta (`v2x_horacc`, `v2x_libdem`, `2%–38%` flatline) para erosión institucional.

### 6.1 Aplicación Concreta a los Primeros Países Objetivo
- **Reino Unido (`GBR` — Prioridad 1 dentro de `S1_DEV`, hoy huérfano de ideología en `Gate 1`):**
  - *A1:* `ParlGov view_cabinet` (`1945+`, ya en disco) + margen bipartidista `v2pavote` (`V-Party` desde `1900`).
  - *A2:* **British Policy Mood** (*Bartle, Dellepiane-Avellaneda & Stimson*, `BJPS 2011`, serie anual desde **`1950`**, análogo directo al de Stimson USA).
  - *A3:* **`MARPOR/MPDS`** (`GBR` desde `1945`, rompe `ELECTORAL_PEER = 0`) + **`ParlSpeech V2` (*House of Commons*, `1988–2019`)** / *Hansard* histórico (*TheyWorkForYou*/archivo abierto parlamentario).
- **Europa Continental de `S1_DEV` (`DEU, SWE, NLD`):**
  - *A1–A4:* cruzar `ParlGov view_cabinet` (ya en disco, `step_hold` para duración en gobierno) + **`MARPOR/MPDS`** (reemplaza las mesetas del `82%–91%` de `VDEM_IDEOL`) + **`ParlSpeech V2`** (*Bundestag `1991+`*, *Riksdag `1993+`*, *Tweede Kamer `1994+`*) + `European Social Survey` / barómetros nacionales para A2.
- **España (`ESP` — Prioridad 1 de Etapa 2 en bóveda `S2_OOS`, Pregunta 3):**
  - *A1:* `ParlGov` + calendario presidencial/gobierno desde **`1977`** (PSOE/PP/coalición + duración acumulada).
  - *A2:* **Series Históricas del Centro de Investigaciones Sociológicas (`CIS`)**: autoubicación ideológica `1–10` de forma continuada **desde julio de `1985`** (Barómetros mensuales/trimestrales de altísima resolución, `N > 400` mensual), más pregunta de polarización/confianza institucional.
  - *A3:* **`MARPOR/MPDS` (`1977+`)** + **`ParlSpeech V2` (*Congreso de los Diputados*, `1989–2019`)** y votaciones nominales del Congreso (`Tipo A`, equivalente al `Voteview` español).
- **Colombia (`COL` — Prioridad 2 de Etapa 2 en bóveda `S2_OOS`, Pregunta 3):**
  - *A1 & Competición Electoral:* **Base de Datos Electoral Histórica del CEDE (Universidad de los Andes) / Registraduría Nacional**, con cobertura municipal/nacional **desde `1958` hasta la actualidad** (Presidencia 1.ª/2.ª vuelta, Senado y Cámara —resuelve la escasez de `ParlGov = 0` en Latinoamérica y añade margen ejecutivo `Tipo A`).
  - *A2:* **LAPOP Barómetro de las Américas** (`Colombia` `2004+`) + **Latinobarómetro** (`1995+`, autoubicación `0–10` y confianza institucional), documentando la sensibilidad obligatoria **`RC` (`1959+`, incluye Frente Nacional) vs `R2` (`1991+`)**.
  - *A3:* **`V-Party` (`1970–2018`, ya en disco como `ESPECTRAL`)** + **`CHES-LA 2020`** + actas/discursos legislativos históricos (*Congreso Visible* / Diario del Congreso) y `MARPOR/MPDS` cuando amplíe cobertura andina.

### 6.2 Hoja de Ruta Priorizada (Impacto Científico vs. Esfuerzo Técnico)

| Fase | Acción Concreta | Prerrequisito | Entregable / Desbloqueo |
| :---: | :--- | :--- | :--- |
| **Fase 1A — Hoy (Solo Archivos Locales)** | Extraer `USA_EXEC_FATIGUE_ANNUAL`, `USA_MACRO_POLITY_ANNUAL` (`n=44`), `USA_MOOD_QUARTERLY` (`n=149`), `USA_VOTEVIEW_MULTIBRANCH` (`1857–1995`, `dim1+dim2+poles+Nokken-Poole`) y `USA_VOTE_COMPETITION` (`v2pavote 1900+`); corregir los 2 `[P0]` (`HUN DPI override` y `quality.py:328`). | Ninguno (`0` descargas) | Resuelve sub-umbral `n < 28` de `WSINDy`, dobla quiralidad USA (`+11.9 L_z`), recupera `70` Congresos (`1857–1995`) y habilita asimetría derecha/izquierda. |
| **Fase 1B — Descargas Abiertas EE. UU. (1–3 días)** | 1) UCSB `Gallup Approval` + `Presidential Popular Vote`;<br>2) `ANES CDF (1948–2024)` (`VCF0803` + termómetros afectivos);<br>3) `CAP Policy Mood` (Econ vs Cultural) + API `MARPOR/MPDS`;<br>4) `Gentzkow-Shapiro-Taddy Congressional Record`. | Clave gratuita `MARPOR` + scripts abiertos | Desbloquea `Tipo A` predictivo puro, verdadero test `H1c/Q5` afectivo-discursivo y separación `Económico vs GAL-TAN`. |
| **Fase 1C — Cierre `Spec v1.2` y `Gate 2 v1.2`** | Emitir `DATA_QUALITY_SPEC v1.2` con partición `S1_HIST_DEV (<=1995)` / `S3_MODERN_HOLDOUT (1996–2026)`; añadir `N9_STEP_IRT`, `H1c` a nivel polo/electorado y regla `GLS/WSINDy`; sellar **`PREREGISTRO_v1.2.json`**. | Validación en `USA Gold-Standard Lab` | Prueba científica ciega y potente (`>85%`) de las 5 Preguntas del Manifiesto sin *p-hacking*. |
| **Fase 2 — Repoblado País por País** | Ejecutar *Kit de 4 Relojes*: **1. `GBR`** (`British Mood` + `MARPOR` + `ParlSpeech`) → **2. `DEU/SWE/NLD`** (`MARPOR` + `ParlSpeech` + `ParlGov cabinets`) → **3. `ESP`** (`CIS 1985+` + `Congreso` + `MARPOR`) → **4. `COL`** (`CEDE 1958+` + `LAPOP/Latinobarómetro`). | Arquitectura validada en EE. UU. | Base comparada multinacional de calidad publicable, libre de mesetas artificiales `VDEM_IDEOL`. |
