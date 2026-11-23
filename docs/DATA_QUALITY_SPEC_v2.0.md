# Especificación de Calidad de Datos, Causalidad y Compuertas Experimentales (`v2.0` — `Stage 2 Global`)

> **Estado:** Especificación normativa **activa para `Stage 2 Global` (`v2.0.3`)**, publicada aditivamente junto a `docs/DATA_QUALITY_SPEC.md` (`v1.2`, preservada bit a bit junto a `docs/DATA_QUALITY_SPEC_v1.2.sha256` y archivada en `docs/spec_history/DATA_QUALITY_SPEC_v1.2.md` para mantener intacta la verificación criptográfica del sello `Stage 1 USA` `docs/PREREGISTRO_v1.2_USA.json`).  
> **Marco constitucional:** `Manifiesto.md` (`v2.0`, arquitectura `Q1–Q6`), `reports/data_steward/PLIEGO_GATE1_V2_0_GLOBAL.md`, `reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json` (`contract_version = "v2.0.3"`) y `reports/gate3_design/v2_0/gate3_contracts_v2_0.json` (`schema_version = "gate3_contracts_v2.0.3"`).  
> **Principio de aditividad e inmutabilidad `v1.2b`:** Ninguna regla `v2.0` modifica los `375` tensores `.npz` ni los `16` módulos congelados `v1.2` de `Stage 1 (USA Pilot)` (`tag: stage1-usa-v1.2-complete`, commit `adbf587`). Toda extensión opera sobre `splits_manifest_v2_0.json`, los `4` módulos aditivos de motor (`planes_v2.py`, `seismograph_v2.py`, `sync_v2.py`, `panel_fe_v2.py`) y `politopus/gate3_v2/`.

---

## 1. Continuidad Normativa respecto a `v1.2` y Alcance de `v2.0`

`DATA_QUALITY_SPEC_v2.0` hereda íntegramente las 6 métricas cuantitativas **`M1–M6`** (`ESPECTRAL` vs `PANEL`, límites de brecha `Gap_Limit`, pureza observacional `M3` + exención `deterministic_counter`, semántica `M5` `sampling_error` / `gsjs_temporal` / `irt_level_se_only` / `exact_count`, Bretherton `N_eff >= 2.0`, compresión de frontera `M6` con `bounds = None` en índices latentes no acotados como `v2x_horacc`), la regla compuesta democrática **`RC` (`v2x_regime >= 1 & v2x_polyarchy >= 0.25`)** y la sensibilidad **`R2`**, así como el universo de **`48` países** (`WEST_22`, `LATAM_18`, `CEE_8`) definidos en `docs/DATA_QUALITY_SPEC.md` (`v1.2`).

Sobre esa base inmutable, `v2.0` introduce **siete reformas normativas obligatorias** derivadas de la auditoría empírica post-`Stage 1` (`AUDIT_ECOSYSTEM_FOR_V2_0.md`):

1. **Paridad partidista homogénea obligatoria en planos conjugados (`ParityMismatchError`)** y candado duro **`N10_ZOH_ALTERNATION_INDEPENDENT` (`v2.0`)** con degradación automática `AutoDowngradeTo3B`.
2. **Clasificación causal estricta de *dyad-ratios* (`EAD 3.0`, `Bartle British Policy Mood`, `Stimson`) como `Tipo B`**, físicamente bloqueados en `Q6` (`CausalClassViolationError`), junto con el filtro duro anti-interpolación en `EAD 3.0`.
3. **Signo ideológico dinámico continuo $I_{\mathrm{bloc}}(t) = \tanh(R_{\mathrm{cab}}(t)/25.0)$ y cascada causal `resolve_dynamic_bloc_sign()`** (Regla Anti-Tony-Blair ampliada a Colombia `1958–1974` y Reino Unido `<= 1944`).
4. **Relegación de `VDEM_IDEOL` (mesetas IRT)** a último respaldo en `Q1/Q2/Q5`, sustituido por oferta programática dinámica (`MARPOR_CABINET_SUPPLY`, `PARTY_POLES_MARPOR`), afecto ciudadano (`GARZIA_AFFECT_ELECTION`), aprobación ejecutiva (`EAD_DYAD_APPROVAL_QUARTERLY` / `EXEC_APPROVAL_QUARTERLY`) y erosión institucional universal `F7` (`INST_EROSION_ANNUAL`, `48/48`).
5. **Dos paneles auxiliares canónicos en Parquet (`data/canonical/panels/`)** con espejos cuarentenados `s1_dev/` (`1945–1995`): `cabinet_episodes_v2_0.parquet` (`Q4 Arm 4B.1`) y `wdi_macro_controls_v2_0.parquet` (`Q2` Triple Escudo anti-`N7`, con transformación hiperinflacionaria `wdi_cpi_asinh` y prohibición absoluta de concatenar desempleo OIT `< 1991`).
6. **Gobernanza anti-dilución `BH-FDR` (`<= 1` reloj primario por país virgen en `F1`) y segregación física de `USA`** (`stage2_role = "BENCHMARK_CALIBRADO_POST_STAGE1"`, `0` entradas en pools `Stage 2`).
7. **Batería Red Team ampliada a `20` vectores en `Gate 1` (`V1–V15` + `V16–V20`) y `18` vectores en `Gate 3 v2.0` (`G3-V2-RT1..RT18`)**, más separación limpia de olas **`v2.0a_open` → `v2.0b_marpor`** con bloqueo de sellado (`PreregWaveNotReadyError`).

---

## 2. Reglas de Causalidad (`Tipo A` / `Tipo B`) y Blindaje Anti-*Look-Ahead* (`Q6`)

### 2.1 Prohibición Causal de *Dyad-Ratios* e `IRT` en `Q6`
Todo algoritmo de estimación latente en muestra completa $[t_0, T]$ —incluyendo las salidas **suavizadas y no suavizadas** del algoritmo *dyad-ratios* de Stimson (`EAD 3.0 Approval_Smoothed` y `Approval_Not_Smoothed`, `Bartle mood180_u`, `Stimson Mood`) y los modelos `IRT` bayesianos (`V-Dem`, `V-Party`)— incorpora una pasada *backward* sobre datos futuros ($\mathcal{F}_T$-medible). En consecuencia:

- **Regla constitucional:** solo las series con `causal_class == "A"`, todos sus canales en `"A"`, `wsindy_derivative_allowed == (True, True)` y **`smoothing_causality == "PURE_FORWARD_OR_CONTEMPORANEOUS"`** pueden ingresar al sismógrafo causal *walk-forward* **`Q6`** (`politopus/seismograph_v2.py`).
- Cualquier intento de pasar `EAD_DYAD_APPROVAL_QUARTERLY`, `GBR_POLICY_MOOD_ANNUAL`, `INST_EROSION_ANNUAL`, `VDEM_*` o `VPARTY_*` a `Q6` lanza **`CausalClassViolationError`** (`G3-V2-RT14`).
- Dentro de `Q6`, toda estimación de tendencia utiliza **detrending OLS lineal estrictamente intra-ventana** $W_k = [t_{s_k}, t_{k-1}]$ con margen pre-quiebre `lead_safety_margin_yr = 0.25` años y nulo compuesto anti-deriva secular **`p_composite = max(p_OU2D, p_N11_secular_drift)`** (`Boettiger & Hastings 2012`, certificado en `Gate 2 v2.0` con `max_fpr_q6 = 0.0400 <= 0.05` sobre `1,000` réplicas/celda).

### 2.2 Reglas Específicas de `EAD 3.0` (`EAD_DYAD_APPROVAL_QUARTERLY`, `v2.0.3`)
Dado que el paquete distribuible de **Executive Approval Database v3.0** (`EAD 3.0 Quarterly_11282023.csv`, Codebook p. 1 y p. 18) contiene exclusivamente salidas *dyad-ratios* `WCALC` e incluye trimestres imputados sin encuestas:

1. **Filtro duro anti-interpolación (`V17`):** `etl/connectors/ead_approval.py` **DEBE descartar estrictamente toda fila con `app_marginals_obs <= 0` o `neg_marginals_obs <= 0`** (`1,481` filas imputadas eliminadas de `6,199` en `UNIVERSE_48`; `0` trimestres imputados retenidos).
2. **Desambiguación determinista semipresidencial (`1` serie por país, prohibido mezclar cargos):** `FRA -> France_Pres`, `POL -> Poland_Exec`, `PRT -> Portugal_Exec`, `CZE -> Czech Republic_Exec`, `FIN -> Finland_Exec`.
3. **Esquema canónico de `5` canales (`Tipo B`, `q6_eligible = False`, `f1_prohibited = True`):**
   - `ch0`: `signed_ead_unsmoothed_qtr` = $I_{\mathrm{bloc}}(t)\cdot(\mathrm{Approval\_Not\_Smoothed} - \mathrm{Disapproval\_Not\_Smoothed})$ (`ODD`, `B`) — **plano primario de corroboración `Q1/Q3`** (`v2_ead_dyad_unsmoothed_vs_stock_d8yr`).
   - `ch1`: `raw_net_ead_unsmoothed_qtr` = $\mathrm{Approval\_Not\_Smoothed} - \mathrm{Disapproval\_Not\_Smoothed} \in [-100, +100]$ (`EVEN`, `B`) — habilitado junto a `ch3` en **`Q4 Arm 4B.2`** (`4B.2a` desgaste intra-mandato + `4B.2b` compresión $\Delta\mathrm{IQR}$).
   - `ch2`: `exec_exp_stock_qtr_d8yr` (`ODD`, $\tau_{1/2} = 8.0\text{ a}$, clase `A/B` heredada de la fuente de $I_{\mathrm{bloc}}$).
   - `ch3`: `exec_unsigned_tenure_qtr_sawtooth` (`UNSIGNED_INDEX`, `A`, `>= 0`, `deterministic_counter = True`, `wsindy_derivative_allowed = False`).
   - `ch4`: `signed_ead_smoothed_qtr` (`ODD`, `B`) — **sensibilidad suavizada únicamente** (`v2_ead_dyad_smoothed_vs_stock_d8yr`).

---

## 3. Signo Ideológico Dinámico $I_{\mathrm{bloc}}(t)$ y Regla Anti-Tony-Blair Ampliada

### 3.1 Cascada Causal `resolve_dynamic_bloc_sign()` (`etl/core/bloc_sign.py`)
Para firmar aprobaciones y calcular stocks ejecutivos ZOH $\dot{D}_\tau(t) = -\frac{\ln 2}{\tau_{1/2}}(D_\tau(t) - I_{\mathrm{bloc}}(t))$ sin recurrir jamás a `ParlGov left_right` estático:

0. **Guardas duras Anti-Tony-Blair (prevalecen sobre cualquier fuente):**
   - **Colombia — Frente Nacional (`1958-08-07` a `1974-08-07`):** `bloc_sign = None`, `ideology_kind = "none"`. En `cabinet_episodes_v2_0.parquet`, las rotaciones constitucionales pactadas (`1962, 1966, 1970`) llevan `constitutional_pact_turnover = True` y se excluyen de `Q4 Arm 4B.1`. En `COL_ELECTORAL_COMPETITION`, `ideology_kind = "none"`.
   - **Reino Unido — Pre-1945 (`GBR <= 1944`):** `bloc_sign = None`, `ideology_kind = "none"` (corte automático de *spell* por brecha bélica `1935–1945`).
   - **Estados Unidos — Pre-1933 (`USA <= 1932`):** preservado de `v1.2`.
1. **Prioridad 1 (`Tipo A`, objetivo definitivo `v2.0b_marpor`):** `MARPOR` continuo sobre el manifiesto más reciente con $0 \le t - t_e \le 6.0\text{ años}$:
   $$I_{\mathrm{bloc}}(t) = \tanh\!\left(\frac{R_{\mathrm{cab}}(t_e \le t)}{25.0}\right) \in (-1, +1)$$
   Cualquier intento de enlazar un manifiesto futuro ($t_e > t$) lanza **`LookAheadViolationError`** (`V16`). En gabinetes `ParlGov`, el cruce `ParlGov × PartyFacts × MARPOR` exige cobertura $\ge 70\%$ de escaños del gabinete.
2. **Prioridad 2 (`Tipo A`):** `DPI2023.csv` `execrlc ∈ {-1.0, 0.0, +1.0}` (`1975–2023`, `48/48` países).
3. **Prioridad 3 (`Tipo B`):** `V-Party` dinámico por elección $\tanh(\mathrm{v2pariglef}_{\mathrm{cab}}(t_e \le t)/1.5)$ usando `v2pagovsup`, degradando `channel_causal_class` a `"B"`.
4. **Respaldo temporal `v2.0a_open` (`1945–1974` exclusivamente):** mientras `MARPOR` esté offline, `parlgov_family_pre1975_offline_fallback` (familia partidista ponderada — nunca la columna `left_right` — estrictamente acotada a `1945–1974` y etiquetada `Tipo B`) cubre la ventana previa a `DPI`/`V-Party`, y queda **reemplazado al `100%` por Prioridad 1 (`marpor_rile`, `Tipo A`)** al depositar `MPDataset_MPDS*.csv`.

### 3.2 Paridad Homogénea y Calibración Dual de $\tau_{1/2}$ (`Gate 2 v2.0`)
- **Regla de paridad (`R-G2-V2-5`, `politopus/planes_v2.py`):** todo plano con `pair_mode == "conjugate_2d"` exige `channel_parities == ("ODD", "ODD")`. Cualquier combinación `("EVEN", "ODD")` o `("ODD", "EVEN")` lanza **`ParityMismatchError`**; cualquier inclusión de un canal `deterministic_counter == True` o `wsindy_derivative_allowed == False` lanza **`DerivativeGuardError`**.
- **Calibración $\tau_{1/2}$ certificada en `S1_DEV <= 1995` (`USA + GBR N=51`, `R-G2-V2-3`):**
  - **Clase I** (aprobación instantánea firmada $\times$ stock lento): **`tau_half_yr = 8.0`** años.
  - **Clase II** (*Policy Mood* acumulado $\times$ stock rápido / oferta directa): **`tau_half_yr = 3.0`** años (`d3yr` minimiza $|\log(T_{\mathrm{ODE}}/T_{\mathrm{GLS}})|$ en `GBR_POLICY_MOOD_ANNUAL_S1DEV` sin anti-fase).
- **Candado `N10_v2` y `AutoDowngradeTo3B` (`R-G2-V2-1`):** certificado a `1,000` réplicas/celda (`44ee564`): `max_fpr_cycle = 0.0170`, `max_fpr_chirality = 0.0520` (`G9_ANNUAL_44`; `G10–G14` trimestrales `<= 0.0440`) $\to$ **`signed_approval_promoted_to_3a = False`**. `MARPOR_CABINET_SUPPLY` queda como reloj primario único `F1` de Cámara `3A`; `EXEC_APPROVAL_QUARTERLY` y `EAD_DYAD_APPROVAL_QUARTERLY` se enrutan a Cámara `3B.6` / corroboración secundaria.

---

## 4. Registro Convergido de las 9 Familias Canónicas `v2.0.3` y 2 Paneles Parquet

*(Convergencia `4-way` verificada al `100%` con `0` discrepancias entre `Auditor`, `Gate 3`, `etl/core/registry_v2.py` y `politopus/planes_v2.py` — `plane_registry_v20_sha256 = fc253ff78bd9daaf…`)*

### 4.1 Las 9 Familias de Tensores `.npz` (`v2.0.3`)

| Familia `v2.0.3` | Reloj | Canales (`D`) | Clase Causal | `smoothing_causality` | `f1_prohibited` | `q6_eligible` | Ola de Activación |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: |
| `MARPOR_CABINET_SUPPLY` | `electoral` | `5` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | **`False`** *(F1 primario)* | **`True`** | `v2.0b_marpor` |
| `PARTY_POLES_MARPOR` | `electoral` | `6` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `True` | **`True`** | `v2.0b_marpor` |
| `GARZIA_AFFECT_ELECTION` | `electoral` | `3` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `True` | **`True`** | *Staging* en `v2.0a` $\to$ `3ch` en `v2.0b` |
| `INST_EROSION_ANNUAL` (`F7`) | `annual` | `2` | `B` | `FULL_SAMPLE_IRT_RETROSPECTIVE` | `True` | `False` | **Activa (`v2.0a`)** |
| `EXEC_APPROVAL_QUARTERLY` | `quarterly` | `4` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `True` *(AutoDowngrade 3B)* | **`True`** | Solo fuentes crudas fechadas |
| `EAD_DYAD_APPROVAL_QUARTERLY` | `quarterly` | `5` | `B` | `BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD` | `True` | `False` | **Activa (`v2.0a`)** |
| `ESP_CIS_SYMPATHY_QUARTERLY` | `quarterly` | `3` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `True` | **`True`** | `OPTIONAL_DEFERRED` |
| `COL_ELECTORAL_COMPETITION` | `electoral` | `2` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `True` *(`Q3/Q4/Q6`)* | **`True`** | **Activa (`v2.0a`)** |
| `GBR_POLICY_MOOD_ANNUAL` | `annual` | `3` | `B` | `BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS` | `True` | `False` | **Activa (`v2.0a`)** |

*(En `v2.0a_open` operan además `VPARTY_CABINET_SUPPLY` y `VPARTY_POLES` como respaldos `Tipo B` explícitos, `q6_eligible = False`, relegados a corroboración cuando se active `v2.0b_marpor`.)*

### 4.2 Dos Paneles Auxiliares Parquet (`data/canonical/panels/` + espejos `s1_dev/`)
1. **`wdi_macro_controls_v2_0.parquet`** (`Tipo A`, `48` países, `1960–2025`, `2,978` filas; espejo `s1_dev/`: `216` filas `1960–1995`):
   - Columnas obligatorias: `country_iso3, year_ref, wdi_gdp_growth_pct, wdi_cpi_inflation_pct, wdi_cpi_asinh, wdi_unemp_ilo_pct, wdi_unemp_nat_pct, global_mean_cpi_asinh, global_mean_gdp_growth_pct`.
   - **Transformación hiperinflacionaria:** `wdi_cpi_asinh = asinh(wdi_cpi_inflation_pct / 10.0)`.
   - **Higiene de desempleo (`V17`, `G3-V2-RT15`, `UnempRegimeConcatenationError`):** `wdi_unemp_ilo_pct` (`SL.UEM.TOTL.ZS`, OIT) **debe tener `0` no-nulos en `year_ref < 1991`**; queda prohibido concatenarla silenciosamente con `wdi_unemp_nat_pct` (`SL.UEM.TOTL.NE.ZS`).
2. **`cabinet_episodes_v2_0.parquet`** (`Tipo A`, `48` países, `1,574` episodios = `1,347` `ParlGov` + `227` `DPI`; espejo `s1_dev/`: `93` episodios `1945–1995`):
   - Incluye `episode_id`, `source_kind ∈ {"PARLGOV", "DPI"}`, `episode_duration_yr`, `turnover_or_termination_event`, `era_post1996_flag`, `enp_parliament_seats`, `minority_cabinet_flag`, `coalition_cabinet_flag`, `cabinet_ideology_bloc_sign`, `caretaker_flag` (`116` filas) y `constitutional_pact_turnover` (`3` filas `COL 1962/1966/1970`).
   - **Filtro competitivo obligatorio en `Q4 Arm 4B.1` (`ConstructValidityViolationError`):** `caretaker_flag == False AND constitutional_pact_turnover == False AND country_iso3 != "USA"`.

---

## 5. Cuarentena, Segregación de `USA` y Red Team (`V16–V20` + `G3-V2-RT1..RT18`)

- **Segregación de `USA` post-`Stage 1` (`G3-V2-RT10`, `PostStage1BenchmarkContaminationError`):** en `splits_manifest_v2_0.json`, todos los artefactos de `USA` llevan `stage2_role = "BENCHMARK_CALIBRADO_POST_STAGE1"`. `USA` queda físicamente excluido de todos los denominadores `BH-FDR` de los `47` países vírgenes y se serializa aparte en `3a_usa_post_stage1_benchmark.json`.
- **Pools epistémicos de `Stage 2`:** `PRIMARY_BLIND` (`42` países `S2_OOS` 100 % vírgenes) y `CONTINUATION_S1_FULL` (`5` países `S1_DEV` no-USA: `CRI, DEU, GBR, NLD, SWE`).
- **Regla de sellado por ola (`G3-V2-RT3`, `PreregWaveNotReadyError`):** `--seal-prereg-v2` exige por defecto `wave == "v2.0b_marpor"` en `splits_manifest_v2_0.json` y certificación `FPR <= 0.05` de `Gate 2 v2.0` (`N11`, `N7`, `N12`, `N8`, `P2`).
- **Red Team obligatorio:**
  - `Gate 1` (`etl/core/redteam_v2.py`): `V1–V15` (base `v1.2b`) + **`V16–V20`** (`20/20 PASS_ZERO_LEAKS`), incluyendo `V20` (verificación SHA-256 bit a bit de los `375/375` `.npz` `v1.2b`).
  - `Gate 3 v2.0` (`politopus/gate3_v2/redteam_v2.py`): **`G3-V2-RT1..RT18`** (`18/18 PASS` en `--dry-run`) + `tests/test_gate2_ast_quarantine.py` (aislamiento AST en todo `politopus/`).

---

## 6. Registro de Cambios Normativos (`v1.2 → v2.0`)

| Sección | Cambio incorporado en `v2.0` | Evidencia / Trazabilidad |
| :--- | :--- | :--- |
| **§2 `Tipo A/B`, `EAD 3.0`** | Bloqueo `CausalClassViolationError` de todo *dyad-ratios* (`EAD`, `Bartle`, `Stimson`) e `IRT` en `Q6`; filtro `app_marginals_obs > 0 & neg_marginals_obs > 0` (`1,481` filas imputadas eliminadas); esquema `5` canales `EAD` (`unsmoothed` primario `Q1/Q3`, habilitado `Q4 4B.2`, bloqueado `Q6`). | `AUDIT_ECOSYSTEM_FOR_V2_0.md`, `EAD 3.0 Codebook.pdf` p. 18, `AUDIT_GATE1_V2_0A_CERTIFICATION.md` (`3df8228`), commits `143d02b` / `b527cf4`. |
| **§3 Signo dinámico & Paridad** | Fórmula $I_{\mathrm{bloc}}(t) = \tanh(R_{\mathrm{cab}}/25.0)$, cascada causal `resolve_dynamic_bloc_sign()`, Anti-Tony-Blair `COL 1958–1974` y `GBR <= 1944`, `ParityMismatchError`, `tau_1/2 = 8.0a / 3.0a`, `N10_v2 AutoDowngradeTo3B` (`signed_approval_promoted_to_3a = False`). | `Manifiesto.md` v2.0, `GATE2_V2_0_CALIBRATION_REPORT.md` (`44ee564`), `politopus/planes_v2.py` (`b527cf4`). |
| **§4–§5 Paneles, `FDR` y Red Team** | Paneles Parquet `wdi_macro_controls_v2_0` (`asinh`, separación OIT `1991+`) y `cabinet_episodes_v2_0` (`ParlGov + DPI`, `caretaker`/`pacto COL`); convergencia `v2.0.3` (`COL/EXEC/GBR` `f1_prohibited=True`, `VDEM_IDEOL` último respaldo en `Q2`, `Q5` `marpor_rile_center`); `V16–V20` + `G3-V2-RT1..RT18`. | Commits `8553d97`, `b527cf4`, `79d4474`; `41/41` tests `v2.0` + `AST` verdes. |
