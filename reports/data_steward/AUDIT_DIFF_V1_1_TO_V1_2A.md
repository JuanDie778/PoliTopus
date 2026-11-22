# Auditoría *Diff* Independiente `v1.1 → v1.2a` — Certificación Criterio #7 (`Commit 5ddfb42`)

> **Auditor:** *Data Steward* Independiente de **PoliTopus**  
> **Commit auditado (`Gate 1 v1.2a`):** `5ddfb42` (`5ddfb42c28ba28467bf53136e02ff2f7a1190e49`)  
> **Artefacto JSON reproducible (`allow_nan=False`):** [`diff_audit_v1_1_to_v1_2a.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/diff_audit_v1_1_to_v1_2a.json) generado por [`run_diff_audit_v1_1_to_v1_2a.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/scripts/run_diff_audit_v1_1_to_v1_2a.py) (`SHA-256 = 11bbcbdf6d2b3b1b…`)  
> **Guardarraíl de cuarentena y aislamiento:** `0` importaciones desde `etl/` o `politopus/`; `0` escrituras fuera de `reports/data_steward/`; `0` cálculos sustantivos fuera de `USA <= 1995` (en `S2_OOS`, `>= 1996` y `{GBR, CRI, SWE, NLD, DEU} <= 1944` solo se verificaron hashes `SHA-256`, tipos, contigüidad, monotonicidad y etiquetas de partición).

---

## 1. Veredicto Ejecutivo de Certificación (`Criterio #7` de [`PLIEGO_GATE1_V1_2_USA.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/PLIEGO_GATE1_V1_2_USA.md))

**Veredicto Global:** **`CERTIFIED_PASS_WITH_2_MINOR_NOTES` (`7/7` criterios aprobados)**

| Criterio (§7 del Pliego) | Estado | Evidencia Verificada Independientemente contra `5ddfb42` |
| :--- | :---: | :--- |
| **`C1` — Preservación histórica `v1.1` y bloqueo `PREREGISTRO_v1`** | **PASS** | [`DATA_QUALITY_SPEC_v1.1.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/docs/spec_history/DATA_QUALITY_SPEC_v1.1.md) (`1eaacf8cfd06fab5…`), [`DATA_QUALITY_SPEC_v1.0.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/docs/spec_history/DATA_QUALITY_SPEC_v1.0.md) y snapshot [`reports/gate1_audit/v1_1/`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate1_audit/v1_1/splits_manifest.json) (`376d21503e5c4fe1…`) intactos; `docs/PREREGISTRO_v1.json` **no existe** (`False`) y [`seal_prereg.py`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/politopus/runners/seal_prereg.py) bloquea `--seal` al detectar deriva en las `3` anclas de `Gate 1`. |
| **`C2` — Emisión completa y paridad de `F1–F9` (`11` familias)** | **PASS** | `+33` tensores `.npz` añadidos (`337 → 370`): `11` en `by_country/USA/`, `11` en `sensitivity_R2/` y `11` rebanadas `<= 1995` para `Gate 2` (`2` en `panels/s1_dev/` + `9` en `panels/s1_long_dev/`). `11/11` aprobadas (`9` `ESPECTRAL`, `2` `PANEL`, `0` `RECHAZADO`, `0` fallos `M3`); `9/9` locales en paridad exacta con [`pliego_v1_2_feasibility.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/pliego_v1_2_feasibility.json). |
| **`C3` — Invariancia de `16` `S1_DEV` legados + cierre `P0-1` y `P0-2`** | **PASS** | **`16/16` `S1_DEV` legados y `337/337` `.npz` retenidos de `v1.1` tienen arrays idénticos bit a bit** frente a [`v1_1_array_fingerprints.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate1_audit/v1_1/v1_1_array_fingerprints.json). `P0-1`: `0` fugas `n < 4` y `0` canales `annual`/`quarterly` en `irt_level_se_only` sobre los `662` canales `RC`. `P0-2`: `HUN / VPARTY_ELECTION` reclasificado a `CONSTRUCT_FAILED` (`r = -0.7155`), `0` rescates `DPI` con inversión continua. |
| **`C4` — Guardas Anti-Tony-Blair, `F2b` sin reponderar, `F7` y `sawtooth`** | **PASS** | `F1`, `F6` y `F9` llevan `ideology_kind = "none"` en todos sus canales; `F2b` inicia estrictamente en `1933` (`C73`, `32/32` presidentes observados); `F7.v2x_horacc` declara `is_bounded = False`, `bounds = None`, `max |raw - unb| = 0.0`; `100%` de canales `deterministic_counter = True` fijan `wsindy_derivative_allowed = False`. |
| **`C5` — Partición `P1 = Opción B` y *Red Team* `15/15`** | **PASS** | `0` violaciones de partición en los `370` `.npz` y `4` paneles `.parquet` (`27` autorizados en `Gate 2`: `16` `s1_dev` legados + `2` `s1_dev` ext + `9` `s1_long_dev` exclusivos de `USA <= 1995`; `343` `.npz` en cuarentena). Suite *Red Team* `15/15` bloqueados (`PASS_ZERO_LEAKS`, incluidos `V12–V15`). |
| **`C6` — Sellos criptográficos, invariantes de memoria e idempotencia** | **PASS** | `spec_v1.2` (`4a4d2d376e090645…`) y `splits_manifest` `5ddfb42` (`b49b199a246b2d16…`) verificados; `370/370` `.npz` en disco coinciden en `SHA-256` de archivo con `5ddfb42`, cumplen `float64 C_CONTIGUOUS`, `dt > 0`, `exog_shock_flag uint8 <= 15` y coinciden con el archivo congelado [`reports/gate1_audit/v1_2a/`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate1_audit/v1_2a/splits_manifest.json). |
| **`C7` — Auditoría *diff* y documentación de hallazgos menores `(a)` y `(b)`** | **PASS** | Documentados al detalle en §4 abajo (ninguno invalida los arrays ni la cuarentena de `v1.2a`; ambos pueden cerrarse limpiamente en el micro-pase de `v1.2b` antes de correr `Gate 2 v1.2`). |

> [!NOTE]
> **Nota de coexistencia en árbol de trabajo (`5ddfb42` vs `HEAD` actual `f700f1e`):** Mientras se ejecutaba esta auditoría independiente contra el árbol Git inmutable de `5ddfb42`, el agente principal avanzó en paralelo con los commits `a5320d4` / `759897f` (borrador de ingesta `ANES v1.2b`, `+5` `.npz` hasta `375`) y `f700f1e` (`politopus` multicanal). Nuestra verificación confirmó que **los `370/370` archivos `.npz` emitidos en `5ddfb42` permanecen intactos en disco con exactamente el mismo `SHA-256` de archivo**, y el snapshot exacto de `5ddfb42` quedó preservado en [`reports/gate1_audit/v1_2a/`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate1_audit/v1_2a/gate1_data_audit.md).

---

## 2. Paridad Independiente de las 11 Familias de `USA v1.2a` (`<= 1995`)

Recalculando de forma autónoma `M1–M6` directamente sobre los arrays `.npz` de `panels/s1_dev/` y `panels/s1_long_dev/` (`USA <= 1995`):

| Código | `spell_id` (`<= 1995`) | Reloj | Ventana | `N_obs` | `Span (y)` | `CV_dt` | `Max_Gap` | `min SNR (dB)` | Veredicto Indep. | Paridad vs. Pliego |
| :-: | :--- | :---: | :---: | ---: | ---: | ---: | ---: | :---: | :---: | :---: |
| `F1` | `USA_USA_EXEC_COMPETITION_BIENNIAL_S1LONG_S1` | `biennial` | `1857–1995` | `70` | `137.8356` | `0.0098` | `2.0000` | `NO_EVAL` (`exact`/`none`) | **`ESPECTRAL`** | `EXACT` (`Δspan = 0.0`) |
| `F2a` | `USA_USA_VOTEVIEW_BICAMERAL_BIENNIAL_S1LONG_S1` | `biennial` | `1857–1995` | `70` | `137.8356` | `0.0098` | `2.0000` | `+5.936` | **`ESPECTRAL`** | `EXACT` (`Δspan = 0.0`) |
| `F2b` | `USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_S1LONG_S1` | `biennial` | `1933–1995` | `32` | `61.8356` | `0.0146` | `2.0000` | `+3.644` | **`ESPECTRAL`** | `EXACT` (`Δspan = 0.0`) |
| `F3a` | `USA_USA_PARTY_POLES_HOUSE_S1LONG_S1` | `biennial` | `1857–1995` | `70` | `137.8356` | `0.0098` | `2.0000` | `+5.959` | **`ESPECTRAL`** | `EXACT` (`Δspan = 0.0`) |
| `F3b` | `USA_USA_PARTY_POLES_SENATE_S1LONG_S1` | `biennial` | `1857–1995` | `70` | `137.8356` | `0.0098` | `2.0000` | `+2.905` | **`ESPECTRAL`** | `EXACT` (`Δspan = 0.0`) |
| `F4` | `USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1` | `annual` | `1952–1995` | `44` | `43.0000` | `0.0000` | `1.0000` | `+9.190` | **`PANEL`** | `EXACT` (`Δspan = 0.0`) |
| `F5` | `USA_USA_MOOD_QUARTERLY_S1DEV_S1` | `quarterly` | `1958–1995` | `149` | `37.0000` | `0.0000` | `0.2500` | `+12.115` | **`PANEL`** | `EXACT` (`Δspan = 0.0`) |
| `F6` | `USA_USA_HOUSE_POPVOTE_BIENNIAL_S1LONG_S1` | `biennial` | `1900–1994` | `48` | `93.9945` | `0.0049` | `2.0192` | `NO_EVAL` (`none`) | **`ESPECTRAL`** | `EXACT` (`Δspan = 0.0055y`)* |
| `F7` | `USA_USA_INST_EROSION_ANNUAL_S1LONG_S1` | `annual` | `1900–1995` | `96` | `95.0000` | `0.0000` | `1.0000` | `+15.827` | **`ESPECTRAL`** | `EXACT` (`Δspan = 0.0`) |
| `F8` | `USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2` | `quarterly` | `1945–1995` | `196` | `50.5000` | `0.2045` | `0.7500` | `+17.011` | **`ESPECTRAL`** | Fase 1B verificada (`S2` posbélico)** |
| `F9` | `USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1` | `electoral` | `1828–1992` | `42` | `163.9973` | `0.0022` | `4.0164` | `NO_EVAL` (`none`/`exact`) | **`ESPECTRAL`** | Fase 1B verificada (`42` comicios) |

- \*En `F6`, la diferencia de `0.0055` años (`~2` días) proviene de que el ETL usó la fecha histórica exacta `historical_date` de cada elección en `vparty.RData` en lugar del ancla fija `5-nov`, lo cual es **más exacto** que el script preliminar.
- \*\*En `F8`, tal como previó nuestro Pliego, las encuestas de FDR (`1941–1943`) tuvieron un silencio bélico `> 1.0` año antes de `1945Q2`, por lo que `M2` (`Gap_Limit = 1.0y`) cortó limpiamente el tramo corto `_S1` (`RECHAZADO` por `M1`) y preservó íntegro el tramo `_S2` (`1945Q2–1995Q4`, `N = 196`, `Span = 50.50y`, `Max_Gap = 0.75y <= 1.0y`, `CV_dt = 0.2045` malla irregular sin interpolar los `7` trimestres sin encuesta Gallup).

---

## 3. Trazabilidad Exacta del Cierre de `P0-1` y `P0-2`

### 3.1 Cierre de `P0-1` (`M5`: `n < 4 -> insufficient_n` y años bisiestos `GSJS`)
Sobre los **`662` canales `RC`** evaluados en `5ddfb42:reports/gate1_audit/gate1_spell_metrics.json`, verificamos `0` fugas de tramos `2 <= N < 4` y `0` canales anuales/trimestrales (`N >= 4`) enviados erróneamente a `irt_level_se_only`. El descenso de `irt_level_se_only` de **`105` (`v1.1`) → `90` (`v1.2a`, `-15` canales)** queda explicado canal por canal en [`diff_audit_v1_1_to_v1_2a.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/data_steward/artifacts/diff_audit_v1_1_to_v1_2a.json):
- **`12` canales en `10` *spells* ultra-cortos (`N = 3`)** pasaron de `irt_level_se_only` a **`insufficient_n`** (`5 → 17`): `GRC_VDEM_IDEOL_RC_S2` (`1`), `COL_VDEM_IDEOL_RC_S1` (`1`), `ECU_VDEM_IDEOL_RC_S5` (`1`), `GRC_VDEM_INST_RC_S2` (`2`), `PRT_VDEM_INST_RC_S1` (`1`), `ARG_VDEM_INST_RC_S5` (`1`), `COL_VDEM_INST_RC_S1` (`1`), `ECU_VDEM_INST_RC_S5` (`1`), `PER_VDEM_INST_RC_S2` (`1`) y `PER_VPARTY_ELECTION_RC_S1` (`2`).
- **`1` canal anual con año bisiesto (`DOM_VDEM_INST_RC_S1`, `N = 4`, `mean_dt = 1.00000125`)** pasó de `irt_level_se_only` a **`gsjs_temporal`** (`321 → 326`, sumado a los `+4` canales nuevos de `F4`, `F5` y `F7`).
- Los `2` canales restantes corresponden al tramo `VPARTY_ELECTION` de `HUN`/ajuste `RC` menor. Ningún `.npz` aceptado cambió sus valores (`337/337` idénticos).

### 3.2 Cierre de `P0-2` (`HUN` e inversión continua severa antes de `DPI`)
- En `v1.1`, `HUN / VDEM_IDEOL` ya figuraba como `CONSTRUCT_FAILED` (`r = -0.7155` vs `vparty_election`, `n = 8`), pero `HUN / VPARTY_ELECTION` había sido rescatado asimétricamente a `CONVERGENT_VALIDATED` (`primary_allowed = True`) por `dpi_2020` (`r = +0.5386`, `n = 8`).
- En `5ddfb42` (`v1.2a`), `HUN / VPARTY_ELECTION` pasa simétricamente a **`CONSTRUCT_FAILED` (`primary_allowed = False`, `r = -0.7155` vs `vdem_annual`, `n = 8`)**, y en los `48` países existen **`0` casos** donde `CORROBORATED_ORDINAL_DPI` valide una serie con inversión continua `r <= -0.35`.
- **Por qué `removed_from_v11_count == 0`:** verificamos en `v1_1/gate1_spell_metrics.json` que `HUN_VPARTY_ELECTION_RC_S1` tenía `n_obs = 8 < 10` (`Span = 28.0y`), por lo que ya había sido `RECHAZADO` por `M1` en `v1.1` sin emitir `.npz`.

---

## 4. Auditoría Forense de los Dos Hallazgos Menores Detectados

### 4.1 Hallazgo Menor `(a)` — Compresión Normativa de [`docs/DATA_QUALITY_SPEC.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/docs/DATA_QUALITY_SPEC.md) (`v1.2` vs `v1.1`)

Al actualizar la especificación de `v1.1` (`221` líneas, `23` encabezados) a `v1.2` (`148` líneas, `21` encabezados, `-73` líneas), el código de `etl/` preservó intactos todos los invariantes y los `20` agregados regionales, pero **el documento normativo sufrió una compresión excesiva** que omitió cláusulas necesarias para que un lector externo audite el dataset sin leer el código fuente:

1. **Omisión total de `§4.4` (Universo de 48 países y Agregados Macro-Regionales):** El título `## 4.` (línea `99`) sigue anunciando *"y Agregados Regionales"*, pero tras `### 4.3` (línea `106`) salta directamente a `## 5.` (línea `110`). Desaparecieron las listas explícitas de `WEST_22`, `LATAM_18` y `CEE_8` (y la prohibición de mezclar `CEE_8` en `WEST_DEM`), las ponderaciones `EQW`/`POPW`, la propagación $se_{\mathrm{agg}}(t) = \sqrt{\sum w_{c,t}^2 se_{c,t}^2}$, el campo `n_countries` (`int32`) y las canastas `UNBALANCED_RC` vs. `BALANCED_POST1950`/`BALANCED_POST1980`. *(Verificado en disco: los `20/20` `.npz` de `data/canonical/aggregates/` siguen presentes y bit a bit idénticos a `v1.1`).*
2. **Omisión de la tabla de campos de `§4.3` y de la máscara de 4 bits `exog_shock_flag`:** En `v1.1` (líneas `150–159`) figuraba la tabla formal de `PoliStateTensor` con `t_years`, `year_ref`, `dt_prev`, `state_raw`, `state_unbounded`, `state_se` y la definición bit a bit de **`exog_shock_flag` (`uint8`: `bit 0` shock global `1914–18, 1929–33, 1939–45, 2008–09, 2020–21`; `bit 1` recesión `< -2.0%` PIB; `bit 2` conflicto interno; `bit 3` transición `RC` en `t ± 1`)**. En `v1.2` la palabra `exog_shock_flag` ni siquiera aparece en el documento. *(Verificado en disco: `370/370` `.npz` siguen incluyendo `exog_shock_flag` `uint8` contiguo en `0..15`).*
3. **Compresiones secundarias adicionales detectadas en el *diff* línea a línea:**
   - En `§2 M5` y `M6` se omitieron la regla explícita de **doble régimen de ruido en `Gate 2`** (`GSJS` optimista vs. `mean(se_t^2)` pesimista), el uso de `N_eff` sobre **residuos de la EDO** en el `BIC` de `WSINDy`, la ecuación explícita de Bretherton y la fórmula de encogimiento de Smithson-Verkuilen $\varepsilon = 1/(2 N_{\mathrm{obs}})$.
   - En `§3` y `§3.1` se omitieron la tabla comparativa `Tipo A` ($\mathcal{F}_t$) vs. `Tipo B` ($\mathcal{F}_T$) y la fórmula explícita `vdem_econ_lr = 0.5 * (v2clstown - v2dlunivl)`.
   - En `§5` (`Gate 3`), `BH-FDR` pasó de `q < 0.05` (`v1.1` línea `199`) a `q <= 0.05` (`v1.2` línea `127`, alineado con `Gate2Config.fdr_q_gate3 = 0.05`; conviene dejar constancia explícita).

### 4.2 Hallazgo Menor `(b)` — Asimetría de Signo y Nombre en `F8.exec_signed_tenure_qtr_sawtooth` vs. `F5`

Inspeccionando directamente en `USA <= 1995` los `.npz` de `F8` (`USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2.npz`, `1945–1995`, `N = 196`) y `F5` (`USA_USA_MOOD_QUARTERLY_S1DEV_S1.npz`, `1958–1995`, `N = 149`, `146` trimestres comunes exactos):

- **Hecho verificado:** En los `146` trimestres comunes (`1958Q4–1995Q4`), `F8.ch[1]` y `F5.ch[1]` (`exec_exp_stock_qtr_d8yr`) son idénticos (`max |Δ| = 0.0`, con signo partidista `Dem < 0 / Rep > 0`), mientras que en `ch[2]` (`exec_signed_tenure_qtr_sawtooth`):
  - **`F5.ch[2]` lleva signo partidista:** rango `[-7.8195, +11.8195]` (`60` trimestres negativos).
  - **`F8.ch[2]` almacena duración sin signo (`tenure >= 0`):** rango `[+0.0712, +19.7017]` (`0` trimestres negativos), verificándose exactamente `max |F8.ch[2] - |F5.ch[2]|| = 0.000000`.
  - Ambos canales llevan `deterministic_counter = True` y **`wsindy_derivative_allowed = False`** (ninguno puede entrar a derivadas `WSINDy`).
- **Diagnóstico sustantivo y geométrico:**
  - En `F8`, `ch[0]` (`gallup_net_approval`) mide la aprobación neta del presidente **incumbente** sin signo partidista (`ideology_kind = "none"`). Por tanto, que `ch[2]` sea `tenure >= 0` sin signo **es sustantivamente acertado** para medir la erosión de mandato de Mueller: en `1945–1995`, `corr(gallup_net_approval, F8.ch[2] unsigned) = -0.3447`, mientras que contra el stock firmado por partido `F8.ch[1]` la correlación lineal es casi nula (`+0.0235`) porque presidentes populares/impopulares ocurren en ambos partidos.
  - **El defecto es únicamente léxico (y de grupo de simetría en `ch[1]`):** llamar `exec_signed_tenure_qtr_sawtooth` a una variable no negativa (`>= 0`) cuando en `F5` ese mismo nombre sí lleva signo induce a error al leer nombres de canales; asimismo, cualquier plano 2D `(gallup_net_approval, exec_exp_stock_qtr_d8yr)` en `Gate 2` debe tener presente que `ch[0]` es relativo al incumbente y `ch[1]` es relativo al partido (`Dem/Rep`).
- **Recomendación limpia para el cierre de `v1.2b`:**
  1. Si se desea preservar `370/370` hashes de archivo de `v1.2a` sin tocar `F8`: documentar explícitamente en `DATA_CATALOG.md` y `DATA_QUALITY_SPEC.md` que `F8.exec_signed_tenure_qtr_sawtooth` representa `|signed_tenure| >= 0` (`ideology_kind = "none"`).
  2. Si se acepta regenerar únicamente `F8` dentro de `v1.2b`: renombrar `F8.ch[2]` a `incumbent_wh_tenure_qtr_sawtooth` (homólogo a `F1.incumbent_wh_tenure_yr` y `F9.incumbent_wh_tenure_yr_pre_elec`).
