# Calibración de Panel Física B `v3.0` — Batería Adversa de 1,000 Réplicas Monte Carlo

> [!IMPORTANT]
> **Ceguera garantizada:** `non_sandbox_files_opened_count = 0` | `s2_oos_files_opened_count = 0` (100 % oráculos sintéticos).  
> **Certificación Gate 2 `v3.0`:** **`PASS`** | `FPR máx. nulos = 0.0270` (meta `<= 0.035`, límite `<= 0.050`) | `Potencia mín. positivos = 97.6%` (meta `>= 85.0%`).  
> **Cómputo:** `n_mc = 1000` réplicas/oráculo | `alpha_cal = 0.02` | `M = (21, 24, 30)` países | `276.32 s` en `4` workers.

---

## 1. Matriz de Tasas de Detección (`FPR` en 5 Nulos Adversarios · Potencia en Positivo)

| Oráculo | Tipo | `H_B1a` Wear | `H_B1b` Hooke `θ₂` | `H_B2` Weibull `k` | `H_B3a` Tenure | `H_B3b` Hooke `ΔV` | `H_B3` Marg `|E₄|` | `H_B4` Cox `2-col` (`PB-6`) | `H_B4` Cox `1-col` | `H_B4` Weibull FE | Puerta |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `N1_MARKOV_MEMORYLESS` | NULO | `0.0130` | `0.0090` | `0.0190` | `0.0260` | `0.0150` | `0.0210` | `0.0140` | `0.0120` | `0.0120` | **PASS** |
| `N2_CONST_FRICTION_NO_HOOKE` | NULO | `1.0000` | `0.0140` | `0.0140` | `1.0000` | `0.0160` | `1.0000` | `0.0210` | `0.0170` | `0.0130` | **PASS** |
| `N3_HYBRID_EXOG_STEP` | NULO | `0.0130` | `0.0170` | `0.0210` | `0.0160` | `0.0140` | `0.0200` | `0.0180` | `0.0070` | `0.0080` | **PASS** |
| `N4_SLUTSKY_DYAD` | NULO | `0.0190` | `0.0140` | `0.0270` | `0.0160` | `0.0160` | `0.0100` | `0.0140` | `0.0180` | `0.0160` | **PASS** |
| `N5_CENSORING_SEPARATION_TRAP` | NULO | `0.0210` | `0.0170` | `0.0270` | `0.0160` | `0.0120` | `0.0130` | `0.0130` | `0.0180` | `0.0130` | **PASS** |
| `P1_PHYSICS_B_MODERATE` | POSITIVO | `1.0000` | `1.0000` | `0.9870` | `1.0000` | `0.9760` | `1.0000` | `0.9990` | `1.0000` | `1.0000` | **PASS** |

*Nota sobre `N2_CONST_FRICTION_NO_HOOKE`: este nulo adversario inyecta desgaste constante no-ideológico (`wear = -3.0/yr`, `theta2 = 0`) y coste de gobernar en duración (`psi_ten = 0.40`, `psi_hooke = 0`). Por diseño, `H_B1a` y `H_B3a` DEBEN detectar la fricción base (~100%), mientras que los brazos Hooke (`H_B1b`, `H_B3b`), `H_B2` (`k=1`) y `H_B4` (`beta_era=0`) deben permanecer `<= 0.035`.*

## 2. Medianas de Estimadores (Sesgo Nulo ≈ 0 y Recuperación Positiva)

| Oráculo | `wear` (`pts/yr`) | `θ₂` Hooke | `k` Weibull | `ψ` Hooke `ΔV` | `β_era` Cox PH | `β_era` Weibull FE |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `N1_MARKOV_MEMORYLESS` | `+0.001` | `-0.001` | `1.164` | `+0.013` | `-0.0030` | `-0.0018` |
| `N2_CONST_FRICTION_NO_HOOKE` | `-2.985` | `-0.001` | `1.159` | `+0.002` | `+0.0003` | `+0.0009` |
| `N3_HYBRID_EXOG_STEP` | `-0.003` | `-0.038` | `1.145` | `-0.030` | `-0.0036` | `-0.0037` |
| `N4_SLUTSKY_DYAD` | `-0.001` | `+0.001` | `1.158` | `-0.020` | `-0.0014` | `+0.0008` |
| `N5_CENSORING_SEPARATION_TRAP` | `-0.006` | `-0.004` | `1.158` | `-0.016` | `-0.0020` | `-0.0034` |
| `P1_PHYSICS_B_MODERATE` | `-3.854` | `+2.591` | `1.647` | `+5.042` | `+0.3819` | `+0.4059` |

## 3. Potencia Monte Carlo Exacta en Tamaños Muestrales Reales (Nivel 1) y Pruebas de Estrés

- Réplicas: `n_mc = 300` con `B = 199` (`alpha_cal = 0.02` exacto en malla `4/200`):
  - `H_B1b` (`M = 9` países `EAD ∩ MARPOR`, `θ₂ = +2.6`): potencia = **`87.7%`**
  - `H_B1b` (`M = 8` excluyendo `CHE`, `θ₂ = +2.6`): potencia = **`86.0%`**
  - `H_B1b` frontera débil (`M = 8` excl. `CHE`, `θ₂ = +2.0`): potencia = **`66.7%`**
  - `H_B2` (`M = 18` democracias parlamentarias sin límite, `k = 1.48`): potencia = **`95.3%`**
  - `H_B2` nulo adversario con elecciones anticipadas heterogéneas (`dt ∈ [1.5, 5.0]`): `FPR` = **`0.0167`**
  - `H_B3a` (`M = 18` parl. `ParlGov ∩ MARPOR`): potencia = **`100.0%`**
  - `H_B3b` (`M = 18`, `ψ_Hooke = 5.0` [piloto L1269]): potencia = **`91.0%`**
  - `H_B3b` frontera débil (`M = 18`, `ψ_Hooke = 3.0`, colineal con tenure): potencia = **`45.3%`**
  - `H_B4` Cox PH (`M = 44` países vírgenes): potencia = **`100.0%`**

## 3b. Tasas de Falso Positivo de Contrastes Secundarios `Pre-1996 vs Post-1996` (`H_B4` Desgaste, Voto, Hazard)

| Oráculo Nulo | `H_B4` Era Desgaste (`2-col`) | `H_B4` Era Voto (`2-col`) | `H_B4` Era Hazard (`2-col`) |
| :--- | ---: | ---: | ---: |
| `N1_MARKOV_MEMORYLESS` | `0.0090` | `0.0080` | `0.0210` |
| `N2_CONST_FRICTION_NO_HOOKE` | `0.0130` | `0.0150` | `0.0180` |
| `N3_HYBRID_EXOG_STEP` | `0.0110` | `0.0130` | `0.0110` |
| `N4_SLUTSKY_DYAD` | `0.0160` | `0.0070` | `0.0210` |
| `N5_CENSORING_SEPARATION_TRAP` | `0.0140` | `0.0090` | `0.0140` |

## 4. Reproducción Forense de Trampas Corregidas (`n = 30` réplicas sintéticas)

- **Trampa de separación Stage 2 `Q4 4B.1` (`N5_CENSORING_SEPARATION_TRAP`, `beta_era_true = 0.0`):**
  - Estimador congelado `politopus/panel_fe_v2.py` (`fit_cloglog_panel_fe_enp`): mediana `beta_era = -3.009` (mín. `-3.163`) — **sesgo masivo por separación completa**.
  - Nuevo `H_B4` Cox PH estratificado (`v3.0`): mediana `beta_era = +0.0157` — **insesgado**.
  - Nuevo `H_B4` Weibull FE con censura real (`v3.0`): mediana `beta_era = +0.0075` — **insesgado**.
- **Artefacto prohibido `s(t) * raw_net` bajo `N2_CONST_FRICTION_NO_HOOKE` (`theta2_true = 0.0`):**
  - Multiplicar aprobación sin signo por `s(t)` genera `beta_thermo` espurio mediano = **`+0.2119`** (`40.0%` de réplicas `> +0.25`) aun con cero ideología.
