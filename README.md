# PoliTopus — Dinámica de Fases, Fricción Institucional y Umbrales en Tendencias Políticas e Ideológicas

[![Stage 1 USA](https://img.shields.io/badge/Stage%201%20USA-Sellado%20(v1.2)-2ea44f)](#estado-actual-del-proyecto)
[![Stage 2 Global](https://img.shields.io/badge/Stage%202%20(47%20Pa%C3%ADses)-Virgen%20%7C%20v2.0.4%20%2B%20v2.0b%20listo-0969da)](#estado-actual-del-proyecto)
[![Red Team](https://img.shields.io/badge/Red%20Team-20%2F20%20Gate%201%20%7C%2018%2F18%20Gate%203%20v2-6f42c1)](#instalaci%C3%B3n-cli-y-verificaci%C3%B3n)

**PoliTopus** es una plataforma de investigación empírica reproducible en ciencia política cuantitativa, física estadística y sistemas dinámicos. Evalúa seis preguntas centrales (**`Q1–Q6`** en [`Manifiesto.md`](Manifiesto.md)) sobre ciclos termostáticos amortiguados frente a equilibrios puntuados, sincronización internacional neta de shocks macroeconómicos, desgaste ejecutivo frente a calcificación partidista, simetría o asimetría en la erosión institucional de extremos y señales tempranas causales (*Critical Slowing Down*) en un universo de **48 democracias** (`WEST_22`, `LATAM_18`, `CEE_8`).

Su diseño constitucional sigue el principio **"Ciencia antes que Dogma"**: separación estricta `Tipo A` (causal/contemporáneo) vs. `Tipo B` (retro-codificado/latente), cero interpolación, certificación anti-*Slutsky-Yule* sobre oráculos sintéticos (`FPR <= 0.05` a `1,000` réplicas/celda), cuarentena criptográfica `SHA-256` contra *p-hacking*/*HARKing* y contraste confirmatorio ciego en dos etapas.

---

## Estado Actual del Proyecto

| Etapa / Compuerta | Estado Real Verificado | Referencia / Sello |
| :--- | :--- | :--- |
| **`Stage 1: USA Pilot` (`v1.2`)** | **COMPLETADO, SELLADO E INMUTABLE** (`3A`, `3B`, `3C`, `INFORME_STAGE1_USA.md`, auditoría independiente `AUDIT_ECOSYSTEM_FOR_V2_0.md`) | `tag: stage1-usa-v1.2-complete` (`adbf587`), prereg `ebc38cda…`, **`0` archivos no-USA abiertos** |
| **Constitución y Pliegos `v2.0.3`** | **CONVERGIDOS AL 100 % (`0` discrepancias)** entre `Auditor`, `Gate 3`, `planes_v2.py` y `registry_v2.py` | `Manifiesto.md` (`v2.0`), `plane_registry_v20_sha256 = fc253ff78bd9daaf…` |
| **`Gate 1 v2.0b` (`wave = v2.0b_marpor`)** | **CERTIFICADO (`20/20 PASS_ZERO_LEAKS`)** con `MARPOR MPDS2025a`, `ESP_CIS_SYMPATHY_QUARTERLY` (`131` trim. `Tipo A`), `EAD 3.0`, `ParlGov`, `DPI2023`, `V-Dem F7`, `V-Party`, `WDI`, `Garzia 3ch` y `Bartle GBR` (`585` `.npz`: `375` `v1.2b` + `210` `v2.0`) | `reports/data_steward/AUDIT_GATE1_V2_0B_CERTIFICATION.md`, `splits_manifest_v2_0.json` (`666e4b1c…`) |
| **`Gate 2 v2.0.4` (Oráculos y Calibración)** | **CERTIFICADO (`1,000` réplicas/celda, `0` acceso `S2_OOS`)**: `N11 <= 0.046` (`Q6 v2.0.4` $V_m$ sobre $X_{m-1}$, `P5b_Hopf = 0.247`), `N7 = 0.006`, `N12 = 0.038`, `N8 = 0.048`, `P2` invariante (`1.39e-17`), `N10_v2 -> AutoDowngradeTo3B`, `tau_1/2 = 8.0a / 3.0a` | `reports/gate2_v2_0/GATE2_V2_0_CALIBRATION_REPORT.md` |
| **`Gate 3 v2.0` (`politopus/gate3_v2/`)** | **CERTIFICADO PRE-SELLO (`18/18` Red Team `RT1–RT18` + `verify_reproducibility.py` + `70/70` tests `AGENTS.md` §4)** | Anclas sincronizadas (`12ba26db…`), **`PREREGISTRO_v2.0_GLOBAL.json` NO sellado** |
| **Fases B2 + B2.5 + B3 (Empalme Completo)** | **COMPLETADAS AL 100 % EN `master`:** fronteras `P5/P5b_Hopf/P6..P8` + *baselines*, sensibilidad `S1_DEV`/`N10_v2`, radiografía real `47p` (`v2.0b_marpor`), benchmark `47p` (`34–55 min`, `0.617 GB` RAM), manuscrito/apéndice y `6` figuras `.svg` + `index.html` sincronizados. | `reports/overnight/level1_coverage_readiness.md`, `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`, `reports/figures_v2_preview/index.html` |
| **Siguiente Hito (`Fase C` — Puerta Humana)** | **47 países no-USA permanecen 100 % vírgenes (`s2_oos_files_opened_count == 0`)**; listo únicamente para inspección humana y autorización explícita de `--seal-prereg-v2` $\rightarrow$ `--execute-stage2-global --workers 4`. | Ver [`docs/ROADMAP.md`](docs/ROADMAP.md) |

---

## Arquitectura de las 3 Compuertas (`Gates`)

```text
[Gate 1: ETL + Calidad M1–M6]  ──►  [Gate 2: Oráculos + S1_DEV <= 1995]  ──►  🔒 SHA-256  ──►  [Gate 3: Contraste Ciego]
       etl/ (v1.2 + v2.0)             oracles/ + politopus/ (v1.2 + v2.0)    PREREGISTRO         politopus/gate3_v2/
  48 países · 0 interpolación         1,000 réplicas/celda · FPR <= 0.05     Zero retuning       Disparo único (3A/3B/3C)
```

### Estructura del Repositorio

- **`etl/`** — Ingesta reproducible, conectores (`vdem.py`, `vparty.py`, `parlgov.py`, `dpi.py`, `wdi.py`, `marpor.py`, `ead_approval.py`, `garzia_ap.py`, `gbr_mood.py`, `col_kit.py`, `esp_cis.py`, `voteview.py`, `stimson.py`, `anes.py`, `ucsb_app.py`), cascada causal de signo (`etl/core/bloc_sign.py`), paneles Parquet (`etl/core/cabinet_panel.py`), contratos (`etl/core/registry_v2.py`) y Red Team `V1–V20` (`etl/core/redteam_v2.py`).
- **`oracles/`** — Generadores sintéticos de verdad analítica (`nulls.py`, `positives.py`, `sampling.py` `v1.2` + `nulls_v2.py`, `positives_v2.py`, `sampling_v2.py` `v2.0`: `N7_WDI`, `N8_Panel`, `N10_v2`, `N11_SecularDrift`, `N12_ENP`, `P2_Thermostat_v2`, arquetipos `G13–G16`).
- **`politopus/`** — Motor matemático puro (`NumPy`/`SciPy`, aislamiento AST sin `pandas`/`pyarrow`/`etl` fuera de los cargadores de bóveda):
  - **16 módulos congelados `v1.2`** (inmutables desde `Stage 1`) + **`politopus/gate3/`** (inmutable, `Stage 1 USA`).
  - **4 módulos aditivos `v2.0`**: `planes_v2.py`, `seismograph_v2.py`, `sync_v2.py`, `panel_fe_v2.py`.
  - **`politopus/gate3_v2/`**: tribunal confirmatorio ciego `Stage 2` (`chamber_3a_v2.py`, `chamber_3b_v2.py`, `fdr_v2.py`, `manifesto_q1_v2..q6_v2.py`, `seal_prereg_v2.py`, `vault_loader_v2.py`, `redteam_v2.py`).
- **`data/`** — Datos crudos (`data/raw/`, binarios/manuales en `.gitignore`), *staging* y bóveda canónica (`data/canonical/`: `375` `.npz` `v1.2b` + `210` `.npz` `v2.0` = `585` `.npz` en `wave = v2.0b_marpor`, paneles Parquet `v2.0` y espejos cuarentenados `panels/s1_dev/`).
- **`docs/`** y **`reports/`** — Especificaciones, catálogos, prerregistros sellados e informes auditables.
- **`scripts/`** — Herramientas operativas reproducibles (`verify_reproducibility.py`, `audit_level1_coverage_readiness.py` y generador de figuras sin dependencias `scripts/figures/`).
- **`tests/`** — Suites de regresión `v1.0–v1.2`, AST, `Gate 1 v2.0`, `Gate 2 v2.0` y `Gate 3 v2.0` (`RT1–RT18`).

---

## Mapa de Documentación (Vigente `v2.0.3` vs. Archivo Histórico `v1.0–v1.2`)

> **Regla de lectura rápida:** para cualquier trabajo actual hacia `Stage 2`, consulta exclusivamente los documentos marcados como **Vigente (`v2.0`)**. Los archivos `v1.0–v1.2` son inmutables y se preservan por trazabilidad científica y verificación SHA-256 de `Stage 1`.

### Documentos Vigentes (`v2.0.3`)
- **[`AGENTS.md`](AGENTS.md)** — Constitución operativa, líneas rojas de cuarentena y módulos congelados para agentes autónomos.
- **[`Manifiesto.md`](Manifiesto.md)** — Constitución científica `v2.0` (`Q1–Q6` y los 3 regímenes dinámicos).
- **[`docs/ROADMAP.md`](docs/ROADMAP.md)** — Plan maestro (Fases A–E), bloqueos externos y tareas paralelizablemente seguras.
- **[`docs/DATA_QUALITY_SPEC_v2.0.md`](docs/DATA_QUALITY_SPEC_v2.0.md)** (`sha256` en [`DATA_QUALITY_SPEC_v2.0.sha256`](docs/DATA_QUALITY_SPEC_v2.0.sha256)) — Norma técnica `Gate 1 / Gate 2 / Gate 3 v2.0`.
- **[`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md)** — Catálogo completo de fuentes, licencias, citas y paneles Parquet (`v1.2 + v2.0b_marpor`).
- **[`reports/data_steward/PLIEGO_GATE1_V2_0_GLOBAL.md`](reports/data_steward/PLIEGO_GATE1_V2_0_GLOBAL.md)** y [`gate1_v2_0_family_contracts_and_sources.json`](reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json) (`v2.0.3`) — Contrato de fuentes y familias `Gate 1 v2.0`.
- **[`reports/data_steward/AUDIT_GATE1_V2_0B_CERTIFICATION.md`](reports/data_steward/AUDIT_GATE1_V2_0B_CERTIFICATION.md)** (y histórico [`AUDIT_GATE1_V2_0A_CERTIFICATION.md`](reports/data_steward/AUDIT_GATE1_V2_0A_CERTIFICATION.md)) — Certificación independiente de `Gate 1 v2.0b_marpor` + `Gate 2 v2.0.4`.
- **[`reports/gate2_v2_0/GATE2_V2_0_CALIBRATION_REPORT.md`](reports/gate2_v2_0/GATE2_V2_0_CALIBRATION_REPORT.md)** y [`gate2_v2_0_calibrated_thresholds.json`](reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json) — Calibración de oráculos `Gate 2 v2.0` (`1,000` réplicas/celda).
- **[`reports/gate3_design/v2_0/PLIEGO_GATE3_V2_0_GLOBAL.md`](reports/gate3_design/v2_0/PLIEGO_GATE3_V2_0_GLOBAL.md)** y [`gate3_contracts_v2_0.json`](reports/gate3_design/v2_0/gate3_contracts_v2_0.json) (`v2.0.3`) — Diseño confirmatorio `Stage 2`.
- **[`docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`](docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md)** y [`APPENDIX_ORACLES_AND_REPLICATION.md`](docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md) — Borrador académico pre-Stage 2 (`6/6` marcadores `{{STAGE2::Q*_VERDICT}}`) y apéndice cuantitativo/replicación.
- **[`reports/figures_v2_preview/index.html`](reports/figures_v2_preview/index.html)** (`scripts/figures/`) — Visor offline con `6` figuras vectoriales `.svg` (`Stage 1 USA`, `Gate 2 v2.0` y radiografía `47p`).

### Archivos Sellados e Históricos (`Stage 1 USA` / `v1.0–v1.2` — NO EDITAR)
- **[`docs/MANIFIESTO_v1.0_ARCHIVO.md`](docs/MANIFIESTO_v1.0_ARCHIVO.md)** — Manifiesto fundacional `v1.0` bit a bit.
- **[`docs/DATA_QUALITY_SPEC.md`](docs/DATA_QUALITY_SPEC.md)** + [`DATA_QUALITY_SPEC_v1.2.sha256`](docs/DATA_QUALITY_SPEC_v1.2.sha256) (archivado también en `docs/spec_history/`) — Especificación congelada anclada en `PREREGISTRO_v1.2_USA.json`.
- **[`docs/PREREGISTRO_v1.2_USA.json`](docs/PREREGISTRO_v1.2_USA.json)** + `.sha256` — Prerregistro sellado de `Stage 1 USA`.
- **[`reports/gate3_stage1_usa/INFORME_STAGE1_USA.md`](reports/gate3_stage1_usa/INFORME_STAGE1_USA.md)** + `.sha256` — Informe confirmatorio final de `Stage 1 USA`.
- **[`reports/data_steward/AUDIT_ECOSYSTEM_FOR_V2_0.md`](reports/data_steward/AUDIT_ECOSYSTEM_FOR_V2_0.md)** — Auditoría puente entre `Stage 1` y `v2.0`.
- `reports/gate1_audit/v1_*`, `reports/gate2/` (`v1.0/v1.2`), `reports/gate3_design/` raíz (`v1.2`) y `reports/data_steward/*V1_2*` — Histórico auditable de `Stage 1`.

---

## Instalación, CLI y Verificación

Entorno gestionado con `uv` (`Python >= 3.11, < 3.14`, entorno local `.venv`):

```powershell
# 1. Instalar / sincronizar entorno
uv sync

# 2. Verificación rápida de toda la pila v2.0 + AST + Red Team RT1–RT18 (~22 s)
.venv\Scripts\pytest.exe tests/test_gate1_v20_global.py tests/test_gate2_v20_oracles_and_calibration.py tests/test_gate2_ast_quarantine.py tests/test_gate3_v20_redteam.py -v

# 3. Suite completa de regresión (Stage 1 + v2.0)
.venv\Scripts\pytest.exe -q

# 4. Verificación en seco de Gate 3 v2.0 (0 accesos a S2_OOS)
.venv\Scripts\python.exe -m politopus.runners.run_gate3_v2 --dry-run

# 5. Verificador 1-clic de sellos SHA-256, convergencia 4-way y determinismo
.venv\Scripts\python.exe scripts/verify_reproducibility.py

# 6. Calibración Gate 2 v2.0 (rápida o completa a 1,000 réplicas)
.venv\Scripts\python.exe -m politopus.runners.run_gate2_v20 --quick
.venv\Scripts\python.exe -m politopus.runners.run_gate2_v20 --full --workers 4
```

### Acto Humano Único de Apertura (`Fase C`: Sello y Disparo de `Stage 2 Global`)

Con `wave = "v2.0b_marpor"` ya ingerida y certificada (`splits_manifest_v2_0.json = 666e4b1c…`) y `Gate 2 v2.0.4` + `Gate 3 v2.0` sincronizados, los dos comandos siguientes están **estrictamente reservados para ejecución con autorización humana explícita** (`AGENTS.md` §1.3):

```powershell
# 1. Sello criptográfico inmutable de PREREGISTRO_v2.0_GLOBAL.json (+ .sha256)
.venv\Scripts\python.exe -m politopus.runners.run_gate3_v2 --seal-prereg-v2

# 2. Disparo único confirmatorio sobre los 47 países vírgenes (~34–55 min, ~0.617 GB RAM pico)
.venv\Scripts\python.exe -m politopus.runners.run_gate3_v2 --execute-stage2-global --workers 4
```

---

## Licencias y Atribución

Los datos crudos manuales y con términos de uso restringidos (`ANES`, `CIS España`, `MARPOR/MPDS`, `EAD 3.0`, `DPI2023`, `Stimson Mood`) se mantienen fuera del control de versiones mediante `.gitignore`. Cualquier producto derivado público que integre series de **V-Dem / V-Party** o **ParlGov** hereda la cláusula **CC BY-SA 4.0** con atribución completa según [`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md).
