# PoliTopus — Hoja de Ruta Maestra (`ROADMAP`, Fases A → E)

> **Última actualización:** `2026-11-24` · **Baseline técnico:** `v2.0.3` (`4-way` convergido al `100%`, `0` diferencias entre `Auditor`, `Gate 3`, `planes_v2` y `registry_v2`). Fase `B2` integrada en `master` y datos crudos `MARPOR MPDS2025a` + `CIS España 1978–2026` ya descargados en `data/raw/manual/`; siguiente paso pre-sello: **Fase `B2.5 + B3`** (hotfix `v2.0.4` en `Q6` + `Gate 1 v2.0b` con `MARPOR` y `ESP_CIS_SYMPATHY_QUARTERLY` + empalme editorial único).  
> **Principio de gobernanza (Decisiones D1–D5):** **100 % foco científico hasta sellar `Stage 2 Global` (`INFORME_STAGE2_GLOBAL.md` + manuscrito)**. Ningún trabajo de producto/frontend (Fase E) comienza antes del cierre sellado de Fase C.

---

## 1. Mapa de Fases y Estado Real Verificado

| Fase | Nombre | Estado | Hito de Cierre / Criterio de Salida |
| :---: | :--- | :---: | :--- |
| **A** | **`Stage 1: USA Pilot` (`v1.2`)** | **COMPLETADA Y SELLADA** | `tag: stage1-usa-v1.2-complete` (`adbf587`): `PREREGISTRO_v1.2_USA.json`, Cámaras `3A/3B/3C`, `INFORME_STAGE1_USA.md`, `AUDIT_ECOSYSTEM_FOR_V2_0.md` (`0` archivos no-USA abiertos). |
| **B1** | **Recalibración Constitucional `v2.0` + Infraestructura Abierta (`v2.0a_open`)** | **COMPLETADA (`v2.0.3`)** | `Manifiesto.md` `v2.0` (`Q1–Q6`), `Gate 1 v2.0a` (`20/20` Red Team `V1–V20`, `EAD 3.0` limpio `5` canales `Tipo B`, paneles `WDI` y `cabinet_episodes`), `Gate 2 v2.0` (`1,000` réplicas/celda: `N11/N7/N12/N8/P2` `PASS`, `N10_v2 -> AutoDowngradeTo3B`), `politopus/gate3_v2/` (`18/18` Red Team `RT1–RT18` en seco + 5 fixes `v2.0.3`), documentación raíz (`README.md`, `AGENTS.md`, `DATA_QUALITY_SPEC_v2.0.md`, `DATA_CATALOG.md`). |
| **B2** | **Blindaje de Potencia Positiva & Ensayo `v2.0` Pre-MARPOR** *(100 % paralelizable sin `S2_OOS`)* | **COMPLETADA (integrada en `master`)** | `oracles/positives_v2.py` (`P5..P8` + *baselines* `Q2/Q4/Q5`), sensibilidad `MEAN_SE2`/`tau_1/2`/`N10_v2`, radiografía Nivel 1 `47p`, ensayo E2E `v2.0b`, benchmark `47p` (`34–55 min` / `0.617 GB` RAM), `verify_reproducibility.py`, `docs/paper/` y `scripts/figures/`. |
| **B2.5** | **Hotfix Pre-Sello `v2.0.4` (`Q6 seismograph_v2.py`)** | **SIGUIENTE PASO (`0` acceso `S2_OOS`)** | Corregir inversión de signo (`V_m` sobre `X_{m-1}`) + ajuste de ventana/*detrending* en `politopus/seismograph_v2.py` (preservando `seismograph.py` `v1.2` intacto), recalibrar `N11 <= 0.05` + potencia `P5`/`Hopf` (`run_gate2_power_v20.py`) y re-validar `S1_DEV <= 1995` (`run_gate2_sensitivity_v20.py`). |
| **B3** | **Ingesta `Ola v2.0b_marpor` (+ `CIS España`), Empalme Editorial y Sello `PREREGISTRO_v2.0`** | **DESBLOQUEADA EN DISCO (`MARPOR` + `CIS` descargados)** | Implementar parser trimestral `ESP_CIS_SYMPATHY_QUARTERLY` (`3` canales ya contratados en `v2.0.3`), correr `python -m etl.run_gate1 --v2` (`MPDataset_MPDS2025a_stata14.dta` + `esp_cis_official_series_1978_2026.csv`), auditar con `Auditor` (`0` filas `parlgov_family_pre1975_offline_fallback`, `GARZIA` 3ch, `V16–V20`), sincronizar hashes en `Gate 3`, ejecutar el empalme editorial/figuras único (`MANUSCRIPT`, `APPENDIX`, `level1_coverage_readiness`, `fig04`/`fig06`) y solicitar autorización humana explícita para `--seal-prereg-v2`. |
| **C** | **`Stage 2: Contraste Confirmatorio Ciego Global` (`47` Países Vírgenes)** | **NO INICIADA (`47` países 100 % vírgenes)** | Disparo único irreversible `python -m politopus.runners.run_gate3_v2 --execute-stage2-global --workers 4` $\to$ Cámaras `3A`, `3B`, `3C` $\to$ `reports/gate3_stage2_global/INFORME_STAGE2_GLOBAL.md` + `.sha256` + `tag: stage2-global-v2.0-complete`. |
| **D** | **Publicación Científica y Ensayo Reproducible** | **PLANIFICADA** | Artículo metodológico/empírico (`Stage 1 USA + Stage 2 47 países`), figuras de publicación generadas 100 % desde JSONs sellados, paquete de replicación abierto (`CC BY-SA 4.0` en derivados V-Dem/ParlGov). |
| **E** | **Transferencia de Valor y Productos** *(estrictamente post-Fase C)* | **APARCADA (Decisión D5)** | (1) **Observatorio Interactivo de Dinámica Democrática** (medios / *think tanks*: retratos de fase, régimen I/II/III, paradoja calcificación–rotación); (2) **Monitor de Riesgo Político Causal `Tipo A`** (analistas de riesgo: sismógrafo `Q6` *walk-forward* + alertas `F7`). |

---

## 2. Desbloqueo de Datos, Secuencia Pre-Sello y Matriz de Empalme (`Fase B2`)

### Estado de Desbloqueo Externo (`2026-11-24`)
- **`MARPOR MPDS2025a` (`MPDataset_MPDS2025a_stata14.dta`, `8.89 MB`) — DESBLOQUEADO EN DISCO:** depositado en `data/raw/manual/` y soportado nativamente por `etl/connectors/marpor.py` (`.csv/.xlsx/.dta`). Listo para activar `wave = "v2.0b_marpor"` (`MARPOR_CABINET_SUPPLY`, `PARTY_POLES_MARPOR`, `GARZIA` 3ch y signo `Tipo A`).
- **`CIS España 1978–2026` (`esp_cis_official_series_1978_2026.csv`, `32/32` series) — DESBLOQUEADO EN DISCO:** confirmado para incluirse en `v2.0b` implementando el parser trimestral de `ESP_CIS_SYMPATHY_QUARTERLY` (`3` canales `Tipo A` ya cableados en `v2.0.3`, cero cambios en contratos ni `plane_registry_v20_sha256`).
- **Política de Sello:** `splits_manifest_v2_0.json` sigue en `wave = "v2.0a_open"` y los `47` países no-USA permanecen `100 %` vírgenes; `--seal-prereg-v2` solo se autorizará tras cerrar `B2.5` (`Q6 v2.0.4`), `B3` (`Gate 1 v2.0b` + `Auditor` + `Gate 3`) y el empalme editorial/figuras.

### Secuencia Inmediata Pre-Sello (`B2.5 + B3`, `0` Acceso a `S2_OOS`)

1. **Hotfix matemático `v2.0.4` de `Q6` (`politopus/seismograph_v2.py`) + recalibración `N11`/`P5`/`Hopf`:**
   - Corregir la regresión de velocidad hacia atrás ($V_m$ sobre $X_{m-1}$ en lugar de $X_m$, eliminando la inversión de signo $-A$) y ajustar la ventana/*detrending* intra-ventana en `politopus/seismograph_v2.py` (preservando intacto bit a bit `politopus/seismograph.py` de `v1.2`), recalibrar `N11 <= 0.05` junto con la potencia positiva en `P5` y `Hopf` en `Gate 2 v2.0`, y re-validar `S1_DEV <= 1995`.
2. **Ingesta real `Gate 1 v2.0b_marpor` (+ `ESP_CIS_SYMPATHY_QUARTERLY`) + certificación `Auditor` + resincronización única `Gate 3`:**
   - Implementar el parser trimestral de `ESP_CIS_SYMPATHY_QUARTERLY` en `etl/connectors/esp_cis.py` (strictly schema-driven, `0` lectura de valores `ESP`), correr `python -m etl.run_gate1 --v2`, certificar `v2.0b` con `Auditor` (`0` filas `parlgov_family_pre1975_offline_fallback`, `V16–V20`), y hacer una única resincronización de hashes (`seismograph_v2.py` + `gate2_v2_0_calibrated_thresholds.json` + `wave = v2.0b_marpor`) en `Gate 3`.
3. **Empalme editorial y visual único pre-`Stage 2`:**
   - Re-correr `scripts/audit_level1_coverage_readiness.py` sobre el `splits_manifest_v2_0.json` real de `v2.0b`, actualizar `MANUSCRIPT_DRAFT_PRE_STAGE2.md` (benchmark `W1-A`/`W2-A` + `Q6 v2.0.4`), corregir `APPENDIX_ORACLES_AND_REPLICATION.md` (línea 92 sobre Hopf, Tabla `A.2.3` y Tabla `A.3`), y regenerar `fig04`/`fig05`/`fig06` + `reports/figures_v2_preview/index.html` ejecutando `scripts/figures/build_all_figures.py`.
4. **Decisión consciente sobre `Q3A ESP–COL`:**
   - Interiorizar el hallazgo de `reports/overnight/level1_coverage_readiness.md`: `MARPOR_CABINET_SUPPLY` suma solo `~2–5 < 10` años electorales idénticos sin interpolación, por lo que `F2` devolverá limpiamente `matched = None` sin relajar la prohibición de interpolar, mientras `EAD_DYAD` (`1993–2021`, `ESP n=142`, `COL n=104`) cubre la comparación díada en corroboración no-FDR.

### Matriz de Empalme Activo de la Fase `B2` (Trazabilidad Viva — Cero Activos Olvidados)

| Activo `Fase B2` | Rol Permanente en PoliTopus | Punto Exacto de Activación / Actualización |
| :--- | :--- | :--- |
| `scripts/verify_reproducibility.py` | Semáforo único pre-commit (`20` módulos, `6` sellos, `4-way`, `PYTHONHASHSEED`, `S2_OOS=0`). | **Obligatorio desde hoy** en `AGENTS.md` §4 en todos los turnos. |
| `tests/test_v20b_marpor_e2e_rehearsal.py` y `tests/test_gate3_v20_edge_cases_and_perf.py` | Guardia permanente de regresión `Gate 3 v2.0` (`0` mocks, `0` `NaN`/`Inf`). | **Obligatorios desde hoy** en `AGENTS.md` §4 y tras `B2.5/B3`. |
| `oracles/positives_v2.py` + `politopus/runners/run_gate2_power_v20.py` | Criterio de aceptación de potencia y benchmark frente a *baselines* clásicos (`Q2/Q4/Q5/Q6`). | **Fase `B2.5`:** añadir caso `Hopf` y re-correr bloque `Q6` tras corregir `seismograph_v2.py`. |
| `politopus/runners/run_gate2_sensitivity_v20.py` | Auditoría `MEAN_SE2`, `tau_1/2`, `Q6 W` en `S1_DEV <= 1995` y mapa `N10_v2`. | **Fase `B2.5`:** re-correr Bloques 1 y 3 confirmando `0` falsas alertas `S1_DEV` en `Q6 v2.0.4`. |
| `scripts/audit_level1_coverage_readiness.py` | Censo ciego Nivel 1 de elegibilidad en `47` países vírgenes (`0` `.npz`/`.parquet` abiertos). | **Fase `B3`:** re-correr tras `Gate 1 v2.0b` (`MARPOR + CIS`) para censo definitivo pre-sello. |
| `reports/overnight/perf_benchmark_47p.json` | Presupuesto verificado de tiempo y RAM (`34–55 min`, `0.617 GB` pico a `--workers 4`). | **Fase `C`:** guía operativa del disparo único `--execute-stage2-global --workers 4`. |
| `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md` y `APPENDIX_ORACLES_AND_REPLICATION.md` | Manuscrito y apéndice vivos (`6/6` marcadores `{{STAGE2::Q*_VERDICT}}`). | **Cierre `B3`:** empalme editorial único (`W1-A`, `Q6 v2.0.4`, censo `v2.0b`); **Fase `D`:** volcado de veredictos `Stage 2`. |
| `scripts/figures/` (`svg_primitives.py`, `build_all_figures.py`) + `index.html` | Motor vectorial `stdlib` sin dependencias + `6` `.svg` Okabe-Ito offline. | **Cierre `B3`:** regenerar `fig04`/`fig05`/`fig06` (+ inspección visual); **Fase `D`:** añadir `fig07..fig10` sobre `svg_primitives.py`. |

### Diferido Explícitamente (Fuera de Alcance `v2.0`)
- **Bloque `P3` (`DEU`, `SWE`, `NLD` kits nacionales de encuestas):** diferido a `v2.1` (Decisión D4).
- **Descarga manual opcional `COL` CEDE Uniandes (`doi:10.71590/R2KLKI`):** diferida limpiamente por puerta anti-bot `/challenge` (`COL` cubierto por `EAD 3.0` + `vparty.RData` votos crudos `Tipo A` + `MARPOR`).
- **Frontend / API / Observatorio comercial:** aparcado hasta cerrar Fase C (Decisión D5).

---

## 3. Índice de Higiene de `reports/` (Activos `v2.0` vs. Históricos `Stage 1`)

| Directorio / Patrón | Rol | Regla de Uso |
| :--- | :---: | :--- |
| `reports/gate1_audit/v2_0/` | **ACTIVO (`v2.0`)** | Auditoría Nivel 1 automatizada de `Gate 1 v2.0a` (y futura `v2.0b`). |
| `reports/gate2_v2_0/` | **ACTIVO (`v2.0`)** | Umbrales y certificación de oráculos `Gate 2 v2.0` (`1,000` réplicas/celda). |
| `reports/gate3_design/v2_0/` | **ACTIVO (`v2.0.3`)** | Pliego, blueprint y contrato `gate3_contracts_v2_0.json` de `Stage 2`. |
| `reports/figures_v2_preview/` | **ACTIVO (`v2.0`)** | `6` figuras vectoriales `.svg` + tablero offline `index.html` generados por `scripts/figures/build_all_figures.py`. |
| `reports/overnight/` | **ACTIVO (`v2.0`)** | Artefactos permanentes pre-`Stage 2`: `level1_coverage_readiness.{json,md}` y `perf_benchmark_47p.json`. |
| `reports/data_steward/` (`*V2_0*` y `AUDIT_ECOSYSTEM_FOR_V2_0.md`) | **ACTIVO (`v2.0.3`)** | Pliego `Gate 1 v2.0`, contrato `v2.0.3` y certificación `Gate 1 v2.0a`. |
| `reports/gate3_stage1_usa/` | **SELLADO (`Stage 1`)** | Inmutable (`INFORME_STAGE1_USA.md` + `.sha256` + `3A/3B/3C`). **No editar.** |
| `reports/gate1_audit/v1_*`, `reports/gate2/` (`v1.0/v1.2`), `reports/gate3_design/` raíz, `reports/data_steward/*V1_2*`, `reports/etl_pilot_report.md`, `reports/gate1_data_audit.md` | **HISTÓRICO (`v0.1–v1.2`)** | Registro auditable de evolución previa a `v2.0`. **No usar como contrato vigente para `Stage 2`.** |
