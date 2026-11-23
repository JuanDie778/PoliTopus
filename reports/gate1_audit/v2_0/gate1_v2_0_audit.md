# Auditoría Nivel 1 — Gate 1 `v2.0` (`wave = v2.0a_open`)

- **Ceguera `S2_OOS`:** `0` valores de estado inspeccionados o impresos.
- **Inmutabilidad `v1.2b`:** `375/375` `.npz` intactos bit a bit (`splits_manifest.json` sin modificar).
- **Manifiesto `v2.0`:** `data/canonical/splits_manifest_v2_0.json` (`sha256 = 7c61743cda759bf4b513a70bfd1a37fe647f89615fc50d7c442b2a64d2d19ac4`).
- **Etiqueta `USA` en `Stage 2`:** `BENCHMARK_CALIBRADO_POST_STAGE1`.
- **Red Team:** `PASS_ZERO_LEAKS` (`V16–V20 = 5/5`, combinados `20/20`).

## Conteos Nivel 1 por Familia `v2.0`

| Familia | `RC .npz` | Países `RC` | `ESPECTRAL` | `PANEL` | `S1_DEV v2.0 .npz` | Clase Causal | `Q6` |
| :--- | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| `COL_ELECTORAL_COMPETITION` | 1 | 1 | 1 | 0 | 0 | `A` | `True` |
| `EAD_DYAD_APPROVAL_QUARTERLY` | 24 | 24 | 3 | 21 | 2 | `B` | `False` |
| `GBR_POLICY_MOOD_ANNUAL` | 1 | 1 | 1 | 0 | 1 | `B` | `False` |
| `INST_EROSION_ANNUAL` | 50 | 43 | 26 | 24 | 5 | `B` | `False` |
| `VPARTY_CABINET_SUPPLY` | 30 | 30 | 10 | 20 | 0 | `B` | `False` |
| `VPARTY_POLES` | 30 | 30 | 10 | 20 | 0 | `B` | `False` |

## Paneles Auxiliares Parquet `v2.0`

- `wdi_macro_controls_v2_0.parquet`: `2978` filas (`48` países, espejo `s1_dev`: `216` filas).
- `cabinet_episodes_v2_0.parquet`: `1574` episodios (`48` países, `1347` ParlGov + `227` DPI, `116` caretaker, `3` pacto COL, espejo `s1_dev`: `93` episodios).

## Estado de Fuentes Contingentes

- `MARPOR / MPDS`: `deferred_network_timeout`
- `ESP_CIS_SYMPATHY_QUARTERLY`: `OPTIONAL_DEFERRED_NO_MANUAL_FILE`
- `GARZIA_AFFECT_ELECTION`: `staged_awaiting_marpor_for_3ch_assembly` (staging limpio `189` filas, `18` países)
