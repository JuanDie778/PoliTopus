# Auditoría Ciega Nivel 1 — Preparación de los 44 Países Vírgenes para Física B `v3.0`

> [!IMPORTANT]
> **Certificación de Ceguera Absoluta (`AGENTS.md` §1):**  
> `non_sandbox_files_opened_count = 0` | `s2_oos_files_opened_count = 0` | `npz_files_opened_count = 0` | `parquet_files_opened_count = 0` | `raw_data_files_opened_count = 0` | `substantive_values_inspected_count = 0`  
> **Sandbox excluido (4 países):** `['ESP', 'GBR', 'NOR', 'USA']` | **Universo virgen auditado:** **`44` países**.

---

## 1. Estratificación Constitucional Ex-Ante (`44` Países Vírgenes)

| Estrato Constitucional `v3.0` | Países (`44`) | Límites de Mandato Ejecutivo | Rol en `H_B2` (Hazard) | Lista ISO3 |
| :--- | ---: | :---: | :--- | :--- |
| `PARL_NO_TERM_LIMIT` | **24** | No (PM/Gabinete parlamentario) | Estrato Primario `H_B2` | `AUS, AUT, BEL, CAN, CZE, DEU, DNK, EST, FIN, GRC, HUN, IRL, ISL, ITA, LTU, LUX, LVA, NLD, NZL, POL, PRT, SVK, SVN, SWE` |
| `PRES_TERM_LIMITED` | **18** | Sí (Presidencial LATAM) | Estrato Separado de Comparación | `ARG, BOL, BRA, CHL, COL, CRI, DOM, ECU, GTM, HND, MEX, NIC, PAN, PER, PRY, SLV, URY, VEN` |
| `SEMI_PRES_EXEC_LIMIT` | **1** | Sí (Presidente 2 mandatos, 2008+) | Excluido de `H_B2` primario | `FRA` |
| `DIRECTORIAL_MAGIC_FORMULA` | **1** | No (Consejo Federal colegiado) | Excluido de `H_B2` primario (`Zauberformel`) | `CHE` |

---

## 2. Cobertura Ex-Ante por Fuente Canónica (Metadatos Nivel 1 Únicamente)

| Fuente / Contrato | Clase Causal | Países Vírgenes (`44`) | Parlamentarios sin Límite | Presidenciales LATAM | Semi-Pres / Dir. | Detalle de Contrato Nivel 1 |
| :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| `MARPOR_CABINET_SUPPLY` (`cab_rile_weighted` + `parl_rile_weighted`) | `Tipo A` | **22** | 18 | 2 | 2 | `n_channels == 5` verificado por manifiesto (`22` con ambas eras `pre/post-1996`) |
| `ParlGov` (votos electorales + gabinetes, cero `left_right`) | `Tipo A` | **26** | 24 | 0 | 2 (`CHE, FRA`) | Intersección `ParlGov ∩ MARPOR`: **`20`** (`18` parl. sin límite; `17` con `PARLGOV_COMPETITION RC>=10` + `SVK` `<10` post-1993) |
| `EAD_DYAD_APPROVAL_QUARTERLY` (`>= 4` mandatos, `span>=16y`, `N>=48`) | `Tipo B` | **21** (de `21` RC) | 6 | 13 | 2 | Intersección `EAD(>=4m) ∩ MARPOR`: **`9`** (`8` excl. `CHE`); ambas eras `pre/post-1996`: **`20`** |
| `cabinet_episodes_v2_0.parquet` (supervivencia de gabinetes) | `Tipo A` | **44** | 24 (`ParlGov`) | 18 (`DPI`) | 2 (`ParlGov`) | `1,446` episodios competitivos no-USA (`47p`); `0` filas abiertas en auditoría |

---

## 3. Elegibilidad y Potencia Ex-Ante por Brazo Primario `v3.0` (`H_B1` – `H_B4`)

- **Nivel calibrado unilateral objetivo:** `alpha_cal = 0.02` (margen de seguridad `FPR <= 0.035 < 0.05`) | **Meta de potencia:** `>= 85%`.

| Brazo `v3.0` | `M` Países Vírgenes | Efecto Moderado Preespecificado | Potencia Analítica Ex-Ante | Dictamen Ex-Ante |
| :--- | ---: | :--- | ---: | :--- |
| `H_B1a_within_term_wear_panel` | **21** | wear = -2.5 pts/yr, country-level SD = 2.2 pts/yr (SNR = 1.14/country) | **`99.8%`** | `HIGH_POWER_GE_085` |
| `H_B1b_hooke_ideology_wear_panel` | **9** | theta2 = +2.6 pts/yr per unit |u_rel| across ~9 mandates/country (country SNR = 0.88) | **`56.7%`** | `MODERATE_BOTTLENECK_EAD_X_MARPOR` |
| `H_B2_parl_weibull_hazard_k_gt_1` | **18** | Weibull shape k = 1.48 across ~19 elections/country (panel SNR ~ 0.90/country) | **`93.2%`** | `HIGH_POWER_GE_085` |
| `H_B3_parl_electoral_vote_loss_panel` | **18** | Cost of ruling (-0.40 pp/yr tenure) + Hooke (-5.0 pp per unit |E_4|, pilot L1269), SNR = 0.85/country | **`90.2%`** | `HIGH_POWER_GE_085` |
| `H_B4_cabinet_survival_pre_post_1996_cox_weibull` | **44** | Cox PH beta_era = +0.38 (HR=1.46) across ~1,300+ competitive episodes / 44 countries (SNR = 0.72/country) | **`99.5%`** | `HIGH_POWER_GE_085` |

### Cuello de Botella Crítico Identificado Ex-Ante (Cero Data-Snooping)
- **`H_B1b` (`EAD >= 4 mandatos ∩ MARPOR_CABINET_SUPPLY`):** Solo **`9`** países vírgenes (`ARG, AUS, CAN, CHE, DEU, DNK, FRA, MEX, PRT`) tienen simultáneamente aprobación trimestral `EAD` con `>= 4` mandatos y `MARPOR_CABINET_SUPPLY` centrado (aunque la sensibilidad exploratoria `Tipo B` que añade `VPARTY_CABINET_SUPPLY` amplía la cobertura a **`14`** países). Por ello, `H_B1a` (desgaste base en **`21`** países `EAD`) y `H_B1b` (aceleración Hooke `θ₂ > 0` en **`9`** países primarios) se reportan por separado y Gate 2 `v3.0` calibra potencia real por Monte Carlo (`1,000` réplicas).
- **`H_B2` (`Weibull k > 1` parlamentario sin límite de mandato):** **`18`** países vírgenes en el estrato primario (`AUS, AUT, BEL, CAN, CZE, DEU, DNK, FIN, GRC, IRL, ISL, ITA, LUX, NLD, NZL, PRT, SVK, SWE`) y **`15`** en la sensibilidad puramente parlamentaria (excluyendo semi-presidenciales con gabinete parlamentario `CZE, FIN, LTU, POL, PRT`), con `CHE` y `FRA` excluidos ex-ante y `LATAM_18` (`2` con `MARPOR`) en estrato presidencial separado.
- **`H_B3` (`ΔV_inc` electoral `ParlGov ∩ MARPOR`):** **`18`** democracias parlamentarias vírgenes sin límite de mandato (`20` incluyendo `CHE` y `FRA`).
- **`H_B4` (`Pre-1996 vs Post-1996`):** **`44`** países vírgenes en supervivencia de gabinetes (Cox PH / Weibull AFT con censura real), **`20`** países `EAD` con ambas eras y **`22`** países `MARPOR` con ambas eras (**`19`** con profundidad `<=1985` y `>=2005`).

---

## 4. Matriz Nivel 1 por País Virgen (`44` Países — Metadatos y Conteos Únicamente)

| ISO3 | Región | Estrato `v3.0` | `MARPOR` (`N`, años) | `ParlGov` | `EAD` (`N`, span, ~mand.) | Gabinetes | Elegibilidad `H_B1a / H_B1b / H_B2 / H_B3 / H_B4` |
| :--- | :--- | :--- | :--- | :---: | :--- | :---: | :---: |
| `ARG` | `LATAM_18` | `PRES_TERM_LIMITED` | Sí (`10`, 1989–2019) | No | Sí (`134`, 37.5a, ~9m) | `DPI` | `B1a / B1b / B2p / — / B4` |
| `AUS` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`30`, 1946–2022) | Sí (`47`) | Sí (`147`, 37.0a, ~9m) | `PARLGOV` | `B1a / B1b / B2 / B3 / B4` |
| `AUT` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`22`, 1949–2019) | Sí (`23`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `BEL` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`23`, 1946–2019) | Sí (`23`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `BOL` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | No | `DPI` | `— / — / — / — / B4` |
| `BRA` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`145`, 36.5a, ~9m) | `DPI` | `B1a / — / — / — / B4` |
| `CAN` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`25`, 1945–2021) | Sí (`36`) | Sí (`166`, 44.0a, ~11m) | `PARLGOV` | `B1a / B1b / B2 / B3 / B4` |
| `CHE` | `WEST_22` | `DIRECTORIAL_MAGIC_FORMULA` | Sí (`19`, 1947–2019) | Sí (`33`) | Sí (`103`, 38.0a, ~9m) | `PARLGOV` | `B1a / B1b / — / — / B4` |
| `CHL` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`115`, 31.5a, ~7m) | `DPI` | `B1a / — / — / — / B4` |
| `COL` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`104`, 28.0a, ~7m) | `DPI` | `B1a / — / — / — / B4` |
| `CRI` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`161`, 43.0a, ~10m) | `DPI` | `B1a / — / — / — / B4` |
| `CZE` | `CEE_8` | `PARL_NO_TERM_LIMIT` | Sí (`10`, 1990–2021) | Sí (`10`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `DEU` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`20`, 1949–2021) | Sí (`20`) | Sí (`130`, 32.8a, ~8m) | `PARLGOV` | `B1a / B1b / B2 / B3 / B4` |
| `DNK` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`29`, 1945–2022) | Sí (`29`) | Sí (`122`, 53.2a, ~13m) | `PARLGOV` | `B1a / B1b / B2 / B3 / B4` |
| `DOM` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | No | `DPI` | `— / — / — / — / B4` |
| `ECU` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`133`, 33.2a, ~8m) | `DPI` | `B1a / — / — / — / B4` |
| `EST` | `CEE_8` | `PARL_NO_TERM_LIMIT` | No | Sí (`0`) | No | `PARLGOV` | `— / — / — / — / B4` |
| `FIN` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`22`, 1945–2023) | Sí (`31`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `FRA` | `WEST_22` | `SEMI_PRES_EXEC_LIMIT` | Sí (`18`, 1951–2022) | Sí (`18`) | Sí (`112`, 28.8a, ~7m) | `PARLGOV` | `B1a / B1b / — / — / B4` |
| `GRC` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`16`, 1977–2023) | Sí (`19`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `GTM` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | No | `DPI` | `— / — / — / — / B4` |
| `HND` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`112`, 35.2a, ~8m) | `DPI` | `B1a / — / — / — / B4` |
| `HUN` | `CEE_8` | `PARL_NO_TERM_LIMIT` | No | Sí (`0`) | No | `PARLGOV` | `— / — / — / — / B4` |
| `IRL` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`21`, 1948–2020) | Sí (`31`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `ISL` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`23`, 1946–2021) | Sí (`33`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `ITA` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`20`, 1946–2022) | Sí (`20`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `LTU` | `CEE_8` | `PARL_NO_TERM_LIMIT` | No | Sí (`0`) | No | `PARLGOV` | `— / — / — / — / B4` |
| `LUX` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`17`, 1945–2018) | Sí (`17`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `LVA` | `CEE_8` | `PARL_NO_TERM_LIMIT` | No | Sí (`11`) | No | `PARLGOV` | `— / — / — / — / B4` |
| `MEX` | `LATAM_18` | `PRES_TERM_LIMITED` | Sí (`15`, 1976–2018) | No | Sí (`132`, 32.8a, ~8m) | `DPI` | `B1a / B1b / B2p / — / B4` |
| `NIC` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`94`, 28.0a, ~7m) | `DPI` | `B1a / — / — / — / B4` |
| `NLD` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`23`, 1946–2021) | Sí (`23`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `NZL` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`26`, 1946–2020) | Sí (`39`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `PAN` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`103`, 30.5a, ~7m) | `DPI` | `B1a / — / — / — / B4` |
| `PER` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | No | `DPI` | `— / — / — / — / B4` |
| `POL` | `CEE_8` | `PARL_NO_TERM_LIMIT` | No | Sí (`10`) | Sí (`128`, 32.0a, ~8m) | `PARLGOV` | `B1a / — / — / — / B4` |
| `PRT` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`16`, 1976–2022) | Sí (`16`) | Sí (`137`, 35.0a, ~8m) | `PARLGOV` | `B1a / B1b / B2 / B3 / B4` |
| `PRY` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | No | `DPI` | `— / — / — / — / B4` |
| `SLV` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`111`, 29.8a, ~7m) | `DPI` | `B1a / — / — / — / B4` |
| `SVK` | `CEE_8` | `PARL_NO_TERM_LIMIT` | Sí (`10`, 1990–2020) | Sí (`0`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `SVN` | `CEE_8` | `PARL_NO_TERM_LIMIT` | No | Sí (`10`) | No | `PARLGOV` | `— / — / — / — / B4` |
| `SWE` | `WEST_22` | `PARL_NO_TERM_LIMIT` | Sí (`24`, 1944–2022) | Sí (`32`) | No | `PARLGOV` | `— / — / B2 / B3 / B4` |
| `URY` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`120`, 31.5a, ~7m) | `DPI` | `B1a / — / — / — / B4` |
| `VEN` | `LATAM_18` | `PRES_TERM_LIMITED` | No | No | Sí (`105`, 29.8a, ~7m) | `DPI` | `B1a / — / — / — / B4` |

---

## 5. Manifiestos Nivel 1 Autorizados Leídos (`SHA-256`)

| Archivo Autorizado | `SHA-256` |
| :--- | :--- |
| `data/canonical/splits_manifest_v2_0.json` | `666e4b1c7b90389193b27d9b703295b9a9155e2fe9b291e9dd76db8c49fba546` |
| `data/canonical/gate1_canonical_manifest_v2_0.json` | `5b6e2959990d08b1d61909fda6f14b28f7e62ffc3b09c9c8d9a1fd60e121a247` |
| `reports/gate1_audit/v2_0/gate1_v2_0_audit.json` | `4ff629236c70fd4dd6307b3aaaa612e4a43fa1f7ecfd3327ca3a560d04d99ecc` |
| `reports/data_steward/artifacts/audit_gate1_v2_0b_certification.json` | `1eea979eef20b503fae078b8e82a968e58c296a622189898e1367665b60291d0` |
| `reports/data_steward/artifacts/gate1_v2_0_family_contracts_and_sources.json` | `52f035e16076c81e3369fc75eb6890fa83a43a4ad454af26b566c09b10b4f834` |
| `reports/gate3_design/v2_0/gate3_contracts_v2_0.json` | `12ba26dbf7dc4c7a459b49e6a89bb47eff0be340f17869745a04f5915b535c8b` |
