# AGENTS.md — Constitución Operativa y Guardrails para Agentes en PoliTopus

> **Lectura obligatoria antes de ejecutar cualquier herramienta, script o edición.**  
> Este repositorio aloja un experimento científico confirmatorio preregistrado con cuarentena criptográfica (`Stage 1: USA Pilot` sellado; `Stage 2: 47 países globales` **100 % virgen**). Romper cualquiera de las líneas rojas abajo invalida la integridad científica del estudio.

---

## 1. Seis Líneas Rojas Inviolables

1. **CEGUERA ABSOLUTA SOBRE `S2_OOS`, `S3_*` Y `aggregates/`:**
   - **PROHIBIDO** leer, inspeccionar, resumir, graficar o imprimir valores de estado (`state_raw`, `state_unbounded`, `state_se`) ni filas sustantivas de países fuera de `S1_DEV <= 1995` (`{CRI, DEU, GBR, NLD, SWE, USA}`) en:
     - `data/canonical/by_country/**` (los `47` países no-USA y tramos `>= 1996`),
     - `data/canonical/aggregates/**`,
     - `data/canonical/panels/cabinet_episodes_v2_0.parquet` y `wdi_macro_controls_v2_0.parquet` (solo sus espejos cuarentenados en `data/canonical/panels/s1_dev/` están autorizados para calibración `Gate 2`),
     - datos crudos de países `S2_OOS` dentro de `data/raw/**`.
   - **Permitido:** oráculos sintéticos (`oracles/`), artefactos ya sellados de `Stage 1 (USA)`, cortes `S1_DEV <= 1995` cargados exclusivamente vía `load_for_gate("G2")` / `load_authorized_gate2_v20_tensor()`, e inspecciones Nivel 1 de metadatos (esquemas, nombres de columnas, conteos agregados, hashes `SHA-256`).

2. **INMUTABILIDAD BIT A BIT DE `Stage 1 (USA)` Y LOS `16` MÓDULOS `v1.2` CONGELADOS:**
   - **PROHIBIDO** modificar ni un solo byte de:
     - Los **16 módulos `v1.2`** listados en §2 (`FROZEN_ENGINE_MODULES`).
     - Todo el paquete **`politopus/gate3/`** (`Stage 1 USA`).
     - Los **`375` tensores `.npz` `v1.2b`** y `data/canonical/splits_manifest.json` (+ `.sha256`).
     - Los artefactos sellados de `Stage 1`: `docs/DATA_QUALITY_SPEC.md` (`v1.2`) + `docs/DATA_QUALITY_SPEC_v1.2.sha256`, `docs/MANIFIESTO_v1.0_ARCHIVO.md`, `docs/PREREGISTRO_v1.2_USA.json` + `.sha256`, y `reports/gate3_stage1_usa/**`.
   - Toda funcionalidad nueva se construye en **módulos aditivos** (`*_v2.py`, `politopus/gate3_v2/`, `oracles/*_v2.py`, `docs/DATA_QUALITY_SPEC_v2.0.md`, etc.).

3. **PROHIBIDO SELLAR O DISPARAR `Stage 2` SIN AUTORIZACIÓN HUMANA EXPLÍCITA:**
   - **NUNCA** ejecutes `--seal-prereg-v2` ni `--execute-stage2-global` en `politopus.runners.run_gate3_v2` por iniciativa propia (tampoco con `--allow-wave-override`).
   - En trabajo autónomo o nocturno, solo están permitidos `--dry-run`, `--redteam-only`, tests sobre datos sintéticos y calibración `Gate 2` sobre oráculos + `S1_DEV <= 1995`.

4. **AISLAMIENTO AST EN `politopus/` Y `oracles/`:**
   - Todo módulo bajo `politopus/` (salvo los 3 cargadores de bóveda autorizados: `politopus/data_access.py`, `politopus/gate3/vault_loader.py` y `politopus/gate3_v2/vault_loader_v2.py`) tiene **prohibido importar `pandas`, `pyarrow` o `etl`**, prohibido llamar a `np.load` directo, y prohibido leer `.oracle_id`.
   - Todo código nuevo debe pasar `pytest tests/test_gate2_ast_quarantine.py`.

5. **SEPARACIÓN CAUSAL `Tipo A` vs `Tipo B` Y CERO INTERPOLACIÓN:**
   - Ninguna serie *dyad-ratios* (`EAD 3.0` suavizada o no suavizada, `Bartle GBR Mood`, `Stimson Mood`) ni `IRT` (`V-Dem`, `V-Party`) puede clasificarse como `Tipo A` ni entrar en `Q6` (`seismograph_v2.py`).
   - Prohibido interpolar huecos temporales; en `EAD 3.0` se exige `(app_marginals_obs > 0) & (neg_marginals_obs > 0)`; en `WDI` se prohíbe concatenar `wdi_unemp_nat_pct` (`< 1991`) dentro de `wdi_unemp_ilo_pct` (`1991+`); respetar siempre la Regla Anti-Tony-Blair (`USA <= 1932`, `GBR <= 1944`, `COL 1958–1974`, cero uso de `ParlGov left_right`).

6. **SEGURIDAD, LICENCIAS Y HIGIENE DE DATOS CRUDOS:**
   - **PROHIBIDO** sortear CAPTCHAs, desafíos anti-bot (ej. Uniandes DataHub `/challenge`) o *paywalls*, y prohibido *scraping* frágil de portales JS.
   - **PROHIBIDO** añadir archivos crudos de `data/raw/manual/` (`ANES`, `CIS España`, `DPI2023`, `EAD 3.0`, `MARPOR`, `Mood5224`) ni claves `.env` al control de versiones git.

---

## 2. Módulos Congelados y Registro de Contratos Vigentes (`v2.0.3`)

### Los 16 Módulos `v1.2` Congelados (NO TOCAR JAMÁS)
```text
politopus/config.py       politopus/data_access.py  politopus/decision.py     politopus/engine_bridge.py
politopus/extremes.py     politopus/geometry.py     politopus/io_utils.py     politopus/noise.py
politopus/pipeline.py     politopus/planes.py       politopus/seismograph.py  politopus/smoothing.py
politopus/spectral.py     politopus/surrogates.py   politopus/sync.py         politopus/wsindy.py
```

### Los 4 Módulos Aditivos `v2.0` (Base del Futuro Sello `PREREGISTRO_v2.0_GLOBAL.json`)
```text
politopus/planes_v2.py    politopus/seismograph_v2.py    politopus/sync_v2.py    politopus/panel_fe_v2.py
```
> Si alguna tarea autorizada modifica `politopus/planes_v2.py`, recuerda que cambia `plane_registry_v20_sha256()` y debe resincronizarse en `reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json` y `reports/gate3_design/v2_0/gate3_contracts_v2_0.json` antes de correr `tests/test_gate3_v20_redteam.py`.

### Fuentes de Verdad Vigentes (`v2.0.3` — 0 discrepancias)
- Constitución científica: [`Manifiesto.md`](Manifiesto.md) (`v2.0`)
- Norma de calidad y cuarentena: [`docs/DATA_QUALITY_SPEC_v2.0.md`](docs/DATA_QUALITY_SPEC_v2.0.md)
- Contrato `Gate 1 v2.0.3`: [`reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json`](reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json)
- Contrato `Gate 3 v2.0.3`: [`reports/gate3_design/v2_0/gate3_contracts_v2_0.json`](reports/gate3_design/v2_0/gate3_contracts_v2_0.json)
- Umbrales calibrados `Gate 2 v2.0`: [`reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json`](reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json)
- Hoja de ruta y matriz de empalme: [`docs/ROADMAP.md`](docs/ROADMAP.md)

### Activos Operativos y de Publicación Integrados (`Fase B2` — Mantener Sincronizados)
- Verificador integral 1-clic: [`scripts/verify_reproducibility.py`](scripts/verify_reproducibility.py) (sellos `SHA-256`, `20` módulos, `4-way`, `PYTHONHASHSEED`, `S2_OOS=0`)
- Auditoría ciega Nivel 1 (`47p`): [`scripts/audit_level1_coverage_readiness.py`](scripts/audit_level1_coverage_readiness.py) $\to$ [`reports/overnight/level1_coverage_readiness.md`](reports/overnight/level1_coverage_readiness.md)
- Fronteras de potencia y sensibilidad: [`politopus/runners/run_gate2_power_v20.py`](politopus/runners/run_gate2_power_v20.py), [`politopus/runners/run_gate2_sensitivity_v20.py`](politopus/runners/run_gate2_sensitivity_v20.py)
- Manuscrito y apéndice vivos pre-`Stage 2`: [`docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`](docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md), [`docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md`](docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md)
- Motor vectorial de figuras (`stdlib`, `0` dependencias): [`scripts/figures/build_all_figures.py`](scripts/figures/build_all_figures.py) $\to$ [`reports/figures_v2_preview/index.html`](reports/figures_v2_preview/index.html)

---

## 3. Convenciones de Entorno, Cómputo y Commits

- **OS / Shell / Python:** Windows + PowerShell; usar siempre `.venv\Scripts\python.exe` y `.venv\Scripts\pytest.exe` (entorno `uv`, Python `3.12`).
- **Presupuesto de RAM (`16 GB`) y BLAS:** en scripts paralelos con `ProcessPoolExecutor`, usar `--workers 4` como máximo y fijar `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`; precalentar `get_topology_diagnostics(mode="auto")` en el hilo principal antes de abrir `ThreadPoolExecutor`.
- **Determinismo:** prohibido usar `hash(str)` de Python para derivar semillas (varía con `PYTHONHASHSEED`); emplear `hashlib.blake2b` o `stateless_stage_rng(...)`.
- **Finales de línea:** guardar archivos `.py`, `.md`, `.json`, `.sha256`, `.svg` y `.html` con `LF` (`\n`, garantizado por [`.gitattributes`](.gitattributes)).

---

## 4. Checklist Obligatorio Antes de Cerrar Cualquier Commit o Turno

```powershell
# 1. Verificar cero modificaciones en los 16 módulos v1.2, gate3 v1 y spec v1.2
git diff --stat stage1-usa-v1.2-complete..HEAD -- politopus/gate3/ docs/DATA_QUALITY_SPEC.md docs/DATA_QUALITY_SPEC_v1.2.sha256 docs/PREREGISTRO_v1.2_USA.json reports/gate3_stage1_usa/

# 2. Verificar que Stage 2 sigue sin sellar ni abrir
Test-Path docs/PREREGISTRO_v2.0_GLOBAL.json     # Debe devolver False
Test-Path reports/gate3_stage2_global           # Debe devolver False

# 3. Verificador integral 1-clic (20 módulos, 6 sellos SHA-256, 4-way, PYTHONHASHSEED y S2_OOS=0)
.venv\Scripts\python.exe scripts/verify_reproducibility.py

# 4. Correr batería v2.0 + AST + Red Team RT1–RT18 + contrato v1.2b + suites Fase B2
.venv\Scripts\pytest.exe tests/test_gate1_v12b_anes.py tests/test_gate1_v20_global.py tests/test_gate2_v20_oracles_and_calibration.py tests/test_gate2_v20_power_frontiers.py tests/test_gate2_v20_sensitivity.py tests/test_gate2_ast_quarantine.py tests/test_gate3_v20_redteam.py tests/test_v20b_marpor_e2e_rehearsal.py tests/test_gate3_v20_edge_cases_and_perf.py tests/test_figures_svg_generator.py -q
```

Al reportar resultados, separa explícitamente lo **verificado en ejecución real** de cualquier supuesto o paso diferido, y confirma en cada informe el conteo `s2_oos_files_opened_count == 0`.
