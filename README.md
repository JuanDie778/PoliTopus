# PoliTopus — Balance Científico y Archivo Reproducible (`v1.2` – `v3.0`)

[![Estado](https://img.shields.io/badge/Etapas%201%E2%80%933-Cerradas%20y%20Selladas-2ea44f)](#resumen-honesto-qu%C3%A9-se-confirm%C3%B3-qu%C3%A9-cay%C3%B3-y-qu%C3%A9-no-pudo-medirse)
[![Archivo Forense](https://img.shields.io/badge/C%C3%A1psula%20Forense-archive--v3.0--full--forensics-0969da)](#c%C3%A1psula-forense-y-estructura-del-repositorio)

**PoliTopus** nació de cuatro intuiciones políticas concretas: (1) si la opinión pública y la alternancia oscilan como un **péndulo o ciclo** con memoria, (2) si gobernar produce un **desgaste acumulativo** proporcional al tiempo o a la intensidad ideológica (un **termostato** tipo ley de Hooke), (3) si la era digital post-1996 **aceleró** la caída de gobiernos, y (4) si los extremos ideológicos convergen en erosión democrática (**teoría de la herradura**).

Para no autoengañarnos con narrativas a posteriori, sometimos esas intuiciones a **3 rondas preregistradas y selladas con `SHA-256`** sobre **48 democracias** (`Stage 1` EE. UU., `Stage 2` 47 países globales y `Stage 3 Física B v3.0` sobre 44 países vírgenes). **El experimento está cerrado y archivado.**

---

## Resumen Honesto: Qué Se Confirmó, Qué Cayó y Qué No Pudo Medirse

### 1. Qué SÍ quedó confirmado
- **Desgaste continuo de aprobación dentro de cada mandato (`Stage 3`, ciego):** los gobiernos pierden en promedio **`-3.08 pts/año`** (`-3.0770`, `IC95% [-4.46, -1.70]`, `M = 21` países vírgenes, `p = 0.001`, `q_BH = 0.003`).
- **Coste electoral fijo de gobernar (`Stage 3`, ciego):** los partidos incumbentes pierden en promedio **`-5.35 pp`** de voto por el mero hecho de haber gobernado (`-5.3527 pp`, `M = 18`, `p = 3×10⁻⁵`), pero **sin memoria**: gobernar más años no aumenta el castigo adicional por elección.
- **Cadena causal verificada en España (análisis exploratorio post-cierre sobre sandbox `ESP`, `1985–2026`):** al corregir los saltos de reponderación `MARPOR` (`Errata E13`), tanto el voto (`PP − PSOE`) como la autoubicación ideológica ciudadana `CIS 1–10` se mueven **`5/5`** contra el gobierno. Sin embargo, cuatro pruebas decisivas muestran que el motor causal es el **desgaste ejecutivo → voto y etiqueta `1–10`**, no un péndulo ideológico autónomo: cuando la aprobación sube (`Δapp > 0`), `CIS 1–10` se mueve *a favor* del gobierno; en `2SLS-IV`, la aprobación gubernamental absorbe el `107–112 %` del efecto sobre `CIS 1–10`; y la confianza en el presidente (`5.0×`) y el voto (`3.1×`) caen primero en el Año 1 mientras `CIS 1–10` no tiene pico de luna de miel (`p = 0.775`).

### 2. Qué quedó REFUTADO
- **Péndulos periódicos autónomos en cadencia electoral (`Stage 1–2`):** solo `1/33` relojes (`NOR`) pasó `BH-FDR` en `Stage 2`; `21/33` se comportaron como ruido rojo amortiguado sin oscilación (`OU-1D`).
- **Envejecimiento acumulativo y alternancia con memoria (`Stage 3`):** la probabilidad de perder el poder no crece con la antigüedad (`H_B2`: `k_bc = 0.90`, `p = 0.824`, régimen markoviano sin memoria; *kill-switches* `KS-MARKOV` y `KS-TOTAL` activados), y la pérdida de voto no escala ni con la duración (`H_B3a`, `p = 1.000`) ni con la exposición ideológica acumulada (`H_B3b`, `p = 1.000`).
- **Aceleración digital post-1996 (`Stage 2–3`):** refutada (`H_B4`: `HR = 0.6635`, dirección contraria, `p_accel = 1.000`). La descomposición post-hoc ([`POSTHOC_H_B4_DECOMPOSITION_V3.md`](docs/POSTHOC_H_B4_DECOMPOSITION_V3.md)) mostró además que la aparente paradoja post-1996 desaparece en `1975–2024` y procedía de línea base histórica (`1900–1944`), anomalías de codificación (`E10–E12`) y mayor aguante temprano (`1–2.5` años) de gobiernos en minoría.
- **Inercia predictiva en la primera derivada (`dI/dt`):** `dI/dt` univariada no mejora a `OU-1D` en ninguna serie `Tipo A` (`ESP_CIS`, `USA_GALLUP`, `USA_ANES`, `USA_HOUSE`); el aparente *momentum* de `USA_MOOD` (`Tipo B`) es idéntico hacia delante y hacia atrás en el tiempo (`+0.027` vs. `+0.027`, puro suavizado bilateral); `73–86 %` de `Var(dI/dt)` es ruido `< 2` años; y `V-Dem` tiene `SNR(dI/dt) = 0.00` en `1–4` años.

### 3. Qué NO pudieron medir los datos disponibles
- **Escasez de muestras macro-electorales:** la mayoría de series electorales por país solo tienen `N = 10–25` elecciones, insuficientes para distinguir dinámicas de segundo orden por país aislado.
- **Potencia insuficiente en el término Hooke del desgaste (`θ₂`):** `PB-2` (`+8.08 pts/año`, `p = 0.066`, `q = 0.133`) solo reunió **`M = 9`** países vírgenes con cruce `EAD × MARPOR`.
- **Ausencia de *Policy Mood* fuera de EE. UU./RU:** en los `44` países vírgenes hubo **`0` series** de preferencias sustantivas de política pública (solo aprobación ejecutiva y voto/manifiestos).
- **La herradura real no se probó:** `Q5` únicamente contrastó una parábola **1D económica** en democracias modernas; nunca midió un plano **2D** (eje económico × eje autoritario/iliberal) ni episodios históricos de ruptura democrática.
- **Agregados sin microdatos en España:** sin microdatos individuales del CIS no es posible separar cambio genuino de etiqueta ideológica (`b4 ↔ b7–10`) de no-respuesta diferencial.

### 4. Reflexión Final: Límites de Medición y Visión a Futuro
Aunque en esta etapa no se lograron demostrar todas las intuiciones iniciales, el límite principal radica en la **naturaleza y resolución de los datos disponibles**. Intentar responder y formalizar fenómenos sociales, políticos e ideológicos con una metodología lógico-matemática y física resulta sumamente difícil cuando las series son agregadas, relativas en su medición, espaciadas por años entre dato y dato, y no siempre miden de forma directa el fenómeno subyacente que se busca capturar.

Por el momento, este archivo cierra con el rigor de no forzar conclusiones donde el instrumento no alcanza. El proyecto queda limpio, transparente y preservado para retomarlo en el futuro cuando existan mediciones más directas, continuas y de mayor resolución temporal (ver [`docs/RETOMADA_V4_GUIA.md`](docs/RETOMADA_V4_GUIA.md)), con el objetivo de volver a poner a prueba estas ideas y comprobar si entonces permiten alcanzar conclusiones verdaderamente sobresalientes.

---

## Lección Clave de Ingeniería Científica

> **Empieza siempre por la prueba estadística simple y el visor visual antes de construir el motor complejo.**

Los dos únicos hallazgos robustos y confirmados a ciegas de todo el proyecto (**`-3.08 pts/año`** de desgaste intralegislatura y **`-5.35 pp`** de coste electoral fijo) salieron del **análisis estadístico de panel (`Stage 3`)**, no del pesado motor de sistemas dinámicos (`Weak-SINDy`, cónicas de Fitzgibbon, wavelets, surrogates `CAR(2)` y Kuramoto de `Stage 1–2`). Construir primero `PoliTopus Studio` y un contraste simple de panel habría ahorrado meses de complejidad y revelado al instante las 13 erratas de datos y estimación catalogadas en [`docs/POSTMORTEM_AND_ERRATA.md`](docs/POSTMORTEM_AND_ERRATA.md).

---

## Arranque Rápido (`Studio` y Tests)

Entorno Python `3.12` gestionado con `uv` (`.venv`):

```powershell
# 1. Instalar / sincronizar dependencias
uv sync

# 2. Abrir PoliTopus Diagnostic Studio en 1 comando
.venv\Scripts\python.exe app/server.py --open

# 3. Ejecutar la suite completa de tests activos (100 % PASS)
.venv\Scripts\pytest.exe -q

# 4. Verificar sellos criptográficos Stage 3 en disco (0 archivos de datos abiertos)
.venv\Scripts\python.exe scripts/run_physics_b_v3.py --dry-run
```

---

## Cápsula Forense y Estructura del Repositorio

Este `master` conserva el núcleo reproducible, el visor, los 3 prerregistros e informes sellados y la documentación limpia. **El 100 % de los `419` archivos rastreados originales** (auditorías `Gate 1/2`, calibraciones intermedias, borradores de paper, figuras preliminares y tests pre-sello) está congelado de forma permanente en el tag git `archive-v3.0-full-forensics`:

```powershell
# Inspeccionar el archivo forense completo sin alterar master
git checkout archive-v3.0-full-forensics
```

*(Nota: los `10` ficheros mínimos retenidos en `reports/{data_steward,gate1_audit,gate2_v2_0,gate3_design,physics_b_v3_prep}/` y `scripts/audit_level1_physics_b_44p.py` permanecen estrictamente porque están anclados por `SHA-256` en los prerregistros sellados `v2.0`/`v3.0` o importados por la suite activa de `pytest`.)*

### Mapa del Repositorio Limpio
- **[`docs/POSTMORTEM_AND_ERRATA.md`](docs/POSTMORTEM_AND_ERRATA.md)** — Balance técnico definitivo, erratas `E1–E13` y análisis causal de España (`CIS 1–10` + `dI/dt`).
- **[`docs/POSTHOC_H_B4_DECOMPOSITION_V3.md`](docs/POSTHOC_H_B4_DECOMPOSITION_V3.md)** — Descomposición post-hoc de `H_B4` (`HR = 0.6635`) y cierre de la paradoja post-1996.
- **[`docs/RETOMADA_V4_GUIA.md`](docs/RETOMADA_V4_GUIA.md)** — Hoja práctica de 1 página: qué nuevos datos desbloquearían una futura `v4.0`.
- **[`AGENTS.md`](AGENTS.md)** y **[`.agent/rules/protocolo_cientifico.md`](.agent/rules/protocolo_cientifico.md)** — Constitución compacta para humanos y agentes en futuras retomadas.
- **`docs/PREREGISTRO_v{1.2_USA,2.0_GLOBAL,3.0_PHYSICS_B}.json` (+ `.sha256`)** y **`reports/{gate3_stage1_usa,gate3_stage2_global,physics_b_v3_global}/`** — Artefactos confirmatorios sellados e inmutables.
- **`politopus/`** y **`scripts/physics_b_v3/`** — Motores sellados `v1.2/v2.0` y `Física B v3.0` (inmutables bit a bit).
- **`app/`** — **PoliTopus Diagnostic Studio** (visor interactivo local con cortafuegos sandbox).
- **`etl/`** y **`oracles/`** — Conectores de datos, normas de calidad ([`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md)) y oráculos sintéticos.

---

## Licencias y Datos Crudos

Los ficheros crudos con términos de uso restringidos (`ANES`, `CIS España`, `MARPOR/MPDS`, `EAD 3.0`, `DPI2023`, `Stimson Mood`) permanecen excluidos de git vía `.gitignore`. Cualquier producto derivado que integre series de **V-Dem / V-Party** o **ParlGov** hereda **CC BY-SA 4.0** según [`docs/DATA_CATALOG.md`](docs/DATA_CATALOG.md).
