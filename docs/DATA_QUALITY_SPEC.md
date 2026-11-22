# Especificación de Calidad de Datos, Causalidad y Compuertas Experimentales (`v1.2`)

> **Estado:** Especificación normativa **congelada** (`v1.2`, actualización pre-`Gate 2 v1.2` para `USA Gold-Standard Lab` `v1.2a + v1.2b`, partición `P1 = Opción B`, reloj `quarterly`, acumuladores deterministas ZOH vs. contadores `sawtooth`, clases causales mixtas, deduplicación `Voteview`, cierre de defectos `[P0]` y restauración documental íntegra de `§2 M5/M6`, `§3` y `§4.3–§4.4`), sellada criptográficamente en `docs/DATA_QUALITY_SPEC_v1.2.sha256` (versiones históricas `v1.0` y `v1.1` preservadas intactas en `docs/spec_history/`).  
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
6. **`[v1.0 / v1.2]` Deriva intrapartidista congelada, realineamientos seculares y sesgo de composición agregada:** bases que asignan una posición fija de por vida a cada partido (ocultando giros históricos como el *New Labour* británico), polaridades partidistas invertidas antes de realineamientos históricos (ej. `Dem/Rep` antes del *New Deal* de `1933`) e índices regionales donde la entrada de nuevas democracias fabrica giros aparentes sin que ningún país haya girado internamente.

---

## 2. Las 6 Métricas Cuantitativas de Calidad (`M1`–`M6`)

Toda serie candidata `(país, familia, fuente)` será auditada automáticamente mediante seis métricas objetivas calculadas **por tramo continuo (*spell*)**:

### `M1` — Longitud Efectiva y Resolución Orbital (`N_obs`, `Span_yr`, `R_ciclos`) `[v1.0 / v1.2]`
Evalúa si el tramo contiene suficiente historia genuina para distinguir una oscilación real de una simple deriva lineal o cuadrática.
- **`N_obs`**: conteo de observaciones genuinas tras aplicar las reglas de pureza observacional (`M3`).
- **`Span_yr`**: duración temporal exacta del tramo en años (`t_end - t_start`).
- **`R_ciclos = Span_yr / T_ref`**: número de períodos de referencia observables (tomando `T_ref = 25.0` años como escala típica generacional/electoral).
- **`[v1.0 / v1.2]` Criterios de aceptación diferenciados por reloj (`annual`, `biennial`, `electoral`, `quarterly`):**
  - *Nivel `ESPECTRAL` (Ciclo Completo):* `Span_yr >= 45.0` años (`R_ciclos >= 1.8`) **y** (`N_obs >= 120` en reloj `quarterly` | `N_obs >= 45` en reloj `annual` | `N_obs >= 14` en reloj `biennial` o `electoral`). *(Permite evaluar democracias consolidadas de Tercera Ola como `ESP 1977–2025`, con `Span_yr = 48.0` años, manteniendo densidad suficiente por fase orbital).*
  - *Nivel `PANEL` (Retrato de Fase Local / Dinámica Intra-Mandato):* `Span_yr >= 25.0` años **y** (`N_obs >= 40` en reloj `quarterly` | `N_obs >= 10` en reloj `annual`, `biennial` o `electoral`), siempre que el panel agregado supere `sum(N_obs) >= 400`.
  - Todo tramo por debajo de `PANEL` se etiqueta `RECHAZADO` y queda excluido del modelado dinámico.

### `M2` — Regularidad Temporal y Brechas (`CV_dt`, `Max_Gap_yr`) `[v1.0 / v1.2]`
Caracteriza la geometría del reloj de muestreo sobre las diferencias `Δt_i = t_i - t_{i-1}` (en años exactos `float64`).
- **`CV_dt = std(Δt) / mean(Δt)`**: coeficiente de variación del paso temporal.
- **`Max_Gap_yr = max(Δt_i)`**: mayor silencio observacional dentro de un mismo *spell*.
- **Reglas operativas:**
  - Si `CV_dt < 0.05`: se clasifica como **Malla Uniforme** (apta para `rFFT` con ventana de Hann, diferencias equidistantes y *surrogates* `IAAFT`).
  - Si `CV_dt >= 0.05`: se clasifica como **Malla Irregular / Electoral** (prohibido usar `rFFT` directa o `IAAFT` equiespaciado; exige periodograma de **Lomb-Scargle**, splines continuos sobre `t_years` exacto, cuadratura **Weak-SINDy** ponderada por `Δt` y nulos continuos).
  - **`[v1.0 / v1.2]` Límites máximos de brecha (`Gap_Limit`) por reloj:** **`1.0` año** en series trimestrales (`quarterly`), **`3.0` años** en series anuales (`annual`), **`6.0` años** en series bienales legislativas (`biennial`) y **`8.0` años** en series electorales irregulares (`electoral`). Si `Δt_i > Gap_Limit`, **se prohíbe puentear la brecha** y la serie se divide obligatoriamente en *spells* independientes (ej. silencio bélico `1943Q4–1945Q2` en `Gallup` o `GBR 1935–1945`, `Δt = 9.64` años; Sección 4).

### `M3` — Pureza Observacional, Mesetas Genuinas y Exención de Contadores (`Pct_Genuine`, `Flatline_Ratio`) `[v1.0 / v1.2]`
Distingue entre interpolaciones previas, arrastre administrativo (`LOCF`), estabilidad sustantiva real y contadores constitucionales deterministas.
- **`Flatline_Ratio` por canal (`c_d`) y conjunto (`joint`)**: fracción de pasos consecutivos con `|x_{i,d} - x_{i-1,d}| <= 1e-12` en cada canal individual y fracción conjunta donde **todos** los canales permanecen idénticos simultáneamente (`max_d |x_{i,d} - x_{i-1,d}| <= 1e-12`).
- **`Linear_Artifact_Ratio`**: fracción de ternas consecutivas no planas con segunda diferencia exacta `|(x_{i+1} - x_i)/(t_{i+1} - t_i) - (x_i - x_{i-1})/(t_i - t_{i-1})| <= 1e-10` (delator de interpolación lineal previa en la fuente).
- **`[v1.0 / v1.2]` Criterio de aceptación, colapso selectivo y exención de contadores deterministas:**
  - En canales observacionales ordinarios (`deterministic_counter = False`), si `Linear_Artifact_Ratio > 0.05`, se rechaza la versión interpolada y se exige acudir a los puntos nodales crudos de la fuente.
  - **`[v1.2]` Contadores deterministas en diente de sierra (`deterministic_counter = True`, ej. `incumbent_wh_tenure_yr`, `exec_signed_tenure_sawtooth`, `exec_signed_tenure_qtr_sawtooth`, `incumbent_wh_tenure_yr_pre_elec`):** crecen linealmente con el calendario dentro de cada racha de partido y se reinician al alternar la Casa Blanca. Quedan exentos del umbral `Linear_Artifact_Ratio <= 0.05` en `M3`, **pero deben fijar obligatoriamente `wsindy_derivative_allowed = False`** en `metadata_json` (prohibidos en derivadas crudas de EDOs; restringidos a `CCF` con rezagos, riesgo de alternancia `Q4` y condicionamiento de régimen). Para trayectorias continuas en espacio de fases se emplea la solución analítica exacta bajo retención de orden cero (*ZOH*) de $\dot{D}(t) = -\gamma(D(t) - I_{\mathrm{exec}}(t))$ con $\gamma = \ln(2)/8.0\text{ año}^{-1}$ (`wsindy_derivative_allowed = True`).
  - **`[v1.2]` Desambiguación explícita de signo en `F8.exec_signed_tenure_qtr_sawtooth` frente a `F4`/`F5`:** mientras en `F4` (`USA_MACRO_POLITY_ANNUAL`) y `F5` (`USA_MOOD_QUARTERLY`) los contadores `exec_signed_tenure_sawtooth` y `exec_signed_tenure_qtr_sawtooth` llevan signo partidista (`< 0` Demócrata, `> 0` Republicano), en **`F8` (`USA_EXEC_APPROVAL_QUARTERLY`) el canal `ch[2] = exec_signed_tenure_qtr_sawtooth` almacena duración incumbente no negativa sin signo (`tenure_yr >= 0`, `ideology_kind = "none"`, verificándose `max |F8.ch[2] - |F5.ch[2]|| = 0` en los trimestres comunes)** para alinearse directamente con `gallup_net_approval` (relativa al presidente en funciones, sin signo partidista). Se preserva sin renombrar el identificador de canal para mantener intactos `370/370` hashes de archivo de `v1.2a`.
  - **Fuentes escalonadas por diseño (`step_hold_by_design = True`, ej. `DPI`, gabinetes anualizados):** el ETL aplica **colapso conjunto `LOCF`**, eliminando únicamente las filas donde **todos los canales del tensor están planos a la vez** (para no desalinear `t_years` entre canales conjugados).
  - **Índices observados continuamente (`step_hold_by_design = False`, ej. `V-Dem`):** **queda prohibido colapsar mesetas genuinas**, pues `dx/dt = 0` representa tiempo de residencia genuino y su eliminación destruiría la malla uniforme; si algún canal supera `Flatline_Ratio > 0.25` (sin llegar al umbral de degeneración de `M5`), se conserva íntegra la serie y se registra `CHANNEL_STEP_WARNING`.

### `M4` — Integridad Causal, Clases Mixtas y Dinamismo de Constructo (`Causal_Class`, `Ideology_Kind`) `[v1.0 / v1.2]`
Clasifica el proceso generador respecto a la flecha del tiempo y audita la validez del constructo ideológico (detallado en la Sección 3).
- **`Tipo A` (Causal / Contemporánea estricta):** $\mathcal{F}_t$-medible; apta para **Modo Predictivo / Sismógrafo *Walk-Forward*** y **Modo Estructural**.
- **`Tipo B` (Retro-codificada / Latente de ventana completa):** $\mathcal{F}_T$-medible; apta **únicamente para el Modo Estructural / Topológico Retrospectivo**; bloqueada por diseño para cualquier métrica de anticipación causal (`ROC-AUC` pre-quiebre) salvo versión *vintage* fechada antes del corte.
- **`[v1.2]` Regla de clase causal mixta por canal (`channel_causal_classes`):** un tensor multicanal puede combinar canales `Tipo A` y `Tipo B` (ej. `Stimson Mood` `Tipo B` + stock ejecutivo ZOH `Tipo A` en `F4`/`F5`). Si algún canal es `Tipo B`, el tensor hereda globalmente `causal_class = "B"`, serializando `channel_causal_classes` en `metadata_json` para que los evaluadores *walk-forward* (`H1d`) filtren exclusivamente los canales `Tipo A`.
- **`[v1.0 / v1.2]` Atributo `ideology_kind ∈ {"dynamic", "static_party", "none"}`:** `static_party` queda bloqueado como canal primario; en EE. UU., todo canal `Tipo A` basado en identidad partidista que inicie antes de `1933-03-04` debe declararse con `ideology_kind = "none"` (§3.1).

### `M5` — Relación Señal-Ruido por Semántica de Error, Degeneración, `exact_count` y `N_eff` `[v1.1 / v1.2]`
Evita confundir incertidumbre de medición con giros dinámicos **distinguiendo rigurosamente entre error muestral punto a punto, acumuladores deterministas exactos e incertidumbre transversal de anclaje en modelos IRT globales**, descarta canales dinámicamente degenerados y corrige la inflación estadística por persistencia temporal.

- **`[v1.1]` Filtro previo de canal degenerado (`DEGENERATE_CHANNEL`):**
  - Ningún retrato de fases 2D es físicamente identificable si uno de sus ejes carece de movimiento. Si en un tramo cualquier canal presenta **`Var(x) <= 1e-12`** (`degenerate_zero_var`) **o** **`Flatline_Ratio >= 0.95`** (`degenerate_high_flatline`), el canal recibe `SNR_status = "DEGENERATE_CHANNEL"` (`snr_db = null`) y el tramo completo queda **`RECHAZADO`**. El informe `gate1_data_audit.md` desglosa por separado cuántos tramos completos cayeron por `Var <= 1e-12` frente a `Flatline >= 0.95` (`Var > 1e-12`).
- **`[v1.2 P0-1]` Filtro de muestra mínima previa:** todo canal no degenerado con **`N_obs < 4`** recibe `SNR_status = "NO_EVALUABLE"`, `snr_method = "insufficient_n"` **antes** de evaluar ramas de reloj o error (rechazado simultáneamente por `M1`).
- **`[v1.1 / v1.2]` Jerarquía de estimación de `SNR_dB` según `se_semantics ∈ {"sampling_error", "irt_level_se", "none", "exact_count"}`:**
  0. *Acumuladores y contadores constitucionales deterministas (`[v1.2]` `se_semantics == "exact_count"`, ej. stock ejecutivo ZOH y `tenure_yr`):* carecen de varianza muestral aleatoria; devuelven `SNR_status = "EXACT_DETERMINISTIC"`, `snr_method = "exact_count"`, `snr_db = null` sin rechazar el tramo ni activar `IRT_LEVEL_SE_ONLY`.
  1. *Error muestral contemporáneo real (`se_semantics == "sampling_error"` con `state_se` finito, ej. `Voteview` MAD intrapartidista, `Gallup` error trimestral combinado, `ANES` error efectivo de Kish, `MARPOR` multinomial de Benoit-Laver-Mikhaylov, `CHES` dispersión experta):* el error estándar mide ruido de muestreo independiente en cada observación, por lo que se contrasta directamente la varianza estructural frente a la potencia media del error muestral:
     $$\mathrm{SNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\max(\mathrm{Var}(x),\, 10^{-12})}{\max(\mathrm{mean}(se_t^2),\, 10^{-12})}\right) \qquad (\texttt{snr\_method = "measurement\_se"})$$
  2. *Malla densa anual o trimestral (`[v1.2 P0-1]` `clock ∈ {"annual", "quarterly"}` o `mean(Δt) <= 1.05` años) con error de nivel IRT o sin `se_t` (`se_semantics ∈ {"irt_level_se", "none"}`, ej. `VDEM_IDEOL`, `VDEM_INST`, `USA_INST_EROSION_ANNUAL`, agregados regionales de `V-Dem` y `Stimson` anual/trimestral):* en los modelos IRT de Pemstein et al., `_sd` está dominado por la incertidumbre estática de anclaje inter-país ($\sigma^2_{\mathrm{bridge}}$), correlacionada entre $t$ y $t+1$ dentro del mismo país. Para evaluar el ruido dinámico intra-tramo se emplea el estimador temporal `GSJS` (Gasser-Sroka-Jennen-Steinmetz) de diferencias de segundo orden normalizadas sobre ternas $(t_{i-1}, t_i, t_{i+1})$ (inmune a variaciones de $10^{-6}$ años por años bisiestos):
     $$\mathrm{SNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\max(\sigma^2_{\mathrm{total}} - \sigma^2_{\mathrm{noise}},\, 10^{-12})}{\max(\sigma^2_{\mathrm{noise}},\, 10^{-12})}\right) \qquad (\texttt{snr\_method = "gsjs\_temporal"})$$
     *(El vector `state_se` original se preserva íntegro en el `.npz` para propagación de incertidumbre de nivel en `Gate 2/3`).*
  3. *Malla electoral gruesa (`mean(Δt) > 1.05` años) con error de nivel IRT (`se_semantics == "irt_level_se"`, ej. `VPARTY_ELECTION`):* ni `_sd` mide ruido temporal intra-país ni `GSJS` es aplicable cada `3–5` años; se etiqueta `SNR_status = "NO_EVALUABLE"`, `snr_method = "irt_level_se_only"` con bandera **`IRT_LEVEL_SE_ONLY`** y **no** se rechaza el tramo (deciden `M1–M4` y la no-degeneración).
  4. *Malla gruesa (`mean(Δt) > 1.05` años) sin `se_t` (`se_semantics == "none"` o canal sin `se_t` finito, ej. `PARLGOV_COMPETITION`, `Stimson Biennial` en `USA_THERMOSTAT_BIENNIAL`, `F1/F6/F9` márgenes electorales exactos):* se registra `SNR_status = "NO_EVALUABLE"`, `snr_method = "coarse_clock_without_se"` y **no** rechaza.
  - *Criterio de descarte:* se rechazan por `M5` todos los tramos con algún canal `DEGENERATE_CHANNEL` o con `SNR_dB` evaluable `< 0.0 dB`.
  - **`[v1.1]` Advertencia sobre cota optimista `GSJS` y doble calibración en `Gate 2`:** dado que los índices anuales IRT presentan suavidad inducida por la persistencia de codificadores, `GSJS` representa una **cota superior optimista** del `SNR` real. En consecuencia, `Gate 2` calibra sus oráculos sintéticos y evalúa las series bajo **dos regímenes de ruido**: (i) varianza temporal `GSJS` (optimista) y (ii) cota de incertidumbre `mean(se_t²)` (pesimista).
- **`[v1.0]` Grados de libertad efectivos de Bretherton (`N_eff`) sobre serie *detrended* con piso numérico:**
  - En `Gate 1`, la autocorrelación de orden 1 se calcula sobre `x_detrended = x - (α + β · t_years)` por `OLS`, con $\rho_1 = \mathrm{clip}(\hat{\rho}_1(x_{\mathrm{detrended}}),\, 0.0,\, 0.98)$:
    $$N_{\mathrm{eff,raw}} = N_{\mathrm{obs}} \cdot \frac{1 - \rho_1}{1 + \rho_1}, \qquad N_{\mathrm{eff,used}} = \max(N_{\mathrm{eff,raw}},\, 2.0)$$
  - Si $N_{\mathrm{eff,raw}} < 2.0$, se aplica el piso `2.0` activando `neff_floor_applied = True` (**sin rechazar el tramo**).
  - **Regla de acoplamiento con `Gate 2`:** en `WSINDy / E-SINDy`, la penalización `BIC` utiliza `N_eff` calculado sobre los **residuos del ajuste de la EDO** (sujeto al piso `>= 2.0`).

### `M6` — Compresión de Frontera en Escalas Acotadas (`Boundary_Mass`, `Scale_Topology`) `[v1.0 / v1.2]`
Detecta si una variable vive en un intervalo cerrado `[a, b]` (ej. `[0, 1]` en poliarquía/democracia liberal de V-Dem, `[-1, +1]` en `DW-NOMINATE`, `[-100, +100]` en `MARPOR rile` o aprobación neta `Gallup`, `[-50, +50]` en `Stimson Mood` centrado) y sufre saturación cerca de los topes.
- **`[v1.0]` `Boundary_Mass`**: fracción de observaciones situadas en el **`10%`** inferior (`x <= a + 0.10(b - a)`) o en el **`10%`** superior (`x >= b - 0.10(b - a)`).
- **Regla de transformación geométrica:**
  - Si la variable tiene soporte teórico acotado `[a, b]` y `Boundary_Mass > 0.10`, el tensor poblará `state_unbounded` proyectando la coordenada a $\mathbb{R}$ mediante transformación `logit` reescalada con encogimiento de Smithson-Verkuilen $\varepsilon = 1 / (2 N_{\mathrm{obs}})$:
    $$u = \ln\!\left(\frac{\tilde{p}}{1 - \tilde{p}}\right), \qquad \tilde{p} = \frac{N_{\mathrm{obs}} - 1}{N_{\mathrm{obs}}}\left(\frac{x - a}{b - a}\right) + \frac{1}{2 N_{\mathrm{obs}}}$$
- **`[v1.2]` Regla crítica sobre variables latentes IRT no acotadas (`v2x_horacc`):** los índices latentes en $\mathbb{R}$ (como `v2x_horacc` en `USA_INST_EROSION_ANNUAL`, cuyo rango supera `1.0`) deben declararse obligatoriamente con `bounds = None` (`state_unbounded == state_raw`); queda terminantemente prohibido asignarles soporte `(0, 1)`.

---

## 3. Clasificación Causal (`Tipo A` / `Tipo B`), Deduplicación y Validez de Constructo

Para sostener rigor de publicación académica, prohibimos mezclar sin etiqueta observaciones contemporáneas con reconstrucciones históricas *ex-post*:

| Atributo | **Categoría `Tipo A` — Contemporáneas / Causales** | **Categoría `Tipo B` — Retro-codificadas / Globales** |
| :--- | :--- | :--- |
| **Definición formal** | El dato $x(t)$ fue generado, publicado o calculado usando **exclusivamente** información disponible en o antes del instante $t$ ($\mathcal{F}_t$-medible). | El dato $x(t)$ incorpora juicios de expertos posteriores a $t$ o parámetros latentes ajustados sobre toda la muestra $[t_0, T]$ ($\mathcal{F}_T$-medible). |
| **Ejemplos canónicos** | Cuotas reales de voto, escaños, composición de gabinetes y fechas exactas (`ParlGov` observacional, `F1/F6/F9` elecciones EE. UU.), stock ejecutivo constitucional ZOH (`exec_calendar_usa`), encuestas contemporáneas (`Gallup` trimestral `F8`, `ANES CDF` `F10/F10b`), conteos programáticos impresos en la elección (`MARPOR/MPDS`), olas contemporáneas de expertos con `t_fieldwork_close <= t_election` (`CHES`), datos macro oficiales (`WDI`) y `DPI`. | Índices anuales o partidistas estimados por modelo IRT bayesiano a ventana completa (`V-Dem 1789–2025`, `V-Party`), coordenadas `DW-NOMINATE` de carrera completa (`Voteview`, `F2a/F2b/F3a/F3b`), `Stimson Policy Mood` (*dyad-ratios* suavizado hacia adelante y atrás en `USA_THERMOSTAT_BIENNIAL`, `F4` y `F5`) y `Maddison`. |
| **Usos permitidos** | 1. Topología de espacio de fases, períodos orbitales, quiralidad $L_z$ y descubrimiento de EDOs (`WSINDy`, siempre que `wsindy_derivative_allowed == True`).<br>2. **Sismógrafo causal *walk-forward*** (`Re(λ)` y Fitzgibbon estrictamente en $t < t_{\mathrm{crisis}}$ frente a `Scheffer AR(1)`). | 1. Topología histórica secular (`1789–2025`), prueba de ciclos largos, termostato ciudadano–élite (`H1b`), geometría de los extremos (`H1c`) y quiralidad macro-histórica $L_z$.<br>2. Contraste estructural frente a modelos nulos de malla uniforme o irregular. |
| **Usos PROHIBIDOS** | Derivación numérica o `WSINDy` sobre canales con `deterministic_counter = True` (`wsindy_derivative_allowed = False`). | **Prohibido** reportar `ROC-AUC` o métricas de alerta temprana "predictiva" (`H1d`) sobre crisis pasadas como si un observador en $t$ dispusiera del número post-IRT o post-*dyad-ratios*, salvo re-estimación causal estricta. |

### 3.1 `[v1.0 / v1.1 / v1.2]` Regla Anti-Tony-Blair, Dirección Ideológica, Deduplicación y Validez Convergente

1. **Prohibición de ideología estática por partido (*Regla Anti-Tony-Blair*) y regla pre-1933 en EE. UU. (`[v1.0 / v1.2]`):**
   - Queda prohibido emplear puntajes ideológicos fijos por sigla partidista (`ideology_kind = "static_party"`, en particular `ParlGov left_right`) como canal ideológico primario en cualquier tramo que supere `2` elecciones; `ParlGov` queda **restringido exclusivamente a datos observacionales `Tipo A`** (`vote_share`, `seats`, gabinetes y `election_date`).
   - **`[v1.2]` Regla Anti-Tony-Blair pre-1933 (`USA`):** antes del *New Deal* (`1933-03-04`), las siglas Demócrata/Republicana no mantienen polaridad estable Izquierda/Derecha. Todo canal `Tipo A` basado en identidad partidista que arranque antes de `1933` (`F1`, `F6`, `F9`) debe llevar `ideology_kind = "none"` y expresarse relativamente al partido que ocupa la Casa Blanca (o como alternancia bipartidista nominativa sin interpretación L/R). La dirección ideológica secular pre-1933 proviene exclusivamente de escalamiento dinámico (`Voteview nominate_dim1`, `Tipo B`).

2. **Convención universal de signo, `vdem_econ_lr` y termostato bienal en `USA` (`[v1.1]`):**
   - Todo canal de dirección ideológica en `PoliStateTensor` se orienta bajo la convención **`< 0` = polo izquierda / liberal / redistributivo / intervención estatal** y **`> 0` = polo derecha / conservador / pro-mercado**.
   - La familia anual direccional `VDEM_IDEOL` y los agregados `WEST_DEM` / `LATAM_DEM` emplean **`vdem_econ_lr = 0.5 · (v2clstown - v2dlunivl)`** emparejado con `v2cacamps` (diferenciado de `VDEM_INST`: `v2x_polyarchy`, `v2cacamps`).
   - **`[v1.1]` Familia `USA_THERMOSTAT_BIENNIAL`:** al compartir exactamente el mismo reloj bienal congresual sin interpolar (`FirstYear >= 1953`, Congresos `83..118`), la serie bienal nativa de `Stimson Policy Mood` centrada e invertida (`50.0 - Mood`, `< 0` liberal, `> 0` conservador) se empareja directamente en `Gate 1` con `house_lr_center` de `Voteview` (`Tipo B`), respetando el corte `S1_DEV` (`1953–1995`) y la cuarentena `S3_MODERN_HOLDOUT` (`1996–2024`).

3. **Regla obligatoria de deduplicación constitucional en `Voteview` (`C35+`, `[v1.2]`):**
   - *Cámara (`House`):* excluir delegados sin voto (`DC, PR, VI, GU, AS, MP, PI`), excluir `occupancy >= 2`, deduplicar `(congress, icpsr)` y deduplicar distritos uninominales (`district_code < 98`) ordenando por `(occupancy, icpsr)` conservando distritos plurinominales `>= 98` (mediana `434`, máx `437` en `C70..C104`).
   - *Senado (`Senate`):* excluir `occupancy >= 2`, deduplicar `(congress, icpsr)`, ordenar por `(occupancy, last_means != 1, icpsr)` y retener `<= 2` titulares por `(congress, state_icpsr)`.
   - *Presidencia y separación `F2a`/`F2b`:* dado que faltan `5` puntuaciones presidenciales en `C35..C104` (`C40, C45, C46, C71, C72`), se prohíbe reponderar silenciosamente: `F2a` (`USA_VOTEVIEW_BICAMERAL_BIENNIAL`, `1857–2025`) cubre Congreso bicameral puro y `F2b` (`USA_VOTEVIEW_TRIFECTA_BIENNIAL`, `1933–2025`, `C73+`) arranca en `1933` con `100%` de presidentes observados (`0.50·Pres + 0.25·Sen + 0.25·House`, titular inaugural `min(icpsr)`).
   - *Retrocompatibilidad `S1_DEV` (`Q1 = A`):* `VOTEVIEW_HOUSE` y `USA_THERMOSTAT_BIENNIAL` legados se preservan idénticos bit a bit en arrays respecto a `v1.1`.

4. **Validez convergente inter-fuente y precedencia continua sobre `DPI` (`[v1.1 / v1.2 P0-2]`):**
   - Todo canal ideológico primario se contrasta contra otra fuente dinámica independiente sobre un eje comparable (`economic_lr` vs `general_lr`, priorizando `CHES lrecon` y `MARPOR económico` para `VDEM_IDEOL`), exigiendo **`r >= 0.50` con `n >= 8`**:
     - *Prioridad 1:* cruce electoral–electoral por fecha exacta (`|Δt| <= 15` días).
     - *Prioridad 2:* puente trans-reloj anual–electoral evaluado exclusivamente en los años electorales `year_ref` (cero interpolación).
     - *Precedencia continua sobre `DPI` (`[v1.2 P0-2]`):* todo par continuo del mismo eje con `n >= 8` se evalúa **antes** de la corroboración ordinal `DPI` (`execrlc ∈ {-1, 0, +1}`, `step_hold_by_design = True`, `corroborative_only = True`). Si existe inversión severa de signo **`r <= -0.35`** (`n >= 8`) contra un par continuo del mismo eje (ej. `HUN`: `vparty_election` vs `vdem_annual` `r = -0.7155`), se declara `CONSTRUCT_FAILED` impidiendo que `DPI` otorgue `CONVERGENT_VALIDATED`; en ausencia de inversión severa, `DPI` puede elevar una serie a `CONVERGENT_VALIDATED` (`r >= 0.50`, `n >= 8`) pero jamás dispara `CONSTRUCT_FAILED` sobre series continuas.
   - **Clasificación tripartita obligatoria (`convergence_status`):**
     - `CONVERGENT_VALIDATED`: cumple `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER`, `ANNUAL_CROSS_CLOCK` o `CORROBORATED_ORDINAL_DPI` sin inversión continua).
     - `SINGLE_ELECTORAL_SOURCE`: sin segundo par continuo en el mismo reloj/eje con `n >= 8` (y sin inversión severa de signo `r <= -0.35`).
     - `CONSTRUCT_FAILED`: `static_party`, o `n >= 8` con `r < 0.50` en el mismo reloj y eje continuo (o inversión severa `r <= -0.35` en el mismo eje económico trans-reloj). **Inhabilitado como canal primario.**
   - **`[v1.2 Q2 = A]` Higiene temporal de diagnósticos (`USA <= 1995`):** en las familias nuevas de `USA` (`v1.2a` y `v1.2b`, incluido el chequeo semántico `VCF0322` en `anes.py`), todos los cruces de convergencia y diagnósticos de metadatos se calculan estrictamente sobre **`year_ref <= 1995`** (cero fuga de `S3_MODERN_HOLDOUT >= 1996` hacia artefactos visibles en `Gate 2`).

5. **Verificación de licencias y atribución (`DATA_CATALOG.md`):**
   - Ninguna fuente supera `Gate 1` sin registrar su licencia exacta, términos de uso y cita bibliográfica oficial en `docs/DATA_CATALOG.md`.

---

## 4. Regla de *Spells*, Contrato `PoliStateTensor` (`v1.2`) y Agregados Regionales

### 4.1 Definición de *Spell* y Regla Compuesta `RC` `[v1.0]`
1. Cada país $c$ se segmenta en **tramos institucionales continuos (*spells*)** identificados como `spell_id = "<ISO3>_<FAMILIA>_<REGLA>_S<k>"`.
2. **Regla compuesta primaria de elegibilidad democrática mínima (`RC`):**
   - **Para `year_ref >= 1900`:**
     $$\mathrm{ok}_{\mathrm{RC}}(t) \iff \bigl(\mathrm{v2x\_regime}(t) \ge 1\bigr) \;\land\; \bigl(\mathrm{v2x\_polyarchy}(t) \ge 0.25\bigr)$$
   - **Para `year_ref < 1900`:**
     $$\mathrm{ok}_{\mathrm{RC}}(t) \iff \bigl(\mathrm{e\_lexical\_index}(t) \ge 3\bigr) \;\land\; \bigl(\mathrm{v2x\_polyarchy}(t) \ge 0.25\bigr)$$
   - **Sensibilidad documentada (`R2`):** `v2x_regime(t) >= 2` (`>= 1900`) y `e_lexical_index(t) >= 6` (`< 1900`), serializada en `sensitivity_R2/`.
   - **Mínimo multipartidista en canales electorales:** `n_parties >= 2`.
3. Un *spell* también se corta obligatoriamente cuando `Δt_i > Gap_Limit` (`M2`) o ante ruptura de soberanía sin continuidad institucional documentada.
4. **Cero puentes entre *spells*:** Ningún spline, derivada finita, ventana espectral ni función de prueba de `WSINDy` puede cruzar la frontera entre dos *spells*.

### 4.2 Prohibición Absoluta de Interpolación y Convención Calendario `[v1.0 / v1.2]`
- El ETL jamás rellena años o trimestres intermedios mediante interpolación lineal, *cubic spline*, `ffill` ni medias móviles.
- Toda fecha exacta se convierte a **año fraccional `float64`**:
  $$t_{\mathrm{years}} = \mathrm{year} + \frac{\mathrm{day\_of\_year} - 0.5}{\mathrm{days\_in\_year}}$$
  empleando mitad de año (`year + 0.5`) para índices anuales, inicio constitucional de Congreso (`03-04` para `C <= 73`, `01-03` para `C >= 74`) para series bienales congresuales, y punto medio trimestral `year + (q - 0.5)/4.0` (`[v1.2]`) para series trimestrales agregadas sin interpolación.
- Todo tensor almacena `year_ref = YYYY` (`int32`) y todo reporte muestra `year_start–year_end` reales.

### 4.3 Esquema Canónico `PoliStateTensor` (`v1.2`) — Un Solo Reloj por `.npz` (`D >= 2`)
Cada archivo `.npz` en `data/canonical/` representa **un único reloj nativo** en `{"annual", "biennial", "electoral", "quarterly"}` y contiene arrays contiguos (`C_CONTIGUOUS`):

| Campo en `.npz` | Tipo y Forma | Descripción |
| :--- | :--- | :--- |
| `t_years` | `float64 (N,)` | Instante exacto de cada observación genuina (estrictamente creciente: `Δt_i > 0`). |
| `year_ref` `[v1.0]` | `int32 (N,)` | Año calendario nominal de la observación (`YYYY` exacto sin deriva por redondeo). |
| `dt_prev` | `float64 (N,)` | Paso temporal desde la observación previa (`NaN` en `i = 0`). |
| `state_raw` | `float64 (N, D)` | Canales observados en su escala original sin suavizar (`D >= 2`). |
| `state_unbounded` | `float64 (N, D)` | Canales proyectados a $\mathbb{R}$ cuando `M6` lo active (`state_raw` si no aplica o `bounds = None`). |
| `state_se` `[v1.0]` | `float64 (N, D)` | Error estándar punto a punto (`NaN` explícito donde la fuente no provea incertidumbre). |
| `exog_shock_flag` `[v1.0]` | `uint8 (N,)` | Máscara de 4 bits: `bit 0` shock global (`1914–18, 1929–33, 1939–45, 2008–09, 2020–21`); `bit 1` recesión nacional (`Δ% PIB < -2.0%`); `bit 2` conflicto interno; `bit 3` transición `RC` en `t ± 1`. |
| `n_countries` `[v1.0]` | `int32 (N,)` *(solo agregados)* | Conteo de países democráticos elegibles integrados en cada año del agregado regional (§4.4). |
| `metadata_json` `[v1.1 / v1.2]` | `str (UTF-8)` | JSON con `spec_version = "v1.2"`, `country_iso3`, `spell_id`, `clock_type`, `year_start`, `year_end`, `channel_names`, `source_ids`, `causal_class`, `channel_causal_classes`, `ideology_kind`, `channel_ideology_kinds`, `deterministic_counter`, `wsindy_derivative_allowed`, `se_semantics`, `channel_se_semantics`, `ideology_sign_convention`, `convergence_status`, `split_visibility`, hashes `SHA-256` y métricas `M1–M6` (incluyendo `m5.snr_method` por canal). |

### 4.4 `[v1.0]` Universo de 48 Países y Agregados Macro-Regionales sin Sesgo de Composición
1. **Tres bloques disjuntos (`48` países):**
   - **`WEST_22`:** `AUS, AUT, BEL, CAN, CHE, DEU, DNK, ESP, FIN, FRA, GBR, GRC, IRL, ISL, ITA, LUX, NLD, NOR, NZL, PRT, SWE, USA`.
   - **`LATAM_18`:** `ARG, BOL, BRA, CHL, COL, CRI, DOM, ECU, GTM, HND, MEX, NIC, PAN, PER, PRY, SLV, URY, VEN`.
   - **`CEE_8`:** `CZE, EST, HUN, LTU, LVA, POL, SVK, SVN` (**solo** en `by_country/` y `panels/` `S2_OOS`; queda terminantemente prohibido mezclarlos en `WEST_DEM`).
2. **Agregados `WEST_DEM` y `LATAM_DEM` (`data/canonical/aggregates/`):** se construyen exclusivamente sobre canales anuales nativos sin `LOCF` (`VDEM_IDEOL` y `VDEM_INST`), bajo dos esquemas de ponderación normalizados ($\sum_{c} w_{c,t} = 1$): equiponderado **`EQW`** y ponderado por población **`POPW`** (`WDI` desde `1960`, `Maddison` pre-`1960`), propagando analíticamente la incertidumbre transversal:
   $$se_{\mathrm{agg}}(t) = \sqrt{\sum_{c} w_{c,t}^2 \, se_{c,t}^2}$$
   Cada tensor agregado serializa `n_countries` (`int32 (N,)`) y se emite en **doble régimen de canasta** para controlar sesgo de composición: canasta abierta **`UNBALANCED_RC`** frente a canastas balanceadas fijas **`BALANCED_POST1950`** y **`BALANCED_POST1980`**.

---

## 5. Protocolo de las 3 Compuertas (`Gates`) y Partición `P1 = Opción B` `[v1.2]`

```text
[Gate 1: Calidad ETL]  ──►  [Gate 2: Oráculo Sintético + S1_DEV / S1_LONG_DEV]  ──►  🔒 SHA-256  ──►  [Gate 3: Contraste Ciego]
  (Iteración libre)                   (Iteración libre del motor <= 1995)            (Congelación)       (Zero retuning, 2 etapas)
```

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
- **`Gate 2 v1.2`:** batería sintética anti-Slutsky-Yule (`1,000` réplicas por celda bajo doble régimen `GSJS` vs `mean(se_t²)`, exigiendo `FPR <= 0.05` en `N1..N10`), validación temporal bloqueada en EE. UU. (`<= 1932` vs `1933–1995`), exclusión automática en EDOs de canales con `wsindy_derivative_allowed = False`, filtro `Tipo A` por canal en `H1d`, y candado anti-deriva en `seal_prereg` que exige autorización humana explícita de hash antes de sellar el prerregistro.
- **`Gate 3`:** `zero retuning`; el tramo `1996–2026` se evalúa como continuación fuera de muestra de `[t_0..2026]` bajo los parámetros y código congelados en `<= 1995`, con corrección **`Benjamini-Hochberg FDR` (`q <= 0.05`**, alineado formalmente con `Gate2Config.fdr_q_gate3 = 0.05` frente a la notación estricta `< 0.05` de `v1.1`).

---

## 6. Registro de Cambios Normativos

### 6.1 `v0.1 → v1.0`
| Sección | Cambio incorporado en `v1.0` | Evidencia / Justificación |
| :--- | :--- | :--- |
| **§4.1, §2–§5** | Regla compuesta `RC`, *Regla Anti-Tony-Blair*, `VDEM_IDEOL` (`vdem_econ_lr`), umbrales `M1–M6`, agregados con canasta fija (`WEST_22/LATAM_18/CEE_8`) y `S1_DEV` con `CRI`. | Elimina dictaduras de fachada, `ParlGov` estático, sesgos de composición y rechazos espurios de Tercera Ola. |

### 6.2 `[v1.1]` `v1.0 → v1.1`
| Sección | Cambio incorporado en `v1.1` | Evidencia / Justificación |
| :--- | :--- | :--- |
| **§2 `M5`, §3.1** | Semántica `se_semantics` (`sampling_error` vs `GSJS` vs `IRT_LEVEL_SE_ONLY`), `DEGENERATE_CHANNEL` desglosado, `USA_THERMOSTAT_BIENNIAL` y corroboración `DPI`. | Recupera `5/6` países ideológicos en `S1_DEV`, prepara `ESP/COL` en cuarentena y habilita el plano bienal `(Mood, Cámara)` sin interpolar. |

### 6.3 `[v1.2]` `v1.1 → v1.2`
| Sección | Cambio incorporado en `v1.2` | Evidencia empírica / Justificación metodológica |
| :--- | :--- | :--- |
| **§2 `M1–M3`, `M5`** | Reloj `quarterly` (`Gap_Limit = 1.0y`, `M1 = 120/40`), exención `deterministic_counter` en `M3` con `wsindy_derivative_allowed = False`, stock causal ZOH $\dot{D}$ y `se_semantics = "exact_count"`. | Incorpora `Stimson Mood` trimestral (`F5`) y `Gallup` trimestral (`F8`), evitando alimentar dientes de sierra discontinuos a derivadas crudas. |
| **§2 `M5` y §3.1 (`[P0]`)** | `P0-1`: `n < 4 -> insufficient_n` previo y `clock ∈ {annual, quarterly}` en `GSJS`; `P0-2`: inversión continua severa (`r <= -0.35`, `n >= 8`) bloquea rescate `DPI`. | Corrige falsas etiquetas `irt_level_se_only` en tramos anuales cortos/bisiestos y cierra el falso positivo `CONVERGENT_VALIDATED` en `HUN` (`r = -0.7155` vs `V-Dem`). |
| **§3.1, §4.3, §5** | Deduplicación `Voteview`, separación `F2a`/`F2b`, Anti-Tony-Blair pre-1933 (`F1, F6, F9`), `v2x_horacc` sin cotas (`F7`), `ANES CDF` (`F10`/`F10b`, `Q2 = A` `<= 1995`), partición `P1 = Opción B` y *Red Team* `15/15`. | Desbloquea las familias `v1.2a + v1.2b` en EE. UU. preservando intactos bit a bit los `16` tensores `S1_DEV` legados y blindando `< 1945` del resto de países y `>= 1996` global. |
| **§2 `M3/M5/M6`, §3, §4.3–§4.4 (Higiene Documental)** | Restauración íntegra de `§4.4` (`WEST_22/LATAM_18/CEE_8`, agregados `EQW/POPW` y canastas balanceadas), tabla `§4.3` con los 4 bits de `exog_shock_flag`, tabla `Tipo A/B`, ecuaciones explícitas de `GSJS`, Bretherton `N_eff`, Smithson-Verkuilen y `vdem_econ_lr`, convención `BH-FDR q <= 0.05` y nota explícita de que `F8.exec_signed_tenure_qtr_sawtooth` almacena duración incumbente sin signo (`>= 0`, `ideology_kind = "none"`). | Cierra las notas menores `(a)` y `(b)` de la auditoría *diff* independiente **sin modificar ninguno de los `375/375` arrays `.npz`**. |
