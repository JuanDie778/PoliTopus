# WAVE 2 — Cota Pesimista `MEAN_SE2`, Sensibilidad `S1_DEV <= 1995`, Hardening `47p` y Apéndice del Paper

> **Duración estimada:** `~2.0 – 2.5 h` · **Precondición:** Ola 1 auditada y commiteada en `overnight/v2.0.3-hardening`.  
> **Workers en paralelo:** `worker-compute` (`--workers 4`), `worker-qa` (`1` hilo), `worker-paper` (`1` hilo). Al cierre: `worker-auditor` (solo lectura) $\to$ Coordinador hace commits atómicos.

---

## `W2-A` (`worker-compute`, `--workers 4`, `BLAS=1`) — Potencia `MEAN_SE2` + Barrido de Sensibilidad Extendido (`S1_DEV <= 1995` + `USA` + `N10_v2`)

### Objetivo
Completar el apéndice cuantitativo de robustez **estrictamente sin tocar `S2_OOS`** (`s2_oos_tensors_accessed == 0`) y **sin re-ajustar ni sobrescribir umbrales congelados**:

1. **Bloque 1 — Cota Pesimista `MEAN_SE2` (`1,000` réplicas/celda):**
   - Evaluar bajo régimen de ruido pesimista **`MEAN_SE2`** las celdas clave de `P5_CRITICAL_SLOWING_DOWN` (`Q6`, `G13` y `G15`) y `P6_KURAMOTO_WDI_COUPLED` (`Q2`), cerrando la doble calibración (`GSJS` vs. `MEAN_SE2`) exigida por `DATA_QUALITY_SPEC_v2.0.md` §1 y cuantificando la degradación de potencia bajo incertidumbre pesimista.
2. **Bloque 2 — Barrido de $\tau_{1/2}$ en `S1_DEV <= 1995` (`USA + GBR N=51`):**
   - Usando exclusivamente `iter_authorized_gate2_v20_tensors()` (guarda física `S2OOSQuarantineLeakError`, `max(year_ref) <= 1995`), construir stocks ZOH causales en memoria para $\tau_{1/2} \in \{1.0, 2.0, 3.0, 5.0, 8.0, 12.0\}\text{ a}$ sobre `GBR_POLICY_MOOD_ANNUAL_S1DEV` (`1945–1995`, `N=51`) y `GBR_EAD_DYAD_APPROVAL_QUARTERLY_S1DEV` / `USA` `S1_DEV`, registrando `T_GLS`, `T_ODE`, $|\log(T_{\mathrm{ODE}}/T_{\mathrm{GLS}})|$, fase dominante (`deg`), anti-fase (`>= 145°`) y $L_z$ (`p`) para demostrar empíricamente la estabilidad de la elección Clase I (`8.0 a`) vs. Clase II (`3.0 a`).
3. **Bloque 3 — Robustez de Ventana `W` en `Q6` (`seismograph_v2`):**
   - Barrer `window_obs ∈ {6, 8, 10, 12, 16}` sobre los tensores `Tipo A` autorizados de `S1_DEV <= 1995` (`USA` + `DEU/GBR/NLD/SWE` `PARLGOV_COMPETITION`) verificando `0` falsas alertas espurias, y sobre `P5_CRITICAL_SLOWING_DOWN` (`200` réplicas/ventana) midiendo el compromiso potencia vs. antelación (*lead time*).
4. **Bloque 4 — Mapa Paramétrico de `N10_v2` (`G9_ANNUAL_44` vs. Trimestrales `G10–G14`):**
   - Barrer `(h_0, beta_w_per_yr, lambda_turn)` en una malla compacta (`500` réplicas/punto en `G9_ANNUAL_44` vs `G13_QUARTERLY_168_BAROMETER`) para explicar físicamente en el apéndice por qué el muestreo anual corto (`G9`) induce `FPR_chir ≈ 0.052` (disparando `AutoDowngradeTo3B`) mientras las mallas trimestrales mantienen `FPR_chir <= 0.044`.

### Restricciones y Archivos Propios (`W2-A`)
- **NO modificar** `reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json` ni `politopus/config.py` ni `politopus/planes_v2.py`.
- **AST obligatorio:** cero `pandas`, `pyarrow`, `etl`, `.oracle_id` en `politopus/runners/run_gate2_sensitivity_v20.py`.
- **Archivos propios:**
  - `politopus/runners/run_gate2_sensitivity_v20.py` (`--quick` y `--full --workers 4`)
  - `reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.json` y `reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.md`
  - `tests/test_gate2_v20_sensitivity.py`
- **Redirigir stdout largo** a `reports/overnight/logs/compute_w2a.log`.

### Verificación de Salida (`W2-A`)
```powershell
.venv\Scripts\python.exe -m politopus.runners.run_gate2_sensitivity_v20 --full --workers 4 > reports/overnight/logs/compute_w2a.log 2>&1
.venv\Scripts\pytest.exe tests/test_gate2_v20_sensitivity.py tests/test_gate2_ast_quarantine.py -q
```

---

## `W2-B` (`worker-qa`, `1` hilo) — Hardening de Edge Cases + Benchmark Real `47` Países (`B_max = 4,999`)

### Objetivo
Estresar `politopus/gate3_v2/` sobre escenarios patológicos **100 % sintéticos** y proyectar empíricamente memoria RAM y tiempo de reloj del futuro disparo único `--execute-stage2-global`:
1. **Casos borde en `tests/test_gate3_v20_edge_cases_and_perf.py`:**
   - País con `< 10` observaciones o sin reloj `F1` válido (degradación limpia sin crashear `chamber_3a_v2`).
   - `Q3` sin solapamiento exacto entre `ESP` y `COL` (`N_overlap < 10`), y empates exactos de rangos en `_kruskal_wallis_h`.
   - `Q4 Arm 4B.1` con `< 20` episodios competitivos tras filtrar *caretakers* y pacto `COL`; `Q4 Arm 4B.2` con solo `1` mandato por país o `0` mandatos `>= 6` trimestres.
   - `Q5` con panel altamente desbalanceado (`T` desigual por país) y verificación estricta de serialización `null` (`symmetry_holds is None`) cuando Paso 1 no confirma.
   - `Q6` sin quiebre objetivo (`target_break_year=None`) y con prefijo insuficiente (`INSUFFICIENT_PREFIX_N`).
   - Verificación de ausencia de `NaN`/`Inf` ilegales en todos los JSON emitidos por `chamber_3a_v2`, `chamber_3b_v2` y `report_builder_v2`.
2. **Benchmark empírico de rendimiento y RAM (`reports/overnight/perf_benchmark_47p.json`):**
   - Medir tiempo real y pico de memoria (`tracemalloc` + RSS del proceso) sobre un bundle sintético a escala realista (e.g. `12` y `47` países a `b_base=99`, más estimación escalada a `b_base=999` / `b_max=4,999` con `--workers 1` vs `--workers 4`), documentando el tiempo proyectado y margen seguro bajo `16 GB` RAM.

### Archivos Propios y Verificación (`W2-B`)
- `tests/test_gate3_v20_edge_cases_and_perf.py`
- `reports/overnight/perf_benchmark_47p.json`
```powershell
.venv\Scripts\pytest.exe tests/test_gate3_v20_edge_cases_and_perf.py -v
```

---

## `W2-C` (`worker-qa`, `1` hilo) — Auditoría de Determinismo Cruzado (`PYTHONHASHSEED`) y Verificador 1-Clic

### Objetivo
Crear `scripts/verify_reproducibility.py` (CLI ligero, `1` hilo, cero acceso a `S2_OOS`) que en una sola ejecución valide:
1. Integridad `SHA-256` de `docs/DATA_QUALITY_SPEC.md` (`v1.2`), `docs/DATA_QUALITY_SPEC_v2.0.md`, `docs/PREREGISTRO_v1.2_USA.json`, `data/canonical/splits_manifest.json`, `data/canonical/splits_manifest_v2_0.json` y los `20` módulos congelados (`16` `v1.2` + `4` `v2.0`).
2. Convergencia `4-way` `v2.0.3` (`0` discrepancias entre `Auditor`, `Gate 3`, `planes_v2` y `registry_v2`).
3. **Determinismo bit a bit entre subprocesos con distinto `PYTHONHASHSEED` (`1` vs. `42`)** corriendo un mini-pipeline sintético `chamber_3a_v2` + `manifesto_q1_v2.build_secondary_corroboration_summary_v2` + `oracles/positives_v2` en ambos subprocesos y comprobando `sha256` idéntico de las salidas JSON.
4. Confirmación explícita de `PREREGISTRO_v2.0_GLOBAL.json == False`, `reports/gate3_stage2_global == False` y `s2_oos_files_opened_count == 0`.

### Archivos Propios y Verificación (`W2-C`)
- `scripts/verify_reproducibility.py`
```powershell
.venv\Scripts\python.exe scripts/verify_reproducibility.py
```

---

## `W2-D` (`worker-paper`, `1` hilo) — Apéndice de Validación en Oráculos y Protocolo de Replicación

### Objetivo
Redactar `docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md` trazando **100 % de sus tablas y cifras** a los artefactos JSON reales ya commiteados en Ola 1 (`gate2_v2_0_calibrated_thresholds.json`, `gate2_v2_0_power_and_benchmark.json`, `level1_coverage_readiness.json` y `audit_gate1_v2_0a_certification.json`), incluyendo:
1. Tabla maestra de control de falsos positivos (`N1..N12` + `N10_v2` + `N11`) con IC 95 % de Wilson.
2. Tabla de fronteras de potencia positiva (`P2`, `P5_CSD`, `P6_Kuramoto_WDI`, `P7_Cloglog_ENP`, `P8_Horseshoe`) y comparación cuantitativa cara a cara frente a *baselines* clásicos (`Scheffer 1D`, Kuramoto crudo, cloglog sin ENP, OLS cuadrático ingenuo).
3. Tabla *ex-ante* de cobertura esperada en los `47` países vírgenes (`v2.0a_open` vs `v2.0b_marpor`, citando `level1_coverage_readiness.json`).
4. Instrucciones paso a paso de replicación abierta (`uv sync`, `pytest`, `verify_reproducibility.py`, licencias `CC BY-SA 4.0` y exclusión legal de archivos crudos manuales).
- *(Dejar un bloque breve marcado `{{W2A_SENSITIVITY_INSERT}}` o actualizarlo con las cifras de `W2-A` si `W2-A` termina antes del cierre de Ola 2).*

### Archivos Propios (`W2-D`)
- `docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md`

---

## Cierre Obligatorio de Ola 2 (`worker-auditor` $\to$ Coordinador)
1. `worker-auditor` verifica `git diff --stat`, aislamiento `AST`, `0` cambios en `gate2_v2_0_calibrated_thresholds.json` y módulos congelados, `s2_oos_files_opened_count == 0`, y ejecuta `scripts/verify_reproducibility.py` + `pytest` de Ola 2.
2. Con `PASS` de `worker-auditor`, el Coordinador hace commits atómicos (sin `reports/overnight/logs/`):
   - `feat(gate2-v2.0): add MEAN_SE2 power bounds and S1_DEV/N10_v2 sensitivity sweep (W2-A)`
   - `test(gate3-v2.0): add edge-case hardening, 47-country perf benchmark, and cross-process reproducibility verifier (W2-B, W2-C)`
   - `docs(paper): add oracles validation, classic benchmarks, and replication appendix (W2-D)`
3. Actualizar tabla de Ola 2 en `MISSION_CONTROL.md` y lanzar Ola 3.
