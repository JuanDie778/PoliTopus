# PROTOCOLO CIENTÍFICO Y DE INGENIERÍA — `PoliTopus` (Archivo Cerrado `v1.2–v3.0`)

> **Estado y jerarquía:** **`Stage 1` (`USA v1.2`), `Stage 2` (`Global 47p v2.0`) y `Stage 3` (`Física B v3.0`, `44` países) están CERRADOS, SELLADOS Y ARCHIVADOS.** Este protocolo complementa [`AGENTS.md`](../../AGENTS.md), [`docs/POSTMORTEM_AND_ERRATA.md`](../../docs/POSTMORTEM_AND_ERRATA.md) (`E1–E13`) y [`docs/RETOMADA_V4_GUIA.md`](../../docs/RETOMADA_V4_GUIA.md). La cápsula forense completa (`419` archivos rastreados originales) vive en **`tag: archive-v3.0-full-forensics`**.

## 1. Fronteras Inmutables y Trabajo Aditivo (`v4.0`)
- **Inmutabilidad bit a bit (`0` bytes modificados):** `politopus/` completo, `scripts/physics_b_v3/` (+ `scripts/physics_b_v3_panel.py`, `scripts/run_physics_b_v3.py`), `Manifiesto.md`, `docs/PREREGISTRO_v{1.2_USA,2.0_GLOBAL,3.0_PHYSICS_B}.{json,sha256}`, `reports/{gate3_stage1_usa,gate3_stage2_global,physics_b_v3_global}/` y los manifiestos/anclas de `data/`.
- **Repositorios externos de solo lectura:** prohibido modificar `..\KineTopus Engine` o `..\KineTopus-Analyst`.
- **Extensión limpia:** cualquier retomada (`v4.0`) debe vivir en `v4/` o módulos estrictamente aditivos sin alterar los resultados sellados ni relajar el cortafuegos sandbox de `app/` sin autorización humana explícita.

## 2. Regla de Arranque y Cinco Trampas Forenses Prohibidas
- **Prueba simple + visor primero:** antes de construir motores dinámicos complejos, inspeccionar visualmente las series crudas, probar el estimador de panel más simple y pasar *placebos* de inversión temporal y permutación de bloques.
- **5 trampas forenses vetadas (`E1–E13`):**
  1. **`RILE = 0` sin centrar (`E2`, `E13`):** usar siempre centrado parlamentario contemporáneo ($\Delta R = R_{\text{cab}} - R_{\text{parl}}$) y prohibir `ParlGov left_right` estático (Anti-Tony-Blair).
  2. **`s(t) · raw_net` (`E3`):** prohibido multiplicar aprobación sin signo por el signo del gobierno (fabrica termostatos espurios).
  3. **`Tipo A` vs. `Tipo B` y cero interpolación (`M4`):** nunca usar *dyad-ratios* suavizados bilateralmente (`EAD`/`Mood`) ni `IRT` retro-codificado (`V-Dem`/`V-Party`, `SNR(dI/dt) = 0.00` en `1–4` años) en tests causales o de inercia; nunca interpolar huecos temporales ni aplicar *forward-fill* (`LOCF`).
  4. **`1D` vs. `2D` y mezcla de escalas (`E8`, `Q5`):** no evaluar la herradura en 1D económico ni estandarizar conjuntamente escalas heterogéneas (`MARPOR` + `V-Dem`).
  5. **Separación completa y saltos `MARPOR` (`E1`, `E13`):** modelar censura con Cox PH / Weibull real (no `cloglog(y ~ era)`) y no confundir saltos de reponderación electoral (`ΔMARPOR`) con cambios de opinión ciudadana.

## 3. Estándares de Ingeniería, Cómputo y Verificación
- **Memoria y determinismo:** `np.float64` contiguo (`C_CONTIGUOUS`), `--workers <= 4`, `OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`, semillas deterministas `BLAKE2b` (prohibido `hash()` nativo), finales de línea `LF` (`\n`), y aislamiento AST (`test_gate2_ast_quarantine.py`, `test_gate3_ast_io_isolation.py`).
- **Cero alucinaciones numéricas:** toda cifra reportada debe provenir de artefactos JSON/NPZ reproducibles o ejecuciones verificadas en la sesión, y toda entrega debe cerrar con `.venv\Scripts\pytest.exe -q` al `100 % PASS` y `.venv\Scripts\python.exe scripts/run_physics_b_v3.py --dry-run` limpio.
