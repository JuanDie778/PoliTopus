# Postmortem Técnico y Errata Verificada de `Stage 2 Global (v2.0)` y Piloto `Física B` (BORRADOR)

> [!IMPORTANT]
> **Inmutabilidad Criptográfica (`0` bytes modificados en artefactos sellados):**  
> Este borrador documenta hallazgos confirmatorios, limitaciones estructurales y erratas forenses verificadas en el código de `Stage 2 (v2.0)` y del piloto sandbox `scripts/pilot_physics_b.py` **sin alterar un solo byte** de `Stage 1 (USA)`, `Stage 2 Global` (`reports/gate3_stage2_global/**`), `docs/PREREGISTRO_v2.0_GLOBAL.json` ni los `20` módulos congelados de `politopus/`.  
> **Anclas selladas preservadas intactas:**
> - `PREREGISTRO_v2.0_GLOBAL.json`: `SHA-256 = 6a2ed2fce314eefa62f66da1b7614afd988671007fbd7d8c8808b60b347f036c`
> - `3a_execution_receipt.json`: `SHA-256 = b385f5da11db9d46482dfcaddf3175cf7a0c95ef9e0ed8e0f4c3d1e7f3ba0f92`
> - `3b_emergence_scan.json`: `SHA-256 = a1c52c8a916481fe525cb530c0a86cf0a45e30b79cea5453297269fe429ebf9d`

---

## 1. Síntesis de Resultados Sellados de `Stage 2 Global (v2.0)`

En `Stage 2 Global` (`47` países vírgenes no-USA, `USA` segregado como `BENCHMARK_CALIBRADO_POST_STAGE1` con `0` entradas en `BH-FDR`), el motor congelado `v2.0.4` emitió los siguientes veredictos confirmatorios (Cámara `3A`):

| Pregunta | Veredicto Sellado (`3A`) | Resultado Empírico Principal | Estado Post-Auditoría |
| :--- | :---: | :--- | :--- |
| `Q1_GLOBAL` | **`MATIZADA`** | `1/33` relojes (`NOR`, `p_GLS=0.003`, `q_BH=0.027`, `T=16.53a`, Hooke `L1_DAMPED_2ND`); `21/33` `L0_OU1D`; `22/33` bajo `SAFEGUARD-3`; `31/33` alertas F7. | **Válido en `F1`**, condicionado por sesgo `RILE` crudo (Errata `E2`), cadencia electoral (`E6`), sesgo conservador/criterios de `WSINDy` 1D–2D y alertas `Q1 F7` infladas (`31/33` por `PELT` 1900–2025 sin signo vs `7/33` `q99`, Errata `E9`). |
| `Q2_GLOBAL` | **`REFUTADA`** | `0/3` cestas sobreviven `BH-FDR` (`LATAM_18` nominal `p=0.0214`, `q=0.0642`, `max_loco_p=0.0658`; `CEE_8` colapsa bajo WDI `p=0.001→0.291`; `WEST_22` en `7` años comunes). | **Degradado / parcialmente invalidado por Errata `E7`:** *key mismatch* fuerza `triple_shield_gates_ok=False` y `collapsed_macro_illusion_baskets=[]`, código muerto en salto digital y rival anti-incumbente (`None`), y mezcla de fases incompatibles (`EAD` × `VDEM_IDEOL`) en las `3/3` cestas (más ventana `WEST_22` `E6`). |
| `Q3_GLOBAL` | **`MATIZADA`** | `Q3A ESP-COL` independiente (`n=55` trim. EAD); `Q3B` Kruskal-Wallis `H=2.559, p=0.276` sobre medianas de ruido rojo. | **Válido**, con baja potencia `n=4` mayoritarios. |
| `Q4_GLOBAL` | **`REFUTADA`** | `0/4` brazos (`Arm 4B.1` dio `beta_era_net = -3.22493, IC95%=[-2.925, -1.996]`; `Arm 4B.2` `delta_wear=+0.060`, `delta_iqr=+2.297`). | **`Arm 4B.1` INVALIDADO por Errata `E1` (separación completa)**; `Arm 4B.2` permanece válido. |
| `Q5_GLOBAL` | **`REFUTADA`** | `0/85` individuales + `0/2` paneles agrupados en `F3 BH-FDR` (`0/87`); paneles Driscoll-Kraay erosión (`p=0.311`) y polarización (`p=0.326`) sin herradura universal. | **`85` tests individuales por país VÁLIDOS y limpiamente nulos (`0/85`)**; **`2` paneles agrupados Driscoll-Kraay INVALIDADOS por Errata `E8`** (estandarización global `std(i_dm)` atenúa `VDEM_IDEOL` `400–600×`). |
| `Q6_GLOBAL` | **`REFUTADA`** | `0/9` alertas CSD Tipo A bajo nulo compuesto `N11/OU2D` (`COL` `tau=+1.0`, `p_comp=0.117`, `q_BH=0.809`). | **Válido.** |

En Cámara `3B+` (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`, [`3b_deep_dive_post_seal.md`](../reports/gate3_stage2_global/chamber_3b/3b_deep_dive_post_seal.md)):
- **Desbloqueo por cadencia:** `5/5` países solapados que muestran física acoplada 2D Hooke/Nonlinear en trimestral `3B.6` (`CHE, DEU, ESP, GBR, PRT`) se alisan a `L0_OU1D` en cadencia electoral `3A F1`.
- **Rotación cultural `3B.3`:** `21/23` países vírgenes + `USA` exhiben pendiente `galtan` positiva (`NLD` único cruce inequívoco `0.545`; `MEX` disparado por desigualdad de Jensen sobre `4` elecciones).
- **Asimetría `Tipo A` vs `Tipo B` (`3B.4`):** `841` rupturas `Tipo B` vs `20` `Tipo A` (`42.05x` crudo, `13.32x` por serie; `0` rupturas electorales `Tipo A` en `2016–2026` vs `116` `Tipo B` y `33/33` anomalías de nivel `2024–2025` en V-Dem).

---

## 2. Catálogo de Erratas Forenses Verificadas (`E1` – `E9`)

### Errata `E1` (CRÍTICA — Bug de Separación Completa en `Stage 2 Q4 Arm 4B.1`)
- **Ubicación exacta:** [`politopus/panel_fe_v2.py`](../politopus/panel_fe_v2.py) líneas `97–116` (`_build_cloglog_design` / `fit_cloglog_panel_fe_enp`).
- **Mecanismo del error:** La función regresó el indicador binario de evento a nivel de episodio `y = turnover_or_termination_event` sobre `era_post1996_flag` (`cloglog(P(y=1))`) en lugar de modelar el **tiempo de supervivencia** `episode_duration_yr` con censura por la derecha (o expandir cada episodio en intervalos discretos persona-periodo). En una tabla histórica de gabinetes cerrada en `2024–2025`:
  - **100 %** de los gabinetes históricos iniciados `pre-1996` ya concluyeron (`y = 1`, censura `= 0%`).
  - **100 %** de los episodios censurados (`y = 0`, gabinetes aún activos al cierre de la base) caen exclusivamente en `era_post1996_flag == 1`.
  - Regresar el indicador de censura `y` sobre `era_post1996_flag` produce **separación cuasi-completa administrativa**, forzando artificialmente $\hat\beta_{\text{era}} \ll 0$.
- **Evidencia en `Stage 2` sellado:** `INFORME_STAGE2_GLOBAL.md` (L120–121) reportó `pooled beta_era_net = -3.22493` con `IC95% = [-2.92549, -1.99598]` (nótese que el punto estimado queda incluso fuera de su propio intervalo bootstrap por sesgo de separación; `PARLGOV = -3.9985`, `DPI = -3.1785`).
- **Reproducción forense cuantitativa (datos sintéticos `N5_CENSORING_SEPARATION_TRAP`, $\beta_{\text{era,true}} = 0.0$ exacto):**
  - Estimador congelado `fit_cloglog_panel_fe_enp` (`n = 30` réplicas): mediana **`beta_era = -3.009`** (mín. `-3.163`) — reproduce casi al decimal el `-3.22` de `Stage 2` cuando el efecto real es **cero**.
  - Nuevo estimador `v3.0` Cox PH estratificado (`scripts/physics_b_v3_panel.py`, `1,000` réplicas, `B = 199`, Score Wild Bootstrap centrado): mediana **`-0.0020`**, `FPR = 0.0180`.
  - Nuevo estimador `v3.0` Weibull FE con censura real (`1,000` réplicas): mediana **`-0.0034`**, `FPR = 0.0130`.
- **Acción correctiva:** No se modifica `politopus/panel_fe_v2.py` (congelado). El estimador `Arm 4B.1` de `Stage 2` debe marcarse en el manuscrito como **inválido por artefacto de censura administrativa**, y su hipótesis científica (`Pre-1996 vs Post-1996`) se re-especifica limpiamente en `v3.0` `H_B4` con Cox PH + Weibull FE real.

---

### Errata `E2` (SIGNIFICATIVA — Sesgo Estructural Izquierdo del `MARPOR RILE` Sin Centrar)
- **Ubicación:** Canal `cab_rile_weighted` crudo (`R_cab > 0` vs `< 0`) empleado en `Stage 2` y en la ablación sin centrar de `scripts/pilot_physics_b.py`.
- **Mecanismo:** En democracias europeas de posguerra, la escala `MARPOR RILE` está desplazada estructuralmente hacia valores negativos debido a la alta saliencia de gasto social/Estado de bienestar en todos los partidos. Usar `sign(R_cab)` clasifica gobiernos conservadores como «izquierda»:
  - `ESP`: `76.9%` negativos crudos; clasifica a **Rajoy 2011 y 2016 (PP)** como negativos.
  - `GBR`: clasifica a **Cameron 2015 y May 2017 (Conservative)** como negativos y a **Blair 1997/2001 (Labour)** como positivos.
  - `NOR`: `90.0%` negativos crudos (`4` giros); clasifica a **Solberg 2013 (Høyre)** como negativa.
- **Solución causal `v3.0` (cero *look-ahead*):** Centrado parlamentario contemporáneo $\Delta R(t_e) = R_{\text{cab}}(t_e) - R_{\text{parl}}(t_e)$ (`ESP: 53.8%`, `5` giros; `GBR: 42.9%`, `7` giros; `NOR: 60.0%`, `8` giros; `USA: 60.9%`, `9` giros), verificado en `tests/test_pilot_physics_b.py` y visible elección por elección en la pestaña **"Física B"** de PoliTopus Studio.

---

### Errata `E3` (CRÍTICA DE PILOTO — Artefacto Mecánico `s(t) * raw_net`)
- **Ubicación:** [`scripts/pilot_physics_b.py`](../scripts/pilot_physics_b.py) línea `1765` (`new_signed_pure = proj_c["s"] * raw_net`).
- **Mecanismo:** Si una serie de aprobación ejecutiva sin signo (`raw_net`) simplemente decae dentro de cada mandato de forma idéntica sin depender en absoluto de la ideología ($\theta_2 = 0$), multiplicarla por $s(t) \in \{-1, +1\}$ genera mecánicamente:
  - saltos abruptos de signo opuesto en cada alternancia, y
  - pendientes descendentes cuando $s = +1$ y ascendentes cuando $s = -1$, imitando un termostato ideológico perfecto (`Skill_OOS = +0.111`, `beta = +0.667`, `C_reg = 1.0` en desgaste constante puro).
- **Reproducción forense (`N2_CONST_FRICTION_NO_HOOKE`, $\theta_2 = 0$):** `s(t) * raw_net` produce `beta_thermo` espurio mediano `+0.2119` (`40.0% > +0.25`).
- **Solución `v3.0`:** Prohibición dura por código (`SignMultiplicationBannedError`) en `scripts/physics_b_v3_panel.py`. `H_B1` opera exclusivamente sobre pendientes intralegislatura sin signo (`H_B1a`) y su regresión con efectos fijos frente a $|u_{\text{rel}}|$ (`H_B1b`, `FPR = 0.0140` bajo `N2_CONST_FRICTION_NO_HOOKE`).

---

### Errata `E4` (CRÍTICA DE PILOTO — Bug Bienal Midterm en `USA_HOUSE_POST1933` y Confusión por Límites de Mandato)
- **Ubicación:** [`scripts/pilot_physics_b.py`](../scripts/pilot_physics_b.py) líneas `990` y `1698`.
- **Mecanismo:** `USA_HOUSE_POST1933` evalúa elecciones **bienales** (`dt = 2` años), pero su columna de signo `hp_post["s"]` rastrea el partido de la **Casa Blanca**, que constitucionalmente **jamás puede alternar en elecciones intermedias (`midterms`)**. El nulo Markov sin memoria en L1015 permitió alternancias en cada paso bienal (`d = 2, 4, 6...`), inflando artificialmente el hazard creciente (`beta_haz = +0.870, p = 0.050`). Además, los regímenes presidenciales con límites constitucionales de mandato (Enmienda 22 en EE. UU., límites de 1–2 mandatos en `LATAM_18`) inducen saltos mecánicos de alternancia a los 4 u 8 años independientes del desgaste electoral.
- **Solución `v3.0`:** `StratificationGuardError` en `evaluate_h_b2_weibull_hazard_panel` exige `is_executive_contest == True` en toda fila y restringe `H_B2` primario estrictamente al estrato `PARL_NO_TERM_LIMIT` (`M = 18` países vírgenes), segregando `PRES_TERM_LIMITED` (`LATAM_18`, `USA`), `FRA` y `CHE`.

---

### Errata `E5` (MODERADA DE PILOTO — `dv_pres` No Usado / Alineación de Partido en `USA` y `Psi_3a` al Límite `0.050`)
- **Ubicación:** [`scripts/pilot_physics_b.py`](../scripts/pilot_physics_b.py) líneas `1674–1680` y tabla de oráculos (`N_HYBRID_EXOG_STEP` `Psi_3a = 0.050` en `200` réplicas).
- **Mecanismo:** En L1674–1675 se calculó `dv_pres = np.diff(v_pres)` (que además de no usarse en L1679 — donde se pasó el nivel crudo `v_pres` — restaba el margen del partido derrotado anterior tras cada alternancia de Casa Blanca porque `v_pres` mide el margen 2-partidos del partido *incumbente*, cuyo signo cambia al cambiar de partido: p. ej., Obama 2012 pasó de `+7.36` a `+3.92`, pérdida real `-1.72 pp`, mientras `np.diff` daba `+11.28`). Por otro lado, la permutación por bloques de tamaño 2 en una serie corta individual (`N ~ 20`) con ruido `MA(1)` rozó `FPR = 0.050`.
- **Solución `v3.0`:** `ConstructValidityErrorV3` exige `is_vote_change_diff == True` (corregido también en `app/physics_b_inspector.py` para `USA` con alineación exacta de mismo partido en puntos porcentuales 2-partidos `0.5 * (margen_k - margen_propio_{k-1})`, dando `mean ΔV_inc = -2.43 pp` sobre `22` diferencias post-1933), y `H_B3` en panel FE utiliza covarianza robusta por clúster país + Wild Cluster Bootstrap-t restringido (`Webb-6`, `B = 199`, $\alpha_{\text{cal}} = 0.020$), reduciendo el `FPR` a **`0.010 – 0.026`** en `1,000` réplicas adversas.

---

### Errata `E6` (LIMITACIONES ESTRUCTURALES DOCUMENTADAS DE `Stage 2`)
1. **Subpotencia de relojes electorales cortos (`SAFEGUARD-3`):** `22/33` relojes `F1` en `Stage 2` quedaron clasificados como `INCONCLUSO_BAJO_FRONTERA` (`G4/G5`, `N = 10–25`), lo que motivó el paso en `v3.0` de tests país-a-país a **inferencia de panel con efectos fijos** (potencia calibrada `87.7% – 100.0%` en tamaños muestrales reales vírgenes).
2. **Colapso de intersección exacta en `Q2 WEST_22_BALANCED`:** La regla de cero interpolación sobre `19` series heterogéneas redujo los años comunes a `7` (`INSUFFICIENT_COMMON_YEARS`).
3. **Auto-degradación `3B.6` (`N10_v2 FPR = 0.052 > 0.050`):** Confirmó la fragilidad de tratar pares `EAD` suavizados (*dyad-ratios*, `Tipo B`) como osciladores 2D confirmatorios, reforzando la separación `Tipo A` vs `Tipo B` y la prohibición de `s(t) * raw_net`.
4. **Desigualdad de Jensen en `3B.3 MEX`:** La bandera `cultural_exceeds_economic_post_2008 = True` en `MEX` reflejó `mean(galtan) > mean(rile)` sobre `4` elecciones pese a `mean(galtan_share) = 0.481 < 0.50` y pendiente secular `-0.00058/año` (ya documentado en `3b_deep_dive_post_seal.md`).

---

### Errata `E7` (CRÍTICA — *Key Mismatch*, Código Muerto y Mezcla de Constructos de Fase en `Stage 2 Q2_GLOBAL`)
- **Ubicación exacta:** [`politopus/gate3_v2/manifesto_q2_v2.py`](../politopus/gate3_v2/manifesto_q2_v2.py) líneas `41–46`, `63–144`, `209–246`, `268–269` y `293`; [`politopus/sync_v2.py`](../politopus/sync_v2.py) líneas `57–94`, `291–309`, `333–387`; [`politopus/planes_v2.py`](../politopus/planes_v2.py) líneas `176–186`; y [`politopus/planes.py`](../politopus/planes.py) líneas `73–81`.
- **Mecanismo 1 — *Key mismatch* en puerta estructural y diagnóstico de colapso macro:**
  - `evaluate_kuramoto_wdi_triple_shield_v2` (`politopus/sync_v2.py` L365–387) devuelve `"r_raw_mean"` (L371) y `"max_loco_p"` (L380), y **jamás emite** las claves `"max_p_loco_wdi_masked"`, `"r_raw"` ni `"collapsed_under_wdi_shield"`.
  - Sin embargo, `manifesto_q2_v2.py` L209–213 evalúa `float(inner.get("max_p_loco_wdi_masked", 1.0)) <= 0.10`, forzando **`triple_shield_gates_ok = False`** (L244) y `structural_gates_passed_gsjs = False` (L227–228) en `3/3` cestas (incluida `LATAM_18_BALANCED`, cuyo `max_loco_p = 0.0658 <= 0.10` y `p_bc = 0.0214 <= 0.05` sí habría superado la puerta local aunque no `q_BH = 0.0642 > 0.05`).
  - Asimismo, L232–235 serializa `"r_raw": null`, `"max_p_loco_wdi_masked": null` y `"collapsed_under_wdi_shield": null` en `3a_fdr_ledger.json`, y L268–269 / L293 comprueba `res.get("collapsed_under_wdi_shield", False)`, dejando **`collapsed_macro_illusion_baskets = []`** incluso cuando `CEE_8_POST1990` colapsó drásticamente bajo el escudo WDI (`r_raw_mean = 0.6779, p_raw = 0.001` $\to$ `r_wdi_masked = 0.3701, p_wdi_masked = 0.291`).
- **Mecanismo 2 — Código muerto en salto digital y rival anti-incumbente:**
  - `delta_r_wdi_digital = None` (`sync_v2.py` L333–342, L383–384): exige `>= 6` años no enmascarados a ambos lados de `1996`, condición incumplida en las `3/3` cestas (verificado en metadatos Nivel 1 `gate1_canonical_manifest*.json`, `0` `.npz` abiertos: `WEST_22` se acota a `1993–1999`, `7` años por `FRA >= 1993` ∩ `DNK <= 1999`; `LATAM_18` a `1995–2016`, `22` años por `PER >= 1995` ∩ `VEN <= 2016`, `<= 1` año `< 1996`; `CEE_8` a `1994–2021`, `28` años por `SVK >= 1994` ∩ `POL <= 2021`, `<= 2` años `< 1996`).
  - `anti_incumbent_mean_pairwise_corr = None` (`sync_v2.py` L345–360, L386): busca `e.get("incumbent_net_eval")`, campo que `_collapse_to_exact_annual_entry` (`manifesto_q2_v2.py` L63–112) jamás adjunta, dejando la Capa 3c como **100 % código muerto** (`None` en `3/3` cestas).
- **Mecanismo 3 — Mezcla de constructos de fase inconmensurables dentro de las `3/3` cestas Kuramoto:**
  - `Q2_ANNUAL_SYNC_PREFERRED_ORDER` + `_select_annual_sync_entries_for_basket` (`manifesto_q2_v2.py` L41–46, L115–144) combinan en las **`3/3` cestas** países de `EAD_DYAD_APPROVAL_QUARTERLY` (`pair_mode = "conjugate_2d"`, plano `signed_ead_unsmoothed_qtr × exec_exp_stock_qtr_d8yr` en `planes_v2.py` L176–186) con países de respaldo `VDEM_IDEOL` (`pair_mode = "ideology_polarization"`, plano `vdem_econ_lr × v2cacamps` en `planes.py` L73–81): verificación exacta sobre manifiestos Nivel 1 (`0` `.npz` abiertos) confirma `WEST_22_BALANCED` = `9` `EAD` + `10` `VDEM_IDEOL`, `LATAM_18_BALANCED` = `13` `EAD` + `4` `VDEM_IDEOL` (`BOL, DOM, PER, PRY`), y `CEE_8_POST1990` = `1` `EAD` (`POL`) + `6` `VDEM_IDEOL`.
  - En `_extract_geom_phase_and_surrogates_fast` (`sync_v2.py` L57–94), los países `EAD` (`conjugate_2d`, L57–79) definen $\theta = \operatorname{atan2}(\text{stock},\, \text{approval})$ (**aprobación × stock ejecutivo**), mientras los países `VDEM_IDEOL` (L80–93) definen $\theta = \operatorname{atan2}(-dI/dt,\, I)$ (**ideología × su derivada**). Promediar $e^{i\theta_c(t)}$ en un único parámetro de orden de Kuramoto $R(t)$ (L291, L309) mezcla constructos físicos y definiciones angulares incompatibles.
- **Acción correctiva:** No se modifica `manifesto_q2_v2.py` ni `sync_v2.py` (congelados). En el manuscrito, los diagnósticos de puerta triple, colapso macro, salto digital, rival anti-incumbente y coherencia de cesta heterogénea de `Q2_GLOBAL` deben marcarse como **afectados por `E7`**, señalando que el veredicto global `REFUTADA` no se invierte por sí solo (`LATAM_18` `q_BH = 0.0642 > 0.05`; `WEST_22` `7` años comunes), pero la prueba requiere re-especificación homogénea por constructo en futuras olas.

---

### Errata `E8` (CRÍTICA DE PANEL — Mezcla de Escalas `std(i_dm)` Global en `Stage 2 Q5_GLOBAL` Driscoll-Kraay)
- **Ubicación exacta:** [`politopus/panel_fe_v2.py`](../politopus/panel_fe_v2.py) líneas `540–552` y `579–587` (`evaluate_q5_driscoll_kraay_two_step`), alimentado por [`politopus/gate3_v2/manifesto_q5_v2.py`](../politopus/gate3_v2/manifesto_q5_v2.py) líneas `42–57`, `165–201` y `236–339`.
- **Mecanismo del error:** `build_q5_v2_hypothesis_entries_and_outputs` apila sin estandarización previa por familia/país los canales `i_val` procedentes de `MARPOR` (`composite_supply_rile` / `marpor_rile_center` en `[-100, +100]`) junto a `VDEM_IDEOL` (`vdem_econ_lr` en `[-2, +2]`, una escala `~20–25×` menor):
  - `inst_erosion_neg_horacc_panel` (`40` países, `n = 1,145`) y su sensibilidad descriptiva `inst_erosion_neg_libdem_sensitivity` (`40` países, `n = 1,145`, `p = 0.455`, L330–339): apilan `24` `MARPOR_CABINET_SUPPLY` + `1` `PARTY_POLES_MARPOR` con `15` `VDEM_IDEOL`.
  - `polarization_affect_panel` (`45` países, `n = 1,463`): apila `16` `PARTY_POLES_MARPOR` + `6` `GARZIA_AFFECT_ELECTION` + `1` `ESP_CIS_SYMPATHY_QUARTERLY` con `22` `VDEM_IDEOL`.
  - Dentro de `evaluate_q5_driscoll_kraay_two_step` (L544–552), tras centrar intra-país (`i_dm`), el código divide toda la columna por una **única desviación estándar global** `si = np.std(i_dm, ddof=1)` (L549, L551). Esto comprime `i_std` en los países `VDEM_IDEOL` por un factor `~20–25×`, **atenuando su término cuadrático `0.5 * i_std**2` (L579) por `400–600×`** y anulando prácticamente a cero las bisagras en `±0.75 SD` (`h_right`, `h_left`, L582–584). Un efecto análogo en `sy = np.std(y_dm, ddof=1)` (L550, L552) afecta a la variable dependiente heterogénea del panel de polarización/afecto (`marpor_rile_dispersion`, `pap_electorate`, `bloc_polarization_intensity`, `v2cacamps`).
- **Integridad de los `85` tests individuales por país:** Los **`85` contrastes individuales** (`_run_country_h1c_bc_v2`, `manifesto_q5_v2.py` L60–139 $\to$ `evaluate_extremes_curvature` en [`politopus/extremes.py`](../politopus/extremes.py) L106–113) estandarizan `I` y `P` **independientemente serie por serie**, por lo que **no resultan afectados en absoluto** y permanecen **limpiamente nulos (`0/85` en `F3 BH-FDR`)**.
- **Acción correctiva:** No se modifica `politopus/panel_fe_v2.py` (congelado). Los `2` paneles primarios Driscoll-Kraay (`erosión p = 0.311`, `polarización p = 0.326`) y la sensibilidad `-v2x_libdem` (`p = 0.455`) deben marcarse como **invalidados por mezcla de escalas**, sustentando el veredicto nulo de `Q5_GLOBAL` exclusivamente sobre los `85` contrastes individuales por país hasta una futura re-estimación con estandarización intra-país.

---

### Errata `E9` (MODERADA/SIGNIFICATIVA — Selección `WSINDy 1D/2D` y Alerta Histórica Sin Signo en `Stage 2 Q1 F7`)
- **Ubicación exacta:** [`politopus/wsindy.py`](../politopus/wsindy.py) líneas `147–175` (`compute_causal_velocity_1d`), `270–289` (`_reclassify_2d_library` L277 y `_reclassify_1d_2nd_library` L282–288), `588–633` (`Z2_causal_init` / `_eval_2nd_order`) y `681–725`; [`politopus/gate3_v2/manifesto_q1_v2.py`](../politopus/gate3_v2/manifesto_q1_v2.py) líneas `40–89` (`detect_single_structural_break_bic`), `92–133` (`evaluate_orthogonal_erosion_guard_for_country`) y `254–255` (`resolve_manifesto_q1_v2_verdict`).
- **Mecanismo 1 — Defectos en clasificación y BIC 1-paso de `WSINDy` (`politopus/wsindy.py`):**
  1. **Ausencia de chequeo `c_1 < 0` en selección 1D Hooke (L681–685, L282–288 y L710–716):** Aunque el comentario en L682 declara explícitamente `# si pierde fuerza restauradora (c_1 >= 0 o k_l1 == 0), no representa oscilador amortiguado`, L683 solo verifica `eff_l1_1d = "L1_DAMPED_2ND" if k_l1 > 0 else "L0_OU1D"` (y `_reclassify_1d_2nd_library` en L282–288, también invocada para candidatos podados `L2_DUFFING`/`L3_VDP_HOPF` en L710–716, tampoco exige `c6[1] < 0`), permitiendo clasificar ajustes sin fuerza restauradora (`c_1 >= 0`) como `L1_DAMPED_2ND`.
  2. **Rechazo conservador por BIC a 1 paso + velocidad causal ruidosa `v_causal` (L147–175, L588–633, L660–695):** En modo 1D, la evaluación BIC propaga un único paso desde `(i_obs[k], v_causal[k])` usando una derivada causal exponencial hacia atrás (`tau = 1.6 * med_dt`, L161) cuya varianza/retardo de fase penaliza severamente el `RSS` frente al nulo `L0_OU1D` (`k = 0`). **Verificación directa en `Stage 1` (`USA_USA_MOOD_QUARTERLY_RC_S1`, `N = 265`, modo 1D `ideology_kinematic`, `gls_n_surrogates = 999`):** pese a confirmar el ciclo en **`4/4` componentes de decisión** (`gls_significant=True` `p=0.026, T_GLS=15.53a, r_cycles=4.25`; `rotation_conjugate_ok=True`; `complex_eigenvalues_ok=True` `bag_prob_complex=1.0`; `period_concordant=True` `T_WS=17.30a`) y recuperar la ecuación armónica `d²I/dt² = -0.1235 I` (`c_l1 = [0, -0.123515, 0]` en `thr = 0.14 / 0.28`), el BIC a 1 paso la **rechaza con `+61.34` BIC** (`BIC = 61.3435`, `RSS = 325.13` vs `L0_OU1D` `k = 0`: `BIC = 0.0002`, `RSS = 263.00`, `ΔBIC = +61.3433`).
  3. **Condición `or` unidireccional en `WSINDy` 2D (L277):** `_reclassify_2d_library` asigna `L1_LINEAR` si `abs(Xi[2, 0]) > 1e-10 or abs(Xi[1, 1]) > 1e-10`, aceptando acoplamiento triangular unidireccional sin retroalimentación bidireccional ni autovalores complejos posibles.
- **Mecanismo 2 — Inflación de alertas `"31/33"` en la guarda ortogonal `Q1 F7` (`manifesto_q1_v2.py` L40–89, L120–123, L254–255):**
  - `evaluate_orthogonal_erosion_guard_for_country` aplica `detect_single_structural_break_bic` (`PELT-BIC` de cambio en media **y/o varianza** sobre residuos OLS) en la **ventana completa `1900–2025`** de `-v2x_horacc` y `-v2x_libdem` **sin restringir signo ni época** (captando tanto democratizaciones/consolidaciones de posguerra como retrocesos), y `resolve_manifesto_q1_v2_verdict` (L254–255) dispara la alerta con `exceeds_q99_erosion or pelt_erosion_break`.
  - **Evidencia verificada en `Stage 2` sellado (`3a_manifesto_verdicts.json`):** **`31/33`** países (`31/32` con sensor disponible; solo `POL` queda sin ruptura y `DOM` no disponible) activan `orthogonal_erosion_alert_countries` impulsados por `31/33` rupturas `PELT` históricas sin signo —**`12/31` anteriores a `1970`** (ej. `GBR 1919.5`, `NZL 1920.5`, `CAN 1945.5`, `FIN 1946.5`, `FRA 1959.5`, todos con `exceeds_q99_erosion = False`) y `24/31` sin excedencia moderna— frente a solo **`7/33`** excedencias reales del umbral terminal `q99` (`year_ref >= 2020` vs `<= 1995`: `CZE, DEU, GRC, LUX, PRT, SVK, VEN`).
- **Acción correctiva:** No se modifican `politopus/wsindy.py` ni `politopus/gate3_v2/manifesto_q1_v2.py` (congelados). En el manuscrito debe reportarse explícitamente `7/33` excedencias terminales `q99` separadas del conteo `31/33` de rupturas históricas `PELT`, y matizar el sesgo conservador del BIC 1-paso de `WSINDy 1D` sobre series ruidosas.

---

## 3. Trazabilidad de Verificación

Todas las afirmaciones cuantitativas de este borrador han sido verificadas en ejecución real sobre código y artefactos de la rama aislada `feat/physics-b-v30-prep` (y verificación en modo solo lectura sobre módulos congelados de `politopus/`, manifiestos Nivel 1 y recibos sellados de `Stage 1 / Stage 2`):
- Auditoría Nivel 1 (`44` vírgenes, `0` datos abiertos): `scripts/audit_level1_physics_b_44p.py` $\to$ `reports/physics_b_v3_prep/LEVEL1_READINESS_44_VIRGIN.md`
- Calibración adversa (`1,000` MC) y reproducción forense de `E1` y `E3`: `scripts/physics_b_v3_panel.py` $\to$ `reports/physics_b_v3_prep/PHYSICS_B_V3_CALIBRATION_REPORT.md`
- Inspección forense en solo lectura de `E7` (`manifesto_q2_v2.py`, `sync_v2.py`, manifiestos Nivel 1 `gate1_canonical_manifest*.json`), `E8` (`panel_fe_v2.py`, `manifesto_q5_v2.py`, `extremes.py`) y `E9` (`wsindy.py`, `manifesto_q1_v2.py`, verificación directa sobre `USA_USA_MOOD_QUARTERLY_RC_S1` autorizado de `Stage 1`) sin abrir ningún dato sustantivo de los `44` países vírgenes.
- Pruebas automatizadas de regresiones forenses y cortafuegos Sandbox: `tests/test_physics_b_v3_panel.py` y `tests/test_physics_b_studio.py`
