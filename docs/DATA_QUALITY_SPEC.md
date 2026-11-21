# Especificación de Calidad de Datos, Causalidad y Compuertas Experimentales (`v1.2`)

> **Estado:** Especificación normativa **congelada** (`v1.2`, actualización pre-`Gate 2 v1.2` para `USA Gold-Standard Lab`, partición `P1 = Opción B`, reloj `quarterly`, acumuladores deterministas ZOH vs. contadores `sawtooth`, clases causales mixtas, deduplicación `Voteview` y cierre de defectos `[P0]`), sellada criptográficamente en `docs/DATA_QUALITY_SPEC_v1.2.sha256` (versiones históricas `v1.0` y `v1.1` preservadas intactas en `docs/spec_history/`).  
> **Regla de modificación:** Cualquier cambio posterior exige emitir una versión `v1.3+` con justificación documental en el registro de cambios (§6) antes de regenerar artefactos canónicos. Las adiciones llevan **`[v1.0]`**, **`[v1.1]`** y **`[v1.2]`**.  
> **Propósito:** Establecer un contrato matemático, causal y auditable que normalice fuentes políticas heterogéneas sin fabricar ciclos artificiales, fugas de futuro (*look-ahead bias*), sesgos de composición ni falsos grados de libertad.

---

## 1. El Problema Físico de los Datos Políticos

A diferencia de los mercados líquidos (`OHLCV` uniforme, miles de observaciones diarias y ruido casi blanco en retornos), las series históricas políticas e ideológicas presentan seis trampas estructurales que destruirían cualquier análisis cinemático si no se controlan antes de modelar:

1. **Relojes incompatibles y muestreo irregular:** coexistencia de series trimestrales (`dt = 0.25`), anuales (`dt = 1`), bienales (`dt = 2`) y electorales irregulares (`dt ∈ [1.5, 6.0]` años).
2. **Relleno silencioso (*step-function / forward-fill*):** bases anuales que repiten exactamente el mismo valor del gobierno o parlamento durante 4 años hasta la siguiente elección, falseando derivadas (`dx/dt = 0`) e inflando el tamaño muestral.
3. **Discontinuidades de régimen y autocracias de fachada:** guerras civiles, dictaduras intermedias, cierres parlamentarios o elecciones sin competencia real donde el espacio político democrático deja de operar aunque existan comicios nominales.
4. **Contaminación retrospectiva (*look-ahead* de codificación):** índices estimados mediante modelos globales (ej. IRT bayesiano a historia completa) donde el valor asignado a `1930` utiliza información de `1940`.
5. **Compresión de frontera (escalas acotadas):** índices encerrados en `[0, 1]` o `[-1, +1]` donde acercarse al borde frena mecánicamente la velocidad, imitando una fuerza restauradora inexistente.
6. **`[v1.0 / v1.2]` Deriva intrapartidista congelada, realineamientos seculares y sesgo de composición agregada:** bases que asignan una posición fija de por vida a cada partido, polaridades partidistas invertidas antes de realineamientos históricos (ej. `Dem/Rep` antes del *New Deal* de `1933`) e índices regionales donde la entrada de nuevas democracias fabrica giros aparentes.

---

## 2. Las 6 Métricas Cuantitativas de Calidad (`M1`–`M6`)

Toda serie candidata `(país, familia, fuente)` será auditada automáticamente mediante seis métricas objetivas calculadas **por tramo continuo (*spell*)**:

### `M1` — Longitud Efectiva y Resolución Orbital (`N_obs`, `Span_yr`, `R_ciclos`) `[v1.0 / v1.2]`
Evalúa si el tramo contiene suficiente historia genuina para distinguir una oscilación real de una simple deriva lineal o cuadrática.
- **`N_obs`**: conteo de observaciones genuinas tras aplicar las reglas de pureza observacional (`M3`).
- **`Span_yr`**: duración temporal exacta del tramo en años (`t_end - t_start`).
- **`R_ciclos = Span_yr / T_ref`**: número de períodos de referencia observables (`T_ref = 25.0` años).
- **`[v1.0 / v1.2]` Criterios de aceptación diferenciados por reloj (`annual`, `biennial`, `electoral`, `quarterly`):**
  - *Nivel `ESPECTRAL` (Ciclo Completo):* `Span_yr >= 45.0` años (`R_ciclos >= 1.8`) **y** (`N_obs >= 120` en reloj `quarterly` | `N_obs >= 45` en reloj `annual` | `N_obs >= 14` en reloj `biennial` o `electoral`).
  - *Nivel `PANEL` (Retrato de Fase Local / Dinámica Intra-Mandato):* `Span_yr >= 25.0` años **y** (`N_obs >= 40` en reloj `quarterly` | `N_obs >= 10` en reloj `annual`, `biennial` o `electoral`), siempre que el panel agregado supere `sum(N_obs) >= 400`.
  - Todo tramo por debajo de `PANEL` se etiqueta `RECHAZADO` y queda excluido del modelado dinámico.

### `M2` — Regularidad Temporal y Brechas (`CV_dt`, `Max_Gap_yr`) `[v1.0 / v1.2]`
Caracteriza la geometría del reloj de muestreo sobre las diferencias `Δt_i = t_i - t_{i-1}` (en años exactos `float64`).
- **`CV_dt = std(Δt) / mean(Δt)`**: coeficiente de variación del paso temporal.
- **`Max_Gap_yr = max(Δt_i)`**: mayor silencio observacional dentro de un mismo *spell*.
- **Reglas operativas:**
  - Si `CV_dt < 0.05`: **Malla Uniforme** (apta para `rFFT` con ventana de Hann, diferencias equidistantes y *surrogates* `IAAFT`).
  - Si `CV_dt >= 0.05`: **Malla Irregular / Electoral** (prohibido usar `rFFT` directa o `IAAFT` equiespaciado; exige periodograma de **Lomb-Scargle**, splines continuos sobre `t_years` exacto, cuadratura **Weak-SINDy** ponderada por `Δt` y nulos continuos).
  - **`[v1.0 / v1.2]` Límites máximos de brecha (`Gap_Limit`) por reloj:** **`1.0` año** en series trimestrales (`quarterly`), **`3.0` años** en series anuales (`annual`), **`6.0` años** en series bienales legislativas (`biennial`) y **`8.0` años** en series electorales irregulares (`electoral`). Si `Δt_i > Gap_Limit`, **se prohíbe puentear la brecha** y la serie se divide obligatoriamente en *spells* independientes (ej. brecha `1943Q4–1945Q2` en `Gallup` o `GBR 1935–1945`).

### `M3` — Pureza Observacional, Mesetas Genuinas y Exención de Contadores (`Flatline_Ratio`) `[v1.0 / v1.2]`
Distingue entre interpolaciones previas, arrastre administrativo (`LOCF`), estabilidad sustantiva real y contadores constitucionales deterministas.
- **`Flatline_Ratio` por canal (`c_d`) y conjunto (`joint`)**: fracción de pasos consecutivos con `|x_{i,d} - x_{i-1,d}| <= 1e-12`.
- **`Linear_Artifact_Ratio`**: fracción de ternas consecutivas colineales no planas `|(x_{i+1} - x_i)/(t_{i+1} - t_i) - (x_i - x_{i-1})/(t_i - t_{i-1})| <= 1e-10`.
- **`[v1.0 / v1.2]` Criterio de aceptación, colapso selectivo y exención de contadores deterministas:**
  - En canales observacionales ordinarios (`deterministic_counter = False`), si `Linear_Artifact_Ratio > 0.05`, se rechaza el tramo.
  - **`[v1.2]` Contadores deterministas en diente de sierra (`deterministic_counter = True`, ej. `incumbent_wh_tenure_yr`, `exec_signed_tenure_sawtooth`):** crecen linealmente con el calendario dentro de cada racha de partido y se reinician al alternar la Casa Blanca. Quedan exentos del umbral `Linear_Artifact_Ratio <= 0.05` en `M3`, **pero deben fijar obligatoriamente `wsindy_derivative_allowed = False`** en `metadata_json` (prohibidos en derivadas crudas de EDOs; restringidos a `CCF` con rezagos, riesgo de alternancia Q4 y condicionamiento de régimen). Para trayectorias continuas en espacio de fases se emplea la solución analítica exacta bajo retención de orden cero (*ZOH*) de $\dot{D}(t) = -\gamma(D(t) - I_{\mathrm{exec}}(t))$ con $\gamma = \ln(2)/8.0\text{ año}^{-1}$ (`wsindy_derivative_allowed = True`).
  - **Fuentes escalonadas por diseño (`step_hold_by_design = True`, ej. `DPI`):** colapso conjunto `LOCF` cuando todos los canales están planos simultáneamente.
  - **Índices observados continuamente (`step_hold_by_design = False`):** prohibido colapsar mesetas genuinas; `Flatline_Ratio > 0.25` activa `CHANNEL_STEP_WARNING`.

### `M4` — Integridad Causal, Clases Mixtas y Dinamismo de Constructo `[v1.0 / v1.2]`
- **`Tipo A` (Causal / Contemporánea estricta):** $\mathcal{F}_t$-medible; apta para **Modo Predictivo / Sismógrafo *Walk-Forward*** y **Modo Estructural**.
- **`Tipo B` (Retro-codificada / Latente de ventana completa):** $\mathcal{F}_T$-medible; apta **únicamente para el Modo Estructural / Topológico Retrospectivo**.
- **`[v1.2]` Regla de clase causal mixta por canal (`channel_causal_classes`):** un tensor multicanal puede combinar canales `Tipo A` y `Tipo B` (ej. `Stimson Mood` `Tipo B` + stock ejecutivo ZOH `Tipo A`). Si algún canal es `Tipo B`, el tensor hereda globalmente `causal_class = "B"`, serializando `channel_causal_classes` en `metadata_json` para que los evaluadores *walk-forward* (`H1d`) filtren exclusivamente los canales `Tipo A`.
- **`[v1.0 / v1.2]` Atributo `ideology_kind ∈ {"dynamic", "static_party", "none"}`:** `static_party` queda bloqueado como canal primario; en EE. UU., todo canal `Tipo A` que inicie antes de `1933-03-04` debe declararse con `ideology_kind = "none"` (§3.1).

### `M5` — Relación Señal-Ruido por Semántica de Error, `exact_count` y `N_eff` `[v1.1 / v1.2]`
- **`[v1.1]` Filtro previo de canal degenerado (`DEGENERATE_CHANNEL`):** rechaza el tramo si cualquier canal presenta **`Var(x) <= 1e-12`** (`degenerate_zero_var`) o **`Flatline_Ratio >= 0.95`** (`degenerate_high_flatline`).
- **`[v1.2 P0-1]` Filtro de muestra mínima previa:** todo canal no degenerado con **`N_obs < 4`** recibe `SNR_status = "NO_EVALUABLE"`, `snr_method = "insufficient_n"` **antes** de evaluar ramas de reloj o error (rechazado simultáneamente por `M1`).
- **`[v1.1 / v1.2]` Jerarquía de estimación de `SNR_dB` según `se_semantics ∈ {"sampling_error", "irt_level_se", "none", "exact_count"}`:**
  0. *Acumuladores y contadores constitucionales deterministas (`[v1.2]` `se_semantics == "exact_count"`, ej. stock ejecutivo ZOH y `tenure_yr`):* carecen de varianza muestral aleatoria; devuelven `SNR_status = "EXACT_DETERMINISTIC"`, `snr_method = "exact_count"`, `snr_db = null` sin rechazar el tramo ni activar `IRT_LEVEL_SE_ONLY`.
  1. *Error muestral contemporáneo real (`se_semantics == "sampling_error"` con `state_se` finito, ej. `Voteview` MAD asintótico, `Gallup` error trimestral combinado, `MARPOR`, `CHES`):*
     $$\mathrm{SNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\max(\mathrm{Var}(x),\, 10^{-12})}{\max(\mathrm{mean}(se_t^2),\, 10^{-12})}\right) \qquad (\texttt{snr\_method = "measurement\_se"})$$
  2. *Malla densa anual o trimestral (`[v1.2 P0-1]` `clock ∈ {"annual", "quarterly"}` o `mean(Δt) <= 1.05` años) con `se_semantics ∈ {"irt_level_se", "none"}`:* estimador temporal `GSJS` de diferencias de segundo orden normalizadas (`snr_method = "gsjs_temporal"`), inmune a variaciones de `10^-6` años por años bisiestos.
  3. *Malla electoral gruesa (`mean(Δt) > 1.05` años) con `se_semantics == "irt_level_se"` (`VPARTY_ELECTION`):* `SNR_status = "NO_EVALUABLE"`, `snr_method = "irt_level_se_only"`, bandera **`IRT_LEVEL_SE_ONLY`**.
  4. *Malla gruesa sin `se_t` (`se_semantics == "none"`, ej. `PARLGOV_COMPETITION`, `F1/F6/F9` márgenes exactos):* `SNR_status = "NO_EVALUABLE"`, `snr_method = "coarse_clock_without_se"`.
- **`[v1.0]` Grados de libertad efectivos de Bretherton (`N_eff`) sobre serie *detrended* con piso `>= 2.0`.**

### `M6` — Compresión de Frontera en Escalas Acotadas (`Boundary_Mass`, `Scale_Topology`) `[v1.0 / v1.2]`
- **`Boundary_Mass`**: fracción de observaciones en el `10%` inferior o `10%` superior de `[a, b]`; si `> 0.10`, proyecta a $\mathbb{R}$ mediante `logit` reescalado de Smithson-Verkuilen.
- **`[v1.2]` Regla crítica sobre variables latentes IRT no acotadas (`v2x_horacc`):** los índices latentes en $\mathbb{R}$ (como `v2x_horacc` en `USA_INST_EROSION_ANNUAL`, cuyo rango supera `1.0`) deben declararse obligatoriamente con `bounds = None`; queda prohibido asignarles soporte `(0, 1)`.

---

## 3. Clasificación Causal (`Tipo A` / `Tipo B`), Deduplicación y Validez de Constructo

### 3.1 `[v1.0 / v1.1 / v1.2]` Regla Anti-Tony-Blair, Realineamiento Pre-1933 y Validez Convergente

1. **Prohibición de ideología estática por partido y regla pre-1933 en EE. UU. (`[v1.2]`):**
   - Queda prohibido usar `ideology_kind = "static_party"` como canal primario (`ParlGov left_right` bloqueado).
   - **Regla Anti-Tony-Blair pre-1933 (`USA`):** antes del *New Deal* (`1933-03-04`), las siglas Demócrata/Republicana no mantienen polaridad estable Izquierda/Derecha. Todo canal `Tipo A` que arranque antes de `1933` (`F1`, `F6`, `F9`) debe llevar `ideology_kind = "none"` y expresarse relativamente al partido que ocupa la Casa Blanca (o como alternancia bipartidista nominativa sin interpretación L/R). La dirección ideológica secular pre-1933 proviene exclusivamente de escalamiento dinámico (`Voteview nominate_dim1`, `Tipo B`).

2. **Regla obligatoria de deduplicación constitucional en `Voteview` (`C35+`, `[v1.2]`):**
   - *Cámara (`House`):* excluir delegados sin voto (`DC, PR, VI, GU, AS, MP, PI`), excluir `occupancy >= 2`, deduplicar `(congress, icpsr)` y deduplicar distritos uninominales (`district_code < 98`) ordenando por `(occupancy, icpsr)` conservando distritos plurinominales `>= 98` (mediana `434`, máx `437` en `C70..C104`).
   - *Senado (`Senate`):* excluir `occupancy >= 2`, deduplicar `(congress, icpsr)`, ordenar por `(occupancy, last_means != 1, icpsr)` y retener `<= 2` titulares por `(congress, state_icpsr)`.
   - *Presidencia y separación `F2a`/`F2b`:* dado que faltan `5` puntuaciones presidenciales en `C35..C104` (`C40, C45, C46, C71, C72`), se prohíbe reponderar silenciosamente: `F2a` (`USA_VOTEVIEW_BICAMERAL_BIENNIAL`, `1857–2025`) cubre Congreso bicameral puro y `F2b` (`USA_VOTEVIEW_TRIFECTA_BIENNIAL`, `1933–2025`, `C73+`) arranca en `1933` con `100%` de presidentes observados (`0.50·Pres + 0.25·Sen + 0.25·House`, titular inaugural `min(icpsr)`).
   - *Retrocompatibilidad `S1_DEV` (`Q1 = A`):* `VOTEVIEW_HOUSE` y `USA_THERMOSTAT_BIENNIAL` legados se preservan idénticos bit a bit en arrays respecto a `v1.1`.

3. **Validez convergente inter-fuente y precedencia continua sobre `DPI` (`[v1.2 P0-2]`):**
   - Todo par continuo del mismo eje con `n >= 8` se evalúa **antes** de la corroboración ordinal `DPI` (`corroborative_only = True`). Si existe inversión severa de signo **`r <= -0.35`** (`n >= 8`) contra un par continuo del mismo eje (ej. `HUN`: `vparty_election` vs `vdem_annual` `r = -0.7155`), se declara `CONSTRUCT_FAILED` impidiendo que `DPI` otorgue `CONVERGENT_VALIDATED`.
   - En las familias nuevas de `USA v1.2a`, los cruces de convergencia y diagnóstico se calculan estrictamente sobre **`year_ref <= 1995`** (`Q2 = A`, cero fuga post-1995 en metadatos visibles desde `Gate 2`).

---

## 4. Regla de *Spells*, Contrato `PoliStateTensor` (`v1.2`) y Agregados Regionales

### 4.1–4.2 Regla Compuesta `RC`, Sensibilidad `R2` y Convención Calendario `[v1.0 / v1.2]`
- `RC` (`v2x_regime >= 1 AND v2x_polyarchy >= 0.25` desde `1900`; `e_lexical_index >= 3 AND v2x_polyarchy >= 0.25` pre-1900) y `R2` en `sensitivity_R2/`.
- Anclas temporales exactas sin interpolación: fecha exacta `year + (doy - 0.5)/days_in_year`, mitad de año `year + 0.5`, inicio constitucional de Congreso (`03-04` para `C <= 73`, `01-03` para `C >= 74`) y punto medio trimestral `year + (q - 0.5)/4.0` (`[v1.2]`).

### 4.3 Esquema Canónico `PoliStateTensor` (`v1.2`) — Un Solo Reloj por `.npz` (`D >= 2`)
Cada `.npz` representa un único reloj en `{"annual", "biennial", "electoral", "quarterly"}` con `state_raw`, `state_unbounded`, `state_se` en `float64 C_CONTIGUOUS (N, D)` (`D >= 2`) y `metadata_json` incluyendo obligatoriamente `spec_version = "v1.2"`, `channel_causal_classes`, `channel_ideology_kinds`, `deterministic_counter` y `wsindy_derivative_allowed`.

---

## 5. Protocolo de las 3 Compuertas (`Gates`) y Partición `P1 = Opción B` `[v1.2]`

### Compuerta 1 (`Gate 1 v1.2`) — Partición Anti-*p-hacking* (`P1 = Opción B`) y Atestación
- **Regla determinista por observación `(country_iso3, year_ref)` (`splits_manifest.json` `gate1_splits_v1.2`):**
  1. `year_ref >= 1996` (`48` países) → **`S3_MODERN_HOLDOUT`** (`allowed_in_gate2 = False`).
  2. `year_ref < 1945`:
     - `country_iso3 == "USA"` → **`S1_HIST_DEV`** (integrado junto con `USA 1945–1995` en `data/canonical/panels/s1_long_dev/` con `split_visibility = "S1_LONG_DEV"`, `allowed_in_gate2 = True`).
     - `country_iso3 ∈ {GBR, CRI, SWE, NLD, DEU}` → **`S3_PRE1945_QUARANTINED`** (`allowed_in_gate2 = False`).
     - Resto (`42` países) → **`S2_OOS`** (`allowed_in_gate2 = False`).
  3. `1945 <= year_ref <= 1995`:
     - `country_iso3 ∈ {USA, GBR, CRI, SWE, NLD, DEU}` → **`S1_DEV`** (`data/canonical/panels/s1_dev/`, `allowed_in_gate2 = True`, preservando `s1_dev_relpaths` con los `16` tensores legados intactos).
     - Resto (`42` países) → **`S2_OOS`** (`allowed_in_gate2 = False`).
- **Suite *Red Team* ampliada a `15` vectores (`V1–V15`):** verifica bloqueo con `QuarantineViolationError` en `load_for_gate("G2")` ante `ESP`, `COL`, `CEE_8`, agregados, `parquet` en cuarentena, adulteración de manifiesto, `V12` (fila `1996` infiltrada en `s1_long_dev`), `V13` (`GBR <= 1944` en `s1_long_dev`), `V14` (`S2_OOS <= 1944`) y `V15` (copia `USA <= 1995` no manifestada).
- **Atestación criptográfica de no-inspección previa (`< 1945` y `>= 1996`):** antes de congelar `v1.2`, ningún estimador dinámico tocó `< 1945` ni `>= 1996`; las auditorías previas se limitaron a `S1_DEV 1945–1995` y conteos estructurales Nivel 1 bajo los artefactos sellados `gate1_raw_manifest.json` (`82ace7579391bb04…`), `splits_manifest.json` `v1.1` (`376d21503e5c4fe1…`) y `DATA_QUALITY_SPEC.md` `v1.1` (`1eaacf8cfd06fab5…`).

### Compuertas 2 y 3 (`Gate 2 v1.2` y `Gate 3`)
- **`Gate 2 v1.2`:** validación temporal bloqueada en EE. UU. (`1857–1932` vs `1933/1945–1995`), exclusión automática en EDOs de canales con `wsindy_derivative_allowed = False`, filtro `Tipo A` por canal en `H1d`, y candado anti-deriva en `seal_prereg` que prohíbe sellar prerregistros obsoletos antes de recalibrar `Gate 2 v1.2`.
- **`Gate 3`:** `zero retuning`; el tramo `1996–2026` se evalúa como continuación fuera de muestra de `[t_0..2026]` bajo los parámetros congelados en `<= 1995` con corrección `BH-FDR` (`q <= 0.05`).

---

## 6. Registro de Cambios Normativos

### 6.1 `v0.1 → v1.0`
| Sección | Cambio incorporado en `v1.0` | Evidencia / Justificación |
| :--- | :--- | :--- |
| **§4.1, §2–§5** | Regla compuesta `RC`, *Regla Anti-Tony-Blair*, `VDEM_IDEOL`, umbrales `M1–M6`, agregados con canasta fija y `S1_DEV` con `CRI`. | Elimina dictaduras de fachada, `ParlGov` estático, sesgos de composición y rechazos espurios de Tercera Ola. |

### 6.2 `[v1.1]` `v1.0 → v1.1`
| Sección | Cambio incorporado en `v1.1` | Evidencia / Justificación |
| :--- | :--- | :--- |
| **§2 `M5`, §3.1** | Semántica `se_semantics` (`sampling_error` vs `GSJS` vs `IRT_LEVEL_SE_ONLY`), `DEGENERATE_CHANNEL` desglosado, `USA_THERMOSTAT_BIENNIAL` y corroboración `DPI`. | Recupera `5/6` países ideológicos en `S1_DEV`, prepara `ESP/COL` en cuarentena y habilita el plano bienal `(Mood, Cámara)` sin interpolar. |

### 6.3 `[v1.2]` `v1.1 → v1.2`
| Sección | Cambio incorporado en `v1.2` | Evidencia empírica / Justificación metodológica |
| :--- | :--- | :--- |
| **§2 `M1–M3`, `M5`** | Reloj `quarterly` (`Gap_Limit = 1.0y`, `M1 = 120/40`), exención `deterministic_counter` en `M3` con `wsindy_derivative_allowed = False`, stock causal ZOH $\dot{D}$ y `se_semantics = "exact_count"`. | Incorpora `Stimson Mood` trimestral (`F5`) y `Gallup` trimestral (`F8`), evitando alimentar dientes de sierra discontinuos a derivadas crudas. |
| **§2 `M5` y §3.1 (`[P0]`)** | `P0-1`: `n < 4 -> insufficient_n` previo y `clock ∈ {annual, quarterly}` en `GSJS`; `P0-2`: inversión continua severa (`r <= -0.35`, `n >= 8`) bloquea rescate `DPI`. | Corrige falsas etiquetas `irt_level_se_only` en tramos anuales cortos/bisiestos y cierra el falso positivo `CONVERGENT_VALIDATED` en `HUN` (`r = -0.7155` vs `V-Dem`). |
| **§3.1, §4.3, §5** | Deduplicación `Voteview`, separación `F2a`/`F2b`, Anti-Tony-Blair pre-1933 (`F1, F6, F9`), `v2x_horacc` sin cotas (`F7`), partición `P1 = Opción B` (`S1_LONG_DEV` solo `USA <= 1995`) y *Red Team* `15/15`. | Desbloquea las 11 familias de la Oleada `v1.2a` en EE. UU. preservando intactos bit a bit los `16` tensores `S1_DEV` legados y blindando `< 1945` del resto de países y `>= 1996` global. |
