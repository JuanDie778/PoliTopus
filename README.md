# PoliTopus — Dinámica de Fases, Fricción Institucional y Umbrales en Tendencias Políticas e Ideológicas

[![Stage 1 USA](https://img.shields.io/badge/Stage%201%20USA-Sellado%20(v1.2)-2ea44f)](#estado-actual-del-proyecto)
[![Stage 2 Global](https://img.shields.io/badge/Stage%202%20(47%20Pa%C3%ADses)-Sellado%20(v2.0)-2ea44f)](#estado-actual-del-proyecto)
[![Stage 3 Physics B](https://img.shields.io/badge/Stage%203%20(44%20Pa%C3%ADses)-Sellado%20%26%20Cerrado%20(v3.0)-2ea44f)](#estado-actual-del-proyecto)
[![Estado](https://img.shields.io/badge/Proyecto-Cierre%20Cient%C3%ADfico%20Definitivo-0969da)](#estado-actual-del-proyecto)

**PoliTopus** es una plataforma de investigación empírica reproducible en ciencia política cuantitativa, física estadística y sistemas dinámicos. Sometió a contraste confirmatorio ciego en **3 Etapas** sobre **48 democracias** (`WEST_22`, `LATAM_18`, `CEE_8`) la hipótesis de ciclos termostáticos amortiguados, fuerzas restauradoras tipo ley de Hooke, sincronización macroeconómica, desgaste ejecutivo frente a calcificación, asimetría institucional y señales tempranas causales (*Critical Slowing Down*).

Su diseño constitucional siguió el principio **"Ciencia antes que Dogma"**: separación estricta `Tipo A` (causal/contemporáneo) vs. `Tipo B` (retro-codificado/latente), cero interpolación, calibración contra oráculos adversarios (`1,000` réplicas MC/celda, `FPR <= 0.05` / `<= 0.035`), sellos criptográficos `SHA-256` contra *p-hacking*/*HARKing* y disparo confirmatorio único con *kill-switches* automáticos.

---

## Conclusión Científica Consolidada (Archivo Definitivo)

1. **`Stage 1 (USA Pilot)` + `Stage 2 Global (47 Países Vírgenes)`:** Refutaron la existencia universal de péndulos autónomos periódicos en cadencia electoral (`Q1_GLOBAL = MATIZADA` con solo `NOR` confirmado en `BH-FDR`; `Q2`, `Q4`, `Q5`, `Q6` = `REFUTADA`; `Q3 = MATIZADA`).
2. **`Stage 3 (Física B v3.0, 44 Países Vírgenes fuera del Sandbox {ESP, GBR, NOR, USA})`:** Tras reparar los bugs descubiertos en el diagnóstico visual ([PoliTopus Studio](app/server.py)) y recalibrar a `1,000` MC (`FPR máx. <= 0.0270`, `alpha_cal = 0.020`), el disparo único sellado activó **`KS-MARKOV = True`** y **`KS-TOTAL = True`** (`1/5` mecanismos direccionales confirmados):
   - **Invariante universal confirmado:** fricción continua de aprobación intralegislatura (**`-3.0770 pts/año`**, `M=21`, `p=0.001, q=0.003` en `H_B1a`) y coste electoral plano de gobernar (**`-5.3527 pp`**, `M=18`, `p=3e-5`).
   - **Fuerza acumulativa / envejecimiento / Hooke refutados:** la alternancia parlamentaria es markoviana sin memoria (`H_B2`: `k_bc = 0.8987, p = 0.824`), el voto incumbente no cae con la duración ni con la exposición ideológica (`H_B3a/b`: `p = 1.000`) y `θ₂` de desgaste Hooke no alcanza el umbral confirmatorio (`p = 0.0664, q = 0.1327` en `M=9`).
   - **`H_B4` (`PB-6`) confirmada en sentido inverso y descompuesta post-hoc:** `Cox PH` da `HR = 0.6635 (p = 0.001)`, refutando la aceleración digital post-1996 (`p = 1.000`); la auditoría post-hoc ([`POSTHOC_H_B4_DECOMPOSITION_V3.md`](docs/POSTHOC_H_B4_DECOMPOSITION_V3.md)) demostró además que la aparente paradoja post-1996 (`H_B3 -2.08 pp` vs `H_B4 HR = 0.6635`) desaparece en `1975–2024` y se explica por línea base histórica + artefactos de datos (`E1–E12`) + supervivencia temprana de gabinetes en minoría.

---

## Estado Actual del Proyecto

| Etapa / Compuerta | Estado Real Verificado | Referencia / Sello `SHA-256` |
| :--- | :--- | :--- |
| **`Stage 1: USA Pilot` (`v1.2`)** | **COMPLETADO, SELLADO E INMUTABLE** (`3A`, `3B`, `3C`, `INFORME_STAGE1_USA.md`) | `tag: stage1-usa-v1.2-complete` (`adbf587`), prereg `ebc38cda…`, **`0` no-USA** |
| **Constitución y Pliegos `v2.0.3`** | **CONVERGIDOS AL 100 % (`0` discrepancias)** (`20` módulos congelados: `16 v1.2 + 4 v2.0`) | `Manifiesto.md` (`v2.0`), `plane_registry_v20_sha256 = fc253ff7…` |
| **`Gate 1 v2.0b` (`wave = v2.0b_marpor`)** | **CERTIFICADO (`20/20 PASS_ZERO_LEAKS`)** (`585` `.npz`: `375` `v1.2b` + `210` `v2.0`) | `splits_manifest_v2_0.json` (`666e4b1c…`), `AUDIT_GATE1_V2_0B_CERTIFICATION.md` |
| **`Stage 2 Global` (`v2.0`, `47` Países)** | **SELLADO Y COMPILADO (`3A/3B/3B+/3C`, `0` `USA` en `BH-FDR`):** `Q1=MATIZADA`, `Q2=REFUTADA`, `Q3=MATIZADA`, `Q4=REFUTADA`, `Q5=REFUTADA`, `Q6=REFUTADA` | `docs/PREREGISTRO_v2.0_GLOBAL.json` (`6a2ed2fc…`), `INFORME_STAGE2_GLOBAL.md` (`a807bf61…`) |
| **PoliTopus Diagnostic Studio** | **COMPLETADO Y VERIFICADO** (`app/`, pestañas `Motor Diagnóstico` + `Física B` sobre motor congelado + sandbox `4P`) | `app/server.py`, `app/physics_b_inspector.py` |
| **Calibración & Auditoría `Física B v3.0`** | **CERTIFICADA (`1,000` MC, `57` celdas nulas `FPR <= 0.0270`, `0` vírgenes abiertos pre-sello)** | `LEVEL1_READINESS_44_VIRGIN.md`, `physics_b_v3_calibration_1000mc.json` (`3cb599fe…`) |
| **`Stage 3: Física B v3.0` (`44` Vírgenes)** | **SELLADO, EJECUTADO Y CERRADO:** `H_B1=MATIZADA` (`PB-1 p=0.001, PB-2 p=0.066`), `H_B2=REFUTADA` (`p=0.824`), `H_B3=REFUTADA` (`p=1.0`), `H_B4=CONFIRMADA` (`HR=0.6635, p=0.001`); **`KS-MARKOV=True`, `KS-TOTAL=True`** | `docs/PREREGISTRO_v3.0_PHYSICS_B.json` (`0a5242b3…`), `INFORME_STAGE3_PHYSICS_B.md` (`43b08a56…`) |
| **Postmortem & Cierre Definitivo (`master`)** | **CONSOLIDADO (`E1–E12` + descomposición post-hoc `H_B4`)** | [`docs/POSTMORTEM_AND_ERRATA.md`](docs/POSTMORTEM_AND_ERRATA.md), [`docs/POSTHOC_H_B4_DECOMPOSITION_V3.md`](docs/POSTHOC_H_B4_DECOMPOSITION_V3.md) |

---

## Arquitectura del Repositorio

- **`etl/`** — Ingesta reproducible, conectores (`vdem.py`, `vparty.py`, `parlgov.py`, `dpi.py`, `wdi.py`, `marpor.py`, `ead_approval.py`, `garzia_ap.py`, `gbr_mood.py`, `col_kit.py`, `esp_cis.py`, `voteview.py`, `stimson.py`, `anes.py`, `ucsb_app.py`), cascada de signo (`etl/core/bloc_sign.py`) y paneles Parquet.
- **`oracles/`** — Generadores sintéticos (`v1.2` + `v2.0`).
- **`politopus/`** — Motor matemático congelado (`16` módulos `v1.2` + `politopus/gate3/` + `4` módulos aditivos `v2.0` + `politopus/gate3_v2/`). **Inmutable.**
- **`scripts/physics_b_v3/` & `scripts/physics_b_v3_panel.py`** — Motor de panel `Física B v3.0`, sellador, cargador de gateway único (`vault_loader_v3.py`), Cámara `3A` (`chamber_3a_v3.py`), Red Team (`RT-V3-01..RT-V3-14`) y CLI (`scripts/run_physics_b_v3.py`).
- **`app/`** — **PoliTopus Diagnostic Studio** (servidor stdlib + UI Plotly/KaTeX con pestañas `Motor Diagnóstico` y `Física B`).
- **`docs/` y `reports/`** — Especificaciones, prerregistros sellados (`v1.2`, `v2.0`, `v3.0`), informes confirmatorios (`Stage 1/2/3`), figuras vectoriales (`fig01`–`fig10`) y postmortem consolidado (`E1–E12`).
- **`tests/`** — Suites de regresión `v1.2`, `v2.0`, `v3.0` (`RT-V3-01..RT-V3-14`), `Studio`, `Piloto`, `AST` y `Anti-Blair`.

---

## Mapa de Documentación Principal

### Cierre Científico y `Stage 3 (Física B v3.0)`
- **[`docs/POSTMORTEM_AND_ERRATA.md`](docs/POSTMORTEM_AND_ERRATA.md)** — Cierre científico consolidado de las 3 Etapas y catálogo de erratas verificadas **`E1–E12`**.
- **[`docs/POSTHOC_H_B4_DECOMPOSITION_V3.md`](docs/POSTHOC_H_B4_DECOMPOSITION_V3.md)** — Descomposición post-hoc exploratoria de `H_B4` (`HR=0.6635`) y refutación de la paradoja post-1996.
- **[`docs/PREREGISTRO_v3.0_PHYSICS_B.json`](docs/PREREGISTRO_v3.0_PHYSICS_B.json)** + `.sha256` (`0a5242b3…`) — Prerregistro criptográfico sellado de `Stage 3`.
- **[`reports/physics_b_v3_global/INFORME_STAGE3_PHYSICS_B.md`](reports/physics_b_v3_global/INFORME_STAGE3_PHYSICS_B.md)** + `.sha256` (`43b08a56…`) — Informe confirmatorio sellado sobre los `44` países vírgenes.
- **[`reports/physics_b_v3_prep/LEVEL1_READINESS_44_VIRGIN.md`](reports/physics_b_v3_prep/LEVEL1_READINESS_44_VIRGIN.md)** y **[`PHYSICS_B_V3_CALIBRATION_REPORT.md`](reports/physics_b_v3_prep/PHYSICS_B_V3_CALIBRATION_REPORT.md)** — Auditoría ciega Nivel 1 y calibración `1,000` MC.

### `Stage 1 (v1.2)` y `Stage 2 Global (v2.0)`
- **[`AGENTS.md`](AGENTS.md)** & **[`Manifiesto.md`](Manifiesto.md)** (`v2.0`) & **[`docs/ROADMAP.md`](docs/ROADMAP.md)**
- **[`docs/PREREGISTRO_v1.2_USA.json`](docs/PREREGISTRO_v1.2_USA.json)** + **[`reports/gate3_stage1_usa/INFORME_STAGE1_USA.md`](reports/gate3_stage1_usa/INFORME_STAGE1_USA.md)**
- **[`docs/PREREGISTRO_v2.0_GLOBAL.json`](docs/PREREGISTRO_v2.0_GLOBAL.json)** + **[`reports/gate3_stage2_global/INFORME_STAGE2_GLOBAL.md`](reports/gate3_stage2_global/INFORME_STAGE2_GLOBAL.md)** + [`3b_deep_dive_post_seal.md`](reports/gate3_stage2_global/chamber_3b/3b_deep_dive_post_seal.md)
- **[`docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`](docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md)**, [`APPENDIX_ORACLES_AND_REPLICATION.md`](docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md) y [`reports/figures_v2_preview/index.html`](reports/figures_v2_preview/index.html)

---

## Instalación, Studio y Re-verificación Post-Cierre

Entorno gestionado con `uv` (`Python >= 3.11, < 3.14`, `.venv`):

```powershell
# 1. Instalar / sincronizar entorno
uv sync

# 2. Abrir PoliTopus Diagnostic Studio (motor v1.2/v2.0 + pestaña Física B sandbox)
.venv\Scripts\python.exe app/server.py --open

# 3. Verificar suite completa v3.0 + Red Team v3 + Studio + Piloto + AST + Anti-Blair
.venv\Scripts\pytest.exe tests/test_physics_b_v3_panel.py tests/test_physics_b_v3_redteam.py tests/test_physics_b_studio.py tests/test_pilot_physics_b.py tests/test_studio_fidelity.py tests/test_gate2_ast_quarantine.py tests/test_gate3_ast_io_isolation.py tests/test_anti_blair.py -q

# 4. Verificación en seco + 14/14 Red Team v3.0 (0 archivos reales abiertos)
.venv\Scripts\python.exe scripts/run_physics_b_v3.py --dry-run

# 5. Verificar sellos criptográficos Stage 3 en disco
.venv\Scripts\python.exe -c "from pathlib import Path; from scripts.physics_b_v3.seal_prereg_v3 import verify_preregistro_v30_seal; from scripts.physics_b_v3.report_builder_v3 import verify_chamber_3a_v3_seals; r=Path('.'); print(verify_preregistro_v30_seal(r)['verified'], len(verify_chamber_3a_v3_seals(r/'reports/physics_b_v3_global')['payloads']))"
```

---

## Licencias y Atribución

Los datos crudos manuales y con términos de uso restringidos (`ANES`, `CIS España`, `MARPOR/MPDS`, `EAD 3.0`, `DPI2023`, `Stimson Mood`) permanecen excluidos de git vía `.gitignore`. Cualquier producto derivado que integre series de **V-Dem / V-Party** o **ParlGov** hereda la cláusula **CC BY-SA 4.0** con atribución completa según [`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md).
