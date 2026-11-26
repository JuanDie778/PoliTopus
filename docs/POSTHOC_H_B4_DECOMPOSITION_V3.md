# Descomposición Post-Hoc Exploratoria de `H_B4` (`HR = 0.6635`) y la Paradoja Post-1996 (`H_B3` vs `H_B4`)

> [!CAUTION]
> **Etiqueta Epistémica Obligatoria: `NOTA_POSTHOC_EXPLORATORIA_V3`**  
> Este documento recoge una auditoría forense **post-hoc exploratoria** realizada tras el sellado y ejecución única confirmatoria de `Stage 3 (Física B v3.0)`. **No** altera ni reabre ningún veredicto del libro mayor confirmatorio sellado ([`3a_v3_fdr_ledger.json`](../reports/physics_b_v3_global/chamber_3a/3a_v3_fdr_ledger.json)), ni modifica ningún archivo con `.sha256`.

---

## 1. Veredicto Ejecutivo

La aparente **"paradoja post-1996"** que asomó en los resultados agregados de `Stage 3` —mayor castigo electoral al gobierno (`H_B3`: `-2.082 pp` post-1996, `p_t = 0.0398`, `p_wild = 0.023`) coexistiendo con gabinetes ~`34 %` más estables (`H_B4`: `HR = 0.6635`, `p = 0.001`)— **NO existe como choque estructural simultáneo post-1996**:

1. **La mitad electoral (`H_B3 = -2.08 pp`) es un artefacto de línea base histórica (`1945–1974`) y tendencia secular:** al restringir a `1975–1995 vs 1996–2024`, el castigo electoral adicional desaparece (`PRIM17`: **`-0.575 pp`**, `p_t = 0.5330`, `p_wild = 0.5356`; `PARLGOV_26` directo: **`-0.063 pp`**, `p = 0.9552`). Incluso en la ventana completa `1945–2023`, añadir una tendencia lineal invierte el escalón post-1996 a **`+2.033 pp`** (`p_t = 0.0989`), la pérdida del partido del primer ministro (`dv_pm`) es nula (`-0.889 pp`, `p = 0.3266`), y excluir las `12` elecciones con desaparición de `parlgov_party_id >= 5 pp` (reteniendo los `17` países, `N = 337`) saca `PRIM17 Full` de significancia (`-1.748 pp`, `p_t = 0.0723`). En `>= 1975`, `H_B1` (`p = 0.235`), `H_B2` (`coef = +0.00077, p = 0.993`) y `H_B3` (`p = 0.533`) son simultáneamente nulos.
2. **La mitad de supervivencia (`H_B4 HR = 0.6635`) refuta definitivamente la hipótesis original de aceleración post-1996 (`HR > 1`, `p_accel = 1.000`), pero mezcla `4` capas y artefactos heterogéneos:**
   - **`40.0 %` de los episodios pre-1996 de `ParlGov` (`314/785`) pertenecen a `1900–1944`** (`med = 1.017 yr`).
   - **`DPI_18` (`LATAM_18`) cae a nulo exacto (`HR = 1.0005, p = 0.998` en `>= 1985` sin `{BOL, NIC, VEN}`)** tras retirar `26` dictaduras/golpes con congreso cerrado (`enp_parliament_seats = NaN` imputado en [`physics_b_v3_panel.py`](../scripts/physics_b_v3_panel.py) y valores por defecto `minority=False, coalition=False` en [`etl/connectors/dpi.py`](../etl/connectors/dpi.py)) y el error de segmentación `BOL 2006–2023` (`18 yr` sin separar Morales/Áñez/Arce).
   - **`CEE_8` (`HR_net = 0.6229, p = 0.0472`)** refleja consolidación natural tras la transición poscomunista (`1.08 -> 1.36 yr`).
   - En Occidente parlamentario puro (**`WEST_PARL_16`**, excluyendo `CHE` de ciclo fijo `4.00 yr` y `FRA` con `5` gabinetes-puente del `quinquennat` post-2002 de `0.08–0.11 yr` codificados como `caretaker=0`), el hazard condicional **sí baja post-1975 (`HR_net = 0.6533, p_t = 0.0126`; `PRIM17 >= 1975: HR_net = 0.6315, p_t = 0.0058`)** y no se revierte en `2008–2024` (`75–95 vs 08–24`: `HR_net = 0.6299, p = 0.0039`).
3. **Qué explica ese `HR_net = 0.63–0.65` parlamentario contemporáneo:**
   - Mientras la duración *bruta* de los gobiernos **mayoritarios** en `WEST_PARL_16` cayó tras 2008 (`2.26 -> 2.86 -> 1.87 yr`, `HR_crude 75–95 vs 08–24 = 0.829, p = 0.178`), los gobiernos **en minoría** y parlamentos fragmentados (`ENP = 3.80 -> 4.67`) se volvieron casi igual de duraderos (`med_min: 1.41 -> 2.61 -> 1.85 yr`, interacción `era * minority = -0.654, t = -2.52, p = 0.024`).
   - El efecto exhibe una **fuerte violación de riesgos proporcionales**: ocurre exclusivamente en supervivencia **temprana/intralegislatura (`1–2.5 yr: HR_net = 0.470, p = 0.0014`)** y desaparece por completo en **`> 2.5 yr` (`HR_net = 0.891, p = 0.584`)**.
   - Se concentra en `4` transiciones/reformas institucionales (`SWE` 3→4 años en 1994, `ITA` II República, `IRL` 1981–82, `PRT` post-1975): al excluir `{SWE, ITA, IRL, PRT}`, `WEST_PARL_16 >= 1975` queda en **`HR_crude = 0.9997 (p = 0.998)`** y **`HR_net = 0.8660 (p = 0.306)`**, y la prueba de signos país por país es nula en todos los estratos (`9/16`, `p = 0.804`).

---

## 2. Descomposición de `H_B4` por Ventanas, Estratos y Sub-Eras (`n_boot = 9,999`)

### 2.1 Ventanas Temporales y Estratos Constitucionales

| Muestra y Ventana | `M` | `N` (`pre/post`) | Med. `pre -> post` (`yr`) | `HR_crude` (`p_t`) | `HR_net` (`t_LW`, `p_t`) | `p_2c` (`9,999`) | Weibull `HR` (`p`) |
| :--- | ---: | ---: | :---: | :--- | :--- | ---: | :--- |
| `ALL_44` Full (`1900–2023`, sellado) | 44 | 1,323 (`893/430`) | `1.60 -> 2.06` | `0.703` (`<.001`) | **`0.6635`** (`-5.073`, `<.0001`) | `0.0001` | `0.6696` (`0.0001`) |
| `ALL_44 >= 1945` | 44 | 1,009 (`579/430`) | `1.97 -> 2.06` | `0.734` | `0.6827` (`-4.795`, `<.0001`) | `0.0001` | `0.6526` (`0.0001`) |
| `ALL_44 >= 1975` | 44 | 750 (`320/430`) | `2.27 -> 2.06`\* | `0.772` (`.0074`) | `0.7331` (`-3.146`, `0.0030`) | `0.0030` | `0.6986` (`0.0008`) |
| `ALL_44 >= 1985` | 44 | 599 (`169/430`) | `2.52 -> 2.06`\* | `0.856` | `0.8181` (`-1.665`, `0.1032`) | `0.1051` | `0.7767` (`0.0321`) |
| `PARLGOV_26 >= 1975` | 26 | 536 (`212/324`) | `1.63 -> 1.74` | `0.767` (`.0298`) | `0.6893` (`-2.905`, `0.0076`) | `0.0083` | `0.6853` (`0.0015`) |
| `WEST_PG_18` (`+CHE,FRA`) `>= 1975` | 18 | 376 (`175/201`) | `1.79 -> 2.10` | `0.807` (`.1258`) | `0.7563` (`-1.808`, `0.0884`) | `0.0917` | `0.7335` (`0.0320`) |
| **`WEST_PARL_16` (`\ {CHE,FRA}`) `>= 1945`** | 16 | 550 (`374/176`) | `1.72 -> 2.27` | `0.725` | **`0.6394`** (`-4.138`, `0.0009`) | `0.0012` | `0.6545` (`0.0012`) |
| **`WEST_PARL_16` (`\ {CHE,FRA}`) `>= 1975`** | 16 | 331 (`155/176`) | `1.79 -> 2.27` | `0.771` (`.0969`) | **`0.6533`** (`-2.831`, `0.0126`) | `0.0150` | `0.6595` (`0.0076`) |
| **`PRIM17` (emparejado `H_B3`) `>= 1945`** | 17 | 569 (`382/187`) | `1.70 -> 2.18` | `0.705` | **`0.6215`** (`-4.424`, `0.0004`) | `0.0010` | `0.6401` (`0.0004`) |
| **`PRIM17` (emparejado `H_B3`) `>= 1975`** | 17 | 350 (`163/187`) | `1.72 -> 2.18` | `0.738` (`.0543`) | **`0.6315`** (`-3.178`, `0.0058`) | `0.0070` | `0.6464` (`0.0029`) |
| `CEE_8` Full (`1989–2023`) | 8 | 160 (`37/123`) | `1.08 -> 1.36` | `0.651` | `0.6229` (`-2.404`, `0.0472`) | `0.0472` | `0.6331` (`0.0259`) |
| `DPI_18` Full (`1975–2023`) | 18 | 214 (`108/106`) | `4.00 -> 4.00` | `0.783` (`.1322`) | `0.7892` (`-1.601`, `0.1279`) | `0.1301` | `0.6660` (`0.1344`) |
| `DPI_18` sin `26` `enp_NaN` (dictaduras) | 18 | 188 (`82/106`) | `4.00 -> 4.00` | `0.910` (`.5646`) | `0.8828` (`-0.818`, `0.4247`) | — | `0.7417` (`0.2186`) |
| `DPI_18 >= 1985` sin `{BOL,NIC,VEN}` | 15 | 139 (`44/95`) | `4.00 -> 4.00` | — | **`1.0005`** (`+0.003`, `0.9980`) | — | `0.9909` (`0.9691`) |
| `ALL_44 >= 1975` limpio (`-DPI_NaN -BOL/NIC/VEN -CEE_8`) | 33 | 541 (`232/309`) | — | `0.853` (`.1431`) | `0.8409` (`-1.522`, `0.1378`) | — | — |

*\*Paradoja de Simpson en `ALL_44 >= 1975`: la mediana agregada cae (`2.27 -> 2.06 yr`) pese a `HR < 1` porque `DPI` (`med = 4.0 yr`) baja del `33.8 %` al `24.7 %` de los episodios mientras `CEE_8` (`med = 1.08–1.36 yr`) sube del `11.6 %` al `28.6 %`.*

### 2.2 Sub-Eras (`1975–95` vs `1996–2007` vs `2008–24`), Minorías y Violación de Riesgos Proporcionales

- **Mayorías vs minorías en `WEST_PARL_16 >= 1975`:**
  - `1975–1995` (`ENP = 3.80`, `min = 24.5 %`): `med_maj = 2.26 yr` (`N = 117`), `med_min = 1.41 yr` (`N = 38`).
  - `1996–2007` (`ENP = 3.92`, `min = 27.8 %`): `med_maj = 2.86 yr` (`N = 52`), `med_min = 2.61 yr` (`N = 20`).
  - `2008–2024` (`ENP = 4.67`, `min = 32.7 %`): `med_maj = 1.87 yr` (`N = 70`), `med_min = 1.85 yr` (`N = 34`).
  - **Disociación `crude` vs `net`:** `WEST_PARL_16` `75–95 vs 08–24` da `HR_crude = 0.8293` (`t = -1.41, p = 0.1775`), pero **`HR_net = 0.6299` (`t = -3.41, p = 0.0039`)** (en `PRIM17`: `HR_net = 0.6243, p = 0.0013`) porque los gobiernos en minoría dejaron de caer más rápido (`era * minority = -0.654, t = -2.52, p = 0.024`), mientras en mayorías `era` base no alcanza significancia (`-0.272, t = -1.66, p = 0.117`).
- **Violación de riesgos proporcionales (`PH`):** en `WEST_PARL_16 >= 1975`, el efecto vive exclusivamente en `< 2.5 yr` (`0–1 yr HR_net = 0.664, p = 0.075`; **`1–2.5 yr HR_net = 0.470, t = -3.96, p = 0.0014`**) y es nulo en **`> 2.5 yr` (`HR_net = 0.891, p = 0.584`)** (idéntico patrón en `PRIM17 >= 1975`: `1–2.5 yr HR_net = 0.486, p = 0.0011` vs `> 2.5 yr HR_net = 0.830, p = 0.395`).
- **Sensibilidad LOCO (`WEST_PARL_16 >= 1975`):** excluir `FRA` y `FIN` refuerza `HR < 1` (`PRIM17` sin `{ITA, FRA, FIN}`: `HR_net = 0.6182, p = 0.0079`); ningún país único anula `WEST_PARL_16`, pero excluir `{SWE, ITA}` lleva a `crude 0.8875 (p = 0.398)`, `net 0.7350 (p = 0.0653)` y excluir `{SWE, ITA, IRL, PRT}` (`M = 12`) anula por completo ambos estimadores (**`crude HR = 0.9997, p = 0.998`; `net HR = 0.8660, p = 0.306`**). La prueba de signos país por país en `>= 1975` es nula en todos los estratos (`ALL_44: 27/44, p = 0.174`; `WEST_PARL_16: 9/16, p = 0.804`; `PRIM17: 10/17, p = 0.629`).

---

## 3. Auditoría de Artefactos Técnicos y Constructos

### 3.1 Artefactos de Capa de Datos Confirmados (Explicados como `E10–E12` en `POSTMORTEM_AND_ERRATA.md`)
1. **`ParlGov 1900–1944`:** [`etl/connectors/parlgov.py`](../etl/connectors/parlgov.py) no aplica filtro temporal `>= 1945`; el `40.0 %` (`314/785`) de los episodios pre-1996 proviene del periodo entreguerras (`med = 1.017 yr`).
2. **`DPI_18` (`LATAM_18`):** [`etl/connectors/dpi.py`](../etl/connectors/dpi.py) asigna `minority_cabinet_flag = False` y `coalition_cabinet_flag = False` por defecto sobre **`26` episodios (`25` en `1975–84`, `1` en `1985–95`, `0` post-1996)** con congreso cerrado (`enp_parliament_seats = NaN`, imputado a la media global en [`physics_b_v3_panel.py`](../scripts/physics_b_v3_panel.py)), invirtiendo espuriamente `coalition = -0.462 (p = 0.001)` frente a `+0.236` en `ParlGov`. Además, `BOL 2006–2023` (`dur = 18 yr, event = 0`) omite la ruptura `2019–2020` (Morales/Áñez/Arce) y, junto a `NIC 2007–2023` (`17 yr`) y `VEN` (`10 yr`), genera la brecha Cox (`0.789`) vs Weibull FE (`0.666`) en `DPI_18`. *(Nota transparente: el CSV crudo `data/raw/manual/DPI2023.csv` y las series `V-Dem` de `LATAM_18` no se abrieron en esta auditoría; la anomalía `BOL 2006–2023` queda verificada desde `cabinet_episodes_v2_0.parquet` y `etl/connectors/dpi.py`.)*
3. **`FRA` (`quinquennat` post-2002):** codifica `5` gabinetes interinos de `0.08–0.11 yr` (mayo→junio entre presidencial y legislativa en `2002, 2007, 2012, 2017, 2022`) con `caretaker_flag = False`, sesgando espuriamente `FRA` y justificando su exclusión ya preregistrada de `H_B2`/`WEST_PARL_16`.

### 3.2 Artefactos Técnicos Excluidos como Causa de `H_B4` (`WEST_PARL_16 >= 1975`)
- **Demoras de formación y `overhang`:** descartados (`true_gov` cortado en elección siguiente arroja `HR_net = 0.6405, p = 0.0078`).
- **`Caretakers`:** subieron en `WEST_PARL_16` de `10.4 %` (`1975–95`) y `8.9 %` (`1996–2007`, `155 d`) a `16.1 %` en `2008–24` (`206 d`), pero incluirlos deja intacto el Cox (`HR_net = 0.6554, p = 0.0119`).
- **Ties Efron vs Breslow y *straddlers* de `1996`:** diferencia Efron nula (`0.6520` vs `0.6533`); clasificar *straddlers* por `end >= 1996` refuerza `HR < 1` (`0.622`).
- **Normalización por mandato constitucional máximo (`SWE`, `AUT`, `BEL`):** absorbe ~`15 %` del `log-HR` sin eliminar la señal (`0.6533 -> 0.6944, p = 0.0259`).
- **Supervivencia de bloques ideológicos (`np.sign`):** nula en todos los estratos (`WEST_PARL_16 HR_net = 0.755, p = 0.363`; `PARLGOV_26 HR_net = 0.922, p = 0.731`), alineada con `H_B2 >= 1975` (`coef = +0.00077, p = 0.993`).

---

## 4. Descomposición de `H_B3` (`-2.08 pp`) y Coherencia de los `4` Brazos

| Especificación `H_B3` (`n_boot = 9,999`) | `M` | `N` | `coef` | `SE_CR1` | `t` | `p_t` | `p_wild` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `PRIM17` Full (`1945–2023`, `+tenure`) — baseline Stage 3 | 17 | 349 | **`-2.082 pp`** | `0.930` | `-2.239` | `0.0398` | `0.0273` |
| **`PRIM17` Full `+tenure + tendencia lineal`** | 17 | 349 | **`+2.033 pp`** | `1.160` | `+1.752` | `0.0989` | `0.0674` |
| **`PRIM17` Full partido del PM (`dv_pm`)** | 16 | 323 | **`-0.889 pp`** | `0.877` | `-1.014` | `0.3266` | `0.3275` |
| `PRIM17` Full excl. `12` desapariciones `>= 5 pp` (reteniendo 17 países) | 17 | 337 | **`-1.748 pp`** | `0.908` | `-1.924` | `0.0723` | `0.0576` |
| **`PRIM17 >= 1975` (`+tenure`)** | 17 | 234 | **`-0.575 pp`** | `0.903` | `-0.637` | **`0.5330`** | `0.5356` |
| `PRIM17 >= 1975` pérdida relativa (`100*dv/v_prev`) | 17 | 234 | `-3.093 %` | `2.400` | `-1.288` | `0.2159` | `0.2000` |
| `PRIM17 >= 1975` partido del PM (`dv_pm`) | 16 | 212 | `-0.173 pp` | `1.088` | `-0.159` | `0.8760` | `0.8669` |
| `PARLGOV_26` directo `>= 1975` `dv_cab` / `dv_pm` | 21/19 | 280/247 | `-0.063` / `+0.568 pp` | `1.10`/`1.39` | `-0.06`/`+0.41` | `0.9552` / `0.6879` | `0.955`/`0.708` |

En la muestra emparejada `PRIM17`, la correlación entre países entre el cambio en `Delta V_inc` y el cambio en hazard `H_B4` es **positiva** tanto en `>= 1945` (`r = +0.291, p = 0.257`) como en `>= 1975` (`r = +0.372, p = 0.141`), confirmando que **tampoco a nivel país-por-país existe paradoja**.
