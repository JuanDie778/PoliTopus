# Guía Práctica de Retomada (`PoliTopus v4.0`)

> **Propósito:** Esta hoja de 1 página resume qué **nuevos datos concretos** desbloquearían una futura versión `v4.0` para poner a prueba las intuiciones que `v1.0–v3.0` no pudieron resolver con series agregadas macro-electorales (`N = 10–25` elecciones, `M = 9` en Hooke `θ₂`, `0` series de *Policy Mood* fuera de EE. UU./RU).
> **Regla de oro antes de escribir código `v4.0`:** empezar siempre por **1 prueba estadística simple + inspección visual** (como en `PoliTopus Studio`) antes de construir un motor complejo de sistemas dinámicos.

---

## 1. Tres Desbloqueos de Datos Requeridos para `v4.0`

### 1) Microdatos Individuales y *Policy Mood* Sustantivo Fuera de EE. UU./RU
- **Qué quedó bloqueado en `v1.0–v3.0`:** En España (`1985–2026`), la autoubicación agregada `CIS 1–10` se mueve `5/5` contra el gobierno pero las 4 pruebas causales muestran que responde al desgaste ejecutivo (`2SLS-IV`: `GovApp` absorbe `107–112 %`). Sin microdatos no se puede distinguir si los votantes moderados cambian de etiqueta (`b4 ↔ b7–10`) o si simplemente dejan de responder al caer su partido. Además, en los `44` países vírgenes hubo **`0` series de *Policy Mood*** sobre preferencias de gasto/política pública (distintas de aprobación).
- **Datos que lo desbloquean:**
  - Microdatos de barómetros y paneles longitudinales con identificación individual o ponderación de no-respuesta: **CIS microdatos (ficheros `.sav` / `.csv` desde 1985)**, **ANES Panel**, **BES Internet Panel (RU)**, **GLES (Alemania)** y **ESS (European Social Survey)**.
  - Baterías repetidas de preferencias sustantivas (impuestos/servicios, gasto social, inmigración, clima) construidas **sin suavizado bilateral ex-post** (`Tipo A` puro) para probar un termostato de Wlezien real fuera de EE. UU./RU.

### 2) Medición Explícita 2D (Económico × Autoritario/Iliberal/Nacionalista) + Episodios de Ruptura
- **Qué quedó bloqueado en `v1.0–v3.0`:** La pregunta `Q5` ("teoría de la herradura") solo evaluó una parábola 1D económica (`RILE` / `V-Dem` económico) dentro de democracias competitivas modernas — nunca midió el eje autoritario/iliberal ni incluyó colapsos de régimen históricos.
- **Datos que lo desbloquean:**
  - Escalas bidimensionales explícitas (eje económico izq.–der. **separado** del eje `GAL-TAN` / iliberalismo / anti-pluralismo / nacionalismo): **CHES**, **V-Party** (`v2xpa_illib`, `v2xpa_popul`), **MARPOR desagregado por categorías** (no el agregado `RILE`), y codificación de **episodios históricos de erosión y ruptura democrática** (`ERT — Episodes of Regime Transformation`, siglo XX–XXI).
  - Evaluar convergencia extrema como geometría en $\mathbb{R}^2$ (y con ventanas comparables de varianza por país, evitando `Errata E8`), no como $y \sim I^2$ en 1D.

### 3) Segundo Momento (`d(Polarización)/dt`) y Series de Alta Frecuencia `Tipo A`
- **Qué quedó bloqueado en `v1.0–v3.0`:** La primera derivada del centroide (`dI/dt`) carece de inercia predictiva fuera de muestra en todas las series `Tipo A` (`73–86 %` es ruido `< 2` años; `V-Dem` tiene `SNR(dI/dt) = 0.00` en `1–4` años; el *momentum* de `USA_MOOD` es simétrico en inversión temporal por suavizado `Tipo B`). En cambio, en `USA_VOTEVIEW`, mientras el centroide es sub-difusivo (`VR(16) = 0.09–0.20`), el **2.º momento (polarización legislativa)** sí deriva de forma super-difusiva (`VR(16) = 1.52`).
- **Datos que lo desbloquean:**
  - Series trimestrales o mensuales **sin suavizado bilateral** (`Tipo A`) de **dispersión / bimodalidad / polarización afectiva y programática** (varianza de autoubicación `CIS 1–10`, distancia de élites parlamentarias por votación nominal `Voteview`/parlamentos europeos, termómetros afectivos inter-partido).
  - Si se busca testear `θ₂` (Hooke) en desgaste ejecutivo (`M = 9` en `Stage 3`, `p = 0.066`), ampliar `M` combinando encuestas nacionales de aprobación `Tipo A` de alta frecuencia con posicionamiento de gabinete centrado contemporáneamente ($\Delta R = R_{\text{cab}} - R_{\text{parl}}$).

---

## 2. Cómo Arrancar `v4.0` Sin Romper el Archivo Sellado `v1.2–v3.0`

1. **No tocar lo sellado:** trabajar en una carpeta nueva (`v4/` o rama `feat/v4-*`) dejando `0` bytes modificados en `politopus/`, `scripts/physics_b_v3/`, `docs/PREREGISTRO_v*.json` y `reports/gate3_stage*` + `reports/physics_b_v3_global/`.
2. **Protocolo mínimo viable:** (a) ingestar y visualizar primero los datos crudos + saltos de frontera, (b) correr el estimador más simple posible con *placebo* de inversión temporal y permutación de bloques, (c) solo si sobrevive, preregistrar y escalar a países vírgenes.
3. **Rescatar forense histórico si hace falta:** todo el historial de auditorías, borradores, figuras y calibraciones `v1.0–v3.0` permanece intacto en el tag git `archive-v3.0-full-forensics`.
