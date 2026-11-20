# Borrador Pre-Sellado de `PREREGISTRO_v1` (`Q4 = A` — Pendiente de Aprobación Humana)

- **Borrador JSON:** `reports/gate2/preregistro_v1_draft.json` (`SHA-256 = e322f62822e5ad582512f72e4119e75539d381ded0c155d5b058b8b5ab660852`)
- **Estado de `docs/PREREGISTRO_v1.json`:** **NO SELLADO** (esperando revisión humana antes de abrir Gate 3).

## 1. Anclas Criptográficas Verificadas

- `git_commit_gate1_sealed`: `6363175`
- `DATA_QUALITY_SPEC.md (v1.1)`: `1eaacf8cfd06fab51b0ef2338cf6ad541bb92e3ffdd97d74e0c566d6352ffa20`
- `splits_manifest.json`: `376d21503e5c4fe17301fe192dda6e895c2beffb4777b2970eebe0aca89bff9b`
- `gate1_canonical_manifest.json`: `3c31a0ff949e98ca0772efa82afcedef630f4ae7184c3ff07600cd10bd84169a`
- `oracle_battery.json`: `6ac77965c60fadb4ef1472c4f8cea9fc10d66da8ab05772c2b0a29e114483959`
- `s1dev_calibration.json`: `ee4d90320034a693e22828002c94d7267b1185dbec1f8782c005b961cfc14503`
- `redteam_gate2.json`: `60747e6e005e35da20bc0b8195ce12b2511bb18c720a597d068ada790707b27f`

## 2. Certificación de Compuerta 2

- **Especificidad nula (`FPR <= 0.05` en todas las celdas):** `True` (máx ciclo `0.0400`, máx herradura `0.0300`, máx panel `0.0290`).
- **Estabilidad en `S1_DEV` (`16` tensores):** `16/16` estables (`>= 0.80`), `16/16` concordantes entre `GSJS` y `MEAN_SE2`.
- **Acotamiento explícito de `H1d`:** activo en `PARLGOV_COMPETITION` (`Tipo A`); canal ideológico `Tipo A` declarado `DEFERRED_PENDING_MARPOR_TIPO_A`.

## 3. Comando de Sellado Definitivo (Tras tu Aprobación)

```powershell
uv run python -m politopus.runners.seal_prereg --seal
uv run python -m politopus.runners.seal_prereg --verify
```
