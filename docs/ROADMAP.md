# PoliTopus — Hoja de Ruta Maestra (`ROADMAP`, Fases A → E)

> **Última actualización:** `2026-11-23` · **Baseline técnico:** `v2.0.3` (`4-way` convergido al `100%`, `0` diferencias entre `Auditor`, `Gate 3`, `planes_v2` y `registry_v2`).  
> **Principio de gobernanza (Decisiones D1–D5):** **100 % foco científico hasta sellar `Stage 2 Global` (`INFORME_STAGE2_GLOBAL.md` + manuscrito)**. Ningún trabajo de producto/frontend (Fase E) comienza antes del cierre sellado de Fase C.

---

## 1. Mapa de Fases y Estado Real Verificado

| Fase | Nombre | Estado | Hito de Cierre / Criterio de Salida |
| :---: | :--- | :---: | :--- |
| **A** | **`Stage 1: USA Pilot` (`v1.2`)** | **COMPLETADA Y SELLADA** | `tag: stage1-usa-v1.2-complete` (`adbf587`): `PREREGISTRO_v1.2_USA.json`, Cámaras `3A/3B/3C`, `INFORME_STAGE1_USA.md`, `AUDIT_ECOSYSTEM_FOR_V2_0.md` (`0` archivos no-USA abiertos). |
| **B1** | **Recalibración Constitucional `v2.0` + Infraestructura Abierta (`v2.0a_open`)** | **COMPLETADA (`v2.0.3`)** | `Manifiesto.md` `v2.0` (`Q1–Q6`), `Gate 1 v2.0a` (`20/20` Red Team `V1–V20`, `EAD 3.0` limpio `5` canales `Tipo B`, paneles `WDI` y `cabinet_episodes`), `Gate 2 v2.0` (`1,000` réplicas/celda: `N11/N7/N12/N8/P2` `PASS`, `N10_v2 -> AutoDowngradeTo3B`), `politopus/gate3_v2/` (`18/18` Red Team `RT1–RT18` en seco + 5 fixes `v2.0.3`), documentación raíz (`README.md`, `AGENTS.md`, `DATA_QUALITY_SPEC_v2.0.md`, `DATA_CATALOG.md`). |
| **B2** | **Blindaje de Potencia Positiva & Ensayo `v2.0` Pre-MARPOR** *(100 % paralelizable sin `S2_OOS`)* | **PENDIENTE (Opcional / Ideal para turno autónomo)** | Certificación de **fronteras de potencia positiva** (`Power Frontiers`, `1,000` réplicas) para `Q6` (`P5_CRITICAL_SLOWING_DOWN`), `Q2` (`K > 0` real), `Q4` (`beta_era_net > 0`) y `Q5` (herradura simétrica vs. erosión monopolar); plantillas reproducibles de figuras de publicación sobre `Stage 1 USA` + sintéticos; ensayo *end-to-end* de enchufe `v2.0b` sobre *fixture* sintético `MPDS`. |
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
1. **Oráculos Positivos y Curvas de Potencia (`Gate 2 v2.0` — `oracles/positives_v2.py` + `reports/gate2_v2_0/`):**
   - Hoy están certificadas todas las tasas de falsos positivos (`FPR <= 0.05` bajo `N7`, `N8`, `N10_v2`, `N11`, `N12`) y la potencia de `P2_THERMOSTAT_V2_SCALED` (`85.4–91.7 %` ciclo, `99.5–100.0 %` quiralidad).
   - **Brecha valiosa para cegar críticas de revisores:** medir en sintéticos (`1,000` réplicas o malla calibrada) la **potencia positiva (sensibilidad)** de:
     - `Q6` (`seismograph_v2.py`) frente a una bifurcación genuina con ralentización crítica (`P5_CRITICAL_SLOWING_DOWN`, $\mathrm{Re}(\lambda_{\max}(t)) \to 0^-$) en presencia de deriva secular,
     - `Q2` (`sync_v2.py`) frente a acoplamiento Kuramoto real ($K > 0$) superpuesto a shocks `WDI`,
     - `Q4 Arm 4B.1` (`panel_fe_v2.py`) frente a aceleración real ($\beta_{\mathrm{era,net}} > 0$) con confusión `ENP`,
     - `Q5` (`panel_fe_v2.py`) discriminando herradura simétrica real vs. erosión monopolar asimétrica.
2. **Suite de Visualización Reproducible de Publicación (`reports/figures/` o módulo aditivo de gráficos):**
   - Construir y probar generadores de figuras de alta calidad exclusivamente sobre los resultados **ya sellados** de `Stage 1 (USA)` (`reports/gate3_stage1_usa/`) y los oráculos sintéticos de `Gate 2 v2.0`, dejando el pipeline listo para renderizar las figuras de `Stage 2` el mismo día del sellado.
3. **Ensayo Integral *End-to-End* de `v2.0b_marpor` en Directorio Temporal (`pytest`):**
   - Probar en `tmp_path` la cadena completa: CSV sintético `MPDS` $\to$ `etl/run_gate1_v2.py` $\to$ `wave = "v2.0b_marpor"` $\to$ `seal_prereg_v2` $\to$ `chamber_3a_v2` + `chamber_3b_v2` + `report_builder_v2`, verificando `0` errores de integración antes de que llegue el CSV real.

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
| `reports/data_steward/` (`*V2_0*` y `AUDIT_ECOSYSTEM_FOR_V2_0.md`) | **ACTIVO (`v2.0.3`)** | Pliego `Gate 1 v2.0`, contrato `v2.0.3` y certificación `Gate 1 v2.0a`. |
| `reports/gate3_stage1_usa/` | **SELLADO (`Stage 1`)** | Inmutable (`INFORME_STAGE1_USA.md` + `.sha256` + `3A/3B/3C`). **No editar.** |
| `reports/gate1_audit/v1_*`, `reports/gate2/` (`v1.0/v1.2`), `reports/gate3_design/` raíz, `reports/data_steward/*V1_2*`, `reports/etl_pilot_report.md`, `reports/gate1_data_audit.md` | **HISTÓRICO (`v0.1–v1.2`)** | Registro auditable de evolución previa a `v2.0`. **No usar como contrato vigente para `Stage 2`.** |
