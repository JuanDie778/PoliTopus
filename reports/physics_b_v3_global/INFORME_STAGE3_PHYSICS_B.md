# INFORME CONFIRMATORIO `STAGE 3` — Física B `v3.0` (44 Países Vírgenes)

> [!IMPORTANT]
> **Esquema:** `physics_b_v3.0.0` | **Etapa:** `STAGE3_PHYSICS_B_GLOBAL_44` | **Disparo Único Sellado:** `True`  
> **SHA-256 Prerregistro (`PREREGISTRO_v3.0_PHYSICS_B.json`):** `0a5242b32440d92fdad9073b77c3ee7a68a2e5ae59f9600f8e1eb09303c2d499`  
> **Sandbox Excluido (`0` archivos abiertos):** `['ESP', 'GBR', 'NOR', 'USA']` (`sandbox_files_opened_count = 0`) | **Override sintético:** `False`

---

## Parte I — Libro Mayor `BH-FDR` Confirmatorio (`m = 6`, `PB-1..PB-6`), Veredictos y *Kill-Switches*

- **Umbral calibrado:** `alpha_cal = 0.020` | **FDR:** `q_BH <= 0.050` | **Endpoints primarios:** `m = 6` (`secondary_exploratory_excluded_from_fdr = True`)
- **Regla `H_B4`:** `DICHOTOMOUS_GLOBAL_BILATERAL_PB6` (estrictamente dicotómica `CONFIRMADA` / `REFUTADA` sobre `PB-6` global bilateral).

| ID | Hipótesis | `p_value` | `q_BH` | Dirección `H1` | Supera Primario |
| :--- | :--- | ---: | ---: | :---: | :---: |
| `PB-1` | `H_B1a` | `0.00100` | `0.00300` | `True` | **`True`** |
| `PB-2` | `H_B1b` | `0.06635` | `0.13270` | `True` | **`False`** |
| `PB-3` | `H_B2` | `0.82400` | `1.00000` | `True` | **`False`** |
| `PB-4` | `H_B3a` | `1.00000` | `1.00000` | `False` | **`False`** |
| `PB-5` | `H_B3b` | `1.00000` | `1.00000` | `False` | **`False`** |
| `PB-6` | `H_B4` | `0.00100` | `0.00300` | `True` | **`True`** |

### Veredictos Confirmatorios por Hipótesis (`H_B1 .. H_B4`)

| Hipótesis | Veredicto Confirmatorio `v3.0` |
| :--- | :---: |
| `H_B1` | **`MATIZADA`** |
| `H_B2` | **`REFUTADA`** |
| `H_B3` | **`REFUTADA`** |
| `H_B4` | **`CONFIRMADA`** |

### Evaluación de *Kill-Switches* Preregistrados

- **`KS-HOOKE`:** `False`
- **`KS-MARKOV`:** `True`
- **`KS-TOTAL`:** `True` (`n_directional_primary_passed_of_5 = 1`)

---

## Parte II — Detalle de los `4` Brazos Primarios y Diagnósticos de Homogeneidad `H_B4`

### 2.1 `H_B1` — Desgaste Intralegislatura y Proporcionalidad Hooke (Cero `s(t) * raw_net`)

- **`H_B1a` (`PB-1`):** `status=OK`, `M=21`, `mean_wear_rate=-3.0770` pts/yr, `t=4.6529`, `p_combined=0.00100`.
- **`H_B1b` (`PB-2`):** `status=OK`, `M=9`, `theta2_hooke=+8.07631`, `t_CR1=1.6738`, `p_combined=0.06635`.
- **Diagnóstico `H_B1b` excluyendo `CHE`:** `status=OK`, `M=8`, `theta2_hooke=+9.38974`, `p_combined=0.05771`.

### 2.2 `H_B2` — Envejecimiento Weibull Discreto (`k > 1`, `PARL_NO_TERM_LIMIT`)

- **`H_B2` (`PB-3`):** `status=OK`, `M=18`, `transitions=310`, `alternations=140`, `k_hat=1.0483`, `k_bc=0.8987`, `t_score=0.3923`, `p_combined=0.82400`.

### 2.3 `H_B3` — Coste Electoral de Gobernar y Pérdida de Voto Hooke (`Delta V_inc`)

- **`H_B3a` (`PB-4`):** `status=OK`, `M=18`, `psi_tenure=-0.11905`, `t_CR1=-1.0269`, `p_combined=1.00000`.
- **`H_B3b` (`PB-5`):** `status=OK`, `M=18`, `psi_hooke_e4=-2.18154`, `t_CR1=-0.9979`, `p_combined=1.00000`.

### 2.4 `H_B4` — Supervivencia de Gabinetes `Pre-1996 vs Post-1996` (Dicotómica Global `PB-6`)

- **Cox PH Estratificado (`PB-6`, bilateral):** `status=OK`, `M=44`, `episodes=1323`, `beta_era_net=-0.41016`, `HR=0.6635`, `t_LW=-5.0730`, `p_two_sided_combined=0.00100`.
- **Auditoría Anti-Tony-Blair y exclusiones `H_B4`:** `vault_anti_blair_excluded=4`, `panel_excluded_counts={'caretaker': 109, 'pact': 0, 'usa': 0, 'anti_blair_window': 0}`.
- **Diagnósticos de Homogeneidad `H_B4` (fuera de `BH-FDR`, no alteran veredicto dicotómico):**
  - `ParlGov`: `status=OK`, `M=26`, `beta_era=-0.46261`, `p_2col=0.00100`.
  - `DPI (LATAM)`: `status=OK`, `M=18`, `beta_era=-0.23671`, `p_2col=0.12786`.
  - `Weibull FE`: `status=OK`, `k_shape=1.4741`, `beta_era_ph=-0.40111`, `p_2col=0.00100`.
  - Contrastes de era (`2-col`): `wear` (`status=OK`, `p=0.23534`), `vote` (`status=OK`, `p=0.03976`), `hazard` (`status=OK`, `p=0.65682`).

---

## Parte III — Brazos Exploratorios Secundarios (`BRAZO_EXPLORATORIO_SECUNDARIO_V3`)

- **Etiqueta Epistémica Obligatoria:** `BRAZO_EXPLORATORIO_SECUNDARIO_V3` (`included_in_bh_fdr = False`, `primary_fdr_m_endpoints = 6`).
- **Sensibilidad `V-Party H_B1b`:** `status=OK`, `countries=14`.
- **Sensibilidad `H_B2` Parlamentario Estricto:** `status=OK`, `k_hat=1.0288`.
- **Estrato Comparación `PRES_TERM_LIMITED`:** `status=INSUFFICIENT_COUNTRIES`, `k_hat=1.0000`.
- **Casos Especiales (`CHE` / `FRA`):** `2` países documentados fuera de `H_B2` primario.
- **Sensibilidad `H_B3` incl. `CHE`/`FRA`:** `status=OK`.
- **`Skill_OOS` en Series Nativas `P-odd` `Mood`:** `status=NO_NATIVE_P_ODD_MOOD_IN_VIRGIN_44`, `n_series=0`.

---

## Parte IV — Proveniencia Criptográfica (`SHA-256` Sellados de Cámara `3A`)

- `3a_v3_execution_receipt.json`: `6b949af82be89ee2d611f6a90f73a7fd69df347427f7f29512aeb484e1a983a8`
- `3a_v3_fdr_ledger.json`: `64495ba5af72e2bf91a38297e7f56cf7fb1e7dbe8760d998d5e7841f0963725f`
- `3a_v3_primary_panels.json`: `226915883a4f434be366b6bd175d1342993a1b3493e34128493b397d990e756d`
- `3a_v3_secondary_exploratory.json`: `dace60f3f1929859b4e497c23be7d9c387f3fff33f3c5ef5d5a591c56bf5170f`
