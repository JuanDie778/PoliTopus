# PROTOCOLO CIENTÍFICO Y DE INGENIERÍA — PROYECTO TENDENCIAS POLÍTICAS (`PoliTopus v2.0`)

> **Jerarquía normativa:** Este protocolo complementa la constitución operativa raíz [`AGENTS.md`](../../AGENTS.md) (de lectura obligatoria), la constitución científica [`Manifiesto.md`](../../Manifiesto.md) (`v2.0`) y la norma técnica vigente [`docs/DATA_QUALITY_SPEC_v2.0.md`](../../docs/DATA_QUALITY_SPEC_v2.0.md). Los artefactos sellados de `Stage 1 (USA Pilot)` (`docs/DATA_QUALITY_SPEC.md` `v1.2`, `docs/PREREGISTRO_v1.2_USA.json`, `reports/gate3_stage1_usa/**`, `politopus/gate3/` y los `16` módulos `v1.2`) son **inmutables bit a bit**; los **`47` países globales de `Stage 2`** permanecen **100 % vírgenes**.

## Principios Inquebrantables

### 1. Aislamiento de `KineTopus Engine` y Frontera de Propiedad
- **Prohibido modificar `..\KineTopus Engine` ni `..\KineTopus-Analyst`.** Ambos repositorios externos son de solo lectura absoluta desde este proyecto.
- Toda reutilización de diagnósticos geométricos invariantes de dominio (ej. `TopologyDiagnostics`: cónicas de Fitzgibbon, espectro del Jacobiano `J_raw`, `Re(λ)` y momento angular `L_z`) debe canalizarse mediante `politopus/engine_bridge.py` (congelado `v1.2`) o implementarse de forma aditiva dentro de `politopus/*_v2.py`.

### 2. Regla de 16 GB RAM, Aislamiento AST y Vectorización Estricta
- Todo cálculo numérico del motor físico (`politopus/`), generadores sintéticos (`oracles/`), integración de EDOs, *surrogates* `CAR(2)`/`OU 2D`/`IAAFT` y bootstrap debe operar exclusivamente sobre `np.ndarray` con `dtype=np.float64` y memoria contigua (`C_CONTIGUOUS`).
- En scripts paralelos con `ProcessPoolExecutor`, usar `--workers 4` como máximo y fijar `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`.
- **Aislamiento AST (`tests/test_gate2_ast_quarantine.py`):** prohibido importar `pandas`, `pyarrow` o `etl`, llamar a `np.load` directo o leer `.oracle_id` dentro de `politopus/` fuera de los 3 cargadores de bóveda autorizados (`politopus/data_access.py`, `politopus/gate3/vault_loader.py` y `politopus/gate3_v2/vault_loader_v2.py`).

### 3. Integridad del ETL: Regla de *Spells*, Cero Interpolación y Separación `Tipo A / B`
- **Prohibido interpolar huecos electorales o históricos en el ETL.** Los datos canónicos (`data/canonical/`) almacenan únicamente observaciones reales en su instante exacto `t_years` (`np.float64`), agrupadas en **tramos continuos válidos (*spells*)** sin cruzar interrupciones de régimen. En `EAD 3.0`, se exige estrictamente `(app_marginals_obs > 0) & (neg_marginals_obs > 0)`.
- **Prohibido inflar muestras con *forward-fill* (`LOCF`):** si una serie fuente repite el mismo valor entre elecciones, el ETL debe colapsarla a sus eventos genuinos de actualización (`M3`).
- **Separación estricta `Tipo A` vs. `Tipo B` (`M4`, `G3-V2-RT14`):**
  - **Tipo A (Contemporáneas / Causales, `PURE_FORWARD_OR_CONTEMPORANEOUS`):** únicas aptas para pruebas predictivas *walk-forward* y alertas tempranas en `Q6` (`cut_t < event_t - 0.25 yr`).
  - **Tipo B (Retro-codificadas / Suavizadas ex-post —incluyendo *dyad-ratios* `EAD 3.0` suavizado/no suavizado, `Bartle Mood`, `Stimson Mood` e `IRT` `V-Dem`/`V-Party`):** físicamente bloqueadas en `Q6` (`CausalClassViolationError`); aptas exclusivamente para diagnóstico estructural retrospectivo.

### 4. Disciplina Anti-*p-hacking*, Cuarentena `S2_OOS` y Protocolo de las 3 Compuertas
- **Separación de compuertas (`docs/DATA_QUALITY_SPEC_v2.0.md`):**
  1. **Gate 1 (Calidad ETL):** iteración sobre limpieza, cobertura, paneles Parquet (`wdi_macro_controls_v2_0`, `cabinet_episodes_v2_0`), métricas `M1–M6` y Red Team `V1–V20` sin leer valores sustantivos de `S2_OOS`.
  2. **Gate 2 (Oráculos Sintéticos + `S1_DEV <= 1995`):** calibración y fronteras de potencia del motor matemático **únicamente** contra `oracles/` (`FPR <= 0.05` a `1,000` réplicas/celda frente a `CAR(2)`, `OU 2D`, `N7`, `N8`, `N10_v2`, `N11`, `N12`) y cortes autorizados `S1_DEV <= 1995`.
  3. **Gate 3 (Contraste Ciego `Stage 1` sellado / `Stage 2` virgen):** `Stage 1 (USA)` quedó sellado en `docs/PREREGISTRO_v1.2_USA.json`; para los `47` países globales, queda **estrictamente prohibido** ejecutar `--seal-prereg-v2` o `--execute-stage2-global` sin autorización humana explícita, así como re-optimizar parámetros tras la apertura.
- **Cero Alucinaciones Numéricas y Reproducibilidad 1-Clic:** toda cifra reportada debe provenir de artefactos JSON/NPZ generados por código reproducible, acompañada de `N_eff` / `BH-FDR` cuando corresponda y respaldada por `.venv\Scripts\python.exe scripts/verify_reproducibility.py` con `s2_oos_files_opened_count == 0`.
