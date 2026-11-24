# PoliTopus — Hoja de Ruta Maestra (`ROADMAP`, Fases A → E)

> **Última actualización:** `2026-11-24` · **Baseline técnico:** `v2.0.3` (`4-way` convergido al `100%`, `0` diferencias entre `Auditor`, `Gate 3`, `planes_v2` y `registry_v2`). Fase `B2` integrada en `master`; siguiente paso pre-sello: **Fase `B2.5`** (hotfix `v2.0.4` en `Q6`).  
> **Principio de gobernanza (Decisiones D1–D5):** **100 % foco científico hasta sellar `Stage 2 Global` (`INFORME_STAGE2_GLOBAL.md` + manuscrito)**. Ningún trabajo de producto/frontend (Fase E) comienza antes del cierre sellado de Fase C.

---

## 1. Mapa de Fases y Estado Real Verificado

| Fase | Nombre | Estado | Hito de Cierre / Criterio de Salida |
| :---: | :--- | :---: | :--- |
| **A** | **`Stage 1: USA Pilot` (`v1.2`)** | **COMPLETADA Y SELLADA** | `tag: stage1-usa-v1.2-complete` (`adbf587`): `PREREGISTRO_v1.2_USA.json`, Cámaras `3A/3B/3C`, `INFORME_STAGE1_USA.md`, `AUDIT_ECOSYSTEM_FOR_V2_0.md` (`0` archivos no-USA abiertos). |
| **B1** | **Recalibración Constitucional `v2.0` + Infraestructura Abierta (`v2.0a_open`)** | **COMPLETADA (`v2.0.3`)** | `Manifiesto.md` `v2.0` (`Q1–Q6`), `Gate 1 v2.0a` (`20/20` Red Team `V1–V20`, `EAD 3.0` limpio `5` canales `Tipo B`, paneles `WDI` y `cabinet_episodes`), `Gate 2 v2.0` (`1,000` réplicas/celda: `N11/N7/N12/N8/P2` `PASS`, `N10_v2 -> AutoDowngradeTo3B`), `politopus/gate3_v2/` (`18/18` Red Team `RT1–RT18` en seco + 5 fixes `v2.0.3`), documentación raíz (`README.md`, `AGENTS.md`, `DATA_QUALITY_SPEC_v2.0.md`, `DATA_CATALOG.md`). |
| **B2** | **Blindaje de Potencia Positiva & Ensayo `v2.0` Pre-MARPOR** *(100 % paralelizable sin `S2_OOS`)* | **COMPLETADA (integrada en `master`)** | `oracles/positives_v2.py` (`P5..P8` + *baselines* `Q2/Q4/Q5`), sensibilidad `MEAN_SE2`/`tau_1/2`/`N10_v2`, radiografía Nivel 1 `47p`, ensayo E2E `v2.0b`, benchmark `47p` (`34–55 min` / `0.617 GB` RAM), `verify_reproducibility.py`, `docs/paper/` y `scripts/figures/`. |
| **B2.5** | **Hotfix Pre-Sello `v2.0.4` (`Q6 seismograph_v2.py`) y Empalme Editorial** | **SIGUIENTE PASO (Pre-MARPOR, `0` acceso `S2_OOS`)** | Corregir inversión de signo (`V_m` sobre `X_{m-1}`) + ajuste de ventana/*detrending* en `politopus/seismograph_v2.py` (preservando `seismograph.py` `v1.2` intacto), recalibrar `N11`/`P5`/`Hopf` en `Gate 2 v2.0`, resincronizar hashes en contratos, y actualizar `MANUSCRIPT`, `APPENDIX` (línea 92) y `fig04`. |
| **B3** | **Desbloqueo Externo `MARPOR` (`Ola v2.0b_marpor`) y Sello `PREREGISTRO_v2.0`** | **BLOQUEADA EXTERNAMENTE (`WZB` timeout)** | Depositar `MPDataset_MPDS*.csv` en `data/raw/manual/` $\to$ `python -m etl.run_gate1 --v2` $\to$ auditoría exprés de `Auditor` (`v2.0b`, verifica `0` filas `parlgov_family_pre1975_offline_fallback` restantes, `GARZIA` 3ch `Tipo A`, `V16–V20`) $\to$ autorización humana explícita para `--seal-prereg-v2`. |
| **C** | **`Stage 2: Contraste Confirmatorio Ciego Global` (`47` Países Vírgenes)** | **NO INICIADA (`47` países 100 % vírgenes)** | Disparo único irreversible `python -m politopus.runners.run_gate3_v2 --execute-stage2-global --workers 4` $\to$ Cámaras `3A`, `3B`, `3C` $\to$ `reports/gate3_stage2_global/INFORME_STAGE2_GLOBAL.md` + `.sha256` + `tag: stage2-global-v2.0-complete`. |
| **D** | **Publicación Científica y Ensayo Reproducible** | **PLANIFICADA** | Artículo metodológico/empírico (`Stage 1 USA + Stage 2 47 países`), figuras de publicación generadas 100 % desde JSONs sellados, paquete de replicación abierto (`CC BY-SA 4.0` en derivados V-Dem/ParlGov). |
| **E** | **Transferencia de Valor y Productos** *(estrictamente post-Fase C)* | **APARCADA (Decisión D5)** | (1) **Observatorio Interactivo de Dinámica Democrática** (medios / *think tanks*: retratos de fase, régimen I/II/III, paradoja calcificación–rotación); (2) **Monitor de Riesgo Político Causal `Tipo A`** (analistas de riesgo: sismógrafo `Q6` *walk-forward* + alertas `F7`). |

---

## 2. Qué Está Bloqueado vs. Qué Se Puede Avanzar Hoy con `0` Riesgo

### Único Bloqueo Externo Real
- **`manifesto-project.wzb.eu` (timeout temporal):** bloquea **únicamente** la generación real de `MARPOR_CABINET_SUPPLY`, `PARTY_POLES_MARPOR`, el canal 0 de `GARZIA_AFFECT_ELECTION` (`Tipo A`) y el reemplazo definitivo del signo pre-1975 para pasar de `wave = "v2.0a_open"` a `wave = "v2.0b_marpor"`.
- **Política de Contingencia:** no se ejecutará `--seal-prereg-v2` ni se abrirán los `47` países sin `MARPOR` salvo decisión humana explícita posterior (`--allow-wave-override`) si WZB permaneciera inalcanzable a medio plazo.

### Trabajo 100 % Seguro y Paralelizable Ahora Mismo (`0` Acceso a `S2_OOS`)

Con la Fase `B2` ya integrada en `master` (`0` accesos a `S2_OOS`), el trabajo inmediato previo al regreso de `MARPOR` corresponde a la **Fase `B2.5`**:

1. **Hotfix matemático `v2.0.4` de `Q6` (`politopus/seismograph_v2.py`) + recalibración `N11`/`P5`/`Hopf`:**
   - Corregir la regresión de velocidad hacia atrás ($V_m$ sobre $X_{m-1}$ en lugar de $X_m$, eliminando la inversión de signo $-A$) y ajustar la ventana/*detrending* intra-ventana en `politopus/seismograph_v2.py` (preservando intacto bit a bit `politopus/seismograph.py` de `v1.2`), recalibrar `N11 <= 0.05` junto con la potencia positiva en `P5` y `Hopf` en `Gate 2 v2.0`, y resincronizar los hashes en `gate2_v2_0_calibrated_thresholds.json` y `gate3_contracts_v2_0.json`.
2. **Empalme editorial y visual pre-`Stage 2`:**
   - Actualizar `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md` (incorporando los resultados del benchmark cara a cara `W1-A` y `W2-A`), corregir la cláusula sobre Hopf en `docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md` (línea 92 y Tabla `A.2.3`), y regenerar `fig04` + `reports/figures_v2_preview/index.html` ejecutando `scripts/figures/build_all_figures.py` para inspección visual en navegador.
3. **Decisión consciente sobre `Q3A ESP–COL`:**
   - Interiorizar el hallazgo de `reports/overnight/level1_coverage_readiness.md`: `MARPOR_CABINET_SUPPLY` suma solo `~2–5 < 10` años electorales idénticos sin interpolación, por lo que `F2` devolverá limpiamente `matched = None` sin relajar la prohibición de interpolar, mientras `EAD_DYAD` (`1993–2021`, `ESP n=142`, `COL n=104`) cubre la comparación díada en corroboración no-FDR.

### Diferido Explícitamente (Fuera de Alcance `v2.0`)
- **Bloque `P3` (`DEU`, `SWE`, `NLD` kits nacionales de encuestas):** diferido a `v2.1` (Decisión D4).
- **Descargas manuales opcionales (`ESP` Barómetros CIS crudos, `COL` CEDE Uniandes):** diferidas limpiamente (`ESP` cubierto por `EAD 3.0` + `Garzia` + `ParlGov` + `MARPOR`; `COL` cubierto por `EAD 3.0` + `vparty.RData` votos crudos + `MARPOR`).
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
