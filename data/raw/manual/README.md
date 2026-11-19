# Ingesta Manual Controlada (`data/raw/manual/`)

Deposita aquí únicamente fuentes que bloquean descargas automatizadas por script (HTTP 403 / portales interactivos) sin modificar sus nombres o usando los nombres esperados por `etl.pilot`:

1. **Stimson Policy Mood (USA, 1952–presente):**
   - Portal oficial: https://stimson.web.unc.edu/data/
   - Archivo esperado: `stimson_mood.xlsx` o `Mood*.xlsx` / `*.csv`
2. **Database of Political Institutions — DPI2020 (IDB, 1975–2020):**
   - Portal oficial: https://publications.iadb.org/en/database-political-institutions-2020-dpi2020
   - Archivo esperado: `DPI2020.dta` o `DPI2020.csv`

Al ejecutar `uv run python -m etl.pilot.run_pilot`, cualquier archivo depositado en esta carpeta será hasheado con `SHA-256`, registrado en `data/raw/pilot_raw_manifest.json` e incorporado a la auditoría sin versionar el binario crudo en Git.
