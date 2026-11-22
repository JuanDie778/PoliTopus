# Plano de Ingeniería, Módulos y Orquestación Multi-Agente — `politopus/gate3/` (`v1.3.2`)

> **Propósito:** Especificación ejecutable archivo por archivo para construir, certificar en seco (100% sobre datos sintéticos, `0` apertura de cuarentena en tests) y operar **`Gate 3 v1.3.2`** bajo su arquitectura de **Dos Etapas** (`Stage 1: USA Pilot` $\to$ `Stage 2: Global 47 Países`), **Tres Cámaras** (`3A Confirmatoria` $\to$ `3B Descubrimiento Abierto` $\to$ `3C Triangulación Externa`) y **Tres Carriles Paralelos**, sincronizada con **`Gate 1 v1.2b`** (`commit 7733a19`, `375` `.npz`, `28` `gate2_authorized_relpaths`, `F10b` `biennial` `D=3` `SAFEGUARD-2`), **`Gate 2 v1.2`** (`commit 8bf908c`, `16` módulos congelados) y el sello criptográfico **`docs/PREREGISTRO_v1.2_USA.json`** (`commit 7ff4836`, SHA-256 `ebc38cda…`), incluyendo **`SAFEGUARD-1` (`W-F8-PARITY`)** y **`SAFEGUARD-3` (confinamiento de `underpowered_registry` exclusivamente a `BH-FDR` `F1`)**.  
> **Contratos Padre:** [`PLIEGO_GATE3_CONFIRMATORIO.md`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate3_design/PLIEGO_GATE3_CONFIRMATORIO.md) (`v1.3.2`) y [`gate3_contracts.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate3_design/gate3_contracts.json) (`gate3_contracts_v1.3.2`).  
> **Decisiones Integradas:** `D1=A .. D10=A` + `SAFEGUARD-1..3` + sincronización exacta `7733a19` / `8bf908c` / `7ff4836`.

---

## §1. Arquitectura de Ejecución y Paralelización en Tres Carriles

```mermaid
flowchart LR
    subgraph C1["Carril 1: Motor Matemático Determinista (~3-6 min)"]
        P["PREREGISTRO_v1.2_USA.json<br/>(o PREREGISTRO_v1.2.json con stage_id)<br/>active_wave = v1.2b_anes (F10 + F10b)"] --> A3["run_gate3 --scope usa-only --chamber 3A<br/>Sella chamber_3a/*.json + .sha256"]
        A3 --> B3["run_gate3 --scope usa-only --chamber 3B-scan<br/>Sella 3b_emergence_scan.json + Top-5 + SVGs"]
    end

    subgraph C2["Carril 2: Enjambre Analítico en Paralelo (Solo Lectura de Sellados)"]
        AG1["Subagente 1: Analista Dinámico (3B)<br/>Emite 3b_emergent_hypotheses.json (H2_*)"]
        AG2["Subagente 2: Investigador Contextual (3C)<br/>Web + OpenAlex/EuropePMC/arXiv + Rivales<br/>Emite 3c_context_triangulation.json"]
        AG3["Subagente 3: Auditor Crítico Ecosistema<br/>Emite AUDIT_ECOSYSTEM_FOR_V2_0.md"]
    end

    subgraph C3["Carril 3: Ingeniería ETL Etapa 2 (Worktree Aislado)"]
        ETL2["Kits Nacionales 4-Relojes (GBR, ESP CIS, COL CEDE, MARPOR)<br/>Auditoría Nivel 1 (0 lectura sustantiva de S2_OOS / >=1996)"]
    end

    B3 --> AG1
    B3 --> AG2
    B3 --> AG3
    AG1 --> COMP["run_gate3 --scope usa-only --chamber compile-report<br/>Re-verifica hashes 3A/3B + G3-RT13 -> INFORME_STAGE1_USA.md"]
    AG2 --> COMP
    AG3 --> G20["Puente Limpio -> Gate 1/2 v2.0 -> PREREGISTRO_v2.0_GLOBAL.json"]
    ETL2 --> G20
```

---

## §2. Ganchos Certificados en `politopus/` y `etl/` (`7733a19` / `8bf908c` / `7ff4836`)

1. **`etl/core/splits.py::load_for_gate("G3", ...)`:** Valida `splits_manifest.sha256` (`gate1_splits_v1.2`), rechaza `verdict == "RECHAZADO"` y comprueba integridad SHA-256 sobre el universo de `375` `.npz` o `.parquet` (`panel_long_v1.2`).
2. **`politopus/planes.py` (`8bf908c`):** Provee el registro congelado `PLANE_REGISTRY_V12` (`19` planos incluyendo `F10` y `F10b`), `plane_registry_v12_sha256()`, `project_plane(ts, spec)` con guarda §8.1 **`DerivativeGuardError`**, filtro §8.2 **`tipo_a_plane_or_none(ts, spec)`** (`NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL` en `F4`/`F5`) y helper no diferencial `compute_sawtooth_ccf_summary(ts)`.
3. **`politopus/runners/seal_prereg.py` (`7ff4836`, `ebc38cda…`):** Sella `anchors.frozen_engine_sha256` (**los `16` módulos `.py` núcleo de `politopus/`, incluyendo `politopus/planes.py`**), `plane_registry_v1_2`, `oracle_validation_summary` con las claves exactas `G1_ANNUAL_51 .. G12_ELECTORAL_42` y los nulos `N9_STEP_IRT` + `N10_ZOH_ALTERNATION_INDEPENDENT`, `monte_carlo_protocol`, `active_wave = "v1.2b_anes"` (`F10` + `F10b` selladas; `F11 MARPOR` = `NOT_SEALED_IN_PREREG`) y `stage_contract` (`stage_id = "STAGE1_USA_PILOT"`).
4. **Tres Salvaguardas Integradas (`v1.3.2`):** `SAFEGUARD-1` (`W-F8-PARITY` en `3A`/`3C` + par homogéneo exploratorio en `3B`), `SAFEGUARD-2` (`F10b` `biennial`, `D=3`, `["A","A","A"]`) y `SAFEGUARD-3` (`power_filter.py` confina `underpowered_registry` exclusivamente a `BH-FDR` `F1`, manteniendo `F9` primario en `Q4 Arm 4B.1` y `F10b` activo en `F3`/`F4`).
5. **Guardarraíl AST (`tests/test_gate3_ast_io_isolation.py`):** Dentro de `politopus/gate3/`, **únicamente** `vault_loader.py` puede invocar `load_for_gate("G3", ...)`; el resto de módulos tiene prohibido por AST importar `np.load`, `pd.read_parquet` o acceder a `data/`.

---

## §3. Mapa Archivo por Archivo de `politopus/gate3/`

Ningún módulo de `politopus/gate3/` modifica los `16` archivos existentes de `politopus/`, preservando intacto `anchors.frozen_engine_sha256`.

### 3.1 `politopus/gate3/__init__.py` y `politopus/gate3/exceptions.py`
```python
from politopus.planes import DerivativeGuardError

class Gate3IntegrityError(RuntimeError): ...
class ScopeLockViolationError(PermissionError): ...
class ChamberOrderViolationError(Gate3IntegrityError): ...
class ZeroRetuningViolationError(Gate3IntegrityError): ...
class CausalClassViolationError(Gate3IntegrityError): ...
class IsolatedHoldoutSliceError(Gate3IntegrityError): ...
class LookaheadLeakageError(Gate3IntegrityError): ...
class MasterRunAlreadySealedError(Gate3IntegrityError): ...
class ReportProvenanceError(Gate3IntegrityError): ...

# Alias de compatibilidad exacta con §8.1 de politopus.planes
SawtoothDerivativeViolationError = DerivativeGuardError
```

### 3.2 `politopus/gate3/contracts.py` y `politopus/gate3/power_filter.py`
Carga y cruza [`gate3_contracts.json`](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/reports/gate3_design/gate3_contracts.json) (`v1.3.2`) con `PLANE_REGISTRY_V12` y el prerregistro activo de la etapa.
- `load_gate3_contracts(project_root: Path) -> Gate3Contracts`
- `resolve_family_projection(ts: PoliTensorND, contracts: Gate3Contracts)` — delega el plano primario 2D a `get_plane_spec_for_family(ts.family)` / `project_plane(ts, spec)` de `politopus.planes`, y expone además los selectores dedicados multi-canal de `Gate 3` para `Q4` (`F9`/`F1` hazard, `F8`/`F4`/`F5` desgaste) y `Q5` (`F3a`/`F3b` colas + `iqr_dim2`, `F3a/F3b × F7`, `VDEM_IDEOL × F7`).
- `map_gate3_family_to_design_id(ts: PoliTensorND) -> str` — sincronizada con [`run_gate2c_v12.py` líneas 50–83](file:///c:/Users/ussaa/Documents/Análisis%20y%20estudio%20de%20las%20tendencias%20políticas%20e%20ideológicas/politopus/runners/run_gate2c_v12.py#L50-L83) (`G1_ANNUAL_51 .. G12_ELECTORAL_42`, añadiendo para `F10` `USA_ANES_AFFECT_BIENNIAL`: `G3_BIENNIAL_22` si `CV_dt < 0.05` y `N >= 20`, `G4_ELECTORAL_16_MOD` si `CV_dt < 0.28`, o `G5_ELECTORAL_14_HIGH` si `CV_dt >= 0.28`).
- `classify_design_power_gate(design_id: str, prereg: Mapping[str, Any]) -> PowerEligibility` (`D1 = A`, `0` inspección de `X`): enruta a `underpowered_registry` en `F1` (`H1a`) los diseños con `mean_sensitivity_ref < 0.85` (`G4_ELECTORAL_16_MOD = 0.7777`, `G5_ELECTORAL_14_HIGH = 0.5468` [`F10b`], **`G12_ELECTORAL_42 = 0.8293` [`F9`]**), manteniendo `F9` activo como primario en `Q4 Arm 4B.1` y `F10` + `F10b` activos en `Q5-USA` (`F3`) y `H1d-USA` (`F4`).

### 3.3 `politopus/gate3/preflight.py`
Compuerta criptográfica de milisegundo cero con resolución flexible sin fricción (`D7 = A` + Micro-Ajuste #1).
- **Firma:** `run_gate3_preflight(project_root: Path, *, scope: str, prereg_path: Optional[Path] = None) -> PreflightContext`
- **Verificaciones obligatorias en `--scope usa-only`:**
  1. Si se pasa `--prereg-path`, usa esa ruta; si no, busca `docs/PREREGISTRO_v1.2_USA.json` y, si no existe aún con ese sufijo, cae automáticamente a `docs/PREREGISTRO_v1.2.json`.
  2. Rechaza cualquier `*draft*.json`; exige archivo hermano `.sha256` válido byte a byte.
  3. Verifica `prereg["stage_contract"]["stage_id"] == "STAGE1_USA_PILOT"` cuando `scope == "usa-only"` (y `"STAGE2_GLOBAL_47"` en `docs/PREREGISTRO_v2.0_GLOBAL.json` cuando `scope == "global"`).
  4. Comprueba `anchors` (`DATA_QUALITY_SPEC.md`, `splits_manifest.json`, `gate1_canonical_manifest.json`), igualdad exacta de `Gate2Config`, **`100%` de los `16` hashes en `anchors.frozen_engine_sha256` (incluyendo `politopus/planes.py`)** + `KineTopus` `PINNED_SHA256`, coincidencia de `plane_registry_v12_sha256()`, `all_nulls_fpr_le_005 == True` (incluyendo `N9_STEP_IRT` y `N10_ZOH_ALTERNATION_INDEPENDENT`) y `redteam_gate2 == "PASS_ZERO_LEAKS"`.
  5. Verifica oleada activa `active_wave == "v1.2b_anes"` (`F10` y `F10b` activas selladas; `F11 MARPOR` marcada `NOT_SEALED_IN_PREREG`).

### 3.4 `politopus/gate3/vault_loader.py`
Único punto autorizado de acceso a `data/canonical/` con **doble muro `ScopeLockViolationError` (`G3-RT11`)**.
- **Reglas estrictas:**
  1. **Exclusión permanente de las `28` rebanadas de `Gate 2` (`G3-RT9`):** Bloquea toda ruta listada en `gate2_authorized_relpaths` (`16` `s1_dev_relpaths` + **`3` `s1_dev_v12_ext_relpaths` [`F4, F5, F10b`]** + **`9` `s1_long_dev_relpaths`**).
  2. **Muro 1 (`usa-only` pre-lectura):** Antes de abrir disco, rechaza con `ScopeLockViolationError` cualquier ruta que no empiece por `data/canonical/by_country/USA/` o `data/canonical/sensitivity_R2/by_country/USA/`, así como cualquier entrada de manifiesto con `country_iso3 != "USA"`, `is_aggregate == True` o extensión `.parquet` multi-país.
  3. **Muro 2 (`usa-only` post-cabecera):** Tras leer `metadata_json`, verifica `meta["country_iso3"] == "USA"` y `not meta.get("is_aggregate", False)` antes de retornar `PoliTensorND`; incrementa `usa_files_opened_count` y garantiza `non_usa_files_opened_count == 0`.
  4. **Proyecciones 2D y Guardas §8.1 / §8.2 (`G3-RT5`, `G3-RT6`):** Invoca `project_plane(ts, spec)` (que lanza `DerivativeGuardError` ante cualquier canal diente de sierra) y `tipo_a_plane_or_none(ts, spec)` para `H1d` (lanzando `CausalClassViolationError` si un consumidor intenta pasar un canal `Tipo B` directamente al sismógrafo), más los cruces exactos `year_ref` para `F7` (`v2x_horacc` en $\mathbb{R}$ sin logit).

### 3.5 `politopus/gate3/monte_carlo.py` y `politopus/gate3/fdr.py`
- **`monte_carlo.py` (`D2 = A`):** Envoltorio de dos etapas Besag-Clifford sobre las funciones congeladas de `politopus/` (`B_1 = 999` con `stage=1` $\to$ si $p_1 \le 0.05$, lote independiente limpio `B_2 = 4,999` con `stage=2`, $p_{\min} = 0.0002$, semillas `BLAKE2b` independientes del número de hilos).
- **`fdr.py` (`D1 = A`, `D4 = A`):** Corrección Benjamini-Hochberg ($q \le 0.05$) separada en `PRIMARY_BLIND` (prospectivas `1996–2026` + `F10` `1978–2024` virgen en Stage 1) y `CONTINUATION_S1_FULL` (`F1–F9`, `F10b` `1952–2004`, `VDEM`, `Thermostat` en Stage 1) para `F1`, `F1_Q4`, `F2`, `F3`, `F4`, más clasificador de 5 estados `GSJS × MEAN_SE2`.

### 3.6 `politopus/gate3/continuation.py` y `manifesto_q1.py .. manifesto_q5.py`
- **`continuation.py`:** Bloquea recortes aislados de `30` años (`IsolatedHoldoutSliceError`, `G3-RT8`) y ejecuta la validación prospectiva pura `year_ref <= 1995` $\to$ `year_ref >= 1996` (`G3-RT7`).
- **`manifesto_q1.py .. manifesto_q5.py`:**
  - En `Stage 1 (--scope usa-only)`:
    * `Q1-USA`: evalúa `F2b, F2a, F4, F5, F8, USA_THERMOSTAT_BIENNIAL, VDEM_IDEOL, F1, F6, F10` y `F7` (reportando `F9` desde `underpowered_registry` en `H1a`).
    * `Q4-USA`: `Arm 4A` (`WWZ` en ciclos seculares confirmados `>= 75y`) + `Arm 4B.1` (**`F9` `1828–2024` primario** + `F1` corroboración) + `Arm 4B.2` (**`F8` `S2` `N=313`, `CV_dt = 0.2045` irregular sin `IAAFT` y `tenure_yr >= 0` sin signo** vs `F4/F5` con signo `-Dem/+Rep`).
    * `Q5-USA`: integra **`F10` (`ANES 1978–2024`, incl. era digital)**, **`F10b` (`ANES Likes 1952–2004`, contraste histórico post-II GM)**, polos legislativos `F3a/F3b` (plano `PLANE_REGISTRY_V12` + colapso `iqr_dim2`), cruces exactos `F3a/F3b × F7` y `VDEM_IDEOL × F7` (`-v2x_horacc` en $\mathbb{R}$, `-state_unbounded(v2x_libdem)`), `USA_VDEM_IDEOL` e índice $\mathcal{A}_{\text{signed}}$.
    * `Q2` y `Q3`: emiten objetos formales `{"status": "DEFERRED_STAGE2_GLOBAL", "executed": False}`.
  - En `Stage 2 (--scope global)`: habilitan además `Q1-Global` (`WEST_DEM` + `CEE_8` aparte), `Q2-Global` (Kuramoto + triple escudo anti-`N7_COMMON_DRIVER` + `LOCO`), `Q3-ESP-COL` y el panel agrupado `S2_OOS` de `Q5` (`D3 = A`).

### 3.7 `politopus/gate3/chamber_3a_confirmatory.py`
Orquesta toda la Cámara `3A` de la etapa activa, escribe `chamber_3a/3a_*.json` + `figures_3a/*.svg` y sella `chamber_3a/3a_execution_receipt.sha256` (bloqueando re-ejecución con `MasterRunAlreadySealedError`).

### 3.8 `politopus/gate3/chamber_3b_discovery.py`
Barrido numérico post-sello `3A` (`D8 = A` + Micro-Ajuste #2).
- **Precondición dura (`G3-RT12`):** Verifica `chamber_3a/3a_execution_receipt.sha256` antes de arrancar (`ChamberOrderViolationError` si falta o no coincide) y usa el mismo `vault_loader.py` con `ScopeLockViolationError` activo.
- **5 Funciones de Barrido Determinista:**
  1. `scan_cross_channel_ccf_and_mi(tensors, max_lag=12, n_surr=499)` — alinea únicamente `year_ref` / trimestres exactos comunes (`0` interpolación, integrando `compute_sawtooth_ccf_summary` de `politopus.planes` y el puente `1978–2004` entre `F10` y `F10b`), calcula `CCF(tau)` e Información Mutua por cópula gaussiana $\mathrm{MI}(\tau) = -\frac{1}{2}\ln(1 - \rho_{\text{normal-scores}}(\tau)^2)$ frente a subrogados `CAR(2)`/`IAAFT`.
  2. `scan_divided_gov_and_shock_moderation(tensors)` — interacciones de gobierno dividido (`F1/F2b`) y `exog_shock_flag` sobre tasas de cambio y desgaste.
  3. `scan_dim1_dim2_realignment(tensors)` — rotación de subespacios y dispersión `iqr_dim2` en `F2a/F3a/F3b`.
  4. `detect_pelt_bic_changepoints(series_dict)` — solver dinámico exacto `O(N^2)` en NumPy con penalización `BIC` ($\Delta\mathrm{BIC} < -6.0$) sobre `F1–F10b`.
  5. `catalog_orbital_and_wsindy_outliers(spell_results_3a, tensors)` — ranking de fechas con $|z_{\text{resid}}| \ge 2.5$ en innovaciones `WSINDy`, saltos $|\Delta\dot{\theta}|$ y distancia de Mahalanobis.
- **Serialización Garantizada (`Micro-Ajuste #2`):** En cada uno de los 5 bloques escribe tanto la lista `significant_screened` (`q_exploratory <= 0.10` / `|z| >= 2.5` / $\Delta\mathrm{BIC} < -6.0$) como **`descriptive_top_5` siempre poblada**, añadiendo en cada ítem `"passes_q_exploratory_010": bool`, `"passes_z25_threshold": bool` y `"epistemic_class": "HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS"`. Sella `3b_emergence_scan.json` + `.sha256` y figuras `figures_3b/*.svg`.

### 3.9 `politopus/gate3/chamber_3c_validator.py`
Validador estructural y criptográfico de la Cámara `3C` (`D9 = A` + Micro-Ajuste #3, `G3-RT13`).
- `validate_3c_triangulation_bundle(stage_dir: Path) -> Dict[str, Any]`:
  1. Re-verifica que `chamber_3a/*.json` y `chamber_3b/3b_emergence_scan.json` mantengan **exactamente** sus SHA-256 originales (`0` mutación matemática).
  2. Valida cada entrada de `chamber_3c/3c_context_triangulation.json`:
     - Exige al menos una fuente en `convergent_or_contextual_sources` con `source_kind` perteneciente a `{"academic_doi", "preprint_id", "institutional_primary_url", "legislative_record_url", "archival_press_url"}` y formato sintáctico válido (`10.xxxx/...`, `arXiv:...`, `PMID:...` o `https://...` verificable).
     - Exige lista no vacía `rival_explanations_and_contradictions` (candado anti-*cherry-picking*).
     - Lanza `ReportProvenanceError` si algún campo pretende alterar o reetiquetar un veredicto de `3a_manifesto_verdicts.json`.

### 3.10 `politopus/gate3/redteam_gate3.py`, `figures_svg.py`, `report_builder.py` y CLI `run_gate3.py`
- **`redteam_gate3.py`:** Ejecuta los **`13` vectores `G3-RT1..G3-RT13`** en directorios temporales con datos sintéticos (`PASS_ZERO_VIOLATIONS` obligatorio).
- **`figures_svg.py`:** Renderizador SVG puro determinista adaptado por etapa (`Stage 1`: retratos de oferta federal/termostato USA, desgaste `F8` + hazard presidencial `F9`, herradura de polos y electorado `F3a/F3b × F7` + `F10 (1978–2024)` / `F10b (1952–2004)`, mapa `FDR` USA y panel de rupturas/anomalías `3B`; `Stage 2`: conjunto global `fig1..fig6` + `3B`).
- **`report_builder.py`:** Compila `INFORME_STAGE1_USA.md` (o `INFORME_STAGE2_GLOBAL.md`) en tres partes claramente delimitadas (**Parte I: Cámara `3A`**, **Parte II: Cámara `3B`**, **Parte III: Cámara `3C`**), aplicando `verify_report_numeric_provenance` sobre toda la Parte I (`0` cifras manuales).
- **CLI `politopus/runners/run_gate3.py`:**
  ```python
  # Argumentos principales (compatibles con certificación en seco y ejecución por cámara):
  #   --scope {usa-only,global}          Obligatorio (activa ScopeLockViolationError en usa-only).
  #   --prereg, --prereg-path PATH       Defecto Stage 1: docs/PREREGISTRO_v1.2_USA.json (fallback seguro a PREREGISTRO_v1.2.json).
  #   --preflight-only                   Ejecuta únicamente preflight criptográfico (0 lectura de .npz/.parquet).
  #   --redteam-only                     Ejecuta los 13 vectores G3-RT1..G3-RT13 en tmp_path sintético (0 datos reales).
  #   --execute-master-run               Ejecuta la corrida maestra confirmatoria (3A + 3B-scan) sobre la bóveda autorizada.
  #   --chamber {preflight,redteam,3A,3B-scan,all-math,compile-report,verify-idempotency}
  #   --workers INT                      Defecto: 4 (semillas BLAKE2b deterministas).
  #   --max-ram-gb FLOAT                 Tope monitorizado RSS (defecto: 16.0).
  ```

---

## §4. Contratos Operativos de los 3 Subagentes Paralelos (Carril 2)

Una vez que `run_gate3.py --scope usa-only --chamber all-math` lacra `chamber_3a/` y `3b_emergence_scan.json`, se lanzan en paralelo (vía `invoke_subagent` o `/teamwork`):

1. **Subagente 1 — `Agente Analista Dinámico (Cámara 3B)`:**
   - *Entradas permitidas (solo lectura):* `reports/gate3_stage1_usa/chamber_3a/*.json` y `chamber_3b/3b_emergence_scan.json` (incluyendo tanto `significant_screened` como `descriptive_top_5`). **Prohibido tocar `data/`.**
   - *Salidas exclusivas:* `chamber_3b/3b_emergent_hypotheses.json` y `chamber_3b/3B_DESCUBRIMIENTO_DINAMICO.md`, formulando ecuaciones candidatas `H2_*` etiquetadas `HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS` para `Stage 2`.
2. **Subagente 2 — `Agente Investigador Contextual (Cámara 3C)`:**
   - *Herramientas:* `search_web` + skills científicas (`literature-search-openalex`, `literature-search-europepmc`, `literature-search-arxiv`). **Prohibido tocar `data/` o editar `3A`/`3B`.**
   - *Misión:* Investigar cada fecha anómala/ruptura de `3b_emergence_scan.json` y triangular `Q1-USA`, `Q4-USA`, `Q5-USA` (`F10` vs `F10b`, `F3a/F3b`, `F7`) con literatura politológica, registrando fuentes verificables (`DOI` o `URL` primaria institucional/legislativa/hemerográfica) **y al menos una explicación rival por hallazgo**.
   - *Salidas exclusivas:* `chamber_3c/3c_context_triangulation.json` y `chamber_3c/3C_TRIANGULACION_EXTERNA.md`.
3. **Subagente 3 — `Agente Auditor Crítico del Ecosistema (Rumbo a v2.0)`:**
   - *Entradas permitidas (solo lectura):* `chamber_3a/*.json`, `3b_emergence_scan.json` y `USA_GOLD_STANDARD_MASTERPLAN.md`. **Prohibido tocar los 47 países en cuarentena.**
   - *Salida exclusiva:* `reports/gate3_stage1_usa/AUDIT_ECOSYSTEM_FOR_V2_0.md` con recomendaciones técnicas concretas para `Gate 1/2 v2.0` (`MARPOR`, `CIS`, `CEDE/LAPOP`, `British Mood`) y `PREREGISTRO_v2.0_GLOBAL.json`.

---

## §5. Suite de Tests Sintéticos en Seco (`tests/test_gate3_*.py`, `0` Accesos a `data/`)

| Archivo de Test | Cobertura Exacta Verificada en `tmp_path` antes de Abrir `USA >= 1996` |
| :--- | :--- |
| `tests/test_gate3_ast_io_isolation.py` | Escaneo AST estático: prohíbe `np.load` / `pd.read_parquet` fuera de `vault_loader.py` y literales numéricos empíricos en plantillas de `report_builder.py`. |
| `tests/test_gate3_preflight_and_redteam.py` | Ejecuta los **`13` vectores `G3-RT1..G3-RT13`**: verifica rechazo de borradores, hashes mutados, *retuning*, deriva en cualquiera de los **`16` módulos (`planes.py` incluido)**, fallback limpio `PREREGISTRO_v1.2_USA.json` ↔ `PREREGISTRO_v1.2.json` (`stage_id == "STAGE1_USA_PILOT"`), `ScopeLockViolationError` (`G3-RT11`), diodo `3A → 3B → 3C` (`G3-RT12`) y validador `3C` (`G3-RT13`). |
| `tests/test_gate3_vault_projections.py` | Prueba bloqueo de `ESP`, `COL`, `GBR`, `CEE_8`, `aggregates/` y las **`28` rutas `gate2_authorized_relpaths`** (`16 + 3 [F4,F5,F10b] + 9`) bajo `--scope usa-only`; valida `PLANE_REGISTRY_V12` (`19` planos), `DerivativeGuardError` / `SawtoothDerivativeViolationError`, `tipo_a_plane_or_none` y escala no acotada de `F7.v2x_horacc`. |
| `tests/test_gate3_besag_clifford_fdr.py` | Certifica super-uniformidad exacta $\mathbb{P}_{H_0}(\hat{p}_{\text{BC}} \le u) \le u$, $p_{\min} = 0.0002$, separación `PRIMARY_BLIND` vs `CONTINUATION_S1_FULL`, enrutamiento `G12_ELECTORAL_42` (`F9 = 0.8293 < 0.85`) y `G5_ELECTORAL_14_HIGH` (`F10b = 0.5468 < 0.85`) a `underpowered_registry` en `F1`, e igualdad bit a bit con `workers=1` vs `workers=4`. |
| `tests/test_gate3_chamber_3b_and_3c.py` | Verifica `CCF + MI`, `PELT-BIC`, presencia garantizada de `descriptive_top_5` con banderas `passes_q_exploratory_010` incluso bajo ruido puro, aceptación de `DOI` + `URL` primarias institucionales/legislativas/hemerográficas y rechazo de entradas sin hipótesis rivales en `3C`. |
| `tests/test_gate3_manifesto_and_svg.py` | Verifica veredictos `Q1-USA`, `Q4-USA` (`F9` primario en `Arm 4B.1` + `F8` irregular `CV_dt=0.2045` sin signo vs `F4/F5` con signo en `Arm 4B.2`), `Q5-USA` (`F10 1978–2024` + `F10b 1952–2004` + `F3a/F3b × F7`), `DEFERRED_STAGE2_GLOBAL` para `Q2/Q3` en Stage 1, e idempotencia byte a byte de SVGs e informe tripartito. |

---

## §6. Runbook Operativo de `Stage 1: USA Pilot` (Tras Sellar `docs/PREREGISTRO_v1.2_USA.json`)

```powershell
# Paso 1: Certificar el 100% de la suite sintética y los 13 vectores Red Team (0 lecturas de data/)
uv run pytest tests/test_gate3_*.py -v
uv run python -m politopus.runners.run_gate3 --scope usa-only --chamber preflight
uv run python -m politopus.runners.run_gate3 --scope usa-only --chamber redteam

# Paso 2 (Carril 1): Ejecutar Cámara 3A (Confirmatoria Ciega USA) + Barrido Matemático Cámara 3B
uv run python -m politopus.runners.run_gate3 --scope usa-only --chamber all-math --workers 4

# Paso 3 (Carril 2 en Paralelo): Lanzar los 3 Subagentes (3B Analista + 3C Investigador + Auditor v2.0)
# -> Emiten 3b_emergent_hypotheses.json, 3c_context_triangulation.json y AUDIT_ECOSYSTEM_FOR_V2_0.md

# Paso 4: Validar inmutabilidad SHA-256 de 3A/3B, auditar esquema 3C (G3-RT13) y compilar Informe Final USA
uv run python -m politopus.runners.run_gate3 --scope usa-only --chamber compile-report
uv run python -m politopus.runners.run_gate3 --scope usa-only --chamber verify-idempotency --workers 1
```
