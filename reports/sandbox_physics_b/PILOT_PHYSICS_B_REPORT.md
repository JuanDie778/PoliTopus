# Piloto Exploratorio Aislado — Física B (Termostato Forzado Híbrido Continuo–Discreto)

> [!IMPORTANT]
> **Etiqueta Epistémica:** `PILOTO_EXPLORATORIO_SANDBOX_4P` (rama `feat/politopus-studio`, `0` cambios en `politopus/`, `data/` ni `master`).  
> **Cortafuegos Sandbox:** `non_sandbox_files_opened_count = 0` | Países abiertos: `['ESP', 'GBR', 'NOR', 'USA']` (`44` países restantes 100 % vírgenes).

---

## 1. Puerta de Calibración de Oráculos (`FPR <= 0.05` OOS en 4 Nulos Adversarios + 2 Positivos)

- **Réplicas Monte Carlo por oráculo:** `200` | **Tiempo:** `32.37 s`
- **Puerta `4/4` Nulos `FPR <= 0.05`:** **`PASS`** (FPR máximo observado en nulos = `0.0500`)

| Oráculo | Tipo | `Skill_OOS` vs `H0_OU` | `β_thermo` (`eq0`) | `Ψ_3a` (`ΔV_inc`) | `Ψ_3b` (Hazard) | Mediana `Skill_OOS` | Mediana `β` | Puerta |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `N2_OU1D` | NULO | `0.005` | `0.015` | `—` | `—` | `-0.034` | `+0.018` | **PASS** |
| `N5_OU2D_REV` | NULO | `0.010` | `0.010` | `—` | `—` | `-0.031` | `-0.124` | **PASS** |
| `N_HYBRID_EXOG_STEP` | NULO | `0.010` | `0.020` | `0.050` | `0.040` | `-0.052` | `-0.036` | **PASS** |
| `N_SLUTSKY_DYAD` | NULO | `0.030` | `0.025` | `—` | `—` | `-0.047` | `+0.000` | **PASS** |
| `P_HYBRID_THERMO_MOD` | POSITIVO | `0.935` | `0.955` | `0.775` | `0.660` | `+0.515` | `+0.600` | **PASS** |
| `P2_THERMOSTAT` | POSITIVO | `0.765` | `0.980` | `—` | `—` | `+0.550` | `+0.611` | **PASS** |

---

## 2. Corrección Causal `MARPOR RILE` Centrado (`R_cab - R_parl`, `Tipo A` cero *look-ahead*)

| País | Elecciones (`MARPOR`) | Crudo `% Negativo` (giros) | Centrado `R_cab - R_parl` `% Negativo` (giros) |
| :--- | :--- | :--- | :--- |
| `ESP` | `N=13` (`1977–2020`) | `76.9%` (`4` giros) | **`53.8%`** (`5` giros) |
| `GBR` | `N=21` (`1946–2020`) | `57.1%` (`7` giros) | **`42.9%`** (`7` giros) |
| `NOR` | `N=20` (`1946–2022`) | `90.0%` (`4` giros) | **`60.0%`** (`8` giros) |
| `USA` | `N=23` (`1937–2025`) | `52.2%` (`9` giros) | **`60.9%`** (`9` giros) |

---

## 3. Bloque Empírico A — `Tipo A` Puro (`ESP`, `USA`, `GBR`, `NOR`)

### 3.1 Series Continuas / Intralegislatura `Tipo A`

| Serie `Tipo A` | Variación | `Skill_OOS` (`h=8` vs `H0_OU`) | `p_OOS` | `β_thermo` (`h=8`) | `p_β` | `C_reg` (`>0`) | `ζ_eff` (`AR2`) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `ESP_CIS_SYMPATHY` (`N=131`) | Centrado `R_cab - R_parl` (`τ=4y`) | `-0.1358` | `1.0000` | `-0.0143` | `1.0000` | `0.0` | `1.0` (`OVERDAMPED_DRIFT`) |
| `ESP_CIS_SYMPATHY` (`N=131`) | Ablación `RILE` sin centrar | `-0.3102` | `1.0000` | `-0.0498` | `1.0000` | — | — |

**Desgaste intralegislatura `USA_EXEC_APPROVAL_QUARTERLY` (`Tipo A`, `N=313`, cero saltos electorales):**
- Horizonte `h=4` trim. (`268` pares en `11` mandatos): tasa desgaste = **`-5.58` pts/año** (`t_wear=2.88`, `p_wild=0.0067`); aceleración por `|u_rel|` `θ₂=5.7159` (`p=0.3533`).
- Horizonte `h=8` trim. (`224` pares en `11` mandatos): tasa desgaste = **`-4.52` pts/año** (`t_wear=2.70`, `p_wild=0.0133`); aceleración por `|u_rel|` `θ₂=2.7326` (`p=0.39`).

### 3.2 Bucle Electoral Discreto `Ψ_loop` (`Tipo A` Puro — Sin Sesgo Mecánico)

| País / Serie | `N` elec. | Brazo 3a: `ψ_V` vs `Tenure` (`p`) | Brazo 3a: `ψ_V` vs `|E_4|` (`p`) | Brazo 3b: Alternancias | Dur. media `Flip` vs `Stay` (yr) | `β_hazard` (`p_Markov`) |
| :--- | ---: | :--- | :--- | :---: | :---: | :--- |
| `ESP` | 12 | `+0.728` (`p=0.864`) | `+2.846` (`p=0.638`) | `5/12` | `8.5` vs `5.1` | `+1.201` (`p=0.102`) |
| `GBR` | 21 | `+0.548` (`p=0.300`) | `+0.586` (`p=0.250`) | `7/19` | `9.3` vs `5.8` | `+0.800` (`p=0.144`) |
| `NOR` | 20 | `-0.045` (`p=1.000`) | `-1.204` (`p=1.000`) | `8/18` | `9.5` vs `6.8` | `+0.623` (`p=0.220`) |
| `USA_PRES_POST1933` | 23 | `+4.486` (`p=0.050`) | `+3.394` (`p=0.076`) | `11/22` | `8.0` vs `5.5` | `+0.888` (`p=0.096`) |
| `USA_HOUSE_POST1933` | 43 | `+0.009` (`p=0.286`) | `+0.010` (`p=0.206`) | `9/42` | `9.1` vs `5.4` | `+0.870` (`p=0.050`) |

---

## 4. Bloque Empírico B — `Tipo B` Corroboración Exploratoria (*Dyad-Ratios*)

| Serie `Tipo B` | Especificación | `Skill_OOS` vs `H0_OU` | `p_OOS` | `β_thermo` (`eq0`) | `p_β` | `C_reg` (`>0`) | `ζ_eff` |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `USA_MOOD_QUARTERLY` (`N=265`) | `exec_calendar` (`τ=4y`, `h=8`) | **`-0.0402`** | **`0.3150`** | **`+0.1378`** | **`0.2650`** | `0.9` | `1.0` (`OVERDAMPED_DRIFT`) |
| `GBR_POLICY_MOOD_ANNUAL` (`N=71`) | Centrado `R_cab - R_parl` (`τ=4y`, `h=2y`) | `-0.0100` | `1.0000` | `+0.0436` | `0.3750` | `0.8` | `1.0` (`OVERDAMPED_DRIFT`) |
| `GBR_POLICY_MOOD_ANNUAL` (`N=71`) | Ablación `RILE` sin centrar | `-0.0914` | `1.0000` | `+0.0183` | `0.5250` | — | — |
| `ESP_EAD` (`N=142`, orientado) | Centrado signo puro (`τ=4y`, `h=8`) | `+0.0626` | `0.0300` | `+0.4154` | `0.0600` | `1.0` | `1.0` |
| `ESP_EAD` (`N=142`, antiguo) | Ablación `RILE` crudo (`d8yr`, `h=8`) | `-0.0062` | `1.0000` | `+0.0095` | `0.5250` | — | — |
| `GBR_EAD` (`N=295`, orientado) | Centrado signo puro (`τ=4y`, `h=8`) | `+0.0773` | `0.0550` | `+0.4696` | `0.0100` | `1.0` | `1.0` |
| `GBR_EAD` (`N=295`, antiguo) | Ablación `RILE` crudo (`d8yr`, `h=8`) | `-0.0766` | `0.3000` | `+0.1285` | `0.2950` | — | — |

**Desgaste intralegislatura `EAD` (sin saltos electorales, `raw_net_ead_unsmoothed_qtr`):**
- `ESP_EAD` `h=4` trim. (`115` pares, `6` mandatos): tasa = **`-3.51` pts/año** (`t_wear=2.88`, `p_wild=0.0333`); aceleración `|u_rel|` `θ₂=9.4794` (`p=0.3233`).
- `ESP_EAD` `h=8` trim. (`92` pares, `4` mandatos): tasa = **`-3.52` pts/año** (`t_wear=2.72`, `p_wild=0.0667`); aceleración `|u_rel|` `θ₂=None` (`p=None`).
- `GBR_EAD` `h=4` trim. (`263` pares, `8` mandatos): tasa = **`-2.00` pts/año** (`t_wear=1.57`, `p_wild=0.0100`); aceleración `|u_rel|` `θ₂=7.9958` (`p=0.0667`).
- `GBR_EAD` `h=8` trim. (`231` pares, `8` mandatos): tasa = **`-2.02` pts/año** (`t_wear=2.06`, `p_wild=0.0100`); aceleración `|u_rel|` `θ₂=4.7838` (`p=0.12`).
