# WAVE 3 — Fábrica Visual `SVG/HTML` (Python Puro), Suite Completa `pytest` y Cierre Certificado

> **Duración estimada:** `~1.5 – 2.0 h` · **Precondición:** Olas 1 y 2 auditadas y commiteadas en `overnight/v2.0.3-hardening`.  
> **Workers:** `worker-viz` (`1` hilo), `worker-qa` (`1` hilo), `worker-auditor` (solo lectura). Al cierre: Coordinador redacta `reports/overnight/HANDOFF_MORNING.md` (`<= 150` líneas), hace los últimos commits, mata workers y deja el árbol limpio.

---

## `W3-A` (`worker-viz`, `1` hilo, Python puro — CERO dependencias nuevas) — Generador Reproducible de Figuras `SVG` + Tablero `HTML`

### Objetivo
Construir un generador modular y determinista de figuras científicas en **`scripts/figures/`** (100 % fuera de `politopus/` para mantener el aislamiento AST) usando **exclusivamente la biblioteca estándar de Python (`json`, `math`, `xml.etree.ElementTree`, `html`, `pathlib`)**, sin instalar `matplotlib`, `seaborn` ni `plotly`.

### Fuentes de Entrada Permitidas (SOLO JSONs sellados `Stage 1` + `Gate 2 v2.0` + Olas 1–2 — CERO `S2_OOS`)
- `reports/gate3_stage1_usa/chamber_3a/3a_fdr_ledger.json` y `3a_manifesto_verdicts.json`
- `reports/gate3_stage1_usa/chamber_3b/3b_emergent_hypotheses.json`
- `reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json`
- `reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.json` *(de `W1-A`)*
- `reports/gate2_v2_0/gate2_v2_0_sensitivity_sweep.json` *(de `W2-A`)*
- `reports/overnight/level1_coverage_readiness.json` *(de `W1-B`)*

### Figuras Vectoriales `SVG` Requeridas (`reports/figures_v2_preview/`)
Generar al menos **`6` figuras `SVG` de calidad publicación** (tipografía sans-serif limpia, ejes etiquetados con unidades, barras de error IC 95 % Wilson, leyenda clara, paleta daltónico-segura tipo Okabe-Ito, cero solapamiento de etiquetas, cero `NaN`/`Infinity`):
1. `fig01_stage1_usa_fdr_vs_local.svg` — `Stage 1 USA`: contraste `p_BC` local vs `q_BH` (ilustrando la dilución `F2b` y señales `F3b`/`F10b` selladas).
2. `fig02_stage1_usa_parity_chirality_3b6.svg` — `Stage 1 USA 3B.6`: salto `23×` de quiralidad $L_z$ al homogeneizar paridad (`W-F8-PARITY`) + ruptura `F7 2025`.
3. `fig03_gate2_null_shields_fpr.svg` — `Gate 2 v2.0`: reducción de falsos positivos (sin escudo vs. con escudo `v2.0`) en `N7_WDI` (`79.9% -> 0.6%`), `N12_ENP` (`73.1% -> 3.8%`), `N11_Q6` (`<= 4.0%`), `N8_Q5` (`4.8%`) y `N10_v2` (`G9` vs `G10–G14`).
4. `fig04_gate2_power_and_classic_benchmarks.svg` — `W1-A` + `W2-A`: curvas de potencia positiva (`GSJS` y `MEAN_SE2`) de `PoliTopus v2.0` cara a cara frente a *baselines* clásicos (`Scheffer 1D`, Kuramoto crudo, cloglog sin ENP, OLS cuadrático).
5. `fig05_s1dev_tau_and_n10_sensitivity.svg` — `W2-A`: barrido $\tau_{1/2}$ en `GBR/USA S1_DEV <= 1995` (`3.0 a` vs `8.0 a`) y sensibilidad de `N10_v2`.
6. `fig06_ex_ante_47countries_readiness.svg` — `W1-B`: cobertura *ex-ante* Nivel 1 de los `47` países por pregunta `Q1–Q6` bajo `v2.0a_open` vs `v2.0b_marpor`.
7. **`reports/figures_v2_preview/index.html`** — Tablero interactivo autocontenido (`HTML + CSS + JS` puro, sin CDNs externos, offline-ready) que embebe/referencia las 6 figuras `SVG`, pestañas por bloque (`Stage 1`, `Oráculos`, `Sensibilidad`, `Preparación 47p`) y resumen tabular trazado desde los JSON.

### Archivos Propios y Verificación (`W3-A`)
- `scripts/figures/__init__.py`, `scripts/figures/svg_primitives.py`, `scripts/figures/build_all_figures.py`
- `reports/figures_v2_preview/*.svg` y `reports/figures_v2_preview/index.html`
- `tests/test_figures_svg_generator.py` (valida que cada `.svg` parsea con `xml.etree.ElementTree`, tamaño `> 1 KB`, sin `NaN`/`Infinity`, `index.html` válido, y `0` lectura de `data/canonical/by_country/`)
```powershell
.venv\Scripts\python.exe -m scripts.figures.build_all_figures
.venv\Scripts\pytest.exe tests/test_figures_svg_generator.py tests/test_gate2_ast_quarantine.py -q
```

---

## `W3-B` (`worker-qa`, `1` hilo) — Suite Completa de Regresión `pytest` y Limpieza de Logs

### Objetivo
1. Ejecutar la **suite COMPLETA `pytest -q`** (todos los tests del repositorio: `Stage 1` + `v1.2` + `v2.0` + `AST` + `RT1–RT18` + `W1/W2/W3`, redirigiendo si es largo a un log temporal en `reports/overnight/logs/pytest_full.log` y verificando el resumen exacto).
2. Ejecutar `.venv\Scripts\python.exe -m politopus.runners.run_gate3_v2 --dry-run` y confirmar salida limpia con `s2_oos_files_opened_count == 0`.
3. Ejecutar `.venv\Scripts\python.exe scripts/verify_reproducibility.py` y confirmar `100 % PASS`.
4. **Limpieza obligatoria:** borrar `reports/overnight/logs/` (para no versionar logs ruidosos) y reportar al Coordinador el resumen final (`<= 20` líneas).

---

## `W3-C` (`worker-auditor`, solo lectura) — Auditoría Final de la Rama `overnight/v2.0.3-hardening`

### Checklist Estricto contra `AGENTS.md`
1. `git diff --stat stage1-usa-v1.2-complete..HEAD -- politopus/gate3/ politopus/config.py politopus/data_access.py politopus/decision.py politopus/engine_bridge.py politopus/extremes.py politopus/geometry.py politopus/io_utils.py politopus/noise.py politopus/pipeline.py politopus/planes.py politopus/seismograph.py politopus/smoothing.py politopus/spectral.py politopus/surrogates.py politopus/sync.py politopus/wsindy.py docs/DATA_QUALITY_SPEC.md docs/DATA_QUALITY_SPEC_v1.2.sha256 docs/PREREGISTRO_v1.2_USA.json reports/gate3_stage1_usa/` $\to$ **DEBE ESTAR VACÍO (`0` líneas)**.
2. `git diff --stat master..HEAD -- pyproject.toml uv.lock README.md AGENTS.md Manifiesto.md docs/ROADMAP.md etl/ politopus/planes_v2.py politopus/seismograph_v2.py politopus/sync_v2.py politopus/panel_fe_v2.py` $\to$ **DEBE ESTAR VACÍO (`0` líneas)** (salvo excepción P0 explícitamente aprobada y documentada).
3. `Test-Path docs/PREREGISTRO_v2.0_GLOBAL.json` $\to$ **`False`**; `Test-Path reports/gate3_stage2_global` $\to$ **`False`**.
4. Verificar `reports/overnight/logs/` eliminado y `s2_oos_files_opened_count == 0` en todos los reportes nuevos.
5. Publicar dictamen final `CERTIFIED PASS` (o lista exacta de defectos) en `<= 15` líneas en el tablero.

---

## Cierre Definitivo de la Sesión Nocturna (Coordinador)
1. Commitear `W3-A` (`feat(viz): add zero-dependency SVG/HTML publication figures preview kit (W3-A)`).
2. Redactar `reports/overnight/HANDOFF_MORNING.md` siguiendo la plantilla de `MISSION_CONTROL.md` (**estrictamente `<= 150` líneas**, verificando `wc -l` / conteo de líneas en Python).
3. Actualizar casillas finales en `docs/overnight/MISSION_CONTROL.md` y hacer el commit final: `docs(overnight): publish morning handoff and close 3-wave swarm session`.
4. Verificar `git status -s` completamente vacío, terminar todos los workers (`swarm action="kill"` incluyendo `monitor`) y emitir el mensaje de cierre matutino al usuario.
