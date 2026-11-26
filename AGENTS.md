# AGENTS.md — Constitución Operativa de PoliTopus (Archivo Cerrado `v1.2–v3.0`)

> **Estado del experimento:** **`Stage 1` (`USA v1.2`), `Stage 2` (`Global 47p v2.0`) y `Stage 3` (`Física B v3.0`, `44` países) están CERRADOS, SELLADOS Y ARCHIVADOS.** Las alertas históricas de "Stage 2 virgen" quedaron obsoletas tras el cierre confirmatorio. El `100 %` del historial forense (`419` archivos rastreados originales) está congelado en **`tag: archive-v3.0-full-forensics`**.

---

## 1. Mapa del Repositorio Limpio (5 Líneas)
- **`politopus/` & `scripts/physics_b_v3/`** — Motores confirmatorios sellados `v1.2/v2.0` y `Física B v3.0` (inmutables).
- **`app/`** — **PoliTopus Diagnostic Studio** (visor interactivo local con cortafuegos sandbox).
- **`etl/` & `oracles/`** — Conectores de ingesta reproducible, paneles y oráculos sintéticos.
- **`docs/` & `reports/`** — Los `3` prerregistros sellados, los `3` informes confirmatorios sellados, [`POSTMORTEM_AND_ERRATA.md`](docs/POSTMORTEM_AND_ERRATA.md) (`E1–E13`), [`POSTHOC_H_B4_DECOMPOSITION_V3.md`](docs/POSTHOC_H_B4_DECOMPOSITION_V3.md) y [`RETOMADA_V4_GUIA.md`](docs/RETOMADA_V4_GUIA.md).
- **`tests/`** — Suite activa de regresión y sellos (`.venv\Scripts\pytest.exe -q` debe pasar al `100 %`).

---

## 2. Inmutabilidad y Reglas para una Futura `v4.0`
1. **No modificar ni `1` byte de lo sellado:** `politopus/` completo, `scripts/physics_b_v3/` (+ `scripts/physics_b_v3_panel.py`, `scripts/run_physics_b_v3.py`), `Manifiesto.md`, `docs/PREREGISTRO_v{1.2_USA,2.0_GLOBAL,3.0_PHYSICS_B}.{json,sha256}`, `reports/{gate3_stage1_usa,gate3_stage2_global,physics_b_v3_global}/`, los manifiestos/anclas de `data/`, y los `11` ficheros mínimos retenidos como anclas `SHA-256` o fixtures de `pytest` (`scripts/audit_level1_physics_b_44p.py` y los JSON/contratos restantes en `reports/{data_steward,gate1_audit,gate2_v2_0,gate3_design,physics_b_v3_prep}/`).
2. **Trabajar solo de forma aditiva:** cualquier investigación nueva (`v4.0`) se construye en una carpeta nueva (`v4/`) o módulos aditivos, sin alterar `Stage 1–3` ni reabrir el cortafuegos sandbox de `app/` sin permiso humano explícito.
3. **Regla de arranque `v4.0` (lección aprendida):** antes de diseñar cualquier motor complejo de sistemas dinámicos, ejecutar **1 prueba estadística simple + inspección visual** de las series crudas y verificar placebo de inversión temporal (ver [`docs/RETOMADA_V4_GUIA.md`](docs/RETOMADA_V4_GUIA.md)).
4. **Higiene y aislamiento:** prohibido tocar `..\KineTopus Engine` o `..\KineTopus-Analyst`; prohibido subir a git ficheros crudos de `data/raw/manual/` o `.env`; prohibido sortear CAPTCHAs/paywalls; mantener finales de línea `LF` (`\n`), determinismo `BLAKE2b` (cero `hash()`), `--workers <= 4` y `OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`.

---

## 3. Cinco Trampas Forenses Que Nunca Repetir (`E1–E13`)
1. **`RILE = 0` sin centrar (`E2`, `E13`):** la media parlamentaria europea es negativa y clasifica gobiernos conservadores (Rajoy, Cameron, Solberg) como izquierda. Centrar siempre contemporáneamente ($\Delta R = R_{\text{cab}} - R_{\text{parl}}$) y nunca usar `ParlGov left_right` estático (Regla Anti-Tony-Blair).
2. **`s(t) · raw_net` (`E3`):** multiplicar una aprobación sin signo que solo decae cada mandato por el signo del gobierno fabrica un termostato ficticio (`Skill_OOS > 0` sobre nulo puro). Prohibido por código.
3. **`Tipo A` vs. `Tipo B` y `V-Dem SNR = 0` (`M4`):** nunca usar series suavizadas bilateralmente (*dyad-ratios* `EAD`/`Mood`) ni `IRT` retro-codificado (`V-Dem`/`V-Party`) en pruebas causales o de *momentum* (`USA_MOOD` es simétrico en inversión temporal; `V-Dem` tiene `SNR(dI/dt) = 0.00` en `1–4` años; prohibido interpolar huecos).
4. **Colapso `1D` vs. `2D` y mezcla de escalas (`E8`, `Q5`):** no probar la "herradura" en un único eje económico `1D` ni estandarizar conjuntamente escalas heterogéneas (`MARPOR [-100,100]` + `V-Dem [-2,2]` atenúa `400–600×` el término cuadrático).
5. **Separación completa y saltos de reponderación `MARPOR` (`E1`, `E13`):** nunca modelar supervivencia censurada con `cloglog(y ~ era)` (produce `β = -3.22` sobre nulo `β = 0`), ni interpretar los saltos mecánicos de cambio de manifiesto (`r = +0.980` con `ΔMARPOR`, `91.8 %` de `sum(dy²)` en `ESP_CIS`) como rupturas de opinión ciudadana.

---

## 4. Checklist Antes de Cerrar Cualquier Commit
```powershell
# 1. Cero deriva en código y artefactos sellados respecto al archivo forense
git diff --stat archive-v3.0-full-forensics..HEAD -- politopus/ data/ app/ scripts/physics_b_v3/ scripts/physics_b_v3_panel.py scripts/run_physics_b_v3.py Manifiesto.md docs/PREREGISTRO_v1.2_USA.json docs/PREREGISTRO_v1.2_USA.sha256 docs/PREREGISTRO_v2.0_GLOBAL.json docs/PREREGISTRO_v2.0_GLOBAL.sha256 docs/PREREGISTRO_v3.0_PHYSICS_B.json docs/PREREGISTRO_v3.0_PHYSICS_B.sha256 reports/gate3_stage1_usa/ reports/gate3_stage2_global/ reports/physics_b_v3_global/

# 2. Chequeo sintáctico/errores críticos + suite completa de tests activos (100 % PASS)
ruff check --isolated --select E9,F63,F7,F82 app/ scripts/ tests/
.venv\Scripts\pytest.exe -q

# 3. Verificación en seco de sellos Stage 3 (0 archivos sustantivos abiertos)
.venv\Scripts\python.exe scripts/run_physics_b_v3.py --dry-run
```
