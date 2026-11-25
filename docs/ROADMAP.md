# PoliTopus — Hoja de Ruta Maestra (`ROADMAP`, Fases A → E)

> **Última actualización:** `2026-11-25` · **Baseline técnico:** `v2.0.4` sobre contratos `v2.0.3` (`4-way` convergido al `100 %`, `0` discrepancias; `wave = "v2.0b_marpor"` certificada en `splits_manifest_v2_0.json` `sha256: 666e4b1c…`). **`Stage 2 Global` (`47` países vírgenes, `0` `USA` en `BH-FDR`) ha sido EJECUTADO Y COMPILADO** (`PREREGISTRO_v2.0_GLOBAL.json` `6a2ed2fc…`, `3A` `b385f5da…`, `3B` `a1c52c8a…`, `3C` `19` entradas `G3-V2-RT13`, `INFORME_STAGE2_GLOBAL.md` `a807bf61…`, `3B+` `3b_deep_dive_post_seal.{json,md}`, manuscrito/apéndice completos y `fig01`–`fig10` + `index.html`). Siguiente acto (exclusivamente humano): **revisión y firma final para emitir `tag: stage2-global-v2.0-complete`**.  
> **Principio de gobernanza (Decisiones D1–D5):** **100 % foco científico hasta firmar el cierre de `Stage 2 Global` (`tag: stage2-global-v2.0-complete`)**. Ningún trabajo de producto/frontend (Fase E) comienza antes de esa firma humana.

---

## 1. Mapa de Fases y Estado Real Verificado

| Fase | Nombre | Estado | Hito de Cierre / Criterio de Salida |
| :---: | :--- | :---: | :--- |
| **A** | **`Stage 1: USA Pilot` (`v1.2`)** | **COMPLETADA Y SELLADA** | `tag: stage1-usa-v1.2-complete` (`adbf587`): `PREREGISTRO_v1.2_USA.json`, Cámaras `3A/3B/3C`, `INFORME_STAGE1_USA.md`, `AUDIT_ECOSYSTEM_FOR_V2_0.md` (`0` archivos no-USA abiertos). |
| **B1** | **Recalibración Constitucional `v2.0` + Infraestructura Abierta (`v2.0a_open`)** | **COMPLETADA (`v2.0.3`)** | `Manifiesto.md` `v2.0` (`Q1–Q6`), `Gate 1 v2.0a` (`20/20` Red Team `V1–V20`, `EAD 3.0` limpio `5` canales `Tipo B`, paneles `WDI` y `cabinet_episodes`), `Gate 2 v2.0` (`1,000` réplicas/celda), `politopus/gate3_v2/` (`18/18` Red Team `RT1–RT18` en seco). |
| **B2** | **Blindaje de Potencia Positiva & Ensayo `v2.0` Pre-MARPOR** | **COMPLETADA** | `oracles/positives_v2.py` (`P5..P8` + *baselines* `Q2/Q4/Q5`), sensibilidad `MEAN_SE2`/`tau_1/2`/`N10_v2`, radiografía Nivel 1 `47p`, ensayo E2E `v2.0b`, benchmark `47p` (`34–55 min` / `0.617 GB` RAM), `verify_reproducibility.py`, `docs/paper/` y `scripts/figures/`. |
| **B2.5** | **Hotfix Pre-Sello `v2.0.4` (`Q6 seismograph_v2.py`)** | **COMPLETADA (`03895f3`)** | Regresión causal rezagada (`V_m` sobre `X_{m-1}`) + ventana trimestral `min(48, 0.30*n)` en `politopus/seismograph_v2.py` (`a6186876…`, `seismograph.py` `v1.2` intacto); `N11 <= 0.046`, `0/9` falsas alertas canónicas en `S1_DEV <= 1995`, `10/10` $\bar{\tau}_{2D} > 0$ en `P5` y `P5b_Hopf` (`0.247` en `G13`). |
| **B3** | **Ingesta `Ola v2.0b_marpor` (+ `CIS España`) y Empalme Editorial/Visual Pre-Sello** | **COMPLETADA** | `Gate 1 v2.0b_marpor` (`82c2860`: `585` `.npz` = `375` `v1.2b` + `210` `v2.0`, `MARPOR_CABINET_SUPPLY` `26 RC`, `PARTY_POLES_MARPOR` `24 RC`, `GARZIA` `7 RC`, `ESP_CIS_SYMPATHY_QUARTERLY` `131` trim. `Tipo A`), anclas `Gate 3` (`843c902`), certificación `Auditor` (`bf68bbf`) y empalme pre-sello completo. |
| **C** | **`Stage 2: Sello Humano y Contraste Confirmatorio Ciego Global` (`47` Países Vírgenes)** | **EJECUTADA Y COMPILADA (esperando firma humana para `tag`)** | `PREREGISTRO_v2.0_GLOBAL.json` sellado (`6a2ed2fc…`); Cámaras `3A` (`b385f5da…`), `3B` (`a1c52c8a…`), `3B+` (`3b_deep_dive_post_seal.{json,md}`), `3C` (`19` entradas `G3-V2-RT13`) e `INFORME_STAGE2_GLOBAL.md` (`a807bf61…`, `validated_3c = True`) compilados (`Q1=MATIZADA`, `Q2=REFUTADA`, `Q3=MATIZADA`, `Q4=REFUTADA`, `Q5=REFUTADA`, `Q6=REFUTADA`, `0` `USA` en `BH-FDR`). Pendiente exclusivamente firma humana para `tag: stage2-global-v2.0-complete`. |
| **D** | **Publicación Científica y Atlas Reproducible** | **COMPLETADA EN BORRADOR FINAL (esperando firma humana)** | Los `6/6` marcadores `{{STAGE2::Q*_VERDICT}}` volcados y verificados en `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`, apéndice `APPENDIX_ORACLES_AND_REPLICATION.md` sincronizado con recibos `SHA-256` y `3B+`, figuras vectoriales `fig07`–`fig10` + `index.html` (`fig01`–`fig10`) generadas con `scripts/figures/build_stage2_figures.py` (`7/7` tests verdes, `fig01`–`fig06` intactas). |
| **E** | **Transferencia de Valor y Productos** *(estrictamente post-firma Fase C/D)* | **APARCADA (Decisión D5)** | (1) **Observatorio Interactivo de Dinámica Democrática**; (2) **Monitor de Riesgo Político Causal `Tipo A`**. |

---

## 2. Estado Verificado de `Stage 2 Global` y Matriz de Empalme (`v2.0.4 / v2.0b_marpor`)

### Checklist Post-Ejecución `Stage 2 Global` (`0` `USA` en `BH-FDR`)
- **Prerregistro y Cámaras `3A/3B/3C` sellados:** `docs/PREREGISTRO_v2.0_GLOBAL.json` (`6a2ed2fc…`), `3a_execution_receipt.json` (`b385f5da…`), `3b_emergence_scan.json` (`a1c52c8a…`), `3c_context_triangulation.json` (`2f1e6e0d…`, `19` entradas validadas `G3-V2-RT13`) e `INFORME_STAGE2_GLOBAL.md` (`a807bf61…`, `validated_3c = True`).
- **Veredictos Confirmatorios Simétricos (`47` países vírgenes, `33` relojes `F1`, `0/137` entradas `USA` en `3a_fdr_ledger.json`):** `Q1_GLOBAL = MATIZADA` (`NOR` único ciclo dual confirmado, `p = 0.003, q = 0.027`), `Q2_GLOBAL = REFUTADA` (`0/3` cestas; colapso `CEE_8` `0.6779 → 0.3701`, `LATAM_18` `q = 0.0642`), `Q3_GLOBAL = MATIZADA` (`Q3A ESP–COL` nulo `p = 0.722`; `Q3B` invarianza constitucional no rechazada `H = 2.5588, p = 0.276`), `Q4_GLOBAL = REFUTADA` (`0/4` brazos, `1,446` episodios, `β_era_net = -3.2249`), `Q5_GLOBAL = REFUTADA` (`0/85` países, `0/2` paneles Driscoll-Kraay), `Q6_GLOBAL = REFUTADA` (`0/9` sensores `Tipo A` evaluados tras bloquear `285` `Tipo B`).
- **Inmutabilidad preservada:** `0` bytes de diferencia en `Stage 1 USA`, los `20` módulos congelados (`16 v1.2 + 4 v2.0`), los `375` tensores `v1.2b` y las figuras `fig01`–`fig06`.
- **Puerta humana para etiqueta final:** No se ha creado `tag: stage2-global-v2.0-complete`; queda reservada exclusivamente para la aprobación humana final.

### Matriz de Activos Operativos y Editoriales (`100 %` Sincronizada con `Stage 2 Global`)

| Activo | Rol Permanente en PoliTopus | Estado Actual Verificado |
| :--- | :--- | :--- |
| `reports/gate3_stage2_global/INFORME_STAGE2_GLOBAL.md` (+ `.sha256`) | Informe tripartito confirmatorio `3A` + `3B` + `3C` (`19` entradas `G3-V2-RT13`). | **COMPILADO Y SELLADO (`validated_3c = True`)** (`a807bf61…`). |
| `scripts/analyze_stage2_3b_plus.py` + `chamber_3b/3b_deep_dive_post_seal.{json,md}` | Síntesis determinista `3B+` (`WSINDy`/Hooke, asimetría `Tipo A` vs `B`, `galtan`). | **EMITIDO Y VERIFICADO** (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`). |
| `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md` y `APPENDIX_ORACLES_AND_REPLICATION.md` | Manuscrito académico completo y apéndice de replicación (`0` marcadores `{{STAGE2::`). | **ACTUALIZADOS CON RESULTADOS SELLADOS `Stage 2`** (listos para firma humana). |
| `scripts/figures/` (`build_all_figures.py` + `build_stage2_figures.py`) + `index.html` | Motor vectorial `stdlib` sin dependencias + `10` `.svg` Okabe-Ito offline (`fig01`–`fig10`). | **SINCRONIZADO (`7/7` tests verdes)** (`fig01`–`fig06` intactas + `fig07`–`fig10` nuevas). |
| `scripts/verify_reproducibility.py` y baterías `Gate 1/2/3 v2.0` | Verificación de `20` módulos congelados, sellos `SHA-256`, `4-way`, `PYTHONHASHSEED`, `RT1–RT18`. | **EN VERDE (Post-C1)** (excluyendo únicamente las `7` guardas pre-sello `PREREGISTRO_v2.0_GLOBAL.json == False` detalladas en `APPENDIX` §A.5.2). |
| `oracles/positives_v2.py` + `run_gate2_power_v20.py` + `run_gate2_sensitivity_v20.py` | Fronteras de potencia (`P5`, `P5b_Hopf`, `P6..P8`) y sensibilidad `S1_DEV`/`N10_v2`. | **CONGELADOS (`v2.0.4`)** (`1,000` réplicas/celda). |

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
| `reports/gate3_stage2_global/` | **SELLADO (`Stage 2`)** | `INFORME_STAGE2_GLOBAL.md` + `.sha256` + `chamber_3a/` + `chamber_3b/` (`3B+`) + `chamber_3c/` (`19` entradas `3C`). **No mutar `3A`/`3B`.** |
| `reports/figures_v2_preview/` | **ACTIVO (`v2.0.4`)** | `10` figuras vectoriales `.svg` (`fig01`–`fig06` intactas + `fig07`–`fig10` `Stage 2`) + tablero offline `index.html`. |
| `reports/overnight/` | **ACTIVO (`v2.0b`)** | Artefactos permanentes pre-`Stage 2`: `level1_coverage_readiness.{json,md}` y `perf_benchmark_47p.json`. |
| `reports/data_steward/` (`*V2_0*` y `AUDIT_ECOSYSTEM_FOR_V2_0.md`) | **ACTIVO (`v2.0.3`)** | Pliego `Gate 1 v2.0`, contrato `v2.0.3` y certificaciones `Gate 1 v2.0a` / `v2.0b`. |
| `reports/gate3_stage1_usa/` | **SELLADO (`Stage 1`)** | Inmutable (`INFORME_STAGE1_USA.md` + `.sha256` + `3A/3B/3C`). **No editar.** |
| `reports/gate1_audit/v1_*`, `reports/gate2/` (`v1.0/v1.2`), `reports/gate3_design/` raíz, `reports/data_steward/*V1_2*`, `reports/etl_pilot_report.md`, `reports/gate1_data_audit.md` | **HISTÓRICO (`v0.1–v1.2`)** | Registro auditable de evolución previa a `v2.0`. **No usar como contrato vigente para `Stage 2`.** |
