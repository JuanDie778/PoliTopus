# Pre-Auditoría Independiente y Viabilidad `M1–M6` de `F10` (`ANES CDF`, Oleada `v1.2b`)

> **Auditor:** *Data Steward* Independiente de **PoliTopus**  
> **Archivo crudo auditado:** [`anes_timeseries_cdf_csv_20260205.csv`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/data/raw/manual/anes_timeseries_cdf_csv_20260205.csv) (`163,121,599` bytes · `SHA-256 = f800662bcad8f34103a7ebc2b6759c97bf5c8c9c596d094f0769331b5ecafe63` · `ANES_CDF_VERSION:2026-Feb-5`)  
> **Artefacto JSON reproducible (`allow_nan=False`):** [`preaudit_anes_cdf_v1_2b.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/preaudit_anes_cdf_v1_2b.json) generado por [`run_preaudit_anes_v1_2b.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_preaudit_anes_v1_2b.py) (`SHA-256 = 34d6918526205142…`)  
> **Guardarraíl de cuarentena:** En el rango global `1948–2024` (`33` olas) se ejecutó **únicamente** auditoría estructural Nivel 1 (conteos de encuestados, pesos válidos y años de ola, `0` medias/varianzas/correlaciones sobre `year >= 1996`). Toda métrica sustantiva `M1–M6`, error estándar de Kish y correlación convergente se calculó estrictamente sobre **`USA <= 1995`**.

---

## 1. Recomendación Estratégica Directa

**SÍ: recomiendo cerrar e incorporar `ANES CDF` (`Oleada v1.2b`) AHORA MISMO —antes de ejecutar la batería pesada de `Gate 2 v1.2` y de sellar `PREREGISTRO_v1.2.json`—**, aprovechando ese mismo micro-pase para restaurar `§4.3–§4.4` en [`DATA_QUALITY_SPEC.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/docs/DATA_QUALITY_SPEC.md) y limpiar dos detalles de higiene detectados en el conector `anes.py` / `gate1_v1_2b_addendum.json`.

### Por qué conviene incorporarlo antes del cómputo pesado de `Gate 2 v1.2` (y con qué arquitectura exacta)

1. **Si no entra ahora a `Gate 1`, quedará fuera de `Gate 3` por la regla `zero retuning`:** La Pregunta Empírica #5 de [`Manifiesto.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/Manifiesto.md) exige medir **polarización hostil/afectiva ciudadana (`Tipo A`)** y no solo polarización de élites en el Congreso (`Voteview`, `Tipo B`). `ANES CDF` ya está depositado en disco y es nuestra **única fuente `Tipo A` de polarización afectiva ciudadana en EE. UU. hasta `2024`**.
2. **Asimetría temporal clave descubierta en `F10` contractual (`1978–2024`):**
   - Las variables del contrato (`VCF0218`/`VCF0224` termómetros hacia *Democratic/Republican Party* + `VCF0803` autoubicación `1–7`) son impecables en `M2, M3, M5, M6` (`Flatline = 0.0`, `SNR = +6.72` a `+11.14 dB`), pero arrancan en **`1978`**.
   - Por tanto, en **`USA <= 1995` (`1978–1994`) solo tienen `N = 9` olas y `Span = 16.0` años (`< 25.0` años → `RECHAZADO` por `M1` en `S1_DEV` / `Gate 2`)**, mientras que en el tramo completo **`1978–2024` alcanzan `N = 18` olas y `Span = 46.0` años (`Max_Gap = 4.0y <= 6.0y` → `ESPECTRAL` en `by_country/USA/` para `Gate 3`)**.
3. **Necesidad de serie compañera pre-1996 (y hallazgo sobre el apagón de `F10b` en `2004` vs. `F10c` continua `1964–2024`):**
   - **`F10b` (`USA_ANES_PARTY_AFFECT_LIKES`, `VCF0322` + `VCF0305`):** cubre **`1952–1994` (`N = 17`, `Span = 42.0y` → `PANEL` en `S1_DEV`)** y converge fuertemente con `F10` en el solapamiento `1978–1994` (**`r = +0.8463`**, `n = 9`), permitiendo calibrar `H1c` afectiva en `Gate 2`. **Advertencia crítica:** en el CDF oficial, `VCF0314–VCF0322` **termina en `2004`** (`0` encuestados en `2008, 2012, 2016, 2020, 2024`), por lo que en `Gate 3` el relevo digital `2008–2024` lo lleva `F10` (`1978–2024`).
   - **Oportunidad opcional `F10c` (`VCF0211`/`VCF0212` termómetros hacia *Liberals* y *Conservatives*, `1964–2024`):** nuestra auditoría Nivel 1 descubrió que `VCF0211`/`VCF0212` es la **única pareja de termómetros afectivos sin cambio de redacción que aprueba simultáneamente `PANEL` en `<= 1995` (`1964–1994`, `N = 15`, `Span = 30.0y`, `SNR > 10 dB`) Y continúa sin interrupción hasta `2024` (`1964–2024`, `N = 25`, `Span = 60.0y` `ESPECTRAL`)**. Mantener el par `F10` + `F10b` ya implementado es plenamente válido, y añadir `F10c` (o tenerlo documentado) daría continuidad `1964–2024` con idénticos canales entre `Gate 2` y `Gate 3`.

---

## 2. Hallazgos Estructurales Nivel 1 (`1948–2024`, `33` Olas, `73,745` Filas, `1,030` Columnas)

### 2.1 Trampa Crítica de Ponderación: `VCF0009x` (Solo Cara a Cara) vs. `VCF0009z` (Muestra Completa)

El contrato preliminar citaba `VCF0009x`. La inspección estructural ola por ola demostró que usar exclusivamente `VCF0009x` **destruiría la serie moderna en `Gate 3`**:

| Ola (`VCF0004`) | `N` Total | `VCF0009x` (FTF válido) | `VCF0009y` (Web válido) | `VCF0009z` (Full válido) | `% Cobertura VCF0009x` | Impacto si no se usa `VCF0009z` |
| :---: | ---: | ---: | ---: | ---: | :---: | :--- |
| `1948–2008` *(28 olas)* | `49,760` | `49,760` | `49,760` | `49,760` | **`100.00%`** | En `<= 1995`, `max \|VCF0009x - VCF0009z\| = 0.0` exacto. |
| `2012` | `5,914` | `2,054` | `3,860` | `5,914` | `34.73%` | Descarta `65.27%` de la muestra (modo web). |
| `2016` | `4,270` | `1,180` | `3,090` | `4,270` | `27.63%` | Descarta `72.37%` de la muestra. |
| **`2020` *(COVID)*** | **`8,280`** | **`0`** | **`8,280`** | **`8,280`** | **`0.00%`** | **Borra la ola `2020`, creando brecha `2016→2024 = 8.0y > Gap_Limit (6.0y)` y rompiendo `M2`.** |
| `2024` | `5,521` | `1,042` | `4,479` | `5,521` | `18.87%` | Descarta `81.13%` de la muestra. |

**Regla obligatoria verificada:** emplear `VCF0009z` (o conmutación automática a `VCF0009z` cuando `VCF0009x < 90%`, idéntico en `1948–2008` y completo en `2012–2024`).

### 2.2 Higiene de Códigos Especiales y Censura en Termómetros (`USA <= 1995`)
- **Top-coding en `97°` y códigos `98`/`99` (`VCF0218`/`VCF0224`):** En el CDF armonizado, los valores entre `97` y `100` grados están top-codificados en **`97.0`** (`8.84%` de las respuestas en `1978–1994`), mientras `98.0` (`Don't know`) y `99.0` (`NA`) suman `5.72%`. El filtro obligatorio es `0 <= therm <= 97`.
- **No-actitudes de Converse (1964) en `VCF0803` (`1–7`):** En `1972–1994`, el **`28.11%`** de los encuestados responde código **`9`** (*"DK / haven't thought much about it"*) y `3.06%` código `0` (`NA`). Es indispensable restringir a `1 <= VCF0803 <= 7` antes de centrar `VCF0803 - 4.0`.
- **Prohibición empírica de empalmar `VCF0201/0202` (`1964–1976`) con `VCF0218/0224` (`1978–2024`):** En las olas de `1980` (`n = 1,124`) y `1982` (`n = 1,149`), ANES aplicó **ambos** instrumentos a los mismos encuestados. Medimos que evaluar a *"the Democratic/Republican Party"* (`VCF0218/0224`) arroja una brecha `in - out` sistemáticamente **`+5.75°` (`1980`) y `+6.13°` (`1982`) mayor** que evaluar a *"Democrats/Republicans"* como grupo social (`VCF0201/0202`). Empalmarlos sin ajuste fabricaría un escalón artificial de `+6°` en `1978` (violando `M3`/`M4`).

### 2.3 Matriz Estructural `M1 / M2` por Diseño Candidato

| Diseño / Familia | Variables Base | Ventana `<= 1995` (`Gate 2`) | `N` (`<= 95`) | `Span` (`<= 95`) | Veredicto `<= 1995` | Rango Completo (`Gate 3`) | `N` Total | `Span` Total | `Max_Gap` | Veredicto Completo |
| :--- | :--- | :---: | ---: | ---: | :---: | :---: | ---: | ---: | ---: | :---: |
| **`F10` Contractual** | `VCF0218/0224`, `VCF0803`, `VCF0301` | `1978–1994` | `9` | `16.00y` | **`RECHAZADO`** (`M1`) | `1978–2024` *(sin 2002)* | `18` | `46.00y` | `4.00y` | **`ESPECTRAL`** |
| **`F10b` Likes/Dislikes** | `VCF0322` (`0314–0319`), `VCF0305` | `1952–1994` | `17` | `42.00y` | **`PANEL`** (`N<28`*) | `1952–2004` *(ciega 2008+)* | `20` | `52.00y` | `4.00y` | **`ESPECTRAL`** *(hasta 2004)* |
| **`F10c` Ideol. Therm.** *(opc.)* | `VCF0211/0212` (*Lib/Con*), `VCF0305` | `1964–1994` *(sin 1978)* | `15` | `30.00y` | **`PANEL`** (`N<28`*) | `1964–2024` *(continua)* | `25` | `60.00y` | `4.00y` | **`ESPECTRAL`** *(hasta 2024)* |
| *Cand. Presidenciales* | `VCF0424/0426` (`electoral`) | `1968–1992` | `7` | `24.00y` | `RECHAZADO` (`M1`) | `1968–2024` | `15` | `56.00y` | `4.00y` | `ESPECTRAL` |

> \*Nota para `Gate 2`: Tanto `F10b` (`N = 17`) como `F10c` (`N = 15`) quedan por debajo del piso `N >= 28` de `WSINDy`, por lo que en `Gate 2` operan sobre pruebas de curvatura `H1c`, `CCF`, geometría de fase y `GLS`, no descubrimiento libre de EDOs no lineales.

---

## 3. Viabilidad Sustantiva `M1–M6` y Validez Convergente en `USA <= 1995`

### 3.1 Métricas por Canal (`USA <= 1995`, Error Estándar con $n_{\mathrm{eff}}$ de Kish)

| Familia / Canal | Ventana | `N` | Rango Observado (`min .. max`) | Media `SE` (Kish) | `Flatline` | `Lin_Art` | `Boundary_Mass` | `SNR_dB` (`measurement_se`) | `N_eff` (Bretherton) |
| :--- | :---: | ---: | :---: | ---: | ---: | ---: | ---: | :---: | :---: |
| **`F10`** `affective_polarization_in_minus_out` | `1978–1994` | `9` | `[+22.647, +30.128]` | `0.6896` | `0.0000` | `0.0000` | `0.0000` | **`+11.136 dB`** | `9.000` |
| **`F10`** `mean_lr_selfplacement` | `1978–1994` | `9` | `[+0.171, +0.491]` | `0.0371` | `0.0000` | `0.0000` | `0.0000` | **`+8.622 dB`** | `9.000` |
| **`F10`** `ideological_sorting` | `1978–1994` | `9` | `[+0.341, +0.505]` | `0.0230` | `0.0000` | `0.0000` | `0.0000` | **`+6.721 dB`** | `7.316` |
| **`F10b`** `net_party_affect_dem_minus_rep` | `1952–1994` | `17` | `[-0.307, +0.795]` | `0.0709` | `0.0000` | `0.0000` | `0.0000` | **`+12.012 dB`** | `17.000` |
| **`F10b`** `affective_polarization_likes` | `1952–1994` | `17` | `[+0.940, +2.326]` | `0.0652` | `0.0000` | `0.0000` | `0.0000` | **`+13.783 dB`** | `7.473` |
| **`F10b`** `partisan_strength_mean` | `1952–1994` | `17` | `[+1.663, +2.056]` | `0.0237` | `0.0000` | `0.0000` | `0.0000` | **`+13.829 dB`** | `4.227` |
| **`F10c`** `net_con_minus_lib_therm_lr` | `1964–1994` | `15` | `[+3.309, +11.236]` | `0.7968` | `0.0000` | `0.0000` | `0.0000` | **`+10.077 dB`** | `15.000` |
| **`F10c`** `partisan_ideol_group_polarization` | `1964–1994` | `15` | `[+6.514, +16.329]` | `0.8415` | `0.0000` | `0.0000` | `0.0000` | **`+10.110 dB`** | `15.000` |
| **`F10c`** `partisan_strength_mean` | `1964–1994` | `15` | `[+1.688, +2.056]` | `0.0238` | `0.0000` | `0.0000` | `0.0000` | **`+11.031 dB`** | `5.145` |

### 3.2 Validez Convergente y Lectura Politológica en `USA <= 1995`
1. **Convergencia `F10` ↔ `F10b` en polarización afectiva (`1978–1994`, `n = 9`):** `r = +0.8463` (`>= 0.50`). Confirma que `affective_polarization_likes` (`F10b`, `1952–1994`) mide el mismo constructo de hostilidad partidista `in - out` que los termómetros `VCF0218/0224` (`F10`, `1978–2024`), validando el puente `Gate 2 → Gate 3` sin empalmes artificiales. Además, incluir o excluir *leaners* (`PID 3, 5`) en `F10` arroja `r = +0.9966`.
2. **Convergencia con polarización de élites en la Cámara (`F3a`, `1978–1994`, `n = 9`):** `F10.ideological_sorting` alcanza **`r = +0.8010`** frente a `rep_median_dim1 - dem_median_dim1`, mostrando que el alineamiento ideológico-partidista del electorado acompaña estrechamente la divergencia congresual.
3. **Paradoja simbólico-operativa de Ellis & Stimson (2012):** `F10.mean_lr_selfplacement` (`+0.17` a `+0.49`, siempre simbólicamente inclinado a "conservador") correlaciona solo `r = +0.1855` con `Stimson Policy Mood` (`F4`, siempre operativamente inclinado a gasto/programas liberales en `[-22.8, -3.9]`), mientras los termómetros afectivos ideológicos (`F10c`, `1964–1994`, `n = 15`) suben a `r = +0.4851`. Por ello `F10` debe declararse con **`is_ideology_primary = False`** (sensor de polarización afectiva, *sorting* e identificación simbólica, no sustituto de `Stimson Mood`).

---

## 4. Auditoría Cruzada del Borrador `v1.2b` en Curso (`a5320d4` / `759897f`) y Lista de Cierre Previo a `Gate 2 v1.2`

Al contrastar nuestra pre-auditoría independiente contra la implementación preliminar de `v1.2b` ya presente en el repositorio ([`anes.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/connectors/anes.py) y [`gate1_v1_2b_addendum.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/etl/contracts/gate1_v1_2b_addendum.json)):

- **Exactitud numérica verificada (`0.0` error):** En `USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1.npz` (`1952–1994`), la diferencia máxima absoluta frente a nuestro cálculo autónomo es **`0.0000000000`** tanto en `state_raw` como en `state_se`, y la conmutación `VCF0009x -> VCF0009z` ya protege `2012–2024`.
- **Lista corta de 4 ajustes recomendados para dejar `Gate 1 v1.2b` sellado con calidad de publicación antes de lanzar el cómputo pesado de `Gate 2 v1.2`:**
  1. **`[Higiene Q2=A en anes.py:157–175]`:** Restringir el cálculo diagnóstico `pid7_mean_vcf0322` y `vcf0322_component_max_abs_diff` a `df[df["year_int"] <= 1995]` (actualmente promedia sobre `df` completo incluyendo las olas `1996, 2000, 2004` de `S3_MODERN_HOLDOUT` y lo exporta a `gate1_data_audit.json`).
  2. **`[Metadato exacto en gate1_v1_2b_addendum.json:61–64]`:** Corregir `"global_year_range": [1952, 2024]` de `USA_ANES_PARTY_AFFECT_LIKES` (`F10b`) a **`[1952, 2004]`** (documentando explícitamente que `2008–2024` queda cubierto por `F10` `USA_ANES_AFFECT_BIENNIAL`, o valorar si se desea añadir `F10c` `VCF0211/0212` `1964–2024`).
  3. **`[Restauración documental en docs/DATA_QUALITY_SPEC.md]`:** Reincorporar el texto íntegro de `§4.4` (universo `WEST_22 / LATAM_18 / CEE_8` y agregados `EQW/POPW` + canastas balanceadas), la tabla de campos de `§4.3` con los `4` bits de `exog_shock_flag` y las ecuaciones explícitas de `M5/M6` y `vdem_econ_lr` detalladas en [`AUDIT_DIFF_V1_1_TO_V1_2A.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/AUDIT_DIFF_V1_1_TO_V1_2A.md).
  4. **`[Desambiguación F8.ch[2]]`:** Documentar en `DATA_QUALITY_SPEC.md` / `DATA_CATALOG.md` (o renombrar a `incumbent_wh_tenure_qtr_sawtooth` si se regenera `F8`) que el canal `sawtooth` de `F8` mide duración incumbente sin signo (`>= 0`, `max |F8.ch2 - |F5.ch2|| = 0.0`).
