# HANDOFF MATUTINO — Rama `overnight/v2.0.3-hardening`

- **Baseline:** `master` (`91b3274`, spec turno `6516b20`) -> **HEAD pre-handoff:** `c8cda6e` + este commit de cierre (`9` commits sobre `master`, `8` del turno Swarm)
- **Integridad `AGENTS.md`:** `s2_oos_files_opened_count = 0` | `Stage 1 / v1.2` intacto (`0` bytes diff) | `4` módulos `v2.0` + `gate3_v2/` + `etl/` intactos (`0` bytes diff) | `PREREGISTRO_v2.0_GLOBAL.json = False` | `reports/gate3_stage2_global = False` | `AST = PASS` | `pyproject.toml / uv.lock = sin cambios`
- **Suite final `pytest`:** `148 passed, 0 skipped, 0 failed, 4 warnings en 390.75 s` | `run_gate3_v2 --dry-run = PASS` (`18/18 RT1–RT18`) | `verify_reproducibility.py = PASS`

## 1. Semáforo de Oleadas y Entregables

| ID | Worker | Estado | Commit SHA | Métrica / Resultado Clave |
| :--- | :--- | :---: | :--- | :--- |
| `W1-A` | `worker-compute` | `PASS` | `92bad40` | Fronteras `P5..P8` (`1,000` reps/celda, `2,794.1 s`, `15 passed`): `Q2` `0.922`, `Q4` `0.674`, `Q5` `0.0%` falsa herradura vs `99.8%` OLS. |
| `W1-B` | `worker-qa` | `PASS` | `a580b90` | Radiografía Nivel 1 `47p` (`0` `.npz`/`.parquet` abiertos): `Q1` `32 -> 42/36`, `Q4 4B.1` `47/47` (`1,446` ep.), `Q6` `23 -> 41/31`. |
| `W1-C` | `worker-qa` | `PASS` | `a580b90` | Ensayo E2E `v2.0b_marpor` en `tmp_path` (`11p + USA`): `seal_preregistro_v20(allow_wave_override=False)` + `3A/3B/3C` + `SHA-256` OK (`2 passed`). |
| `W1-D` | `worker-paper` | `PASS` | `0d2d4cf` | `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md` (`212` líneas, `6,003` palabras, `6/6` marcadores `{{STAGE2::Q*_VERDICT}}`). |
| `Ola 1 Gate` | `worker-auditor` | `PASS` | `#14` | `16 passed in 29.88s`, `P2` intacto bit a bit en `oracles/positives_v2.py`, `10/10` archivos UTF-8 `LF`, `0` fugas `S2_OOS`. |
| `W2-A` | `worker-compute` | `PASS` | `c5eecc4` | Barrido `MEAN_SE2` + `tau_1/2` `S1_DEV <= 1995` + `Q6 W` + `N10_v2` (`3,981.7 s`, `4 passed`, `0` alertas espurias en `45` evals `S1_DEV`). |
| `W2-B` | `worker-qa` | `PASS` | `7ddf7bb` | Edge cases `gate3_v2` (`0` crash, `0` `NaN`/`Inf` JSON) + benchmark `47p` (`347.58 s` a `b_base=99`, `RSS = 170.62 MB`). |
| `W2-C` | `worker-qa` | `PASS` | `7ddf7bb` | `scripts/verify_reproducibility.py`: `20` módulos + `6` docs OK, `4-way v2.0.3 = 0` discr., `PYTHONHASHSEED=1 vs 42` idéntico (`de7d30ee...`). |
| `W2-D` | `worker-paper` | `PASS` | `703c91f` | `docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md` (`188` líneas, `4,479` palabras, `W2-A` sincronizado, `0` marcadores pendientes). |
| `Ola 2 Gate` | `worker-auditor` | `PASS` | `#27` | `11 passed in 13.21s`, `verify_reproducibility.py = PASS`, `0` cambios en umbrales calibrados ni módulos congelados. |
| `W3-A` | `worker-viz` | `PASS` | `c8cda6e` | Kit `stdlib` pura (`scripts/figures/`, `6` `.svg` Okabe-Ito + `index.html` offline `180.9 KB`, `0` CDNs, `6 passed in 2.28s`). |
| `W3-B` | `worker-qa` | `PASS` | `#32` | Suite completa `148 passed` (`390.75 s`), `run_gate3_v2 --dry-run = PASS`, `reports/overnight/logs/` eliminado (`False`). |
| `W3-C` | `worker-auditor` | `CERTIFIED PASS` | `#34` | Checklist constitucional completo contra `AGENTS.md`: `33/33` archivos UTF-8 `LF`, `0` diffs prohibidos, `s2_oos_files_opened_count = 0`. |

## 2. Hallazgos Científicos y Técnicos Clave (Solo Cifras Verificadas en Ejecución Real)

- **Potencia positiva (`GSJS` vs `MEAN_SE2`, `1,000` reps/celda) y ventaja frente a *baselines* clásicos (`W1-A`, `W2-A`):**
  - **`Q2` (`sync_v2` vs Kuramoto crudo):** bajo shock común `N7_WDI` (`K=0`), el Kuramoto crudo sufre `FPR = 0.8050` frente a `0.0030` del Triple Escudo WDI; bajo acoplamiento real `P6`, la potencia en `GSJS` alcanza `0.2760` (`K=0.15`), `0.9220` (`K=0.35`) y `0.9980` (`K=0.60`), reteniendo en cota pesimista `MEAN_SE2` `0.2260`, `0.7870` (`Delta = -0.1340` en `K=0.35`) y `0.9690`.
  - **`Q4 Arm 4B.1` (`panel_fe_v2` vs Hazard crudo sin ENP):** bajo `N12_ENP` (`beta_era=0`), el modelo crudo incurre en `FPR = 0.7760` (sesgo `+0.8809`) frente a `FPR = 0.0250` (sesgo `+0.0557`) de `fit_cloglog_panel_fe_enp`; en `P7` (`47p`, `564` episodios competitivos), la potencia neta escala de `0.1810` (`beta=0.25`) a `0.4260` (`beta=0.45`) y `0.6740` (`beta=0.65`).
  - **`Q5` (`Driscoll-Kraay 2 Pasos` vs OLS cuadrático ingenuo):** bajo `N8` espacial-autocorrelacionado, `DK` mantiene `FPR = 0.0420` (`0` violaciones `symmetry_holds is None`) vs `0.1300` en OLS ingenuo; en `P8 symmetric_two_pole`, `DK` confirma Paso 1 al `0.9970` y clasifica `SYMMETRIC` al `0.7980`; en `P8 monopolar_right`, OLS ingenuo fabrica `0.9980` de falsas herraduras simétricas frente a **`0.0000`** en `DK` (`0.9840` `MONOPOLAR_OR_ASYMMETRIC_EROSION`).
  - **`Q6` (`seismograph_v2` vs `Scheffer 1D`):** bajo deriva secular no-crítica `N11`, `seismograph_v2` sostiene `max FPR = 0.0380` (`G13=0.0270`, `G15=0.0380`) frente a `0.0970` (`Perm`) y `0.0600` (`OU1D`) en `Scheffer 1D`.
- **Radiografía *ex-ante* Nivel 1 en los `47` países vírgenes (`W1-B`, `v2.0a_open` -> `v2.0b_marpor`):**
  - `Q1 F1`: `32/47 -> 42/47` techo nominal (`36/47` piso conservador `n >= 10`; `19/47` en malla `G15 n >= 18`).
  - `Q2`: `43/47` países (`3/3` cestas regionales cubiertas). `Q4 4B.1`: `47/47` (`1,446` episodios); `Q4 4B.2 EAD`: `23/47` (`2 ESPECTRAL`, `21 PANEL`).
  - `Q5`: polarización `44/47 -> 46/47`; erosión `F7` `39/47 -> 42/47` (`41/47` piso). `Q6 Tipo A` (`N_pref >= 11`): `23/47` (`1/18 LATAM`) -> `41/47` techo / `31/47` piso.
- **Sensibilidad empírica en `S1_DEV <= 1995` y física de `N10_v2` (`W2-A`, `0` accesos `S2_OOS`):**
  - Barrido `tau_1/2 in {1,2,3,5,8,12} a` (`corr = 0.999992` con stock nativo): en `GBR_MOOD_ANNUAL_S1DEV` (`N=51`, Clase II), `tau_1/2 = 3.0 a` minimiza `|log(T_ODE/T_GLS)| = 0.5705` (vs `1.2393` en `1.0 a` y `0.5892` en `8.0 a`), mientras en Clase I (`EAD`) `8.0 a` preserva `boundary_mass = 0.0`.
  - Ventana `window_obs in {6,8,10,12,16}` en `Q6`: **`0/45` falsas alertas espurias** sobre los tensores `Tipo A` autorizados de `S1_DEV <= 1995` (`min p_comp = 0.0650`); el horizonte máximo en `G15` pasa de `56.13 a` (`W=6`) a `49.50 a` (`W=8`) y `21.30 a` (`W=16`).
  - Mapa `N10_v2` (`G9` anual vs `G13` trimestral, `500` reps/punto): con ZOH puro (`h_0=0, beta_w=0`) `FPR_chir = 0.0260` (`G9`) / `0.0360` (`G13`), pero cuando la luna de miel decae rápido respecto al paso anual (`dt = 1.0 a > tau_h = 0.75 a`), `G9` sube a `0.0480–0.1040` (exceso medio `Delta_G9_G13 = +0.0135`), justificando físicamente `AutoDowngradeTo3B` en `G9`.
- **Benchmark empírico y proyección de `Stage 2` (`W2-B`, `perf_benchmark_47p.json`):**
  - Corrida real `1` hilo (`b_base=99`): `47p` (`191 RC, 41 F1, 863 ep.`) tarda `347.58 s` (`RSS pico = 170.62 MB`, `tracemalloc = 17.59 MB`).
  - Proyección a `b_base=999 / b_max=4,999` con `--workers 4` (`BLAS=1`): **`33.73 min` (5 % esc.) / `54.80 min` (25 % esc.) / `133.84 min` (100 % esc.)**, con **RAM pico proyectada de `0.617 GB`** (`15.383 GB` de margen libre bajo `16 GB`).
- **Artefactos de publicación (`W1-D`, `W2-D`, `W3-A`):**
  - Manuscrito pre-`Stage 2` (`docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`) y apéndice cuantitativo/replicación (`docs/paper/APPENDIX_ORACLES_AND_REPLICATION.md`).
  - Generador sin dependencias `scripts/figures/build_all_figures.py` + `6` figuras `.svg` (`16.7–36.6 KB`) + tablero offline `reports/figures_v2_preview/index.html` (`180.9 KB`).

## 3. Incidencias, Límites o Tareas Diferidas (Sin Maquillaje)

1. **`0` bugs P0 en código productivo:** ni `W1-C` (ensayo E2E `v2.0b_marpor`) ni `W2-B` (casos borde patológicos) requirieron tocar `politopus/gate3_v2/` ni `etl/`.
2. **Límite matemático conservador en `Q6` bajo `P5` sobreamortiguado puro (`Im(lambda) = 0`):** sobre diferencias regresivas sin suavizar `(X_m - X_{m-1})/dt`, `extract_raw_jacobian` estima `(1 - exp(lambda*dt))/dt > 0`, magnitud que decrece cuando `lambda` real pasa de `-0.60` a `-0.06` (`tau_2d < 0`), dejando conservadoramente baja la potencia unilateral derecha en ese régimen específico (`0.0170–0.0350` en `GSJS`, `0.0130–0.0320` en `MEAN_SE2`; `Scheffer 1D` tampoco supera `0.0270–0.1740`), mientras el escudo `N11` garantiza `FPR <= 0.0380`. Conforme a `AGENTS.md`, `seismograph_v2.py` no se modificó; conviene tener presente esta asimetría sobreamortiguada vs. oscilatoria al interpretar nulos en `Q6` o evaluar una extensión `v2.1`.
3. **Cuellos muestrales *ex-ante* documentados (`W1-B`):** en `Q3A ESP–COL`, `MARPOR_CABINET_SUPPLY` exige `>= 10` años electorales `year_ref` idénticos sin interpolación (`~2–5` años comunes esperados `< 10`, por lo que `F2` probablemente devolverá `matched=None` limpio mientras `EAD_DYAD` sí aporta `ESP n=142, COL n=104` en corroboración no-FDR); los `6` países sin cobertura `MARPOR` (`GTM, HND, NIC, PRY, SLV, VEN`) tienen `0/6` en `Q6` y solo `VEN` en `Q1` (`VPARTY n=10`).
4. **Bloqueo externo sin cambios:** `manifesto-project.wzb.eu` continúa pendiente de descarga manual (`MPDataset_MPDS*.csv` en `data/raw/manual/`); el enchufe `v2.0b_marpor` quedó ensayado de extremo a extremo en `W1-C`.

## 4. Checklist Listo para Merge Matutino (Para el Líder Humano)

```powershell
# 1. Revisar historial de commits, diff frente a master y reproducibilidad 1-clic
git log master..overnight/v2.0.3-hardening --oneline
git diff --stat master..overnight/v2.0.3-hardening
.venv\Scripts\python.exe scripts/verify_reproducibility.py
.venv\Scripts\python.exe -m politopus.runners.run_gate3_v2 --dry-run

# 2. Integrar en master (fast-forward) y reciclar carpeta temporal docs/overnight/
git checkout master
git merge --ff-only overnight/v2.0.3-hardening
git rm -r docs/overnight
git commit -m "chore(overnight): remove temporary swarm orchestration docs after merge"
```
