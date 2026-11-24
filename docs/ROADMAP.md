# PoliTopus — Hoja de Ruta Maestra (`ROADMAP`, Fases A → E)

> **Última actualización:** `2026-11-24` · **Baseline técnico:** `v2.0.4` sobre contratos `v2.0.3` (`4-way` convergido al `100 %`, `0` discrepancias; `wave = "v2.0b_marpor"` ingerida y certificada en `splits_manifest_v2_0.json` `sha256: 666e4b1c…`; empalme completo de `Fase B2` + `B2.5` + `B3` cerrado en `master`). Siguiente hito (exclusivamente bajo autorización humana explícita): **Fase `C` (`--seal-prereg-v2` $\rightarrow$ `--execute-stage2-global --workers 4`)**.  
> **Principio de gobernanza (Decisiones D1–D5):** **100 % foco científico hasta sellar `Stage 2 Global` (`INFORME_STAGE2_GLOBAL.md` + manuscrito)**. Ningún trabajo de producto/frontend (Fase E) comienza antes del cierre sellado de Fase C.

---

## 1. Mapa de Fases y Estado Real Verificado

| Fase | Nombre | Estado | Hito de Cierre / Criterio de Salida |
| :---: | :--- | :---: | :--- |
| **A** | **`Stage 1: USA Pilot` (`v1.2`)** | **COMPLETADA Y SELLADA** | `tag: stage1-usa-v1.2-complete` (`adbf587`): `PREREGISTRO_v1.2_USA.json`, Cámaras `3A/3B/3C`, `INFORME_STAGE1_USA.md`, `AUDIT_ECOSYSTEM_FOR_V2_0.md` (`0` archivos no-USA abiertos). |
| **B1** | **Recalibración Constitucional `v2.0` + Infraestructura Abierta (`v2.0a_open`)** | **COMPLETADA (`v2.0.3`)** | `Manifiesto.md` `v2.0` (`Q1–Q6`), `Gate 1 v2.0a` (`20/20` Red Team `V1–V20`, `EAD 3.0` limpio `5` canales `Tipo B`, paneles `WDI` y `cabinet_episodes`), `Gate 2 v2.0` (`1,000` réplicas/celda), `politopus/gate3_v2/` (`18/18` Red Team `RT1–RT18` en seco). |
| **B2** | **Blindaje de Potencia Positiva & Ensayo `v2.0` Pre-MARPOR** | **COMPLETADA** | `oracles/positives_v2.py` (`P5..P8` + *baselines* `Q2/Q4/Q5`), sensibilidad `MEAN_SE2`/`tau_1/2`/`N10_v2`, radiografía Nivel 1 `47p`, ensayo E2E `v2.0b`, benchmark `47p` (`34–55 min` / `0.617 GB` RAM), `verify_reproducibility.py`, `docs/paper/` y `scripts/figures/`. |
| **B2.5** | **Hotfix Pre-Sello `v2.0.4` (`Q6 seismograph_v2.py`)** | **COMPLETADA (`03895f3`)** | Regresión causal rezagada (`V_m` sobre `X_{m-1}`) + ventana trimestral `min(48, 0.30*n)` en `politopus/seismograph_v2.py` (`a6186876…`, `seismograph.py` `v1.2` intacto); `N11 <= 0.046`, `0/9` falsas alertas canónicas en `S1_DEV <= 1995`, `10/10` $\bar{\tau}_{2D} > 0$ en `P5` y `P5b_Hopf` (`0.247` en `G13`). |
| **B3** | **Ingesta `Ola v2.0b_marpor` (+ `CIS España`) y Empalme Editorial/Visual Pre-Sello** | **COMPLETADA (pendiente solo sello humano)** | `Gate 1 v2.0b_marpor` (`82c2860`: `585` `.npz` = `375` `v1.2b` + `210` `v2.0`, `MARPOR_CABINET_SUPPLY` `26 RC`, `PARTY_POLES_MARPOR` `24 RC`, `GARZIA` `7 RC`, `ESP_CIS_SYMPATHY_QUARTERLY` `131` trim. `Tipo A`), anclas `Gate 3` (`843c902`), certificación `Auditor` (`bf68bbf`) y empalme único (`level1_coverage_readiness`, `fig01–fig06` + `index.html`, `MANUSCRIPT`, `APPENDIX`, `DATA_CATALOG`, `70/70` tests verdes). |
| **C** | **`Stage 2: Sello Humano y Contraste Confirmatorio Ciego Global` (`47` Países Vírgenes)** | **LISTA PARA AUTORIZACIÓN HUMANA (`47p` 100 % vírgenes)** | (1) Autorización humana explícita para `--seal-prereg-v2` (`docs/PREREGISTRO_v2.0_GLOBAL.json` + `.sha256`); (2) disparo único irreversible `python -m politopus.runners.run_gate3_v2 --execute-stage2-global --workers 4` $\to$ Cámaras `3A`, `3B`, `3C` $\to$ `reports/gate3_stage2_global/INFORME_STAGE2_GLOBAL.md` + `.sha256` + `tag: stage2-global-v2.0-complete`. |
| **D** | **Publicación Científica y Ensayo Reproducible** | **PLANIFICADA** | Volcado automático de los `6` marcadores `{{STAGE2::Q*_VERDICT}}` en `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`, figuras post-apertura `fig07..fig10` sobre `scripts/figures/svg_primitives.py`, paquete de replicación abierto (`CC BY-SA 4.0`). |
| **E** | **Transferencia de Valor y Productos** *(estrictamente post-Fase C)* | **APARCADA (Decisión D5)** | (1) **Observatorio Interactivo de Dinámica Democrática**; (2) **Monitor de Riesgo Político Causal `Tipo A`**. |

---

## 2. Estado Pre-Sello Verificado y Matriz de Empalme (`Fase B2` $\rightarrow$ `v2.0.4 / v2.0b_marpor`)

### Checklist Pre-Sello Completado (`s2_oos_files_opened_count == 0`)
- **`wave = "v2.0b_marpor"` activa y certificada:** `splits_manifest_v2_0.json` (`sha256: 666e4b1c…`), `AUDIT_GATE1_V2_0B_CERTIFICATION.md` (`CERTIFIED PASS — ZERO LEAKS`, `20/20` `V1–V20`, `375/375` `.npz` `v1.2b` intactos).
- **Motor y oráculos `v2.0.4` sincronizados:** `20/20` módulos verificados en `scripts/verify_reproducibility.py`, `18/18` vectores `G3-V2-RT1..RT18` en `run_gate3_v2 --dry-run` y `70/70` tests verdes en las `10` suites de `AGENTS.md` §4.
- **Resolución pre-comprometida sobre `Q3A ESP–COL`:** en `v2.0b_marpor` real, `ESP` emitió `MARPOR_CABINET_SUPPLY` (`n = 13`, `1977–2019`) y `COL` no generó tramo `MARPOR_CABINET_SUPPLY` (`None`), por lo que `Q3A` no inyecta test sub-potenciado en `F2 BH-FDR` (`0` dilución) y ejecuta limpiamente la comparación trimestral exacta sobre `EAD_DYAD_APPROVAL_QUARTERLY` (`1993–2021`, `ESP n = 142`, `COL n = 104`, `0` interpolación).
- **Candado humano activo (`AGENTS.md` §1.3):** `docs/PREREGISTRO_v2.0_GLOBAL.json == False` y `reports/gate3_stage2_global == False` hasta orden expresa del investigador principal.

### Matriz de Empalme Activo de la Fase `B2` (`100 %` Sincronizada con `v2.0.4` + `v2.0b_marpor`)

| Activo `Fase B2` | Rol Permanente en PoliTopus | Estado Actual en `master` |
| :--- | :--- | :--- |
| `scripts/verify_reproducibility.py` | Semáforo único pre-commit (`20` módulos, `6` sellos, `4-way`, `PYTHONHASHSEED`, `S2_OOS=0`). | **ACTIVO Y EN VERDE** (`AGENTS.md` §4). |
| `tests/test_v20b_marpor_e2e_rehearsal.py` y `tests/test_gate3_v20_edge_cases_and_perf.py` | Guardia permanente de regresión `Gate 3 v2.0` + anti-deriva Nivel 1 (`0` mocks, `0` `NaN`/`Inf`). | **ACTIVOS Y EN VERDE** (`8/8` + `1/1`). |
| `oracles/positives_v2.py` + `politopus/runners/run_gate2_power_v20.py` | Fronteras de potencia (`P5`, `P5b_Hopf`, `P6..P8`) y benchmark frente a *baselines* clásicos. | **SINCRONIZADOS (`v2.0.4`)** (`1,000` reps/celda, `P5b_Hopf = 0.247`). |
| `politopus/runners/run_gate2_sensitivity_v20.py` | Auditoría `MEAN_SE2`, `tau_1/2`, `Q6 W` en `S1_DEV <= 1995` y mapa `N10_v2`. | **SINCRONIZADO (`v2.0.4`)** (`0/9` alertas en `W=8` canónica). |
| `scripts/audit_level1_coverage_readiness.py` | Censo ciego Nivel 1 de elegibilidad real en `47` países vírgenes (`0` `.npz`/`.parquet` abiertos). | **SINCRONIZADO CON `v2.0b_marpor` REAL** (`666e4b1c…`). |
| `reports/overnight/perf_benchmark_47p.json` | Presupuesto verificado de tiempo y RAM (`34–55 min`, `0.617 GB` pico a `--workers 4`). | **LISTO PARA FASE `C`** (`--execute-stage2-global --workers 4`). |
| `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md` y `APPENDIX_ORACLES_AND_REPLICATION.md` | Manuscrito y apéndice vivos (`6/6` marcadores `{{STAGE2::Q*_VERDICT}}` intactos). | **SINCRONIZADOS PRE-STAGE 2** (`v2.0.4 + v2.0b_marpor`); volcado final en **Fase `D`**. |
| `scripts/figures/` (`svg_primitives.py`, `build_all_figures.py`) + `index.html` | Motor vectorial `stdlib` sin dependencias + `6` `.svg` Okabe-Ito offline (`5/5` tests). | **SINCRONIZADO PRE-STAGE 2** (`P5b_Hopf` + `47p` real); `fig07..fig10` en **Fase `D`**. |

### Diferido Explícitamente (Fuera de Alcance `v2.0`)
- **Bloque `P3` (`DEU`, `SWE`, `NLD` kits nacionales de encuestas):** diferido a `v2.1` (Decisión D4).
- **Descarga manual opcional `COL` CEDE Uniandes (`doi:10.71590/R2KLKI`):** diferida limpiamente por puerta anti-bot `/challenge` (`COL` cubierto por `EAD 3.0` + `vparty.RData` votos crudos `Tipo A` `n = 19` + `V-Party`).
- **Frontend / API / Observatorio comercial:** aparcado hasta cerrar Fase C (Decisión D5).

---

## 3. Índice de Higiene de `reports/` (Activos `v2.0` vs. Históricos `Stage 1`)

| Directorio / Patrón | Rol | Regla de Uso |
| :--- | :---: | :--- |
| `reports/gate1_audit/v2_0/` | **ACTIVO (`v2.0b`)** | Auditoría Nivel 1 automatizada de `Gate 1 v2.0b_marpor`. |
| `reports/gate2_v2_0/` | **ACTIVO (`v2.0.4`)** | Umbrales, potencia y sensibilidad de `Gate 2 v2.0.4` (`1,000` réplicas/celda). |
| `reports/gate3_design/v2_0/` | **ACTIVO (`v2.0.3`)** | Pliego, blueprint y contrato `gate3_contracts_v2_0.json` sincronizado pre-sello. |
| `reports/figures_v2_preview/` | **ACTIVO (`v2.0.4`)** | `6` figuras vectoriales `.svg` + tablero offline `index.html` generados por `scripts/figures/build_all_figures.py`. |
| `reports/overnight/` | **ACTIVO (`v2.0b`)** | Artefactos permanentes pre-`Stage 2`: `level1_coverage_readiness.{json,md}` y `perf_benchmark_47p.json`. |
| `reports/data_steward/` (`*V2_0*` y `AUDIT_ECOSYSTEM_FOR_V2_0.md`) | **ACTIVO (`v2.0.3`)** | Pliego `Gate 1 v2.0`, contrato `v2.0.3` y certificaciones `Gate 1 v2.0a` / `v2.0b`. |
| `reports/gate3_stage1_usa/` | **SELLADO (`Stage 1`)** | Inmutable (`INFORME_STAGE1_USA.md` + `.sha256` + `3A/3B/3C`). **No editar.** |
| `reports/gate1_audit/v1_*`, `reports/gate2/` (`v1.0/v1.2`), `reports/gate3_design/` raíz, `reports/data_steward/*V1_2*`, `reports/etl_pilot_report.md`, `reports/gate1_data_audit.md` | **HISTÓRICO (`v0.1–v1.2`)** | Registro auditable de evolución previa a `v2.0`. **No usar como contrato vigente para `Stage 2`.** |
