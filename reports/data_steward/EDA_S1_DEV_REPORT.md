# EDA Visual y Diagnóstico Cuantitativo Nivel 2 — `S1_DEV` (`1945–1995`)

> **Guardarraíl anti-contaminación:** Los `16` tensores de `S1_DEV` (`{USA, GBR, CRI, SWE, NLD, DEU}` en `1945–1995`) fueron cargados exclusivamente mediante [`load_for_gate("G2")`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/core/splits.py#L188-L298) sobre `splits_manifest.json` (`gate1_splits_v1.1`, `SHA-256`: `376d21503e5c4fe1...`). `0` lecturas a `S2_OOS`, `S3_ERA` ni agregados.  
> **Fuente única de cifras:** [eda_s1_dev_v1_1.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/eda_s1_dev_v1_1.json) generado por [run_eda_s1_dev.py](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_eda_s1_dev.py).

---

## 1. Mapa Visual y Cobertura Real en `S1_DEV` (`16` Tensores)

- **Distribución por veredicto:** `14` `ESPECTRAL` y `2` `PANEL` (`DEU_PARLGOV_COMPETITION_S1DEV_S2` con `N=13 < 14` y `USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1` con `span=42.0 < 45.0`).
- **Cobertura ideológica efectiva:** `5/6` países tienen canal ideológico primario (`USA, CRI, SWE, NLD, DEU`); `GBR` solo cuenta con `PARLGOV_COMPETITION` (por varianza nula de `v2cacamps` en `1945–1995`).
- **Figuras vectoriales generadas:**
  1. [Fig. 1 — Termostato EE. UU. y Voteview](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/figures/fig1_usa_thermostat_and_voteview.svg)
  2. [Fig. 2 — Mesetas VDEM_IDEOL y Ruptura de Derivadas](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/figures/fig2_vdem_ideol_plateaus_and_derivatives.svg)
  3. [Fig. 3 — Flujo Tipo A (ParlGov) vs. Stock IRT y Descompresión M6 Logit](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/figures/fig3_s1_dev_stock_vs_flow_and_parlgov.svg)
  4. [Fig. 4 — Matriz Diagnóstica Completa de los 16 Tensores S1_DEV](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/figures/fig4_s1_dev_16tensors_diagnostic_matrix.svg)

---

## 2. Foco 1 — Anatomía del Termostato de EE. UU. (`1945–1995`)

En [fig1_usa_thermostat_and_voteview.svg](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/figures/fig1_usa_thermostat_and_voteview.svg), la señal acoplada ciudadano–élite (`USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1`, Congresos `83..104`, `1953–1995`, `n=22`) exhibe una dinámica termostática genuina de **retroalimentación negativa con retardo**, sin ningún artefacto de escalonamiento (`Flatline = 0.0%`, `22/22` valores únicos en ambos canales):

1. **Ortogonalidad instantánea pero fuerte reacción termostática con rezago (`CCF(k)`):**
   - A rezago cero (`k = 0`): `r(Mood_t, House_t) = +0.0769`.
   - Cuando la Cámara (`House`) se mueve hacia un polo, la demanda ciudadana (`50 − Mood`) reacciona en dirección opuesta entre **`4` y `8` años después**: `k = -1` (`-2a`): `r = -0.3002`; **`k = -2` (`-4a`): `r = -0.5600`**; **`k = -3` (`-6a`): `r = -0.5613`**; `k = -4` (`-8a`): `r = -0.5356`.
   - En sentido inverso (`k > 0`, `Mood` liderando a `House`), el acoplamiento es positivo y moderado (`r = +0.1028` a `+2a`, `+0.1866` a `+4a`, `+0.2435` a `+8a`).
2. **Circulación en espacio de fases 2D (`z_mood, z_house`):**
   - La trayectoria recorre una órbita antihoraria dominante (**`Counter-clockwise (+L_z)`**): `ΣL_z = +7.3993`, media por paso `+0.3523`, área signada `+3.6997`, con **`66.7%` (`14/21`) de pasos con `L_z > 0`**.
   - Secuencia histórica verificada: inicio conservador en Cámara `C83 (1953, House z=+1.79)` → giro liberal del público `C86–C87 (1959–1961, z=-1.64 a -1.92)` → Cámara de la Gran Sociedad `C89 (1965, House z=-1.67)` → reacción conservadora del público `C91–C96 (1969–1979, z=+1.14 a +1.84)` → giro conservador de la era Reagan `C97 (1981, House z=+0.69)` → retorno liberal del público `C101–C102 (1989–1991, z=-0.79 a -0.83)` → Revolución Republicana `C104 (1995, House z=+2.30)` tras el nuevo viraje ciudadano (`1993–1995, z=+0.38 a +0.57`).
3. **Banco `Voteview` (`1945–1995`, `n=26`):** `house_lr_center` (`SNR = +16.33 dB`, `range/mean_se = 27.63x`) muestra excelente convergencia con `USA_VDEM_IDEOL` en los `26` años comunes (`r = +0.7045` contra `vdem_econ_lr`, y `r = +0.5606` entre `house_polarization` y `v2cacamps`), mientras `Mood` vs `vdem_econ_lr` mantiene signo negativo (`r = -0.3560`, `n=22`).

---

## 3. Foco 2 — ¿Rompen derivadas las mesetas de `VDEM_IDEOL`?

**Veredicto directo: SÍ para diferencias finitas puntuales (`dx/dt`) y regresión polinomial local ordinaria; y la forma débil (`WSINDy` $C^2$) reduce drásticamente el colapso de curtosis, pero NO crea información donde el *stock* IRT solo cambió `4–9` veces en `50` años.**

La evidencia comparativa sobre todos los canales direccionales de `S1_DEV` ([fig2_vdem_ideol_plateaus_and_derivatives.svg](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/figures/fig2_vdem_ideol_plateaus_and_derivatives.svg) y [fig4_s1_dev_16tensors_diagnostic_matrix.svg](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/figures/fig4_s1_dev_16tensors_diagnostic_matrix.svg)) es contundente:

| Serie (`S1_DEV`) | Canal | `N_obs` | Únicos | `Flatline %` (Meseta máx) | Saltos `!= 0` | `Central=0 %` | `Top-3 E%` (`dx/dt`) | Kurtosis (`dx/dt → W5`) | `W5=0 %` | `Range / SE` |
| :--- | :--- | ---: | ---: | :---: | ---: | ---: | ---: | :---: | ---: | ---: |
| `CRI_VDEM_IDEOL` | `vdem_econ_lr` | 46 | 5 | `91.1%` (`29.0a`) | 4 | `81.8%` | `90.4%` | `10.33 → -1.05` | `58.3%` | `1.66x` |
| `DEU_VDEM_IDEOL` | `vdem_econ_lr` | 47 | 5 | `91.3%` (`25.0a`) | 4 | `86.7%` | `99.2%` | `21.23 → 12.78` | `70.3%` | `1.36x` |
| `NLD_VDEM_IDEOL` | `vdem_econ_lr` | 50 | 6 | `89.8%` (`21.0a`) | 5 | `83.3%` | `97.7%` | `33.65 → 1.86` | `45.0%` | `3.55x` |
| `SWE_VDEM_IDEOL` | `vdem_econ_lr` | 51 | 10 | `82.0%` (`10.0a`) | 9 | `65.3%` | `80.0%` | `10.97 → -0.81` | `19.5%` | `2.81x` |
| `USA_VDEM_IDEOL` | `vdem_econ_lr` | 51 | 6 | `90.0%` (`14.0a`) | 5 | `81.6%` | `93.3%` | `17.68 → 0.40` | `39.0%` | `0.98x` |
| `CRI_VDEM_IDEOL` | `v2cacamps` | 46 | 6 | `88.9%` (`16.0a`) | 5 | `79.6%` | `93.4%` | `16.22 → 0.66` | `30.6%` | `4.40x` |
| `DEU_VDEM_IDEOL` | `v2cacamps` | 47 | 12 | `76.1%` (`10.0a`) | 11 | `55.6%` | `89.0%` | `24.48 → 0.36` | `5.4%` | `3.61x` |
| `NLD_VDEM_IDEOL` | `v2cacamps` | 50 | 6 | `89.8%` (`13.0a`) | 5 | `79.2%` | `94.8%` | `12.07 → -0.12` | `27.5%` | `2.65x` |
| `SWE_VDEM_IDEOL` | `v2cacamps` | 51 | 8 | `86.0%` (`16.0a`) | 7 | `75.5%` | `82.6%` | `20.44 → 6.48` | `34.2%` | `1.72x` |
| `USA_VDEM_IDEOL` | `v2cacamps` | 51 | 22 | `58.0%` (`7.0a`) | 21 | `36.7%` | `49.6%` | `3.34 → -0.71` | `0.0%` | `2.60x` |
| **`USA_VOTEVIEW`** | `house_lr_center` | **26** | **26** | **`0.0%`** (`0.0a`) | **25** | **`0.0%`** | **`53.5%`** | **`1.02 → -0.34`** | **`0.0%`** | **`27.63x`** |
| **`USA_THERMOSTAT`** | `stimson_mood_lr` | **22** | **22** | **`0.0%`** (`0.0a`) | **21** | **`0.0%`** | **`54.6%`** | **`-0.23 → -1.27`** | **`0.0%`** | `N/A` |

### Cuatro mecanismos concretos por los que las mesetas de `VDEM_IDEOL` rompen derivadas
1. **Colapso de diferencias finitas (`65%–87%` de derivadas centrales nulas):** En `vdem_econ_lr`, entre `4` (`CRI`, `DEU`) y `9` (`SWE`) transiciones anuales concentran entre el **`80.0%` (`SWE`) y el `99.2%` (`DEU`)** de toda la energía cuadrática de `dx/dt`. En `NLD`, un único año concentra el **`88.2%`** de $\sum (dx/dt)^2$. Esto dispara excesos de curtosis de **`10.3` a `33.7`** (frente a `1.02` en `Voteview` y `-0.23` en `Stimson Mood`).
2. **Mesetas mayores que la ventana de prueba `WSINDy`:** Con un kernel compacto $C^2$ de semiancho `W = 5` años (soporte total `10` años), la forma débil limpia drásticamente la curtosis en `USA` (`17.68 → 0.40`), `NLD` (`33.65 → 1.86`) y `SWE` (`10.97 → -0.81`). **Sin embargo**, como las mesetas máximas duran **`10` a `29` años** (`CRI = 29a`, `DEU = 25a`, `NLD = 21a`, `USA = 14a`), entre **`19.5%` (`SWE`) y `70.3%` (`DEU`)** de los propios centros `W=5` siguen teniendo derivada débil **exactamente `0.0`**, y en `DEU` la curtosis débil permanece extrema (`12.78` en `W5`; `9.44` incluso en `W7`) con el `95.3%` de energía débil en 3 puntos.
3. **Resolución por debajo de la incertidumbre `_sd`:** En los `5` países, la mediana del salto no nulo de `vdem_econ_lr` oscila entre **`0.255` (`USA`) y `0.661` (`NLD`) desviaciones estándar posteriores** (`mean_se`), y el rango completo de `50` años en `USA` (`0.984x`) y `DEU` (`1.363x`) es del orden de `1` sola barra `se_t`, frente a **`27.63x`** en `Voteview House`.
4. **Saltos desacoplados de shocks exógenos:** Fuera de `USA` (`40%` en `econ_lr`, `38.1%` en `v2cacamps`) y `CRI` (`50%` en `econ_lr`), en `DEU` (`0/4`), `NLD` (`0/5`) y `SWE` (`0/9`) ninguno de los saltos de `vdem_econ_lr` coincide con `exog_shock_flag` (`±1` año).

---

## 4. Anatomía de `PARLGOV_COMPETITION`, `VDEM_INST` y Descompresión `M6`

- **`PARLGOV_COMPETITION` (`Tipo A`, `DEU, GBR, NLD, SWE`, [fig3_s1_dev_stock_vs_flow_and_parlgov.svg](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/figures/fig3_s1_dev_stock_vs_flow_and_parlgov.svg) panel A):** `Flatline = 0.0%` en los `4` países (`100%` de elecciones con valores únicos); en `GBR`, `7/13` cambios (`53.8%`) caen dentro de `±1` año de `exog_shock_flag`. Como límite muestral, `DEU` queda en `PANEL` (`N = 13 < 14`, `N_eff_raw = 1.898`).
- **`VDEM_INST` (`v2x_polyarchy` + `v2cacamps`):** `v2x_polyarchy` es mucho más continuo que `vdem_econ_lr` (`USA Flatline = 6.0%`, `44` valores únicos; `NLD 38.8%`; `CRI 40.0%`; `DEU 41.3%`), excepto en `SWE` (`58.0%`, `top1_energy = 75.0%`), donde además **`Boundary_Mass = 41.18%`** activa `M6 Smithson-Verkuilen logit`, expandiendo el rango `[0.691, 0.913]` en `1.340` unidades logit (`fig3` panel C).

---

## 5. Recomendaciones para `Gate 2` y *Feature Engineering*

1. **Separar el rol de las familias en `Gate 2` (cero *WSINDy* ciego sobre escaleras):**
   - **Prohibido** aplicar diferencias finitas puntuales sobre `VDEM_IDEOL`. Incluso en forma débil (`WSINDy`), la matriz de diseño sobre `VDEM_IDEOL` tendrá `4–9` saltos reales y `N_eff_raw ∈ [1.61, 4.22]`: úsese `VDEM_IDEOL` como **medida de régimen/nivel lento o validación de largo plazo**, y calíbrense derivadas/EDOs principalmente sobre las series de flujo suave (**`USA_VOTEVIEW_HOUSE`**, **`USA_THERMOSTAT_BIENNIAL`**, **`PARLGOV_COMPETITION`**) y, al incorporarse, **`MARPOR / MPDS`** (`Tipo A`).
   - En forma débil sobre series con mesetas largas (`10–29` años), un ancho `W >= 6–8` años suaviza la curtosis pero colapsa `N_eff` efectivo en ventanas de `45–50` años; esto refuerza por qué `Gate 2` necesita **oráculos sintéticos con escalonamiento realista + doble ruido (`GSJS` vs `mean(se²)`)**.
2. **Prioridades de *Feature Engineering* (`S1_DEV` para `v1.2`):**
   - **Ingresar `MARPOR / MPDS` (`Tipo A`):** único reemplazo de flujo real con `Flatline ≈ 0%` y error muestral `BLM` para `DEU, GBR, NLD, SWE, CRI` (recupera a `GBR` en `S1_DEV`).
   - **Descomposición multidimensional (`GAL-TAN` vs Económico) y brecha Élite–Gobierno–Electorado:** en `USA`, explorar `DW-NOMINATE dim2` junto a `dim1` y cruzar `ParlGov` (`view_cabinet`) + `DPI` (`gov1rlc`, `opp1rlc`, `polariz`) en `S1_DEV` para medir el desfase entre **posición del gobierno** y **competencia electoral**.
