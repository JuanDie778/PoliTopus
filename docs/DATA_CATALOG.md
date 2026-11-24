# Catálogo Oficial de Fuentes, Licencias y Variables (`Gate 1 — v1.2a + v1.2b + Extensión v2.0a_open`)

> **Trazabilidad:** Las Secciones 1–2 preservan el registro base `v1.2a + v1.2b` generado desde `etl/core/registry.py`, `data/raw/gate1_raw_manifest.json` y `data/staging/gate1_staging_manifest.json` (`DATA_QUALITY_SPEC.md v1.2`). La **Sección 3** registra las nuevas fuentes, paneles Parquet y estado plug-and-play de `MARPOR` correspondientes a **`Gate 1 v2.0a` (`wave = v2.0a_open`)** desde `data/raw/gate1_raw_manifest_v2_0.json` (`sha256 = ad8573ac8088…`) y `reports/gate1_audit/v2_0/gate1_v2_0_audit.json` (`DATA_QUALITY_SPEC_v2.0.md`, contrato `v2.0.3`).
> **Cláusula ShareAlike (`CC BY-SA 4.0`):** Cualquier artefacto derivado público que integre series de **V-Dem / V-Party** o **ParlGov** debe distribuirse bajo licencia compatible `CC BY-SA 4.0` con atribución explícita.

---

## 1. Matriz de Fuentes, Estado de Ingesta, Clase Causal y Licencias

| `source_id` | Reloj | Clase (`M4`) | `ideology_kind` | `step_hold` | Acceso | Estado Real | Bytes | SHA-256 (12c) | Licencia |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | ---: | :---: | :--- |
| `vdem_annual` | `annual` | `B` | `dynamic` | `False` | `open_script` | **downloaded** | 33,878,255 | `39b412d39a06` | CC BY-SA 4.0 |
| `vdem_codebook` | `metadata` | `N/A` | `none` | `False` | `open_script` | **downloaded** | 148,633 | `2840d879cb90` | CC BY-SA 4.0 |
| `vparty_election` | `electoral` | `B` | `dynamic` | `False` | `open_script` | **downloaded** | 3,356,399 | `a4bde75e84c0` | CC BY-SA 4.0 |
| `voteview_members` | `biennial` | `B` | `dynamic` | `False` | `open_script` | **downloaded** | 6,201,643 | `4c21a30d45c1` | Open Academic |
| `voteview_parties` | `biennial` | `B` | `dynamic` | `False` | `open_script` | **downloaded** | 59,838 | `e480a9206910` | Open Academic |
| `parlgov_election` | `electoral` | `A` | `none` | `False` | `open_script` | **downloaded** | 1,142,264 | `4b318c36b1cb` | CC BY-SA 4.0 / CC0 |
| `parlgov_party` | `metadata` | `B` | `static_party` | `False` | `open_script` | **downloaded** | 257,997 | `df757e62f647` | CC BY-SA 4.0 / CC0 |
| `parlgov_cabinet` | `electoral` | `A` | `none` | `True` | `open_script` | **downloaded** | 1,783,351 | `bd39f73335e8` | CC BY-SA 4.0 / CC0 |
| `ches_eu_trend` | `electoral` | `A` | `dynamic` | `False` | `open_script` | **downloaded** | 634,466 | `254384ab9f54` | Open Academic |
| `ches_eu_2024` | `electoral` | `A` | `dynamic` | `False` | `open_script` | **downloaded** | 99,668 | `1c1ec0532afa` | Open Academic |
| `ches_eu_2024_expert` | `metadata` | `A` | `dynamic` | `False` | `open_script` | **downloaded** | 511,021 | `0780092881d2` | Open Academic |
| `ches_la_2020` | `electoral` | `A` | `dynamic` | `False` | `open_script` | **downloaded** | 76,154 | `c2e12e0a8597` | Open Academic |
| `ches_la_2020_expert` | `metadata` | `A` | `dynamic` | `False` | `open_script` | **downloaded** | 376,291 | `2693c95e3ddc` | Open Academic |
| `partyfacts_core` | `metadata` | `N/A` | `none` | `False` | `open_script` | **downloaded** | 1,218,636 | `ffd4bcea0992` | CC0 1.0 |
| `partyfacts_external` | `metadata` | `N/A` | `none` | `False` | `open_script` | **downloaded** | 6,380,932 | `d975e9840dc1` | CC0 1.0 |
| `wdi_pop` | `annual` | `A` | `none` | `False` | `open_script` | **downloaded** | 622,997 | `4e4355d9aa8d` | CC BY 4.0 |
| `wdi_gdp_growth` | `annual` | `A` | `none` | `False` | `open_script` | **downloaded** | 679,023 | `127556c816dd` | CC BY 4.0 |
| `maddison_2023` | `annual` | `B` | `none` | `False` | `open_script` | **downloaded** | 4,903,804 | `ecc5916ca127` | CC BY 4.0 |
| `marpor_mpds` | `electoral` | `A` | `dynamic` | `False` | `manual_or_api_key` | **deferred_api_key** | 0 | `—` | MARPOR Academic ToU |
| `stimson_mood` | `biennial` | `B` | `dynamic` | `False` | `manual` | **ingested_manual** | 24,843 | `0f3aa304346f` | Open Academic |
| `dpi_2020` | `annual` | `A` | `dynamic` | `True` | `manual` | **ingested_manual** | 5,626,170 | `5b5b047b88bd` | CC BY 3.0 IGO |
| `exec_calendar_usa` | `metadata` | `A` | `none` | `False` | `deterministic_local_code` | **deterministic_local_code** | 7,904 | `60cf72847816` | CC0 1.0 |
| `ucsb_app_gallup` | `quarterly` | `A` | `none` | `False` | `open_script` | **cached_or_downloaded** | 1,966,286 | `5a056620590e` | Open Academic |
| `ucsb_app_popvote` | `electoral` | `A` | `none` | `False` | `open_script` | **cached_or_downloaded** | 7,023,115 | `d716f0f17eea` | Open Academic |
| `anes_cdf` | `biennial` | `A` | `dynamic` | `False` | `manual` | **ingested_manual** | 163,121,599 | `f800662bcad8` | ANES Academic ToU |

---

## 2. Fichas Documentales, Convención de Signo y Citas Canónicas

### `vdem_annual` — V-Dem Country-Year Dataset v16 (1789–2025)
- **URL / Origen:** https://github.com/vdeminstitute/vdemdata/raw/master/data/vdem.RData
- **Reloj y Brecha Máxima (`M2`):** `annual` (`Gap_Limit = 3.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo B` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Modelo de medición IRT bayesiano ajustado sobre la matriz completa 1789–2025 con codificación experta e incertidumbre posterior nativa (_sd).
- **Orientación de Escala y Signo:** vdem_econ_lr = 0.5 * (v2clstown - v2dlunivl) en R (< 0 estatista/universalista / izquierda económica; > 0 mercado privado/focalizado / derecha económica); v2cacamps en R (mayor = polarización hostil); v2x_polyarchy en [0, 1].
- **Licencia y Redistribución:** Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0). Derivados públicos heredan ShareAlike.
- **Cita Académica Oficial:** Coppedge, Michael, John Gerring, Carl Henrik Knutsen, Staffan I. Lindberg, Jan Teorell, et al. 2026. 'V-Dem [Country-Year/Country-Date] Dataset v16.' Varieties of Democracy (V-Dem) Project.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/vdem/vdem.RData`)
- **Cobertura Extraída en Staging:** `48` países · `21,970` filas · años `1900–2025`

### `vdem_codebook` — V-Dem Official Codebook Metadata
- **URL / Origen:** https://github.com/vdeminstitute/vdemdata/raw/master/data/codebook.RData
- **Reloj y Brecha Máxima (`M2`):** `metadata` (`Gap_Limit = 0.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo N/A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Diccionario oficial de variables, escalas y cobertura temporal.
- **Orientación de Escala y Signo:** Metadatos descriptivos.
- **Licencia y Redistribución:** CC BY-SA 4.0 (V-Dem Institute, University of Gothenburg).
- **Cita Académica Oficial:** Coppedge, Michael et al. 2026. 'V-Dem Codebook v16.' Varieties of Democracy Project.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/vdem/codebook.RData`)

### `vparty_election` — V-Party Country-Party-Election Dataset v2 (1970–2019 en ideología)
- **URL / Origen:** https://github.com/vdeminstitute/vdemdata/raw/master/data/vparty.RData
- **Reloj y Brecha Máxima (`M2`):** `electoral` (`Gap_Limit = 8.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo B` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Posiciones dinámicas partido-elección estimadas vía IRT bayesiano V-Dem (v2pariglef) con desviación estándar posterior nativa.
- **Orientación de Escala y Signo:** v2pariglef en R (< 0 izquierda económica; > 0 derecha económica), ponderado por v2pavote.
- **Licencia y Redistribución:** Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0).
- **Cita Académica Oficial:** Lindberg, Staffan I., Nils Düpont, Masaaki Higashijima, Yaman Berker Kavasoglu, et al. 2022. 'Varieties of Party Identity and Organization (V-Party) Dataset V2.' V-Dem Institute.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/vparty/vparty.RData`)
- **Cobertura Extraída en Staging:** `48` países · `1,434` filas · años `1900–2019`

### `voteview_members` — Voteview HSall Members (DW-NOMINATE US Congress, 1857–2025)
- **URL / Origen:** https://voteview.com/static/data/out/members/HSall_members.csv
- **Reloj y Brecha Máxima (`M2`):** `biennial` (`Gap_Limit = 6.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo B` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** DW-NOMINATE estándar estima trayectorias de carrera sobre la historia completa de votaciones nominales.
- **Orientación de Escala y Signo:** nominate_dim1 en [-1, +1] (< 0 liberal/izquierda Dem; > 0 conservador/derecha Rep).
- **Licencia y Redistribución:** Dominio académico abierto con atribución obligatoria (Voteview.com, UCLA).
- **Cita Académica Oficial:** Lewis, Jeffrey B., Keith Poole, Howard Rosenthal, Adam Boche, Aaron Rudkin, and Luke Sonnet. 2025. 'Voteview: Congressional Roll-Call Votes Database.' https://voteview.com/
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/voteview/HSall_members.csv`)
- **Cobertura Extraída en Staging:** `1` países · `1,754` filas · años `1857–2025`

### `voteview_parties` — Voteview HSall Parties Summary
- **URL / Origen:** https://voteview.com/static/data/out/parties/HSall_parties.csv
- **Reloj y Brecha Máxima (`M2`):** `biennial` (`Gap_Limit = 6.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo B` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Resúmenes partidistas por Congreso derivados de DW-NOMINATE.
- **Orientación de Escala y Signo:** Escala [-1, +1] (< 0 izquierda; > 0 derecha).
- **Licencia y Redistribución:** Dominio académico abierto con atribución obligatoria (Voteview.com).
- **Cita Académica Oficial:** Lewis, Jeffrey B. et al. 2025. 'Voteview: Congressional Roll-Call Votes Database.'
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/voteview/HSall_parties.csv`)

### `parlgov_election` — ParlGov view_election (Resultados electorales parlamentarios hasta jun-2023)
- **URL / Origen:** https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_election.csv
- **Reloj y Brecha Máxima (`M2`):** `electoral` (`Gap_Limit = 8.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Restringido por Regla Anti-Tony-Blair (§3.1) exclusivamente a vote_share, seats y election_date (Tipo A puro). El puntaje estático left_right queda bloqueado como canal ideológico primario.
- **Orientación de Escala y Signo:** Cuotas de voto [0, 100]% y fragmentación efectiva ENP >= 1.
- **Licencia y Redistribución:** CC BY-SA 4.0 en distribución web ParlGov (CC0-1.0 en archivo final Dataverse 2024).
- **Cita Académica Oficial:** Döring, Holger, Constantin Huber, and Philip Manow. 2024. 'ParlGov 2024 Release.' Harvard Dataverse, https://doi.org/10.7910/DVN/2VZ5ZC.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/parlgov/view_election.csv`)
- **Cobertura Extraída en Staging:** `29` países · `1,442` filas · años `1900–2023`

### `parlgov_party` — ParlGov view_party (Metadatos y llaves externas CMP/CHES; left_right estático bloqueado)
- **URL / Origen:** https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_party.csv
- **Reloj y Brecha Máxima (`M2`):** `metadata` (`Gap_Limit = 0.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo B` · `ideology_kind = static_party` · `step_hold_by_design = False`
- **Justificación Causal:** Usado solo para enlaces de IDs (chess, cmp); left_right fijo por partido está prohibido como canal primario.
- **Orientación de Escala y Signo:** Llaves relacionales party_id -> chess / cmp.
- **Licencia y Redistribución:** CC BY-SA 4.0 / CC0-1.0 (ParlGov).
- **Cita Académica Oficial:** Döring, Holger, Constantin Huber, and Philip Manow. 2024. 'ParlGov 2024 Release.'
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/parlgov/view_party.csv`)

### `parlgov_cabinet` — ParlGov view_cabinet (Composición de gabinetes Tipo A)
- **URL / Origen:** https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_cabinet.csv
- **Reloj y Brecha Máxima (`M2`):** `electoral` (`Gap_Limit = 8.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = none` · `step_hold_by_design = True`
- **Justificación Causal:** Fechas de investidura y partidos integrantes del gabinete (Tipo A).
- **Orientación de Escala y Signo:** Indicadores binarios de pertenencia a coalición de gobierno.
- **Licencia y Redistribución:** CC BY-SA 4.0 / CC0-1.0 (ParlGov).
- **Cita Académica Oficial:** Döring, Holger, Constantin Huber, and Philip Manow. 2024. 'ParlGov 2024 Release.'
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/parlgov/view_cabinet.csv`)

### `ches_eu_trend` — Chapel Hill Expert Survey Europe Trend File 1999–2024 (v2025.2)
- **URL / Origen:** https://github.com/chesdata/chesdata.github.io/releases/download/ches-trend/1999-2024_CHES_dataset_meansV2.csv
- **Reloj y Brecha Máxima (`M2`):** `electoral` (`Gap_Limit = 8.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Encuestas transversales contemporáneas a expertos en cada ola (1999, 2002, 2006, 2010, 2014, 2019, 2024) sin suavizado retrospectivo; fechadas al cierre real de campo para F_t-medibilidad estricta.
- **Orientación de Escala y Signo:** lrgen y lrecon en [0, 10] centrados como (x - 5.0) en [-5, +5] (< 0 izquierda, > 0 derecha).
- **Licencia y Redistribución:** Acceso académico abierto con atribución obligatoria (chesdata.eu; artículo descriptor CC BY 4.0).
- **Cita Académica Oficial:** Rovny, Jan, Jonathan Polk, Ryan Bakker, Liesbet Hooghe, Seth Jolly, Gary Marks, Marco Steenbergen, and Milada Anna Vachudova. 2025. 'The 2024 Chapel Hill Expert Survey on political party positioning in Europe.' Electoral Studies 97: 102981. https://doi.org/10.1016/j.electstud.2025.102981
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/ches/1999-2024_CHES_dataset_meansV2.csv`)
- **Cobertura Extraída en Staging:** `24` países · `286` filas · años `2001–2024`

### `ches_eu_2024` — CHES-Europe 2024 Wave Aggregate (incluye NOR, CHE, ISL + elecciones ESP 2023 y GBR 2024)
- **URL / Origen:** https://github.com/chesdata/chesdata.github.io/releases/download/ches-europe/CHES_2024_final_v2.csv
- **Reloj y Brecha Máxima (`M2`):** `electoral` (`Gap_Limit = 8.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Ola oct–dic 2024 con cuotas de voto nacionales post-2019 (incluyendo ESP 23-J 2023 y GBR 4-jul 2024).
- **Orientación de Escala y Signo:** (lrgen - 5.0) en [-5, +5] (< 0 izquierda, > 0 derecha).
- **Licencia y Redistribución:** Acceso académico abierto con atribución obligatoria (chesdata.eu).
- **Cita Académica Oficial:** Rovny, Jan et al. 2025. Electoral Studies 97: 102981.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/ches/CHES_2024_final_v2.csv`)

### `ches_eu_2024_expert` — CHES-Europe 2024 Expert-Level Dataset (desviaciones estándar por partido)
- **URL / Origen:** https://github.com/chesdata/chesdata.github.io/releases/download/ches-europe/CHES_2024_ALL_Stacked_Expert.csv
- **Reloj y Brecha Máxima (`M2`):** `metadata` (`Gap_Limit = 0.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Evaluaciones individuales de 609 expertos en otoño 2024 para cálculo exacto de SE.
- **Orientación de Escala y Signo:** Escala [0, 10] a nivel experto.
- **Licencia y Redistribución:** Acceso académico abierto con atribución obligatoria (chesdata.eu).
- **Cita Académica Oficial:** Rovny, Jan et al. 2025. Electoral Studies 97: 102981.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/ches/CHES_2024_ALL_Stacked_Expert.csv`)

### `ches_la_2020` — CHES Latin America 2020 Aggregate Wave (12 países)
- **URL / Origen:** https://github.com/chesdata/chesdata.github.io/releases/download/ches-la/ches_la_2020_aggregate_level_v01.csv
- **Reloj y Brecha Máxima (`M2`):** `electoral` (`Gap_Limit = 8.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Ola transversal única en América Latina (jul–oct 2020; Perú mayo 2021); útil para validación puntual de signo.
- **Orientación de Escala y Signo:** (lrgen - 5.0) en [-5, +5] (< 0 izquierda, > 0 derecha).
- **Licencia y Redistribución:** Acceso académico abierto con atribución obligatoria (chesdata.eu).
- **Cita Académica Oficial:** Martínez-Gallardo, Cecilia, Nicolás de la Cerda, Jonathan Hartlyn, Liesbet Hooghe, Gary Marks, and Ryan Bakker. 2022. 'Revisiting party system structuration in Latin America and Europe.' Party Politics 29(4): 780–792.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/ches/ches_la_2020_aggregate_level_v01.csv`)

### `ches_la_2020_expert` — CHES Latin America 2020 Expert-Level Evaluations
- **URL / Origen:** https://github.com/chesdata/chesdata.github.io/releases/download/ches-la/ches_la_2020_expert_level_v01.csv
- **Reloj y Brecha Máxima (`M2`):** `metadata` (`Gap_Limit = 0.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** 1.607 evaluaciones de 160 expertos en América Latina para cálculo de incertidumbre.
- **Orientación de Escala y Signo:** Escala [0, 10] a nivel experto.
- **Licencia y Redistribución:** Acceso académico abierto con atribución obligatoria (chesdata.eu).
- **Cita Académica Oficial:** Martínez-Gallardo, Cecilia et al. 2022. Party Politics 29(4): 780–792.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/ches/ches_la_2020_expert_level_v01.csv`)

### `partyfacts_core` — Party Facts Core Parties Database
- **URL / Origen:** https://partyfacts.herokuapp.com/download/core-parties-csv/
- **Reloj y Brecha Máxima (`M2`):** `metadata` (`Gap_Limit = 0.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo N/A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Tabla maestra de identidades partidistas trans-base.
- **Orientación de Escala y Signo:** Identificador relacional partyfacts_id.
- **Licencia y Redistribución:** Creative Commons CC0 1.0 Universal Public Domain Dedication (código bajo MIT).
- **Cita Académica Oficial:** Döring, Holger, and Sven Regel. 2019. 'Party Facts: A Database of Political Parties Worldwide.' Party Politics 25(2): 97–109. https://doi.org/10.1177/1354068818820671
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/partyfacts/partyfacts-core-parties.csv`)

### `partyfacts_external` — Party Facts External Parties Crosswalk
- **URL / Origen:** https://partyfacts.herokuapp.com/download/external-parties-csv/
- **Reloj y Brecha Máxima (`M2`):** `metadata` (`Gap_Limit = 0.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo N/A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Tabla de correspondencia exacta entre ParlGov, CHES, Manifesto/MARPOR y V-Party.
- **Orientación de Escala y Signo:** Mapeo dataset_party_id <-> partyfacts_id.
- **Licencia y Redistribución:** CC0 1.0 Universal Public Domain Dedication.
- **Cita Académica Oficial:** Bederke, Paul, Holger Döring, and Sven Regel. 2023. 'Party Facts Dataverse.' Harvard Dataverse, doi:10.7910/DVN/TJINLQ.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/partyfacts/partyfacts-external-parties.csv`)

### `wdi_pop` — World Bank WDI Total Population (SP.POP.TOTL, 1960–2025)
- **URL / Origen:** https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?format=json
- **Reloj y Brecha Máxima (`M2`):** `annual` (`Gap_Limit = 3.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Estadísticas demográficas oficiales anuales para pesos POPW desde 1960.
- **Orientación de Escala y Signo:** Habitantes individuales a mitad de año (> 0).
- **Licencia y Redistribución:** Creative Commons Attribution 4.0 International (CC BY 4.0) — World Bank Open Data Terms of Use.
- **Cita Académica Oficial:** World Bank. 2026. 'World Development Indicators (SP.POP.TOTL).' Washington, DC: The World Bank Group.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/wdi/wdi_sp_pop_totl_48.json`)

### `wdi_gdp_growth` — World Bank WDI Real GDP Annual Growth % (NY.GDP.MKTP.KD.ZG, 1961–2025)
- **URL / Origen:** https://api.worldbank.org/v2/country/all/indicator/NY.GDP.MKTP.KD.ZG?format=json
- **Reloj y Brecha Máxima (`M2`):** `annual` (`Gap_Limit = 3.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Tasa anual de crecimiento del PIB real en moneda constante para bit 1 de exog_shock_flag (< -2.0%).
- **Orientación de Escala y Signo:** Porcentaje anual (puntos porcentuales).
- **Licencia y Redistribución:** Creative Commons Attribution 4.0 International (CC BY 4.0) — World Bank Open Data.
- **Cita Académica Oficial:** World Bank. 2026. 'World Development Indicators (NY.GDP.MKTP.KD.ZG).' Washington, DC: The World Bank Group.
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/wdi/wdi_ny_gdp_mktp_kd_zg_48.json`)

### `maddison_2023` — Maddison Project Database 2023 (1789–2022, GGDC)
- **URL / Origen:** https://dataverse.nl/api/access/datafile/421302
- **Reloj y Brecha Máxima (`M2`):** `annual` (`Gap_Limit = 3.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo B` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Reconstrucción histórica pre-1960 para pesos demográficos POPW (pop * 1000) y recesiones nacionales (bit 1).
- **Orientación de Escala y Signo:** pop en miles de personas (convertido a personas * 1000.0); gdppc en dólares internacionales constantes 2011.
- **Licencia y Redistribución:** Creative Commons Attribution 4.0 International (CC BY 4.0) — GGDC / DataverseNL.
- **Cita Académica Oficial:** Bolt, Jutta, and Jan Luiten van Zanden. 2024. 'Maddison style estimates of the evolution of the world economy: A new 2023 update.' Journal of Economic Surveys 39(2): 631–671. https://doi.org/10.34894/INZBF2
- **Estado en Disco (`data/raw/`):** `downloaded` (`data/raw/maddison/mpd2023_web.xlsx`)

### `marpor_mpds` — Manifesto Project Dataset / MARPOR (MPDS, Europa + América Latina)
- **URL / Origen:** https://manifesto-project.wzb.eu/api/v1/list_core_versions
- **Reloj y Brecha Máxima (`M2`):** `electoral` (`Gap_Limit = 8.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Codificación de cuasi-oraciones en programas electorales publicados en cada elección (Tipo A puro).
- **Orientación de Escala y Signo:** rile en [-100, +100] (< 0 izquierda, > 0 derecha) con SE analítico de Benoit-Laver-Mikhaylov.
- **Licencia y Redistribución:** Términos de Uso del Manifesto Project (WZB / IfDem): gratuito para investigación y docencia; prohibido redistribuir el archivo crudo MPDS en repositorios públicos (mantener en .gitignore).
- **Cita Académica Oficial:** Lehmann, Pola, Simon Franzmann, et al. 2025/2026. 'The Manifesto Data Collection. Manifesto Project (MRG/CMP/MARPOR).' Berlin: WZB / Göttingen: IfDem. https://doi.org/10.25522/manifesto.mpds.2025a
- **Estado en Disco (`data/raw/`):** `ingested_manual` (`data/raw/manual/MPDataset_MPDS2025a_stata14.dta`, `8,893,430` bytes, `SHA-256 = 91b075c58c91…`)

### `stimson_mood` — Stimson Public Policy Mood (Mood5224.xlsx, USA 1952–2024)
- **URL / Origen:** https://stimson.web.unc.edu/data/
- **Reloj y Brecha Máxima (`M2`):** `biennial` (`Gap_Limit = 6.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo B` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Algoritmo dyad-ratios con suavizado hacia adelante y atrás; depositado manualmente en data/raw/manual/Mood5224.xlsx.
- **Orientación de Escala y Signo:** Centrado e invertido como (50.0 - Mood) en [-50, +50] (< 0 liberal/izquierda; > 0 conservador/derecha).
- **Licencia y Redistribución:** Datos académicos públicos de James A. Stimson (UNC Chapel Hill); atribución obligatoria.
- **Cita Académica Oficial:** Stimson, James A. 1999 (updated 2024). 'Public Opinion in America: Moods, Cycles, and Swings (Mood 1952–2024).' UNC Chapel Hill.
- **Estado en Disco (`data/raw/`):** `ingested_manual` (`data/raw/manual/Mood5224.xlsx`)
- **Cobertura Extraída en Staging:** `1` países · `1,123` filas · años `1952–2024`

### `dpi_2020` — Database of Political Institutions (DPI2023.csv, IDB 1975–2023)
- **URL / Origen:** https://publications.iadb.org/en/database-political-institutions-2020-dpi2020
- **Reloj y Brecha Máxima (`M2`):** `annual` (`Gap_Limit = 3.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = dynamic` · `step_hold_by_design = True`
- **Justificación Causal:** Codificación institucional ejecutiva anual con escalón LOCF entre elecciones (step_hold_by_design=True); usado como corroboración diagnóstica.
- **Orientación de Escala y Signo:** execrlc mapeado a {-1.0 Left, 0.0 Center, +1.0 Right} ('0' y '-999' -> NaN).
- **Licencia y Redistribución:** IDB Open Data (CC BY 3.0 IGO); depositado manualmente en data/raw/manual/DPI2023.csv.
- **Cita Académica Oficial:** Cruz, Cesi, Philip Keefer, and Carlos Scartascini. 2023. 'Database of Political Institutions 2023 (DPI2023).' Inter-American Development Bank.
- **Estado en Disco (`data/raw/`):** `ingested_manual` (`data/raw/manual/DPI2023.csv`)
- **Cobertura Extraída en Staging:** `47` países · `284` filas · años `1975–2023`

### `exec_calendar_usa` — U.S. Constitutional Executive & Congressional Term Calendar (1789–present)
- **URL / Origen:** https://www.archives.gov/electoral-college/historical
- **Reloj y Brecha Máxima (`M2`):** `metadata` (`Gap_Limit = 0.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Registro constitucional exacto de investiduras presidenciales, sucesiones e integración analítica ZOH del stock ejecutivo (semillas causales 1853-03-04 y 1933-03-04, cero fuga de futuro).
- **Orientación de Escala y Signo:** Stock exponencial causal en (-1, +1) (vida media 8.0 años) y contador de desgaste incumbente en años: en F4 (exec_signed_tenure_sawtooth) y F5 (exec_signed_tenure_qtr_sawtooth) lleva signo partidista (-Dem / +Rep), mientras que en F8 (F8.exec_signed_tenure_qtr_sawtooth) almacena duración incumbente sin signo (>= 0, ideology_kind='none'), sin renombrar el canal para preservar los 370/370 hashes de v1.2a.
- **Licencia y Redistribución:** Dominio público constitucional e histórico de los Estados Unidos (CC0 1.0).
- **Cita Académica Oficial:** U.S. National Archives & Records Administration. 'U.S. Constitutional Inauguration & Congressional Term Record (1789–present).'
- **Estado en Disco (`data/raw/`):** `deterministic_local_code` (`etl/connectors/exec_calendar.py`)
- **Cobertura Extraída en Staging:** `1` países · `340` filas · años `1857–2025`

### `ucsb_app_gallup` — UCSB American Presidency Project — Gallup Presidential Job Approval Archive (1941–2025)
- **URL / Origen:** https://www.presidency.ucsb.edu/statistics/data/presidential-job-approval
- **Reloj y Brecha Máxima (`M2`):** `quarterly` (`Gap_Limit = 1.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Encuestas contemporáneas Gallup agregadas causalmente por trimestre calendario según el punto medio exacto de trabajo de campo (start_date + end_date)/2 en 15 administraciones (FDR a Biden).
- **Orientación de Escala y Signo:** gallup_net_approval = mean(Approve - Disapprove) en [-100, +100] puntos porcentuales con SE muestral combinado; en F8 (USA_EXEC_APPROVAL_QUARTERLY), F8.exec_signed_tenure_qtr_sawtooth almacena duración incumbente sin signo (>= 0 años, ideology_kind='none', deterministic_counter=True, wsindy_derivative_allowed=False), sin renombrar el canal para mantener 370/370 hashes de v1.2a.
- **Licencia y Redistribución:** Archivo académico público con atribución obligatoria (The American Presidency Project, UC Santa Barbara; Gallup Poll Archive).
- **Cita Académica Oficial:** Woolley, John T., and Gerhard Peters. 2025. 'The American Presidency Project: Presidential Job Approval Archive (Gallup).' Santa Barbara, CA: University of California. https://www.presidency.ucsb.edu/
- **Estado en Disco (`data/raw/`):** `cached_or_downloaded` (`data/raw/ucsb_app/ucsb_app_gallup_bundle.json`)
- **Cobertura Extraída en Staging:** `1` países · `960` filas · años `1941–2025`

### `ucsb_app_popvote` — UCSB American Presidency Project — Presidential Popular & Electoral Vote (1828–2024)
- **URL / Origen:** https://www.presidency.ucsb.edu/statistics/data/presidential-election-mandates
- **Reloj y Brecha Máxima (`M2`):** `electoral` (`Gap_Limit = 8.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = none` · `step_hold_by_design = False`
- **Justificación Causal:** Resultados oficiales de voto popular y Colegio Electoral publicados en cada elección presidencial desde 1828, expresados relativamente al partido incumbente en la Casa Blanca (Regla Anti-Tony-Blair).
- **Orientación de Escala y Signo:** incumbent_party_pop_vote_margin_2p en [-100, +100]% e incumbent_party_ev_share en [0, 100]%, ideología neutra ('none').
- **Licencia y Redistribución:** Archivo académico público con atribución obligatoria (The American Presidency Project, UC Santa Barbara).
- **Cita Académica Oficial:** Woolley, John T., and Gerhard Peters. 2025. 'The American Presidency Project: Presidential Elections Data & Mandates (1828–2024).' Santa Barbara, CA: University of California.
- **Estado en Disco (`data/raw/`):** `cached_or_downloaded` (`data/raw/ucsb_app/ucsb_app_popvote_bundle.json`)
- **Cobertura Extraída en Staging:** `1` países · `150` filas · años `1828–2024`

### `anes_cdf` — ANES Time Series Cumulative Data File (1948–2024)
- **URL / Origen:** https://electionstudies.org/data-center/anes-time-series-cumulative-data-file/
- **Reloj y Brecha Máxima (`M2`):** `biennial` (`Gap_Limit = 6.0` años)
- **Clasificación Causal (`M4`) e Ideología:** `Tipo A` · `ideology_kind = dynamic` · `step_hold_by_design = False`
- **Justificación Causal:** Encuestas nacionales contemporáneas pre/post-electorales (Tipo A puro, sin reescalamiento retrospectivo); ponderadas con VCF0009x (fallback VCF0009z solo en >=2012 multimodo) y error estándar efectivo de Kish.
- **Orientación de Escala y Signo:** F10: termómetros partidistas en [-100, +100], autoubicación (VCF0803 - 4) en [-3, +3] y sorting |r| en [0, 1]; F10b: afecto neto sobre likes/dislikes (VCF0322) en [-10, +10] y fuerza partidista (VCF0305 - 1) en [0, 3].
- **Licencia y Redistribución:** American National Election Studies (Stanford University / University of Michigan): uso académico abierto bajo registro; el microdato crudo se mantiene localmente en data/raw/manual/ (.gitignore).
- **Cita Académica Oficial:** American National Election Studies. 2026. 'ANES Time Series Cumulative Data File [dataset and documentation].' February 5, 2026 version. www.electionstudies.org.
- **Estado en Disco (`data/raw/`):** `ingested_manual` (`data/raw/manual/anes_timeseries_cdf_csv_20260205.csv`)
- **Cobertura Extraída en Staging:** `1` países · `114` filas · años `1952–2024`


---

## 3. Extensión `Gate 1 v2.0b` (`wave = v2.0b_marpor`, Contrato `v2.0.3`)

Esta extensión completa la ingesta abierta y manual de `Stage 2 Global` (`P0 + P1 [ESP/COL] + P2 [GBR] + MARPOR MPDS2025a + CIS España 1978–2026`) manteniendo intactos bit a bit los `375` tensores `.npz` de `v1.2b` (`V20 = PASS`, `20/20` Red Team `V1–V20 = PASS_ZERO_LEAKS`).

### 3.1 Matriz de Fuentes Nuevas y Ampliadas (`data/raw/gate1_raw_manifest_v2_0.json`)

| `source_id` | Reloj | Clase (`M4`) | `smoothing_causality` | Acceso | Estado Real (`v2.0b`) | Bytes | SHA-256 (12c) | Licencia |
| :--- | :---: | :---: | :--- | :---: | :---: | ---: | :---: | :--- |
| `wdi_pop` *(CDN ZIP)* | `annual` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `open_script` | **downloaded** | 90,337 | `f9340a4c8ffa` | CC BY 4.0 |
| `wdi_gdp_growth` *(CDN ZIP)* | `annual` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `open_script` | **downloaded** | 140,770 | `a8928df6f268` | CC BY 4.0 |
| `wdi_cpi_inflation` | `annual` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `open_script` | **downloaded** | 114,880 | `09f784d70cf4` | CC BY 4.0 |
| `wdi_unemp_ilo` (`1991+`) | `annual` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `open_script` | **downloaded** | 47,579 | `dab4a9cd5934` | CC BY 4.0 |
| `wdi_unemp_nat` (`pre-1991`) | `annual` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `open_script` | **downloaded** | 39,392 | `27e989e29820` | CC BY 4.0 |
| `garzia_affective_polarization` | `electoral` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `open_script` | **downloaded** (`139` filas `3ch`) | 19,154 | `5c43b6fc3a81` | CC0 1.0 |
| `gbr_bartle_policy_mood` | `annual` | `B` | `BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS` | `open_script` | **downloaded** (`N=51` en `S1_DEV`) | 9,294 | `fc4dad0810c4` | CC0 1.0 |
| `ead_v3_approval` | `quarterly` | `B` | `BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD` | `manual` | **ingested_manual** (`4,718` filas reales) | 898,433 | `9f627185e0f8` | Open Academic (EAP) |
| `marpor_mpds` (`MPDS2025a`) | `electoral` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `manual_or_api_key` | **ingested_manual** (`26+24 RC`) | 8,893,430 | `91b075c58c91` | MARPOR Academic ToU |
| `esp_cis_barometer_series` | `quarterly` | `A` | `PURE_FORWARD_OR_CONTEMPORANEOUS` | `manual` | **ingested_manual** (`131` trim. `ESP`) | 3,312,996 | `f32ccc6bc412` | CIS Open Academic |

### 3.2 Fichas Documentales de Nuevas Fuentes `v2.0`

#### `wdi_cpi_inflation`, `wdi_unemp_ilo`, `wdi_unemp_nat` — Escudo Macroeconómico WDI (`Q2`, `48/48` países)
- **URL / Origen:** `https://api.worldbank.org/v2/en/indicator/<CODE>?downloadformat=csv` (`FP.CPI.TOTL.ZG`, `SL.UEM.TOTL.ZS`, `SL.UEM.TOTL.NE.ZS`, con *fallback* JSON).
- **Clasificación Causal (`M4`):** `Tipo A` · `ideology_kind = none` · `PURE_FORWARD_OR_CONTEMPORANEOUS`.
- **Transformaciones e Higiene Obligatoria:** `wdi_cpi_asinh = asinh(wdi_cpi_inflation_pct / 10.0)` (antisimétrica y robusta a hiperinflaciones `> 1,000%`); `wdi_unemp_ilo_pct` estrictamente `>= 1991` (`0` no-nulos `< 1991`, jamás concatenada con `wdi_unemp_nat_pct`, protegido por `UnempRegimeConcatenationError`).
- **Licencia y Cita:** CC BY 4.0 — World Bank. 2026. *World Development Indicators*. Washington, DC: The World Bank Group.
- **Estado en Disco:** `data/raw/wdi/wdi_*_csv.zip` $\to$ `data/canonical/panels/wdi_macro_controls_v2_0.parquet` (`2,978` filas, `48` países, `1960–2025`; espejo `s1_dev/`: `216` filas `1960–1995`).

#### `ead_v3_approval` — Executive Approval Database v3.0 (`EAD 3.0 Quarterly_11282023.csv`)
- **URL / Origen:** `https://www.executiveapproval.org/download/` (OSF `https://osf.io/kmw7q/`), depositado manualmente en `data/raw/manual/EAD 3.0 Quarterly_11282023.csv` (mantenido fuera de git vía `.gitignore`).
- **Reloj y Clasificación Causal (`M4`):** `quarterly` (`Gap_Limit = 1.0` año) · **`Tipo B`** (`BILATERAL_DYAD_RATIOS_FORWARD_BACKWARD`, físicamente bloqueado en `Q6` por `CausalClassViolationError`).
- **Reglas de Extracción (`etl/connectors/ead_approval.py`):** filtro estricto anti-interpolación `(app_marginals_obs > 0) & (neg_marginals_obs > 0)` (`1,481` filas imputadas eliminadas de `6,199`; `4,718` filas genuinas retenidas); desambiguación semipresidencial determinista (`FRA -> France_Pres`, `POL/PRT/CZE/FIN -> *_Exec`); emisión de `5` canales (`signed_ead_unsmoothed_qtr` primario `Q1/Q3`, `raw_net_ead_unsmoothed_qtr` y `exec_unsigned_tenure_qtr_sawtooth` habilitados para `Q4 Arm 4B.2`, `exec_exp_stock_qtr_d8yr`, y `signed_ead_smoothed_qtr` sensibilidad). En `v2.0b_marpor`, `32` países en `EAD` (`31` no-USA + `USA`) llevan signo ejecutivo `Tipo A` dinámico (`marpor_rile` o `dpi_execrlc`).
- **Licencia y Cita:** Datos académicos públicos con atribución obligatoria — Carlin, Ryan E., Jonathan Hartlyn, Timothy Hellwig, Gregory J. Love, Cecilia Martínez-Gallardo, Matthew M. Singer, Juan S. Gómez-Cruces, and Hilal Sert. 2023. *Executive Approval Database 3.0*. www.executiveapproval.org.
- **Cobertura Canónica (`v2.0b`):** `24` países `RC` (`3 ESPECTRAL + 21 PANEL`, incl. `ESP`, `COL`, `GBR`) + `2` cortes `S1_DEV <= 1995` (`USA`, `GBR`).

#### `garzia_affective_polarization` — Garzia, Ferreira da Silva & Maye (2023) Longitudinal Affective Polarization
- **URL / Origen:** Harvard Dataverse `doi:10.7910/DVN/3D97LV` (`https://dataverse.harvard.edu/api/access/datafile/6933572`).
- **Reloj y Clasificación Causal (`M4`):** `electoral` (`Gap_Limit = 8.0` años) · **`Tipo A`** (`PURE_FORWARD_OR_CONTEMPORANEOUS`, `q6_eligible = True`).
- **Variables y Estado `v2.0b`:** `pap_electorate` y `lap_electorate` ensamblados con `marpor_rile_center` en `GARZIA_AFFECT_ELECTION` (`3` canales `Tipo A`, `139` filas en `16` países sobre `189` filas de *staging*, `vparty_contamination = False`), emitiendo **`7` tensores `RC`** (`2 ESPECTRAL` [`DEU, GBR`] + `5 PANEL` [`AUS, CAN, NOR, SWE, USA`]).
- **Licencia y Cita:** CC0 1.0 Public Domain Dedication — Garzia, Diego, Frederico Ferreira da Silva, and Simon Maye. 2023. *Affective Polarization in Comparative and Longitudinal Perspective*. Public Opinion Quarterly / Harvard Dataverse `doi:10.7910/DVN/3D97LV`.

#### `gbr_bartle_policy_mood` — British Policy Mood 1945–2015 (Bartle, Dellepiane-Avellaneda & McGann 2019)
- **URL / Origen:** Harvard Dataverse `doi:10.7910/DVN/RKHLSH` (`https://dataverse.harvard.edu/api/access/datafile/3127850`).
- **Reloj y Clasificación Causal (`M4`):** `annual` (`Gap_Limit = 3.0` años, ancla `year + 0.5` verificada vía dummy `y1974 == 1` en índice `29`) · **`Tipo B`** (`BILATERAL_DYAD_RATIOS_UNSMOOTHED_BACKWARD_PASS`, bloqueado en `Q6`).
- **Orientación de Signo:** invertido a `gbr_mood_right_50_minus_mood180u = 50.0 - mood180_u` (`< 0` izquierda/liberal, `> 0` derecha/conservador), emparejado con `cab_exp_stock_ann_d3yr` (`tau_1/2 = 3.0` años, primario Clase II) y `cab_exp_stock_ann_d8yr` (`8.0` años). Aporta **`N = 51` años continuos (`1945–1995`, `ESPECTRAL`) en `S1_DEV`**.
- **Licencia y Cita:** CC0 1.0 Public Domain Dedication — Bartle, John, Sebastian Dellepiane-Avellaneda, and Anthony McGann. 2019. *Policy accommodation versus electoral turnover: policy representation in Britain, 1945–2015*. Journal of Public Policy / Harvard Dataverse `doi:10.7910/DVN/RKHLSH`.

#### `col_cede_and_vparty` (`COL_ELECTORAL_COMPETITION`) — Kit Nacional Colombia
- **Origen Activo (`v2.0b`):** escrutinios electorales crudos `v2pavote` en `data/raw/vparty/vparty.RData` (`28` elecciones `COL 1931–2018`, `Tipo A` puro, `enp_votes`, `top2_concentration`, `ideology_kind = "none"` para cumplir Anti-Tony-Blair durante el Frente Nacional `1958–1974`). Incluye *hook* automático si se deposita manualmente `data/raw/manual/col_cede*.*` (`Uniandes DataHub doi:10.71590/R2KLKI`, prohibido automatizar por puerta anti-bot).

#### `marpor_mpds` — Manifesto Project Dataset (`MPDataset_MPDS2025a_stata14.dta`)
- **Estado Activo (`v2.0b_marpor`):** `ingested_manual` (`8,893,430` bytes, `SHA-256 = 91b075c58c91…`, mantenido fuera de git vía `.gitignore`).
- **Reglas de Extracción (`etl/connectors/marpor.py`):** cruce `ParlGov × PartyFacts` exigiendo cobertura `>= 70 %` de escaños ministeriales/parlamentarios, cero *look-ahead* (`t_manifesto <= t_cab`, `LookAheadViolationError` `V16`) y clasificación estricta `M1–M6`.
- **Cobertura Canónica (`v2.0b`):**
  - `MARPOR_CABINET_SUPPLY` (`5` canales `Tipo A`, `q6_eligible = True`, reloj primario `F1` en `Cámara 3A`): **`26` países `RC`** (`21 ESPECTRAL` + `5 PANEL`) + **`5` cortes `S1_DEV <= 1995`** (`DEU, GBR, NLD, SWE, USA`).
  - `PARTY_POLES_MARPOR` (`6` canales `Tipo A` con `galtan` y cuantiles `p10/p90`, `f1_prohibited = True`): **`24` países `RC`** (`22 ESPECTRAL` + `2 PANEL`) + **`3` cortes `S1_DEV <= 1995`** (`GBR, NLD, SWE`).

#### `esp_cis_barometer_series` (`ESP_CIS_SYMPATHY_QUARTERLY`) — Series Históricas Oficiales CIS España (`1978–2026`)
- **URL / Origen:** Banco de Datos del Centro de Investigaciones Sociológicas (`https://www.cis.es/`), depositado manualmente en `data/raw/manual/esp_cis_official_series_1978_2026.csv` (`3,312,996` bytes, `SHA-256 = f32ccc6bc412…`, respaldo JSON `b57d260280fb…`, fuera de git vía `.gitignore`).
- **Reloj y Clasificación Causal (`M4`):** `quarterly` (`Gap_Limit = 1.0` año) · **`Tipo A`** (`PURE_FORWARD_OR_CONTEMPORANEOUS`, `q6_eligible = True`, `f1_prohibited = True`, `0` interpolación).
- **Reglas de Extracción (`etl/connectors/esp_cis.py`):** intersección trimestral estricta entre intención directa de voto (`vote_intention`, `233` oleadas en `148` trimestres, ponderada dinámicamente por el manifiesto `MARPOR rile(t_e <= t)` vigente sin anacronismos Anti-Tony-Blair; `51/52` etiquetas partidistas cruzadas) y autoubicación ideológica (`ideology_scale_1_10`, `446` oleadas en `166` trimestres, masa extrema `(1+2+9+10)`), acoplada con `exec_exp_stock_qtr_d3yr` (`stock_sign_sources = ["marpor_rile"]`).
- **Cobertura Canónica (`v2.0b`):** `1` tensor `RC` (`ESP_ESP_CIS_SYMPATHY_QUARTERLY_RC_S1.npz`, `SHA-256 = 46c98f64198c…`), **`131` trimestres continuos observados (`1989Q4–2023Q1`, `33.25` años, veredicto `PANEL`)**, bloqueado en `Gate 2` (`V16`).
- **Licencia y Cita:** Datos públicos del CIS con atribución obligatoria — Centro de Investigaciones Sociológicas (CIS). 2026. *Series temporales de barómetros mensuales (intención de voto y autoubicación ideológica, 1978–2026)*. Madrid: CIS.

### 3.3 Resumen de Artefactos Canónicos `v2.0b_marpor` (Nivel 1, Cero Lectura `S2_OOS`)

- **Tensores `.npz`:** `375` preservados `v1.2b` (`splits_manifest.json`) + `210` añadidos `v2.0` (`MARPOR_CABINET_SUPPLY`: `26 RC + 5 S1_DEV`; `PARTY_POLES_MARPOR`: `24 RC + 3 S1_DEV`; `GARZIA_AFFECT_ELECTION`: `7 RC`; `ESP_CIS_SYMPATHY_QUARTERLY`: `1 RC`; `INST_EROSION_ANNUAL`: `50 RC + 5 S1_DEV`; `EAD_DYAD_APPROVAL_QUARTERLY`: `24 RC + 2 S1_DEV`; `GBR_POLICY_MOOD_ANNUAL`: `1 RC + 1 S1_DEV`; `COL_ELECTORAL_COMPETITION`: `1 RC`; respaldos `Tipo B` `VPARTY_CABINET_SUPPLY`: `30 RC` y `VPARTY_POLES`: `30 RC`) = **`585` `.npz`** sellados en `data/canonical/splits_manifest_v2_0.json` (`SHA-256 = 666e4b1c7b90…`; `44` tensores autorizados en `Gate 2`).
- **Paneles Parquet `v2.0`:**
  - `data/canonical/panels/wdi_macro_controls_v2_0.parquet` (`2,978` filas, `48` países, `1960–2025`; espejo `s1_dev/`: `216` filas).
  - `data/canonical/panels/cabinet_episodes_v2_0.parquet` (`1,574` episodios, `48` países: `1,347` ParlGov + `227` DPI, `1,446` competitivos no-USA, `116` *caretaker*, `3` pacto `COL 1962/66/70`, `0` filas `parlgov_family_pre1975_offline_fallback` en eras cubiertas por `MARPOR`; espejo `s1_dev/`: `93` episodios con `82 marpor_rile`).
