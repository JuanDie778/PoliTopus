# Informe de Calibración `Gate 2C v1.2` (`S1_DEV + S1_LONG_DEV`, §4 y §8 Pliego USA)

- **Alcance epistémico:** `EXPLORATORIO_S1_DEV_AND_S1_LONG_DEV` (`28` tensores autorizados: `16` legados `S1_DEV` + `3` `S1_DEV v1.2` + `9` `S1_LONG_DEV`)
- **Registro de planos 2D (`PLANE_REGISTRY_V12` SHA-256):** `ab4f137be40cac15…`
- **Paridad de veredicto con `v1.1` en los `16` tensores legados:** `16/16`
- **Tensores con invarianza `>= 0.80` ante perturbación `±20%`:** `28/28`
- **Tensores concordantes entre `GSJS` y `MEAN_SE2`:** `28/28`
- **Planos `Tipo A` evaluados en sismógrafo causal `H1d` (§8.2):** `9` (`NO_EVALUABLE` por canal único `Tipo A`: `2`)

## 1. Registro Preregistrado de Planos 2D (`PLANE_REGISTRY_V12`, Tabla Q2)

| Familia | `plane_id` | Ejes / Derivación | `pair_mode` | Hipótesis |
| :--- | :--- | :--- | :--- | :--- |
| `VDEM_IDEOL` | `vdem_ideol_2d` | `['vdem_econ_lr', 'v2cacamps']` | `ideology_polarization` | `H1a,H1c` |
| `VDEM_INST` | `vdem_inst_2d` | `['v2x_polyarchy', 'v2cacamps']` | `institutional_polarization` | `H1a` |
| `VPARTY_ELECTION` | `vparty_ideol_2d` | `['vparty_lr_center', 'vparty_lr_dispersion']` | `ideology_polarization` | `H1a,H1c` |
| `VOTEVIEW_HOUSE` | `voteview_house_legacy_2d` | `['house_lr_center', 'house_polarization']` | `ideology_polarization` | `H1a,H1c` |
| `USA_THERMOSTAT_BIENNIAL` | `usa_thermostat_biennial_2d` | `['stimson_mood_lr', 'house_lr_center']` | `conjugate_2d` | `H1a,H1b` |
| `PARLGOV_COMPETITION` | `parlgov_competition_2d` | `['enp_votes', 'top2_concentration']` | `competition_2d` | `H1a,H1d` |
| `USA_EXEC_COMPETITION_BIENNIAL` | `f1_exec_stock_vs_house_margin` | `['bipartisan_exec_stock_d8yr', 'incumbent_wh_house_seat_margin']` | `conjugate_2d` | `H1a,H1b,H1d` |
| `USA_VOTEVIEW_BICAMERAL_BIENNIAL` | `f2a_house_vs_senate_dim1` | `['house_lr_center', 'senate_lr_center']` | `ideology_kinematic` | `H1a` |
| `USA_VOTEVIEW_TRIFECTA_BIENNIAL` | `f2b_supply_vs_pres_dim1` | `['federal_supply_dim1', 'pres_nominate_dim1']` | `ideology_kinematic` | `H1a` |
| `USA_PARTY_POLES_HOUSE` | `f3a_house_poles_midpoint_spread` | `['pole_midpoint_dim1', 'pole_spread_p90_minus_p10']` = `[[[0.5, 'dem_median_dim1'], [0.5, 'rep_median_dim1']], [[1.0, 'rep_p90_dim1'], [-1.0, 'dem_p10_dim1']]]` | `ideology_polarization` | `H1a,H1c` |
| `USA_PARTY_POLES_SENATE` | `f3b_senate_poles_midpoint_spread` | `['pole_midpoint_dim1', 'pole_spread_p90_minus_p10']` = `[[[0.5, 'dem_median_dim1'], [0.5, 'rep_median_dim1']], [[1.0, 'rep_p90_dim1'], [-1.0, 'dem_p10_dim1']]]` | `ideology_polarization` | `H1a,H1c` |
| `USA_MACRO_POLITY_ANNUAL` | `f4_mood_annual_vs_exec_stock` | `['stimson_mood_annual_lr', 'exec_exp_stock_d8yr']` | `conjugate_2d` | `H1a,H1b` |
| `USA_MOOD_QUARTERLY` | `f5_mood_qtr_vs_exec_stock` | `['stimson_mood_qtr_lr', 'exec_exp_stock_qtr_d8yr']` | `conjugate_2d` | `H1a,H1b` |
| `USA_HOUSE_POPVOTE_BIENNIAL` | `f6_incumbent_vote_margin_vs_enp` | `['incumbent_wh_house_vote_margin_2p', 'enp_votes']` | `competition_2d` | `H1a,H1d` |
| `USA_INST_EROSION_ANNUAL` | `f7_libdem_vs_horacc` | `['v2x_libdem', 'v2x_horacc']` | `institutional_polarization` | `H1a,H1c_exploratory` |
| `USA_EXEC_APPROVAL_QUARTERLY` | `f8_gallup_approval_vs_exec_stock` | `['gallup_net_approval', 'exec_exp_stock_qtr_d8yr']` | `conjugate_2d` | `H1a,H1b,H1d` |
| `USA_PRES_ELECTION_INCUMBENCY` | `f9_pres_pop_margin_vs_ev_share` | `['incumbent_party_pop_vote_margin_2p', 'incumbent_party_ev_share']` | `competition_2d` | `H1a,H1d` |
| `USA_ANES_AFFECT_BIENNIAL` | `f10_lr_self_vs_therm_affect` | `['mean_lr_selfplacement', 'affective_polarization_in_minus_out']` | `ideology_polarization` | `H1a,H1c,H1d` |
| `USA_ANES_PARTY_AFFECT_LIKES` | `f10b_net_likes_vs_affective_pol` | `['net_party_affect_dem_minus_rep', 'affective_polarization_likes']` | `ideology_polarization` | `H1a,H1c,H1d` |

## 2. Diagnósticos por Tensor Autorizado (`GSJS` vs `MEAN_SE2` + Estabilidad `±20%`)

| Tensor | Bucket | Familia | `N` | Arquetipo | Modo Par | Veredicto `GSJS` | `T_GLS` (`p`) | `WSINDy` | `H1c` (`gamma`, `p`, 2-polos) | Régimen Dual | Invarianza `±20%` |
| :--- | :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `CRI_VDEM_IDEOL_S1DEV_S3` | `s1_dev_legacy` | `VDEM_IDEOL` | 46 | `G1_ANNUAL_51` | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `10.29y` (`0.990`) | `L0_OU1D` (`44.0`) | `0.27` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `CRI_VDEM_INST_S1DEV_S3` | `s1_dev_legacy` | `VDEM_INST` | 46 | `G1_ANNUAL_51` | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `22.50y` (`0.360`) | `L3_VDP_HOPF` (`41.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `DEU_PARLGOV_COMPETITION_S1DEV_S2` | `s1_dev_legacy` | `PARLGOV_COMPETITION` | 13 | `G4_ELECTORAL_16_MOD` | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `14.64y` (`0.650`) | `L0_OU1D` (`3.7`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `DEU_VDEM_IDEOL_S1DEV_S2` | `s1_dev_legacy` | `VDEM_IDEOL` | 47 | `G1_ANNUAL_51` | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `10.57y` (`0.555`) | `L0_OU1D` (`45.0`) | `0.26` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `DEU_VDEM_INST_S1DEV_S2` | `s1_dev_legacy` | `VDEM_INST` | 47 | `G1_ANNUAL_51` | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `9.25y` (`0.935`) | `L0_OU1D` (`34.1`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `GBR_PARLGOV_COMPETITION_S1DEV_S2` | `s1_dev_legacy` | `PARLGOV_COMPETITION` | 14 | `G5_ELECTORAL_14_HIGH` | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `25.83y` (`0.970`) | `L0_OU1D` (`12.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `NLD_PARLGOV_COMPETITION_S1DEV_S2` | `s1_dev_legacy` | `PARLGOV_COMPETITION` | 15 | `G5_ELECTORAL_14_HIGH` | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `26.32y` (`0.405`) | `L0_OU1D` (`10.7`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `NLD_VDEM_IDEOL_S1DEV_S2` | `s1_dev_legacy` | `VDEM_IDEOL` | 50 | `G1_ANNUAL_51` | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `28.00y` (`0.585`) | `L0_OU1D` (`16.6`) | `1.24` (`0.044`, `True`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `NLD_VDEM_INST_S1DEV_S2` | `s1_dev_legacy` | `VDEM_INST` | 50 | `G1_ANNUAL_51` | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `9.57y` (`1.000`) | `L0_OU1D` (`3.2`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `SWE_PARLGOV_COMPETITION_S1DEV_S1` | `s1_dev_legacy` | `PARLGOV_COMPETITION` | 16 | `G4_ELECTORAL_16_MOD` | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `14.18y` (`0.415`) | `L0_OU1D` (`14.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `SWE_VDEM_IDEOL_S1DEV_S1` | `s1_dev_legacy` | `VDEM_IDEOL` | 51 | `G1_ANNUAL_51` | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `11.76y` (`0.850`) | `L0_OU1D` (`49.0`) | `0.13` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `SWE_VDEM_INST_S1DEV_S1` | `s1_dev_legacy` | `VDEM_INST` | 51 | `G1_ANNUAL_51` | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `26.67y` (`0.190`) | `L0_OU1D` (`49.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_THERMOSTAT_BIENNIAL_S1DEV_S1` | `s1_dev_legacy` | `USA_THERMOSTAT_BIENNIAL` | 22 | `G3_BIENNIAL_22` | `conjugate_2d` | `NO_CICLO_SOBRE_FRONTERA` | `13.58y` (`0.795`) | `L0_OU_DIAG` (`21.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_VDEM_IDEOL_S1DEV_S1` | `s1_dev_legacy` | `VDEM_IDEOL` | 51 | `G1_ANNUAL_51` | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `11.43y` (`0.980`) | `L0_OU1D` (`47.2`) | `0.14` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_VDEM_INST_S1DEV_S1` | `s1_dev_legacy` | `VDEM_INST` | 51 | `G1_ANNUAL_51` | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `28.57y` (`0.700`) | `L0_OU1D` (`35.2`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_VOTEVIEW_HOUSE_S1DEV_S1` | `s1_dev_legacy` | `VOTEVIEW_HOUSE` | 26 | `G2_BIENNIAL_26` | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `12.50y` (`0.855`) | `L0_OU1D` (`24.0`) | `-0.29` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1` | `s1_dev_v12_ext` | `USA_ANES_PARTY_AFFECT_LIKES` | 17 | `G5_ELECTORAL_14_HIGH` | `ideology_polarization` | `INCONCLUSO_BAJO_FRONTERA` | `8.54y` (`0.260`) | `L1_DAMPED_2ND` (`15.0`) | `0.60` (`0.296`, `True`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1` | `s1_dev_v12_ext` | `USA_MACRO_POLITY_ANNUAL` | 44 | `G9_ANNUAL_44` | `conjugate_2d` | `NO_CICLO_SOBRE_FRONTERA` | `14.36y` (`0.015`) | `L0_OU_DIAG` (`20.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_MOOD_QUARTERLY_S1DEV_S1` | `s1_dev_v12_ext` | `USA_MOOD_QUARTERLY` | 149 | `G10_QUARTERLY_149` | `conjugate_2d` | `NO_CICLO_SOBRE_FRONTERA` | `14.81y` (`0.010`) | `L0_OU_DIAG` (`75.4`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2` | `s1_long_dev` | `USA_EXEC_APPROVAL_QUARTERLY` | 196 | `G11_QUARTERLY_196_IRR` | `conjugate_2d` | `NO_CICLO_SOBRE_FRONTERA` | `14.97y` (`0.010`) | `L0_OU_DIAG` (`103.3`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_EXEC_COMPETITION_BIENNIAL_S1LONG_S1` | `s1_long_dev` | `USA_EXEC_COMPETITION_BIENNIAL` | 70 | `G7_BIENNIAL_70` | `conjugate_2d` | `NO_CICLO_SOBRE_FRONTERA` | `28.32y` (`0.820`) | `L0_OU_DIAG` (`50.3`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_HOUSE_POPVOTE_BIENNIAL_S1LONG_S1` | `s1_long_dev` | `USA_HOUSE_POPVOTE_BIENNIAL` | 48 | `G8_BIENNIAL_32` | `competition_2d` | `NO_CICLO_SOBRE_FRONTERA` | `32.73y` (`0.845`) | `L0_OU1D` (`46.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_INST_EROSION_ANNUAL_S1LONG_S1` | `s1_long_dev` | `USA_INST_EROSION_ANNUAL` | 96 | `G1_ANNUAL_51` | `institutional_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `40.05y` (`0.955`) | `L0_OU1D` (`90.2`) | `-0.22` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_PARTY_POLES_HOUSE_S1LONG_S1` | `s1_long_dev` | `USA_PARTY_POLES_HOUSE` | 70 | `G7_BIENNIAL_70` | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `78.76y` (`0.350`) | `L0_OU1D` (`68.0`) | `-0.08` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_PARTY_POLES_SENATE_S1LONG_S1` | `s1_long_dev` | `USA_PARTY_POLES_SENATE` | 70 | `G7_BIENNIAL_70` | `ideology_polarization` | `NO_CICLO_SOBRE_FRONTERA` | `78.76y` (`0.785`) | `L0_OU1D` (`68.0`) | `0.29` (`0.328`, `True`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1` | `s1_long_dev` | `USA_PRES_ELECTION_INCUMBENCY` | 42 | `G12_ELECTORAL_42` | `competition_2d` | `INCONCLUSO_BAJO_FRONTERA` | `33.06y` (`0.965`) | `L1_DAMPED_2ND` (`40.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_VOTEVIEW_BICAMERAL_BIENNIAL_S1LONG_S1` | `s1_long_dev` | `USA_VOTEVIEW_BICAMERAL_BIENNIAL` | 70 | `G7_BIENNIAL_70` | `ideology_kinematic` | `NO_CICLO_SOBRE_FRONTERA` | `27.62y` (`0.580`) | `L0_OU1D` (`68.0`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |
| `USA_USA_VOTEVIEW_TRIFECTA_BIENNIAL_S1LONG_S1` | `s1_long_dev` | `USA_VOTEVIEW_TRIFECTA_BIENNIAL` | 32 | `G8_BIENNIAL_32` | `ideology_kinematic` | `NO_CICLO_SOBRE_FRONTERA` | `15.15y` (`0.045`) | `L0_OU1D` (`26.4`) | `0.00` (`1.000`, `False`) | `CONCORDANTE` | `1.00` (ESTABLE) |

## 3. Curvatura de Polos y Electorado `H1c` (§8.3: `F3a`, `F3b`, `F10b` y `F7` exploratorio)

| Tensor | Familia | Plano `(I, P)` | `gamma (d²P/dI²)` | `t_HAC` | `p-valor` | Dos Polos (Lind-Mehlum) | Asimetría | Detectado |
| :--- | :--- | :--- | ---: | ---: | ---: | :---: | ---: | :---: |
| `USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1` | `USA_ANES_PARTY_AFFECT_LIKES` | `['net_party_affect_dem_minus_rep', 'affective_polarization_likes']` | `+0.5993` | `+1.028` | `0.2960` | `True` | `+0.056` | **False** |
| `USA_USA_INST_EROSION_ANNUAL_S1LONG_S1` | `USA_INST_EROSION_ANNUAL` | `['v2x_libdem', 'v2x_horacc']` | `-0.2190` | `-1.011` | `1.0000` | `False` | `+1.000` | **False** |
| `USA_USA_PARTY_POLES_HOUSE_S1LONG_S1` | `USA_PARTY_POLES_HOUSE` | `['pole_midpoint_dim1', 'pole_spread_p90_minus_p10']` | `-0.0761` | `-0.178` | `1.0000` | `False` | `+1.000` | **False** |
| `USA_USA_PARTY_POLES_SENATE_S1LONG_S1` | `USA_PARTY_POLES_SENATE` | `['pole_midpoint_dim1', 'pole_spread_p90_minus_p10']` | `+0.2873` | `+0.519` | `0.3280` | `True` | `+0.561` | **False** |

## 4. Sismógrafo Causal `H1d` Filtrado por Canal `Tipo A` (§8.2)

| Tensor | País | Familia | Estado Filtro `Tipo A` | Canales `Tipo A` Usados | Prefijos | Corte Pre-Crisis | `tau Re(lambda_max)` (`p`) | `tau Scheffer 1D` (`p`) | Alerta 2D |
| :--- | :---: | :--- | :--- | :--- | ---: | :--- | :--- | :--- | :---: |
| `DEU_PARLGOV_COMPETITION_S1DEV_S2` | `DEU` | `PARLGOV_COMPETITION` | `OK_PRIMARY_PLANE` | `['enp_votes', 'top2_concentration']` | 6 | `tramo_completo` | `+0.0667` (`0.5450`) | `+0.0667` (`0.4050`) | `False` |
| `GBR_PARLGOV_COMPETITION_S1DEV_S2` | `GBR` | `PARLGOV_COMPETITION` | `OK_PRIMARY_PLANE` | `['enp_votes', 'top2_concentration']` | 4 | `1983.437` | `+0.0000` (`0.6300`) | `+0.0000` (`0.6850`) | `False` |
| `NLD_PARLGOV_COMPETITION_S1DEV_S2` | `NLD` | `PARLGOV_COMPETITION` | `OK_PRIMARY_PLANE` | `['enp_votes', 'top2_concentration']` | 8 | `tramo_completo` | `+0.2857` (`0.3600`) | `-0.5000` (`0.8650`) | `False` |
| `SWE_PARLGOV_COMPETITION_S1DEV_S1` | `SWE` | `PARLGOV_COMPETITION` | `OK_PRIMARY_PLANE` | `['enp_votes', 'top2_concentration']` | 9 | `tramo_completo` | `-0.6111` (`0.9200`) | `+0.3056` (`0.1150`) | `False` |
| `USA_USA_ANES_PARTY_AFFECT_LIKES_S1DEV_S1` | `USA` | `USA_ANES_PARTY_AFFECT_LIKES` | `OK_PRIMARY_PLANE` | `['net_party_affect_dem_minus_rep', 'affective_polarization_likes']` | 10 | `tramo_completo` | `+0.6444` (`0.1350`) | `-0.7333` (`0.9550`) | `False` |
| `USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1` | `USA` | `USA_MACRO_POLITY_ANNUAL` | `NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL` | `['exec_exp_stock_d8yr']` | — | — | — | — | `NO_EVALUABLE` |
| `USA_USA_MOOD_QUARTERLY_S1DEV_S1` | `USA` | `USA_MOOD_QUARTERLY` | `NO_EVALUABLE_SINGLE_TIPO_A_CHANNEL` | `['exec_exp_stock_qtr_d8yr']` | — | — | — | — | `NO_EVALUABLE` |
| `USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2` | `USA` | `USA_EXEC_APPROVAL_QUARTERLY` | `OK_PRIMARY_PLANE` | `['gallup_net_approval', 'exec_exp_stock_qtr_d8yr']` | 60 | `1963.125` | `-0.0554` (`0.7950`) | `-0.0328` (`0.5150`) | `False` |
| `USA_USA_EXEC_COMPETITION_BIENNIAL_S1LONG_S1` | `USA` | `USA_EXEC_COMPETITION_BIENNIAL` | `OK_PRIMARY_PLANE` | `['bipartisan_exec_stock_d8yr', 'incumbent_wh_house_seat_margin']` | 11 | `1893.1712` | `+0.1636` (`0.3450`) | `-0.0545` (`0.7100`) | `False` |
| `USA_USA_HOUSE_POPVOTE_BIENNIAL_S1LONG_S1` | `USA` | `USA_HOUSE_POPVOTE_BIENNIAL` | `OK_PRIMARY_PLANE` | `['incumbent_wh_house_vote_margin_2p', 'enp_votes']` | 8 | `1930.8425` | `-0.7857` (`1.0000`) | `+0.3214` (`0.1400`) | `False` |
| `USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1` | `USA` | `USA_PRES_ELECTION_INCUMBENCY` | `OK_PRIMARY_PLANE` | `['incumbent_party_pop_vote_margin_2p', 'incumbent_party_ev_share']` | 5 | `1876.8511` | `+0.6000` (`0.1600`) | `+0.0000` (`0.8350`) | `False` |

## 5. Validación Temporal Bloqueada `<= 1932` vs `1933–1995` (§4, `EXPLORATORIO_BLOQUE_TEMPORAL`)

| Familia | Bloque `<= 1932` (`N`, Veredicto, `T_GLS`) | Bloque `1933–1995` (`N`, Veredicto, `T_GLS`) | Concordancia Ciclo | Concordancia `H1c` | Razón `T_1 / T_2` |
| :--- | :--- | :--- | :---: | :---: | ---: |
| `USA_EXEC_COMPETITION_BIENNIAL` | `N=38`, `NO_CICLO_SOBRE_FRONTERA`, `31.23y` | `N=32`, `NO_CICLO_SOBRE_FRONTERA`, `14.29y` | `True` | `True` | `2.186` |
| `USA_HOUSE_POPVOTE_BIENNIAL` | `N=17`, `NO_CICLO_SOBRE_FRONTERA`, `18.29y` | `N=31`, `NO_CICLO_SOBRE_FRONTERA`, `14.67y` | `True` | `True` | `1.246` |
| `USA_INST_EROSION_ANNUAL` | `N=33`, `NO_CICLO_SOBRE_FRONTERA`, `10.71y` | `N=63`, `NO_CICLO_SOBRE_FRONTERA`, `35.43y` | `True` | `True` | `3.307` |
| `USA_PARTY_POLES_HOUSE` | `N=38`, `NO_CICLO_SOBRE_FRONTERA`, `7.74y` | `N=32`, `NO_CICLO_SOBRE_FRONTERA`, `24.87y` | `True` | `True` | `3.211` |
| `USA_PARTY_POLES_SENATE` | `N=38`, `NO_CICLO_SOBRE_FRONTERA`, `42.29y` | `N=32`, `NO_CICLO_SOBRE_FRONTERA`, `20.77y` | `True` | `True` | `2.036` |
| `USA_PRES_ELECTION_INCUMBENCY` | `N=27`, `NO_CICLO_SOBRE_FRONTERA`, `17.95y` | `N=15`, `NO_CICLO_SOBRE_FRONTERA`, `26.49y` | `True` | `True` | `1.475` |
| `USA_VOTEVIEW_BICAMERAL_BIENNIAL` | `N=38`, `NO_CICLO_SOBRE_FRONTERA`, `31.23y` | `N=32`, `NO_CICLO_SOBRE_FRONTERA`, `13.17y` | `True` | `True` | `2.372` |

## 6. Diagnósticos No Diferenciales `CCF` sobre Contadores en Diente de Sierra (§8.1)

| Tensor | Familia | Contador (`wsindy_derivative_allowed=False`) | Canal Referencia | `r(lag=0)` | Derivadas Calculadas |
| :--- | :--- | :--- | :--- | ---: | :---: |
| `USA_USA_MACRO_POLITY_ANNUAL_S1DEV_S1` | `USA_MACRO_POLITY_ANNUAL` | `exec_signed_tenure_sawtooth` | `stimson_mood_annual_lr` | `-0.3591` | `False` |
| `USA_USA_MOOD_QUARTERLY_S1DEV_S1` | `USA_MOOD_QUARTERLY` | `exec_signed_tenure_qtr_sawtooth` | `stimson_mood_qtr_lr` | `-0.3496` | `False` |
| `USA_USA_EXEC_APPROVAL_QUARTERLY_S1LONG_S2` | `USA_EXEC_APPROVAL_QUARTERLY` | `exec_signed_tenure_qtr_sawtooth` | `gallup_net_approval` | `-0.3447` | `False` |
| `USA_USA_EXEC_COMPETITION_BIENNIAL_S1LONG_S1` | `USA_EXEC_COMPETITION_BIENNIAL` | `incumbent_wh_tenure_yr` | `bipartisan_exec_stock_d8yr` | `+0.1661` | `False` |
| `USA_USA_PRES_ELECTION_INCUMBENCY_S1LONG_S1` | `USA_PRES_ELECTION_INCUMBENCY` | `incumbent_wh_tenure_yr_pre_elec` | `incumbent_party_pop_vote_margin_2p` | `-0.3300` | `False` |

## 7. Sincronización Multi-País de Kuramoto `R(t)` en `S1_DEV` (`1950–1995`)

| Familia | Países (`M`) | Ventana Común | `R_geom` | `q95(R_nulo)` | Exceso `R - q95` | `p-valor` | Sin Shocks (`p`) |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `VDEM_IDEOL` | `CRI,DEU,NLD,SWE,USA` (5) | `1950–1995` (46y) | `0.7620` | `0.5424` | `+0.2196` | `0.0033` | `0.7620` (`0.0033`) |
| `VDEM_INST` | `CRI,DEU,NLD,SWE,USA` (5) | `1950–1995` (46y) | `0.4557` | `0.5126` | `-0.0570` | `0.2100` | `0.4557` (`0.2100`) |
