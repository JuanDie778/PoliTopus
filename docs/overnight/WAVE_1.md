# WAVE 1 — Blindaje Estadístico (`GSJS`), Radiografía Ex-Ante `47p`, Ensayo `v2.0b` y Manuscrito Base

> **Duración estimada:** `~2.0 – 2.5 h` · **Reglas globales:** [`AGENTS.md`](../../AGENTS.md) y [`MISSION_CONTROL.md`](MISSION_CONTROL.md).  
> **Workers en paralelo:** `worker-compute` (`--workers 4`), `worker-qa` (`1` hilo), `worker-paper` (`1` hilo). Al cierre: `worker-auditor` (solo lectura) $\to$ Coordinador hace commits atómicos.

---

## `W1-A` (`worker-compute`, `--workers 4`, `BLAS=1`) — Fronteras de Potencia Positiva (`GSJS`, `1,000` reps/celda) + Benchmark Cara a Cara

### Objetivo
Certificar la sensibilidad (potencia positiva) de los 4 módulos analíticos nuevos `v2.0` bajo régimen `GSJS` (`1,000` réplicas/celda con IC 95 % de Wilson y semillas deterministas vía `hashlib.blake2b`) comparando cada estimador `PoliTopus v2.0` **cara a cara** frente a su *baseline* clásico de ciencia política:

1. **`Q6` (`politopus/seismograph_v2.py`) vs. `Scheffer 1D AR(1)`:**
   - Añadir en `oracles/positives_v2.py` el generador **`generate_p5_critical_slowing_down`** (`P5_CRITICAL_SLOWING_DOWN`): SDE 2D con autovalor real derivando suavemente hacia la bifurcación ($\mathrm{Re}(\lambda_{\max}(t)): -0.60 \to -0.06$, `dRe(lambda)/dt > 0`) **superpuesto a una deriva secular de media** (estilo Boettiger & Hastings) para probar que `seismograph_v2` conserva potencia real pese al detrending causal + nulo `N11`.
   - Evaluar 3 niveles de intensidad de aproximación crítica (débil / moderada / fuerte) sobre arquetipos `G13_QUARTERLY_168_BAROMETER` y `G15_PARL_DYNAMIC_24`, comparando potencia de `seismograph_v2` (`p_composite <= 0.05`) vs. *baseline* clásico `Scheffer 1D` (`tau_scheffer_1d` con permutación/OU 1D).
2. **`Q2` (`politopus/sync_v2.py`) vs. Kuramoto Crudo:**
   - Añadir **`generate_p6_kuramoto_wdi_coupled`** (`P6_KURAMOTO_WDI_COUPLED`): panel multi-país (`6` países, malla `G16`) con acoplamiento ideológico de fase real ($K \in \{0.15, 0.35, 0.60\}$) **superpuesto a shocks macroeconómicos globales WDI** (`wdi_cpi_asinh`, `wdi_gdp_growth_pct`, `wdi_unemp_ilo_pct >= 1991`), reportando potencia del Triple Escudo WDI frente a la falsa inflación del Kuramoto crudo bajo `K = 0` (`N7_WDI`) y su retención de potencia bajo `K > 0`.
3. **`Q4 Arm 4B.1` (`politopus/panel_fe_v2.py`) vs. Hazard Crudo sin ENP:**
   - Añadir **`generate_p7_cloglog_era_acceleration`** (`P7_CLOGLOG_ERA_ACCEL`): panel de `47` países (`~564` episodios regulares + filas *caretaker* y pacto `COL`) con aceleración real post-1996 ($\beta_{\mathrm{era,net}} \in \{0.25, 0.45, 0.65\}$) **en presencia de confusión creciente de fragmentación `ENP`**, comparando `fit_cloglog_panel_fe_enp` (neto con ENP + FE) frente al modelo crudo sin ENP (resumen también del contraste FPR bajo `beta_era_net = 0` de `N12_ENP`).
4. **`Q5` (`politopus/panel_fe_v2.py`) vs. OLS Cuadrático Ingenuo:**
   - Añadir **`generate_p8_panel_horseshoe_regimes`** (`P8_PANEL_HORSESHOE_SYMMETRIC_VS_MONOPOLAR`): dos regímenes positivos (`mode="symmetric_two_pole"` y `mode="monopolar_right"`) con correlación espacial y persistencia temporal (`18` países $\times$ `30` años), midiendo: (i) tasa de confirmación en Paso 1 (`Driscoll-Kraay 2 Pasos`) vs. tasa de falsos positivos/clasificación de OLS cuadrático ingenuo sin corrección espacial-HAC, y (ii) tasa de clasificación correcta en Paso 2 (`SYMMETRIC_TWO_POLE_HORSESHOE` vs. `MONOPOLAR_OR_ASYMMETRIC_EROSION`).

### Restricciones y Archivos Propios
- **Preservar intactos:** `p2_thermostat_v2_matrices` y `generate_p2_thermostat_v2_scaled` en `oracles/positives_v2.py`; `oracles/positives.py` (`v1.2`) intacto; **NO sobrescribir** `reports/gate2_v2_0/gate2_v2_0_calibrated_thresholds.json`.
- **AST obligatorio:** cero `politopus`/`pandas`/`pyarrow`/`etl` en `oracles/positives_v2.py`; cero `pandas`/`pyarrow`/`etl`/`.oracle_id` en `politopus/runners/run_gate2_power_v20.py`.
- **Archivos propios:**
  - `oracles/positives_v2.py` (funciones aditivas al final)
  - `politopus/runners/run_gate2_power_v20.py` (soporta `--quick` para smoke test y `--full --replicates 1000 --workers 4`)
  - `reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.json` y `reports/gate2_v2_0/gate2_v2_0_power_and_benchmark.md` (renderizado 100 % desde JSON, LF)
  - `tests/test_gate2_v20_power_frontiers.py`
- **Redirigir stdout largo** a `reports/overnight/logs/compute_w1a.log`.

### Verificación de Salida (`W1-A`)
```powershell
.venv\Scripts\python.exe -m politopus.runners.run_gate2_power_v20 --full --replicates 1000 --workers 4 > reports/overnight/logs/compute_w1a.log 2>&1
.venv\Scripts\pytest.exe tests/test_gate2_v20_power_frontiers.py tests/test_gate2_ast_quarantine.py tests/test_gate2_v20_oracles_and_calibration.py -q
```

---

## `W1-B` (`worker-qa`, `1` hilo) — Radiografía *Ex-Ante* Nivel 1 de Cobertura y Poder en `47` Países

### Objetivo
Construir un auditor de preparación *ex-ante* que proyecte cuántos países de los `47` vírgenes (`PRIMARY_BLIND` `42` + `CONTINUATION_S1_FULL` `5`, excluyendo `USA`) califican por pregunta `Q1–Q6` bajo **`v2.0a_open`** frente a **`v2.0b_marpor`**, detectando cuellos de botella de muestra (`ESPECTRAL` vs `PANEL`, cobertura `Q6` `Tipo A`, intersección `ESP–COL` en `Q3`, y países sin cobertura `MARPOR` `GTM, HND, NIC, PRY, SLV, VEN`).

### Regla de Ceguera Estricta (`0` archivos `.npz` ni parquets `S2_OOS` abiertos)
- Leer **EXCLUSIVAMENTE** metadatos JSON y constantes estáticas:
  - `data/canonical/splits_manifest_v2_0.json`
  - `reports/gate1_audit/v2_0/gate1_v2_0_audit.json`
  - `reports/data_steward/artifacts/audit_gate1_v2_0a_certification.json`
  - `reports/gate3_design/v2_0/gate3_contracts_v2_0.json`
  - `etl.connectors.marpor.MARPOR_COUNTRY_TO_ISO3` y `etl.core.splits` (`WEST_22`, `LATAM_18`, `CEE_8`, `S1_DEV_COUNTRIES`)
- **PROHIBIDO** abrir `.npz` o `.parquet` de `data/canonical/` (incluye `assert s2_oos_files_opened_count == 0` en el script y en el JSON emitido).

### Archivos Propios y Verificación (`W1-B`)
- `scripts/audit_level1_coverage_readiness.py`
- `reports/overnight/level1_coverage_readiness.json` y `reports/overnight/level1_coverage_readiness.md`
```powershell
.venv\Scripts\python.exe scripts/audit_level1_coverage_readiness.py
```

---

## `W1-C` (`worker-qa`, `1` hilo) — Ensayo Integral *End-to-End* `v2.0b_marpor` en `tmp_path`

### Objetivo
Demostrar con un test reproducible en `tmp_path` (cero escritura en `data/` ni `docs/` reales) que el día que llegue `MPDataset_MPDS*.csv`, toda la cadena `v2.0b_marpor` corre sin errores de extremo a extremo:
1. Generar un CSV sintético `MPDataset_MPDS2025a_rehearsal.csv` realista multi-país (`WEST`: `GBR, ESP, DEU, SWE, FRA`; `LATAM`: `COL, CRI, CHL, URY`; `CEE`: `POL, CZE`, incluyendo columnas `per*` para `RILE` + `GALTAN`, `edate`, `date`, `party`, `pervote`, `presvote`, `absseat`, `totseats`, `total`).
2. Ejecutar en un repositorio sandbox bajo `tmp_path` (enlazando/copiando insumos abiertos mínimos necesarios sin leer valores `S2_OOS` reales) el flujo: ingesta `MARPOR` (`MARPOR_CABINET_SUPPLY`, `PARTY_POLES_MARPOR`) + auto-ensamblaje `GARZIA_AFFECT_ELECTION` `3ch` `Tipo A` + `cabinet_episodes` (verificando `0` filas `parlgov_family_pre1975_offline_fallback` en gabinetes cubiertos por `MARPOR`) + `splits_manifest_v2_0.json` con `wave == "v2.0b_marpor"`.
3. Ejecutar `seal_preregistro_v20(..., allow_wave_override=False)` sobre el sandbox (debe sellar sin override), verificar `verify_preregistro_v20_seal`, y ejecutar `execute_chamber_3a_v2`, `execute_chamber_3b_v2` y `compile_stage2_global_report` (con `b_base=49, b_max=99` para rapidez), verificando que `MARPOR_CABINET_SUPPLY` entra como reloj primario `F1`, `COL_ELECTORAL_COMPETITION` queda fuera de `F1`, `EAD` entra en `Q4 Arm 4B.2` y queda bloqueado en `Q6`, `USA` no contamina el FDR, y el informe final se compila con `SHA-256` válido.
- *Nota:* si el ensayo detecta un bug P0 genuino en código productivo, **NO lo edites sin avisar al Coordinador**; documenta el hallazgo con precisión para su resolución controlada.

### Archivos Propios y Verificación (`W1-C`)
- `tests/test_v20b_marpor_e2e_rehearsal.py`
```powershell
.venv\Scripts\pytest.exe tests/test_v20b_marpor_e2e_rehearsal.py -v
```

---

## `W1-D` (`worker-paper`, `1` hilo) — Borrador del Manuscrito Académico Pre-`Stage 2`

### Objetivo
Redactar un manuscrito científico serio y listo para pulir tras `Stage 2` en `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`, basado **exclusivamente** en fuentes verificadas del repositorio (`Manifiesto.md`, `docs/DATA_QUALITY_SPEC_v2.0.md`, `reports/gate3_stage1_usa/INFORME_STAGE1_USA.md`, `reports/data_steward/AUDIT_ECOSYSTEM_FOR_V2_0.md`, `reports/gate2_v2_0/GATE2_V2_0_CALIBRATION_REPORT.md` y `reports/gate3_design/v2_0/PLIEGO_GATE3_V2_0_GLOBAL.md`).

### Estructura Obligatoria
1. **Resumen y Contribuciones** (separación piloto EE. UU. / contraste ciego 47 países, paridad homogénea, sismógrafo causal `Tipo A`, escudos `WDI`/`ENP`/`N11`).
2. **Marco Teórico (`v1.0 → v2.0`):** los 3 regímenes dinámicos en competencia (termostato amortiguado, calcificación–rotación, equilibrios puntuados / erosión institucional) y las 6 preguntas `Q1–Q6` bajo criterio de oro.
3. **Arquitectura de Datos, Causalidad y Cuarentena (`Gate 1` + `Gate 2 v2.0`):** `Tipo A` vs `Tipo B` (*dyad-ratios* e `IRT`), signo dinámico $\tanh(R_{\mathrm{cab}}/25)$, Anti-Tony-Blair, `N10_v2 AutoDowngradeTo3B` y doble vida media $\tau_{1/2} = 8.0\text{ a} / 3.0\text{ a}$.
4. **Resultados Empíricos de `Stage 1: USA Pilot` (`1828–2026`, sellados):** veredictos confirmatorios `3A` (`REFUTADA` en `Q1/Q4/Q5`, `0/9` `H1d`) vs. señales emergentes `3B` (`F2b`, `F7 2025 z=-7.79`, `F3b`, `F10b`, `3B.6 W-F8-PARITY` salto `23×`), citando exactamente las cifras verificadas de `INFORME_STAGE1_USA.md` (cero cifras inventadas).
5. **Sección `Stage 2 Global (47 Países Vírgenes)` con marcadores estructurados `{{STAGE2::Q1_VERDICT}}`..`{{STAGE2::Q6_VERDICT}}`** y tabla vacía lista para rellenarse el día del disparo único.

### Archivos Propios (`W1-D`)
- `docs/paper/MANUSCRIPT_DRAFT_PRE_STAGE2.md`

---

## Cierre Obligatorio de Ola 1 (`worker-auditor` $\to$ Coordinador)
1. `worker-auditor` ejecuta `git status -s`, `git diff --stat master..HEAD`, `pytest tests/test_gate2_ast_quarantine.py tests/test_gate2_v20_power_frontiers.py tests/test_v20b_marpor_e2e_rehearsal.py -q`, verifica `0` cambios en módulos congelados `v1.2` / `v2.0` / `pyproject.toml` / `README.md` / `AGENTS.md`, `PREREGISTRO_v2.0_GLOBAL.json == False` y `s2_oos_files_opened_count == 0`.
2. Con `PASS` de `worker-auditor`, el Coordinador hace commits atómicos (sin incluir `reports/overnight/logs/`):
   - `feat(gate2-v2.0): add positive power frontiers and classic baselines benchmark (W1-A)`
   - `test(v2.0): add ex-ante 47-country Level-1 readiness audit and v2.0b MARPOR E2E rehearsal (W1-B, W1-C)`
   - `docs(paper): draft pre-Stage 2 academic manuscript with sealed Stage 1 USA results (W1-D)`
3. Actualizar tabla de Ola 1 en `MISSION_CONTROL.md` y lanzar Ola 2.
