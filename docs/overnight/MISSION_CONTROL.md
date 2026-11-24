# MISSION_CONTROL — Turno Nocturno Swarm (3 Oleadas, `overnight/v2.0.3-hardening`)

> **Carpeta temporal reciclable:** `docs/overnight/` existe únicamente para orquestar esta sesión nocturna y se eliminará tras la auditoría matutina y el *merge* a `master`.  
> **Lectura constitucional obligatoria antes de cualquier acción:** [`AGENTS.md`](../../AGENTS.md).  
> **Rama obligatoria:** `overnight/v2.0.3-hardening` (creada desde `master` `91b3274`). **PROHIBIDO** hacer `git checkout master`, `git merge` o `git push`.

---

## 1. Topología Swarm y Reglas de Coexistencia en `workspace: "inherit"`

1. **Por qué `workspace: "inherit"` es obligatorio (NO usar `share` ni `branch`):**
   - `.gitignore` excluye `.venv/`, `data/raw/*` y `data/canonical/*`. Un *worktree* (`share`) o clon (`branch`) carecería del entorno `.venv` y de los tensores `S1_DEV <= 1995`.
   - Todos los workers operan sobre el mismo directorio de trabajo en la rama `overnight/v2.0.3-hardening`.
2. **Único dueño de Git = Coordinador:**
   - **NINGÚN worker puede ejecutar `git add`, `git commit`, `git checkout`, `git reset` ni `git stash`** (evita `.git/index.lock` y carreras de staging).
   - Solo el Coordinador hace commits atómicos al cierre de cada Ola, tras recibir el `PASS` de `worker-auditor`.
3. **Regla del "Único Carril de CPU Pesado" (`16` hilos / `16 GB` RAM):**
   - Únicamente **`worker-compute`** puede usar `ProcessPoolExecutor` con `--workers 4` y variables `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1` (más precalentamiento de `get_topology_diagnostics(mode="auto")` en el hilo principal).
   - **`worker-qa`, `worker-paper`, `worker-viz` y `worker-auditor`** corren estrictamente en **`1` hilo ligero** (`--workers 1` si invocan runners).
4. **Monitor anti-estancamiento (`monitor`):**
   - Al arrancar, el Coordinador carga la skill `swarm_pane` para estructurar el tablero y añade un worker `monitor` con la skill `swarm_monitor` configurado con cron cada **`20` minutos** (`*/20 * * * *`) para detectar bloqueos silenciosos y destrabar al miembro responsable.

---

## 2. Matriz de Propiedad 100 % Disjunta de Archivos (Cero Colisiones)

| Miembro Swarm | Olas Activas | Hilos | Rutas de Escritura Exclusiva (PROHIBIDO escribir fuera de ellas) |
| :--- | :---: | :---: | :--- |
| **`coordinator`** | 1, 2, 3 | 1 | `docs/overnight/MISSION_CONTROL.md` (solo casillas de estado), `reports/overnight/HANDOFF_MORNING.md` y operaciones `git add`/`git commit`. |
| **`worker-compute`** | 1, 2 | **4** *(único pesado)* | `oracles/positives_v2.py` *(solo añadir funciones al final; preservar `P2` intacto)*, `politopus/runners/run_gate2_power_v20.py`, `politopus/runners/run_gate2_sensitivity_v20.py`, `reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.{json,md}`, `reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.{json,md}`, `tests/test_gate2_v20_power_frontiers.py`, `tests/test_gate2_v20_sensitivity.py`, `reports/overnight/logs/compute_*.log`. |
| **`worker-qa`** | 1, 2, 3 | 1 | `scripts/audit_level1_coverage_readiness.py`, `scripts/verify_reproducibility.py`, `reports/overnight/level1_coverage_readiness.{json,md}`, `reports/overnight/perf_benchmark_47p.json`, `tests/test_v20b_marpor_e2e_rehearsal.py`, `tests/test_gate3_v20_edge_cases_and_perf.py`, `reports/overnight/logs/qa_*.log`. |
| **`worker-paper`** | 1, 2 | 1 | `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`, `docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md`. |
| **`worker-viz`** | 3 | 1 | `scripts/figures/*.py`, `reports/figures_v2_preview/*.svg`, `reports/figures_v2_preview/index.html`, `tests/test_figures_svg_generator.py`. |
| **`worker-auditor`** | 1, 2, 3 | 1 | **100 % SOLO LECTURA** (no crea ni edita archivos; corre chequeos `git diff`, `AST`, `pytest` y publica dictamen en el tablero). |
| **`monitor`** | 1, 2, 3 | 1 | **100 % SOLO LECTURA** (`swarm_monitor` cada `20` min). |

> **PROHIBIDO PARA TODOS LOS WORKERS:** tocar los `16` módulos `v1.2` congelados, los `4` módulos aditivos congelados (`planes_v2.py`, `seismograph_v2.py`, `sync_v2.py`, `panel_fe_v2.py`), `politopus/gate3/`, `politopus/gate3_v2/` *(salvo autorización explícita del Coordinador por bug P0 real descubierto en `W1-C`/`W2-B`)*, `etl/`, `data/`, `pyproject.toml`, `uv.lock`, `README.md`, `AGENTS.md`, `Manifiesto.md`, `docs/ROADMAP.md`, `docs/DATA_QUALITY_SPEC*`, `docs/DATA_CATALOG.md`, `docs/PREREGISTRO_v1.2_USA.*`, `reports/gate3_stage1_usa/`. **NUNCA** ejecutar `--seal-prereg-v2` ni `--execute-stage2-global`.

---

## 3. Protocolo Anti-Saturación, Reintentos y Cuota

1. **Mensajes concisos en el tablero (`<= 20` líneas):** cada worker reporta exclusivamente: `(a)` archivos creados/editados, `(b)` comando y resumen de `pytest -q`, `(c)` `3–5` cifras clave, `(d)` `s2_oos_files_opened_count == 0`, `(e)` bloqueos/riesgos.
2. **Logs fuera de consola y fuera de Git:** todo script Monte Carlo largo redirige stdout a `reports/overnight/logs/*.log` (y se borra el directorio `reports/overnight/logs/` en `W3-B` antes del commit final).
3. **Tope de `2` reintentos por subtarea:** si un worker falla una verificación tras `2` intentos de reparación, detiene esa subtarea, avisa al Coordinador con el diagnóstico exacto, el Coordinador limpia los archivos parciales de esa subtarea fallida y el Swarm avanza con el resto.
4. **Contingencia de cuota / capacidad:** si algún worker recibe error de cuota o capacidad, el Coordinador usa `swarm action="model"` para cambiarlo de modelo manteniendo su conversación (nunca `kill` + `add`), o cierra limpiamente preservando todas las Olas ya commiteadas.
5. **Aislamiento AST estricto:** `oracles/positives_v2.py` no puede importar `politopus/`, `pandas`, `pyarrow` ni `etl`. `politopus/runners/run_gate2_*_v20.py` no puede importar `pandas`, `pyarrow`, `etl` ni leer `.oracle_id`. `scripts/figures/` y `scripts/audit_*` viven fuera de `politopus/`.

---

## 4. Tablero de Progreso por Oleadas (Actualizado solo por Coordinador)

| Ola | Subtareas | Estado | Checkpoint Auditor | Commits SHA |
| :---: | :--- | :---: | :---: | :--- |
| **Ola 1** (`WAVE_1.md`) | `W1-A` (`worker-compute`), `W1-B` + `W1-C` (`worker-qa`), `W1-D` (`worker-paper`) | `[x]` | `[x]` (`#14`) | `92bad40`, `a580b90`, `0d2d4cf` |
| **Ola 2** (`WAVE_2.md`) | `W2-A` (`worker-compute`), `W2-B` + `W2-C` (`worker-qa`), `W2-D` (`worker-paper`) | `[x]` | `[x]` (`#27`) | `c5eecc4`, `7ddf7bb`, `703c91f` |
| **Ola 3** (`WAVE_3.md`) | `W3-A` (`worker-viz`), `W3-B` (`worker-qa`), `W3-C` (`worker-auditor`) | `[x]` | `[x]` (`#34`) | `c8cda6e` + handoff |

---

## 5. Plantilla Obligatoria de `reports/overnight/HANDOFF_MORNING.md` (`<= 150` Líneas)

Al cerrar la Ola 3 (o en cierre anticipado limpio), el Coordinador redacta **un único archivo** `reports/overnight/HANDOFF_MORNING.md` respetando el tope estricto de **`150` líneas**:

```markdown
# HANDOFF MATUTINO — Rama `overnight/v2.0.3-hardening`

- **Baseline:** `master` (`91b3274`) -> **HEAD rama:** `<sha>` (`N` commits)
- **Integridad `AGENTS.md`:** `s2_oos_files_opened_count = 0` | `Stage 1 / v1.2` intacto (`0` bytes diff) | `PREREGISTRO_v2.0_GLOBAL.json = False` | `AST = PASS` | `pyproject.toml / uv.lock = sin cambios`
- **Suite final `pytest`:** `<X passed, Y skipped/failed en Z s>` | `run_gate3_v2 --dry-run = PASS` | `verify_reproducibility.py = PASS`

## 1. Semáforo de Oleadas y Entregables
| ID | Worker | Estado | Commit SHA | Métrica / Resultado Clave |
| :--- | :--- | :---: | :---: | :--- |
| W1-A..W3-C | ... | PASS/FAIL | `<sha>` | ... |

## 2. Hallazgos Científicos y Técnicos Clave (Solo Cifras Verificadas en Ejecución Real)
- Potencia positiva `GSJS` vs `MEAN_SE2` (`Q6`, `Q2`, `Q4`, `Q5`) y ventaja frente a baselines clásicos.
- Radiografía *ex-ante* `47p` (`v2.0a` vs `v2.0b_marpor`) y posibles cuellos de botella de muestra.
- Sensibilidad `S1_DEV <= 1995` (`tau_1/2`, `Q6 W`, `N10_v2` `G9` vs `G10–G14`).
- Benchmark proyectado `47p` (`RAM` pico y duración estimada de `Stage 2`).
- Artefactos del paper (`docs/paper/`) y catálogo de figuras `SVG` + `reports/figures_v2_preview/index.html`.

## 3. Incidencias, Límites o Tareas Diferidas (Sin Maquillaje)
- ...

## 4. Checklist Listo para Merge Matutino
- Comandos exactos de revisión para el Líder antes de `git merge --ff-only` + borrado de `docs/overnight/`.
```
