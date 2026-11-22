# Pre-Auditoría Forense (`DPI2023.csv` + `Mood5224.xlsx`) y Auditoría Estructural Nivel 1 (`Gate 1 v1.1`)

> **Fuente única de cifras:** [audit_run_manifest.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/audit_run_manifest.json), [level1_structural_audit_v1_1.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/level1_structural_audit_v1_1.json), [preaudit_dpi2023.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/preaudit_dpi2023.json) y [preaudit_mood5224.json](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/preaudit_mood5224.json).  
> **Guardarraíl anti-contaminación:** `0` métricas direccionales, espectros, `L_z`, Fitzgibbon ni trayectorias calculadas fuera de `S1_DEV`. Las únicas comprobaciones de signo/calendario se restringen a `USA` dentro de `S1_DEV` (`1945–1995`).

---

## 1. Sincronía Criptográfica y Estado Global de `Gate 1 v1.1`

- **Especificación normativa:** [DATA_QUALITY_SPEC.md](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/docs/DATA_QUALITY_SPEC.md) coincide bit a bit (`1eaacf8cfd06fab5...`) con `DATA_QUALITY_SPEC_v1.1.sha256` y con `gate1_data_audit.json["spec_sha256"]` (`gate1_audit_v1.1`, commit `6363175`).
- **Manifiestos y sellos:** `gate1_raw_manifest.json` (`gate1_raw_v1.1`, `10` grupos activos), `gate1_staging_manifest.json` (`gate1_staging_v1.1`, `25,299` filas), `splits_manifest.json` (`gate1_splits_v1.1`) con sello `splits_manifest.sha256` válido (`376d21503e5c4fe1...`, `splits_manifest_version_lag_flag = False` resuelto en `6363175`), **`337/337` archivos `.npz` existentes en disco** (`16` en `S1_DEV` + `321` en cuarentena) y *Red Team* `PASS_ZERO_LEAKS` (`11/11`).

---

## 2. Pre-Auditoría Forense de `DPI2023.csv`

- **Archivo y dimensiones:** `5,626,170` bytes (`SHA-256`: `5b5b047b88bd...`), dimensiones crudas **`8,731 × 127`**. Columna `year` en formato `YYYY-01-01` al **`100.0%`** (`1975–2023`, `0` fallos de parseo).
- **Cobertura sobre los 48 países (`ifs -> ISO3`):**
  - **`48/48`** coincidencias exactas en el CSV (`0` duplicados país-año), pero **`47/48`** llegan a `DPI_EXEC_1D` en staging: **`CHE` queda excluido** (`0` valores L/C/R válidos: `46` códigos `-999` + `3` `NaN` en los `49` años `1975–2023`, reflejando su ejecutivo colegiado).
  - **`CZE` parcial (`1991–2023`, `n=33`):** `1975–1990` viven bajo `ifs = 'CSK'` (`16` filas válidas; `1990` ya es elegible bajo `RC` tras la Revolución de Terciopelo pero queda omitido al filtrar solo `CZE`). `SVK` y `DEU` tienen `49` filas `1975–2023` (coexisten `CSK` y `DDR` en el CSV).
- **Distribución de códigos en `execrlc` (agregada en los `48` países, `2,336` filas) y colapso `M3`:**
  - Tokens crudos globales del CSV (`8,731` filas): `0` (`3,276`), `Left` (`2,466`), `Right` (`1,716`), `-999` (`665`), `Center` (`582`), `NaN` (`26`); **`0` códigos numéricos `'1'/'2'/'3'`** (la rama numérica en [dpi.py](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/connectors/dpi.py#L14-L53) es código muerto hoy).
  - Agregado 48 países (`2,336` filas): **`1,914` válidas L/C/R (`81.93%`)** (`Right = 872`, `Left = 774`, `Center = 268`), frente a `260` `'0'` (`11.13%`), `143` `'-999'` (`6.12%`) y `19` `NaN` (`0.81%`). El colapso `M3` reduce `1,914` filas a **`284` eventos genuinos de cambio**.
  - **Países con `< 50%` de cobertura L/C/R:** `CHE` (`0.0%`), `LTU` (`14.29%`), `PAN` (`20.41%`), `EST` (`22.45%`), `VEN` (`34.69%`), `SVK` (`46.94%`).
  - **Descartados como par de corroboración bajo `RC` (`len < 4` o `std = 0`):** `CHE`, `EST`, `PAN` (y `LTU` tiene `rc_valid_rows = 7 < 8`, insuficiente para `min_n = 8`).
- **Verificación empírica de calendario (`USA` en `S1_DEV`, `1975–1995`):**
  - En `DPI2023.csv`, `execrlc` cambia exactamente en el **año de toma de posesión presidencial** (`1977` Carter `Left`, `1981` Reagan `Right`, `1989` Bush `Right`, `1993` Clinton `Left`, todos con `yrsoffc = 1.0`).
  - *Implicación metodológica:* Coincide con el ancla `Dec-31` de `V-Dem` anual (el nuevo presidente ya gobierna ese año), pero tiene un **desfase de `+1` año frente a las elecciones presidenciales de noviembre (`1976, 1980, 1992`)** cuando [convergence.py](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/core/convergence.py#L410) empareja `V-Party` vs `DPI` por `year_ref` exacto.
- **Riqueza adicional para *Feature Engineering* futuro (disponibilidad en los 48 países):** `gov1rlc` (`85.32%` L/C/R), `opp1rlc` (`78.64%`), `polariz` (`86.17%`), `checks` (`95.12%`), `frac` (`91.52%`), `govfrac` (`92.21%`), `maj` (`90.80%`), `stabs` (`92.81%`). Además, conviene actualizar el alias `source_id = "dpi_2020"` y su URL en [registry.py](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/core/registry.py#L434-L449).

---

## 3. Pre-Auditoría Forense de `Mood5224.xlsx`

- **Archivo y estructura del libro:** `24,843` bytes (`SHA-256`: `0f3aa304346f...`). Hojas: `'Data'` (`Worksheet`, `269 × 10`) y **`'Annual'` (`Chartsheet`, NO es hoja tabular)**.
- **Trampas estructurales de la hoja `'Data'`:** Filas `1–2` contienen encabezados mixtos (`Row 2` tiene `1952, 54.606` de `Annual` junto a cabeceras `FirstYear, LastYear, Mood` y `Year, Quarter, Mood`); y existen **3 filas pie `'Average'`** en las filas `41` (`Biennial`), `76` (`Annual`) y `269` (`Quarterly`). [stimson.py](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/connectors/stimson.py) sortea limpiamente ambos riesgos.
- **Métricas estructurales de las 3 series nativas:**
  - **Annual (`1952–2024`):** `73` obs sin huecos, `Flatline = 0.0`, `Linear_Artifact = 0.0`, `Boundary_Mass = 0.0`, `SNR_GSJS = +9.95 dB`, `N_eff_raw = 7.939`, `ESPECTRAL`.
  - **Biennial (`1953–2024`, Congresos `83..118`):** `37` filas crudas; excluye correctamente `(1951, 1952)` (incompleto, serie inicia en `1952`). En los `36` bienios `>= 1953`: `LastYear == FirstYear + 1` y paridad congresual `(FirstYear - 1789) % 2 == 0` al **`100%`**, `span_yr = 70.0` (`ESPECTRAL`), `SNR_GSJS = +7.04 dB`, `N_eff_raw = 6.708`. En **`S1_DEV` (`1953–1995`, Congresos `83..104`, `n = 22`)**, `span_yr = 42.0 < 45.0` → **`PANEL`** (verificado `OK` en `USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1`, `min_snr_db = +15.25 dB` por `house_lr_center`).
  - **Independencia *dyad-ratios* `Biennial` vs promedio de 2 años `Annual`:** `max_abs_diff = 3.0615`, `mean_abs_diff = 0.9974`, `RMSE = 1.2472` (`n = 36`) — confirma que la columna `Biennial` es una estimación propia del algoritmo *dyad-ratios* y no un mero promedio de `Annual`.
  - **Quarterly (`1958Q4–2024Q4`):** `265` obs con `0` huecos internos, `Flatline = 0.0`, `Linear_Artifact = 0.0`, `SNR_GSJS = +12.38 dB`, `N_eff_raw = 11.108`.
- **Alineación `Voteview` y polaridad en `S1_DEV`:** Empareja **`36/36`** Congresos `1953–2023` (`2025`, Congreso 119, queda sin par en `Mood5224`). En `S1_DEV` (`1953–1995`, `n=22`), `Mood` bruto oscila en `[56.522, 73.097]` y `50.0 - Mood` en `[-23.097, -6.522]` (`100%` consistente con `< 0 = liberal/izquierda`, `> 0 = conservador/derecha`). Nótese la errata cosmética de doble prefijo `USA_USA_THERMOSTAT_BIENNIAL_*` en `spell_id`.

---

## 4. Auditoría Estructural Nivel 1 sobre los 48 Países (`Gate 1 v1.1`)

### 4.1 Hallazgo técnico `P0/P1`: fuga `mean_dt > 1.0 + 1e-6` y `n < 4` en [quality.py:328](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/core/quality.py#L328)
- `m5_v11_summary` reporta `57` tramos `RC` con bandera `IRT_LEVEL_SE_ONLY`, pero `VPARTY_ELECTION` solo tiene `47` tramos `RC`. Los **`10` tramos sobrantes son series anuales `VDEM_IDEOL`/`VDEM_INST`** que cayeron en la rama `elif se_semantics == "irt_level_se":`:
  1. **`9` tramos anuales con `n_obs = 3`** (`GRC 1920–1922`, `COL 1945–1947`, `ECU 1968–1970`, `PRT 1912–1914`, `ARG 1973–1975`, `PER 1910–1912`): al exigir `n >= 4` antes de evaluar `irt_level_se_only`, la condición `elif mean_dt <= 1.0 + 1e-6 and n >= 4` los desvió erróneamente a `irt_level_se_only`.
  2. **`DOM_VDEM_INST_RC_S1` (`1925–1928`, `n_obs = 4`, cero huecos):** debido a que `1928` es año bisiesto (`366` días) y `1925–1927` tienen `365` días, la fracción `t_years` en `Dec 31` produce **`mean_dt = 1.00000125 > 1.0 + 1e-6`**, escapando de `gsjs_temporal` hacia `irt_level_se_only`. Todos fueron rechazados por `M1`, por lo que no hubo falsas admisiones, pero debe corregirse evaluando por `clock == "annual"` (o tolerancia `1e-4` / `<= 1.05`) y `n < 4 -> insufficient_n` antes que `irt_level_se_only`.

### 4.2 Microscopía `M1–M6`, "Mesetas Zombi" y Brecha de Ruido `GSJS / SE`
- **Mesetas zombi en `VDEM_IDEOL` (`48` tensores `RC` emitidos):** el **`100%` (`48/48`)** dispara `channel_step_warning` (`Flatline > 0.25`). El `max(Flatline_Ratio)` oscila entre `0.5000` y `0.9268` (mediana **`0.8154`**): `17/48` en `[0.50, 0.75)` y **`31/48` en `[0.75, 0.95)`** (ej. `NLD S2 = 0.8734`, `NZL S1 = 0.8880`, `NOR S2 = 0.8875`, `DOM S2 = 0.8793`). En `VDEM_INST` (`55` tensores), `55/55` tienen `channel_step_warning` con mediana `0.7722` (máx `0.9487`).
- **Brecha optimista `GSJS` vs. `mean(se_t²)` (`212` canales `VDEM` evaluables en tramos `>= PANEL`):** $\mathrm{SNR}_{\mathrm{GSJS}} - \mathrm{SNR}_{\mathrm{SE}}$ tiene **mediana `+11.63 dB`**, media `+11.84 dB`, p10 `+5.93 dB`, p90 `+17.74 dB` y máximo `+24.68 dB`. En numerosos tramos (ej. `NZL vdem_econ_lr` `GSJS = +19.45 dB` vs `SE = +7.11 dB`; `NOR S2 vdem_econ_lr` `+9.32 dB` vs `-7.58 dB`), la diferencia supera `12–16 dB`. Esto confirma que la **doble calibración de ruido en `Gate 2`** es indispensable.
- **Piso `N_eff = 2.0`, `M3` y `M6`:** `Linear_Artifact_Ratio > 0.05` es `0` en todas las familias. El piso `N_eff = 2.0` se activa en `12/48` `VDEM_IDEOL` (`min_N_eff_raw = 1.256`), `14/55` `VDEM_INST` (`min = 0.798`), `1/1` `VOTEVIEW_HOUSE` (`1.915` secular) y `3/16` en `S1_DEV` (`CRI_VDEM_IDEOL 1.605`, `DEU_PARLGOV 1.898`, `USA_VDEM_IDEOL 1.932`). `M6 logit` se activa en `3/27` `PARLGOV_COMPETITION` y `6/55` `VDEM_INST`. En `CHES_ELECTION`, `se_t` finito cubre solo **`7.0%`** de filas en staging (ola `2024`).

### 4.3 Truncamiento pre-1900 en `V-Dem`
- De `3,624` país-años previos a `1900` en los 48 países, **`724` cumplen `RC`**, formando **`10` tramos continuos `>= 25` años** (`USA 1789–1899` `111` años, `GBR 1790–1899` `110`, `BEL 1832–1899` `68`, `CHE 1848–1899` `52`, `NLD 1849–1899` `51`, `AUS 1865–1899` `35`, `NZL 1865–1899` `35`, `CAN 1867–1899` `33`, `ARG 1868–1899` `32`, `FRA 1870–1899` `30`).
- El **`100%` (`724/724`)** tiene `v2clstown` poblado, pero **`0/724`** tiene `v2dlunivl` ni `v2cacamps`. El `dropna` conjunto en [vdem.py:90](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/connectors/vdem.py#L90) amputa todo el siglo XIX.

### 4.4 Coherencia Historiográfica `RC` vs. `R2` (20 quiebres canónicos)
- **Cortes limpios (`0` años dentro de dictadura/ocupación en `RC`):** `ESP` Franquismo (`1939–1976`, `RC = [1931–1938, 1977–2025]`), `COL` Violencia/Rojas Pinilla (`1949–1957`), `ARG` Proceso (`1976–1982`), `URY` (`1973–1984`), `BRA` (`1964–1984`), `CRI` Guerra Civil (`1948–1949`), `DEU` Nazi/ocupación (`1933–1948`), `GRC` Coroneles (`1967–1973`), `PRT` Estado Novo (`1926–1974`), `NLD` WWII (`1940–1944`), `POL` comunismo (`1948–1988`).
- **Diferencias relevantes entre `RC` (`v2x_regime >= 1`) y `R2` (`v2x_regime >= 2`) que exigen sensibilidad obligatoria en `Gate 3`:**
  - `COL` Frente Nacional (`1958–1974`): `RC` admite **`16`** años (`1959–2025`); **`R2` lo excluye (`0` años)** iniciando en `1991–2025`.
  - `MEX` Hegemonía PRI (`1930–1993`): `RC` admite **`18`** años (`1976–2025`); **`R2` inicia en `1996–2023`** (`0` años pre-1996).
  - `PER` Autogolpe Fujimori (`1992–2000`): `RC` corta `1992–1994` pero admite **`6`** años (`1995–2025`); **`R2` corta todo `1992–2000`** (`2001–2025`).
  - `VEN`: `RC` corta recién en **`2016`** (`1958–2016`), mientras **`R2` corta en `2001`** (`1959–2001`).
  - *Fragmentación multi-tramo:* `ARG`, `ECU`, `PER` y `GRC` alcanzan `S6` en `RC` reflejando ciclos reales de golpes/reaperturas del s. XX (`ARG` en `1930, 1943, 1955, 1966, 1976`), mientras `GBR` e `ISL` quedan con **`0` tramos aceptados** en `VDEM_IDEOL` y `VDEM_INST` por degeneración de `v2cacamps`.

### 4.5 Validez Convergente y Auditoría de Override `DPI`
- Balance `Gate 1 v1.1` (`149` filas): `55` `CONVERGENT_VALIDATED`, `60` `SINGLE_ELECTORAL_SOURCE`, `34` `CONSTRUCT_FAILED` (`29` `parlgov_static_left_right` + `5` no estáticos: `LUX` ×2 `r=-0.6771`, `GTM` ×2 `r=-0.6369`, `HUN vdem_annual` `r=-0.7155`). **`ELECTORAL_PEER = 0`**.
- **Anomalía crítica `P0` en `HUN` (`CORROBORATED_ORDINAL_DPI`):** de los `5` casos elevados por `DPI` (`FIN vparty r=+0.7241`, `GBR vdem r=+0.5187`, `ARG vparty r=+0.8609`, `PRY vdem r=+0.6500`, `HUN vparty r=+0.5386`), **`HUN vparty_election` obtuvo `CONVERGENT_VALIDATED` vía `DPI` (`n=8, r=+0.5386`) pese a mantener una inversión severa `r = -0.7155` (`n=8`) frente a `vdem_annual`** (en `v1.0` ambos eran `CONSTRUCT_FAILED`). Esto ocurre porque [convergence.py:405-456](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/core/convergence.py#L405-L456) evalúa `DPI` antes que el par continuo `annual_vdem_peer` y permite que un índice ordinal trivalente enmascare una inversión continua `r <= -0.35`.

---

## 5. Lista Accionable Priorizada para el Agente ETL (`P0 / P1 / P2`)

1. **`[P0]` Blindar `convergence.py` contra *override* de inversiones severas por `DPI` (`HUN`):** en `evaluate_series_convergence` ([convergence.py:215](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/core/convergence.py#L215) y [:405](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/core/convergence.py#L405)), verificar primero si algún par **continuo** en el mismo eje presenta `r <= -0.35` (`n >= 8`) antes de permitir que `corroborative_only=True` (`DPI`) eleve la serie a `CONVERGENT_VALIDATED`.
2. **`[P0]` Corregir desvío `mean_dt > 1.0 + 1e-6` y `n < 4` en [quality.py:328](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/core/quality.py#L328):** separar explícitamente `n < 4` (`insufficient_n`) antes de `mean_dt` / `irt_level_se_only`, y usar `clock == "annual"` (o tolerancia `mean_dt <= 1.05`) para evitar que años bisiestos (`DOM 1925–1928`, `mean_dt = 1.00000125`) desvíen series anuales hacia `irt_level_se_only` (`57` → `47`).
3. **`[P1]` Desfase calendario `DPI2023` vs elecciones de noviembre y cobertura `CSK -> CZE`:** documentar o probar sensibilidad de cruce `year_elec` vs `year_elec + 1` al corroborar elecciones ejecutivas de fin de año (`USA`), y valorar unir `CSK (1990)` a `CZE` tras el quiebre de 1989.
4. **`[P1]` Sincronizar metadatos menores (estado tras `6363175`):** *(Resuelto en `6363175`: `splits_manifest.json` ya emite `"gate1_splits_v1.1"` con hash `376d2150...`)*. Pendiente para `v1.1.1/v1.2`: alinear `source_id`/`URL` de `dpi_2020` con `DPI2023.csv` en `registry.py`, corregir la errata `USA_USA_THERMOSTAT_BIENNIAL` al construir `spell_id` y limpiar el código muerto `"1"/"2"/"3"` en `dpi.py`. *(Los ítems `[P0]` #1 override `HUN` y #2 `quality.py:328` siguen abiertos en `6363175`).*
5. **`[P2]` Próxima expansión `v1.2` (desbloqueo de `Gate 2` y Preguntas 1–5):**
   - Ingresar **`MARPOR / MPDS`** para habilitar el primer canal ideológico `Tipo A` largo y cerrar `ELECTORAL_PEER = 0` (`H1d` + `GBR` en `S1_DEV`).
   - Evaluar en `S1_DEV` la separación de `v2clstown` en solitario para recuperar `1789–1899` (`USA`, `GBR`, `BEL`, `NLD`, `CHE`, `ARG`, `FRA`) y diseñar el eje cultural **`GAL-TAN` / antipluralismo** (`V-Party` / `MARPOR` / `CHES`).
