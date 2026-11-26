# PoliTopus — Hoja de Ruta Maestra (`ROADMAP`, Fases A → F · Cierre Definitivo)

> **Última actualización:** `2026-11-26` · **Estado Global:** **PROYECTO CIENTÍFICO CERRADO Y ARCHIVADO EN `master`** tras completar sus `3` etapas confirmatorias ciegas (`Stage 1 USA` + `Stage 2 Global 47p` + `Stage 3 Física B v3.0 44p`), `PoliTopus Diagnostic Studio`, la descomposición post-hoc de `H_B4` y el postmortem consolidado ([`docs/POSTMORTEM_AND_ERRATA.md`](POSTMORTEM_AND_ERRATA.md), erratas `E1–E12`).

---

## 1. Mapa de Fases y Estado Real Verificado

| Fase | Nombre | Estado | Hito de Cierre / Resultado Verificado |
| :---: | :--- | :---: | :--- |
| **A** | **`Stage 1: USA Pilot` (`v1.2`)** | **COMPLETADA Y SELLADA** | `tag: stage1-usa-v1.2-complete` (`adbf587`): `PREREGISTRO_v1.2_USA.json` (`ebc38cda…`), `INFORME_STAGE1_USA.md` (`0` no-USA). |
| **B1–B3** | **Recalibración Constitucional `v2.0` + Ola `v2.0b_marpor`** | **COMPLETADA (`v2.0.4`)** | `Manifiesto.md` `v2.0`, `Gate 1 v2.0b` (`585` `.npz`), `Gate 2 v2.0.4` (`1,000` MC/celda), `politopus/gate3_v2/` (`18/18` Red Team). |
| **C** | **`Stage 2: Contraste Global` (`v2.0`, `47` Países)** | **SELLADA Y COMPILADA** | `PREREGISTRO_v2.0_GLOBAL.json` (`6a2ed2fc…`), `3A` (`b385f5da…`), `3B` (`a1c52c8a…`), `3B+`, `3C` (`19` entradas) e `INFORME_STAGE2_GLOBAL.md` (`a807bf61…`): `Q1/Q3=MATIZADA`, `Q2/Q4/Q5/Q6=REFUTADA`. |
| **D** | **Atlas Vectorial `fig01`–`fig10` y Manuscrito `Stage 2`** | **ARCHIVADA EN BORRADOR** | `MANUSCRIPT_DRAFT_PRE_STAGE2.md`, `APPENDIX_ORACLES_AND_REPLICATION.md`, `fig01`–`fig10` + `index.html` (`7/7` tests). *(Ver `E1, E7, E8, E9` antes de citar resultados `Stage 2`.)* |
| **F** | **`PoliTopus Diagnostic Studio` + `Stage 3: Física B v3.0` (`44` Vírgenes) + Postmortem** | **COMPLETADA, SELLADA Y CERRADA** | `app/` Studio (sandbox `4P`); `PREREGISTRO_v3.0_PHYSICS_B.json` (`0a5242b3…`); `INFORME_STAGE3_PHYSICS_B.md` (`43b08a56…`): `H_B1=MATIZADA` (`PB-1 -3.08 pts/a, p=0.001`), `H_B2=REFUTADA` (`p=0.824`), `H_B3=REFUTADA` (`p=1.0`, coste plano `-5.35 pp, p=3e-5`), `H_B4=CONFIRMADA` (`HR=0.6635, p=0.001` refutando aceleración); **`KS-MARKOV=True`, `KS-TOTAL=True`**; descomposición post-hoc [`POSTHOC_H_B4_DECOMPOSITION_V3.md`](POSTHOC_H_B4_DECOMPOSITION_V3.md) y [`POSTMORTEM_AND_ERRATA.md`](POSTMORTEM_AND_ERRATA.md) (`E1–E12`). |
| **E** | **Transferencia de Valor / Productos Comerciales** | **CERRADA (No escalada)** | Con `KS-MARKOV=True` y `KS-TOTAL=True` tras las 3 etapas, el proyecto concluye su ciclo científico en archivo limpio sin escalar a `v4.0`. |

---

## 2. Resumen Ejecutivo del Cierre Científico (`Stage 1 → Stage 3`)

- **Qué queda demostrado sólidamente:** Los gobiernos sufren un **desgaste continuo de aprobación intralegislatura (`-3.0770 pts/año`, `p=0.001, q=0.003`)** y un **coste electoral fijo al gobernar (`-5.3527 pp`, `p=3e-5`)**, dentro de un régimen **markoviano sin memoria** (`k_bc = 0.8987, p = 0.824`).
- **Qué queda refutado:** La existencia universal de péndulos autónomos periódicos (`Stage 2`), el envejecimiento electoral parlamentario acumulativo (`H_B2`), la aceleración del voto perdido con duración o exposición ideológica acumulada (`H_B3`), la aceleración digital de caídas de gabinete post-1996 (`H_B4 HR=0.6635`, `p_accel=1.0`) y la aparente "paradoja post-1996" (descartada en [`POSTHOC_H_B4_DECOMPOSITION_V3.md`](POSTHOC_H_B4_DECOMPOSITION_V3.md)).
- **Valor de ingeniería y metodología (`E1–E12`):** El proyecto documenta `12` trampas metodológicas reales (separación censural `E1`, sesgo `RILE=0` `E2`, producto espurio `s(t)*raw_net` `E3`, *midterms* bienales `E4`, aligment `dv_pres` `E5`, *key mismatch* `Q2` `E7`, mezcla `400–600×` de escalas Driscoll-Kraay `E8`, BIC 1-paso `WSINDy` `E9`, y artefactos históricos `ParlGov 1900–44` / `DPI_18` / `FRA quinquennat` `E10–E12`).

---

## 3. Índice de Higiene de `reports/` y `docs/`

| Directorio / Archivo | Rol | Regla de Uso |
| :--- | :---: | :--- |
| `docs/POSTMORTEM_AND_ERRATA.md` & `docs/POSTHOC_H_B4_DECOMPOSITION_V3.md` | **CIERRE (`v3.0`)** | Lectura principal post-cierre: síntesis científica `3` Etapas + erratas `E1–E12` + descomposición `H_B4`. |
| `reports/physics_b_v3_global/` & `docs/PREREGISTRO_v3.0_PHYSICS_B.json` | **SELLADO (`Stage 3`)** | `INFORME_STAGE3_PHYSICS_B.md` + `.sha256` + `chamber_3a/`. **Inmutable.** |
| `reports/physics_b_v3_prep/` & `reports/sandbox_physics_b/` | **PRE-SELLO (`v3.0`)** | Auditoría ciega Nivel 1 (`44p`), calibración `1,000` MC y piloto sandbox `{ESP, GBR, NOR, USA}`. |
| `reports/gate3_stage2_global/` & `docs/PREREGISTRO_v2.0_GLOBAL.json` | **SELLADO (`Stage 2`)** | `INFORME_STAGE2_GLOBAL.md` + `.sha256` + `chamber_3a/3b/3c/`. **Inmutable.** |
| `reports/gate3_stage1_usa/` & `docs/PREREGISTRO_v1.2_USA.json` | **SELLADO (`Stage 1`)** | Inmutable (`INFORME_STAGE1_USA.md` + `.sha256`). **No editar.** |
| `reports/gate1_audit/`, `reports/gate2_v2_0/`, `reports/gate3_design/`, `reports/data_steward/`, `reports/figures_v2_preview/`, `reports/overnight/` | **SOPORTE / HISTÓRICO** | Trazabilidad completa de compuertas `Gate 1`–`Gate 3` y figuras `.svg` `fig01`–`fig10`. |
