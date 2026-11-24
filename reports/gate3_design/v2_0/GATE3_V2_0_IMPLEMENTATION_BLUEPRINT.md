# Plano de Ingeniería, Módulos y Orquestación — `Gate 2 v2.0` + `Gate 3 v2.0` (`Stage 2: Global 47 Countries`, `v2.0.3`)

> **Propósito:** Especificación ejecutable archivo por archivo del paquete aditivo **`politopus/gate3_v2/`** y su CLI `politopus/runners/run_gate3_v2.py` (`--dry-run`, `--seal-prereg-v2`, `--execute-stage2-global`), con anclas pre-sello sincronizadas con `Gate 1 v2.0b_marpor` (`82c2860`) y `Gate 2 v2.0.4` (`03895f3`: `seismograph_v2` `v2.0.4` `N11 max_fpr_q6 = 0.0460`, `signed_approval_promoted_to_3a = False`, `COL_ELECTORAL_COMPETITION.f1_prohibited = True`, `EAD_DYAD_APPROVAL_QUARTERLY` `D=5` habilitada en `Q4 Arm 4B.2` sobre `raw_net_ead_unsmoothed_qtr` + `exec_unsigned_tenure_qtr_sawtooth`, plano `v2_ead_dyad_unsmoothed_vs_stock_d8yr` principal en `3B.6`/corroboración, y `18/18` vectores `G3-V2-RT1..RT18`), manteniendo **intactos byte a byte** `politopus/gate3/` (`Stage 1`), los `16` módulos congelados `v1.2`, los `4` módulos `politopus/*_v2.py` y los `85/85` tests de `Stage 1`.  
> **Contratos Padre:** [`Manifiesto.md`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/Manifiesto.md) (`v2.0`, `10a6f22`), [`PLIEGO_GATE3_V2_0_GLOBAL.md`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/reports/gate3_design/v2_0/PLIEGO_GATE3_V2_0_GLOBAL.md) (`v2.0.3`) y [`gate3_contracts_v2_0.json`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/reports/gate3_design/v2_0/gate3_contracts_v2_0.json) (`gate3_contracts_v2.0.3`).

---

## §1. Arquitectura Aditiva Cero-Regresión y Tubería Maestra `v2.0.1`

### §1.1 Dos Invariantes Automáticas de `Stage 1` Preservadas por Construcción

1. **Invariante de Sello `v1.2` ([`test_gate1_v12_seal_lock.py#L47-L51`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/tests/test_gate1_v12_seal_lock.py#L47-L51)):** Comprueba en cada corrida de `pytest` que los `16` módulos de `FROZEN_ENGINE_MODULES` mantengan exactamente el SHA-256 sellado en [`PREREGISTRO_v1.2_USA.json`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/docs/PREREGISTRO_v1.2_USA.json).
   - **Regla de oro:** Cero edición sobre esos `16` archivos ni sobre `reports/gate3_design/gate3_contracts.json` (`v1.3.2`). Las extensiones matemáticas se implementan en **`4` módulos núcleo aditivos** (`politopus/planes_v2.py`, `politopus/seismograph_v2.py`, `politopus/sync_v2.py`, `politopus/panel_fe_v2.py`), `2` módulos de oráculos (`oracles/nulls_v2.py`, `oracles/positives_v2.py`) y el subpaquete **`politopus/gate3/v2_0/`**, sellando los `20` módulos en `docs/PREREGISTRO_v2.0_GLOBAL.json`.
2. **Invariante AST de Pasarela Única ([`test_gate3_ast_io_isolation.py#L16-L52`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/tests/test_gate3_ast_io_isolation.py#L16-L52)):** Escanea recursivamente `politopus/gate3/**/*.py` y prohíbe `import etl` o llamadas a `load_for_gate` fuera de `politopus/gate3/vault_loader.py` (así como llamadas directas a `fit_weak_esindy`).
   - **Regla de oro:** `politopus/gate3/v2_0/vault_routing_v2.py` **no importa `etl.*`**; delega toda lectura física a `politopus/gate3/vault_loader.py` y aplica en memoria el enrutamiento y los candados `v2.0.1`.

### §1.2 Flujo Maestro Unificado (`Gate 1 v2.0` $\rightarrow$ `Gate 2 v2.0` $\rightarrow$ `Gate 3 v2.0.1`)

```mermaid
flowchart LR
    subgraph G1V2["Fase A: Gate 1 v2.0 (9 familias .npz + 2 .parquet)"]
        FAMS["MARPOR_CABINET_SUPPLY (D=5)<br/>PARTY_POLES_MARPOR (D=6)<br/>INST_EROSION_ANNUAL (D=2: horacc, libdem)<br/>GARZIA_AFFECT_ELECTION (D=3)<br/>EXEC_APPROVAL_QUARTERLY (D=4)<br/>EAD_DYAD_APPROVAL_QUARTERLY (D=2, Tipo B)<br/>ESP_CIS_SYMPATHY_QUARTERLY (D=3)<br/>COL_ELECTORAL_COMPETITION (D=2)<br/>GBR_POLICY_MOOD_ANNUAL (D=3, Tipo B)"]
        PARQ["cabinet_episodes_v2_0.parquet (+ s1_dev)<br/>wdi_macro_controls_v2_0.parquet (+ s1_dev)"]
    end

    subgraph G2V2["Fase B: Gate 2 v2.0 (0 lecturas S2_OOS)"]
        OR["Oráculos 1,000-rep (P2 escalado omega_d)<br/>N10_v2 con tanh(R_cab/25) -> AutoDowngradeTo3B si FPR > 0.05<br/>N11 deriva secular Q6 -> OracleFPRViolationError si FPR > 0.05"]
        CAL["Calibración tau_1/2 (8y vs 3y/directo)<br/>en USA + GBR_POLICY_MOOD_ANNUAL_S1DEV (1945-1995)"]
        PRG["seal_prereg --target v2.0<br/>docs/PREREGISTRO_v2.0_GLOBAL.json + .sha256<br/>+ 20/20 vectores Red Team G3-V2-RT*"]
        OR --> PRG
        CAL --> PRG
    end

    subgraph G3V2["Fase C: Gate 3 v2.0.1 --scope global"]
        TR1["Carril 1: Cámara 3A + 3B-scan<br/>Q1..Q6 sobre 47 países vírgenes<br/>USA aislado en 3a_usa_post_stage1_benchmark.json"]
        TR2["Carril 2: Cámaras 3B narrativa + 3C externa<br/>Compila INFORME_STAGE2_GLOBAL.md"]
        TR1 --> TR2
    end

    FAMS --> OR
    FAMS --> CAL
    PARQ --> OR
    PRG --> TR1
```

---

## §2. Definición Exacta de `PLANE_REGISTRY_V20` y Módulos `Gate 2 v2.0`

### §2.1 `politopus/planes_v2.py` — Correspondencia Exacta con las `9` Familias de `Gate 1 v2.0`

```python
PLANE_REGISTRY_V20: Tuple[PlaneSpecV2, ...] = (
    PlaneSpecV2(
        family="MARPOR_CABINET_SUPPLY",
        plane_id="v2_marpor_cabinet_supply_2d",
        channels=("composite_supply_rile", "parl_rile_weighted"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="KINEMATIC_DYNAMIC_SUPPLY",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_kinematic",
        hypotheses=("H1a", "H1d"),
    ),
    PlaneSpecV2(
        family="PARTY_POLES_MARPOR",
        plane_id="v2_party_poles_marpor_2d",
        channels=("marpor_rile_center", "marpor_rile_dispersion"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "EVEN"),
        coupling_class="IDEOLOGY_POLARIZATION_POLES",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_polarization",
        hypotheses=("H1c", "H1d"),  # Excluida de F1 (H1a)
    ),
    PlaneSpecV2(
        family="INST_EROSION_ANNUAL",
        plane_id="v2_inst_erosion_horacc_libdem_2d",
        channels=("v2x_horacc", "v2x_libdem"),  # Orden exacto [0]=v2x_horacc (en R), [1]=v2x_libdem
        derived=None,
        derived_names=None,
        channel_parities=("UNSIGNED_INDEX", "UNSIGNED_INDEX"),
        coupling_class="INSTITUTIONAL_GUARD_F7",
        smoothing_causality="FULL_SAMPLE_IRT_RETROSPECTIVE",
        pair_mode="institutional_polarization",
        hypotheses=("Q1_F7_GUARD", "H1c_JOIN_OUTCOME"),  # Excluida de F1 y bloqueada en Q6
    ),
    PlaneSpecV2(
        family="GARZIA_AFFECT_ELECTION",
        plane_id="v2_garzia_rile_vs_pap_2d",
        channels=("marpor_rile_center", "pap_electorate"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "EVEN"),
        coupling_class="IDEOLOGY_AFFECT_CITIZEN",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_polarization",
        hypotheses=("H1c", "H1d"),  # Excluida de F1 (H1a)
    ),
    PlaneSpecV2(
        family="EXEC_APPROVAL_QUARTERLY",
        plane_id="v2_exec_signed_approval_vs_stock_d8yr",
        channels=("signed_exec_approval_qtr", "exec_exp_stock_qtr_d8yr"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="CLASS_I_INSTANT_APPROVAL_FLOW_X_SLOW_STOCK",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="conjugate_2d",
        hypotheses=("H1a", "H1b", "H1d"),  # ch[3]=exec_unsigned_tenure_qtr_sawtooth tiene wsindy_derivative_allowed=False
    ),
    PlaneSpecV2(
        family="EAD_DYAD_APPROVAL_QUARTERLY",
        plane_id="v2_ead_dyad_smoothed_vs_stock_d8yr",
        channels=("signed_ead_smoothed_qtr", "exec_exp_stock_qtr_d8yr"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="CLASS_I_CORROBORATION_DYAD_B",
        smoothing_causality="BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD",
        pair_mode="conjugate_2d",
        hypotheses=("Q1_Q3_SECONDARY_CORROBORATION",),  # Prohibida en F1 y bloqueada en Q6 (G3-V2-RT14)
    ),
    PlaneSpecV2(
        family="ESP_CIS_SYMPATHY_QUARTERLY",
        plane_id="v2_esp_cis_sympathy_vs_intensity_2d",
        channels=("net_bloc_sympathy_right_minus_left", "bloc_polarization_intensity"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "EVEN"),
        coupling_class="IDEOLOGY_AFFECT_CITIZEN",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="ideology_polarization",
        hypotheses=("H1c", "H1d"),  # Excluida de F1 (H1a)
    ),
    PlaneSpecV2(
        family="COL_ELECTORAL_COMPETITION",
        plane_id="v2_col_electoral_competition_2d",
        channels=("enp_votes", "top2_concentration"),
        derived=None,
        derived_names=None,
        channel_parities=("UNSIGNED_INDEX", "UNSIGNED_INDEX"),
        coupling_class="COMPETITION_NON_IDEOLOGICAL",
        smoothing_causality="PURE_FORWARD_OR_CONTEMPORANEOUS",
        pair_mode="competition_2d",
        hypotheses=("H1a_FALLBACK", "H1d"),
    ),
    PlaneSpecV2(
        family="GBR_POLICY_MOOD_ANNUAL",
        plane_id="v2_gbr_mood_vs_cab_stock_d3yr",
        channels=("gbr_mood_right_50_minus_mood180u", "cab_exp_stock_ann_d3yr"),
        derived=None,
        derived_names=None,
        channel_parities=("ODD", "ODD"),
        coupling_class="CLASS_II_INTEGRATED_POLICY_MOOD_X_FAST_OR_DIRECT_SUPPLY",
        smoothing_causality="BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS",
        pair_mode="conjugate_2d",
        hypotheses=("H1a_CORROBORATION", "H1b"),  # Bloqueada en Q6 (G3-V2-RT14)
    ),
)
```

### §2.2 `oracles/nulls_v2.py`, `oracles/positives_v2.py` y los Otros 3 Módulos `politopus/*_v2.py`

1. **`oracles/nulls_v2.py` y `oracles/positives_v2.py`:**
   - `generate_n10_signed_honeymoon_wear_zoh`: modela $I_{\mathrm{bloc}}(t) = \tanh(R_{\mathrm{cab},m}/25.0)$ con relevos Gamma/Poisson independientes del desgaste intra-mandato $A_{\mathrm{net}}(t)$, certificando `EXEC_APPROVAL_QUARTERLY` (`AutoDowngradeTo3B` si $\mathrm{FPR} > 0.050$).
   - `generate_n11_secular_drift_noncritical`: modela `OU 2D` con $\operatorname{Re}\lambda_{\max}(A_0) \equiv -0.45\text{ a}^{-1}$ y deriva suave de Boettiger & Hastings (`OracleFPRViolationError` si $\mathrm{FPR} > 0.050$).
   - `generate_p2_thermostat_v2_scaled`: aplica $(a_m, a_p) \propto \omega_d$ y $Q \propto \omega_d$ ($\zeta_{\mathrm{eff}} \equiv 0.07440$).
2. **`politopus/sync_v2.py` (`Q2` con `wdi_macro_controls_v2_0.parquet`):**
   - Consume `wdi_cpi_asinh = asinh(wdi_cpi_inflation_pct / 10.0)`, `wdi_gdp_growth_pct`, `wdi_unemp_ilo_pct` (`1991–2025`, verificando que jamás se concatene con `wdi_unemp_nat_pct` `1960–1990`), `global_mean_cpi_asinh` y `global_mean_gdp_growth_pct`.
3. **`politopus/panel_fe_v2.py` (`Q4 Arm 4B.1` + `4B.2b` y `Q5` Driscoll-Kraay 2 Pasos):**
   - En `fit_cloglog_panel_fe_enp`, aplica antes de estimar el filtro obligatorio sobre `cabinet_episodes_v2_0.parquet`:
     ```python
     df_comp = df[
         (~df["caretaker_flag"].astype(bool))
         & (~df["constitutional_pact_turnover"].astype(bool))
         & (df["country_iso3"] != "USA")
     ]
     ```
     auditando estabilidad entre `source_kind == "PARLGOV"` (`29` países) y `source_kind == "DPI"` (`18` países `LATAM`), con permutación estratificada intra-país y *cluster bootstrap* por `country_iso3`.
   - En `evaluate_intra_term_iqr_compression` (`Arm 4B.2b`), extrae de `EXEC_APPROVAL_QUARTERLY` el par `(raw_net_approval_qtr, exec_unsigned_tenure_qtr_sawtooth)` y contrasta $\delta_{\mathrm{IQR}} < 0$.
   - En `evaluate_q5_driscoll_kraay_two_step`, cruza por `year_ref` entero exacto `PARTY_POLES_MARPOR` / `GARZIA_AFFECT_ELECTION` / `ESP_CIS_SYMPATHY_QUARTERLY` contra `INST_EROSION_ANNUAL` (`-state_raw[:, 0]` para `v2x_horacc` en $\mathbb{R}$, `-state_unbounded[:, 1]` para `v2x_libdem`), ejecutando Paso 1 ($T_{\mathrm{Step1}}$) y Paso 2 (`Lind-Mehlum` + $|A_{\mathrm{signed}}| \le 0.35$), y emitiendo `symmetry_holds = None` (`null`) cuando `confirmed_count == 0`.
4. **`politopus/seismograph_v2.py` (`Q6` *Walk-Forward* `Tipo A`):**
   - Lanza `CausalClassViolationError` ante cualquier serie con `channel_causal_classes != ("A", "A")` o `smoothing_causality != "PURE_FORWARD_OR_CONTEMPORANEOUS"` (bloqueando `EAD_DYAD_APPROVAL_QUARTERLY` y `GBR_POLICY_MOOD_ANNUAL`), aplica detrending OLS intra-ventana sobre $t_i < t_{\mathrm{break}} - 0.25\text{ a}$ y devuelve $p_{\mathrm{BC}} = \max(p_{\mathrm{OU2D}}, p_{\mathrm{N11}})$.

---

## §3. Mapa del Subpaquete `politopus/gate3/v2_0/`

| Archivo | Función Principal en `--scope global` (`v2.0.1`) |
| :--- | :--- |
| `contracts_v2.py` | Valida `gate3_contracts_v2_0.json` (`schema_version == "gate3_contracts_v2.0.1"`) y paridad `1:1` de las `9` familias con `PLANE_REGISTRY_V20`. |
| `preflight_v2.py` | Valida `docs/PREREGISTRO_v2.0_GLOBAL.json` + `.sha256`, los `20` hashes `frozen_engine_v20_sha256`, `all_nulls_fpr_le_005 == True` y el flag `signed_approval_promoted_to_3a`. |
| `vault_routing_v2.py` | Delega carga de `.npz` a `politopus.gate3.vault_loader` (cumpliendo `test_gate3_ast_io_isolation.py`), carga controlada de `cabinet_episodes_v2_0.parquet` y `wdi_macro_controls_v2_0.parquet` (excluyendo los recortes `s1_dev`), enruta `USA` a `BENCHMARK_CALIBRADO_POST_STAGE1` y verifica la guarda del Frente Nacional `COL 1958–1974`. |
| `fdr_v2.py` | Enforza `<= 1` reloj primario/país en `F1` (`EXEC_APPROVAL_QUARTERLY` $\to$ `MARPOR_CABINET_SUPPLY` $\to$ *fallback*), prohíbe `PARTY_POLES_MARPOR`, `GARZIA_AFFECT_ELECTION`, `INST_EROSION_ANNUAL`, `EAD_DYAD_APPROVAL_QUARTERLY` y `ESP_CIS_SYMPATHY_QUARTERLY` en `F1`, y clasifica los `6` estados incluyendo `CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL`. |
| `manifesto_q1_v2.py .. manifesto_q6_v2.py` | Ejecutores deterministas de `Q1_GLOBAL .. Q6_GLOBAL` bajo `Besag-Clifford` ($B_1 = 999 \to B_2 = 4,999$). |
| `chamber_3a_v2.py` | Pre-calienta `KineTopus` en hilo principal, ejecuta `Q1–Q6`, emite `3a_usa_post_stage1_benchmark.json` separado y lacra `3a_execution_receipt.sha256`. |
| `chamber_3b_v2.py` | Verifica `3a_execution_receipt.sha256`, ejecuta `3B.1..3B.6` e implementa el fix de `3B.2` cruzando `cabinet_episodes_v2_0.parquet` (`caretaker_flag == False`) por `(country_iso3, year_ref)` y emitiendo `null` cuando no hay variación. |
| `report_builder_v2.py` | Compila `reports/gate3_stage2_global/INFORME_STAGE2_GLOBAL.md` con trazabilidad `0` cifras manuales en Parte I y validador `G3-V2-RT13` en Parte III. |
| `redteam_v2.py` | Certifica en seco los `20/20` vectores `G3-V2-RT1..G3-V2-RT20` sobre directorios sintéticos temporales (`0` acceso a `data/`). |
