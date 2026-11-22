# Borrador Pre-Sellado de `PREREGISTRO_v1.2_USA` (`Stage 1: USA Pilot` — Pendiente de Autorización Humana)

- **Borrador JSON:** `reports/gate2/v1_2/preregistro_v1_2_usa_draft.json` (`SHA-256 = ebc38cda8c043daa20706242bd796602ccd0bca0b65ad3ed0b367de07bfe22f7`)
- **Estado de `docs/PREREGISTRO_v1.2_USA.json`:** **NO SELLADO** (`docs/PREREGISTRO_v1*.json` inexistentes).
- **Estado de `PREREGISTRO_v1` legado:** **DESHABILITADO PERMANENTEMENTE** (`superseded by v1.2`).

## 1. Contrato de Etapa 1 (`stage_contract` — `R-G2-7`) y Oleada Activa (`R-G2-6`)

- `stage_id`: `STAGE1_USA_PILOT` · `cli_scope_required`: `usa-only` · `allowed_countries`: `['USA']` · `allow_aggregates`: `False`
- `active_questions`: `['Q1_USA', 'Q4_USA', 'Q5_USA', 'H1d_USA']` · `deferred_questions`: `['Q2_GLOBAL', 'Q3_ESP_COL']`
- `active_wave`: `v1.2b_anes` · `sealed_families` totales: `19` (`USA Stage 1`: `18`)
- Estado condicional `v1.2b`: `F10 = SEALED_IN_PREREG` · `F10b = SEALED_IN_PREREG` · `F11 = NOT_SEALED_IN_PREREG`
- Protocolo Monte Carlo (`R-G2-1`): `besag_clifford_two_stage` (`B_1 = 999` -> `B_2 = 4999` si `p_1 <= 0.05` / `hits <= 49`, `p_min = 0.0002`)

## 2. Anclas Criptográficas Verificadas (`Gate 1 v1.2b + Gate 2 v1.2 + 16 Módulos Congelados`)

- `git_commit_gate1_v1_1_sealed`: `6363175`
- `git_commit_gate1_v1_2a_sealed`: `5ddfb42`
- `git_commit_gate1_v1_2b_sealed`: `7733a19`
- `DATA_QUALITY_SPEC.md (v1.2)`: `2e022153bd5873c32fa64cd8ab9b1981766ea119b815c5730f4bb09e24d27944`
- `splits_manifest.json`: `963cb58b34c8197d3916d4b1c1f9799a1f0e143ce4a1a86f66be4df9c5d0505d`
- `gate1_canonical_manifest.json`: `6dd705a8c963620240d0c774db52f17cb8b0ce1c9337d9fd4973518344b266d3`
- `gate1_v1_2_family_contracts.json`: `76d6878031fb7588671a4e4b7089708d9b3e2613a5ff8d3e7eb3df92072c596d`
- `gate1_v1_2b_addendum.json`: `f12445e5104299ca2d62776c995a76a052213cae28978428e4422500aaa16c50`
- `PLANE_REGISTRY_V12`: `ab4f137be40cac159e68a7ddf89fe754444db71c760676aaedc76c40b04f8ad3`
- `oracle_battery_v12.json`: `6e6f20b33c3c5f30873d98db52cd5b0b6183572f755b5d47772dde6be0cec8a1`
- `s1dev_v12_calibration.json`: `8d4dd75546abd97ca1d2103186e54aab928c7884ccafa920a66da32054032d03`
- `redteam_gate2_v12.json`: `ee1bdcf0a4f801a2db8056d861a6636ac607c914ecdcf4a75c5eec5ad54fc168`
- `frozen_engine_sha256` (`16` módulos `politopus/*.py`): verificados

## 3. Certificación `Gate 2 v1.2` (`12` Arquetipos + `N9_STEP_IRT` + `N10_ZOH`)

- **Especificidad nula (`FPR <= 0.05` en todas las celdas):** `True` (máx ciclo `0.0490`, máx quiralidad `0.0400`, máx herradura `0.0390`, máx deriva `WWZ` `0.0210`, máx panel `0.0320`).
- **Estabilidad en `S1_DEV + S1_LONG_DEV` (`28` tensores):** `28/28` estables (`>= 0.80`), `28/28` concordantes entre `GSJS` y `MEAN_SE2`, paridad legada `16/16`.
- **Planos `Tipo A` evaluados en `H1d`:** `9` (`NO_EVALUABLE` por canal único: `2`).

## 4. Comando de Sellado Definitivo (Exclusivo Tras Aprobación Humana Explícita)

```powershell
.venv\Scripts\python.exe -m politopus.runners.seal_prereg --target v1.2 --seal --authorize-draft-sha ebc38cda8c043daa20706242bd796602ccd0bca0b65ad3ed0b367de07bfe22f7
.venv\Scripts\python.exe -m politopus.runners.seal_prereg --target v1.2 --verify
```
