# Especificación de Calidad de Datos, Causalidad y Compuertas Experimentales (`v0.1`)

> **Estado:** Borrador normativo para revisión conjunta (Fase 1A) — previo a cualquier descarga o script de ETL.  
> **Propósito:** Establecer un contrato matemático y auditable que normalice fuentes políticas heterogéneas sin fabricar ciclos artificiales, fugas de futuro (*look-ahead bias*) ni falsos grados de libertad.

---

## 1. El Problema Físico de los Datos Políticos

A diferencia de los mercados líquidos (`OHLCV` uniforme, miles de observaciones diarias y ruido casi blanco en retornos), las series históricas políticas e ideológicas presentan cinco trampas estructurales que destruirían cualquier análisis cinemático si no se controlan antes de modelar:

1. **Relojes incompatibles y muestreo irregular:** coexistencia de series anuales (`dt = 1`), bienales (`dt = 2`) y electorales irregulares (`dt ∈ [1.5, 6.0]` años).
2. **Relleno silencioso (*step-function / forward-fill*):** bases anuales que repiten exactamente el mismo valor del gobierno o parlamento durante 4 años hasta la siguiente elección, falseando derivadas (`dx/dt = 0`) e inflando el tamaño muestral.
3. **Discontinuidades de régimen:** guerras civiles, dictaduras intermedias, ocupaciones o particiones territoriales donde el espacio político deja de existir o cambia de identidad institucional.
4. **Contaminación retrospectiva (*look-ahead* de codificación):** índices estimados mediante modelos globales (ej. IRT bayesiano a historia completa) donde el valor asignado a `1930` utiliza información de `1940`.
5. **Compresión de frontera (escalas acotadas):** índices encerrados en `[0, 1]` o `[-1, +1]` donde acercarse al borde frena mecánicamente la velocidad, imitando una fuerza restauradora inexistente.

---

## 2. Las 6 Métricas Cuantitativas de Calidad (`M1`–`M6`)

Toda serie candidata `(país, variable, fuente)` será auditada automáticamente mediante seis métricas objetivas calculadas **por tramo continuo (*spell*)**:

### `M1` — Longitud Efectiva y Resolución Orbital (`N_obs`, `Span_yr`, `R_ciclos`)
Evalúa si el tramo contiene suficiente historia genuina para distinguir una oscilación real de una simple deriva lineal o cuadrática.
- **`N_obs`**: conteo de observaciones genuinas (excluyendo valores repetidos por *forward-fill*, véase `M3`).
- **`Span_yr`**: duración temporal del tramo en años exactos (`t_end - t_start`).
- **`R_ciclos = Span_yr / T_ref`**: número de períodos de referencia observables (tomando `T_ref = 25` años como escala típica generacional/electoral).
- **Criterios de aceptación:**
  - *Nivel Espectral / Ciclo Completo:* `Span_yr >= 50.0` años (`R_ciclos >= 2.0`) y `N_obs >= 20`.
  - *Nivel Retrato de Fase Local / Panel Multi-país:* `Span_yr >= 25.0` años y `N_obs >= 12` por *spell*, siempre que el panel agregado supere `sum(N_obs) >= 400`.

### `M2` — Regularidad Temporal y Brechas (`CV_dt`, `Max_Gap_yr`)
Caracteriza la geometría del reloj de muestreo sobre las diferencias `Δt_i = t_i - t_{i-1}` (en años exactos `float64`).
- **`CV_dt = std(Δt) / mean(Δt)`**: coeficiente de variación del paso temporal.
- **`Max_Gap_yr = max(Δt_i)`**: mayor silencio observacional dentro de un mismo *spell*.
- **Reglas operativas:**
  - Si `CV_dt < 0.05`: se clasifica como **Malla Uniforme** (apta para `rFFT` con ventana de Hann y diferencias equidistantes).
  - Si `CV_dt >= 0.05`: se clasifica como **Malla Irregular / Electoral** (prohibido usar `rFFT` directa; exige periodograma de **Lomb-Scargle**, splines continuos sobre `t_years` exacto y cuadratura **Weak-SINDy** ponderada por `Δt`).
  - Si `Δt_i > Gap_Limit` (`3.0` años en series anuales o `10.0` años en series electorales): **se prohíbe puentear la brecha** y la serie se divide obligatoriamente en dos *spells* independientes (Sección 4).

### `M3` — Pureza Observacional y Detección de Escalones Ocultos (`Pct_Genuine`, `Flatline_Ratio`)
Detecta interpolaciones previas o arrastre del último valor observado (`LOCF`) frecuente en paneles politológicos anuales.
- **`Flatline_Ratio`**: fracción de incrementos consecutivos con `|x_i - x_{i-1}| <= 1e-12`.
- **`Linear_Artifact_Ratio`**: fracción de ternas consecutivas con segunda diferencia exacta `|(x_{i+1} - x_i)/(t_{i+1} - t_i) - (x_i - x_{i-1})/(t_i - t_{i-1})| <= 1e-10` (delator de interpolación lineal previa en la fuente).
- **Criterio de aceptación y saneamiento:**
  - Si `Linear_Artifact_Ratio > 0.05`, se rechaza la versión interpolada y se exige acudir a los puntos nodales crudos de la fuente.
  - Si `Flatline_Ratio > 0.25` en una serie declarada como "anual" (ej. composición ideológica de gabinete constante entre elecciones), el ETL **debe des-duplicar la serie extrayendo únicamente los instantes reales de cambio/elección**, preservando `Pct_Genuine = 100%`.

### `M4` — Integridad Causal (`Causal_Class`: `Tipo A` vs. `Tipo B`)
Clasifica el proceso generador de la medición respecto a la flecha del tiempo (detallado en la Sección 3).
- **`Tipo A` (Causal / Contemporánea estricta):** apta para el **Modo Predictivo / Sismógrafo *Walk-Forward*** y para el **Modo Estructural**.
- **`Tipo B` (Retro-codificada / Latente de ventana completa):** apta **únicamente para el Modo Estructural / Topológico Retrospectivo**; bloqueada por diseño para cualquier métrica de anticipación causal (`ROC-AUC` pre-quiebre) salvo que exista versión *vintage* fechada antes del corte.

### `M5` — Relación Señal-Ruido y Grados de Libertad Efectivos (`SNR_dB`, `N_eff`)
Evita confundir micro-ruido de medición con giros dinámicos y corrige la inflación estadística por alta autocorrelación.
- **Varianza de ruido local (`σ²_noise`):** estimada mediante diferencias de segundo orden normalizadas para paso variable (estimador tipo Gasser-Sroka-Jennen-Steinmetz sobre ternas `(t_{i-1}, t_i, t_{i+1})`), frente a la varianza total `σ²_total`:
  $$\mathrm{SNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\max(\sigma^2_{\mathrm{total}} - \sigma^2_{\mathrm{noise}},\, 10^{-12})}{\max(\sigma^2_{\mathrm{noise}},\, 10^{-12})}\right)$$
- **Grados de libertad efectivos de Bretherton (`N_eff`):**
  $$N_{\mathrm{eff}} = N_{\mathrm{obs}} \cdot \frac{1 - \rho_1}{1 + \rho_1}$$
  donde `ρ_1` es la autocorrelación de orden 1 ajustada al espaciado medio (`clip(ρ_1, 0.0, 0.98)`).
- **Criterios de uso:**
  - Series con `SNR_dB < 0 dB` (ruido mayor que la varianza estructural) quedan descartadas como canales primarios de estado.
  - Toda penalización de complejidad `BIC` en `SINDy/WSINDy` y todo test de correlación entre canales debe emplear `N_eff` en lugar de `N_obs` nominal.

### `M6` — Compresión de Frontera en Escalas Acotadas (`Boundary_Mass`, `Scale_Topology`)
Detecta si una variable vive en un intervalo cerrado `[a, b]` (ej. `[0, 1]` en índices V-Dem, `[-1, +1]` en `DW-NOMINATE`, `[-100, +100]` en `MARPOR rile`) y sufre saturación cerca de los topes.
- **`Boundary_Mass`**: fracción de observaciones situadas en el `5%` inferior (`x <= a + 0.05(b - a)`) o en el `5%` superior (`x >= b - 0.05(b - a)`).
- **Regla de transformación geométrica:**
  - Si la variable tiene soporte teórico acotado `[a, b]` y `Boundary_Mass > 0.10`, el motor evaluará en paralelo la coordenada proyectada al espacio tangente no acotado $\mathbb{R}$ mediante transformación `logit` reescalada (con encogimiento de Smithson-Verkuilen $\varepsilon = 1 / (2 N_{\mathrm{obs}})$ para evitar $\pm\infty$):
    $$u = \ln\!\left(\frac{\tilde{p}}{1 - \tilde{p}}\right), \qquad \tilde{p} = \frac{N_{\mathrm{obs}} - 1}{N_{\mathrm{obs}}}\left(\frac{x - a}{b - a}\right) + \frac{1}{2 N_{\mathrm{obs}}}$$
  - **Objetivo físico:** verificar que cualquier elipse cerrada o fuerza restauradora detectada no sea un espejismo mecánico de chocar contra `0` o `1`.

---

## 3. Clasificación Causal Estricta: Variables `Tipo A` vs. `Tipo B`

Para sostener rigor de publicación académica, prohibimos mezclar sin etiqueta observaciones contemporáneas con reconstrucciones históricas *ex-post*:

| Atributo | **Categoría `Tipo A` — Contemporáneas / Causales** | **Categoría `Tipo B` — Retro-codificadas / Globales** |
| :--- | :--- | :--- |
| **Definición formal** | El dato $x(t)$ fue generado, publicado o calculado usando **exclusivamente** información disponible en o antes del instante $t$ ($\mathcal{F}_t$-medible). | El dato $x(t)$ incorpora juicios de expertos posteriores a $t$ o parámetros latentes ajustados sobre toda la muestra $[t_0, T]$ ($\mathcal{F}_T$-medible). |
| **Ejemplos esperados** | Cuotas reales de voto por partido (`ParlGov`), conteos brutos de categorías en programas impresos el día de la elección (`MARPOR` crudo), encuestas agregadas en ventana causal (`Stimson Mood` filtrado causal), frecuencia léxica en textos fechados en $t$, escalado legislativo re-estimado en ventana expansiva $\le t$. | Índices `V-Dem` estimados por modelo IRT bayesiano sobre `1789–2025` completo; coordenadas `DW-NOMINATE` estándar de carrera completa (donde el modelo impone trayectoria lineal sobre toda la vida del legislador); PIB histórico reconstruido retrospectivamente. |
| **Usos permitidos** | 1. Topología de espacio de fases, períodos orbitales, quiralidad $L_z$ y descubrimiento de EDOs (`WSINDy`).<br>2. **Sismógrafo causal *walk-forward*** (`Re(λ)` y Fitzgibbon estrictamente en $t < t_{\mathrm{crisis}}$ frente a `Scheffer AR(1)`). | 1. Topología histórica de largo alcance (`1789–2025`), prueba de ciclos seculares, geometría de herradura y quiralidad macro-histórica $L_z$.<br>2. Contraste estructural frente a modelos nulos *surrogate* (`IAAFT`). |
| **Usos PROHIBIDOS** | Ninguno (si supera `M1–M6`). | **Prohibido** presentar `ROC-AUC` de alerta temprana "predictiva" sobre crisis pasadas como si un observador vivo en el año $t$ hubiera dispuesto del número exacto post-IRT, salvo que se re-estime causalmente o se contraste contra un proxy `Tipo A`. |

---

## 4. Regla de *Spells* Continuos sin Interpolación y Contrato `PoliStateTensor`

### 4.1 Definición de *Spell* (Tramo Institucional Continuo)
Una serie nacional **no** es una línea ininterrumpida desde 1789 hasta hoy si el régimen competitivo colapsó en medio (ej. Alemania `1933–1948`, Chile `1973–1989`, España `1939–1976`).
1. Cada país $c$ se descompone en uno o más **tramos continuos (*spells*)** identificados como `spell_id = "<ISO3>_S<k>"` (ej. `DEU_S1`, `DEU_S2`, `CHL_S1`, `CHL_S2`).
2. Un *spell* se corta obligatoriamente cuando ocurre cualquiera de estas condiciones:
   - Brecha temporal entre observaciones genuinas `Δt_i > Gap_Limit` (`M2`).
   - Suspensión del mecanismo generador del dato (ej. clausura parlamentaria o elecciones no competitivas cuando la variable mide competencia partidista).
   - Ruptura de soberanía o cambio mayor de fronteras que invalide la continuidad del electorado (ej. partición imperial o reunificación, salvo empalme documentado y auditado).
3. **Cero puentes entre *spells*:** Ningún spline, derivada finita, ventana espectral ni test `WSINDy` puede cruzar la frontera entre `S1` y `S2`. En el aprendizaje de ecuaciones en panel (`Pooled WSINDy`), las funciones de prueba (*test functions*) tienen soporte compacto estrictamente contenido dentro de cada *spell*.

### 4.2 Prohibición Absoluta de Interpolación en el ETL
- El ETL jamás rellena años intermedios mediante interpolación lineal, *cubic spline*, `ffill` ni medias móviles.
- Toda fecha electoral o legislativa se convierte a **año fraccional exacto en `float64`**:
  $$t_{\mathrm{years}} = \mathrm{year} + \frac{\mathrm{day\_of\_year} - 0.5}{\mathrm{days\_in\_year}}$$
  *(Si la fuente es estrictamente anual agregada, se asigna por convención explícita `year + 0.5` o cierre de año según el diccionario oficial de la fuente).*

### 4.3 Esquema Canónico `PoliStateTensor` (`data/canonical/`)
Cada *spell* validado se serializa en formato dual: tabla maestra `.parquet` para inspección documental y archivo `.npz` contiguo (`np.float64 C_CONTIGUOUS`) para `politopus/`:

| Campo en `.npz` | Tipo y Forma | Descripción |
| :--- | :--- | :--- |
| `t_years` | `float64 (N,)` | Instante exacto de cada observación genuina (estrictamente creciente: `Δt_i > 0`). |
| `dt_prev` | `float64 (N,)` | Paso temporal desde la observación previa (`NaN` o `0.0` en `i = 0`). |
| `state_raw` | `float64 (N, D)` | Canales observados en su escala original sin suavizar (`D >= 2`). |
| `state_unbounded` | `float64 (N, D)` | Canales transformados a $\mathbb{R}$ cuando `M6` lo exija (idéntico a `state_raw` si ya es libre). |
| `exog_shock_flag` | `uint8 (N,)` | Máscara binaria de choques exógenos mayores predefinidos (Guerras Mundiales, pandemia global, shock sistémico externo). |
| `metadata_json` | `str (UTF-8)` | Diccionario serializado con `country_iso3`, `spell_id`, `source_ids`, `causal_class` (`A` o `B`), hashes `SHA-256` de `data/raw` y vector completo de métricas `M1–M6`. |

---

## 5. Protocolo de las 3 Compuertas (`Gates`) — Cómo Iterar sin *p-hacking*

Para investigar con libertad ingenieril sin fabricar falsos descubrimientos ni caer en el **efecto Slutsky-Yule** (donde suavizar un paseo aleatorio `AR(1)` produce oscilaciones aparentes y bucles espurios en `(x, dx/dt)`), el proyecto se rige por tres compuertas secuenciales:

```text
[Gate 1: Calidad ETL]  ──►  [Gate 2: Oráculo Sintético + S1_DEV]  ──►  🔒 SHA-256  ──►  [Gate 3: Contraste Ciego S2_OOS / S3_ERA]
  (Iteración libre)             (Iteración libre del motor)           (Congelación)          (1 sola corrida sin re-ajuste)
```

### Compuerta 1 (`Gate 1`) — Auditoría y Certificación del ETL
- **Qué se permite iterar:** conectores de descarga, limpieza de valores perdidos, corte de *spells*, des-duplicación de *forward-fill* (`M3`) y emparejamiento de canales conjugados `(X, Y)`.
- **Criterio objetivo de salida:**
  1. Catálogo `docs/DATA_CATALOG.md` y auditoría empírica de `M1–M6` completados sobre al menos `3` fuentes independientes de Tier 1.
  2. `100%` de *spells* aceptados cumplen `Linear_Artifact_Ratio == 0`, `Δt_i > 0` estricto, etiqueta `Tipo A/B` verificada y trazabilidad `SHA-256` desde `data/raw/` hasta `data/canonical/`.
  3. Partición fija y documentada de estratos antes de tocar el motor:
     - **`S1_DEV` (Calibración):** subconjunto acotado (ej. `5–6` democracias de referencia en ventana parcial `1945–1995`).
     - **`S2_OOS` (Países Vírgenes):** resto de democracias del panel nunca vistas durante el ajuste del motor (`>= 70%` de los países).
     - **`S3_ERA` (Eras Históricas en Reserva):** tramos pre-1945 (`1789–1939`) y era digital reciente (`1996–2026`) reservados para contraste fuera de época (incluyendo la prueba de cambio de quiralidad $L_z$ con internet/redes sociales).

### Compuerta 2 (`Gate 2`) — Oráculo Sintético Anti-Slutsky-Yule y Calibración en `S1_DEV`
- **Qué se permite iterar:** método de suavizado causal/no-causal en malla irregular (`blender` adaptado), detección de rupturas, hiperparámetros de `WSINDy / E-SINDy`, umbrales `BIC` con `N_eff` y diagnósticos de `TopologyDiagnostics`.
- **Batería obligatoria en `oracles/` (verdad terreno conocida):**
  1. *Recuperación positiva (Sensibilidad):* sobre trayectorias sintéticas con muestreo electoral irregular (`dt ~ Uniform(2.5, 4.5)` años), ruido calibrado al `SNR_dB` real de `Gate 1` y shocks puntuales, el motor debe recuperar con precisión:
     - Oscilador amortiguado / Termostato lineal acoplado (`L_z` correcto en `>= 90%` de réplicas, error de período `< 15%`).
     - Ciclo límite no lineal autosostenido (tipo Van der Pol / Stuart-Landau) y geometría de herradura en `(I, P)`.
  2. *Inmunidad contra falsos ciclos (Especificidad Anti-Slutsky-Yule):* al inyectar `1,000` realizaciones de **hipótesis nula pura** —paseo aleatorio con deriva, ruido rojo `AR(1)` ($\rho_1 \in [0.5, 0.95]$) y proceso Ornstein-Uhlenbeck 1D escalar sin acoplamiento rotacional, muestreados con los mismos `t_years` irregulares reales—, la tasa de falsos positivos declarando "ciclo orbital / quiralidad significativa $L_z \neq 0$ / ciclo límite SINDy" **debe ser estrictamente `< 5%` (`FPR <= 0.05`)**.
- **Criterio de salida de `Gate 2`:** superar simultáneamente sensibilidad (`>= 85–90%`) e inmunidad anti-Slutsky-Yule (`FPR <= 0.05`) en el Oráculo, verificar estabilidad numérica en `S1_DEV`, y sellar `docs/PREREGISTRO_v1.json` + `docs/PREREGISTRO_v1.sha256`.

### Compuerta 3 (`Gate 3`) — Contraste Científico Ciego (`S2_OOS` y `S3_ERA`)
- **Regla de hierro:** **Prohibido modificar código del motor, umbrales o preprocesamiento (`zero retuning`).** Se ejecuta una única corrida maestra reproducible.
- **Pruebas formales de hipótesis que responderán al `Manifiesto.md`:**
  1. **Test `H1a` (Existencia de Ciclo y Rotación frente a `H0`):** Contraste de período orbital, discriminante elíptico de Fitzgibbon y magnitud de momento angular $|L_z|$ en datos reales contra `1,000` *surrogates* **`IAAFT`** (*Iterative Amplitude Adjusted Fourier Transform*, que preservan distribución exacta y espectro de potencia lineal 1D pero destruyen el acoplamiento de fase no lineal) y contra *surrogates* `AR(1)` paramétricos, con corrección **`Benjamini-Hochberg FDR` (`q < 0.05`)**.
  2. **Test `H1b` (Quiralidad Política — ¿Quién empuja a quién?):** Signo estadísticamente consistente de $L_z$ (con errores estándar robustos `HAC` / *block bootstrap* por *spell*) en el plano `(Mood Ciudadano, Ideología de Élite/Gobierno)`, y test estructural de inversión o aceleración en `S3_ERA` post-redes sociales.
  3. **Test `H1c` (Geometría de los Extremos):** Prueba cuadrática/cónica y topológica en el plano `(Centro Ideológico I, Polarización/Coerción P)` evaluando si la tensión crece simétricamente hacia ambos extremos ($\partial^2 P / \partial I^2 > 0$ con `q < 0.05`).
  4. **Test `H1d` (Sismógrafo 2D frente a Baselines 1D — solo variables `Tipo A`):** Evaluación estrictamente causal (`cut_t < crisis_t`) de `Re(λ_max)` y apertura hiperbólica de Fitzgibbon frente a `Scheffer AR(1)` y varianza móvil antes de quiebres institucionales o realineamientos mayores.

> **Criterio de éxito científico del proyecto:** No exigimos que la naturaleza obedezca el 100% de nuestra intuición inicial; exigimos que la prueba en `Gate 3` tenga **poder estadístico real e inmunidad contra artefactos** para distinguir con certeza qué partes del ciclo ideológico son leyes dinámicas genuinas, qué partes son espirales con deriva histórica y dónde mandan los choques exógenos.
