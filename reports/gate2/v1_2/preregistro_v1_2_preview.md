# Borrador Pre-Sellado de `PREREGISTRO_v1.2` (Pendiente de Revisión y Autorización Humana)

- **Borrador JSON:** `reports/gate2/v1_2/preregistro_v1_2_draft.json` (`SHA-256 = 1e9c91e1eea28ef609d6e6f93434167ccde117b25c04f8a673bf8343f1e02552`)
- **Estado de `docs/PREREGISTRO_v1.2.json`:** **NO SELLADO** (`docs/PREREGISTRO_v1*.json` inexistentes).
- **Estado de `PREREGISTRO_v1` legado:** **DESHABILITADO PERMANENTEMENTE** (`superseded by v1.2`).

## 1. Anclas Criptográficas Verificadas (`v1.2b + Gate 2 v1.2`)

- `git_commit_gate1_v1_1_sealed`: `6363175`
- `git_commit_gate1_v1_2b_sealed`: `759897f`
- `DATA_QUALITY_SPEC.md (v1.2)`: `4a4d2d376e090645082e37958625b855b1044c5ac37f5ec02ed78840d48d912e`
- `splits_manifest.json`: `963cb58b34c8197d3916d4b1c1f9799a1f0e143ce4a1a86f66be4df9c5d0505d`
- `gate1_canonical_manifest.json`: `c3c30932cdd2b1a0180e2ec1d8b8048b7854ca2ca5f46c7af7f1c9515fd749b3`
- `gate1_v1_2_family_contracts.json`: `76d6878031fb7588671a4e4b7089708d9b3e2613a5ff8d3e7eb3df92072c596d`
- `gate1_v1_2b_addendum.json`: `8522a0fe33dadb3b5569db6df72f5087954c103893b834c100265e64faf2a032`
- `PLANE_REGISTRY_V12`: `ab4f137be40cac159e68a7ddf89fe754444db71c760676aaedc76c40b04f8ad3`
- `oracle_battery_v12.json`: `6e6f20b33c3c5f30873d98db52cd5b0b6183572f755b5d47772dde6be0cec8a1`
- `s1dev_v12_calibration.json`: `8d4dd75546abd97ca1d2103186e54aab928c7884ccafa920a66da32054032d03`
- `redteam_gate2_v12.json`: `ee1bdcf0a4f801a2db8056d861a6636ac607c914ecdcf4a75c5eec5ad54fc168`

## 2. Certificación `Gate 2 v1.2` (`12` Arquetipos + `N9_STEP_IRT` + `N10_ZOH`)

- **Especificidad nula (`FPR <= 0.05` en todas las celdas):** `True` (máx ciclo `0.0490`, máx quiralidad `0.0400`, máx herradura `0.0390`, máx deriva `WWZ` `0.0210`, máx panel `0.0320`).
- **Estabilidad en `S1_DEV + S1_LONG_DEV` (`28` tensores):** `28/28` estables (`>= 0.80`), `28/28` concordantes entre `GSJS` y `MEAN_SE2`, paridad legada `16/16`.
- **Planos `Tipo A` evaluados en `H1d`:** `9` (`NO_EVALUABLE` por canal único: `2`).

## 3. Comando de Sellado Definitivo (Exclusivo Tras Aprobación Humana Explícita)

```powershell
.venv\Scripts\python.exe -m politopus.runners.seal_prereg --target v1.2 --seal --authorize-draft-sha 1e9c91e1eea28ef609d6e6f93434167ccde117b25c04f8a673bf8343f1e02552
.venv\Scripts\python.exe -m politopus.runners.seal_prereg --target v1.2 --verify
```
