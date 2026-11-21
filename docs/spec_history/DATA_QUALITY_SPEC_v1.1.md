# Especificación de Calidad de Datos, Causalidad y Compuertas Experimentales (`v1.1`)

> **Estado:** Especificación normativa **congelada** (`v1.1`, micro-actualización metodológica pre-`Gate 2` sobre semántica del error en `M5`, canales degenerados e ingesta `Stimson`/`DPI`), sellada criptográficamente en `docs/DATA_QUALITY_SPEC_v1.1.sha256` (archivo histórico `v1.0` preservado en `docs/spec_history/DATA_QUALITY_SPEC_v1.0.md` + `docs/DATA_QUALITY_SPEC_v1.0.sha256`).  
> **Regla de modificación:** Cualquier cambio posterior exige emitir una versión `v1.2+` con justificación documental en el registro de cambios (§6) antes de regenerar artefactos canónicos. Las adiciones respecto a `v0.1` llevan **`[v1.0]`** y las de esta versión llevan **`[v1.1]`**.  
> **Propósito:** Establecer un contrato matemático, causal y auditable que normalice fuentes políticas heterogéneas sin fabricar ciclos artificiales, fugas de futuro (*look-ahead bias*), sesgos de composición ni falsos grados de libertad.

---

## 1. El Problema Físico de los Datos Políticos

A diferencia de los mercados líquidos (`OHLCV` uniforme, miles de observaciones diarias y ruido casi blanco en retornos), las series históricas políticas e ideológicas presentan seis trampas estructurales que destruirían cualquier análisis cinemático si no se controlan antes de modelar:

1. **Relojes incompatibles y muestreo irregular:** coexistencia de series anuales (`dt = 1`), bienales (`dt = 2`) y electorales irregulares (`dt ∈ [1.5, 6.0]` años).
2. **Relleno silencioso (*step-function / forward-fill*):** bases anuales que repiten exactamente el mismo valor del gobierno o parlamento durante 4 años hasta la siguiente elección, falseando derivadas (`dx/dt = 0`) e inflando el tamaño muestral.
3. **Discontinuidades de régimen y autocracias de fachada:** guerras civiles, dictaduras intermedias, cierres parlamentarios o elecciones sin competencia real donde el espacio político democrático deja de operar aunque existan comicios nominales.
4. **Contaminación retrospectiva (*look-ahead* de codificación):** índices estimados mediante modelos globales (ej. IRT bayesiano a historia completa) donde el valor asignado a `1930` utiliza información de `1940`.
5. **Compresión de frontera (escalas acotadas):** índices encerrados en `[0, 1]` o `[-1, +1]` donde acercarse al borde frena mecánicamente la velocidad, imitando una fuerza restauradora inexistente.
6. **`[v1.0]` Deriva intrapartidista congelada y sesgo de composición agregada:** bases que asignan una posición ideológica fija de por vida a cada partido (ocultando giros históricos como el *New Labour* británico) e índices regionales donde la entrada de nuevas democracias fabrica desplazamientos ideológicos aparentes sin que ningún país haya girado internamente.

---

## 2. Las 6 Métricas Cuantitativas de Calidad (`M1`–`M6`)

Toda serie candidata `(país, familia, fuente)` será auditada automáticamente mediante seis métricas objetivas calculadas **por tramo continuo (*spell*)**:

### `M1` — Longitud Efectiva y Resolución Orbital (`N_obs`, `Span_yr`, `R_ciclos`) `[v1.0]`
Evalúa si el tramo contiene suficiente historia genuina para distinguir una oscilación real de una simple deriva lineal o cuadrática.
- **`N_obs`**: conteo de observaciones genuinas tras aplicar las reglas de pureza observacional (`M3`).
- **`Span_yr`**: duración temporal exacta del tramo en años (`t_end - t_start`).
- **`R_ciclos = Span_yr / T_ref`**: número de períodos de referencia observables (tomando `T_ref = 25.0` años como escala típica generacional/electoral).
- **`[v1.0]` Criterios de aceptación diferenciados por reloj:**
  - *Nivel `ESPECTRAL` (Ciclo Completo):* `Span_yr >= 45.0` años (`R_ciclos >= 1.8`) **y** `N_obs >= 14` (para reloj electoral o bienal) o `N_obs >= 45` (para reloj anual). *(Permite evaluar democracias consolidadas de Tercera Ola como `ESP 1977–2025`, con `Span_yr = 48.0` años, manteniendo densidad suficiente por fase orbital).*
  - *Nivel `PANEL` (Retrato de Fase Local / Panel Multi-país):* `Span_yr >= 25.0` años y `N_obs >= 10` por *spell*, siempre que el panel agregado supere `sum(N_obs) >= 400`.
  - Todo tramo por debajo de `PANEL` se etiqueta `RECHAZADO` y queda excluido del modelado dinámico.

### `M2` — Regularidad Temporal y Brechas (`CV_dt`, `Max_Gap_yr`) `[v1.0]`
Caracteriza la geometría del reloj de muestreo sobre las diferencias `Δt_i = t_i - t_{i-1}` (en años exactos `float64`).
- **`CV_dt = std(Δt) / mean(Δt)`**: coeficiente de variación del paso temporal.
- **`Max_Gap_yr = max(Δt_i)`**: mayor silencio observacional dentro de un mismo *spell*.
- **Reglas operativas:**
  - Si `CV_dt < 0.05`: se clasifica como **Malla Uniforme** (apta para `rFFT` con ventana de Hann, diferencias equidistantes y *surrogates* `IAAFT`).
  - Si `CV_dt >= 0.05`: se clasifica como **Malla Irregular / Electoral** (prohibido usar `rFFT` directa o `IAAFT` equiespaciado; exige periodograma de **Lomb-Scargle**, splines continuos sobre `t_years` exacto, cuadratura **Weak-SINDy** ponderada por `Δt` y nulos continuos en `Gate 3`).
  - **`[v1.0]` Límites máximos de brecha (`Gap_Limit`) por reloj:** **`3.0` años** en series anuales, **`6.0` años** en series bienales legislativas y **`8.0` años** en series electorales irregulares. Si `Δt_i > Gap_Limit` (ej. paréntesis bélico sin elecciones en `GBR 1935–1945`, `Δt = 9.64` años), **se prohíbe puentear la brecha** y la serie se divide obligatoriamente en dos *spells* independientes (Sección 4).

### `M3` — Pureza Observacional, Mesetas Genuinas y Escalones Ocultos (`Pct_Genuine`, `Flatline_Ratio`) `[v1.0]`
Distingue entre interpolaciones previas, arrastre administrativo entre elecciones (`LOCF`) y estabilidad sustantiva real en series anuales.
- **`Flatline_Ratio` por canal (`c_d`) y conjunto (`joint`)**: fracción de pasos consecutivos con `|x_{i,d} - x_{i-1,d}| <= 1e-12` en cada canal individual y fracción conjunta donde **todos** los canales permanecen idénticos simultáneamente (`max_d |x_{i,d} - x_{i-1,d}| <= 1e-12`).
- **`Linear_Artifact_Ratio`**: fracción de ternas consecutivas con segunda diferencia exacta `|(x_{i+1} - x_i)/(t_{i+1} - t_i) - (x_i - x_{i-1})/(t_i - t_{i-1})| <= 1e-10` (delator de interpolación lineal previa en la fuente).
- **`[v1.0]` Criterio de aceptación y colapso conjunto selectivo:**
  - Si `Linear_Artifact_Ratio > 0.05`, se rechaza la versión interpolada y se exige acudir a los puntos nodales crudos de la fuente.
  - **Fuentes escalonadas por diseño (`step_hold_by_design = True`, ej. `DPI`, gabinetes anualizados o tablas que congelan el parlamento entre comicios):** el ETL aplica **colapso conjunto `LOCF`**, reteniendo el cambio solo y eliminando únicamente las filas donde **todos los canales del tensor están planos a la vez** (para no desalinear `t_years` entre canales conjugados).
  - **Índices anuales observados continuamente (`step_hold_by_design = False`, ej. `V-Dem`):** **queda prohibido colapsar años constantes**, pues `dx/dt = 0` representa tiempo de residencia genuino en mesetas de calma institucional y su eliminación destruiría la malla uniforme `dt = 1`. Si algún canal individual supera `Flatline_Ratio > 0.25` (sin llegar al umbral de degeneración de `M5`), se conserva íntegra la serie y se registra la bandera diagnóstica `CHANNEL_STEP_WARNING`.

### `M4` — Integridad Causal y Dinamismo de Constructo (`Causal_Class`, `Ideology_Kind`) `[v1.0]`
Clasifica el proceso generador respecto a la flecha del tiempo y audita la validez del constructo ideológico (detallado en la Sección 3).
- **`Tipo A` (Causal / Contemporánea estricta):** apta para el **Modo Predictivo / Sismógrafo *Walk-Forward*** y para el **Modo Estructural**.
- **`Tipo B` (Retro-codificada / Latente de ventana completa):** apta **únicamente para el Modo Estructural / Topológico Retrospectivo**; bloqueada por diseño para cualquier métrica de anticipación causal (`ROC-AUC` pre-quiebre) salvo que exista versión *vintage* fechada antes del corte.
- **`[v1.0]` Atributo `ideology_kind ∈ {"dynamic", "static_party", "none"}`:** toda fuente con `ideology_kind = "static_party"` queda inhabilitada como canal ideológico primario (Sección 3.1).

### `M5` — Relación Señal-Ruido por Semántica de Error, Degeneración y `N_eff` `[v1.1]`
Evita confundir incertidumbre de medición con giros dinámicos **distinguiendo rigurosamente entre error muestral punto a punto e incertidumbre transversal de anclaje en modelos IRT globales**, descarta canales dinámicamente degenerados y corrige la inflación estadística por persistencia temporal.

- **`[v1.1]` Filtro previo de canal degenerado (`DEGENERATE_CHANNEL`):**
  - Ningún retrato de fases 2D es físicamente identificable si uno de sus ejes carece de movimiento. Si en un tramo cualquier canal presenta **`Var(x) <= 1e-12`** (`degenerate_zero_var`) **o** **`Flatline_Ratio >= 0.95`** (`degenerate_high_flatline`), el canal recibe `SNR_status = "DEGENERATE_CHANNEL"` (`snr_db = null`) y el tramo completo queda **`RECHAZADO`**. El informe `gate1_data_audit.md` desglosa por separado cuántos tramos completos cayeron por `Var <= 1e-12` frente a `Flatline >= 0.95` (`Var > 1e-12`).
- **`[v1.1]` Jerarquía de estimación de `SNR_dB` según `se_semantics ∈ {"sampling_error", "irt_level_se", "none"}`:**
  1. *Error muestral contemporáneo real (`se_semantics == "sampling_error"` con `state_se` finito, ej. `Voteview` MAD intrapartidista, `MARPOR` multinomial de Benoit-Laver-Mikhaylov, `CHES` dispersión experta):* el error estándar mide ruido de muestreo independiente en cada elección/congreso, por lo que se contrasta directamente la varianza estructural frente a la potencia media del error muestral:
     $$\mathrm{SNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\max(\mathrm{Var}(x),\, 10^{-12})}{\max(\mathrm{mean}(se_t^2),\, 10^{-12})}\right) \qquad (\texttt{snr\_method = "measurement\_se"})$$
  2. *Malla densa anual (`mean(Δt) <= 1.0` año) con error de nivel IRT o sin `se_t` (`se_semantics ∈ {"irt_level_se", "none"}`, ej. `VDEM_IDEOL`, `VDEM_INST` y agregados regionales de `V-Dem`):* en los modelos IRT de Pemstein et al., `_sd` está dominado por la incertidumbre estática de anclaje inter-país ($\sigma^2_{\mathrm{bridge}}$), correlacionada entre $t$ y $t+1$ dentro del mismo país. Para evaluar el ruido dinámico intra-tramo se emplea el estimador temporal `GSJS` (Gasser-Sroka-Jennen-Steinmetz) de diferencias de segundo orden normalizadas sobre ternas $(t_{i-1}, t_i, t_{i+1})$:
     $$\mathrm{SNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\max(\sigma^2_{\mathrm{total}} - \sigma^2_{\mathrm{noise}},\, 10^{-12})}{\max(\sigma^2_{\mathrm{noise}},\, 10^{-12})}\right) \qquad (\texttt{snr\_method = "gsjs\_temporal"})$$
     *(El vector `state_se` original se preserva íntegro en el `.npz` para propagación de incertidumbre de nivel en `Gate 2/3`).*
  3. *Malla electoral gruesa (`mean(Δt) > 1.0` año) con error de nivel IRT (`se_semantics == "irt_level_se"`, ej. `VPARTY_ELECTION`):* ni `_sd` mide ruido temporal intra-país ni `GSJS` es aplicable cada `3–5` años; se etiqueta `SNR_status = "NO_EVALUABLE"`, `snr_method = "irt_level_se_only"` con bandera **`IRT_LEVEL_SE_ONLY`** y **no** se rechaza el tramo (deciden `M1–M4` y la no-degeneración).
  4. *Malla gruesa (`mean(Δt) > 1.0` año) sin `se_t` (`se_semantics == "none"` o canal sin `se_t` finito, ej. `PARLGOV_COMPETITION` o el canal `Stimson Biennial` en `USA_THERMOSTAT_BIENNIAL`):* se registra `SNR_status = "NO_EVALUABLE"`, `snr_method = "coarse_clock_without_se"` y **no** rechaza.
  - *Criterio de descarte:* se rechazan por `M5` todos los tramos con algún canal `DEGENERATE_CHANNEL` o con `SNR_dB` evaluable `< 0.0 dB`.
  - **`[v1.1]` Advertencia sobre cota optimista `GSJS` y doble calibración en `Gate 2`:** dado que los índices anuales IRT presentan suavidad inducida por la persistencia de codificadores, `GSJS` representa una **cota superior optimista** del `SNR` real. En consecuencia, `Gate 2` deberá calibrar sus oráculos sintéticos bajo **dos regímenes de ruido**: (i) varianza temporal `GSJS` (optimista) y (ii) cota de incertidumbre `mean(se_t²)` (pesimista).
- **`[v1.0]` Grados de libertad efectivos de Bretherton (`N_eff`) sobre serie *detrended* con piso numérico:**
  - En `Gate 1`, la autocorrelación de orden 1 se calcula sobre `x_detrended = x - (α + β · t_years)` por `OLS`, con $\rho_1 = \mathrm{clip}(\hat{\rho}_1(x_{\mathrm{detrended}}),\, 0.0,\, 0.98)$:
    $$N_{\mathrm{eff,raw}} = N_{\mathrm{obs}} \cdot \frac{1 - \rho_1}{1 + \rho_1}, \qquad N_{\mathrm{eff,used}} = \max(N_{\mathrm{eff,raw}},\, 2.0)$$
  - Si $N_{\mathrm{eff,raw}} < 2.0$, se aplica el piso `2.0` activando `neff_floor_applied = True` (**sin rechazar el tramo**).
  - **Regla de acoplamiento con `Gate 2`:** en `WSINDy / E-SINDy`, la penalización `BIC` utilizará `N_eff` calculado sobre los **residuos del ajuste de la EDO** (sujeto al piso `>= 2.0`).

### `M6` — Compresión de Frontera en Escalas Acotadas (`Boundary_Mass`, `Scale_Topology`) `[v1.0]`
Detecta si una variable vive en un intervalo cerrado `[a, b]` (ej. `[0, 1]` en índices V-Dem, `[-1, +1]` en `DW-NOMINATE`, `[-100, +100]` en `MARPOR rile`, `[-50, +50]` en `Stimson Mood` centrado) y sufre saturación cerca de los topes.
- **`[v1.0]` `Boundary_Mass`**: fracción de observaciones situadas en el **`10%`** inferior (`x <= a + 0.10(b - a)`) o en el **`10%`** superior (`x >= b - 0.10(b - a)`).
- **Regla de transformación geométrica:**
  - Si la variable tiene soporte teórico acotado `[a, b]` y `Boundary_Mass > 0.10`, el tensor poblará `state_unbounded` proyectando la coordenada a $\mathbb{R}$ mediante transformación `logit` reescalada con encogimiento de Smithson-Verkuilen $\varepsilon = 1 / (2 N_{\mathrm{obs}})$:
    $$u = \ln\!\left(\frac{\tilde{p}}{1 - \tilde{p}}\right), \qquad \tilde{p} = \frac{N_{\mathrm{obs}} - 1}{N_{\mathrm{obs}}}\left(\frac{x - a}{b - a}\right) + \frac{1}{2 N_{\mathrm{obs}}}$$

---

## 3. Clasificación Causal (`Tipo A` / `Tipo B`) y Validez de Constructo

Para sostener rigor de publicación académica, prohibimos mezclar sin etiqueta observaciones contemporáneas con reconstrucciones históricas *ex-post*:

| Atributo | **Categoría `Tipo A` — Contemporáneas / Causales** | **Categoría `Tipo B` — Retro-codificadas / Globales** |
| :--- | :--- | :--- |
| **Definición formal** | El dato $x(t)$ fue generado, publicado o calculado usando **exclusivamente** información disponible en o antes del instante $t$ ($\mathcal{F}_t$-medible). | El dato $x(t)$ incorpora juicios de expertos posteriores a $t$ o parámetros latentes ajustados sobre toda la muestra $[t_0, T]$ ($\mathcal{F}_T$-medible). |
| **Ejemplos canónicos** | Cuotas reales de voto, escaños, composición de gabinetes y fechas exactas (`ParlGov` observacional), conteos programáticos impresos en la elección (`MARPOR/MPDS`), olas contemporáneas de expertos con `t_fieldwork_close <= t_election` (`CHES`), datos demográficos/macro oficiales (`WDI`) y `DPI`. | Índices anuales o partidistas estimados por modelo IRT bayesiano a ventana completa (`V-Dem 1789–2025`, `V-Party`), coordenadas `DW-NOMINATE` de carrera completa (`Voteview`), `Stimson Policy Mood` (*dyad-ratios* suavizado hacia adelante y atrás, incluido `USA_THERMOSTAT_BIENNIAL`) y `Maddison`. |
| **Usos permitidos** | 1. Topología de espacio de fases, períodos orbitales, quiralidad $L_z$ y descubrimiento de EDOs (`WSINDy`).<br>2. **Sismógrafo causal *walk-forward*** (`Re(λ)` y Fitzgibbon estrictamente en $t < t_{\mathrm{crisis}}$ frente a `Scheffer AR(1)`). | 1. Topología histórica secular (`1789–2025`), prueba de ciclos largos, termostato ciudadano–élite (`H1b`), geometría de los extremos y quiralidad macro-histórica $L_z$.<br>2. Contraste estructural frente a modelos nulos de malla uniforme o irregular. |
| **Usos PROHIBIDOS** | Ninguno (si supera `M1–M6` y §3.1). | **Prohibido** reportar `ROC-AUC` de alerta temprana "predictiva" sobre crisis pasadas como si un observador en $t$ dispusiera del número post-IRT o post-*dyad-ratios*, salvo re-estimación causal estricta. |

### 3.1 `[v1.0 / v1.1]` Regla Anti-Tony-Blair, Dirección Ideológica y Validez Convergente

1. **Prohibición de ideología estática por partido (*Regla Anti-Tony-Blair*):**
   - Queda prohibido emplear puntajes ideológicos fijos por sigla partidista (`ideology_kind = "static_party"`, en particular `ParlGov left_right`) como canal ideológico primario en cualquier tramo que supere `2` elecciones.
   - `ParlGov` queda **restringido exclusivamente a datos observacionales `Tipo A`** (`vote_share`, `seats`, gabinetes y `election_date`).

2. **Convención universal de signo, canal anual en `V-Dem` y termostato bienal en `USA` (`[v1.1]`):**
   - Todo canal de dirección ideológica en `PoliStateTensor` se orienta bajo la convención **`< 0` = polo izquierda / liberal / redistributivo / intervención estatal** y **`> 0` = polo derecha / conservador / pro-mercado**.
   - La familia anual direccional `VDEM_IDEOL` y los agregados `WEST_DEM` / `LATAM_DEM` emplean `vdem_econ_lr = 0.5 · (v2clstown - v2dlunivl)` emparejado con `v2cacamps` (diferenciado de `VDEM_INST`: `v2x_polyarchy`, `v2cacamps`).
   - **`[v1.1]` Familia `USA_THERMOSTAT_BIENNIAL`:** al compartir exactamente el mismo reloj bienal congresual sin interpolar (`FirstYear >= 1953`, Congresos `83..118`), la serie bienal nativa de `Stimson Policy Mood` centrada e invertida (`50.0 - Mood`, `< 0` liberal, `> 0` conservador) se empareja directamente en `Gate 1` con `house_lr_center` de `Voteview` (`Tipo B`), respetando el corte `S1_DEV` (`1953–1995`) y la cuarentena `S3_ERA` (`1996–2024`).

3. **Validez convergente inter-fuente, prioridad de eje y corroboración ordinal (`[v1.1]`):**
   - Todo canal ideológico primario se contrasta contra otra fuente dinámica independiente sobre un eje comparable (`economic_lr` vs `general_lr`, priorizando `CHES lrecon` y `MARPOR económico` para `VDEM_IDEOL`), exigiendo **`r >= 0.50` con `n >= 8`**:
     - *Prioridad 1:* cruce electoral–electoral por fecha exacta (`|Δt| <= 15` días).
     - *Prioridad 2:* puente trans-reloj anual–electoral evaluado exclusivamente en los años electorales `year_ref` (cero interpolación).
     - **`[v1.1]` Pares ordinales de corroboración diagnóstica (`DPI execrlc ∈ {-1, 0, +1}`):** al tratarse de una codificación ejecutiva trivalente escalonada (`step_hold_by_design = True`), `DPI` se utiliza exclusivamente como **corroboración unidireccional** (`corroborative_only = True`): puede elevar una serie a `CONVERGENT_VALIDATED` si alcanza `n >= 8` y `r >= 0.50`, pero **jamás dispara `CONSTRUCT_FAILED`** sobre series continuas.
   - **Clasificación tripartita obligatoria (`convergence_status`):**
     - `CONVERGENT_VALIDATED`: cumple `n >= 8` y `r >= 0.50` (`ELECTORAL_PEER` o `ANNUAL_CROSS_CLOCK`).
     - `SINGLE_ELECTORAL_SOURCE`: sin segundo par continuo en el mismo reloj/eje con `n >= 8` (y sin inversión severa de signo `r <= -0.35`).
     - `CONSTRUCT_FAILED`: `static_party`, o `n >= 8` con `r < 0.50` en el mismo reloj y eje continuo (o inversión severa `r <= -0.35` en el mismo eje económico trans-reloj). **Inhabilitado como canal primario.**

4. **Verificación de licencias y atribución (`DATA_CATALOG.md`):**
   - Ninguna fuente supera `Gate 1` sin registrar su licencia exacta, términos de uso y cita bibliográfica oficial en `docs/DATA_CATALOG.md`.

---

## 4. Regla de *Spells*, Contrato `PoliStateTensor` (`v1.1`) y Agregados Regionales

### 4.1 Definición de *Spell* y Regla Compuesta `RC` `[v1.0]`
1. Cada país $c$ se segmenta en **tramos institucionales continuos (*spells*)** identificados como `spell_id = "<ISO3>_<FAMILIA>_<REGLA>_S<k>"`.
2. **Regla compuesta primaria de elegibilidad democrática mínima (`RC`):**
   - **Para `year_ref >= 1900`:**
     $$\mathrm{ok}_{\mathrm{RC}}(t) \iff \bigl(\mathrm{v2x\_regime}(t) \ge 1\bigr) \;\land\; \bigl(\mathrm{v2x\_polyarchy}(t) \ge 0.25\bigr)$$
   - **Para `year_ref < 1900`:**
     $$\mathrm{ok}_{\mathrm{RC}}(t) \iff \bigl(\mathrm{e\_lexical\_index}(t) \ge 3\bigr) \;\land\; \bigl(\mathrm{v2x\_polyarchy}(t) \ge 0.25\bigr)$$
   - **Sensibilidad documentada (`R2`):** `v2x_regime(t) >= 2` (`>= 1900`) y `e_lexical_index(t) >= 6` (`< 1900`), en `sensitivity_R2/`.
   - **Mínimo multipartidista en canales electorales:** `n_parties >= 2`.
3. Un *spell* también se corta obligatoriamente cuando `Δt_i > Gap_Limit` (`M2`) o ante ruptura de soberanía sin continuidad institucional documentada.
4. **Cero puentes entre *spells*:** Ningún spline, derivada finita, ventana espectral ni función de prueba de `WSINDy` puede cruzar la frontera entre dos *spells*.

### 4.2 Prohibición Absoluta de Interpolación y Convención Calendario `[v1.0]`
- El ETL jamás rellena años intermedios mediante interpolación lineal, *cubic spline*, `ffill` ni medias móviles.
- Toda fecha exacta se convierte a **año fraccional `float64`**:
  $$t_{\mathrm{years}} = \mathrm{year} + \frac{\mathrm{day\_of\_year} - 0.5}{\mathrm{days\_in\_year}}$$
- Todo tensor almacena `year_ref = YYYY` (`int32`) y todo reporte muestra `year_start–year_end` reales.

### 4.3 Esquema Canónico `PoliStateTensor` (`v1.1`) — Un Solo Reloj por `.npz`
Cada archivo `.npz` en `data/canonical/` representa **un único reloj nativo** y contiene arrays contiguos (`C_CONTIGUOUS`):

| Campo en `.npz` | Tipo y Forma | Descripción |
| :--- | :--- | :--- |
| `t_years` | `float64 (N,)` | Instante exacto de cada observación genuina (estrictamente creciente: `Δt_i > 0`). |
| `year_ref` `[v1.0]` | `int32 (N,)` | Año calendario nominal de la observación (`YYYY` exacto sin deriva por redondeo). |
| `dt_prev` | `float64 (N,)` | Paso temporal desde la observación previa (`NaN` en `i = 0`). |
| `state_raw` | `float64 (N, D)` | Canales observados en su escala original sin suavizar (`D >= 2`). |
| `state_unbounded` | `float64 (N, D)` | Canales proyectados a $\mathbb{R}$ cuando `M6` lo active (`state_raw` si no aplica). |
| `state_se` `[v1.0]` | `float64 (N, D)` | Error estándar punto a punto (`NaN` explícito donde la fuente no provea incertidumbre). |
| `exog_shock_flag` `[v1.0]` | `uint8 (N,)` | Máscara de 4 bits: `bit 0` shock global (`1914–18, 1929–33, 1939–45, 2008–09, 2020–21`); `bit 1` recesión nacional (`Δ% PIB < -2.0%`); `bit 2` conflicto interno; `bit 3` transición `RC` en `t ± 1`. |
| `metadata_json` `[v1.1]` | `str (UTF-8)` | JSON con `country_iso3`, `spell_id`, `clock_type`, `year_start`, `year_end`, `source_ids`, `causal_class`, `se_semantics`, `ideology_sign_convention`, `convergence_status`, `split_visibility`, hashes `SHA-256` y métricas `M1–M6` (incluyendo `m5.snr_method` por canal). |

### 4.4 `[v1.0]` Universo de 48 Países y Agregados Macro-Regionales sin Sesgo de Composición
1. **Tres bloques disjuntos (`48` países):**
   - **`WEST_22`:** `AUS, AUT, BEL, CAN, CHE, DEU, DNK, ESP, FIN, FRA, GBR, GRC, IRL, ISL, ITA, LUX, NLD, NOR, NZL, PRT, SWE, USA`.
   - **`LATAM_18`:** `ARG, BOL, BRA, CHL, COL, CRI, DOM, ECU, GTM, HND, MEX, NIC, PAN, PER, PRY, SLV, URY, VEN`.
   - **`CEE_8`:** `CZE, EST, HUN, LTU, LVA, POL, SVK, SVN` (**solo** en `by_country/` y `panels/` `S2_OOS`; prohibido mezclarlos en `WEST_DEM`).
2. **Agregados `WEST_DEM` y `LATAM_DEM`:** solo canales anuales nativos sin `LOCF`, ponderaciones `EQW` y `POPW` ($\sum w_{c,t} = 1$), $se_{\mathrm{agg}}(t) = \sqrt{\sum w_{c,t}^2 se_{c,t}^2}$, `n_countries` (`int32 (N,)`) y doble régimen de canasta (`UNBALANCED_RC` y `BALANCED_POST1950` / `BALANCED_POST1980`).

---

## 5. Protocolo de las 3 Compuertas (`Gates`) — Iteración sin *p-hacking*

```text
[Gate 1: Calidad ETL]  ──►  [Gate 2: Oráculo Sintético + S1_DEV]  ──►  🔒 SHA-256  ──►  [Gate 3: Contraste Ciego S2_OOS / S3_ERA]
  (Iteración libre)             (Iteración libre del motor)           (Congelación)          (1 sola corrida sin re-ajuste)
```

### Compuerta 1 (`Gate 1`) — Auditoría, Certificación del ETL y Cuarentena `[v1.0 / v1.1]`
- **Partición determinista congelada (`splits_manifest.json` + `.sha256`):**
  - **`S1_DEV`:** exclusivamente `{USA, GBR, CRI, SWE, NLD, DEU}` en **`year_ref ∈ [1945, 1995]`** (serializados en `data/canonical/panels/s1_dev/`).
  - **`S2_OOS`:** los `42` países restantes (incluidos **`ESP`**, **`COL`** y **`CEE_8`**) en todas sus eras.
  - **`S3_ERA`:** `year_ref < 1945` y `year_ref >= 1996` (`1996–2026`) para los `48` países sin excepción.
  - **Bloqueo activo:** `etl/core/splits.py::load_for_gate("G2")` exige obligatoriamente `splits_manifest.sha256` válido y ruta bajo `panels/s1_dev/`, lanzando `QuarantineViolationError` ante cualquier intento de acceso a `S2_OOS`, `S3_ERA`, agregados o archivos forjados.
- **Criterios objetivos de salida de `Gate 1`:**
  1. Al menos `3` fuentes independientes integradas y selladas con `SHA-256`.
  2. `100%` de tensores emitidos cumplen `float64 C_CONTIGUOUS`, `Δt_i > 0`, `Linear_Artifact_Ratio <= 0.05`, reloj único, `0` canales `DEGENERATE_CHANNEL` y `0` canales `static_party` primarios.
  3. Validez convergente evaluada en todos los canales ideológicos primarios.
  4. Catálogo `docs/DATA_CATALOG.md` completo con licencias y citas.
  5. `splits_manifest.json` + `splits_manifest.sha256` verificados por la suite *Red Team*.
  6. Informe `reports/gate1_data_audit.md` generado `100%` desde JSON (incluyendo desglose `Var <= 1e-12` vs. `Flatline >= 0.95` y cobertura ideológica `S1_DEV`).

### Compuerta 2 (`Gate 2`) — Oráculo Sintético Anti-Slutsky-Yule y Calibración en `S1_DEV` `[v1.1]`
- **Qué se permite iterar:** suavizado en malla irregular, fusión multi-reloj, hiperparámetros de `WSINDy / E-SINDy`, `BIC` con `N_eff` sobre residuos de la EDO (`>= 2.0`) y `TopologyDiagnostics`, operando **exclusivamente** sobre `oracles/` y `S1_DEV`.
- **Batería obligatoria en `oracles/` (`[v1.1]` doble régimen de ruido):**
  1. *Sensibilidad (`>= 85–90%`):* recuperación de oscilador amortiguado / termostato acoplado y ciclo límite no lineal bajo **ambos regímenes de ruido** (`GSJS` temporal optimista e incertidumbre `mean(se_t²)` de nivel pesimista).
  2. *Especificidad Anti-Slutsky-Yule (`FPR <= 0.05`):* sobre `1,000` realizaciones nulas (`AR(1)`, paseo aleatorio con deriva, OU 1D escalar) muestreadas en `t_years` reales.
- **Criterio de salida:** superar sensibilidad y `FPR <= 0.05`, verificar estabilidad en `S1_DEV` y sellar `docs/PREREGISTRO_v1.json` + `.sha256`.

### Compuerta 3 (`Gate 3`) — Contraste Científico Ciego (`S2_OOS` y `S3_ERA`) `[v1.0]`
- **Regla de hierro:** **`zero retuning`**; una única corrida maestra reproducible con corrección **`Benjamini-Hochberg FDR` (`q < 0.05`)**:
  1. **Test `H1a`:** ciclo/rotación frente a `1,000` nulos (`IAAFT` si `CV_dt < 0.05`; **OU continuo exacto en `Δt_i` + *block bootstrap* temporal** si `CV_dt >= 0.05`).
  2. **Test `H1b`:** quiralidad $L_z$ en `(Mood Ciudadano, Ideología de Élite)` (incluyendo `USA_THERMOSTAT_BIENNIAL`) y sincronización inter-país en `S3_ERA`.
  3. **Test `H1c`:** curvatura simétrica de polarización en los extremos ($\partial^2 P / \partial I^2 > 0$).
  4. **Test `H1d`:** sismógrafo causal 2D estrictamente sobre variables `Tipo A` (`cut_t < crisis_t`).

---

## 6. Registro de Cambios Normativos

### 6.1 `v0.1 → v1.0`
| Sección | Cambio incorporado en `v1.0` | Evidencia / Justificación |
| :--- | :--- | :--- |
| **§4.1** | Regla compuesta `RC` (`v2x_regime >= 1 AND v2x_polyarchy >= 0.25`; pre-1900 `e_lexical_index >= 3`), `R2` y `n_parties >= 2`. | Corta dictaduras de fachada (`COL 1949–1957`, `ESP 1939–1976`) conservando `COL 1959–2025`, `ESP 1977–2025` y `USA 1789–2025`. |
| **§2 `M4` y §3.1** | *Regla Anti-Tony-Blair*, canal anual `VDEM_IDEOL` y puente de convergencia trans-reloj. | Bloquea `ParlGov left_right` estático (`GBR r = -0.067`) y dota de dirección izquierda-derecha anual a `V-Dem` y agregados. |
| **§2 `M1–M6`, §4.3–4.4, §5** | Nuevos umbrales `M1/M2/M6`, `N_eff` *detrended* con piso `2.0`, agregados `UNBALANCED_RC` + `BALANCED_FIXED`, `S1_DEV` con `CRI` y nulos OU continuos. | Elimina rechazos espurios de Tercera Ola, sesgos de composición y aplicación indebida de `IAAFT` en mallas irregulares. |

### 6.2 `[v1.1]` `v1.0 → v1.1`
| Sección | Cambio incorporado en `v1.1` | Evidencia empírica de `Gate 1` / Justificación metodológica |
| :--- | :--- | :--- |
| **§2 `M5` (`se_semantics`)** | Separación entre `sampling_error` (`Var/mean(se²)` en `Voteview`/`MARPOR`/`CHES`), `irt_level_se` anual (`GSJS` temporal en `V-Dem`) e `irt_level_se` electoral (`IRT_LEVEL_SE_ONLY` en `V-Party`), más doble calibración de ruido en `Gate 2`. | En `v1.0`, dividir varianza temporal intra-país entre el `_sd` transversal de anclaje IRT inter-país producía falsos `SNR < 0 dB`, dejando `S1_DEV` con `1/6` países ideológicos y rechazando `ESP` y `COL` en `VDEM_IDEOL` y `VPARTY_ELECTION`. Con `v1.1`, `S1_DEV` recupera `5/6` países ideológicos (`USA, DEU, NLD, SWE, CRI`) y `ESP`/`COL` quedan listos en cuarentena. |
| **§2 `M5` (`DEGENERATE_CHANNEL`)** | Rechazo explícito cuando `Var(x) <= 1e-12` o `Flatline_Ratio >= 0.95`, con desglose separado de ambas causales en `gate1_data_audit.md`. | Impide que un canal inmóvil (ej. `v2cacamps` en `GBR`, `Flatline >= 0.95` y `std = 0` en `1945–1995`) apruebe `GSJS` con `0/0`; se acepta sin rescate *post-hoc* que `GBR` no entre a `VDEM_IDEOL` en `S1_DEV`. |
| **§3.1 y §4.3 (`Stimson` + `DPI`)** | Incorporación de `Mood5224.xlsx` (`Annual` en staging + `USA_THERMOSTAT_BIENNIAL` emparejado con `Voteview` en `1953–2024`) y `DPI2023.csv` (`execrlc` colapsado `M3` como par diagnóstico `corroborative_only`). | Habilita desde `Gate 1` el plano bienal exacto `(Mood, Cámara)` en `USA` (`S1_DEV 1953–1995` y `S3_ERA 1996–2024`) y añade contraste ejecutivo `Tipo A` en `48` países sin penalizar series continuas por cuantización trivalente `{-1, 0, +1}`. |
