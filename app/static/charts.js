/* ============================================================================
   PoliTopus Studio · Plotly Chart Renderers (app/static/charts.js)
   Defensive, zero-dependency wrapper over Plotly.js 2.35+
   ============================================================================ */

(function (global) {
  "use strict";

  const PALETTE = {
    canvas: "#0d131e",
    paper: "rgba(0,0,0,0)",
    grid: "#1c283b",
    zero: "#334763",
    text: "#cbd5e1",
    muted: "#7c90ab",
    cyan: "#38bdf8",
    emerald: "#10b981",
    amber: "#f59e0b",
    rose: "#f43f5e",
    violet: "#a78bfa",
    sky: "#60a5fa",
    teal: "#2dd4bf",
    pink: "#f472b6",
    seriesColors: ["#38bdf8", "#a78bfa", "#10b981", "#f59e0b", "#f472b6", "#2dd4bf", "#fb7185"],
  };

  const PLOTLY_CONFIG = {
    responsive: true,
    displaylogo: false,
    modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
    toImageButtonOptions: {
      format: "png",
      filename: "politopus_studio_chart",
      scale: 2,
    },
  };

  function isNum(v) {
    return typeof v === "number" && Number.isFinite(v);
  }

  function safeArr(a) {
    return Array.isArray(a) ? a : [];
  }

  function flattenNumeric(arr) {
    if (!Array.isArray(arr)) return [];
    const out = [];
    for (let i = 0; i < arr.length; i += 1) {
      const item = arr[i];
      if (Array.isArray(item)) {
        for (let j = 0; j < item.length; j += 1) {
          out.push(isNum(item[j]) ? item[j] : null);
        }
      } else {
        out.push(isNum(item) ? item : null);
      }
    }
    return out;
  }

  function finiteStats(arr) {
    let sum = 0;
    let count = 0;
    let min = Infinity;
    let max = -Infinity;
    for (let i = 0; i < arr.length; i += 1) {
      const v = arr[i];
      if (isNum(v)) {
        sum += v;
        count += 1;
        if (v < min) min = v;
        if (v > max) max = v;
      }
    }
    if (count === 0) return { count: 0, mean: 0, std: 1, min: 0, max: 1 };
    const mean = sum / count;
    let varSum = 0;
    for (let i = 0; i < arr.length; i += 1) {
      const v = arr[i];
      if (isNum(v)) {
        const d = v - mean;
        varSum += d * d;
      }
    }
    const std = Math.sqrt(varSum / Math.max(1, count)) || 1;
    return { count, mean, std, min, max };
  }

  function baseLayout(overrides) {
    return Object.assign(
      {
        paper_bgcolor: PALETTE.paper,
        plot_bgcolor: PALETTE.canvas,
        font: {
          family: '"Inter", -apple-system, BlinkMacSystemFont, sans-serif',
          color: PALETTE.text,
          size: 11.5,
        },
        margin: { l: 56, r: 22, t: 28, b: 44 },
        hoverlabel: {
          bgcolor: "#0f172a",
          bordercolor: "#334155",
          font: {
            family: '"JetBrains Mono", monospace',
            size: 11,
            color: "#f1f5f9",
          },
        },
        legend: {
          bgcolor: "rgba(13, 19, 30, 0.78)",
          bordercolor: "#233044",
          borderwidth: 1,
          font: { size: 10.5, color: "#cbd5e1" },
          orientation: "h",
          x: 0,
          y: 1.09,
          xanchor: "left",
          yanchor: "bottom",
        },
      },
      overrides || {}
    );
  }

  function axisStyle(title, extra) {
    return Object.assign(
      {
        title: title ? { text: title, font: { size: 11.5, color: PALETTE.muted }, standoff: 8 } : undefined,
        gridcolor: PALETTE.grid,
        gridwidth: 1,
        zerolinecolor: PALETTE.zero,
        zerolinewidth: 1,
        linecolor: "#233044",
        tickfont: { family: '"JetBrains Mono", monospace', size: 10.5, color: PALETTE.muted },
        automargin: true,
      },
      extra || {}
    );
  }

  function renderFallback(elId, title, detail) {
    const el = document.getElementById(elId);
    if (!el) return;
    if (global.Plotly && typeof global.Plotly.purge === "function") {
      try {
        global.Plotly.purge(el);
      } catch (_) {
        // ignore purge error
      }
    }
    el.innerHTML = "";
    const box = document.createElement("div");
    box.className = "chart-fallback";
    const h = document.createElement("strong");
    h.textContent = title || "Gráfico no disponible";
    const p = document.createElement("span");
    p.textContent = detail || "";
    box.appendChild(h);
    if (detail) box.appendChild(p);
    el.appendChild(box);
  }

  function ensurePlotly(elId) {
    if (!global.Plotly) {
      renderFallback(
        elId,
        "Plotly.js no está disponible",
        "Verifica la conexión a CDN (cdn.plot.ly) o recarga la página."
      );
      return null;
    }
    const el = document.getElementById(elId);
    if (!el) return null;
    if (el.querySelector(".chart-fallback")) {
      el.innerHTML = "";
    }
    return el;
  }

  function rgbaFromHex(hex, alpha) {
    const h = (hex || "#38bdf8").replace("#", "");
    if (h.length !== 6) return `rgba(56, 189, 248, ${alpha})`;
    const r = parseInt(h.slice(0, 2), 16);
    const g = parseInt(h.slice(2, 4), 16);
    const b = parseInt(h.slice(4, 6), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }

  function buildTrendLookup(tYears, rawVals, detVals) {
    const pts = [];
    const n = Math.min(tYears.length, rawVals.length, detVals.length);
    for (let i = 0; i < n; i += 1) {
      if (isNum(tYears[i]) && isNum(rawVals[i]) && isNum(detVals[i])) {
        pts.push({ t: tYears[i], trend: rawVals[i] - detVals[i] });
      }
    }
    return function lookup(t) {
      if (!pts.length || !isNum(t)) return 0;
      let best = pts[0];
      let bestDist = Math.abs(pts[0].t - t);
      for (let i = 1; i < pts.length; i += 1) {
        const d = Math.abs(pts[i].t - t);
        if (d < bestDist) {
          bestDist = d;
          best = pts[i];
        }
      }
      return best.trend;
    };
  }

  function isDetrendedSpace(targetArr, rawArr, detArr) {
    let diffRaw = 0;
    let diffDet = 0;
    let cnt = 0;
    const n = Math.min(targetArr.length, rawArr.length, detArr.length);
    for (let i = 0; i < n; i += 1) {
      if (isNum(targetArr[i]) && isNum(rawArr[i]) && isNum(detArr[i])) {
        diffRaw += Math.abs(targetArr[i] - rawArr[i]);
        diffDet += Math.abs(targetArr[i] - detArr[i]);
        cnt += 1;
      }
    }
    if (cnt === 0) return false;
    return diffDet < diffRaw * 0.85;
  }

  /* ==========================================================================
     1. PHASE 1: TIME SERIES INSPECTION CHART
     ========================================================================== */
  function renderTimeSeries(elId, series, opts) {
    const el = ensurePlotly(elId);
    if (!el) return;
    if (!series || !Array.isArray(series.t_years) || !series.t_years.length) {
      renderFallback(elId, "Sin datos temporales", "Selecciona una serie o genera un oráculo sintético.");
      return;
    }

    const o = Object.assign(
      {
        tStart: series.t_min,
        tEnd: series.t_max,
        showSE: true,
        showCabinets: true,
        showPelt: true,
        zScore: false,
        useRaw: false,
        activeChannelNames: [],
        analysis: null,
        showSpline: true,
        showOde1Step: true,
        onRelayoutZoom: null,
      },
      opts || {}
    );

    const tYears = safeArr(series.t_years);
    const channels = safeArr(series.channels);
    const traces = [];
    const shapes = [];
    const annotations = [];
    const channelStatsMap = {};

    const tMinAll = isNum(series.t_min) ? series.t_min : Math.min(...tYears.filter(isNum));
    const tMaxAll = isNum(series.t_max) ? series.t_max : Math.max(...tYears.filter(isNum));
    const tStart = isNum(o.tStart) ? o.tStart : tMinAll;
    const tEnd = isNum(o.tEnd) ? o.tEnd : tMaxAll;

    // 1. Cabinet ideology bands (background shapes)
    const overlays = series.context_overlays || {};
    const cabinets = safeArr(overlays.cabinet_episodes);
    if (o.showCabinets && cabinets.length > 0) {
      for (let i = 0; i < cabinets.length; i += 1) {
        const ep = cabinets[i];
        if (!ep || !isNum(ep.start_t) || !isNum(ep.end_t)) continue;
        const x0 = Math.max(tMinAll, ep.start_t);
        const x1 = Math.min(tMaxAll, ep.end_t);
        if (x1 <= x0) continue;
        const sign = isNum(ep.bloc_sign) ? ep.bloc_sign : 0;
        let fill = "rgba(148, 163, 184, 0.04)";
        if (sign < 0) fill = "rgba(244, 63, 94, 0.075)";
        else if (sign > 0) fill = "rgba(56, 189, 248, 0.075)";
        shapes.push({
          type: "rect",
          xref: "x",
          yref: "paper",
          x0,
          x1,
          y0: 0,
          y1: 1,
          fillcolor: fill,
          line: { width: 0 },
          layer: "below",
        });
        if (ep.turnover) {
          shapes.push({
            type: "line",
            xref: "x",
            yref: "paper",
            x0,
            x1: x0,
            y0: 0,
            y1: 0.08,
            line: {
              color: sign < 0 ? "rgba(244, 63, 94, 0.6)" : "rgba(56, 189, 248, 0.6)",
              width: 1.5,
            },
            layer: "above",
          });
        }
      }
    }

    // 2. Active window shading (dim inactive outside [tStart, tEnd] + highlight active borders)
    const isCropped = tStart > tMinAll + 1e-6 || tEnd < tMaxAll - 1e-6;
    if (isCropped) {
      if (tStart > tMinAll + 1e-6) {
        shapes.push({
          type: "rect",
          xref: "x",
          yref: "paper",
          x0: tMinAll,
          x1: tStart,
          y0: 0,
          y1: 1,
          fillcolor: "rgba(5, 8, 15, 0.56)",
          line: { width: 0 },
          layer: "above",
        });
      }
      if (tEnd < tMaxAll - 1e-6) {
        shapes.push({
          type: "rect",
          xref: "x",
          yref: "paper",
          x0: tEnd,
          x1: tMaxAll,
          y0: 0,
          y1: 1,
          fillcolor: "rgba(5, 8, 15, 0.56)",
          line: { width: 0 },
          layer: "above",
        });
      }
      shapes.push(
        {
          type: "line",
          xref: "x",
          yref: "paper",
          x0: tStart,
          x1: tStart,
          y0: 0,
          y1: 1,
          line: { color: "rgba(56, 189, 248, 0.85)", width: 1.5, dash: "dot" },
        },
        {
          type: "line",
          xref: "x",
          yref: "paper",
          x0: tEnd,
          x1: tEnd,
          y0: 0,
          y1: 1,
          line: { color: "rgba(56, 189, 248, 0.85)", width: 1.5, dash: "dot" },
        }
      );
    } else {
      shapes.push({
        type: "rect",
        xref: "x",
        yref: "paper",
        x0: tStart,
        x1: tEnd,
        y0: 0,
        y1: 1,
        fillcolor: "rgba(56, 189, 248, 0.025)",
        line: { color: "rgba(56, 189, 248, 0.18)", width: 1 },
        layer: "below",
      });
    }

    // 3. PELT-BIC breaks from Stage 2
    const pelt = overlays.pelt_breaks;
    if (o.showPelt && pelt) {
      const multi = safeArr(pelt.multi_break_years);
      for (let i = 0; i < multi.length; i += 1) {
        const yr = multi[i];
        if (!isNum(yr) || yr < tMinAll || yr > tMaxAll) continue;
        if (isNum(pelt.primary_break_year) && Math.abs(yr - pelt.primary_break_year) < 0.4) continue;
        shapes.push({
          type: "line",
          xref: "x",
          yref: "paper",
          x0: yr,
          x1: yr,
          y0: 0,
          y1: 1,
          line: { color: "rgba(244, 63, 94, 0.35)", width: 1, dash: "dash" },
        });
      }
      if (isNum(pelt.primary_break_year) && pelt.primary_break_year >= tMinAll && pelt.primary_break_year <= tMaxAll) {
        shapes.push({
          type: "line",
          xref: "x",
          yref: "paper",
          x0: pelt.primary_break_year,
          x1: pelt.primary_break_year,
          y0: 0,
          y1: 1,
          line: { color: "rgba(244, 63, 94, 0.88)", width: 1.6, dash: "dash" },
        });
        const dbicTxt = isNum(pelt.delta_bic) ? ` ΔBIC=${pelt.delta_bic.toFixed(1)}` : "";
        annotations.push({
          x: pelt.primary_break_year,
          y: 0.99,
          xref: "x",
          yref: "paper",
          text: `PELT ${pelt.primary_break_year.toFixed(1)}${dbicTxt}`,
          showarrow: false,
          xanchor: "left",
          yanchor: "top",
          xshift: 4,
          font: { family: '"JetBrains Mono", monospace', size: 10, color: "#fda4af" },
          bgcolor: "rgba(15, 23, 42, 0.82)",
          bordercolor: "rgba(244, 63, 94, 0.45)",
          borderpad: 3,
        });
      }
    }

    // 4. Channel traces + ±1 SE bands
    const activeSet = new Set(safeArr(o.activeChannelNames));
    for (let idx = 0; idx < channels.length; idx += 1) {
      const ch = channels[idx];
      if (!ch) continue;
      const rawSrc = o.useRaw
        ? safeArr(ch.values_raw)
        : safeArr(ch.values_unbounded).length
        ? safeArr(ch.values_unbounded)
        : safeArr(ch.values_raw);
      const seSrc = safeArr(ch.se);
      const stats = finiteStats(rawSrc);
      channelStatsMap[ch.name] = stats;

      const yVals = rawSrc.map((v) => {
        if (!isNum(v)) return null;
        return o.zScore ? (v - stats.mean) / stats.std : v;
      });
      const seVals = seSrc.map((v) => {
        if (!isNum(v)) return null;
        return o.zScore ? v / stats.std : v;
      });

      const color = PALETTE.seriesColors[idx % PALETTE.seriesColors.length];
      const isActive = activeSet.size === 0 || activeSet.has(ch.name);

      // SE Band (upper + lower filled polygon)
      if (o.showSE && seVals.some((s) => isNum(s) && s > 0)) {
        const yUpper = [];
        const yLower = [];
        for (let i = 0; i < tYears.length; i += 1) {
          const yv = yVals[i];
          const sv = seVals[i];
          if (isNum(yv) && isNum(sv)) {
            yUpper.push(yv + sv);
            yLower.push(yv - sv);
          } else {
            yUpper.push(null);
            yLower.push(null);
          }
        }
        traces.push({
          type: "scatter",
          mode: "lines",
          x: tYears,
          y: yUpper,
          line: { width: 0 },
          hoverinfo: "skip",
          showlegend: false,
          legendgroup: `ch_${idx}`,
          visible: isActive ? true : "legendonly",
        });
        traces.push({
          type: "scatter",
          mode: "lines",
          x: tYears,
          y: yLower,
          fill: "tonexty",
          fillcolor: rgbaFromHex(color, 0.14),
          line: { width: 0 },
          hoverinfo: "skip",
          showlegend: false,
          legendgroup: `ch_${idx}`,
          visible: isActive ? true : "legendonly",
        });
      }

      const hoverCustom = tYears.map((_, i) => (isNum(seVals[i]) ? `±${seVals[i].toFixed(3)}` : "—"));
      traces.push({
        type: "scatter",
        mode: tYears.length <= 95 ? "lines+markers" : "lines",
        name: ch.name,
        legendgroup: `ch_${idx}`,
        x: tYears,
        y: yVals,
        customdata: hoverCustom,
        line: {
          color,
          width: isActive ? 2.1 : 1.35,
        },
        marker: {
          size: isActive ? 4.2 : 3.2,
          color,
        },
        opacity: isActive ? 0.96 : 0.62,
        visible: isActive ? true : "legendonly",
        hovertemplate: `<b>${ch.name}</b><br>Año: %{x:.2f}<br>Valor: %{y:.4f}<br>SE: %{customdata}<extra></extra>`,
      });
    }

    // 5. Post-run PoliTopus Overlays (Spline + 1-Step ODE)
    const ov = o.analysis && o.analysis.series_overlay ? o.analysis.series_overlay : null;
    const axisLabels = o.analysis && o.analysis.meta ? safeArr(o.analysis.meta.axis_labels) : [];
    if (ov && Array.isArray(ov.t_years) && ov.t_years.length > 0) {
      const ovT = safeArr(ov.t_years);
      const ch0Name = axisLabels[0] || (channels[0] && channels[0].name) || "";
      const ch0Stats = channelStatsMap[ch0Name] || finiteStats(safeArr(ov.x0_raw));

      const mapOverlayVal = (val, trendVal, stats) => {
        if (!isNum(val)) return null;
        const reconstructed = val + trendVal;
        return o.zScore ? (reconstructed - stats.mean) / stats.std : reconstructed;
      };

      const x0Raw = safeArr(ov.x0_raw);
      const x0Det = safeArr(ov.x0_detrended);
      const x0Smooth = safeArr(ov.x0_smooth);
      const x0NeedTrend = isDetrendedSpace(x0Smooth, x0Raw, x0Det);
      const x0TrendFn = x0NeedTrend ? buildTrendLookup(ovT, x0Raw, x0Det) : () => 0;

      if (o.showSpline && x0Smooth.some(isNum)) {
        const ySmooth0 = ovT.map((t, i) => mapOverlayVal(x0Smooth[i], x0TrendFn(t), ch0Stats));
        traces.push({
          type: "scatter",
          mode: "lines",
          name: `Spline PoliTopus (${ch0Name || "X0"})`,
          x: ovT,
          y: ySmooth0,
          line: { color: "#e0f2fe", width: 2.5 },
          hovertemplate: `<b>Spline PoliTopus</b><br>Año: %{x:.2f}<br>Suavizado: %{y:.4f}<extra></extra>`,
        });
      }

      const odeT = safeArr(ov.ode_1step_t);
      const odeX0 = safeArr(ov.ode_1step_x0);
      if (o.showOde1Step && odeT.length > 0 && odeX0.some(isNum)) {
        const odeNeedTrend = isDetrendedSpace(odeX0, x0Raw, x0Det) || x0NeedTrend;
        const odeTrendFn = odeNeedTrend ? buildTrendLookup(ovT, x0Raw, x0Det) : () => 0;
        const yOde0 = odeT.map((t, i) => mapOverlayVal(odeX0[i], odeTrendFn(t), ch0Stats));
        traces.push({
          type: "scatter",
          mode: "lines",
          name: `ODE 1-Paso WSINDy (${ch0Name || "X0"})`,
          x: odeT,
          y: yOde0,
          line: { color: PALETTE.amber, width: 2.2, dash: "dash" },
          hovertemplate: `<b>Predicción 1-Paso ODE</b><br>Año: %{x:.2f}<br>Predicho: %{y:.4f}<extra></extra>`,
        });
      }

      // Optional X1 spline if axis 1 maps directly to an actual series channel (not derived velocity)
      const ch1Name = axisLabels[1] || "";
      if (ch1Name && channelStatsMap[ch1Name] && ch1Name !== ch0Name) {
        const ch1Stats = channelStatsMap[ch1Name];
        const x1Raw = safeArr(ov.x1_raw);
        const x1Det = safeArr(ov.x1_detrended);
        const x1Smooth = safeArr(ov.x1_smooth);
        const x1NeedTrend = isDetrendedSpace(x1Smooth, x1Raw, x1Det);
        const x1TrendFn = x1NeedTrend ? buildTrendLookup(ovT, x1Raw, x1Det) : () => 0;

        if (o.showSpline && x1Smooth.some(isNum)) {
          const ySmooth1 = ovT.map((t, i) => mapOverlayVal(x1Smooth[i], x1TrendFn(t), ch1Stats));
          traces.push({
            type: "scatter",
            mode: "lines",
            name: `Spline PoliTopus (${ch1Name})`,
            x: ovT,
            y: ySmooth1,
            line: { color: "#ddd6fe", width: 2, dash: "dot" },
            hovertemplate: `<b>Spline (${ch1Name})</b><br>Año: %{x:.2f}<br>Suavizado: %{y:.4f}<extra></extra>`,
          });
        }
      }
    }

    const xPad = Math.max(0.25, (tMaxAll - tMinAll) * 0.015);
    const layout = baseLayout({
      margin: { l: 58, r: 22, t: 38, b: 44 },
      xaxis: axisStyle("Año", {
        range: [tMinAll - xPad, tMaxAll + xPad],
      }),
      yaxis: axisStyle(
        o.zScore ? "Valor estandarizado (Z-score)" : o.useRaw ? "Estado crudo (state_raw)" : "Estado (state_unbounded)"
      ),
      shapes,
      annotations,
      hovermode: "x unified",
    });

    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);

    // Attach zoom listener once per element
    if (!el._politopusRelayoutBound) {
      el._politopusRelayoutBound = true;
      el.on("plotly_relayout", (ev) => {
        if (!ev) return;
        const x0 = ev["xaxis.range[0]"] ?? (Array.isArray(ev["xaxis.range"]) ? ev["xaxis.range"][0] : null);
        const x1 = ev["xaxis.range[1]"] ?? (Array.isArray(ev["xaxis.range"]) ? ev["xaxis.range"][1] : null);
        if (typeof el._politopusOnZoom === "function") {
          if (isNum(x0) && isNum(x1)) {
            el._politopusOnZoom(x0, x1);
          } else if (ev["xaxis.autorange"]) {
            el._politopusOnZoom(null, null);
          }
        }
      });
    }
    el._politopusOnZoom = o.onRelayoutZoom;
  }

  /* ==========================================================================
     2. PHASE 2 LEFT: 2D PHASE PORTRAIT / ATTRACTOR
     ========================================================================== */
  function renderPhasePortrait(elId, analysis, opts) {
    const el = ensurePlotly(elId);
    if (!el) return;
    const pp = analysis && analysis.phase_portrait ? analysis.phase_portrait : null;
    if (!pp || !safeArr(pp.u_smooth_norm).some(isNum) || !safeArr(pp.v_smooth_norm).some(isNum)) {
      renderFallback(elId, "Retrato de fase no disponible", "El motor no devolvió trayectoria 2D válida para este tramo.");
      return;
    }

    const o = Object.assign(
      {
        showVectorField: true,
        showConic: true,
        showRaw: true,
        showArrows: true,
      },
      opts || {}
    );

    const traces = [];
    const annotations = [];

    const uSmooth = safeArr(pp.u_smooth_norm);
    const vSmooth = safeArr(pp.v_smooth_norm);
    const uRaw = safeArr(pp.u_raw_norm);
    const vRaw = safeArr(pp.v_raw_norm);
    const duDt = safeArr(pp.du_dt);
    const dvDt = safeArr(pp.dv_dt);
    const tYears = safeArr(pp.t_years);

    // 1. Vector Field (Jacobian quiver backdrop)
    const vf = pp.vector_field;
    if (o.showVectorField && vf) {
      const gx = flattenNumeric(vf.grid_x);
      const gy = flattenNumeric(vf.grid_y);
      const vx = flattenNumeric(vf.vx);
      const vy = flattenNumeric(vf.vy);
      const n = Math.min(gx.length, gy.length, vx.length, vy.length);

      if (n > 0) {
        // Compute characteristic grid spacing & max speed for tasteful scaling
        const uniqX = Array.from(new Set(gx.filter(isNum).map((v) => Number(v.toFixed(4))))).sort((a, b) => a - b);
        let spacing = 0.35;
        if (uniqX.length >= 2) {
          spacing = Math.abs(uniqX[1] - uniqX[0]);
        }
        const mags = [];
        for (let i = 0; i < n; i += 1) {
          if (isNum(vx[i]) && isNum(vy[i])) {
            mags.push(Math.hypot(vx[i], vy[i]));
          }
        }
        mags.sort((a, b) => a - b);
        const refMag = mags.length ? mags[Math.floor(mags.length * 0.9)] || 1 : 1;
        const arrowLen = spacing * 0.68;

        const shaftX = [];
        const shaftY = [];
        const headX = [];
        const headY = [];

        for (let i = 0; i < n; i += 1) {
          if (!isNum(gx[i]) || !isNum(gy[i]) || !isNum(vx[i]) || !isNum(vy[i])) continue;
          const m = Math.hypot(vx[i], vy[i]);
          if (m < 1e-9) continue;
          const scale = (arrowLen * Math.min(1.15, Math.sqrt(m / refMag))) / m;
          const dx = vx[i] * scale;
          const dy = vy[i] * scale;
          const x0 = gx[i] - dx * 0.45;
          const y0 = gy[i] - dy * 0.45;
          const x1 = gx[i] + dx * 0.55;
          const y1 = gy[i] + dy * 0.55;

          shaftX.push(x0, x1, null);
          shaftY.push(y0, y1, null);

          // Tiny chevron arrowhead
          const angle = Math.atan2(dy, dx);
          const hl = Math.hypot(dx, dy) * 0.28;
          const a1 = angle + Math.PI * 0.78;
          const a2 = angle - Math.PI * 0.78;
          headX.push(x1 + hl * Math.cos(a1), x1, x1 + hl * Math.cos(a2), null);
          headY.push(y1 + hl * Math.sin(a1), y1, y1 + hl * Math.sin(a2), null);
        }

        if (shaftX.length > 0) {
          traces.push({
            type: "scatter",
            mode: "lines",
            name: "Campo vectorial J",
            x: shaftX,
            y: shaftY,
            line: { color: "rgba(148, 163, 184, 0.30)", width: 1.15 },
            hoverinfo: "skip",
          });
          traces.push({
            type: "scatter",
            mode: "lines",
            x: headX,
            y: headY,
            line: { color: "rgba(148, 163, 184, 0.42)", width: 1.15 },
            hoverinfo: "skip",
            showlegend: false,
          });
        }
      }
    }

    // 2. Fitzgibbon Fitted Conic Contour
    const conic = pp.conic_curve;
    if (o.showConic && conic && safeArr(conic.x).some(isNum) && safeArr(conic.y).some(isNum)) {
      const cLabel = conic.conic_type ? `Cónica (${conic.conic_type})` : "Cónica Fitzgibbon";
      traces.push({
        type: "scatter",
        mode: "lines",
        name: cLabel,
        x: conic.x,
        y: conic.y,
        line: { color: PALETTE.amber, width: 2.0, dash: "dash" },
        hovertemplate: `<b>${cLabel}</b><br>U: %{x:.3f}<br>V: %{y:.3f}<extra></extra>`,
      });
    }

    // 3. Raw Normalized Trajectory
    if (o.showRaw && uRaw.some(isNum) && vRaw.some(isNum)) {
      traces.push({
        type: "scatter",
        mode: "lines+markers",
        name: "Crudo normalizado",
        x: uRaw,
        y: vRaw,
        line: { color: "rgba(148, 163, 184, 0.24)", width: 1 },
        marker: { color: "rgba(148, 163, 184, 0.36)", size: 4 },
        customdata: tYears,
        hovertemplate: `<b>Crudo</b><br>Año: %{customdata:.2f}<br>U: %{x:.3f}, V: %{y:.3f}<extra></extra>`,
      });
    }

    // 4. Smoothed Trajectory (continuous line + time-gradient markers)
    traces.push({
      type: "scatter",
      mode: "lines",
      name: "Órbita suavizada",
      x: uSmooth,
      y: vSmooth,
      line: { color: "rgba(56, 189, 248, 0.52)", width: 2.2 },
      hoverinfo: "skip",
      showlegend: false,
    });

    const validPts = [];
    for (let i = 0; i < Math.min(uSmooth.length, vSmooth.length); i += 1) {
      if (isNum(uSmooth[i]) && isNum(vSmooth[i])) {
        validPts.push({
          u: uSmooth[i],
          v: vSmooth[i],
          t: isNum(tYears[i]) ? tYears[i] : i,
          du: isNum(duDt[i]) ? duDt[i].toFixed(3) : "—",
          dv: isNum(dvDt[i]) ? dvDt[i].toFixed(3) : "—",
        });
      }
    }

    traces.push({
      type: "scatter",
      mode: "markers",
      name: "Trayectoria (U, V)",
      x: validPts.map((p) => p.u),
      y: validPts.map((p) => p.v),
      customdata: validPts.map((p) => [p.t, p.du, p.dv]),
      marker: {
        size: 6.5,
        color: validPts.map((p) => p.t),
        colorscale: "Plasma",
        showscale: true,
        colorbar: {
          title: { text: "Año", font: { size: 10.5, color: PALETTE.muted } },
          thickness: 11,
          len: 0.78,
          tickfont: { family: '"JetBrains Mono", monospace', size: 10, color: PALETTE.muted },
          outlinewidth: 0,
        },
        line: { color: "rgba(11, 16, 24, 0.55)", width: 0.7 },
      },
      hovertemplate:
        "<b>Año %{customdata[0]:.2f}</b><br>U: %{x:.3f}<br>V: %{y:.3f}<br>dU/dt: %{customdata[1]}<br>dV/dt: %{customdata[2]}<extra></extra>",
    });

    // Start & End markers
    if (validPts.length >= 2) {
      const p0 = validPts[0];
      const pN = validPts[validPts.length - 1];
      traces.push({
        type: "scatter",
        mode: "markers",
        name: `Inicio (${p0.t.toFixed(1)})`,
        x: [p0.u],
        y: [p0.v],
        marker: {
          symbol: "circle",
          size: 11,
          color: PALETTE.emerald,
          line: { color: "#ffffff", width: 2 },
        },
        hovertemplate: `<b>Inicio (${p0.t.toFixed(2)})</b><br>U: %{x:.3f}, V: %{y:.3f}<extra></extra>`,
      });
      traces.push({
        type: "scatter",
        mode: "markers",
        name: `Fin (${pN.t.toFixed(1)})`,
        x: [pN.u],
        y: [pN.v],
        marker: {
          symbol: "diamond",
          size: 11,
          color: PALETTE.rose,
          line: { color: "#ffffff", width: 2 },
        },
        hovertemplate: `<b>Fin (${pN.t.toFixed(2)})</b><br>U: %{x:.3f}, V: %{y:.3f}<extra></extra>`,
      });

      // Directional arrowheads along the orbit
      if (o.showArrows && validPts.length >= 6) {
        const nArrows = Math.min(14, Math.max(4, Math.floor(validPts.length / 8)));
        const step = Math.max(1, Math.floor((validPts.length - 2) / nArrows));
        for (let i = step; i < validPts.length - 1; i += step) {
          const prev = validPts[i - 1];
          const curr = validPts[i];
          const dist = Math.hypot(curr.u - prev.u, curr.v - prev.v);
          if (dist < 1e-4) continue;
          annotations.push({
            x: curr.u,
            y: curr.v,
            ax: prev.u,
            ay: prev.v,
            xref: "x",
            yref: "y",
            axref: "x",
            ayref: "y",
            showarrow: true,
            arrowhead: 3,
            arrowsize: 1.05,
            arrowwidth: 1.4,
            arrowcolor: "rgba(56, 189, 248, 0.85)",
          });
        }
      }
    }

    const layout = baseLayout({
      margin: { l: 56, r: 54, t: 36, b: 48 },
      xaxis: axisStyle(pp.u_label || "U (normalizado)", { zeroline: true }),
      yaxis: axisStyle(pp.v_label || "V (normalizado)", {
        zeroline: true,
        scaleanchor: "x",
        scaleratio: 1,
      }),
      annotations,
      legend: {
        bgcolor: "rgba(13, 19, 30, 0.8)",
        bordercolor: "#233044",
        borderwidth: 1,
        font: { size: 10, color: "#cbd5e1" },
        orientation: "h",
        x: 0,
        y: 1.11,
        xanchor: "left",
        yanchor: "bottom",
      },
    });

    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  /* ==========================================================================
     3. DOCK TAB 1: GLS SPECTRUM VS RED NOISE NULL
     ========================================================================== */
  function renderGlsSpectrum(elId, analysis, opts) {
    const el = ensurePlotly(elId);
    if (!el) return;
    const sp = analysis && analysis.spectral ? analysis.spectral : null;
    const freqs = sp ? safeArr(sp.freqs_cpy) : [];
    const periods = sp ? safeArr(sp.periods_yr) : [];
    const zObs = sp ? safeArr(sp.z_obs_smooth) : [];
    const zMean = sp ? safeArr(sp.z_null_mean) : [];
    const zQ95 = sp ? safeArr(sp.z_null_q95) : [];
    const ratio = sp ? safeArr(sp.ratio_obs) : [];
    const power = sp ? safeArr(sp.power_obs) : [];

    if (!sp || (!freqs.length && !periods.length) || !zObs.some(isNum)) {
      renderFallback(elId, "Espectro GLS no disponible", "No se recibieron curvas espectrales válidas del motor.");
      return;
    }

    const xMode = (opts && opts.xAxisMode) || "period";
    const rows = [];
    const n = Math.max(freqs.length, periods.length, zObs.length);
    for (let i = 0; i < n; i += 1) {
      const f = isNum(freqs[i]) ? freqs[i] : isNum(periods[i]) && periods[i] > 0 ? 1 / periods[i] : null;
      const per = isNum(periods[i]) ? periods[i] : isNum(f) && f > 0 ? 1 / f : null;
      const xVal = xMode === "period" ? per : f;
      if (!isNum(xVal) || xVal <= 0) continue;
      rows.push({
        x: xVal,
        f,
        per,
        zObs: isNum(zObs[i]) ? zObs[i] : null,
        zMean: isNum(zMean[i]) ? zMean[i] : null,
        zQ95: isNum(zQ95[i]) ? zQ95[i] : null,
        ratio: isNum(ratio[i]) ? ratio[i] : null,
        power: isNum(power[i]) ? power[i] : null,
      });
    }
    rows.sort((a, b) => a.x - b.x);

    if (!rows.length) {
      renderFallback(elId, "Espectro GLS vacío", "Ninguna frecuencia válida en la banda evaluada.");
      return;
    }

    const xs = rows.map((r) => r.x);
    const traces = [];

    if (rows.some((r) => isNum(r.zMean))) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "Nulo rojo (media)",
        x: xs,
        y: rows.map((r) => r.zMean),
        line: { color: "#94a3b8", width: 1.5, dash: "dot" },
        hovertemplate: "<b>Nulo media</b>: %{y:.3f}<extra></extra>",
      });
    }

    if (rows.some((r) => isNum(r.zQ95))) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "Umbral Nulo Rojo q95",
        x: xs,
        y: rows.map((r) => r.zQ95),
        fill: traces.length ? "tonexty" : undefined,
        fillcolor: "rgba(245, 158, 11, 0.11)",
        line: { color: PALETTE.amber, width: 1.7, dash: "dash" },
        hovertemplate: "<b>Nulo q95</b>: %{y:.3f}<extra></extra>",
      });
    }

    traces.push({
      type: "scatter",
      mode: "lines",
      name: "Z(f) observado suavizado",
      x: xs,
      y: rows.map((r) => r.zObs),
      customdata: rows.map((r) => [
        isNum(r.per) ? r.per.toFixed(2) : "—",
        isNum(r.f) ? r.f.toFixed(4) : "—",
        isNum(r.ratio) ? r.ratio.toFixed(2) : "—",
      ]),
      line: { color: PALETTE.cyan, width: 2.5 },
      hovertemplate:
        "<b>Z(f) obs</b>: %{y:.3f}<br>Período: %{customdata[0]} yr<br>Frec: %{customdata[1]} cpy<br>Ratio vs nulo: %{customdata[2]}<extra></extra>",
    });

    const shapes = [];
    const annotations = [];
    const tGls = isNum(sp.peak_period_yr) ? sp.peak_period_yr : analysis.verdict?.gls_peak_period_yr;
    const fGls = isNum(sp.peak_freq_cpy) ? sp.peak_freq_cpy : isNum(tGls) && tGls > 0 ? 1 / tGls : null;
    const glsMark = xMode === "period" ? tGls : fGls;

    if (isNum(glsMark) && glsMark > 0) {
      shapes.push({
        type: "line",
        xref: "x",
        yref: "paper",
        x0: glsMark,
        x1: glsMark,
        y0: 0,
        y1: 1,
        line: { color: PALETTE.emerald, width: 1.8, dash: "dash" },
      });
      annotations.push({
        x: glsMark,
        y: 0.98,
        xref: "x",
        yref: "paper",
        text: `T_GLS = ${isNum(tGls) ? tGls.toFixed(1) + " yr" : "—"}`,
        showarrow: false,
        xanchor: "left",
        yanchor: "top",
        xshift: 4,
        font: { family: '"JetBrains Mono", monospace', size: 10.5, color: "#6ee7b7" },
        bgcolor: "rgba(15, 23, 42, 0.85)",
        bordercolor: "rgba(16, 185, 129, 0.5)",
        borderpad: 3,
      });
    }

    const tOde = analysis.verdict ? analysis.verdict.wsindy_linear_period_yr : null;
    const odeMark = isNum(tOde) && tOde > 0 ? (xMode === "period" ? tOde : 1 / tOde) : null;
    if (isNum(odeMark) && odeMark > 0) {
      shapes.push({
        type: "line",
        xref: "x",
        yref: "paper",
        x0: odeMark,
        x1: odeMark,
        y0: 0,
        y1: 1,
        line: { color: PALETTE.violet, width: 1.8, dash: "dot" },
      });
      annotations.push({
        x: odeMark,
        y: 0.84,
        xref: "x",
        yref: "paper",
        text: `T_ODE = ${tOde.toFixed(1)} yr`,
        showarrow: false,
        xanchor: "left",
        yanchor: "top",
        xshift: 4,
        font: { family: '"JetBrains Mono", monospace', size: 10.5, color: "#ddd6fe" },
        bgcolor: "rgba(15, 23, 42, 0.85)",
        bordercolor: "rgba(167, 139, 250, 0.5)",
        borderpad: 3,
      });
    }

    const layout = baseLayout({
      margin: { l: 58, r: 22, t: 36, b: 48 },
      xaxis: axisStyle(xMode === "period" ? "Período (años, escala log)" : "Frecuencia (ciclos / año)", {
        type: xMode === "period" ? "log" : "linear",
      }),
      yaxis: axisStyle("Potencia GLS suavizada Z(f)"),
      shapes,
      annotations,
      hovermode: "x unified",
    });

    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  /* ==========================================================================
     4. DOCK TAB 2: VELOCITY & 1-STEP ODE RESIDUALS (3 STACKED SUBPLOTS)
     ========================================================================== */
  function renderResidualsAndVelocity(elId, analysis) {
    const el = ensurePlotly(elId);
    if (!el) return;
    const ov = analysis && analysis.series_overlay ? analysis.series_overlay : null;
    if (!ov || !safeArr(ov.t_years).length) {
      renderFallback(elId, "Sin datos de residuos ni velocidad", "El motor no devolvió series de overlay para este tramo.");
      return;
    }

    const t = safeArr(ov.t_years);
    const x0Det = safeArr(ov.x0_detrended);
    const x0Smooth = safeArr(ov.x0_smooth);
    const odeT = safeArr(ov.ode_1step_t);
    const odeX0 = safeArr(ov.ode_1step_x0);
    const resX0 = safeArr(ov.ode_1step_residual_x0);
    const dx0 = safeArr(ov.dx0_dt);
    const dx1 = safeArr(ov.dx1_dt);

    const traces = [];

    // Row 1: Detrended vs Smooth vs 1-Step ODE
    traces.push({
      type: "scatter",
      mode: "lines+markers",
      name: "X₀ detrended",
      x: t,
      y: x0Det,
      xaxis: "x",
      yaxis: "y",
      line: { color: "rgba(148, 163, 184, 0.55)", width: 1.4 },
      marker: { size: 4, color: "#94a3b8" },
    });

    if (x0Smooth.some(isNum)) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "X₀ spline suavizado",
        x: t,
        y: x0Smooth,
        xaxis: "x",
        yaxis: "y",
        line: { color: PALETTE.cyan, width: 2.2 },
      });
    }

    if (odeT.length && odeX0.some(isNum)) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "Predicción 1-paso ODE",
        x: odeT,
        y: odeX0,
        xaxis: "x",
        yaxis: "y",
        line: { color: PALETTE.amber, width: 2.1, dash: "dash" },
      });
    }

    // Row 2: Velocity dX/dt
    if (dx0.some(isNum)) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "Velocidad dX₀/dt",
        x: t,
        y: dx0,
        xaxis: "x2",
        yaxis: "y2",
        line: { color: PALETTE.emerald, width: 2.0 },
      });
    }
    if (dx1.some(isNum)) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "Velocidad dX₁/dt",
        x: t,
        y: dx1,
        xaxis: "x2",
        yaxis: "y2",
        line: { color: PALETTE.violet, width: 1.5, dash: "dot" },
      });
    }

    // Row 3: 1-Step Residuals
    const resT = odeT.length === resX0.length ? odeT : t.slice(t.length - resX0.length);
    if (resX0.some(isNum)) {
      traces.push({
        type: "bar",
        name: "Residuo 1-paso",
        x: resT,
        y: resX0,
        xaxis: "x3",
        yaxis: "y3",
        marker: {
          color: resX0.map((v) => (isNum(v) && v >= 0 ? "rgba(56, 189, 248, 0.72)" : "rgba(244, 63, 94, 0.72)")),
        },
      });
    }

    const layout = baseLayout({
      margin: { l: 60, r: 22, t: 36, b: 42 },
      grid: { rows: 3, columns: 1, pattern: "independent", roworder: "top to bottom" },
      xaxis: axisStyle(null, { matches: "x3", showticklabels: false }),
      xaxis2: axisStyle(null, { matches: "x3", showticklabels: false }),
      xaxis3: axisStyle("Año"),
      yaxis: axisStyle("Estado detrended", { domain: [0.58, 1.0] }),
      yaxis2: axisStyle("Velocidad dX/dt", { domain: [0.28, 0.52] }),
      yaxis3: axisStyle("Residuo ODE", { domain: [0.0, 0.22] }),
      hovermode: "x unified",
      bargap: 0.2,
    });

    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  /* ==========================================================================
     5. DOCK TAB 3: WWZ MORLET SPECTROGRAM
     ========================================================================== */
  function renderWwzSpectrogram(elId, analysis) {
    const el = ensurePlotly(elId);
    if (!el) return;
    const wwz = analysis && analysis.spectral ? analysis.spectral.wwz : null;
    if (!wwz || !wwz.available) {
      renderFallback(
        elId,
        "Espectrograma WWZ Morlet no calculado",
        "Activa 'Calcular WWZ Morlet' en Paso 3 o verifica que el tramo seleccionado tenga suficientes observaciones."
      );
      return;
    }

    const tau = safeArr(wwz.tau_years);
    const periods = safeArr(wwz.periods_yr);
    let zMat = safeArr(wwz.z_matrix);

    if (!tau.length || !periods.length || !zMat.length) {
      renderFallback(elId, "Matriz WWZ vacía", "El cálculo WWZ no produjo celdas válidas para este tramo.");
      return;
    }

    // Ensure zMat has shape [periods.length][tau.length]
    if (
      zMat.length === tau.length &&
      Array.isArray(zMat[0]) &&
      zMat[0].length === periods.length &&
      tau.length !== periods.length
    ) {
      const transposed = [];
      for (let r = 0; r < periods.length; r += 1) {
        const row = [];
        for (let c = 0; c < tau.length; c += 1) {
          row.push(zMat[c][r]);
        }
        transposed.push(row);
      }
      zMat = transposed;
    }

    const traces = [
      {
        type: "heatmap",
        x: tau,
        y: periods,
        z: zMat,
        colorscale: [
          [0.0, "#090f1a"],
          [0.25, "#172554"],
          [0.5, "#0284c7"],
          [0.75, "#f59e0b"],
          [1.0, "#fef3c7"],
        ],
        colorbar: {
          title: { text: "WWZ", font: { size: 10.5, color: PALETTE.muted } },
          thickness: 12,
          tickfont: { family: '"JetBrains Mono", monospace', size: 10, color: PALETTE.muted },
        },
        hovertemplate: "Año: %{x:.1f}<br>Período: %{y:.2f} yr<br>WWZ: %{z:.2f}<extra></extra>",
      },
    ];

    const ridge = safeArr(wwz.ridge_period_yr);
    if (ridge.length === tau.length && ridge.some(isNum)) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "Cresta de período dominante",
        x: tau,
        y: ridge,
        line: { color: "#f8fafc", width: 2.2 },
        hovertemplate: "<b>Cresta dominante</b><br>Año: %{x:.1f}<br>Período: %{y:.2f} yr<extra></extra>",
      });
    }

    const allPosPeriods = periods.every((p) => isNum(p) && p > 0);
    const layout = baseLayout({
      margin: { l: 60, r: 54, t: 32, b: 46 },
      xaxis: axisStyle("Tiempo τ (año)"),
      yaxis: axisStyle("Período (años)", {
        type: allPosPeriods ? "log" : "linear",
      }),
    });

    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  /* ==========================================================================
     6. DOCK TAB 4: H1c HORSESHOE CURVATURE
     ========================================================================== */
  function renderHorseshoe(elId, analysis) {
    const el = ensurePlotly(elId);
    if (!el) return;
    const hs = analysis && analysis.horseshoe ? analysis.horseshoe : null;
    if (!hs || !hs.evaluated) {
      renderFallback(
        elId,
        "Curvatura Herradura H1c no evaluada",
        "Requiere un plano ideología–polarización compatible y tener activada la opción 'Evaluar Herradura H1c'."
      );
      return;
    }

    const iNorm = safeArr(hs.i_norm);
    const pNorm = safeArr(hs.p_norm);
    const tYears = safeArr(hs.t_years);
    const curveI = safeArr(hs.curve_i);
    const curveP = safeArr(hs.curve_p);

    if (!iNorm.some(isNum) || !pNorm.some(isNum)) {
      renderFallback(elId, "Sin observaciones válidas para H1c", "No hay suficientes pares (I_norm, P_norm) finitos.");
      return;
    }

    const traces = [
      {
        type: "scatter",
        mode: "markers",
        name: "Observaciones (I, P)",
        x: iNorm,
        y: pNorm,
        customdata: tYears,
        marker: {
          size: 7.5,
          color: tYears.length === iNorm.length ? tYears : PALETTE.cyan,
          colorscale: "Plasma",
          showscale: tYears.length === iNorm.length,
          colorbar: {
            title: { text: "Año", font: { size: 10.5, color: PALETTE.muted } },
            thickness: 11,
            tickfont: { family: '"JetBrains Mono", monospace', size: 10, color: PALETTE.muted },
          },
          line: { color: "rgba(11, 16, 24, 0.65)", width: 0.8 },
        },
        hovertemplate: "<b>Año %{customdata:.1f}</b><br>I_norm: %{x:.3f}<br>P_norm: %{y:.3f}<extra></extra>",
      },
    ];

    if (curveI.length && curveP.length && curveI.some(isNum)) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "Ajuste cuadrático P(I)",
        x: curveI,
        y: curveP,
        line: { color: PALETTE.amber, width: 2.6 },
        hovertemplate: "<b>Parábola H1c</b><br>I: %{x:.3f}<br>P̂: %{y:.3f}<extra></extra>",
      });
    }

    const shapes = [];
    const annotations = [];
    if (isNum(hs.vertex_ic)) {
      shapes.push({
        type: "line",
        xref: "x",
        yref: "paper",
        x0: hs.vertex_ic,
        x1: hs.vertex_ic,
        y0: 0,
        y1: 1,
        line: { color: PALETTE.emerald, width: 1.8, dash: "dash" },
      });
      annotations.push({
        x: hs.vertex_ic,
        y: 0.98,
        xref: "x",
        yref: "paper",
        text: `Vértice I* = ${hs.vertex_ic.toFixed(3)}`,
        showarrow: false,
        xanchor: "left",
        yanchor: "top",
        xshift: 5,
        font: { family: '"JetBrains Mono", monospace', size: 10.5, color: "#6ee7b7" },
        bgcolor: "rgba(15, 23, 42, 0.85)",
        bordercolor: "rgba(16, 185, 129, 0.5)",
        borderpad: 3,
      });
    }

    const layout = baseLayout({
      margin: { l: 58, r: 54, t: 36, b: 48 },
      xaxis: axisStyle("Ideología normalizada (I_norm)"),
      yaxis: axisStyle("Polarización normalizada (P_norm)"),
      shapes,
      annotations,
    });

    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  /* ==========================================================================
     7. FISICA B: 4 VISUALIZACIONES SANDBOX + ORACULOS
     ========================================================================== */

  function renderPhysicsBMarporForcing(elId, mp) {
    const el = ensurePlotly(elId);
    if (!el) return;
    if (!mp || !Array.isArray(mp.t_elec) || !mp.t_elec.length) {
      renderFallback(elId, "Sin datos MARPOR", "No hay elecciones MARPOR disponibles para este objetivo.");
      return;
    }

    const traces = [
      {
        type: "scatter",
        mode: "lines+markers",
        name: "R_cab crudo (MARPOR)",
        x: mp.t_elec,
        y: mp.r_cab_raw,
        line: { color: PALETTE.amber, width: 1.8, dash: "dot" },
        marker: { size: 6, color: PALETTE.amber, symbol: "circle-open" },
        hovertemplate: "Año %{x:.1f}<br>R_cab crudo: %{y:+.2f}<extra></extra>",
      },
      {
        type: "scatter",
        mode: "lines",
        name: "R_parl (Centro Parlamentario)",
        x: mp.t_elec,
        y: mp.r_parl,
        line: { color: PALETTE.muted, width: 1.5, dash: "dash" },
        hovertemplate: "Año %{x:.1f}<br>R_parl: %{y:+.2f}<extra></extra>",
      },
      {
        type: "scatter",
        mode: "lines+markers",
        name: "ΔR = R_cab − R_parl (Centrado)",
        x: mp.t_elec,
        y: mp.delta_r_centered,
        line: { color: PALETTE.cyan, width: 2.6, shape: "hv" },
        marker: { size: 7, color: PALETTE.cyan },
        hovertemplate: "Año %{x:.1f}<br>ΔR centrado: %{y:+.2f}<extra></extra>",
      },
    ];

    const corr = safeArr(mp.sign_corrections);
    if (corr.length > 0) {
      traces.push({
        type: "scatter",
        mode: "markers",
        name: "Signo corregido (crudo ≠ centrado)",
        x: corr.map((c) => c.year),
        y: corr.map((c) => c.delta_r_centered),
        marker: { size: 11, color: PALETTE.emerald, symbol: "diamond", line: { color: "#0f172a", width: 1.5 } },
        hovertemplate: "Corrección %{x:.1f}<br>ΔR centrado: %{y:+.2f}<extra></extra>",
      });
    }

    const layout = baseLayout({
      margin: { l: 54, r: 18, t: 34, b: 42 },
      xaxis: axisStyle("Año electoral"),
      yaxis: axisStyle("RILE (Izq < 0 | Der > 0)"),
      shapes: [
        {
          type: "line",
          xref: "paper",
          yref: "y",
          x0: 0,
          x1: 1,
          y0: 0,
          y1: 0,
          line: { color: "#475569", width: 1.3, dash: "solid" },
        },
      ],
    });
    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  function renderPhysicsBWithinTermWear(elId, wear, mode) {
    const el = ensurePlotly(elId);
    if (!el) return;
    if (!wear || !wear.available) {
      renderFallback(
        elId,
        "Sin serie trimestral de aprobación",
        (wear && wear.note) || "Este país no dispone de serie trimestral de aprobación en la bóveda."
      );
      return;
    }

    const activeMode = mode === "hooke" ? "hooke" : "trajectories";
    if (activeMode === "trajectories") {
      const trajs = safeArr(wear.trajectories);
      if (!trajs.length) {
        renderFallback(elId, "Sin mandatos válidos", "No hay suficientes pares intralegislatura.");
        return;
      }
      const traces = trajs.map((tr, idx) => {
        const col = PALETTE.seriesColors[idx % PALETTE.seriesColors.length];
        return {
          type: "scatter",
          mode: "lines+markers",
          name: tr.label,
          x: tr.dt_from_start_yr,
          y: tr.approval_centered_start,
          line: { color: col, width: 2.0 },
          marker: { size: 4.5, color: col },
          hovertemplate: `${tr.label}<br>Δt: %{x:.2f}a<br>ΔAprobación: %{y:+.2f} pts<br>Pendiente: ${tr.wear_rate_per_yr >= 0 ? "+" : ""}${tr.wear_rate_per_yr.toFixed(2)} pts/a<br>|u_rel|: ${tr.abs_u_rel.toFixed(2)}<extra></extra>`,
        };
      });

      const layout = baseLayout({
        margin: { l: 54, r: 18, t: 30, b: 42 },
        xaxis: axisStyle("Años transcurridos dentro del mandato (cero saltos electorales)"),
        yaxis: axisStyle("Cambio de aprobación desde inicio del mandato (pts)"),
        showlegend: trajs.length <= 12,
        shapes: [
          {
            type: "line",
            xref: "paper",
            yref: "y",
            x0: 0,
            x1: 1,
            y0: 0,
            y1: 0,
            line: { color: "#475569", width: 1.2, dash: "dot" },
          },
        ],
      });
      global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
      return;
    }

    // Mode === "hooke": scatter (-wear_rate) vs |u_rel| + OLS line
    const hs = wear.hooke_scatter || {};
    const ux = safeArr(hs.abs_u_rel);
    const wy = safeArr(hs.neg_wear_rate);
    const lbls = safeArr(hs.labels);
    const eras = safeArr(hs.era_post1996);
    if (!ux.length) {
      renderFallback(elId, "Sin dispersión Hooke", "No hay suficientes mandatos con |u_rel|.");
      return;
    }

    const traces = [
      {
        type: "scatter",
        mode: "markers+text",
        name: "Mandatos (pre vs post-1996)",
        x: ux,
        y: wy,
        text: lbls.map((s) => String(s).split(" ")[0]),
        textposition: "top center",
        textfont: { size: 9.5, color: PALETTE.muted },
        marker: {
          size: 10,
          color: eras.map((e) => (e ? PALETTE.amber : PALETTE.cyan)),
          line: { color: "#0f172a", width: 1.2 },
        },
        customdata: lbls,
        hovertemplate: "%{customdata}<br>|u_rel|: %{x:.3f}<br>Tasa desgaste (-w): %{y:+.2f} pts/a<extra></extra>",
      },
    ];
    if (safeArr(hs.fit_line_x).length === 2 && safeArr(hs.fit_line_y).length === 2) {
      traces.push({
        type: "scatter",
        mode: "lines",
        name: "Pendiente Hooke (θ₂)",
        x: hs.fit_line_x,
        y: hs.fit_line_y,
        line: { color: PALETTE.emerald, width: 2.4, dash: "solid" },
      });
    }

    const layout = baseLayout({
      margin: { l: 56, r: 18, t: 34, b: 44 },
      xaxis: axisStyle("Intensidad ideológica centrada |u_rel| = |tanh(ΔR/12)|"),
      yaxis: axisStyle("Desgaste intralegislatura −wear (pts/año, >0 = caída)"),
      shapes: [
        {
          type: "line",
          xref: "paper",
          yref: "y",
          x0: 0,
          x1: 1,
          y0: 0,
          y1: 0,
          line: { color: "#475569", width: 1.2, dash: "dot" },
        },
      ],
    });
    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  function renderPhysicsBHazardAndVote(elId, haz, votes, mode) {
    const el = ensurePlotly(elId);
    if (!el) return;
    const activeMode = mode === "votes" ? "votes" : "hazard";

    if (activeMode === "hazard") {
      if (!haz || haz.status !== "OK") {
        renderFallback(elId, "Hazard no disponible", "Transiciones electorales insuficientes.");
        return;
      }
      const bins = safeArr(haz.bins).filter((b) => b.n_transitions > 0 && isNum(b.empirical_prob));
      const traces = [];

      // Banda IC 95% nulo Markov
      const bandBins = bins.filter((b) => isNum(b.markov_ci95_lo) && isNum(b.markov_ci95_hi));
      if (bandBins.length >= 2) {
        traces.push({
          type: "scatter",
          mode: "lines",
          x: bandBins.map((b) => b.mid_yr).concat(bandBins.map((b) => b.mid_yr).reverse()),
          y: bandBins.map((b) => b.markov_ci95_hi).concat(bandBins.map((b) => b.markov_ci95_lo).reverse()),
          fill: "toself",
          fillcolor: "rgba(148, 163, 184, 0.16)",
          line: { color: "transparent" },
          name: "IC 95% Nulo Markov (k=1)",
          hoverinfo: "skip",
        });
      }

      traces.push({
        type: "scatter",
        mode: "lines",
        name: `Nulo Markov plano (p₀=${haz.empirical_turnover_rate.toFixed(2)})`,
        x: safeArr(haz.smooth_d_yr),
        y: safeArr(haz.smooth_markov_prob),
        line: { color: PALETTE.muted, width: 2.0, dash: "dash" },
      });

      traces.push({
        type: "scatter",
        mode: "lines",
        name: `Ajuste Weibull (k=${haz.k_weibull_hat.toFixed(2)})`,
        x: safeArr(haz.smooth_d_yr),
        y: safeArr(haz.smooth_weibull_prob),
        line: { color: PALETTE.cyan, width: 2.5 },
      });

      traces.push({
        type: "scatter",
        mode: "markers+text",
        name: "Alternancia empírica por bin",
        x: bins.map((b) => b.mid_yr),
        y: bins.map((b) => b.empirical_prob),
        text: bins.map((b) => `${b.n_flips}/${b.n_transitions}`),
        textposition: "top center",
        textfont: { size: 10, color: "#f8fafc" },
        marker: { size: 11, color: PALETTE.emerald, line: { color: "#0f172a", width: 1.5 } },
        customdata: bins.map((b) => b.label),
        hovertemplate: "Bin %{customdata}<br>P(alternancia): %{y:.2f}<br>Flips: %{text}<extra></extra>",
      });

      const layout = baseLayout({
        margin: { l: 54, r: 18, t: 34, b: 44 },
        xaxis: axisStyle("Duración acumulada del bloque antes de la elección (años)"),
        yaxis: axisStyle("Probabilidad de alternancia P(flip)", { range: [-0.04, 1.08] }),
      });
      global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
      return;
    }

    // Mode === "votes": Delta V_inc vs pre_tenure & |E_4|
    const pts = (votes && votes.points) || {};
    const tx = safeArr(pts.pre_tenure_yr);
    const dy = safeArr(pts.delta_v_inc);
    const e4 = safeArr(pts.pre_abs_e4);
    const yrs = safeArr(pts.t_elec);
    if (!tx.length) {
      renderFallback(elId, "Sin serie ΔV_inc", "No hay suficientes elecciones con cambio de voto incumbente.");
      return;
    }
    const traces = [
      {
        type: "scatter",
        mode: "markers",
        name: "Elección (color = |E₄|)",
        x: tx,
        y: dy,
        marker: {
          size: 10,
          color: e4,
          colorscale: "Viridis",
          showscale: true,
          colorbar: { title: "|E₄|", thickness: 11, len: 0.75, tickfont: { size: 9.5, color: PALETTE.muted } },
          line: { color: "#0f172a", width: 1.2 },
        },
        customdata: yrs,
        hovertemplate: "Elección %{customdata:.1f}<br>Duración previa: %{x:.1f}a<br>ΔV_inc: %{y:+.2f} pp<extra></extra>",
      },
    ];
    if (tx.length >= 4) {
      const n = tx.length;
      const mx = tx.reduce((a, b) => a + b, 0) / n;
      const my = dy.reduce((a, b) => a + b, 0) / n;
      let num = 0;
      let den = 0;
      for (let i = 0; i < n; i += 1) {
        num += (tx[i] - mx) * (dy[i] - my);
        den += (tx[i] - mx) * (tx[i] - mx);
      }
      if (den > 1e-6) {
        const sl = num / den;
        const ic = my - sl * mx;
        const x0 = Math.min.apply(null, tx);
        const x1 = Math.max.apply(null, tx);
        traces.push({
          type: "scatter",
          mode: "lines",
          name: "Tendencia lineal ΔV_inc",
          x: [x0, x1],
          y: [ic + sl * x0, ic + sl * x1],
          line: { color: PALETTE.rose, width: 2.2 },
        });
      }
    }

    const layout = baseLayout({
      margin: { l: 54, r: 54, t: 34, b: 44 },
      xaxis: axisStyle("Duración pre-elección del bloque gobernante (años)"),
      yaxis: axisStyle("Cambio de voto incumbente ΔV_inc (pp)"),
      shapes: [
        {
          type: "line",
          xref: "paper",
          yref: "y",
          x0: 0,
          x1: 1,
          y0: 0,
          y1: 0,
          line: { color: "#475569", width: 1.2, dash: "dot" },
        },
      ],
    });
    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  function renderPhysicsBPrePost1996(elId, prePost, mode) {
    const el = ensurePlotly(elId);
    if (!el) return;
    if (!prePost) {
      renderFallback(elId, "Contraste no disponible", "Sin episodios para contraste pre/post-1996.");
      return;
    }

    const activeMode = mode === "bars" ? "bars" : "km";
    if (activeMode === "km") {
      const kmPre = prePost.kaplan_meier_pre1996 || { t_yr: [], survival: [] };
      const kmPost = prePost.kaplan_meier_post1996 || { t_yr: [], survival: [] };
      const traces = [
        {
          type: "scatter",
          mode: "lines",
          name: `Pre-1996 (n=${prePost.n_pre1996}, cens=${(prePost.censored_frac_pre1996 * 100).toFixed(0)}%)`,
          x: safeArr(kmPre.t_yr),
          y: safeArr(kmPre.survival),
          line: { color: PALETTE.cyan, width: 2.6, shape: "hv" },
          hovertemplate: "Pre-1996 · t=%{x:.2f}a<br>S(t)=%{y:.3f}<extra></extra>",
        },
        {
          type: "scatter",
          mode: "lines",
          name: `Post-1996 (n=${prePost.n_post1996}, cens=${(prePost.censored_frac_post1996 * 100).toFixed(0)}%)`,
          x: safeArr(kmPost.t_yr),
          y: safeArr(kmPost.survival),
          line: { color: PALETTE.amber, width: 2.6, shape: "hv" },
          hovertemplate: "Post-1996 · t=%{x:.2f}a<br>S(t)=%{y:.3f}<extra></extra>",
        },
      ];
      const layout = baseLayout({
        margin: { l: 54, r: 18, t: 34, b: 44 },
        xaxis: axisStyle("Duración del gabinete / mandato (años)"),
        yaxis: axisStyle("Supervivencia Kaplan-Meier S(t)", { range: [-0.03, 1.05] }),
      });
      global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
      return;
    }

    const bars = prePost.era_comparison_bars || {};
    const metrics = safeArr(bars.metrics);
    const vPre = safeArr(bars.pre1996);
    const vPost = safeArr(bars.post1996);
    const traces = [
      {
        type: "bar",
        name: "Pre-1996",
        x: metrics,
        y: vPre,
        marker: { color: PALETTE.cyan },
      },
      {
        type: "bar",
        name: "Post-1996",
        x: metrics,
        y: vPost,
        marker: { color: PALETTE.amber },
      },
    ];
    const layout = baseLayout({
      barmode: "group",
      margin: { l: 52, r: 18, t: 34, b: 56 },
      xaxis: axisStyle(""),
      yaxis: axisStyle("Valor (unidades de cada métrica)"),
    });
    global.Plotly.react(el, traces, layout, PLOTLY_CONFIG);
  }

  function resizeAllVisible() {
    if (!global.Plotly || !global.Plotly.Plots) return;
    const ids = [
      "chart-timeseries",
      "chart-phase",
      "chart-gls",
      "chart-residuals",
      "chart-wwz",
      "chart-horseshoe",
      "chart-pb-marpor",
      "chart-pb-wear",
      "chart-pb-hazard",
      "chart-pb-era",
    ];
    for (let i = 0; i < ids.length; i += 1) {
      const el = document.getElementById(ids[i]);
      if (el && el.offsetParent !== null && el.data) {
        try {
          global.Plotly.Plots.resize(el);
        } catch (_) {
          // ignore resize on empty plot
        }
      }
    }
  }

  global.PoliTopusCharts = {
    renderTimeSeries,
    renderPhasePortrait,
    renderGlsSpectrum,
    renderResidualsAndVelocity,
    renderWwzSpectrogram,
    renderHorseshoe,
    renderPhysicsBMarporForcing,
    renderPhysicsBWithinTermWear,
    renderPhysicsBHazardAndVote,
    renderPhysicsBPrePost1996,
    renderFallback,
    resizeAllVisible,
  };
})(window);
