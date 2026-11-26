# Postmortem Técnico y Errata Verificada de PoliTopus (`Stage 1` · `Stage 2` · `Stage 3 Física B v3.0`)

> [!IMPORTANT]
> **Cierre Científico Consolidado e Inmutabilidad Criptográfica (`0` bytes modificados en artefactos sellados):**
>
> Este documento consolida el postmortem técnico definitivo del experimento **PoliTopus** tras completar sus tres etapas confirmatorias (`Stage 1 USA Pilot`, `Stage 2 Global 47 Países`, y `Stage 3 Física B v3.0` sobre los `44` países vírgenes), integrando todas las erratas forenses verificadas (**`E1–E13`**) y el diagnóstico exploratorio post-cierre sobre `dI/dt` y España (`CIS 1–10` vs. voto y desgaste ejecutivo), sin alterar un solo byte de los módulos congelados ni de los recibos sellados con `.sha256`.
>
> **Anclas selladas preservadas intactas:**
> - **`Stage 1 USA (v1.2)` (`tag: stage1-usa-v1.2-complete`):** `PREREGISTRO_v1.2_USA.json` (`SHA-256 = ebc38cda8c043daa...`)
> - **`Stage 2 Global (v2.0)`:** `PREREGISTRO_v2.0_GLOBAL.json` (`6a2ed2fce314eefa62f66da1b7614afd988671007fbd7d8c8808b60b347f036c`) · `3a_execution_receipt.json` (`b385f5da11db9d46482dfcaddf3175cf7a0c95ef9e0ed8e0f4c3d1e7f3ba0f92`) · `3b_emergence_scan.json` (`a1c52c8a916481fe525cb530c0a86cf0a45e30b79cea5453297269fe429ebf9d`) · `INFORME_STAGE2_GLOBAL.md` (`a807bf61...`)
> - **`Stage 3 Física B (`v3.0`)`:** [`docs/PREREGISTRO_v3.0_PHYSICS_B.json`](PREREGISTRO_v3.0_PHYSICS_B.json) (`0a5242b32440d92fdad9073b77c3ee7a68a2e5ae59f9600f8e1eb09303c2d499`) · [`3a_v3_execution_receipt.json`](../reports/physics_b_v3_global/chamber_3a/3a_v3_execution_receipt.json) (`6b949af82be89ee2d611f6a90f73a7fd69df347427f7f29512aeb484e1a983a8`) · [`INFORME_STAGE3_PHYSICS_B.md`](../reports/physics_b_v3_global/INFORME_STAGE3_PHYSICS_B.md) (`43b08a568e87...`)

---

## 1. Síntesis Científica Final de las `3` Etapas ("Ciencia antes que Dogma")

PoliTopus sometió a tres rondas de falsación preregistrada ciega (`48` democracias, calibración `1,000` MC a `FPR <= 0.05` / `0.035`) la intuición física de que la opinión pública y la alternancia democrática operan como un **oscilador armónico / resorte de Hooke con memoria o envejecimiento termostático**:

1. **`Stage 1 (USA Pilot, v1.2)` y `Stage 2 Global (47 Países Vírgenes, v2.0)`:** Refutaron la existencia universal de péndulos autónomos periódicos en cadencia electoral (`Q1_GLOBAL = MATIZADA` con solo `NOR` confirmado en `BH-FDR` `p=0.003, q=0.027`; `Q2`, `Q4`, `Q5`, `Q6` = `REFUTADA`; `Q3 = MATIZADA` por no rechazo Kruskal-Wallis sobre ruido rojo). Una auditoría forense de diagnóstico (`PoliTopus Diagnostic Studio`) expuso defectos reales en `v2.0` (`E1–E9`), por lo que se rediseñó la física como termostato híbrido continuo–discreto **`Física B v3.0`** con `R_cab - R_parl` centrado (`Tipo A`), Cox PH / Weibull FE real, prohibición de `s(t) * raw_net`, y `44` países aún vírgenes fuera del sandbox `{ESP, GBR, NOR, USA}`.
2. **`Stage 3 (Física B v3.0, 44 Países Vírgenes)` — Veredicto Definitivo:** El contraste único sellado ([`3a_v3_fdr_ledger.json`](../reports/physics_b_v3_global/chamber_3a/3a_v3_fdr_ledger.json)) activó los *kill-switches* **`KS-MARKOV = True`** y **`KS-TOTAL = True`** (`1/5` mecanismos direccionales confirmados):

| ID | Hipótesis (`v3.0`) | `M` Vírgenes | Estimación (`IC95%`) | `p_cal` | `q_BH` | Veredicto Sellado |
| :--- | :--- | :---: | :--- | ---: | ---: | :---: |
| `PB-1` | `H_B1a` Desgaste aprobación intralegislatura | `21` | **`-3.0770 pts/año`** (`[-4.46, -1.70]`, `t=4.65`) | `0.0010` | **`0.0030`** | **`MATIZADA`** (`H_B1`: base sí, Hooke no) |
| `PB-2` | `H_B1b` Proporcionalidad Hooke desgaste (`θ₂`) | `9` | `+8.0763 pts/año` (`[-3.05, +19.20]`, `p_wild=0.045`) | `0.0664` | `0.1327` | *(no supera `α=0.020`; `V-Party M=14`: `+4.78, p=0.108`)* |
| `PB-3` | `H_B2` Envejecimiento Weibull (`k > 1`, parl.) | `18` | `k_hat = 1.048`, `k_bc = 0.899` (`[0.82, 1.32]`) | `0.8240` | `1.0000` | **`REFUTADA`** (`KS-MARKOV = True`) |
| `PB-4` | `H_B3a` Pérdida voto creciente con duración | `18` | `ψ_tenure = -0.119` (`[-0.36, +0.13]`, signo opuesto) | `1.0000` | `1.0000` | **`REFUTADA`** *(pese a coste plano **`-5.35 pp`, `p=3e-5`**)* |
| `PB-5` | `H_B3b` Pérdida voto Hooke por `|E_4|` | `18` | `ψ_Hooke = -2.182` (`[-6.79, +2.43]`, signo opuesto) | `1.0000` | `1.0000` | **`REFUTADA`** |
| `PB-6` | `H_B4` Cambio supervivencia `post-1996` (Cox PH) | `44` | **`β = -0.410`, `HR = 0.6635`** (`t_LW = -5.07`, refuta `HR>1`) | `0.0010` | **`0.0030`** | **`CONFIRMADA`** *(Weibull `HR=0.670, p=0.001`)* |

3. **Conclusión Física Integrada (tras descomposición post-hoc de `H_B4` en [`POSTHOC_H_B4_DECOMPOSITION_V3.md`](POSTHOC_H_B4_DECOMPOSITION_V3.md)):**
   Las democracias contemporáneas evaluadas **no exhiben osciladores armónicos ni fuerza restauradora acumulativa de Hooke con memoria**: obedecen a un régimen de **fricción constante sin memoria** (`-3.08 pts/año` de desgaste intralegislatura, `-5.35 pp` fijos de coste electoral de gobernar y alternancia markoviana `k_bc = 0.90`). Asimismo, la aparente "paradoja post-1996" (`H_B3` `-2.08 pp` vs `H_B4` `HR = 0.6635`) resultó ser un artefacto de línea base `1900–1974` + tendencia secular + anomalías de codificación (`E10–E12`), concentrándose cualquier reducción real del hazard parlamentario en supervivencia temprana (`1–2.5 yr`) de gabinetes en minoría en `4` casos europeos.

---

## 2. Resumen de Resultados Sellados de `Stage 2 Global (v2.0)` y Estado Post-Auditoría

| Pregunta | Veredicto Sellado (`Stage 2 3A`) | Resultado Empírico Principal | Estado Post-Auditoría |
| :--- | :---: | :--- | :--- |
| `Q1_GLOBAL` | **`MATIZADA`** | `1/33` relojes (`NOR`, `p_GLS=0.003`, `q_BH=0.027`, `T=16.53a`, Hooke `L1_DAMPED_2ND`); `21/33` `L0_OU1D`; `22/33` bajo `SAFEGUARD-3`. | **Válido**, condicionado por sesgo `RILE` crudo (`E2`) y cadencia/1-paso `WSINDy` (`E9`). |
| `Q2_GLOBAL` | **`REFUTADA`** | `0/3` cestas sobreviven `BH-FDR` (`LATAM_18` nominal `p=0.0214`, `q=0.0642`; `WEST_22` colapsó a `7` años comunes). | **Válido en refutación global**, pero diagnósticos afectados por `E7` (*key mismatch*, código muerto y mezcla de fases `3/3` cestas). |
| `Q3_GLOBAL` | **`MATIZADA`** | `Q3A ESP-COL` independiente (`n=55` trim. EAD); `Q3B` Kruskal-Wallis `H=2.559, p=0.276` sobre medianas de ruido rojo. | **Válido**, con baja potencia `n=4` mayoritarios. |
| `Q4_GLOBAL` | **`REFUTADA`** | `0/4` brazos (`Arm 4B.1` dio `beta_era_net = -3.22493, IC95%=[-2.925, -1.996]`; `Arm 4B.2` `delta_wear=+0.060`, `delta_iqr=+2.297`). | **`Arm 4B.1` INVALIDADO por `E1` (separación completa)** — resuelto en **`Stage 3 H_B4`**; `Arm 4B.2` válido. |
| `Q5_GLOBAL` | **`REFUTADA`** | `0/85` individuales + `0/2` paneles Driscoll-Kraay (`erosión p=0.311`, `polarización p=0.326`, `-v2x_libdem p=0.455`). | **`85` individuales válidos; paneles Driscoll-Kraay invalidados por `E8` (mezcla `std(i_dm)`).** |
| `Q6_GLOBAL` | **`REFUTADA`** | `0/9` alertas CSD Tipo A bajo nulo compuesto `N11/OU2D` (`COL` `tau=+1.0`, `p_comp=0.117`, `q_BH=0.809`). | **Válido.** |

*(Ver síntesis de `3B+` en [`3b_deep_dive_post_seal.md`](../reports/gate3_stage2_global/chamber_3b/3b_deep_dive_post_seal.md): `5/5` países solapados de `3B.6` se alisan a `L0_OU1D` en cadencia electoral `3A`; `21/23` países + `USA` exhiben pendiente `galtan` positiva; `841` rupturas `Tipo B` vs `20` `Tipo A` [`42.05x` crudo, `13.32x` por serie].)*

---

## 3. Catálogo Completo de Erratas Forenses Verificadas (`E1` – `E13`)

### Errata `E1` (CRÍTICA — Bug de Separación Completa en `Stage 2 Q4 Arm 4B.1`)
- **Ubicación:** [`politopus/panel_fe_v2.py`](../politopus/panel_fe_v2.py) líneas `97–116` (`_build_cloglog_design` / `fit_cloglog_panel_fe_enp`).
- **Mecanismo:** Regresó `y = turnover_or_termination_event` sobre `era_post1996_flag` (`cloglog(P(y=1))`) en vez de modelar `episode_duration_yr` con censura por la derecha: `100 %` de los episodios pre-1996 ya concluyeron (`y=1`) y `100 %` de los episodios censurados (`y=0`) caen en `post-1996`, forzando $\hat\beta_{\text{era}} = -3.22493$ fuera de su propio `IC95% = [-2.92549, -1.99598]`.
- **Reproducción forense (`N5_CENSORING_SEPARATION_TRAP`, $\beta_{\text{era,true}} = 0.0$):** el estimador congelado dio mediana `-3.009` (`n=30`); el estimador Cox PH estratificado `v3.0` (`scripts/physics_b_v3_panel.py`, `1,000` MC) dio mediana **`-0.0020`** (`FPR = 0.0130` bilateral `PB-6`) y Weibull FE dio **`-0.0034`** (`FPR = 0.0130`).

### Errata `E2` (SIGNIFICATIVA — Sesgo Estructural Izquierdo del `MARPOR RILE` Sin Centrar)
- **Ubicación:** Canal `cab_rile_weighted` crudo (`R_cab > 0` vs `< 0`) en `Stage 2` y ablación de `scripts/pilot_physics_b.py`.
- **Mecanismo:** En democracias europeas de posguerra, la media parlamentaria de `RILE` está desplazada a valores negativos; usar `sign(R_cab)` clasificó al `76.9 %` de gobiernos en `ESP` (incluyendo **Rajoy 2011/2016**), al `90.0 %` en `NOR` (**Solberg 2013**) y en `GBR` a **Cameron 2015 / May 2017** como izquierda y a **Blair 1997/2001** como derecha.
- **Solución `v3.0` (causal `Tipo A`):** Centrado parlamentario contemporáneo $\Delta R(t_e) = R_{\text{cab}}(t_e) - R_{\text{parl}}(t_e)$ (`ESP: 53.8%` negativos, `5` giros; `GBR: 42.9%`, `7` giros; `NOR: 60.0%`, `8` giros).

### Errata `E3` (CRÍTICA DE PILOTO — Artefacto Mecánico `s(t) * raw_net`)
- **Ubicación:** [`scripts/pilot_physics_b.py`](../scripts/pilot_physics_b.py) línea `1765` (`new_signed_pure = proj_c["s"] * raw_net`).
- **Mecanismo:** Multiplicar una serie de aprobación sin signo que simplemente decae cada mandato sin ideología ($\theta_2 = 0$) por $s(t) \in \{-1, +1\}$ fabrica saltos y pendientes que imitan un termostato (`Skill_OOS = +0.111`, `beta = +0.667`, `C_reg = 1.0`, y en `N2_CONST_FRICTION_NO_HOOKE` mediana espuria `beta_thermo = +0.2119`, `40.0% > +0.25`).
- **Solución `v3.0`:** Prohibición dura por código (`SignMultiplicationBannedError` en `scripts/physics_b_v3_panel.py` y `vault_loader_v3.py`).

### Errata `E4` (CRÍTICA DE PILOTO — Bug Bienal Midterm en `USA_HOUSE_POST1933` y Límites de Mandato)
- **Ubicación:** [`scripts/pilot_physics_b.py`](../scripts/pilot_physics_b.py) líneas `990` y `1698`.
- **Mecanismo:** Emparejó elecciones bienales de la Cámara con alternancias de Casa Blanca (constitucionalmente imposibles en *midterms*) frente a un nulo Markov que sí alterna cada 2 años (`beta_haz = +0.870, p = 0.050`).
- **Solución `v3.0`:** `StratificationGuardError` *fail-closed* exige `is_executive_contest == True` y restringe `H_B2` primario a `PARL_NO_TERM_LIMIT` (`M = 18`).

### Errata `E5` (MODERADA DE PILOTO — `dv_pres` No Usado / Alineación de Partido en `USA` y `Psi_3a = 0.050`)
- **Ubicación:** [`scripts/pilot_physics_b.py`](../scripts/pilot_physics_b.py) líneas `1674–1680`.
- **Mecanismo:** Pasó el nivel `v_pres` en lugar del cambio de cuota del mismo partido y `Psi_3a` tocó el borde `0.050`.
- **Solución `v3.0`:** Corregido en `app/physics_b_inspector.py` (`0.5 * (margen_k - margen_propio_{k-1})`, `mean = -2.43 pp` en `USA`) y en `H_B3` (`ConstructValidityErrorV3`, Wild Cluster Bootstrap-t `Webb-6`, `FPR = 0.010–0.026` a `1,000` MC).

### Errata `E6` (LIMITACIONES ESTRUCTURALES DOCUMENTADAS DE `Stage 2`)
1. Subpotencia de `22/33` relojes cortos `F1` (`SAFEGUARD-3`, `INCONCLUSO_BAJO_FRONTERA`), motivando el diseño de panel `v3.0`.
2. Colapso de intersección exacta sin interpolación en `Q2 WEST_22_BALANCED` a `7` años (`1993–1999`).
3. Auto-degradación `3B.6` (`N10_v2 FPR = 0.052 > 0.050`).
4. Desigualdad de Jensen en `3B.3 MEX` (`4` elecciones, `mean(galtan_share) = 0.481 < 0.50`).

### Errata `E7` (CRÍTICA — *Key Mismatch*, Código Muerto y Mezcla de Constructos de Fase en `Stage 2 Q2_GLOBAL`)
- **Ubicación:** [`politopus/gate3_v2/manifesto_q2_v2.py`](../politopus/gate3_v2/manifesto_q2_v2.py) líneas `41–46`, `63–144`, `209–246`, `268–269`, `293`; [`politopus/sync_v2.py`](../politopus/sync_v2.py) líneas `57–94`, `291–309`, `333–387`; [`politopus/planes_v2.py`](../politopus/planes_v2.py) líneas `176–186`; [`politopus/planes.py`](../politopus/planes.py) líneas `73–81`.
- **Mecanismos:** (1) `manifesto_q2_v2.py` consulta `"max_p_loco_wdi_masked"`, `"r_raw"` y `"collapsed_under_wdi_shield"`, inexistentes en `sync_v2.py` (`"r_raw_mean"`, `"max_loco_p"`), forzando `triple_shield_gates_ok = False` y `collapsed_macro_illusion_baskets = []` pese al colapso de `CEE_8` (`0.6779 -> 0.3701`); (2) `delta_r_wdi_digital = None` (`< 6` años pre-1996 en `3/3` cestas) y `anti_incumbent_mean_pairwise_corr = None` (campo `"incumbent_net_eval"` jamás adjuntado); (3) **las `3/3` cestas mezclan** `EAD` (`conjugate_2d`, aprobación × stock) con `VDEM_IDEOL` (`ideology_polarization`, ideología × derivada) dentro del mismo parámetro de Kuramoto (`WEST_22`: `9 EAD + 10 VDEM`; `LATAM_18`: `13 EAD + 4 VDEM`; `CEE_8`: `1 EAD + 6 VDEM`). El veredicto `Q2 = REFUTADA` no se invierte por `q_BH = 0.0642` ni por `7` años comunes en `WEST_22`.

### Errata `E8` (CRÍTICA DE PANEL — Mezcla de Escalas `std(i_dm)` Global en `Stage 2 Q5_GLOBAL` Driscoll-Kraay)
- **Ubicación:** [`politopus/panel_fe_v2.py`](../politopus/panel_fe_v2.py) líneas `540–552`, `579–587`; [`politopus/gate3_v2/manifesto_q5_v2.py`](../politopus/gate3_v2/manifesto_q5_v2.py) líneas `42–57`, `165–201`, `236–339`.
- **Mecanismo:** Apila `MARPOR` (`[-100, +100]`) junto a `VDEM_IDEOL` (`[-2, +2]`) y divide por un único `np.std(i_dm, ddof=1)` global (L549, L551), atenuando el término cuadrático de `V-Dem` por **`400–600×`** (análogo en `sy = np.std(y_dm)` sobre `polarization_affect_panel` y `-v2x_libdem p=0.455`). Los **`85` contrastes individuales por país** estandarizan serie por serie y permanecen **limpiamente nulos (`0/85`)**.

### Errata `E9` (MODERADA/SIGNIFICATIVA — Selección `WSINDy 1D/2D` y Alerta Sin Signo en `Stage 2 Q1 F7`)
- **Ubicación:** [`politopus/wsindy.py`](../politopus/wsindy.py) líneas `147–175`, `270–289` (L277 `or` unidireccional), `588–633`, `681–725`; [`politopus/gate3_v2/manifesto_q1_v2.py`](../politopus/gate3_v2/manifesto_q1_v2.py) líneas `40–89`, `92–133`, `254–255`.
- **Mecanismo:** En 1D faltó verificar `c_1 < 0` en L683 / `_reclassify_1d_2nd_library`, y el `BIC` a 1 paso con `v_causal` ruidosa rechazó `d²I/dt² = -0.1235 I` en `USA_MOOD_QUARTERLY` (`+61.34` BIC vs `0.0002` de `L0_OU1D`) pese a ciclo confirmado `4/4`. En `Q1 F7`, `"31/33"` alertas provienen de `31/32` rupturas `PELT` históricas sin signo en `1900–2025` (`12/31` pre-1970: `GBR 1919.5`, `NZL 1920.5`, `CAN 1945.5`, `FIN 1946.5`, `FRA 1959.5`) frente a solo **`7/33`** excedencias reales del umbral moderno `q99` (`CZE, DEU, GRC, LUX, PRT, SVK, VEN`).

### Erratas `E10–E12` (HALLAZGOS POST-HOC DE CAPA DE DATOS EN `Stage 3 H_B4`)
Documentadas en detalle en [`docs/POSTHOC_H_B4_DECOMPOSITION_V3.md`](POSTHOC_H_B4_DECOMPOSITION_V3.md):
- **`E10` (`ParlGov 1900–1944`):** [`etl/connectors/parlgov.py`](../etl/connectors/parlgov.py) carece de filtro `>= 1945`; `314 / 785` episodios pre-1996 (`40.0 %`, `med = 1.017 yr`) corresponden a `1900–1944` (y explican la mitad electoral `H_B3 = -2.08 pp`, que cae a `-0.575 pp, p = 0.533` en `>= 1975`).
- **`E11` (`DPI_18` Dictaduras `enp_NaN` y Segmentación `BOL 2006–2023`):** [`etl/connectors/dpi.py`](../etl/connectors/dpi.py) L299–317 asigna `minority=False, coalition=False` sobre `26` dictaduras/golpes con congreso cerrado (`enp = NaN` imputado en `physics_b_v3_panel.py` L1599–1600), invirtiendo el signo de `coalition` (`-0.462, p = 0.001`), mientras `BOL 2006–2023` (`dur = 18 yr, ev = 0`) no parte `2019–2020`. En `>= 1985` sin `{BOL, NIC, VEN}`, `DPI_18` da **`HR = 1.0005 (p = 0.998)`**. *(No se inspeccionó `DPI2023.csv` crudo.)*
- **`E12` (`FRA` `quinquennat` post-2002):** codifica `5` gabinetes interinos de `0.08–0.11 yr` (mayo→junio entre elección presidencial y legislativa en `2002–2022`) con `caretaker_flag = False`. Excluida ya correctamente de `H_B2`/`WEST_PARL_16` por estrato `SEMI_PRES_EXEC_LIMIT`.

### Errata `E13` (SIGNIFICATIVA — Reponderación `MARPOR` y Constructo en `ESP_CIS_SYMPATHY_QUARTERLY`)
- **Ubicación:** [`etl/connectors/esp_cis.py`](../etl/connectors/esp_cis.py) (`ch0 = net_bloc_sympathy_right_minus_left`, `ch2 = exec_exp_stock_qtr_d3yr`).
- **Mecanismo:**
  1. `ch0` utiliza exclusivamente `vote_intention` (no `party_sympathy`, que en el cuestionario del CIS solo se formula a indecisos y resulta nulo: `p = 0.705`) ponderado dinámicamente por `tanh(MARPOR_rile(t_e <= t) / 25)`.
  2. Cada vez que entra un nuevo manifiesto electoral `MARPOR`, los pesos saltan de golpe: los `10` pasos trimestrales que cruzan una elección (`1993–2019`) exhiben `mean|dy| = 15.89` (**`10.7×`** los pasos intra-legislatura, `1.48`), concentran el **`91.8 %`** (`87.2 %` en las `8` elecciones no-*caretaker*) de `sum(dy²)` y correlacionan **`r = +0.980`** con `ΔMARPOR`. Este artefacto de reponderación explica íntegramente las `11` rupturas `PELT-BIC` de `ESP_CIS` (**`55 %`** de todas las rupturas `Tipo A` de `Stage 2`).
  3. Además, `ch2` (`exec_exp_stock_qtr_d3yr`) hereda `cab_rile_weighted < 0` para Rajoy (`2011: -3.45`, `2016: -4.25`), replicando la misma `Errata E2` del `RILE` sin centrar.

---

## 4. Hallazgo Exploratorio Post-Cierre: Diagnóstico de `dI/dt` y Cadena Causal en España (`CIS 1–10` vs. Voto `ch0` y Desgaste Ejecutivo, `1985–2026`, Sandbox `ESP`)

> [!NOTE]
> **Etiqueta Epistémica: `NOTA_EXPLORATORIA_POSTCIERRE_SANDBOX_ESP`**
>
> Análisis diagnóstico realizado tras el cierre de `Stage 3` exclusivamente sobre el sandbox ya abierto (`ESP` y series `USA` de `Stage 1`). **No** altera ningún veredicto confirmatorio sellado ni reabre los `44` países vírgenes.

### 4.1 Diagnóstico de Primera Derivada (`dI/dt`): Cero Inercia Predictiva en `Tipo A`
- **`dI/dt` univariada no aporta inercia predictiva fuera de muestra en ninguna serie `Tipo A`:** `OU-1D` vence a `CAR(2)` en `ESP_CIS` (`+0.009`), `USA_GALLUP` (`-0.127`), `USA_ANES` (`-1.49`) y `USA_HOUSE` (`-0.36`).
- **Artefacto de suavizado bilateral en `Tipo B`:** el *momentum* aparente de `USA_MOOD` (`Tipo B`) es exactamente simétrico bajo inversión temporal (`forward = +0.027` vs. `reversed = +0.027`), confirmando que procede del filtro *dyad-ratios* bilateral y no de una flecha causal física.
- **Ruido de alta frecuencia y ceguera de `V-Dem`:** entre el **`73 %` y el `86 %`** de `Var(dI/dt)` es ruido de período `< 2` años; en `V-Dem`, `SNR(dI/dt) = 0.00` en horizontes de `1–4` años.
- **1.º momento vs. 2.º momento (`USA_VOTEVIEW`):** el centroide ideológico es sub-difusivo (`VR(16) = 0.09–0.20`), mientras que la **polarización legislativa (2.º momento)** deriva de forma super-difusiva (`VR(16) = 1.52`).

### 4.2 España (`1989Q4–2023Q1`): Movimiento `5/5` Contra el Gobierno en Voto y Autoubicación `CIS 1–10`
Al enmascarar los `10` saltos electorales de reponderación `MARPOR` (`E13`), **tanto el balance partidista (`ch0` / `PP − PSOE`) como la autoubicación ideológica ciudadana pura `CIS 1–10`** (media y `R(7–10) − L(1–4)`) se desplazan **`5/5` veces en sentido contrario al signo del gobierno**, con magnitud estandarizada comparable:
- Pendiente estandarizada: **`b/SD = -0.097`** en `CIS 1–10`, **`-0.101`** en `R(7–10) − L(1–4)` y **`-0.100`** en `PP − PSOE`.
- Desplazamientos acumulados por mandato (entre `1.2` y `3.2 SD`): **González** `+2.19 SD`, **Aznar** `-1.24 SD`, **Zapatero** `+2.74 SD`, **Rajoy** `-3.21 SD`, **Sánchez (`<= 2023Q1`)** `+1.88 SD`.

### 4.3 Cuatro Pruebas Decisivas: El Motor Causal Es el Desgaste Ejecutivo, No un Péndulo Ideológico Autónomo
1. **Condicionamiento por aprobación en barómetros CIS independientes (`h = 8`):** cuando la aprobación gubernamental sube (`Δapp > 0`), `CIS 1–10` **deja de oponerse y se mueve a favor del gobierno** (`-0.0608` con `GovApp`, `-0.0435` con `PM_conf`, `-0.0398` con `EAD`), mientras que el intercepto en `Δapp = 0` es estadísticamente indistinguible de cero (`+0.003` a `+0.010`, `p = 0.42–0.84`).
2. **Variables instrumentales `2SLS-IV` sin error de medición compartido (`F = 46–51`):** `GovApp` absorbe el **`107–112 %`** (`p = 0.84–0.87`) y `PM_conf` el **`67–84 %`** (`p = 0.40–0.72`) del efecto aparente sobre `CIS 1–10`; en sentido inverso, el desgaste ejecutivo **sobrevive al `66–76 %`** tras desatenuar y controlar por `CIS 1–10` (`p = 0.0004–0.001`).
3. **Secuencia temporal en luna de miel (Año 1):** `PM_conf` (`5.0×`) y `PP − PSOE` (`3.1×`) colapsan primero durante el primer año de mandato, mientras que `CIS 1–10` exhibe **cero pico de luna de miel** (`p = 0.775`).
4. **Kalman State-Space MLE exacto:** bajo modelado explícito del ruido de observación y la dinámica latente, `CIS 1–10` no rechaza `b = 0` (`1989–2023: p = 0.148`; `1985–2026: p = 0.629`).

- **Límite empírico honesto:** con series agregadas del CIS (sin microdatos individuales de panel), no es posible descomponer si el desplazamiento agregado de `CIS 1–10` refleja un cambio real de etiqueta entre votantes moderados (`b4 ↔ b7–10`) o no-respuesta diferencial asociada al desencanto con el partido en el poder.
