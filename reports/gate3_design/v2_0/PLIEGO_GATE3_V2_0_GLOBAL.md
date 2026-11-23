# Pliego Científico, Estadístico y Normativo — `Gate 2 v2.0` + `Gate 3 v2.0` (`Stage 2: Global 47 Countries`, `v2.0.1`)

> **Proyecto:** `PoliTopus` — Dinámica de Fases, Fricción Institucional y Umbrales de las Tendencias Políticas e Ideológicas  
> **Documento:** Especificación Matemática y Normativa Maestra de Segunda Etapa (`reports/gate3_design/v2_0/PLIEGO_GATE3_V2_0_GLOBAL.md`)  
> **Versión:** **`v2.0.1`** (Unificada 1:1 con [`PLIEGO_GATE1_V2_0_GLOBAL.md`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/reports/data_steward/PLIEGO_GATE1_V2_0_GLOBAL.md) y [`gate1_v2_0_family_contracts_and_sources.json`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json), anclada a [`Manifiesto.md`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/Manifiesto.md) `commit 10a6f22` y [`AUDIT_ECOSYSTEM_FOR_V2_0.md`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/reports/data_steward/AUDIT_ECOSYSTEM_FOR_V2_0.md))  
> **Gobernanza Estratégica Aprobada:** Promoción selectiva **`4+1`** · Alcance `Gate 1 v2.0` = **`P0 + P1 (ESP, COL) + P2 (GBR)`** (`P3` `DEU/SWE/NLD` diferido a `v2.1`) · Arquitectura aditiva que preserva **intactos byte a byte los `16` módulos congelados de `Stage 1`**  
> **Artefactos Hermanos en `reports/gate3_design/v2_0/`:**  
> - Contrato declarativo ejecutable: [`gate3_contracts_v2_0.json`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/reports/gate3_design/v2_0/gate3_contracts_v2_0.json) (`schema_version = "gate3_contracts_v2.0.1"`)  
> - Plano de ingeniería y orquestación: [`GATE3_V2_0_IMPLEMENTATION_BLUEPRINT.md`](file:///c:/Users/ussaa/Documents/An%C3%A1lisis%20y%20estudio%20de%20las%20tendencias%20pol%C3%ADticas%20e%20ideol%C3%B3gicas/reports/gate3_design/v2_0/GATE3_V2_0_IMPLEMENTATION_BLUEPRINT.md) (`v2.0.1`)  
> **Atestación de Ceguera Epistémica Absoluta:** Elaborado con **cero accesos** a `data/` (`data/raw/`, `data/staging/`, `data/canonical/`). Los **47 países no-USA** (`42` `S2_OOS` + `5` países `S1` fuera de `1945–1995`) y todos los agregados regionales permanecen **100 % vírgenes (`non_usa_files_opened_count == 0`)**.

---

## §1. Requisitos de Traspaso para `Gate 2 v2.0` (`R-G2-V2-1` a `R-G2-V2-8`)

Toda calibración y certificación de `Gate 2 v2.0` se ejecuta bajo **ceguera física dura (`S2OOSQuarantineLeakError`, auditado por `G3-V2-RT15`)**: el runner de `Gate 2 v2.0` solo puede operar sobre generadores sintéticos (`oracles/`), las rebanadas históricas de desarrollo `S1_DEV <= 1995` (`s1_dev_legacy` + `s1_dev_v12_ext` + `s1_long_dev` + **`s1_dev_v20_ext` `1945–1995` de `GBR, CRI, SWE, NLD, DEU`**) y el laboratorio ya abierto de **`USA`** (que lleva de forma perpetua la etiqueta `BENCHMARK_CALIBRADO_POST_STAGE1` y queda **excluido al 100 % del denominador `BH-FDR` de `Stage 2`**).

| ID | Requisito de Traspaso (`Gate 2 v2.0` $\rightarrow$ `Gate 3 v2.0.1`) | Especificación Matemática y Criterio de Certificación Pre-Sello (`docs/PREREGISTRO_v2.0_GLOBAL.json`) |
| :--- | :--- | :--- |
| **`R-G2-V2-1`** | **Candado Duro `N10_ZOH_ALTERNATION_INDEPENDENT` (`v2.0`) para `EXEC_APPROVAL_QUARTERLY` + Regla `AutoDowngradeTo3B`** | Certificar en `1,000` réplicas por arquetipo que multiplicar una curva realista de **luna de miel + desgaste intra-mandato + ruido `OU`** por un escalón independiente $I_{\mathrm{bloc}}(t) = \tanh(R_{\mathrm{cab}}(t)/25.0)$ e integrarlo en `exec_exp_stock_qtr_d8yr` **no fabrica ciclos `H1a` ni quiralidad `H1b` espurios** ($\mathrm{FPR} \le 0.050$). Si falla tras el ajuste permitido en `USA` + `S1_DEV <= 1995` (incl. `GBR <= 1995`), activa **`AutoDowngradeTo3B`** (§1.1). |
| **`R-G2-V2-2`** | **Candado Duro `N11_SECULAR_DRIFT_NONCRITICAL` para `Q6` (`CSD` `Tipo A`, Boettiger & Hastings 2012)** | Certificar en `1,000` réplicas por arquetipo `Tipo A` que un proceso `OU 2D` acoplado con **deriva secular suave en media y varianza pero tasa restauradora fija lejos de bifurcación** ($\operatorname{Re}\lambda_{\max}(A_0) \equiv -0.45\text{ a}^{-1}$, $\frac{d}{dt}\operatorname{Re}\lambda_{\max} \equiv 0$) mantiene $\mathrm{FPR}(\text{Q6 alert}) \le 0.050$ (§1.2). Si $\mathrm{FPR} > 0.050$, `seal_prereg` aborta con `OracleFPRViolationError`. |
| **`R-G2-V2-3`** | **Sintonización Dual de $\tau_{1/2}$ por Física de Acoplamiento (`8.0 a` vs. Oferta Directa / `3.0 a`)** | Fijar **$\tau_{1/2}^{(I)} = 8.0\text{ a}$** (`exec_exp_stock_qtr_d8yr`) cuando se empareja aprobación instantánea firmada `signed_exec_approval_qtr`, y calibrar sobre `USA` + `GBR_POLICY_MOOD_ANNUAL_S1DEV` (`1945–1995`, $N=51$) el canal corto **`cab_exp_stock_ann_d3yr` (`3.0 a`, rango `2–3 a`)** o **oferta directa `MARPOR` (`0.0 a`)** frente a `gbr_mood_right_50_minus_mood180u` (§1.3). |
| **`R-G2-V2-4`** | **Corrección Invariante de Escala $(a_m, a_p) \propto \omega_d$ y $Q \propto \omega_d$ en `P2_THERMOSTAT`** | Escalar disipación y difusión de `P2_THERMOSTAT` por $s(\omega_d) = \omega_d / \omega_{\mathrm{ref}}$ ($\omega_{\mathrm{ref}} = 6.4\pi / 50 \approx 0.40212\text{ rad/a}$) para preservar $\zeta_{\mathrm{eff}} \equiv 0.07440$ y covarianza estacionaria $\Sigma_\infty$ invariantes en ventanas seculares de `140–196` años (§1.4). |
| **`R-G2-V2-5`** | **Registro Aditivo `PLANE_REGISTRY_V20` y Prohibición de Paridad Cruzada (`ParityMismatchError`)** | Crear `politopus/planes_v2.py` (sin tocar `politopus/planes.py` de `v1.2`) declarando la paridad explícita $\pi_j \in \{\text{"ODD"}, \text{"EVEN"}, \text{"UNSIGNED\_INDEX"}\}$ de cada canal de las 9 familias `v2.0` y bloqueando todo plano `conjugate_2d` con paridad mixta o `"EVEN"`. |
| **`R-G2-V2-6`** | **Arquetipos de Potencia `G13..G16` y Cero Acceso a `S2_OOS`** | Incorporar `G13_QUARTERLY_168_BAROMETER` (`EXEC_APPROVAL_QUARTERLY` `ESP`/`GBR`, `ESP_CIS_SYMPATHY_QUARTERLY`), `G14_QUARTERLY_124_PRES_POLL` (`EXEC_APPROVAL_QUARTERLY` `COL`), `G15_PARL_DYNAMIC_24` (`MARPOR_CABINET_SUPPLY`, `PARTY_POLES_MARPOR`, `GARZIA_AFFECT_ELECTION`) y `G16_GLOBAL_PANEL_47`, con bloqueo `S2OOSQuarantineLeakError` en `Gate 2 v2.0`. |
| **`R-G2-V2-7`** | **Oráculos de Panel `N7_WDI_MACRO_RETROSPECTIVE` (`Q2`), `N12_MECHANICAL_ENP_HAZARD` (`Q4`) y Bisagra (`Q5`)** | Certificar $\mathrm{FPR} \le 0.050$ a `1,000` réplicas para el triple escudo `Q2` con `wdi_cpi_asinh`, el modelo cloglog FE + `ENP` en `Q4 Arm 4B.1` excluyendo *caretakers* y pactos constitucionales, y el Paso 1 de `Q5` bajo `N8_MONOTONE_COUPLED`. |
| **`R-G2-V2-8`** | **Arquitectura Aditiva Congelada (`16` Módulos `v1.2` Intactos + `4` Módulos `v2.0` Sellados)** | Preservar **100 % idénticos** los hashes SHA-256 de los `16` módulos congelados en `PREREGISTRO_v1.2_USA.json` (manteniendo verdes los `85/85` tests de `Stage 1`), y fijar en `docs/PREREGISTRO_v2.0_GLOBAL.json` los `20` módulos congelados. |

---

### §1.1 Ecuación Exacta del Signo Dinámico $I_{\mathrm{bloc}}(t)$, Nulo `N10_ZOH_ALTERNATION_INDEPENDENT` (`v2.0`) y `AutoDowngradeTo3B`

1. **Contrato unificado del signo dinámico de bloque (`MARPOR` causal + respaldo `DPI`):**
   - **Fórmula continua primaria (`MARPOR` estrictamente causal $t_e \le t$):** Sea $R_{\mathrm{cab}}(t) = \sum_{p \in \mathrm{Cab}(t)} \tilde{s}_p(t)\,\mathrm{rile}_p(t_e \le t) \in [-100, +100]$ el `rile` ponderado por escaños del gabinete vigente (con $0 \le t - t_e \le 6.0\text{ a}$ y $\ge 70\%$ de los escaños del gabinete enlazados a manifiesto). El signo dinámico se define como:
     $$I_{\mathrm{bloc}}(t) = \tanh\!\left(\frac{R_{\mathrm{cab}}(t)}{25.0}\right) \in (-1, +1), \qquad \mathtt{signed\_exec\_approval\_qtr}(t) = I_{\mathrm{bloc}}(t)\cdot \mathtt{raw\_net\_approval\_qtr}(t)$$
     *(Diferenciable en Grandes Coaliciones $R_{\mathrm{cab}} \approx 0 \implies I_{\mathrm{bloc}} \approx 0$, saturado en $\pm[0.66, 0.99]$ para gobiernos nítidos de izquierda/derecha $|R_{\mathrm{cab}}| \ge 20$, y 100 % inmune al sesgo Tony Blair).*
   - **Respaldo ordinal `DPI` (únicamente en ejecutivos sin `MARPOR` en `1975–2023`, ej. `GTM, HND, NIC, PRY, SLV, VEN`):** $I_{\mathrm{bloc}}(t) = \mathrm{execrlc}(t) \in \{-1.0, 0.0, +1.0\}$ (`Tipo A`).
2. **Ecuación exacta del generador nulo `N10_ZOH_ALTERNATION_INDEPENDENT` (`v2.0`):**
   - **Relevos independientes sin retroalimentación ($I_{\mathrm{bloc}}(t)$):** Sobre $[t_0 - 32\text{ a},\; t_{\text{fin}}]$, tiempos de renovación con duraciones $\Delta T_m \stackrel{\text{i.i.d.}}{\sim} \mathrm{Gamma}\bigl(k_{\mathrm{spell}} = 2.0,\; \theta_{\mathrm{spell}} = (2\lambda_{\mathrm{turn}})^{-1}\bigr)$ ($\lambda_{\mathrm{turn}} = 0.14\text{ a}^{-1}$; probado también con $k_{\mathrm{spell}} = 1.0$) y posiciones $R_{\mathrm{cab},m} = (-1)^m I_0 U_m$ con $U_m \sim \mathrm{Uniform}(12.0, 45.0)$ puntos `rile` $\implies I_{\mathrm{bloc}}(t) = \tanh(R_{\mathrm{cab},m}/25.0)$ (más límite discreto $\pm 1.0$), cumpliéndose $\{T_m, R_{\mathrm{cab},m}\} \perp\!\!\!\perp u_{\mathrm{OU}}(\cdot)$.
   - **Luna de miel + desgaste mecánico realista intra-mandato ($A_{\mathrm{net}}(t)$):** Con $\tau(t) = t - T_{m(t)} \ge 0$:
     $$A_{\mathrm{net}}(t) = h_0 \, e^{-\tau(t)/\tau_h} - \beta_w \min\bigl(\tau(t),\, \tau_{\mathrm{cap}}\bigr) + u_{\mathrm{OU}}(t), \qquad du_{\mathrm{OU}}(t) = -\theta_A u_{\mathrm{OU}}(t)\,dt + \sigma_A\,dW_A(t)$$
     ($h_0 = 0.85$, $\tau_h = 0.75\text{ a}$, $\beta_w = 0.14\text{ a}^{-1}$, $\tau_{\mathrm{cap}} = 8.0\text{ a}$, $\theta_A = 0.45\text{ a}^{-1}$, $\sigma_A = 1.0$).
   - **Par conjugado nulo observado $(X_0(t), X_1(t))$:**
     $$X_0^{\mathrm{raw}}(t) = I_{\mathrm{bloc}}(t)\cdot A_{\mathrm{net}}(t), \qquad \frac{dD_8(t)}{dt} = \frac{\ln 2}{8.0}\bigl(I_{\mathrm{bloc}}(t) - D_8(t)\bigr)$$
     estandarizados a varianza limpia unitaria más `apply_dual_noise` (`GSJS` y `MEAN_SE2`).
3. **Regla inapelable `AutoDowngradeTo3B`:**
   - Si en `1,000` réplicas sobre `G9..G14` se incumple $\max \widehat{\mathrm{FPR}}_{\mathrm{cycle}} \le 0.050$ o $\max \widehat{\mathrm{FPR}}_{\mathrm{chirality}} \le 0.050$, `seal_prereg` fija `"signed_approval_promoted_to_3a": false`, bloqueando automáticamente `EXEC_APPROVAL_QUARTERLY` `(signed_exec_approval_qtr, exec_exp_stock_qtr_d8yr)` en `3A` (`F1`/`F2`), enrutándolo al módulo `3B.6` (`Cámara 3B`) y promoviendo `MARPOR_CABINET_SUPPLY` al slot primario `F1`.

---

### §1.2 Ecuación Exacta de `N11_SECULAR_DRIFT_NONCRITICAL` (`Q6`, Boettiger & Hastings 2012)

Sea $\tau(t) = \frac{t - t_0}{\max(t_{\text{fin}} - t_0, 1.0)} \in [0, 1]$. El generador nulo no crítico acopla deriva suave en media e inflación heterocedástica con una matriz restauradora $A_0$ **estrictamente constante y lejos de bifurcación**:
$$X(t) = \begin{pmatrix} \delta_1\,\psi(\tau(t)) \\ \delta_2\,\psi(\tau(t)) \end{pmatrix} + U(t), \qquad \psi(\tau) = 0.65\,\tau + 0.35\,\tanh\bigl(3.0(\tau - 0.5)\bigr)$$
$$dU(t) = A_0\,U(t)\,dt + \sqrt{1 + \eta_\sigma \tau(t)}\,B_0\,dW(t), \qquad A_0 = \begin{pmatrix} -0.38 & +0.10 \\ -0.08 & -0.52 \end{pmatrix}, \qquad B_0 B_0^\top = \operatorname{diag}(0.55, 0.45)$$
con $\delta_1 = +1.8\,\sigma_{U,1}$, $\delta_2 = -1.4\,\sigma_{U,2}$, $\eta_\sigma = 0.80$, $\operatorname{Re}\lambda_{\max}(A_0) \equiv -0.45\text{ a}^{-1} \ll 0$ y $\frac{d}{dt}\operatorname{Re}\lambda_{\max}(A_0) \equiv 0$. `seismograph_v2.py` aplica detrending lineal OLS **estrictamente dentro de cada ventana pasada $W_k = [t_{s_k}, t_{k-1}]$** y exige $\widehat{\mathrm{FPR}}(\text{Q6 alert} \mid \text{N11}) \le 0.050$ a `1,000` réplicas (`OracleFPRViolationError` si falla).

---

### §1.3 Sintonización Dual de $\tau_{1/2}$ y §1.4 Escalado $(a_m, a_p) \propto \omega_d$ en `P2_THERMOSTAT`

1. **Sintonización dual de $\tau_{1/2}$ sobre los canales exactos de `Gate 1 v2.0` (`R-G2-V2-3`):**
   - **Clase I (`EXEC_APPROVAL_QUARTERLY`):** empareja el flujo instantáneo `signed_exec_approval_qtr` con **`exec_exp_stock_qtr_d8yr`** ($\tau_{1/2}^{(I)} = 8.0\text{ a}$).
   - **Clase II (`GBR_POLICY_MOOD_ANNUAL` / `MARPOR_CABINET_SUPPLY`):** evita la doble integración emparejando `gbr_mood_right_50_minus_mood180u` con **`cab_exp_stock_ann_d3yr`** ($\tau_{1/2}^{(II)} = 3.0\text{ a}$, dentro del rango `2–3 a`) o con oferta directa `composite_supply_rile` ($\tau_{1/2}^{(II)} = 0.0\text{ a}$), seleccionando la constante óptima exclusivamente sobre `USA` + `GBR_POLICY_MOOD_ANNUAL_S1DEV` (`1945–1995`, $N=51$) antes de sellar `PREREGISTRO_v2.0_GLOBAL.json`.
2. **Escalado exacto en `P2_THERMOSTAT` (`R-G2-V2-4`):**
   Con $\omega_{\mathrm{ref}} = \frac{6.4\pi}{50.0} \approx 0.40212386\text{ rad/a}$ y $s(\omega_d) = \omega_d / \omega_{\mathrm{ref}}$:
   $$a_m(\omega_d) = 0.025\,s(\omega_d), \qquad a_p(\omega_d) = 0.035\,s(\omega_d), \qquad Q(\omega_d) = s(\omega_d)\,\operatorname{diag}(0.14,\, 0.10)$$
   preservando $\zeta_{\mathrm{eff}}(\omega_d) \equiv 0.07440$ y $\Sigma_\infty$ idénticamente constantes para cualquier longitud secular.

---

## §2. Vocabulario Canónico Unificado (`9` Familias + `2` Tablas Parquet) e Higiene `BH-FDR` (`v2.0.1`)

### §2.1 Registro Exacto de las `9` Familias `v2.0` (Paridad 100 % con `gate1_v2_0_family_contracts_and_sources.json`)

| `family_id` Exacto | Tier | Reloj | `D` | Orden Exacto de `channels` (`[0 .. D-1]`) | `channel_causal_classes` | Plano Primario `2D` y Reglas de Elegibilidad `F1..F4` |
| :--- | :---: | :---: | :-: | :--- | :---: | :--- |
| **`MARPOR_CABINET_SUPPLY`** | `P0` | `electoral` | `5` | `["composite_supply_rile", "cab_rile_weighted", "parl_rile_weighted", "cab_exp_stock_d3yr", "cab_exp_stock_d8yr"]` | `["A","A","A","A","A"]` | `(composite_supply_rile, parl_rile_weighted)` (`ideology_kinematic`). Reloj primario `F1` (`1`/país) donde no haya `EXEC_APPROVAL_QUARTERLY` promovido; elegible en `Q3` (`F2`) y `Q6` (`F4`). |
| **`PARTY_POLES_MARPOR`** | `P0` | `electoral` | `6` | `["marpor_rile_center", "marpor_rile_dispersion", "marpor_rile_p10", "marpor_rile_p90", "marpor_galtan_p10", "marpor_galtan_p90"]` | `["A","A","A","A","A","A"]` | `(marpor_rile_center, marpor_rile_dispersion)`. **Prohibida en `F1` (`H1a`)**; activa en `Q5` (`F3`), `Q6` (`F4`) y rotación `rile ↔ galtan` (`3B.3`). |
| **`INST_EROSION_ANNUAL`** | `P0` | `annual` | `2` | **`["v2x_horacc", "v2x_libdem"]`** (`bounds = [null, [0, 1]]`, idéntico a `USA_INST_EROSION_ANNUAL`) | `["B","B"]` | Guarda $q_{99}$ en `Q1` y desenlace de erosión en `Q5` (`-state_raw[:,0]` en $\mathbb{R}$ sin logit, `-state_unbounded[:,1]`). **Prohibida en `F1` y bloqueada como entrada en `Q6`**. |
| **`GARZIA_AFFECT_ELECTION`** | `P0/P1/P2` | `electoral` | `3` | `["marpor_rile_center", "pap_electorate", "lap_electorate"]` | `["A","A","A"]` | `(marpor_rile_center, pap_electorate)` (`17` países `WEST` no-USA incl. `ESP` y `GBR`). **Prohibida en `F1`**; brazo ciudadano afectivo primario en `Q5` (`F3`) y activa en `Q6` (`F4`). |
| **`EXEC_APPROVAL_QUARTERLY`** | `P1/P2/P0` | `quarterly` | `4` | `["signed_exec_approval_qtr", "raw_net_approval_qtr", "exec_exp_stock_qtr_d8yr", "exec_unsigned_tenure_qtr_sawtooth"]` | `["A","A","A","A"]` | `primary_projection = ["signed_exec_approval_qtr", "exec_exp_stock_qtr_d8yr"]`, `wsindy_derivative_allowed = [true, true, true, false]`. Unifica `ESP`, `COL`, `GBR` + países `EAD v3.0` (`M1`). Primaria en `Q1` (`F1`), `Q3` (`F2`), `Q4 4B.2` (`ch[1]` vs `ch[3]`) y `Q6` (`F4`). |
| **`EAD_DYAD_APPROVAL_QUARTERLY`** | `P1/P2` | `quarterly` | `2` | `["signed_ead_smoothed_qtr", "exec_exp_stock_qtr_d8yr"]` | `["B","A"]` | **Solo corroboración estructural `Q1/Q3`** (`secondary_corroboration_registry`); **prohibida en `F1`** y **físicamente bloqueada en `Q6` (`G3-V2-RT14`)** por *dyad-ratios* bilateral. |
| **`ESP_CIS_SYMPATHY_QUARTERLY`** | `P1_ESP` | `quarterly` | `3` | `["net_bloc_sympathy_right_minus_left", "bloc_polarization_intensity", "exec_exp_stock_qtr_d3yr"]` | `["A","A","A"]` | `(net_bloc_sympathy_right_minus_left, bloc_polarization_intensity)`. **Prohibida en `F1`**; activa en `Q3`, `Q5` (`F3` `ESP`) y `Q6` (`F4`, equivalente español de `F10b`). |
| **`COL_ELECTORAL_COMPETITION`** | `P1_COL` | `electoral` | `2` | `["enp_votes", "top2_concentration"]` | `["A","A"]` | `ideology_kind = "none"` (segura bajo Anti-Tony-Blair durante el Frente Nacional `1958–1974`). Activa en `Q3`, `Q6` (`F4`) y *fallback* `F1` solo si faltan aprobación y `MARPOR`. |
| **`GBR_POLICY_MOOD_ANNUAL`** | `P2_GBR` | `annual` | `3` | `["gbr_mood_right_50_minus_mood180u", "cab_exp_stock_ann_d3yr", "cab_exp_stock_ann_d8yr"]` | `["B","A","A"]` | `(gbr_mood_right_50_minus_mood180u, cab_exp_stock_ann_d3yr)`. Calibración `S1_DEV` (`1945–1995`, $N=51$) de $\tau_{1/2}$ + termostato Westminster; **bloqueada en `Q6` (`G3-V2-RT14`)** por pasada *backward* de `mood180_u`. |

### §2.2 Tablas Parquet Auxiliares Unificadas (`cabinet_episodes_v2_0.parquet` y `wdi_macro_controls_v2_0.parquet`)

1. **`GLOBAL_CABINET_SURVIVAL_PANEL`** (`data/canonical/panels/cabinet_episodes_v2_0.parquet` + `s1_dev/cabinet_episodes_s1_dev.parquet` `1945–1995`):
   - Columnas obligatorias: `country_iso3`, `episode_id`, `source_kind` (`"PARLGOV"` / `"DPI"`), `start_year`, `end_year`, `episode_duration_yr`, `turnover_or_termination_event`, `era_post1996_flag`, `enp_parliament_seats`, `minority_cabinet_flag`, `coalition_cabinet_flag`, `cabinet_ideology_bloc_sign`, **`caretaker_flag`** y **`constitutional_pact_turnover`** (`COL 1962, 1966, 1970`).
   - **Filtro competitivo obligatorio en `Q4 Arm 4B.1`:** excluye `caretaker_flag == True`, `constitutional_pact_turnover == True` y `country_iso3 == "USA"` antes de estimar el riesgo cloglog/Weibull.
2. **`WDI_MACRO_CONTROLS_PANEL`** (`data/canonical/panels/wdi_macro_controls_v2_0.parquet` + `s1_dev/wdi_macro_s1_dev.parquet` `1960–1995`):
   - Columnas obligatorias: `country_iso3`, `year_ref`, `wdi_gdp_growth_pct`, `wdi_cpi_inflation_pct`, **`wdi_cpi_asinh = asinh(wdi_cpi_inflation_pct / 10.0)`**, **`wdi_unemp_ilo_pct`** (`SL.UEM.TOTL.ZS`, `1991–2025`), `wdi_unemp_nat_pct` (`SL.UEM.TOTL.NE.ZS`, `1960–1990`, **jamás concatenada sin indicador de régimen con `wdi_unemp_ilo_pct`**), `global_mean_cpi_asinh` y `global_mean_gdp_growth_pct`.

### §2.3 Higiene `BH-FDR` y Taxonomía de 6 Estados
- **`F1` (`Q1`):** exactamente $\le 1$ reloj primario compuesto por país (`1. EXEC_APPROVAL_QUARTERLY` si `N10_v2` aprueba $\to$ `2. MARPOR_CABINET_SUPPLY` $\to$ `3. COL_ELECTORAL_COMPETITION / VDEM_IDEOL` solo si no existe `P0`/`EAD`). Lanza `FDRHygieneViolationError` si entra `PARTY_POLES_MARPOR`, `GARZIA_AFFECT_ELECTION`, `INST_EROSION_ANNUAL`, `VDEM_INST`, `EAD_DYAD_APPROVAL_QUARTERLY`, `ESP_CIS_SYMPATHY_QUARTERLY` o un segundo reloj del mismo `country_iso3`.
- **6 Estados Epistémicos:** añade **`CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL`** cuando `eligible_for_fdr and q_BH > 0.05 and structural_gates_passed_gsjs and confirmed_mean_se2`.
- **`F3` (`Q5`):** máximo `1` contraste afectivo/ideológico (`ESP_CIS_SYMPATHY_QUARTERLY` / `GARZIA_AFFECT_ELECTION` $\to$ `PARTY_POLES_MARPOR`) + `1` contraste institucional (`× INST_EROSION_ANNUAL` por `year_ref` exacto) por país + el panel FE `S2_OOS` de Driscoll-Kraay (`-v2x_horacc`, `-state_unbounded(v2x_libdem)`, polarización/afecto).
- **`F4` (`Q6`):** dedicado exclusivamente al sismógrafo *walk-forward* `Tipo A`.

---

## §3. Ecuaciones y Veredictos Simétricos (`Q1–Q6`)

1. **`Q1` — Termostato Amortiguado vs. Equilibrios Puntuados:**
   - Contrasta el único reloj primario nacional (`EXEC_APPROVAL_QUARTERLY` o `MARPOR_CABINET_SUPPLY`) y `WEST_DEM_BALANCED_POST1950_EQW` frente a `CAR(2)`/`N10_v2` y frente a rupturas `PELT-BIC` ($\Delta\mathrm{BIC} < -6.0$) + guarda ortogonal `INST_EROSION_ANNUAL` ($r > q_{99,\le 1995}$).
   - Veredictos: **`CONFIRMADA`** (`confirmed_g3` en `WEST_DEM` o $\ge 30\%$ de elegibles + $\overline{\cos}(\Delta\phi_{\mathrm{OOS}}) > 0.25, p_{\mathrm{BC}} \le 0.05$ + $< 20\%$ rupturas `INST_EROSION_ANNUAL` $> q_{99}$) · **`MATIZADA`** (coexistencia $\ge 15\%$ o $\ge 2$ Kits `ESP/COL/GBR` con ciclo/quiralidad frente a $\ge 25\%$ con rupturas `PELT-BIC` / `INST_EROSION_ANNUAL`) · **`REFUTADA`** ($> 85\%$ rechazan `H1a`, dominando `OU`/`CAR(2)` o saltos `PELT-BIC` / `INST_EROSION_ANNUAL`).
2. **`Q2` — Sincronización Digital Post-1996 con Escudo Anti-Hiperinflación `WDI` y Rival Anti-Incumbente:**
   - Enmascara `(exog_shock_flag & 1) == 1` + `+2` años y residualiza cada país sobre `wdi_macro_controls_v2_0.parquet`:
     $$I_{c,t} = \alpha_c + \beta_{1,c}\,\mathtt{wdi\_cpi\_asinh}_{c,t} + \beta_{2,c}\,\mathtt{wdi\_gdp\_growth\_pct}_{c,t} + \beta_{3,c}\,\mathtt{wdi\_unemp\_ilo\_pct}_{c,t} + \gamma_{1,c}\bar{\pi}^{\mathrm{asinh}}_t + \gamma_{2,c}\bar{g}_t + \varepsilon_{c,t}^{\mathrm{WDI}}$$
     *(usando `wdi_unemp_ilo_pct` en la ventana `1991–2025` sin concatenarlo jamás con `wdi_unemp_nat_pct` `1960–1990`, y el par homogéneo `(wdi_cpi_asinh, wdi_gdp_growth_pct)` al comparar `1996–2025` contra `<= 1995` para $\Delta R_{\mathrm{WDI}}$).*
   - Evalúa $R_{\mathrm{WDI}}(t)$, $\Delta R_{\mathrm{WDI}}$, `LOCO` ($\max_c p^{(-c)} \le 0.05$) y direccionalidad ideológica frente a derrotas oficialistas sincronizadas.
   - Veredictos: **`CONFIRMADA`** ($q_{\mathrm{BH}}(p_{\mathrm{sync}}^{\mathrm{WDI}}) \le 0.05 \land \Delta R_{\mathrm{WDI}} > 0$ con $q_{\mathrm{BH}} \le 0.05 \land \max_c p_{\mathrm{LOCO}} \le 0.05 \land$ supera castigo anti-incumbente) · **`MATIZADA`** (sincronización cruda colapsa tras residualizar `wdi_cpi_asinh`/PIB/desempleo OIT o buffer `+2a`, o solo regional / sensible a `LOCO`) · **`REFUTADA`** ($q_{\mathrm{BH}} > 0.05$ y $\Delta R_{\mathrm{WDI}} \le 0$).
3. **`Q3` — Espejo `ESP`–`COL` (`EXEC_APPROVAL_QUARTERLY` + `MARPOR_CABINET_SUPPLY`) y Contraste `Parl. Proporcional vs. Mayoritario vs. Presidencial`:**
   - `Q3A`: cruza `ESP:EXEC_APPROVAL_QUARTERLY` y `COL:EXEC_APPROVAL_QUARTERLY` en trimestres exactos (`0` interpolación; corroborado por `MARPOR_CABINET_SUPPLY` y `EAD_DYAD_APPROVAL_QUARTERLY`) con `CCF`, `MI` por cópula gaussiana, `PLV` y homomorfismo quiral contra `CAR(2)` independiente.
   - `Q3B`: permutación exacta de etiquetas constitucionales (`PARL_PROPORTIONAL`, `PARL_MAJORITARIAN`, `PRESIDENTIAL`) sobre $(\hat{\theta}_{\mathrm{OU}}, |L_z|, \mathrm{IQR}(\Delta\tilde{X}), |\Delta\mathrm{BIC}_{\mathrm{PELT}}|)$ en los 47 países vírgenes.
   - Veredictos: **`CONFIRMADA`** (`Q3A` $q_{\mathrm{BH}} \le 0.05$ + homomorfismo $\le 1.65$ **Y** `Q3B` $q_{\mathrm{BH}} \le 0.05$) · **`MATIZADA`** (solo `Q3A` o solo `Q3B` confirma $q_{\mathrm{BH}} \le 0.05$) · **`REFUTADA`** (ambos $q_{\mathrm{BH}} > 0.05$).
4. **`Q4` — Paradoja Calcificación–Rotación (`cabinet_episodes_v2_0.parquet` + `EXEC_APPROVAL_QUARTERLY`):**
   - `Arm 4B.1`: sobre `cabinet_episodes_v2_0.parquet` filtrando **`not caretaker_flag and not constitutional_pact_turnover and country_iso3 != "USA"`** ($N > 500$ episodios competitivos), estima el modelo cloglog con efectos fijos de país $\alpha_c$, control `enp_parliament_seats`, `minority_cabinet_flag`, `coalition_cabinet_flag` y auditoría por `source_kind` (`PARLGOV`/`DPI`), con permutación estratificada intra-país + *cluster bootstrap* por país.
   - `Arm 4B.2`: sobre `EXEC_APPROVAL_QUARTERLY` (`raw_net_approval_qtr` vs `exec_unsigned_tenure_qtr_sawtooth`), desdobla pendiente `4B.2a` ($\Delta\beta_{\mathrm{wear}} < 0$) y compresión intra-mandato `4B.2b` ($\delta_{\mathrm{IQR}} < 0$ en mandatos con $\ge 6$ trimestres).
   - Veredictos: **`CONFIRMADA`** (`4B.1` $\hat{\beta}_{\mathrm{era}}^{\mathrm{neto}} > 0$ con $q_{\mathrm{BH}} \le 0.05$ **Y** `4B.2b` $\hat{\delta}_{\mathrm{IQR}} < 0$ o `4B.2a`/`4A` con $q_{\mathrm{BH}} \le 0.05$) · **`MATIZADA`** (artefacto mecánico `ENP` donde $\hat{\beta}_{\mathrm{era}}^{\mathrm{crudo}} > 0$ se anula al controlar `enp_parliament_seats`, o confirmación de un solo brazo) · **`REFUTADA`** (ningún brazo supera $q_{\mathrm{BH}} \le 0.05$).
5. **`Q5` — Dos Pasos sobre `INST_EROSION_ANNUAL` (`-v2x_horacc`, `-v2x_libdem`), `PARTY_POLES_MARPOR` y `GARZIA_AFFECT_ELECTION`:**
   - Paso 1: $T_{\mathrm{Step1}} = \max(t_{\mathrm{DK}}(\hat{\gamma}), t_{\mathrm{DK}}(\hat{\theta}_+), t_{\mathrm{DK}}(\hat{\theta}_-))$ en el panel FE `S2_OOS` de Driscoll-Kraay (`FPR <= 0.05` bajo `N8_MONOTONE_COUPLED`).
   - Paso 2 (solo si Paso 1 confirma $q_{\mathrm{BH}} \le 0.05$): discrimina `SYMMETRIC_TWO_POLE_HORSESHOE` (`Lind-Mehlum` bilateral + $|A_{\mathrm{signed}}| \le 0.35$ o $0 \in \mathrm{IC}_{95\%}$) frente a `MONOPOLAR_OR_ASYMMETRIC_EROSION`. Si `confirmed_count == 0`, serializa `symmetry_holds = null`.
   - Veredictos: **`CONFIRMADA`** (Paso 1 $q_{\mathrm{BH}} \le 0.05$ en erosión y polarización/afecto + $\ge 20\%$ países + Paso 2 `SYMMETRIC_TWO_POLE_HORSESHOE`) · **`MATIZADA`** (Paso 1 $q_{\mathrm{BH}} \le 0.05$ + Paso 2 `MONOPOLAR_OR_ASYMMETRIC_EROSION` o disociación afecto vs `INST_EROSION_ANNUAL`) · **`REFUTADA`** (Paso 1 $q_{\mathrm{BH}} > 0.05$ y $< 10\%$ países, con `symmetry_holds = null`).
6. **`Q6` — Sismógrafo Causal *Walk-Forward* Estrictamente `Tipo A` (`F4`):**
   - Admite únicamente familias `Tipo A` puras (`EXEC_APPROVAL_QUARTERLY`, `ESP_CIS_SYMPATHY_QUARTERLY`, `GARZIA_AFFECT_ELECTION`, `MARPOR_CABINET_SUPPLY`, `PARTY_POLES_MARPOR`, `COL_ELECTORAL_COMPETITION`, `PARLGOV_COMPETITION`), lanzando **`CausalClassViolationError`** ante `EAD_DYAD_APPROVAL_QUARTERLY`, `GBR_POLICY_MOOD_ANNUAL`, `INST_EROSION_ANNUAL` o `VDEM`/`VPARTY` (`G3-V2-RT14`).
   - Evalúa prefijos $t_i < t_{\mathrm{break}} - 0.25\text{ a}$ con detrending OLS intra-ventana contra $\max(p_{\mathrm{OU2D}}, p_{\mathrm{N11}})$ y `AUROC_walkforward` de panel.
   - Veredictos: **`CONFIRMADA`** ($\ge 1$ serie `PRIMARY_BLIND` con $q_{\mathrm{BH}} \le 0.05$ en `F4` contra `N11` + `AUROC_walkforward > 0.65`, $p_{\mathrm{BC,panel}} \le 0.05$, falsas alarmas $\le 0.10$) · **`MATIZADA`** (contraste agregado de panel significativo o alertas solo en barómetros trimestrales `EXEC_APPROVAL_QUARTERLY`/`ESP_CIS_SYMPATHY_QUARTERLY`) · **`REFUTADA`** (`0` alertas $q_{\mathrm{BH}} \le 0.05$ y $p_{\mathrm{BC,panel}} > 0.10$).

---

## §4. Cámara `3B` `v2.0.1` (Fix `3B.2`) y Vectores Red Team (`G3-V2-RT1..RT20`)

1. **Fix exacto de `3B.2`:** construye `country_year_friction_lookup[(country_iso3, year_ref)]` desde `cabinet_episodes_v2_0.parquet` (`caretaker_flag == False`: gobierno dividido presidencial en `DPI` o `minority_cabinet_flag` / cohabitación / `enp_parliament_seats >= 3.5` en `ParlGov`), lo cruza por `year_ref` entero exacto hacia todas las familias del mismo país y emite `null` (`INSUFFICIENT_REGIME_VARIATION`) cuando $\min(n_{\mathrm{friction}}, n_{\mathrm{unified}}) < 3$ (jamás un `1.0` ficticio).
2. **Vectores Red Team `G3-V2-RT14..RT20` (actualizados a vocabulario `v2.0.1`):**
   - **`G3-V2-RT14`:** bloquea específicamente `EAD_DYAD_APPROVAL_QUARTERLY` (`signed_ead_smoothed_qtr`) y `GBR_POLICY_MOOD_ANNUAL` (`gbr_mood_right_50_minus_mood180u`) en `Q6` con `CausalClassViolationError`.
   - **`G3-V2-RT15`:** bloquea apertura de `ESP`, `COL`, `GBR >= 1996`, `cabinet_episodes_v2_0.parquet` completo o `wdi_macro_controls_v2_0.parquet` completo durante `Gate 2 v2.0` (`S2OOSQuarantineLeakError`).
   - **`G3-V2-RT16`:** verifica `<= 1` reloj/país en `F1` y bloquea `PARTY_POLES_MARPOR`, `GARZIA_AFFECT_ELECTION`, `INST_EROSION_ANNUAL`, `EAD_DYAD_APPROVAL_QUARTERLY` y `ESP_CIS_SYMPATHY_QUARTERLY` en `F1` (`FDRHygieneViolationError`).
   - **`G3-V2-RT17`:** verifica `AutoDowngradeTo3B` de `EXEC_APPROVAL_QUARTERLY` si `N10_v2` supera `FPR > 0.05` y `OracleFPRViolationError` si `N11` supera `FPR > 0.05`.
   - **`G3-V2-RT18`:** verifica `ParityMismatchError` si se intenta proyectar `(raw_net_approval_qtr, exec_exp_stock_qtr_d8yr)` como `conjugate_2d`, `ConstructValidityViolationError` sobre `COL` `1958–1974` con signo ideológico, y exclusión efectiva de `caretaker_flag == True` y `constitutional_pact_turnover == True` en `Q4 Arm 4B.1`.
   - **`G3-V2-RT19`:** verifica `0` entradas de `USA` en `PRIMARY_BLIND` y `CONTINUATION_S1_FULL` (`BENCHMARK_CALIBRADO_POST_STAGE1`).
   - **`G3-V2-RT20`:** verifica `CICLO_LOCAL_DETECTADO_NO_SUPERADO_FDR_GLOBAL`, `symmetry_holds = null` cuando `confirmed_count == 0` en `Q5`, y `null` honesto en `3B.2`.
