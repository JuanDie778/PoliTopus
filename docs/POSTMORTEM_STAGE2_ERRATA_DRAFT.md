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
| `Q1_GLOBAL` | **`MATIZADA`** | `1/33` relojes (`NOR`, `p_GLS=0.003`, `q_BH=0.027`, `T=16.53a`, Hooke `L1_DAMPED_2ND`); `21/33` `L0_OU1D`; `22/33` bajo `SAFEGUARD-3`. | **Válido**, pero condicionado por sesgo `RILE` crudo (Errata E2) y cadencia electoral (E6). |
| `Q2_GLOBAL` | **`REFUTADA`** | `0/3` cestas sobreviven `BH-FDR` (`LATAM_18` nominal `p=0.0214`, `q=0.0642`; `WEST_22` colapsó a `7` años comunes). | **Válido**, con limitación de ventana `WEST_22` por intersección sin interpolación (E6). |
| `Q3_GLOBAL` | **`MATIZADA`** | `Q3A ESP-COL` independiente (`n=55` trim. EAD); `Q3B` Kruskal-Wallis `H=2.559, p=0.276` sobre medianas de ruido rojo. | **Válido**, con baja potencia `n=4` mayoritarios. |
| `Q4_GLOBAL` | **`REFUTADA`** | `0/4` brazos (`Arm 4B.1` dio `beta_era_net = -3.22493, IC95%=[-2.925, -1.996]`; `Arm 4B.2` `delta_wear=+0.060`, `delta_iqr=+2.297`). | **`Arm 4B.1` INVALIDADO por Errata E1 (separación completa)**; `Arm 4B.2` permanece válido. |
| `Q5_GLOBAL` | **`REFUTADA`** | `0/87` en `F3 BH-FDR`; paneles Driscoll-Kraay erosión (`p=0.311`) y polarización (`p=0.326`) sin herradura universal. | **Válido.** |
| `Q6_GLOBAL` | **`REFUTADA`** | `0/9` alertas CSD Tipo A bajo nulo compuesto `N11/OU2D` (`COL` `tau=+1.0`, `p_comp=0.117`, `q_BH=0.809`). | **Válido.** |

En Cámara `3B+` (`HALLAZGO_EMERGENTE_GENERADOR_DE_HIPOTESIS`, [`3b_deep_dive_post_seal.md`](../reports/gate3_stage2_global/chamber_3b/3b_deep_dive_post_seal.md)):
- **Desbloqueo por cadencia:** `5/5` países solapados que muestran física acoplada 2D Hooke/Nonlinear en trimestral `3B.6` (`CHE, DEU, ESP, GBR, PRT`) se alisan a `L0_OU1D` en cadencia electoral `3A F1`.
- **Rotación cultural `3B.3`:** `21/23` países vírgenes + `USA` exhiben pendiente `galtan` positiva (`NLD` único cruce inequívoco `0.545`; `MEX` disparado por desigualdad de Jensen sobre `4` elecciones).
- **Asimetría `Tipo A` vs `Tipo B` (`3B.4`):** `841` rupturas `Tipo B` vs `20` `Tipo A` (`42.05x` crudo, `13.32x` por serie; `0` rupturas electorales `Tipo A` en `2016–2026` vs `116` `Tipo B` y `33/33` anomalías de nivel `2024–2025` en V-Dem).

---

## 2. Catálogo de Erratas Forenses Verificadas (`E1` – `E6`)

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

## 3. Trazabilidad de Verificación

Todas las afirmaciones cuantitativas de este borrador han sido verificadas en ejecución real sobre código y artefactos de la rama aislada `feat/physics-b-v30-prep`:
- Auditoría Nivel 1 (`44` vírgenes, `0` datos abiertos): `scripts/audit_level1_physics_b_44p.py` $\to$ `reports/physics_b_v3_prep/LEVEL1_READINESS_44_VIRGIN.md`
- Calibración adversa (`1,000` MC) y reproducción forense de `E1` y `E3`: `scripts/physics_b_v3_panel.py` $\to$ `reports/physics_b_v3_prep/PHYSICS_B_V3_CALIBRATION_REPORT.md`
- Pruebas automatizadas de regresiones forenses y cortafuegos Sandbox: `tests/test_physics_b_v3_panel.py` y `tests/test_physics_b_studio.py`
