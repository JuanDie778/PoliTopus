# Informe de Calibración y Estabilidad en `S1_DEV` (`Gate 2C`)

- **Alcance epistémico:** `EXPLORATORIO_S1_DEV` (`1945–1995`, `16` tensores autorizados)
- **Tensores con invarianza de veredicto `>= 0.80` ante perturbación `±20%`:** `16/16`
- **Tensores concordantes entre régimen `GSJS` y `MEAN_SE2`:** `16/16`
- **Tensores `Tipo A` evaluados en sismógrafo causal `H1d`:** `4`

## 1. Diagnósticos por Tensor `S1_DEV` (`GSJS` vs `MEAN_SE2` + Estabilidad `±20%`)

| Tensor | País | Familia | `N` | Modo Par | Veredicto `GSJS` | `T_GLS` (`p`) | `WSINDy` (`N_eff,res`) | `H1c` (`gamma`, `p`) | Régimen Dual | Invarianza `±20%` |
| :--- | :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `CRI_VDEM_IDEOL_S1DEV_S3` | `CRI` | `VDEM_IDEOL` | 46 | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `10.29y` (`0.990`) | `L2_DUFFING` (`45.00`) | `0.27` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `CRI_VDEM_INST_S1DEV_S3` | `CRI` | `VDEM_INST` | 46 | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `22.50y` (`0.360`) | `L3_VDP_HOPF` (`45.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `DEU_PARLGOV_COMPETITION_S1DEV_S2` | `DEU` | `PARLGOV_COMPETITION` | 13 | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `14.64y` (`0.650`) | `L1_DAMPED_2ND` (`10.93`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `DEU_VDEM_IDEOL_S1DEV_S2` | `DEU` | `VDEM_IDEOL` | 47 | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `10.57y` (`0.555`) | `L3_VDP_HOPF` (`6.13`) | `0.26` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `DEU_VDEM_INST_S1DEV_S2` | `DEU` | `VDEM_INST` | 47 | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `9.25y` (`0.935`) | `L3_VDP_HOPF` (`46.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `GBR_PARLGOV_COMPETITION_S1DEV_S2` | `GBR` | `PARLGOV_COMPETITION` | 14 | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `25.83y` (`0.970`) | `L1_DAMPED_2ND` (`13.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `NLD_PARLGOV_COMPETITION_S1DEV_S2` | `NLD` | `PARLGOV_COMPETITION` | 15 | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `26.32y` (`0.405`) | `L1_DAMPED_2ND` (`14.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `NLD_VDEM_IDEOL_S1DEV_S2` | `NLD` | `VDEM_IDEOL` | 50 | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `28.00y` (`0.585`) | `L2_DUFFING` (`49.00`) | `1.24` (`0.072`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `NLD_VDEM_INST_S1DEV_S2` | `NLD` | `VDEM_INST` | 50 | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `9.57y` (`1.000`) | `L2_DUFFING` (`49.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `SWE_PARLGOV_COMPETITION_S1DEV_S1` | `SWE` | `PARLGOV_COMPETITION` | 16 | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `14.18y` (`0.415`) | `L1_DAMPED_2ND` (`15.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `SWE_VDEM_IDEOL_S1DEV_S1` | `SWE` | `VDEM_IDEOL` | 51 | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `11.76y` (`0.850`) | `L2_DUFFING` (`50.00`) | `0.13` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `SWE_VDEM_INST_S1DEV_S1` | `SWE` | `VDEM_INST` | 51 | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `26.67y` (`0.190`) | `L2_DUFFING` (`50.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1` | `USA` | `USA_THERMOSTAT_BIENNIAL` | 22 | `conjugate_2d` | `INCONCLUSO_BAJO_FRONTERA` | `13.58y` (`0.795`) | `L0_OU_DIAG` (`21.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `USA_VDEM_IDEOL_S1DEV_S1` | `USA` | `VDEM_IDEOL` | 51 | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `11.43y` (`0.980`) | `L3_VDP_HOPF` (`50.00`) | `0.14` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `USA_VDEM_INST_S1DEV_S1` | `USA` | `VDEM_INST` | 51 | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `28.57y` (`0.700`) | `L3_VDP_HOPF` (`50.00`) | `0.00` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |
| `USA_VOTEVIEW_HOUSE_S1DEV_S1` | `USA` | `VOTEVIEW_HOUSE` | 26 | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `12.50y` (`0.855`) | `L0_OU1D` (`25.00`) | `-0.29` (`1.000`) | `CONCORDANTE` | `1.000` (ESTABLE) |

## 2. Sincronización Multi-País de Kuramoto `R(t)` en `S1_DEV` (`1950–1995`)

| Familia | Países (`M`) | Ventana Común | `R_geom` | `q95(R_nulo)` | Exceso `R - q95` | `p-valor` | Sin Shocks Globales (`p`) | Sensibilidad `WWZ` |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| `VDEM_IDEOL` | `CRI,DEU,NLD,SWE,USA` (5) | `1950–1995` (46y) | `0.7620` | `0.5424` | `+0.2196` | `0.0033` | `0.7620` (`0.0033`) | `0.4785` |
| `VDEM_INST` | `CRI,DEU,NLD,SWE,USA` (5) | `1950–1995` (46y) | `0.4557` | `0.5126` | `-0.0570` | `0.2100` | `0.4557` (`0.2100`) | `0.5475` |

## 3. Sismógrafo Causal `H1d` (Exclusivo `Tipo A`: `PARLGOV_COMPETITION`)

| Tensor | País | Prefijos Evaluados | Año Pre-Crisis Corte | `tau Re(lambda_max)` (`p`) | `tau Scheffer 1D` (`p`) | Alerta 2D |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- |
| `DEU_PARLGOV_COMPETITION_S1DEV_S2` | `DEU` | 6 | `tramo_completo` | `0.0667` (`0.5450`) | `0.0667` (`0.4050`) | `False` |
| `GBR_PARLGOV_COMPETITION_S1DEV_S2` | `GBR` | 4 | `1983.437` | `0.0000` (`0.6300`) | `0.0000` (`0.6850`) | `False` |
| `NLD_PARLGOV_COMPETITION_S1DEV_S2` | `NLD` | 8 | `tramo_completo` | `0.2857` (`0.3600`) | `-0.5000` (`0.8650`) | `False` |
| `SWE_PARLGOV_COMPETITION_S1DEV_S1` | `SWE` | 9 | `tramo_completo` | `-0.6111` (`0.9200`) | `0.3056` (`0.1150`) | `False` |
