# Ingesta Manual Controlada (`data/raw/manual/`)

Deposita aquí únicamente fuentes que bloquean descargas automatizadas por script (HTTP 403 / timeout de red / portales autenticados) sin versionar los binarios crudos en Git:

1. **Manifesto Project Dataset — MARPOR / MPDS (`>= MPDS2025a` recomendado para cubrir Colombia y Costa Rica):**
   - Portal oficial (registro académico gratuito): https://manifesto-project.wzb.eu/datasets
   - Archivo esperado: `MPDataset_MPDS2026a.csv` o `MPDataset_MPDS2025a.csv` (también admite `.xlsx` o `.dta`, patrón `*MPDS*.*`).
2. **Stimson Policy Mood (USA, 1952–presente):**
   - Portal oficial: https://stimson.web.unc.edu/data/
   - Archivo esperado: `stimson_mood.xlsx` o `*Mood*.*`
3. **Database of Political Institutions — DPI2020 (IDB, 1975–2020):**
   - Portal oficial: https://publications.iadb.org/en/database-political-institutions-2020-dpi2020
   - Archivo esperado: `DPI2020.dta` o `*DPI*.*`

Al ejecutar `uv run python -m etl.run_gate1`, cualquier archivo depositado en esta carpeta será detectado automáticamente, sellado con `SHA-256` en `data/raw/gate1_raw_manifest.json` e integrado al flujo sin exponer el archivo crudo en Git.
