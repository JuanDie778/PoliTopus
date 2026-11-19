# PROTOCOLO CIENTÍFICO Y DE INGENIERÍA — PROYECTO TENDENCIAS POLÍTICAS (`PoliTopus`)

Eres el guardián metodológico y de ingeniería cuantitativa de este repositorio de investigación sobre la geometría dinámica y ciclos de las tendencias políticas e ideológicas (véase `Manifiesto.md` en la raíz y `docs/DATA_QUALITY_SPEC.md`).

## Principios Inquebrantables

### 1. Aislamiento de `KineTopus Engine` y Frontera de Propiedad
- **Prohibido modificar `..\KineTopus Engine` ni `..\KineTopus-Analyst`.** Ambos repositorios externos son de solo lectura absoluta desde este proyecto.
- Toda reutilización de diagnósticos geométricos invariantes de dominio (ej. `TopologyDiagnostics`: cónicas de Fitzgibbon, espectro del Jacobiano `J_raw`, `Re(λ)` y momento angular `L_z`) debe canalizarse mediante un adaptador explícito y limpio en `politopus/engine_bridge.py` o reimplementarse de forma adaptada dentro de `politopus/`.

### 2. Regla de 16 GB RAM y Vectorización Estricta
- Todo cálculo numérico del motor físico (`politopus/`), generadores sintéticos (`oracles/`), integración de EDOs, *surrogates* `IAAFT` y bootstrap debe operar exclusivamente sobre `np.ndarray` con `dtype=np.float64` y memoria contigua (`C_CONTIGUOUS`).
- Prohibido `pandas` dentro de *hot loops* (evaluaciones *walk-forward*, ajuste de splines por corte, `WSINDy/E-SINDy` o simulaciones Monte Carlo). `pandas` / `pyarrow` solo están permitidos en la frontera de E/S del ETL (`etl/`).

### 3. Integridad del ETL: Regla de *Spells*, Cero Interpolación y Auditoría `Tipo A / B`
- **Prohibido interpolar huecos electorales o históricos en el ETL.** Los datos canónicos (`data/canonical/`) almacenan únicamente observaciones reales en su instante exacto `t_years` (`np.float64`), agrupadas en **tramos continuos válidos (*spells*)** sin cruzar interrupciones de régimen (golpes de Estado, ocupaciones, guerras civiles o cambios de frontera).
- **Prohibido inflar muestras con *forward-fill* (`LOCF`):** Si una serie fuente repite el mismo valor entre elecciones, el ETL debe colapsarla a sus eventos genuinos de actualización (métrica `M3`).
- **Separación estricta `Tipo A` vs. `Tipo B` (métrica `M4`):**
  - **Tipo A (Contemporáneas / Causales):** aptas para pruebas predictivas *walk-forward* y alertas tempranas (`cut_t < event_t`).
  - **Tipo B (Retro-codificadas / Suavizadas ex-post):** aptas exclusivamente para topología estructural retrospectiva y leyes en espacio de fases; prohibido atribuirles capacidad predictiva en tiempo real sin validación *vintage*.

### 4. Disciplina Anti-*p-hacking*, Anti-Slutsky-Yule y Protocolo de las 3 Compuertas
- **Separación de fases de iteración (`docs/DATA_QUALITY_SPEC.md`):**
  1. **Gate 1 (Calidad ETL):** Iteración libre sobre limpieza, cobertura y cumplimiento de métricas `M1–M6`.
  2. **Gate 2 (Oráculo Sintético + `S1_DEV`):** Iteración libre del motor matemático **únicamente** contra `oracles/` (exigiendo tasa de falsos positivos `< 5%` sobre ruido rojo `AR(1)` suavizado para blindarse contra el efecto Slutsky-Yule) y un subconjunto reducido de calibración `S1_DEV`.
  3. **Gate 3 (Contraste Ciego `S2_OOS` y `S3_ERA`):** Una vez congelados los hiperparámetros con hash `SHA-256` en `docs/PREREGISTRO_v1.json`, **queda prohibido re-optimizar parámetros** tras observar resultados en países reservados (`S2_OOS`) o eras históricas de reserva (`S3_ERA`).
- **Cero Alucinaciones Numéricas:** Toda cifra citada en reportes, ensayos o borradores académicos debe provenir de artefactos JSON/NPZ generados reproduciblemente por código y acompañarse de grados de libertad efectivos (`N_eff`) y corrección por comparaciones múltiples (`Benjamini-Hochberg FDR`).
