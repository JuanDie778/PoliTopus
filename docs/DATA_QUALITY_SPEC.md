# Especificación de Calidad de Datos, Causalidad y Compuertas Experimentales (`v1.0`)

> **Estado:** Especificación normativa **congelada** (cierre de Fase 1A tras auditoría empírica del piloto en `reports/etl_pilot_report.md`), sellada criptográficamente en `docs/DATA_QUALITY_SPEC_v1.0.sha256`.  
> **Regla de modificación:** Cualquier cambio posterior exige emitir una versión `v1.1+` con justificación documental en el registro de cambios (§6) antes de regenerar artefactos canónicos. Las adiciones y correcciones respecto a `v0.1` se identifican con la marca **`[v1.0]`**.  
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
  - **Índices anuales observados continuamente (`step_hold_by_design = False`, ej. `V-Dem`):** **queda prohibido colapsar años constantes**, pues `dx/dt = 0` representa tiempo de residencia genuino en mesetas de calma institucional y su eliminación destruiría la malla uniforme `dt = 1` (como verificó el piloto en `GBR`, donde el colapso reducía `126 → 68` puntos y creaba brechas artificiales de `13` años). Si algún canal individual supera `Flatline_Ratio > 0.25`, se conserva íntegra la serie y se registra la bandera diagnóstica `CHANNEL_STEP_WARNING`.

### `M4` — Integridad Causal y Dinamismo de Constructo (`Causal_Class`, `Ideology_Kind`) `[v1.0]`
Clasifica el proceso generador respecto a la flecha del tiempo y audita la validez del constructo ideológico (detallado en la Sección 3).
- **`Tipo A` (Causal / Contemporánea estricta):** apta para el **Modo Predictivo / Sismógrafo *Walk-Forward*** y para el **Modo Estructural**.
- **`Tipo B` (Retro-codificada / Latente de ventana completa):** apta **únicamente para el Modo Estructural / Topológico Retrospectivo**; bloqueada por diseño para cualquier métrica de anticipación causal (`ROC-AUC` pre-quiebre) salvo que exista versión *vintage* fechada antes del corte.
- **`[v1.0]` Atributo `ideology_kind ∈ {"dynamic", "static_party", "none"}`:** toda fuente con `ideology_kind = "static_party"` queda inhabilitada como canal ideológico primario (Sección 3.1).

### `M5` — Relación Señal-Ruido y Grados de Libertad Efectivos (`SNR_dB`, `N_eff`) `[v1.0]`
Evita confundir incertidumbre de medición con giros dinámicos sin penalizar erróneamente la curvatura natural de los relojes electorales gruesos, y corrige la inflación estadística por persistencia temporal.
- **`[v1.0]` Jerarquía exacta de estimación de `SNR_dB`:**
  1. *Con error estándar de medición disponible (`state_se` finito):* cuando la fuente provee incertidumbre punto a punto $se_t$ (`posterior_sd` en V-Dem, propagación cuadrática por cuota de voto en V-Party, o error estándar intrapartidista en Voteview), se evalúa directamente la varianza estructural frente a la potencia media del error de medición:
     $$\mathrm{SNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\max(\mathrm{Var}(x),\, 10^{-12})}{\max(\mathrm{mean}(se_t^2),\, 10^{-12})}\right)$$
  2. *Sin `se_t` y con malla densa (`mean(Δt) <= 1.0` año):* se estima $\sigma^2_{\mathrm{noise}}$ mediante el estimador `GSJS` (Gasser-Sroka-Jennen-Steinmetz) de diferencias de segundo orden normalizadas sobre ternas $(t_{i-1}, t_i, t_{i+1})$ frente a la varianza total $\sigma^2_{\mathrm{total}}$:
     $$\mathrm{SNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\max(\sigma^2_{\mathrm{total}} - \sigma^2_{\mathrm{noise}},\, 10^{-12})}{\max(\sigma^2_{\mathrm{noise}},\, 10^{-12})}\right)$$
  3. *Sin `se_t` y con malla gruesa (`mean(Δt) > 1.0` año):* en relojes bienales o electorales (`Δt ≈ 2–5` años) carentes de $se_t$, la segunda diferencia mide la curvatura real de la alternancia política y no ruido de alta frecuencia; se registra `SNR_status = "NO_EVALUABLE"` (`SNR_dB = null`) y **no** se rechaza el tramo por esta métrica.
  - *Criterio de descarte:* toda serie con `SNR_dB` evaluable y `< 0.0 dB` queda descartada como canal primario de estado.
- **`[v1.0]` Grados de libertad efectivos de Bretherton (`N_eff`) sobre serie *detrended* con piso numérico:**
  - En `Gate 1`, para impedir que una deriva secular lineal empuje $\hat{\rho}_1 \to 1$ y colapse artificialmente $N_{\mathrm{eff}} < 1$, la autocorrelación de orden 1 se calcula sobre el residuo sin tendencia lineal por `OLS` respecto al tiempo exacto (`x_detrended = x - (α + β · t_years)`), con $\rho_1 = \mathrm{clip}(\hat{\rho}_1(x_{\mathrm{detrended}}),\, 0.0,\, 0.98)$:
    $$N_{\mathrm{eff,raw}} = N_{\mathrm{obs}} \cdot \frac{1 - \rho_1}{1 + \rho_1}, \qquad N_{\mathrm{eff,used}} = \max(N_{\mathrm{eff,raw}},\, 2.0)$$
  - Si $N_{\mathrm{eff,raw}} < 2.0$, se aplica el piso numérico `2.0` activando la bandera `neff_floor_applied = True` (**sin rechazar el tramo**), garantizando $\ln(N_{\mathrm{eff,used}}) > 0$ en todo cálculo ulterior.
  - **Regla de acoplamiento con `Gate 2`:** en la selección de ecuaciones diferenciales (`WSINDy / E-SINDy`), la penalización `BIC` utilizará `N_eff` calculado sobre los **residuos del ajuste de la EDO** (igualmente sujeto al piso `>= 2.0`), nunca sobre el nivel bruto $x(t)$.

### `M6` — Compresión de Frontera en Escalas Acotadas (`Boundary_Mass`, `Scale_Topology`) `[v1.0]`
Detecta si una variable vive en un intervalo cerrado `[a, b]` (ej. `[0, 1]` en índices V-Dem, `[-1, +1]` en `DW-NOMINATE`, `[-100, +100]` en `MARPOR rile`, `[0, 10]` en `CHES`) y sufre saturación cerca de los topes.
- **`[v1.0]` `Boundary_Mass`**: fracción de observaciones situadas en el **`10%`** inferior (`x <= a + 0.10(b - a)`) o en el **`10%`** superior (`x >= b - 0.10(b - a)`) *(ampliado desde el `5%` de `v0.1` para capturar la saturación logística real observada en `[0.88, 0.93]` sobre democracias maduras)*.
- **Regla de transformación geométrica:**
  - Si la variable tiene soporte teórico acotado `[a, b]` y `Boundary_Mass > 0.10`, el tensor poblará `state_unbounded` proyectando la coordenada al espacio tangente no acotado $\mathbb{R}$ mediante transformación `logit` reescalada con encogimiento de Smithson-Verkuilen $\varepsilon = 1 / (2 N_{\mathrm{obs}})$:
    $$u = \ln\!\left(\frac{\tilde{p}}{1 - \tilde{p}}\right), \qquad \tilde{p} = \frac{N_{\mathrm{obs}} - 1}{N_{\mathrm{obs}}}\left(\frac{x - a}{b - a}\right) + \frac{1}{2 N_{\mathrm{obs}}}$$
  - **Objetivo físico:** verificar que cualquier elipse cerrada o fuerza restauradora detectada persista en coordenadas libres y no sea un artefacto mecánico de chocar contra `a` o `b`.

---

## 3. Clasificación Causal (`Tipo A` / `Tipo B`) y Validez de Constructo

Para sostener rigor de publicación académica, prohibimos mezclar sin etiqueta observaciones contemporáneas con reconstrucciones históricas *ex-post*:

| Atributo | **Categoría `Tipo A` — Contemporáneas / Causales** | **Categoría `Tipo B` — Retro-codificadas / Globales** |
| :--- | :--- | :--- |
| **Definición formal** | El dato $x(t)$ fue generado, publicado o calculado usando **exclusivamente** información disponible en o antes del instante $t$ ($\mathcal{F}_t$-medible). | El dato $x(t)$ incorpora juicios de expertos posteriores a $t$ o parámetros latentes ajustados sobre toda la muestra $[t_0, T]$ ($\mathcal{F}_T$-medible). |
| **Ejemplos canónicos** | Cuotas reales de voto, escaños, composición de gabinetes y fechas exactas (`ParlGov` observacional), conteos programáticos impresos en la elección (`MARPOR/MPDS`), olas contemporáneas de expertos fechadas en su año de campo (`CHES 1999–2024`), datos demográficos/macro oficiales (`WDI`) y `DPI`. | Índices anuales o partidistas estimados por modelo IRT bayesiano a ventana completa (`V-Dem 1789–2025`, `V-Party`), coordenadas `DW-NOMINATE` de carrera completa (`Voteview`), reconstrucciones históricas `Maddison` y `Stimson Mood` suavizado globalmente. |
| **Usos permitidos** | 1. Topología de espacio de fases, períodos orbitales, quiralidad $L_z$ y descubrimiento de EDOs (`WSINDy`).<br>2. **Sismógrafo causal *walk-forward*** (`Re(λ)` y Fitzgibbon estrictamente en $t < t_{\mathrm{crisis}}$ frente a `Scheffer AR(1)`). | 1. Topología histórica secular (`1789–2025`), prueba de ciclos largos, geometría de los extremos y quiralidad macro-histórica $L_z$.<br>2. Contraste estructural frente a modelos nulos de malla uniforme o irregular. |
| **Usos PROHIBIDOS** | Ninguno (si supera `M1–M6` y §3.1). | **Prohibido** reportar `ROC-AUC` de alerta temprana "predictiva" sobre crisis pasadas como si un observador en $t$ dispusiera del número post-IRT, salvo re-estimación causal estricta o validación contra un proxy `Tipo A`. |

### 3.1 `[v1.0]` Regla Anti-Tony-Blair, Dirección Ideológica y Validez Convergente

1. **Prohibición de ideología estática por partido (*Regla Anti-Tony-Blair*):**
   - Queda prohibido emplear puntajes ideológicos fijos por sigla partidista (`ideology_kind = "static_party"`, en particular `ParlGov left_right`) como canal ideológico primario en cualquier tramo que supere `2` elecciones. En el piloto sobre Reino Unido (`GBR 1970–2019`), el centro ideológico calculado con `ParlGov left_right` arrojó correlación nula/negativa frente a `V-Party` (`r = -0.067` por año; `-0.115` en cruce exploratorio) porque asigna una constante invariante al Partido Laborista, codificando la victoria de Tony Blair (`1997`) a la izquierda de Jeremy Corbyn (`2017`).
   - `ParlGov` queda **restringido exclusivamente a datos observacionales `Tipo A`** (`vote_share`, `seats`, gabinetes y `election_date`), debiendo cruzarse mediante tablas de enlace auditadas (`Party Facts` / IDs nativos) con mediciones ideológicas **dinámicas por elección o ola** (`MARPOR/MPDS`, `V-Party`, `CHES`, `Voteview`).

2. **Convención universal de signo y canal ideológico anual nativo en `V-Dem`:**
   - Todo canal de dirección ideológica en `PoliStateTensor` se orienta bajo la convención **`< 0` = polo izquierda / redistributivo / intervención estatal / emancipador** y **`> 0` = polo derecha / pro-mercado / conservador-tradicional**, verificando empíricamente su signo frente a `V-Party` (`v2pariglef`) y `CHES` (`lrgen` / `lrecon`).
   - Dado que el par `(v2cacamps, v2x_polyarchy)` mide polarización hostil y democracia procedimental pero **carece de dirección izquierda-derecha**, la familia anual primaria de `V-Dem` y los agregados macro-regionales (`WEST_DEM`, `LATAM_DEM`) deben incorporar un **canal ideológico anual nativo de `V-Dem`** (auditado en Fase 1B sobre el eje económico Estado–mercado `v2clstown` `1789–2025` / `v2dlunivl` `1900–2025` y/o carácter ideológico del ejecutivo `v2exl_legitideolcr_*`) emparejado con polarización (`v2cacamps`), diferenciando explícitamente los tensores direccionales (`VDEM_IDEOL`) de los tensores institucionales (`VDEM_INST`: `v2x_polyarchy`, `v2cacamps`).

3. **Validez convergente inter-fuente y puente trans-reloj sin auto-bloqueo regional:**
   - Para certificar validez de constructo a la salida de `Gate 1`, todo canal ideológico primario se contrasta contra otra fuente dinámica independiente en el mismo país sobre un eje izquierda-derecha comparable, exigiendo correlación de Pearson **`r >= 0.50` con `n >= 8` observaciones emparejadas**:
     - *Prioridad 1 (Cruce Electoral–Electoral):* emparejamiento por fecha exacta de elección (`|Δt| <= 15` días entre catálogos).
     - *Prioridad 2 (Puente Trans-Reloj Anual–Electoral):* cuando un país no disponga de una segunda fuente electoral con `n >= 8` (ej. `V-Party` en América Latina mientras no esté depositado el CSV manual de `MPDS/MARPOR`, dado que `CHES-LA` cuenta con una sola ola), se permite validar convergencia contra el **canal ideológico anual nativo de `V-Dem` evaluado exclusivamente en los años electorales `year_ref`** (cero interpolación).
   - **Clasificación tripartita obligatoria (`convergence_status`):**
     - `CONVERGENT_VALIDATED`: cumple `n >= 8` y `r >= 0.50` (especificando sub-etiqueta `ELECTORAL_PEER` o `ANNUAL_CROSS_CLOCK`). Certificado como canal ideológico primario.
     - `SINGLE_ELECTORAL_SOURCE`: el país/ventana cuenta con una sola fuente electoral dinámica y menos de `8` puntos de cruce comparables (ausencia de segunda fuente independiente con muestra suficiente, no refutación del constructo). Se habilita con bandera explícita de trazabilidad sin auto-bloquear a la región.
     - `CONSTRUCT_FAILED`: existen `n >= 8` puntos de solapamiento comparable contra una fuente dinámica independiente y resulta **`r < 0.50`**. **Inhabilitado automáticamente como canal ideológico primario.**

4. **Verificación de licencias y atribución (`DATA_CATALOG.md`):**
   - Ninguna fuente supera `Gate 1` sin registrar su licencia exacta, términos de uso y cita bibliográfica oficial en `docs/DATA_CATALOG.md`. Cualquier publicación de artefactos derivados de fuentes `CC BY-SA 4.0` (`V-Dem`, `ParlGov`) respetará la cláusula *ShareAlike*.

---

## 4. Regla de *Spells*, Contrato `PoliStateTensor` (`v1.0`) y Agregados Regionales

### 4.1 Definición de *Spell* y Regla Compuesta `RC` `[v1.0]`
Una serie nacional **no** es una línea continua desde 1789 hasta hoy si el régimen competitivo colapsó o degeneró en autocracia de fachada en medio (ej. Alemania `1933–1948`, Chile `1973–1989`, España `1939–1976`, Colombia `1949–1957`).
1. Cada país $c$ se segmenta en **tramos institucionales continuos (*spells*)** identificados como `spell_id = "<ISO3>_<FAMILIA>_<REGLA>_S<k>"`.
2. **`[v1.0]` Regla compuesta primaria de elegibilidad democrática mínima (`RC`):**
   - **Para `year_ref >= 1900`:**
     $$\mathrm{ok}_{\mathrm{RC}}(t) \iff \bigl(\mathrm{v2x\_regime}(t) \ge 1\bigr) \;\land\; \bigl(\mathrm{v2x\_polyarchy}(t) \ge 0.25\bigr)$$
   - **Para `year_ref < 1900`** (donde `v2x_regime` no existe en V-Dem):
     $$\mathrm{ok}_{\mathrm{RC}}(t) \iff \bigl(\mathrm{e\_lexical\_index}(t) \ge 3\bigr) \;\land\; \bigl(\mathrm{v2x\_polyarchy}(t) \ge 0.25\bigr)$$
     *(El nivel `3` del índice léxico de Skaaning exige elecciones legislativas multipartidistas efectivas).*
   - **Sensibilidad documentada (`R2`, democracia electoral plena):** `v2x_regime(t) >= 2` para `year_ref >= 1900` y `e_lexical_index(t) >= 6` para `year_ref < 1900`, serializada separadamente en `sensitivity_R2/`.
   - **Mínimo multipartidista en canales electorales:** toda elección retenida debe contar con al menos **`2` partidos con votos o escaños observados (`n_parties >= 2`)**.
   - *Evidencia verificada en el piloto (`vdem.RData` v16):* en Colombia (`1949–1957`, cierre del Congreso y dictadura de Rojas Pinilla), `v2x_regime` permanecía en `1.0` pero `v2x_polyarchy` cayó a `0.097–0.178`; `RC` corta limpiamente la dictadura conservando íntegro el tramo principal `COL 1959–2025` (`67` años observados, `Span = 66.0`; `1958` registra `0.228` y queda documentado como año frontera sin retocar el umbral `0.25` *ex-post*). En España, `RC` excluye tanto el franquismo como el tardofranquismo (`1939–1976`, `polyarchy = 0.118–0.145` en `1975–76`), preservando `ESP 1977–2025` (`49` obs., `Span = 48.0` → `ESPECTRAL`). En `USA` (`1789–2025`) y `GBR` (`1790–2025`) el respaldo `e_lexical_index >= 3` empalma sin rupturas con el siglo XX.
3. Un *spell* también se corta obligatoriamente cuando `Δt_i > Gap_Limit` (`M2`) o ante ruptura de soberanía sin continuidad institucional documentada.
4. **Cero puentes entre *spells*:** Ningún spline, derivada finita, ventana espectral ni función de prueba de `WSINDy` puede cruzar la frontera entre dos *spells*.

### 4.2 Prohibición Absoluta de Interpolación y Convención Calendario `[v1.0]`
- El ETL jamás rellena años intermedios mediante interpolación lineal, *cubic spline*, `ffill` ni medias móviles.
- Toda fecha exacta se convierte a **año fraccional `float64`**:
  $$t_{\mathrm{years}} = \mathrm{year} + \frac{\mathrm{day\_of\_year} - 0.5}{\mathrm{days\_in\_year}}$$
- **`[v1.0]` Visualización sin desplazamiento de fin de año:** Aunque una serie anual fechada el `31` de diciembre (`YYYY-12-31`) tiene `t_years ≈ YYYY + 0.9986` para preservar causalidad temporal respecto a elecciones ocurridas durante `YYYY`, todo tensor almacena el entero `year_ref = YYYY` y todo reporte o catálogo debe mostrar los años reales `year_start–year_end` (nunca `round(t_years)` que aparentaba `YYYY + 1.00`).

### 4.3 Esquema Canónico `PoliStateTensor` (`v1.0`) — Un Solo Reloj por `.npz`
Cada archivo `.npz` en `data/canonical/` representa **un único reloj nativo** (prohibido mezclar malla anual con malla electoral en un mismo `.npz`; la fusión multi-reloj pertenece exclusivamente a `politopus/` en Capa 2) y contiene arrays contiguos (`C_CONTIGUOUS`):

| Campo en `.npz` | Tipo y Forma | Descripción |
| :--- | :--- | :--- |
| `t_years` | `float64 (N,)` | Instante exacto de cada observación genuina (estrictamente creciente: `Δt_i > 0`). |
| `year_ref` `[v1.0]` | `int32 (N,)` | Año calendario nominal de la observación (`YYYY` exacto sin deriva por redondeo). |
| `dt_prev` | `float64 (N,)` | Paso temporal desde la observación previa (`NaN` en `i = 0`). |
| `state_raw` | `float64 (N, D)` | Canales observados en su escala original sin suavizar (`D >= 2`). |
| `state_unbounded` | `float64 (N, D)` | Canales proyectados a $\mathbb{R}$ cuando `M6` lo active (`state_raw` si no aplica). |
| `state_se` `[v1.0]` | `float64 (N, D)` | Error estándar de medición punto a punto (`NaN` explícito donde la fuente no provea incertidumbre). |
| `exog_shock_flag` `[v1.0]` | `uint8 (N,)` | Máscara de bits determinista predefinida:<br>• `bit 0 (1)`: shock sistémico global (`1914–1918`, `1929–1933`, `1939–1945`, `2008–2009`, `2020–2021`).<br>• `bit 1 (2)`: recesión nacional severa (`Δ% PIB real < -2.0%`, `WDI` / `Maddison`).<br>• `bit 2 (4)`: conflicto armado interno activo (`V-Dem`).<br>• `bit 3 (8)`: transición institucional (`cambio de RC en t ± 1`). |
| `metadata_json` | `str (UTF-8)` | JSON con `country_iso3`, `spell_id`, `clock_type`, `year_start`, `year_end`, `source_ids`, `causal_class`, `ideology_sign_convention`, `convergence_status`, `split_visibility`, hashes `SHA-256` y métricas `M1–M6`. |

### 4.4 `[v1.0]` Universo de 48 Países y Agregados Macro-Regionales sin Sesgo de Composición
1. **Universo canónico de 48 países en tres bloques disjuntos:**
   - **`WEST_22` (22 democracias occidentales):** `AUS, AUT, BEL, CAN, CHE, DEU, DNK, ESP, FIN, FRA, GBR, GRC, IRL, ISL, ITA, LUX, NLD, NOR, NZL, PRT, SWE, USA`.
   - **`LATAM_18` (18 repúblicas latinoamericanas):** `ARG, BOL, BRA, CHL, COL, CRI, DOM, ECU, GTM, HND, MEX, NIC, PAN, PER, PRY, SLV, URY, VEN`.
   - **`CEE_8` (8 democracias de Europa Central y del Este):** `CZE, EST, HUN, LTU, LVA, POL, SVK, SVN`. Se incluyen **únicamente** en `by_country/` y `panels/` (`S2_OOS`), quedando **prohibido mezclarlos en el índice `WEST_DEM`**.
2. **Reglas de construcción de `WEST_DEM` y `LATAM_DEM` en `Gate 1`:**
   - Se calculan **exclusivamente sobre canales anuales nativos** (dirección ideológica anual nativa + polarización `v2cacamps`, más variante institucional), sin arrastrar resultados electorales (`LOCF`) ni interpolar países faltantes.
   - Se emiten ponderaciones equiponderada (`EQW`, $w_{c,t} = 1 / |\mathcal{A}_t|$) y demográfica (`POPW`, población `WDI/Maddison` renormalizada cada año sobre el conjunto activo $\mathcal{A}_t$ tal que $\sum_{c \in \mathcal{A}_t} w_{c,t} = 1$), almacenando el vector `n_countries` (`int32 (N,)`) y propagando analíticamente la incertidumbre:
     $$se_{\mathrm{agg}}(t) = \sqrt{\sum_{c \in \mathcal{A}_t} w_{c,t}^2 \, se_{c,t}^2}$$
3. **Control obligatorio de sesgo de composición (doble régimen de canasta):**
   - **`UNBALANCED_RC`:** agrega en cada año $t$ a todos los miembros del bloque regional (`WEST_22` o `LATAM_18`) con `RC(t)` válido y dato observado genuino.
   - **`BALANCED_FIXED` (`BALANCED_POST1950` y `BALANCED_POST1980` en `WEST_DEM`; `BALANCED_POST1980` en `LATAM_DEM`):** restringido estrictamente al subconjunto fijo de países que mantienen `RC(t)` activo e ininterrumpido durante toda la ventana hasta el presente (`n_countries(t) == constante`), aislando los giros ideológicos internos reales de los efectos mecánicos de olas de democratización.

---

## 5. Protocolo de las 3 Compuertas (`Gates`) — Iteración sin *p-hacking*

Para investigar con libertad ingenieril sin fabricar falsos descubrimientos ni caer en el **efecto Slutsky-Yule** (donde suavizar un paseo aleatorio `AR(1)` produce oscilaciones aparentes y bucles espurios en `(x, dx/dt)`), el proyecto se rige por tres compuertas secuenciales:

```text
[Gate 1: Calidad ETL]  ──►  [Gate 2: Oráculo Sintético + S1_DEV]  ──►  🔒 SHA-256  ──►  [Gate 3: Contraste Ciego S2_OOS / S3_ERA]
  (Iteración libre)             (Iteración libre del motor)           (Congelación)          (1 sola corrida sin re-ajuste)
```

### Compuerta 1 (`Gate 1`) — Auditoría, Certificación del ETL y Cuarentena `[v1.0]`
- **Qué se permite iterar:** conectores de descarga/ingesta, corte compuesto `RC`, auditoría `M1–M6`, validación de signo ideológico, convergencia inter-fuente y emparejamiento de canales dentro de un mismo reloj. **Prohibido** calcular períodos, espectros, `L_z`, Fitzgibbon, Jacobianos o EDOs.
- **`[v1.0]` Partición determinista congelada (`splits_manifest.json` + `.sha256`):**
  - **`S1_DEV` (Calibración de Ingeniería):** exclusivamente los **`6` países `{USA, GBR, CRI, SWE, NLD, DEU}`** restringidos a la ventana histórica **`year_ref ∈ [1945, 1995]`** (combina sistemas mayoritarios, proporcionales y una democracia latinoamericana continua).
  - **`S2_OOS` (Países Vírgenes — `87.5%` del universo):** los **`42` países restantes** (incluidos **`ESP`**, **`COL`** y el bloque **`CEE_8`** completos) en todas sus eras históricas.
  - **`S3_ERA` (Eras Históricas en Reserva):** todos los años con **`year_ref < 1945`** (`1789–1944`) y **`year_ref >= 1996`** (`1996–2026`, era digital y giro contemporáneo) **para los `48` países sin excepción**.
  - **Regla de herencia de cuarentena y bloqueo por código:** cualquier artefacto compuesto que incorpore al menos una observación de `S2_OOS` o `S3_ERA` (incluidos **todos** los agregados `WEST_DEM` / `LATAM_DEM` y los paneles completos) hereda cuarentena estricta. El cargador oficial `etl/core/splits.py::load_for_gate("G2")` **lanzará excepción inmediata** ante cualquier intento de leer material fuera de `S1_DEV`.
- **`[v1.0]` Criterios objetivos de salida de `Gate 1`:**
  1. Al menos `3` fuentes independientes integradas y selladas con `SHA-256` desde `data/raw/` hasta `data/canonical/`.
  2. `100%` de tensores aceptados cumplen invariantes de memoria (`float64 C_CONTIGUOUS`), `Δt_i > 0` estricto, `Linear_Artifact_Ratio <= 0.05`, un solo reloj por `.npz` y cero canales `static_party` primarios.
  3. Validez convergente evaluada en todos los canales ideológicos primarios bajo la taxonomía tripartita (`CONVERGENT_VALIDATED`, `SINGLE_ELECTORAL_SOURCE`, `CONSTRUCT_FAILED`).
  4. Catálogo `docs/DATA_CATALOG.md` completo con licencias, atribuciones `CC BY-SA` y diccionarios de variables.
  5. `splits_manifest.json` y `splits_manifest.sha256` emitidos y verificados por tests automáticos de cuarentena.
  6. Informe `reports/gate1_data_audit.md` generado `100%` por código desde artefactos JSON auditables.

### Compuerta 2 (`Gate 2`) — Oráculo Sintético Anti-Slutsky-Yule y Calibración en `S1_DEV`
- **Qué se permite iterar:** método de suavizado causal/no-causal en malla irregular (`blender` adaptado), fusión multi-reloj, hiperparámetros de `WSINDy / E-SINDy`, penalización `BIC` con `N_eff` sobre residuos de la EDO (`>= 2.0`) y diagnósticos de `TopologyDiagnostics`, operando **exclusivamente** sobre `oracles/` y `S1_DEV`.
- **Batería obligatoria en `oracles/` (verdad terreno conocida):**
  1. *Recuperación positiva (Sensibilidad):* sobre trayectorias sintéticas con muestreo electoral irregular (`dt ~ Uniform(2.5, 4.5)` años), ruido calibrado al `SNR_dB` real de `Gate 1` y shocks puntuales, el motor debe recuperar con precisión:
     - Oscilador amortiguado / Termostato lineal acoplado (`L_z` correcto en `>= 90%` de réplicas, error de período `< 15%`).
     - Ciclo límite no lineal autosostenido (tipo Van der Pol / Stuart-Landau) y geometría de herradura en `(I, P)`.
  2. *Inmunidad contra falsos ciclos (Especificidad Anti-Slutsky-Yule):* al inyectar `1,000` realizaciones de **hipótesis nula pura** —paseo aleatorio con deriva, ruido rojo `AR(1)` ($\rho_1 \in [0.5, 0.95]$) y proceso Ornstein-Uhlenbeck 1D escalar sin acoplamiento rotacional, muestreados con los mismos `t_years` irregulares reales—, la tasa de falsos positivos declarando "ciclo orbital / quiralidad significativa $L_z \neq 0$ / ciclo límite SINDy" **debe ser estrictamente `< 5%` (`FPR <= 0.05`)**.
- **Criterio de salida de `Gate 2`:** superar simultáneamente sensibilidad (`>= 85–90%`) e inmunidad anti-Slutsky-Yule (`FPR <= 0.05`) en el Oráculo, verificar estabilidad numérica en `S1_DEV`, y sellar `docs/PREREGISTRO_v1.json` + `docs/PREREGISTRO_v1.sha256`.

### Compuerta 3 (`Gate 3`) — Contraste Científico Ciego (`S2_OOS` y `S3_ERA`) `[v1.0]`
- **Regla de hierro:** **Prohibido modificar código del motor, umbrales o preprocesamiento (`zero retuning`).** Se ejecuta una única corrida maestra reproducible para contrastar las hipótesis formales y responder las 5 Preguntas Empíricas Clave del `Manifiesto.md` (§6).
- **Pruebas formales de hipótesis:**
  1. **Test `H1a` (Existencia de Ciclo y Rotación frente a `H0` `[v1.0]`):** Contraste de período orbital, discriminante elíptico de Fitzgibbon y magnitud de momento angular $|L_z|$ contra `1,000` realizaciones nulas adaptadas a la geometría del reloj con corrección **`Benjamini-Hochberg FDR` (`q < 0.05`)**:
     - *Si el tramo es de Malla Uniforme (`CV_dt < 0.05`):* *surrogates* **`IAAFT`** (*Iterative Amplitude Adjusted Fourier Transform*) más `AR(1)` paramétrico.
     - *Si el tramo es de Malla Irregular / Electoral (`CV_dt >= 0.05`):* **procesos Ornstein-Uhlenbeck en tiempo continuo (`dX_t = -θ(X_t - μ)dt + σ dW_t`) discretizados exactamente en los pasos observados `Δt_i`**, complementados con ***block bootstrap* temporal con bloques de duración fija en años**.
  2. **Test `H1b` (Quiralidad Política y Sincronización):** Signo estadísticamente consistente de $L_z$ (errores robustos `HAC` / *block bootstrap* temporal por *spell*), acoplamiento de fase inter-país en `WEST_DEM` / paneles y test de cambio estructural o aceleración en `S3_ERA` (`1996–2026`).
  3. **Test `H1c` (Geometría de los Extremos):** Prueba cuadrática/cónica y topológica en el plano `(Centro Ideológico I, Polarización/Coerción P)` evaluando si la tensión crece simétricamente hacia ambos polos ($\partial^2 P / \partial I^2 > 0$ con `q < 0.05`).
  4. **Test `H1d` (Sismógrafo 2D frente a Baselines 1D — solo variables `Tipo A`):** Evaluación estrictamente causal (`cut_t < crisis_t`) de `Re(λ_max)` y apertura hiperbólica de Fitzgibbon frente a `Scheffer AR(1)` y varianza móvil antes de quiebres institucionales o realineamientos mayores.

> **Criterio de éxito científico del proyecto:** No exigimos que la naturaleza obedezca el `100%` de nuestra intuición inicial; exigimos que la prueba en `Gate 3` tenga **poder estadístico real e inmunidad contra artefactos** para distinguir con certeza qué partes del ciclo ideológico son leyes dinámicas genuinas, qué partes son espirales con deriva histórica y dónde mandan los choques exógenos.

---

## 6. `[v1.0]` Registro de Cambios Normativos (`v0.1 → v1.0`)

| Sección | Cambio incorporado en `v1.0` | Evidencia empírica del piloto / Justificación arquitectónica |
| :--- | :--- | :--- |
| **§4.1** | Regla compuesta `RC`: `v2x_regime >= 1 AND v2x_polyarchy >= 0.25` (respaldo pre-1900 `e_lexical_index >= 3`), `R2` como sensibilidad y `n_parties >= 2`. | En `COL 1949–1957` (dictadura de Rojas Pinilla), `v2x_regime` seguía en `1.0` con `polyarchy = 0.097`; `RC` corta dictaduras de fachada conservando `COL 1959–2025`, `ESP 1977–2025` y `USA 1789–2025`. |
| **§2 `M4` y §3.1** | *Regla Anti-Tony-Blair*: prohibición de `static_party` (`ParlGov left_right`) como ideología primaria; restricción de `ParlGov` a datos `Tipo A`; auditoría de licencias. | En `GBR 1970–2019`, `ParlGov left_right` tuvo correlación `r = -0.067` (anual) / `-0.115` frente a `V-Party`, situando a Blair `1997` a la izquierda de Corbyn `2017`. |
| **§3.1 y §4.4** | Canal ideológico anual nativo en `V-Dem` (`VDEM_IDEOL` y agregados) con signo validado + puente trans-reloj en convergencia (`SINGLE_ELECTORAL_SOURCE` vs `CONSTRUCT_FAILED`). | `(v2cacamps, v2x_polyarchy)` carecía de dirección izquierda-derecha para la Pregunta #1; el puente anual–electoral evita auto-bloquear a América Latina cuando falta `MARPOR` manual. |
| **§2 `M5`** | `SNR_dB` por `state_se` cuando exista; `GSJS` restringido a `mean(Δt) <= 1.0` sin `se_t` (`NO_EVALUABLE` en `mean(Δt) > 1.0`); `N_eff` *detrended* OLS con piso `2.0` y `BIC` sobre residuos en `Gate 2`. | `GSJS` en reloj electoral (`Δt ≈ 4`) medía curvatura de alternancia en vez de ruido, rechazando erróneamente `COL_VPARTY` (`-106 dB`) y `GBR_VPARTY` (`-2.5 dB`); la deriva secular hundía `N_eff < 1`. |
| **§2 `M3`** | Colapso conjunto `LOCF` restringido a fuentes `step_hold_by_design = True`; preservación de mesetas anuales reales (`V-Dem`) + bandera `CHANNEL_STEP_WARNING`. | Colapsar años estables en `GBR_VDEM` destruía la malla uniforme (`126 → 68` obs., `Max_Gap = 13` años) y borraba el tiempo de residencia en equilibrio. |
| **§2 `M1`, `M2`, `M6`** | `ESPECTRAL` en `Span >= 45.0` (`N_obs >= 14` electoral / `>= 45` anual), `PANEL` en `Span >= 25.0, N_obs >= 10`; `Gap_Limit` `3.0 / 6.0 / 8.0`; `Boundary_Mass` al `10%`. | Preserva democracias de Tercera Ola (`ESP 1977–2025`, `Span = 48.0`), explicita el reloj bienal legislativo (`Voteview`) y captura compresión de techo en `[0.88, 0.93]`. |
| **§4.2, §4.3, §4.4** | Un solo reloj por `.npz`, campos `state_se` y `year_ref`, `exog_shock_flag` de 4 bits, universo de `48` países (`CEE_8` fuera de `WEST_DEM`) y agregados `UNBALANCED_RC` + `BALANCED_FIXED`. | Elimina desplazamientos visuales de fin de año (`2025-12-31 → 2026.00`), propaga incertidumbre y controla el sesgo de composición por olas democratizadoras. |
| **§5** | `S1_DEV = {USA, GBR, CRI, SWE, NLD, DEU}` en `1945–1995`, herencia estricta de cuarentena en `load_for_gate("G2")` y nulos OU continuos + *block bootstrap* cuando `CV_dt >= 0.05`. | Incorpora representación latinoamericana en calibración manteniendo `ESP`, `COL` y `1996–2026` vírgenes, y evita aplicar `IAAFT` Fourier sobre mallas irregulares. |
