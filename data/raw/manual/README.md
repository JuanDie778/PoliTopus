# Ingesta Manual Controlada (`data/raw/manual/`, `PoliTopus v2.0`)

Deposita aquí únicamente fuentes con registro académico, descarga manual o términos de uso que impiden redistribuir el archivo crudo en Git (todos los ficheros de datos de esta carpeta están excluidos por `.gitignore`; **prohibido** inspeccionar o imprimir valores sustantivos de países `S2_OOS`):

1. **Manifesto Project Dataset — MARPOR / MPDS (`>= MPDS2025a`, cubre `42/48` países incl. `COL` y `CRI`):**
   - Portal oficial (registro académico gratuito): https://manifesto-project.wzb.eu/datasets
   - Archivo esperado: `MPDataset_MPDS2025a_stata14.dta` / `MPDataset_MPDS*.csv` / `.xlsx` (patrón `*MPDS*.*`).
2. **Executive Approval Database v3.0 — EAD 3.0 (`Tipo B`, filtro duro `app_marginals_obs > 0 & neg_marginals_obs > 0`):**
   - Portal oficial: https://www.executiveapproval.org/download/
   - Archivo esperado: `EAD 3.0 Quarterly_11282023.csv` (y `Codebook.pdf`).
3. **ANES Time Series Cumulative Data File (`USA`, `1948–2024`, `Tipo A`):**
   - Portal oficial: https://electionstudies.org/data-center/anes-time-series-cumulative-data-file/
   - Archivo esperado: `anes_timeseries_cdf_csv_*.csv`.
4. **Database of Political Institutions — DPI2023 (IDB, `1975–2023`, `Tipo A`):**
   - Portal oficial: https://publications.iadb.org/en/database-political-institutions-2020-dpi2020
   - Archivo esperado: `DPI2023.csv` (patrón `*DPI*.*`).
5. **Stimson Policy Mood (`USA`, `1952–2024`, `Tipo B`):**
   - Portal oficial: https://stimson.web.unc.edu/data/
   - Archivo esperado: `Mood5224.xlsx` (patrón `*Mood*.*`).
6. **CIS España — Series Históricas Oficiales (`1978–2026`, `Tipo A`, `ESP_CIS_SYMPATHY_QUARTERLY`):**
   - Portal oficial: https://www.cis.es/ (endpoint JSON público oficial, sin login ni CAPTCHA).
   - Archivo esperado: `esp_cis_official_series_1978_2026.csv` (patrón `esp_cis_*.*`).
7. **CEDE Colombia (Opcional diferido, `doi:10.71590/R2KLKI`):**
   - Solo descarga manual humana si se requiere en `v2.1` (**prohibido** automatizar o sortear el reto anti-bot `/challenge`; `COL` opera en `v2.0` sobre `vparty.RData` `v2pavote` + `EAD 3.0` + `MARPOR`).

Al ejecutar `.venv\Scripts\python.exe -m etl.run_gate1 --v2` (o `etl.run_gate1` para la base `v1.2`), cualquier archivo presente en esta carpeta se detecta automáticamente y se sella con `SHA-256` en `data/raw/gate1_raw_manifest_v2_0.json` sin exponer el crudo en Git.
