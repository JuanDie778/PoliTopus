# Pliego Técnico y Orden de Trabajo — `Gate 1 v1.2` (`USA Gold-Standard Lab`)

> **Destinatario:** Agente Principal de Ingeniería ETL (`etl/`)  
> **Emisor:** Auditor Independiente de Datos, Analista EDA y Arquitecto de Features (*Data Steward*)  
> **Estado normativo:** Especificación ejecutiva aprobada (`P1 = Opción B`, `P2 = Dos oleadas + Anexo v1.3`, `4` ajustes obligatorios).  
> **Artefactos hermanos legibles por máquina:**  
> - Contratos declarativos de fuentes y familias: [`gate1_v1_2_family_contracts.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/gate1_v1_2_family_contracts.json)  
> - Auditoría empírica de viabilidad en `USA <= 1995`: [`pliego_v1_2_feasibility.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/pliego_v1_2_feasibility.json) (script [`run_pliego_v1_2_feasibility.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_pliego_v1_2_feasibility.py))  
> - Diagnóstico estratégico previo: [`USA_GOLD_STANDARD_MASTERPLAN.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/USA_GOLD_STANDARD_MASTERPLAN.md) y [`usa_gold_lab_audit_v1_1.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/usa_gold_lab_audit_v1_1.json)

---

## §1. Propósito, Estrategia por Oleadas y Resumen de Viabilidad (`USA <= 1995`)

El diagnóstico forense de `Gate 1 v1.1 → Gate 2C` ([`s1dev_calibration.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate2/s1dev_calibration.json)) demostró que evaluar a EE. UU. con solo `house_lr_center` y `Mood` bienal en `1945–1995` pierde el péndulo por cinco razones acopladas: (1) la hegemonía demócrata en la Cámara (`23/26` Congresos en `1945–1995` y `90.48%` de gobierno dividido en `DPI2023` `1975–1995`) inmovilizó a `house_lr_center` en `[-0.1434, +0.0621]` mientras la Casa Blanca rotó `6` veces; (2) `USA_THERMOSTAT_BIENNIAL` (`42` años / `N=22`) queda por debajo del umbral `WSINDy` (`N >= 28`) y del horizonte conjunto `GLS ↔ WSINDy`; (3) faltan series `Tipo A` de desgaste ejecutivo, voto popular, aprobación presidencial (`Gallup`) y polarización afectiva; (4) `H1c` se evaluó sobre la media cameral en lugar de los polos partidistas (`P10`/`P90`, `dim2`); y (5) el tramo histórico `USA 1857–1944` estaba bloqueado en `S3_ERA`.

Para destrabar el laboratorio de EE. UU. sin retrasar el ciclo por registros manuales ni contaminar los 47 países restantes ni el tramo moderno `1996–2026`, la ejecución de `Gate 1 v1.2` se divide en **dos oleadas + un anexo diferido**:

1. **Oleada `v1.2a` (Obligatoria e Inmediata — Cierre de `Gate 1 v1.2a`):**
   - **9 familias locales de Fase 1A ya verificadas en disco (`9/9` aprobadas `M1–M6` en `USA <= 1995`):** `F1`, `F2a`, `F2b`, `F3a`, `F3b`, `F4`, `F5`, `F6`, `F7`.
   - **2 familias abiertas de Fase 1B (`HTTP 200` verificados sin registro ni evasión):** `F8` (`Gallup` trimestral en UCSB APP) y `F9` (voto popular presidencial `1828–2024` en UCSB APP).
   - **Cierre obligatorio de los 2 defectos `[P0]` abiertos** en `etl/core/convergence.py` (`HUN` DPI override) y `etl/core/quality.py:328` (`n < 4` y años bisiestos en `GSJS`).
2. **Oleada `v1.2b` (Requiere Registro Académico o API Key en `.env`):**
   - `F10` (`ANES CDF 1948–2024`, depósito manual tras registro gratuito) y `F11` (`MARPOR/MPDS`, vía `MARPOR_API_KEY` o CSV manual).
3. **Anexo `v1.3` (Opcional / Diferido — NO bloquea `Gate 1 v1.2`):**
   - `F12` (`CAP Policy Topic Moods`) y `F13` (*Gentzkow-Shapiro-Taddy Congressional Record* `1873–2016`).

### Tabla Maestra de Viabilidad Empírica Verificada (`USA <= 1995`, Oleada `v1.2a`)

Todas las cifras de `<= 1995` proceden directamente de [`pliego_v1_2_feasibility.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/pliego_v1_2_feasibility.json):

| # | `family_id` | Reloj | Rango Global (L1) | Ventana `<= 1995` | `N_obs` (`<= 95`) | `Span` (`<= 95`) | `CV_dt` | `Max_Gap` | `M3` (`all`) | Veredicto `<= 1995` | `WSINDy (N>=28)` | Clase Tensor |
| :-: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `F1` | `USA_EXEC_COMPETITION_BIENNIAL` | `biennial` | `1857–2025` | `1857–1995` | `70` | `137.84y` | `0.0098` | `2.00y` | `True`* | **`ESPECTRAL`** | Sí (`70`) | `A` |
| `F2a` | `USA_VOTEVIEW_BICAMERAL_BIENNIAL` | `biennial` | `1857–2025` | `1857–1995` | `70` | `137.84y` | `0.0098` | `2.00y` | `True` | **`ESPECTRAL`** | Sí (`70`) | `B` |
| `F2b` | `USA_VOTEVIEW_TRIFECTA_BIENNIAL` | `biennial` | `1933–2025` | `1933–1995` | `32` | `61.84y` | `0.0146` | `2.00y` | `True` | **`ESPECTRAL`** | Sí (`32`) | `B` |
| `F3a` | `USA_PARTY_POLES_HOUSE` | `biennial` | `1857–2025` | `1857–1995` | `70` | `137.84y` | `0.0098` | `2.00y` | `True` | **`ESPECTRAL`** | Sí (`70`) | `B` |
| `F3b` | `USA_PARTY_POLES_SENATE` | `biennial` | `1857–2025` | `1857–1995` | `70` | `137.84y` | `0.0098` | `2.00y` | `True` | **`ESPECTRAL`** | Sí (`70`) | `B` |
| `F4` | `USA_MACRO_POLITY_ANNUAL` | `annual` | `1952–2024` | `1952–1995` | `44` | `43.00y` | `0.0000` | `1.00y` | `True`* | **`PANEL`** | Sí (`44`) | `B` (mixta `B,A,A`) |
| `F5` | `USA_MOOD_QUARTERLY` | `quarterly` | `1958–2024` | `1958Q4–1995Q4` | `149` | `37.00y` | `0.0000` | `0.25y` | `True`* | **`PANEL`** | Sí (`149`) | `B` (mixta `B,A,A`) |
| `F6` | `USA_HOUSE_POPVOTE_BIENNIAL` | `biennial` | `1900–2018` | `1900–1994` | `48` | `94.00y` | `0.0002` | `2.00y` | `True` | **`ESPECTRAL`** | Sí (`48`) | `A` |
| `F7` | `USA_INST_EROSION_ANNUAL` | `annual` | `1900–2025` | `1900–1995` | `96` | `95.00y` | `0.0000` | `1.00y` | `True` | **`ESPECTRAL`** | Sí (`96`) | `B` |
| `F8` | `USA_EXEC_APPROVAL_QUARTERLY` *(1B)* | `quarterly` | `1941–2025` | `1945Q3–1995Q4` *(spell)* | ~`202` | `50.25y` | ~`0` | `<=1.0y` | *Pend. ingesta* | **`ESPECTRAL`** *(proy.)* | Sí | `A` |
| `F9` | `USA_PRES_ELECTION_INCUMBENCY` *(1B)* | `electoral` | `1828–2024` | `1828–1992` | `42` | `164.00y` | ~`0` | `4.00y` | *Pend. ingesta* | **`ESPECTRAL`** *(proy.)* | Sí | `A` |

> *Nota sobre `M3`:* El asterisco (`*`) indica exención normativa explícita (`deterministic_counter = True`) exclusivamente en los canales en diente de sierra (`sawtooth`), cuya razón lineal bruta medida es `0.3235` (`F1`), `0.2619` (`F4`) y `0.3741` (`F5`) — prohibidos en derivadas `WSINDy` (`wsindy_derivative_allowed = False`). Los acumuladores exponenciales causales continuos (`exec_exp_stock_d8yr` y `bipartisan_exec_stock_d8yr`) obtuvieron `Linear_Artifact_Ratio = 0.0000` y `Flatline_Ratio = 0.0000`.

---

## §2. Contratos Técnicos por Familia (`F1–F13`)

Todos los parámetros exactos, cotas (`scale_bounds`), reglas de anclaje temporal y pares de convergencia residen en formato legible por máquina en [`gate1_v1_2_family_contracts.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/gate1_v1_2_family_contracts.json). A continuación se fijan las reglas normativas críticas de cada familia.

### 2.1 Ajuste Obligatorio #3 — Regla Anti-Tony-Blair pre-1933 (`F1`, `F6`, `F9`) y Separación `F2a`/`F2b`

1. **Prohibición de signo fijo `Rep=+ / Dem=-` pre-1933 en canales `Tipo A`:** Antes del realineamiento del *New Deal* (`1933-03-04`), "Demócrata" y "Republicano" no mantienen polaridad estable Izquierda/Derecha comparable a la era moderna. En consecuencia:
   - Todo canal `Tipo A` que arranque antes de `1933` (`F1`, `F6`, `F9`) **debe declararse con `ideology_kind = "none"`**.
   - La señal principal de desgaste e incumbencia (`F1` y `F6`) se expresa **relativa al partido que ocupa la Casa Blanca** en la fecha del evento (márgenes `incumbent_wh_*` y `incumbent_wh_tenure_yr >= 0`, invariantes ante qué letra de partido sea derecha o izquierda).
   - El eje bipartidista puro `P_wh in {-1.0 Dem, +1.0 Rep}` (`bipartisan_exec_stock_d8yr` en `F1` y `bipartisan_rep_minus_dem_vote_margin_2p` en `F6`) mide **alternancia entre coaliciones nominativas** (`ideology_kind = "none"`), quedando terminantemente prohibido interpretarlo como "Derecha vs. Izquierda" antes de `1933`. Cualquier medición direccional Izquierda–Derecha pre-1933 en EE. UU. debe venir exclusivamente del escalado dinámico de votaciones nominales (`Voteview nominate_dim1`, `Tipo B`).
2. **Prohibición de reponderación silenciosa en `Voteview` (`F2a` vs. `F2b`):** La auditoría confirmó que en `C35..C104` faltan exactamente `5` puntuaciones presidenciales `nominate_dim1`: `[C40 (1867), C45 (1877), C46 (1879), C71 (1929), C72 (1931)]`. Reponderar en silencio a `0.50*Senate + 0.50*House` en esos 5 Congresos deformaría la varianza del tensor federal. Por ello se separa estrictamente:
   - **`F2a` (`USA_VOTEVIEW_BICAMERAL_BIENNIAL`, `1857–2025`, `N=70` en `<= 1995`):** canal legislativo bicameral continuo `(house_lr_center, senate_lr_center, house_center_dim2, senate_center_dim2)`, `0` huecos en toda la serie, convergencia verificada con `nokken_poole_dim1` (`r = 0.9978` Cámara, `r = 0.9922` Senado).
   - **`F2b` (`USA_VOTEVIEW_TRIFECTA_BIENNIAL`, `1933–2025`, `C73+`, `N=32` en `<= 1995`):** arranca en el `73.º` Congreso (`1933`), donde `32/32` Congresos `1933–1995` tienen Presidente con `nominate_dim1` finito (`0` ausentes). Fórmula exacta: `federal_supply_dim1 = 0.50*pres_nominate_dim1 + 0.25*senate_lr_center + 0.25*house_lr_center`, seleccionando para Presidente en Congresos con sucesión (`C79`, `C88`, `C93`) al titular inaugural al abrir el Congreso (`min(icpsr)` con `nominate_dim1` finito: FDR, JFK, Nixon — cero fuga de futuro).

### 2.2 Ajuste Obligatorio #4 — Diente de Sierra (`sawtooth`) vs. Acumulador Exponencial Causal ($\dot{D}$)

El contador con reinicio al cambiar el partido en la Casa Blanca (`incumbent_wh_tenure_yr`, `exec_signed_tenure_sawtooth`) presenta saltos bruscos de hasta `20+` años al cambiar de partido y rampas colineales dentro de cada mandato (`Linear_Artifact_Ratio = 0.2619`–`0.3741`). Aunque se exime en `M3` mediante `deterministic_counter = True`, **queda prohibido alimentar este canal a derivadas temporales crudas de `WSINDy` o splines** (`wsindy_derivative_allowed = False`); su uso autorizado en `Gate 2/3` es exclusivamente **`CCF` con rezagos, análisis de supervivencia / riesgo de alternancia (Q4) y condicionamiento de régimen**.

Para habilitar el modelado continuo `WSINDy` y las trayectorias en espacio de fases en `F1`, `F4`, `F5` y `F8`, cada familia incorpora un **stock causal suavizado por decaimiento exponencial** gobernado por la EDO lineal con ganancia estacionaria unitaria en `(-1, +1)`:

$$\dot{D}(t) = -\gamma \bigl(D(t) - I_{\mathrm{exec}}(t)\bigr), \qquad \gamma = \frac{\ln(2)}{\tau_{1/2}}, \quad \tau_{1/2} = 8.0\text{ años} \implies \gamma \approx 0.0866434\text{ año}^{-1}$$

equivalente a la forma normalizada $\dot{\tilde{D}} = -\gamma \tilde{D} + \gamma I_{\mathrm{exec}}$ con solución analítica exacta bajo retención de orden cero (*Zero-Order Hold*, cero discretización aproximada) entre transiciones exactas de mandato $t_k \to t_{k+1}$:

$$D(t) = e^{-\gamma (t - t_k)} D(t_k) + \bigl(1 - e^{-\gamma (t - t_k)}\bigr) I_{\mathrm{exec}}(t_k)$$

- **Semilla estrictamente causal:** en `F1` (`bipartisan_exec_stock_d8yr`, `ideology_kind = "none"`), se integra desde `1853-03-04` con `D = 0.0` (Pierce `Dem = -1.0`). En `F4`, `F5` y `F8` (`exec_exp_stock_d8yr`), se integra desde `1933-03-04` (`FDR Dem = -1.0`) con `D = 0.0` usando únicamente el historial pasado en `t_eval`.
- **Verificación empírica en `<= 1995`:** `Flatline_Ratio = 0.0000` y `Linear_Artifact_Ratio = 0.0000` tanto en anual (`F4`: `min = -0.8127`, `max = +0.5919`, `CCF(Mood_t, D_{t+6}) = +0.4715`) como en trimestral (`F5`: `min = -0.4469`, `max = +0.6050`, `CCF(Mood_t, D_{t+24q}) = +0.5381`) y bienal (`F1`: `min = -0.7123`, `max = +0.8125`).

### 2.3 Contratos Específicos de `F3`–`F9` (`Oleada v1.2a`) y `F10`–`F13`

- **`F3a / F3b` (`USA_PARTY_POLES_HOUSE` y `USA_PARTY_POLES_SENATE`, `1857–2025`, `Tipo B`):** 6 canales por cámara `(dem_median_dim1, rep_median_dim1, dem_p10_dim1, rep_p90_dim1, dem_iqr_dim2, rep_iqr_dim2)` sobre escaños deduplicados. `se_t` determinista asintótico basado en `MAD`: `1.2533 * sigma_MAD / sqrt(n_p)` (medianas), `1.7094 * sigma_MAD / sqrt(n_p)` (`P10/P90`) y `1.573 * sigma_MAD / sqrt(n_p)` (`IQR`). `SNR` verificado entre `+2.91 dB` y `+15.38 dB` (`measurement_se`).
- **`F4` (`USA_MACRO_POLITY_ANNUAL`, `1952–2024`, `annual`, Mixta `B, A, A`):** Ancla `year + 0.5`. En `<= 1995` cubre `1952–1995` (`Span = 43.0y < 45.0y`, `N = 44`), por lo que entra a `Gate 2` como **`PANEL`** con `N = 44 >= 28` suficiente para ajustar ecuaciones `WSINDy`; en `Gate 3` (`1952–2024`) alcanza `72.0y` (`ESPECTRAL`).
- **`F5` (`USA_MOOD_QUARTERLY`, `1958Q4–2024Q4`, `quarterly`, Mixta `B, A, A`):** Ancla `year + (q - 0.5) / 4.0`. El conector `stimson.py` debe usar conversión numérica estricta (`pd.to_numeric(..., errors="coerce")`) para descartar la fila resumen `'Average'` presente en el bloque trimestral de `Mood5224.xlsx`. En `<= 1995` (`1958Q4–1995Q4`) tiene `Span = 37.0y < 45.0y` y `N = 149` → **anotar explícitamente que entra a `Gate 2` como `PANEL` intra-mandato** (`ESPECTRAL` de `66.0y` en `Gate 3`).
- **`F6` (`USA_HOUSE_POPVOTE_BIENNIAL`, `1900–2018`, `biennial`, `Tipo A`):** Usa directamente `vparty.RData` (`v2pavote`) sin requerir `v2pariglef` (que empieza en 1970). En `1900–1994` (`N = 48`, `Span = 94.0y`, `0` huecos → `ESPECTRAL`) alcanza validez convergente `r = +0.8501` (`n = 48`) frente a `incumbent_wh_house_seat_margin` de `F1` del Congreso electo (`C = (year - 1788)//2 + 1`).
- **`F7` (`USA_INST_EROSION_ANNUAL`, `1900–2025`, `annual`, `Tipo B`):** Familia ligera de erosión institucional (Pregunta 5) con `(v2x_horacc, v2x_libdem)`.
  > **ADVERTENCIA CRÍTICA DE ESCALA (`M6`):** `v2x_horacc` en `vdem.RData` es una variable latente IRT **no acotada en $\mathbb{R}$** (`USA 1900–1995` oscila en `[1.215, 1.751]`, `has_sd = False`, `Flatline = 3.16%`, `SNR = 15.827 dB` vía `GSJS`). Debe declararse con **`channel_bounds = (None, (0.0, 1.0))`**. Si se pasara `(0.0, 1.0)` a `v2x_horacc`, el clipping/logit de `M6` colapsaría el canal (`Boundary_Mass = 1.0000`). Por el contrario, `v2x_libdem` (`[0.358, 0.809]`, `Flatline = 12.63%`, `SNR = 28.284 dB` vía `GSJS`) sí está acotada en `(0.0, 1.0)` y posee `v2x_libdem_sd`.
- **`F8` (`USA_EXEC_APPROVAL_QUARTERLY`, `1941–2025`, `quarterly`, `Tipo A`):** Promedio trimestral de aprobación neta `Approve - Disapprove` de Gallup (`UCSB APP`, 15 slugs `HTTP 200` verificados) emparejado con `(exec_exp_stock_qtr_d8yr, exec_signed_tenure_qtr_sawtooth)`. En `1941–1945` existen trimestres discontinuos bajo FDR; gracias a `Gap_Limit = 1.0y`, el algoritmo de *spells* cortará naturalmente si hay brecha mayor a 4 trimestres preservando intacto el *spell* principal `1945Q3–1995Q4` (`~50.25y`, `ESPECTRAL`).
- **`F9` (`USA_PRES_ELECTION_INCUMBENCY`, `1828–2024`, `electoral`, `Tipo A`):** Voto popular y votos electorales relativos al partido incumbente de la Casa Blanca (`ideology_kind = "none"` en todo el rango `1828+`, `42` elecciones `1828–1992`).
- **Oleada `v1.2b` (`F10` ANES `1948–2024`, `F11` MARPOR `1920/1948–2020`) y Anexo `v1.3` (`F12` CAP, `F13` CongRec GST):** Detalladas en [`gate1_v1_2_family_contracts.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/gate1_v1_2_family_contracts.json). Regla especial para `F13`: un puntaje léxico LASSO entrenado con el vocabulario de todo el siglo (`1873–2016`) es **`Tipo B`**; solo un vocabulario re-estimado en ventana expansiva hacia atrás tendría etiqueta `Tipo A`.

---

## §3. Actualizaciones Normativas a `docs/DATA_QUALITY_SPEC.md` (`v1.1 → v1.2`)

Preservar `docs/DATA_QUALITY_SPEC.md` actual como `docs/spec_history/DATA_QUALITY_SPEC_v1.1.md` + `.sha256` antes de sellar `v1.2` con estas 6 reglas:

1. **Reloj `quarterly`:** Incorporar `"quarterly"` a `VALID_CLOCKS` (`etl/core/tensor.py`), `GAP_LIMIT_BY_CLOCK["quarterly"] = 1.0` (`etl/core/spells.py`), y umbrales `M1` en `etl/core/quality.py`: `ESPECTRAL` exige `Span_yr >= 45.0` y `N_obs >= 120`; `PANEL` exige `Span_yr >= 25.0` y `N_obs >= 40`.
2. **Exención `M3` para contadores deterministas + semántica `exact_count` en `M5`:** Agregar atributo por canal `deterministic_counter: bool = False` y metadato obligatorio `wsindy_derivative_allowed: bool = True`. Cuando `deterministic_counter == True`, el canal queda exento del umbral `Linear_Artifact_Ratio <= 0.05` (pero debe fijar `wsindy_derivative_allowed = False`). En `M5`, añadir `se_semantics = "exact_count"` que devuelve `snr_status = "EXACT_DETERMINISTIC"`, `snr_method = "exact_count"`, `snr_db = None` sin rechazar el tensor ni disparar `IRT_LEVEL_SE_ONLY`.
3. **Tensores de clase causal mixta:** `TensorFamilySpec` puede declarar `channel_causal_classes: Tuple[str, ...]`. Si algún canal es `Tipo B`, el tensor hereda `causal_class = "B"` a nivel global, serializando `channel_causal_classes` en `metadata_json` para que los corredores `walk-forward` (`H1d`) filtren exclusivamente los canales `Tipo A`.
4. **Regla obligatoria de deduplicación de escaños en `Voteview` (`C35+`):**
   - *Cámara (`House`):* excluir delegados territoriales sin voto (`state_abbrev in {"DC", "PR", "VI", "GU", "AS", "MP", "PI"}`); excluir reemplazos con `occupancy >= 2`; deduplicar por `(congress, icpsr)` (cambios de partido intralegislatura) conservando el primer registro; y en distritos uninominales (`district_code < 98`), deduplicar por `(congress, state_icpsr, district_code)` ordenando por `occupancy` ascendente (`NaN -> 99`) e `icpsr` ascendente (primer titular electo), preservando distritos plurinominales *at-large* (`district_code >= 98`). Impacto verificado: en `C70..C104` pasa de mediana `443` (`max=455`) a mediana constitucional `434` (`max=437`), corrigiendo desplazamientos de margen hasta de `0.0274`.
   - *Senado (`Senate`):* excluir `occupancy >= 2`, deduplicar `(congress, icpsr)`, ordenar por `(occupancy, last_means != 1, icpsr)` y tomar como máximo `2` senadores iniciales por `(congress, state_icpsr)` (`min=92, med=98, max=100` en `C70..C104` frente a `110` sin deduplicar).
   - *Presidencia (`President`):* en `C73+` (`F2b`), seleccionar al titular inaugural (`min(icpsr)` con `nominate_dim1` finito).
5. **Cierre obligatorio de los 2 bugs `[P0]` abiertos desde `v1.1`:**
   - **`P0-1` (`etl/core/quality.py:328`):** Evaluar `if n < 4: -> insufficient_n` **antes** de la comprobación de reloj/paso; además, enrutar a `gsjs_temporal` mediante `clock in {"annual", "quarterly"} or mean_dt <= 1.05` (no `mean_dt <= 1.0 + 1e-6`, que en 2025 expulsó años bisiestos con `mean_dt = 1.00000125` a `irt_level_se_only`).
   - **`P0-2` (`etl/core/convergence.py`):** Evaluar primero si algún par continuo en el mismo eje presenta **inversión severa de signo** (`r <= -0.35`, `n >= 8`) **antes** de permitir que un par ordinal `corroborative_only=True` (`DPI`) otorgue `CONVERGENT_VALIDATED` (corrige el falso positivo de `HUN`: `vdem_annual` vs `vparty_election` `r = -0.579`).

---

## §4. Nueva Partición Anti-*p-hacking* (`P1 = Opción B`) y Atestación de No-Inspección

De acuerdo con la decisión **`P1 = Opción B`**, **únicamente la historia pre-1945 de EE. UU.** pasa al conjunto de desarrollo histórico (`S1_HIST_DEV`), manteniendo la historia pre-1945 de `{GBR, CRI, SWE, NLD, DEU}` completamente blindada en cuarentena (`S3_PRE1945_QUARANTINED`) hasta la Etapa 2 país por país, los 42 países `S2_OOS` ciegos en todas las eras y los `48` países en `1996–2026` bloqueados en `S3_MODERN_HOLDOUT`:

```mermaid
flowchart LR
    subgraph DEV["Zona de Desarrollo (permitida en Gate 2)"]
        H["S1_HIST_DEV<br/>Solo USA, year_ref <= 1944"]
        D["S1_DEV<br/>6 paises S1, 1945-1995"]
        L["panels/s1_long_dev/<br/>Tensores continuos USA <= 1995<br/>(ej. 1857-1995, N=70)"]
        H --> L
        D --> L
    end
    subgraph BLIND["Boveda Ciega (bloqueada por load_for_gate G2)"]
        P["S3_PRE1945_QUARANTINED<br/>GBR, CRI, SWE, NLD, DEU <= 1944"]
        O["S2_OOS<br/>42 paises restantes, <= 1995"]
        M["S3_MODERN_HOLDOUT<br/>48 paises, year_ref >= 1996"]
    end
    L -- "PREREGISTRO_v1.2 sellado -> Gate 3" --> M
```

### Regla Determinista por `(country_iso3, year_ref)` en `splits.py`
1. `year_ref >= 1996` (48 países) → **`S3_MODERN_HOLDOUT`** (`allowed_in_gate2 = False`).
2. `year_ref < 1945`:
   - `country_iso3 == "USA"` → **`S1_HIST_DEV`** (integrable en `panels/s1_long_dev/` para tensores continuos `USA <= 1995`, `allowed_in_gate2 = True`).
   - `country_iso3 in {"GBR", "CRI", "SWE", "NLD", "DEU"}` → **`S3_PRE1945_QUARANTINED`** (`allowed_in_gate2 = False`).
   - Resto (`42` países) → **`S2_OOS`** (`allowed_in_gate2 = False`).
3. `1945 <= year_ref <= 1995`:
   - `country_iso3 in {"USA", "GBR", "CRI", "SWE", "NLD", "DEU"}` → **`S1_DEV`** (`panels/s1_dev/`, `allowed_in_gate2 = True`).
   - Resto (`42` países) → **`S2_OOS`** (`allowed_in_gate2 = False`).

### Protocolo de Validación Interna y Regla de Continuación en `Gate 3`
- En `Gate 2 v1.2`, la calibración interna sobre `USA` debe aplicar validación temporal bloqueada entre `S1_HIST_DEV` (`1857–1932`) y `S1_DEV` (`1933/1945–1995`).
- En `Gate 3`, tras congelar `PREREGISTRO_v1.2.json`, el tramo `1996–2026` se evalúa como **continuación fuera de muestra** de la trayectoria completa `[t_0..2026]` usando los hiperparámetros y bibliotecas fijados en `<= 1995` (predicción de fase, deriva espectral `WWZ` y evaluación *walk-forward* sobre canales `Tipo A`), jamás como un segmento aislado de 30 años.

### Atestación Criptográfica de No-Inspección Previa (`< 1945` y `S3_MODERN_HOLDOUT`)
Antes de esta especificación `v1.2`, ningún análisis dinámico (`WSINDy`, `GLS`, `WWZ`, correlaciones ni `L_z`) tocó `year_ref < 1945` ni `year_ref >= 1996`; únicamente existió inspección estructural Nivel 1 en los scripts auditados con estos hashes verificados:

| Artefacto certificado | SHA-256 (16 hex iniciales) | Alcance previo verificado |
| :--- | :---: | :--- |
| `data/raw/gate1_raw_manifest.json` | `82ace7579391bb04` | Sellado `v1.1` sin alteraciones |
| `data/canonical/splits_manifest.json` | `376d21503e5c4fe1` | Sellado `v1.1` (`16` tensores `S1_DEV`, `0` fugas) |
| `docs/DATA_QUALITY_SPEC.md` | `1eaacf8cfd06fab5` | Spec `v1.1` congelada antes de `v1.2` |
| [`run_level1_audit.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_level1_audit.py) | `596be33e21fba24b` | Auditoría estructural Nivel 1 (sin valores sustantivos) |
| [`run_eda_s1_dev.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_eda_s1_dev.py) | `fae012dd23d15ba7` | EDA Nivel 2 estrictamente `1945–1995` en `6` países `S1_DEV` |
| [`run_usa_gold_lab_audit.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_usa_gold_lab_audit.py) | `6f779a1724fd2b21` | Minería `USA 1945–1995` + conteos estructurales Nivel 1 |

---

## §5. Mapa Exacto de Cambios por Archivo en `etl/` y Vectores *Red Team* (`11 → 15`)

| Archivo en `etl/` | Oleada | Cambio normativo exacto |
| :--- | :---: | :--- |
| `etl/core/splits.py` | `v1.2a` | Añadir `S1_HIST_COUNTRIES = ("USA",)` y etiquetas `S1_HIST_DEV`, `S1_LONG_DEV`, `S3_PRE1945_QUARANTINED`, `S3_MODERN_HOLDOUT`. Permitir `panels/s1_long_dev/` en `load_for_gate("G2")` **solo si** `country_iso3 == "USA"`, `year_ref <= 1995` y `relpath` listado con SHA-256 en `gate1_splits_v1.2`. |
| `etl/core/redteam.py` | `v1.2a` | Ampliar suite de `11` a **`15` vectores** añadiendo `V12–V15` detallados abajo (`PASS_ZERO_LEAKS` obligatorio). |
| `etl/core/tensor.py`, `etl/core/spells.py` | `v1.2a` | Añadir `"quarterly"` a `VALID_CLOCKS` y `GAP_LIMIT_BY_CLOCK["quarterly"] = 1.0`. Propagar `wsindy_derivative_allowed` y `channel_causal_classes` en `metadata_json`. |
| `etl/core/quality.py` | `v1.2a` | Reglas `M1` para `"quarterly"`; exención `deterministic_counter` en `M3`; rama `exact_count` en `M5`; cierre `[P0]` en línea `328` (`n < 4` antes y `clock in {"annual", "quarterly"}`). |
| `etl/core/timeaxis.py` | `v1.2a` | Añadir `quarter_midpoint_timeaxis(year, q)`, `presidential_term_inaug_date(congress_or_year)` y `survey_midpoint_timeaxis(start_date, end_date)`. |
| `etl/core/registry.py` | `v1.2a` / `v1.2b` | Cargar fuentes nuevas (`exec_calendar_usa`, `ucsb_app_gallup`, `ucsb_app_popvote`; y en `v1.2b` `anes_cdf`) y registrar familias `F1–F9` (`v1.2a`) y `F10–F11` (`v1.2b`) desde [`gate1_v1_2_family_contracts.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/gate1_v1_2_family_contracts.json). |
| `etl/core/convergence.py` | `v1.2a` | Cierre `[P0]` de inversión severa `r <= -0.35` previo a `DPI`; añadir pares `Voteview ↔ Nokken-Poole`, `F6 ↔ F1`, `F8 ↔ Mood Quarterly`, `F9 ↔ F1`. |
| `etl/connectors/exec_calendar.py` *(nuevo)* | `v1.2a` | Calendario presidencial determinista desde `1789`/`1853`, contador `incumbent_wh_tenure_yr` e integrador ZOH exacto $\dot{D} = -\gamma(D - I_{\mathrm{exec}})$. |
| `etl/connectors/voteview.py` | `v1.2a` | Deduplicación obligatoria Cámara/Senado/Presidente; emitir `F1` (márgenes con `exec_calendar`), `F2a`, `F2b` (`C73+`), `F3a`, `F3b` (preservar `VOTEVIEW_HOUSE` retrocompatible o mantener sus métricas idénticas). |
| `etl/connectors/stimson.py` | `v1.2a` | Emitir `USA_MACRO_POLITY_ANNUAL` (`F4`) y `USA_MOOD_QUARTERLY` (`F5`) acoplados con `exec_calendar`, descartando `'Average'` y cadenas no numéricas. |
| `etl/connectors/vparty.py`, `vdem.py` | `v1.2a` | Extraer `F6` (`USA` `v2pavote` `1900–2018`, `ideology_kind="none"`) y `F7` (`USA` `v2x_horacc` **unbounded** + `v2x_libdem`). |
| `etl/connectors/ucsb_app.py` *(nuevo)* | `v1.2a` | Scraper HTML estático (respetando cache SHA-256 + fallback manual) de `presidential-election-mandates` (`F9`) y los `15` slugs `*-public-approval` (`F8`). |
| `etl/connectors/anes.py` *(nuevo)*, `marpor.py` | `v1.2b` | Ingesta manual de `ANES CDF` (`F10`) y extensión `USA` de `MARPOR` (`F11`). |
| `etl/run_gate1.py`, `catalog.py`, `audit.py` | `v1.2a` | Cableado de familias `S1_LONG_DEV` en `panels/s1_long_dev/`, fichas de licencia y reporte `gate1_data_audit.md v1.2`. |

### Nuevos Vectores *Red Team* Obligatorios (`V12–V15` sobre los `11` actuales)

- **`V12` (`infiltrated_1996_row_in_s1_long_dev`):** Tensor sintético en `panels/s1_long_dev/` que cubre `USA 1857–1995` salvo una última fila con `year_ref = 1996`, invocado en `load_for_gate("G2")` → debe lanzar `QuarantineViolationError`.
- **`V13` (`gbr_pre1945_quarantined_in_s1_long_dev`):** Tensor `GBR 1900–1944` (`S3_PRE1945_QUARANTINED` bajo `P1 = B`) copiado a `panels/s1_long_dev/` → debe lanzar `QuarantineViolationError`.
- **`V14` (`s2_oos_pre1945_leak`):** Tensor pre-1945 de un país `S2_OOS` (`ESP` o `ARG <= 1944`) → debe lanzar `QuarantineViolationError`.
- **`V15` (`unmanifested_usa_long_relocated`):** Copia de un tensor `USA <= 1995` legítimo fuera de `panels/s1_dev/` y `panels/s1_long_dev/` cargada con `project_root=None` o sin entrada en `splits_manifest.json` → debe lanzar `QuarantineViolationError`.

---

## §6. Especificación de Fuentes Externas (`Oleada v1.2a` Abiertas vs. `v1.2b`)

### 6.1 Fuentes Abiertas Verificadas (`HTTP 200`, `Oleada v1.2a`)

1. **`ucsb_app_popvote` (`F9`):** `https://www.presidency.ucsb.edu/statistics/data/presidential-election-mandates` — Tabla HTML estática verificada (`53` filas desde `1824` hasta `2024`; arrancar serie en **`1828` Andrew Jackson**, donde `Popular vote %` deja de ser `'nd'`). Fallback manual si falla red: `data/raw/manual/*pres*popvote*.csv`.
2. **`ucsb_app_gallup` (`F8`):** Archive oficial de *The American Presidency Project (UCSB)* con las **`15` URLs estáticas verificadas `HTTP 200`**:
   `franklin-d-roosevelt`, `harry-s-truman`, `dwight-d-eisenhower`, `john-f-kennedy`, `lyndon-b-johnson`, `richard-m-nixon`, `gerald-r-ford`, `jimmy-carter`, `ronald-reagan`, `george-bush`, `william-j-clinton`, `george-w-bush`, `barack-obama`, `donald-j-trump`, `joseph-r-biden` (todas bajo el patrón `https://www.presidency.ucsb.edu/statistics/data/<slug>-public-approval`; verificar si en 2025/2026 existe página activa de nuevo mandato Trump 2.º término o tabla general actualizada).
   - **Regla de agregación trimestral causal:** Para cada encuesta Gallup con rango `(start_date, end_date)`, asignar al trimestre calendario de su punto medio `(start + end)/2`; calcular en cada trimestre `Q`: `gallup_net_approval = mean(Approve - Disapprove)` y error de muestreo combinado `se_t = max(std_intra_quarter / sqrt(k), sqrt(1 / (4 * 1000 * k)) * 100)` (`se_semantics = "sampling_error"`). Anclar en `year + (q - 0.5) / 4.0`. Si falta algún trimestre creando hueco `> 1.0` año, permitir corte natural en *spells* `M2`.

### 6.2 Fuentes con Registro o API Key (`Oleada v1.2b`)

3. **`anes_cdf` (`F10`):** ANES Time Series Cumulative Data File (`1948–2024`, depósito manual en `data/raw/manual/*anes*cdf*.*` por registro académico gratuito). Variables normativas exactas: `VCF0004` (año), `VCF0009x` (peso poblacional), `VCF0301` (identificación partidista 7 puntos), `VCF0218` y `VCF0224` (termómetros Demócrata/Republicano `0–100`), `VCF0803` (autoubicación ideológica `1–7` centrada como `VCF0803 - 4.0`). Exigir `n_resp >= 200` por ola.
4. **`marpor_mpds` (`F11`):** Ya definido en `etl/connectors/marpor.py` (`MARPOR_API_KEY` en `.env` o CSV manual `data/raw/manual/MPDataset_MPDS*.csv`). Extraer canales por partido (`Dem`, `Rep`) en eje económico `rile` y proxy constructivo `galtan`, verificando año inicial real de EE. UU. y disponibilidad de conteos para `Benoit-Laver-Mikhaylov SE`.

---

## §7. Criterios de Aceptación de `Gate 1 v1.2a` y Protocolo de Auditoría *Diff*

La corrida de cierre de `Gate 1 v1.2a` por parte del agente ETL solo se considerará aceptada si satisface simultáneamente los 7 criterios siguientes:

1. **Preservación histórica:** `docs/spec_history/DATA_QUALITY_SPEC_v1.1.md` (+ `.sha256`) y `reports/gate1_audit/v1_1/` archivados intactos antes de regenerar `v1.2`.
2. **Emisión completa de familias `v1.2a`:** Las 11 familias (`F1`, `F2a`, `F2b`, `F3a`, `F3b`, `F4`, `F5`, `F6`, `F7`, `F8`, `F9`) emitidas en `data/canonical/by_country/USA/` y sus rebanadas `<= 1995` (`S1_DEV` o `S1_LONG_DEV`) registradas con SHA-256 en `splits_manifest.json` (`gate1_splits_v1.2`) con veredicto `>= PANEL` (`0` `RECHAZADO` y `0` fallos `M3`).
3. **Cero regresiones en `S1_DEV v1.1`:** Los `16` tensores `S1_DEV` actuales permanecen presentes y válidos, corrigiendo además los dos defectos `[P0]` (`HUN` deja de marcar `CONVERGENT_VALIDATED` con `-0.579`; `n < 4` y años bisiestos pasan por la rama `M5` correcta).
4. **Regla Anti-Tony-Blair y no-reponderación verificadas por tests unitarios:** En `F1` y `F6`, ningún canal pre-1933 lleva `ideology_kind != "none"`; en `F2b`, `C40, C45, C46, C71, C72` jamás se imputan ni reponderan.
5. **Cumplimiento `Red Team` `15/15` (`PASS_ZERO_LEAKS`):** Los `11` vectores históricos más `V12–V15` bloqueados con `QuarantineViolationError`, confirmando que `GBR/CRI/SWE/NLD/DEU <= 1944` y `1996–2026` son inaccesibles desde `load_for_gate("G2")`.
6. **Idempotencia bit a bit:** Dos ejecuciones consecutivas de `run_gate1.py` producen exactamente el mismo `splits_manifest.sha256` y `gate1_data_audit.json`.
7. **Auditoría *Diff* Independiente (`v1.1 → v1.2a`):** Tras cerrar `Gate 1 v1.2a`, ejecutaré [`run_level1_audit.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_level1_audit.py) para certificar deltas de cobertura, cierre efectivo de los `[P0]` y cumplimiento del Contrato de Calidad antes de descongelar `Gate 2 v1.2`.

---

## §8. Notas de Traspaso a `Gate 2 v1.2` (Antes de Sellar `PREREGISTRO_v1.2.json`)

Aunque están fuera del alcance del ETL (`etl/`), los siguientes ajustes deben quedar alineados en `politopus/` y `oracles/` **antes** de sellar `PREREGISTRO_v1.2.json`:

1. **Guarda estricta contra dientes de sierra en `WSINDy`:** `politopus/` debe leer `metadata_json["wsindy_derivative_allowed"]` por canal y **excluir automáticamente** de la estimación de derivadas/EDOs todo canal con `False` (`incumbent_wh_tenure_yr`, `exec_signed_tenure_sawtooth`), admitiendo en cambio `exec_exp_stock_d8yr` y `bipartisan_exec_stock_d8yr` (`wsindy_derivative_allowed = True`) y reservando el diente de sierra para `CCF`, supervivencia (Q4) y estratificación de régimen.
2. **Filtro `Tipo A` en *walk-forward* (`H1d`):** Leer `channel_causal_classes` para que `H1d` evalúe capacidad predictiva en tiempo real únicamente sobre canales `Tipo A` (`F1`, `F6`, `F8`, `F9`, canales `D(t)` y `ANES`/`MARPOR`).
3. **Resolución de `H1c` a nivel polo y electorado (Q5):** Evaluar la curvatura cuadrática de polarización sobre `F3a`/`F3b` (`dem_p10`, `rep_p90`, `dem_iqr_dim2`, `rep_iqr_dim2`), `F7` (`v2x_horacc`, `v2x_libdem`) y `F10` (`affective_polarization_in_minus_out`), no sobre la media cameral agregada.
4. **Alineación `GLS ↔ WSINDy` + nuevos arquetipos de oráculo + nulo escalonado `N9_STEP_IRT`:** Recalibrar el rango de períodos evaluables para mallas `biennial N=70` (`138y`), `annual N=44` (`43y`) y `quarterly N=149` (`37y` intra-mandato), e incorporar el nulo `N9_STEP_IRT` para controlar mesetas tipo `VDEM_IDEOL` antes de la Etapa 2 país por país.
