# Radiografía Ex-Ante Nivel 1 de Cobertura y Poder en 47 Países Vírgenes (`W1-B`)

- **Atestación de ceguera (`AGENTS.md`):** `s2_oos_files_opened_count = 0` (`0` archivos `.npz`, `0` archivos `.parquet`, `0` archivos `data/raw/` abiertos).
- **Universo evaluado:** `47` países vírgenes (`PRIMARY_BLIND = 42` + `CONTINUATION_S1_FULL = 5` `['CRI', 'DEU', 'GBR', 'NLD', 'SWE']`; `USA` segregado como `BENCHMARK_CALIBRADO_POST_STAGE1`).
- **Cobertura teórica `MARPOR` (`MARPOR_COUNTRY_TO_ISO3` sin `USA`):** `41/47` países (`WEST = 21/21`, `LATAM = 12/18`, `CEE = 8/8`); **`6` países sin `MARPOR`:** `GTM, HND, NIC, PRY, SLV, VEN`.

---

## 1. Síntesis Comparativa `v2.0a_open` vs `v2.0b_marpor` por Pregunta (`Q1–Q6`)

| Pregunta / Sub-brazo | `v2.0a_open` (`47p`) | `v2.0b_marpor` Techo Nominal (`47p`) | `v2.0b_marpor` Piso Conservador (`47p`) | Desglose `PRIMARY_BLIND (42)` / `CONT_S1 (5)` en `v2.0b` (Techo -> Piso) |
| :--- | :---: | :---: | :---: | :---: |
| **`Q1` (`F1` Reloj Primario `n >= 10`)** | `32/47` | **`42/47`** | **`36/47`** | `37+5` -> `31+5` |
| **`Q2` (`F2` Kuramoto + Triple Escudo `WDI`)** | `43/47` (`3/3` cestas) | **`43/47`** (`3/3` cestas) | **`43/47`** (`3/3` cestas) | `38+5` |
| **`Q3A` (`ESP–COL` sin interpolación)** | `1` plano (`EAD`, no-FDR) | `1` seguro (`EAD`) + `1` cand. (`MARPOR`) | `1` seguro (`EAD`, `<10` años comunes `MARPOR`) | `ESP, COL` en `PRIMARY_BLIND` |
| **`Q3B` (`F2` Permutación 3 Regímenes)** | `32/47` (`3/3` reg.) | **`42/47`** (`3/3` reg.) | **`36/47`** (`3/3` reg.) | `37+5` -> `31+5` |
| **`Q4 Arm 4B.1` (`cabinet_episodes` `cloglog FE`)** | `47/47` (`1,446` ep.) | **`47/47`** | **`47/47`** | `42+5` |
| **`Q4 Arm 4B.2` (Desgaste / `IQR` `EAD 3.0`)** | `23/47` | **`23/47`** | **`23/47`** | `20+3` |
| **`Q4 Arm 4A` (`WWZ` deriva `Span >= 75a` si `F1`)** | `11/47` | **`11/47`** | **`11/47`** | `9+2` |
| **`Q5` (`F3` Polarización / Afecto `Garzia`+`MARPOR`)** | `44/47` | **`46/47`** | **`46/47`** | `41+5` -> `41+5` |
| **`Q5` (`F3` Erosión Institucional `join year_ref`)** | `39/47` | **`42/47`** | **`41/47`** | `37+5` -> `36+5` |
| **`Q6` (`F4` Sismógrafo `Tipo A` `N_pref >= 11`)** | `23/47` (`26` c/sensor) | **`41/47`** | **`31/47`** | `36+5` -> `26+5` |

---

## 2. Cuatro Cuellos de Botella Estructurales Detectados Ex-Ante

### 2.1 `ESPECTRAL` vs `PANEL` y Frontera de Poder `SAFEGUARD-3` en `Q1` (`F1`)
- En `v2.0a_open`, de los `32` países con reloj `F1`, `20` tienen veredicto `ESPECTRAL` y `12` caen en `PANEL`. En `EAD_DYAD_APPROVAL_QUARTERLY` (`23` países no-USA), solo **`2/23`** (`DNK, GBR`) son `ESPECTRAL` frente a **`21/23` `PANEL`**; en `VPARTY_CABINET_SUPPLY`, **`9/29` `ESPECTRAL`** vs **`20/29` `PANEL`**.
- En `v2.0b_marpor`, únicamente **`19/47`** democracias parlamentarias largas alcanzan `n_obs >= 18` para mapear a `G15_PARL_DYNAMIC_24` (`GSJS = 0.854 >= 0.85`). Las democracias de tercera ola (`CEE_8`, `ESP`, `PRT`, `GRC`, `LATAM` post-1978/1990) mapean a `G4_ELECTORAL_16_MOD` o `G5_ELECTORAL_14_HIGH`, quedando sujetas al filtro `SAFEGUARD-3` (`underpowered_registry` si sensibilidad `< 0.85`).
- Además, **`10` países `MARPOR`** tienen muestra electoral continua estimada `<= 10` (`CHL=9, PAN=9, PER=8, CZE=10, EST=9, HUN=10, LTU=9, POL=10, SVK=8, SVN=10`), situándose exactamente en el borde `n_obs >= 10` de `_evaluate_primary_f1_spell_v2`.

### 2.2 Cobertura `Q6` (`Tipo A` Estricto) y Umbral `eval_end >= 11`
- En `v2.0a_open`, `Q6` solo alcanza **`23/47`** países (`21 WEST`, **`1/18 LATAM` [`COL`]**, **`1/8 CEE` [`LVA`, `n=11`]**), porque `CZE, POL, SVN` quedan en `n=10 < 11` (`INSUFFICIENT_PREFIX_N`) y todas las series `EAD_DYAD` / `VDEM` / `VPARTY` están físicamente bloqueadas (`Tipo B`).
- En `v2.0b_marpor`, `MARPOR_CABINET_SUPPLY` amplía el techo nominal `Tipo A` a **`41/47`** países (`12/18 LATAM`, `8/8 CEE`), pero el requisito *walk-forward* `eval_end >= min_prefix_obs(8) + 3 = 11` elecciones pre-quiebre deja un piso conservador de **`31/47`** países (`10` países `CEE`/`LATAM` tardíos con `< 11` elecciones estimadas).

### 2.3 Intersección Exacta `ESP–COL` sin Interpolación en `Q3A`
- **`EAD_DYAD_APPROVAL_QUARTERLY` (`1993–2021` común):** `ESP` (`1984–2021`, `n=142`) y `COL` (`1993–2021`, `n=104`) garantizan `>= 10` trimestres exactos sin interpolación, aportando comparación díada válida en `q3a_dyad_comparisons` (`enters_f2_fdr = False` por `AutoDowngradeTo3B`).
- **`MARPOR_CABINET_SUPPLY` (único candidato `F2 BH-FDR` en `Q3A`):** `_match_exact_grid_zero_interpolation` exige **`>= 10` años electorales `year_ref` idénticos**. Con `~15` elecciones en `ESP` (`1977+`) y `~12` en `COL` post-Frente Nacional (`1978+`, ciclo fijo cada `4` años), solo coinciden ~`2–5` años calendario (`< 10`), por lo que el cruce electoral sin interpolación quedará bajo umbral salvo uso de malla trimestral `Tipo A` (`EXEC_APPROVAL_QUARTERLY`).

### 2.4 Diagnóstico de los `6` Países sin Cobertura `MARPOR` (`GTM, HND, NIC, PRY, SLV, VEN`)

| ISO3 | `Q1` (`F1`) | `Q2` (`WDI` Sync) | `Q4 4B.1` (Gabinetes) | `Q4 4B.2` (`EAD`) | `Q5` Polarización | `Q5` Erosión | `Q6` (`Tipo A`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `GTM` | No | No | Sí | No | No | No | **No (`0` Tipo A)** |
| `HND` | No | Sí (`EAD_DYAD_APPROVAL_QUARTERLY`) | Sí | Sí (`EAD`) | Sí (`VDEM_IDEOL`) | Sí | **No (`0` Tipo A)** |
| `NIC` | No | Sí (`EAD_DYAD_APPROVAL_QUARTERLY`) | Sí | Sí (`EAD`) | Sí (`VDEM_IDEOL`) | Sí | **No (`0` Tipo A)** |
| `PRY` | No | Sí (`VDEM_IDEOL`) | Sí | No | Sí (`VDEM_IDEOL`) | No | **No (`0` Tipo A)** |
| `SLV` | No | Sí (`EAD_DYAD_APPROVAL_QUARTERLY`) | Sí | Sí (`EAD`) | Sí (`VDEM_IDEOL`) | Sí | **No (`0` Tipo A)** |
| `VEN` | Sí (`VPARTY n=10`) | Sí (`EAD_DYAD_APPROVAL_QUARTERLY`) | Sí | Sí (`EAD`) | Sí (`VDEM_IDEOL`) | Sí | **No (`0` Tipo A)** |

- **Síntesis de los `6` países no-MARPOR:** `6/6` entran en `Q4 Arm 4B.1` (`cabinet_episodes`), `5/6` en `Q2` y `Q5` Polarización (`GTM` carece de `EAD_DYAD` y `VDEM_IDEOL`), `4/6` en `Q4 Arm 4B.2` y `Q5` Erosión (`HND, NIC, SLV, VEN`), solo **`1/6` (`VEN`)** dispone de respaldo `VPARTY_CABINET_SUPPLY` (`n=10`) en `Q1`, y **`0/6` califican en `Q6`**.
