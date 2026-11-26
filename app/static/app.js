/* ============================================================================
   PoliTopus Studio · Controller, State, API Client, KaTeX & Exporters
   Conforms strictly to app/API_CONTRACT.md (v1.0)
   ============================================================================ */

(function () {
  "use strict";

  const DERIVED_AXIS_VALUE = "__DERIVED_DX__";

  const CANONICAL_OVERRIDES = Object.freeze({
    use_raw_instead_of_unbounded: false,
    custom_channels: null,
    pair_mode: null,
    noise_regime: "GSJS",
    spline_lambda_scale: 1.0,
    wsindy_min_nobs: 28,
    wsindy_n_test_funcs: 28,
    wsindy_support_frac: 0.16,
    wsindy_stlsq_thresholds: [0.05, 0.14, 0.28],
    gls_min_cycles_in_span: 1.75,
    gls_nyquist_factor: 0.55,
    compute_wwz: true,
    run_exploratory_extremes: true,
  });

  const GROUP_LABELS = {
    USA_OPTIMAS: "USA Óptimas",
    GLOBAL_TRIMESTRALES_OPTIMAS: "Globales Trimestrales",
    HALLAZGOS_CLAVE_STAGE2: "Hallazgos Clave Stage 2",
  };

  const CLOCK_LABELS = {
    quarterly: "Trimestral",
    biennial: "Bienal",
    annual: "Anual",
    electoral: "Electoral",
  };

  const state = {
    catalog: null,
    sourceTab: "presets",
    activePresetId: null,
    series: null,
    oracleParams: {
      oracle_id: "P1_DAMPED",
      r_cycles: 3.2,
      zeta: 0.08,
      n_obs: 120,
      span_yr: 60.0,
      seed: 20261120,
      regime: "GSJS_OPT",
    },
    window: {
      tStart: 1945.0,
      tEnd: 2025.0,
    },
    zoomPending: null,
    visualOpts: {
      showSE: true,
      showCabinets: true,
      showPelt: true,
      zScore: false,
      showSpline: true,
      showOde1Step: true,
    },
    phaseOpts: {
      showVectorField: true,
      showConic: true,
      showRaw: true,
      showArrows: true,
    },
    glsAxisMode: "period",
    activeDockTab: "gls",
    surrogateSpeed: "canonical",
    overrides: cloneCanonicalOverrides(),
    defaultChannels: ["", DERIVED_AXIS_VALUE],
    selectedChannels: ["", DERIVED_AXIS_VALUE],
    analysis: null,
    lastAnalyzeRequest: null,
    previewCandidateIdx: null,
    isAnalyzing: false,
    isLoadingSeries: false,
    workspaceTab: "diagnostic",
    physicsB: {
      catalog: null,
      activeTarget: "ESP",
      data: null,
      wearMode: "trajectories",
      hazMode: "hazard",
      eraMode: "km",
      seed: 20261130,
      isLoading: false,
      reqSeq: 0,
    },
  };

  function cloneCanonicalOverrides() {
    return {
      use_raw_instead_of_unbounded: CANONICAL_OVERRIDES.use_raw_instead_of_unbounded,
      custom_channels: null,
      pair_mode: CANONICAL_OVERRIDES.pair_mode,
      noise_regime: CANONICAL_OVERRIDES.noise_regime,
      spline_lambda_scale: CANONICAL_OVERRIDES.spline_lambda_scale,
      wsindy_min_nobs: CANONICAL_OVERRIDES.wsindy_min_nobs,
      wsindy_n_test_funcs: CANONICAL_OVERRIDES.wsindy_n_test_funcs,
      wsindy_support_frac: CANONICAL_OVERRIDES.wsindy_support_frac,
      wsindy_stlsq_thresholds: [...CANONICAL_OVERRIDES.wsindy_stlsq_thresholds],
      gls_min_cycles_in_span: CANONICAL_OVERRIDES.gls_min_cycles_in_span,
      gls_nyquist_factor: CANONICAL_OVERRIDES.gls_nyquist_factor,
      compute_wwz: CANONICAL_OVERRIDES.compute_wwz,
      run_exploratory_extremes: CANONICAL_OVERRIDES.run_exploratory_extremes,
    };
  }

  /* ==========================================================================
     UTILITIES & FORMATTERS
     ========================================================================== */

  function $(id) {
    return document.getElementById(id);
  }

  function isNum(v) {
    return typeof v === "number" && Number.isFinite(v);
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(v, digits) {
    if (!isNum(v)) return "—";
    const d = typeof digits === "number" ? digits : 3;
    return v.toFixed(d);
  }

  function fmtPVal(v) {
    if (!isNum(v)) return "—";
    if (v < 0.001) return "< 0.001";
    return v.toFixed(4);
  }

  function fmtPct(v, digits) {
    if (!isNum(v)) return "—";
    return `${(v * 100).toFixed(typeof digits === "number" ? digits : 1)}%`;
  }

  function fmtYear(v) {
    if (!isNum(v)) return "—";
    return Number.isInteger(v) ? String(v) : v.toFixed(2);
  }

  function showToast(msg, kind) {
    const container = $("toast-container");
    if (!container) return;
    const el = document.createElement("div");
    el.className = `toast ${kind ? "toast-" + kind : ""}`;
    el.textContent = msg;
    container.appendChild(el);
    window.setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      window.setTimeout(() => el.remove(), 260);
    }, 3800);
  }

  function setGlobalAlert(msg, isWarn) {
    const box = $("global-alert");
    if (!box) return;
    if (!msg) {
      box.classList.add("hidden");
      box.innerHTML = "";
      return;
    }
    box.className = `global-alert${isWarn ? " warn" : ""}`;
    box.innerHTML = `<span>${escapeHtml(msg)}</span><button class="btn btn-ghost btn-xs" type="button" id="btn-close-alert">Cerrar</button>`;
    const closeBtn = $("btn-close-alert");
    if (closeBtn) closeBtn.addEventListener("click", () => setGlobalAlert(null));
  }

  function parseThresholds(text) {
    const parts = String(text || "")
      .split(/[,;\s]+/)
      .map((s) => Number(s.trim()))
      .filter((v) => Number.isFinite(v) && v > 0);
    if (!parts.length) return [...CANONICAL_OVERRIDES.wsindy_stlsq_thresholds];
    return Array.from(new Set(parts)).sort((a, b) => a - b);
  }

  function arraysEqualNum(a, b) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
    for (let i = 0; i < a.length; i += 1) {
      if (Math.abs(a[i] - b[i]) > 1e-6) return false;
    }
    return true;
  }

  /* ==========================================================================
     API CLIENT
     ========================================================================== */

  async function apiFetchJson(url, options) {
    const resp = await fetch(url, options);
    let data = null;
    const text = await resp.text();
    try {
      data = text ? JSON.parse(text) : null;
    } catch (_) {
      data = { error: text || `Respuesta no JSON (HTTP ${resp.status})` };
    }
    if (!resp.ok) {
      const errMsg =
        (data && (data.error || data.detail || data.message)) ||
        `Error HTTP ${resp.status} al consultar ${url}`;
      const err = new Error(errMsg);
      err.status = resp.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  /* ==========================================================================
     LIVE MODE DETECTION & MODE BADGE
     ========================================================================== */

  function isCustomChannelsActive() {
    if (!state.series) return false;
    return (
      state.selectedChannels[0] !== state.defaultChannels[0] ||
      state.selectedChannels[1] !== state.defaultChannels[1]
    );
  }

  function getActiveCustomChannelsPayload() {
    if (!isCustomChannelsActive()) return null;
    const ch0 = state.selectedChannels[0];
    const ch1 = state.selectedChannels[1];
    if (!ch0) return null;
    if (!ch1 || ch1 === DERIVED_AXIS_VALUE) return [ch0];
    return [ch0, ch1];
  }

  function getModifiedKnobsList() {
    const mods = [];
    const ov = state.overrides;
    if (state.surrogateSpeed !== "canonical") mods.push("surrogate_speed=fast");
    if (ov.use_raw_instead_of_unbounded) mods.push("use_raw_instead_of_unbounded");
    if (isCustomChannelsActive()) mods.push("custom_channels");
    if (ov.pair_mode) mods.push(`pair_mode=${ov.pair_mode}`);
    if (ov.noise_regime !== CANONICAL_OVERRIDES.noise_regime) mods.push(`noise_regime=${ov.noise_regime}`);
    if (Math.abs(ov.spline_lambda_scale - CANONICAL_OVERRIDES.spline_lambda_scale) > 1e-6) {
      mods.push(`spline_lambda_scale=${ov.spline_lambda_scale}`);
    }
    if (ov.wsindy_min_nobs !== CANONICAL_OVERRIDES.wsindy_min_nobs) mods.push(`wsindy_min_nobs=${ov.wsindy_min_nobs}`);
    if (ov.wsindy_n_test_funcs !== CANONICAL_OVERRIDES.wsindy_n_test_funcs) {
      mods.push(`wsindy_n_test_funcs=${ov.wsindy_n_test_funcs}`);
    }
    if (Math.abs(ov.wsindy_support_frac - CANONICAL_OVERRIDES.wsindy_support_frac) > 1e-6) {
      mods.push(`wsindy_support_frac=${ov.wsindy_support_frac}`);
    }
    if (!arraysEqualNum(ov.wsindy_stlsq_thresholds, CANONICAL_OVERRIDES.wsindy_stlsq_thresholds)) {
      mods.push("wsindy_stlsq_thresholds");
    }
    if (Math.abs(ov.gls_min_cycles_in_span - CANONICAL_OVERRIDES.gls_min_cycles_in_span) > 1e-6) {
      mods.push(`gls_min_cycles_in_span=${ov.gls_min_cycles_in_span}`);
    }
    if (Math.abs(ov.gls_nyquist_factor - CANONICAL_OVERRIDES.gls_nyquist_factor) > 1e-6) {
      mods.push(`gls_nyquist_factor=${ov.gls_nyquist_factor}`);
    }
    if (ov.compute_wwz !== CANONICAL_OVERRIDES.compute_wwz) mods.push("compute_wwz=false");
    if (ov.run_exploratory_extremes !== CANONICAL_OVERRIDES.run_exploratory_extremes) {
      mods.push("run_exploratory_extremes=false");
    }
    return mods;
  }

  function isWindowCropped() {
    if (!state.series) return false;
    return (
      Math.abs(state.window.tStart - state.series.t_min) > 1e-4 ||
      Math.abs(state.window.tEnd - state.series.t_max) > 1e-4
    );
  }

  function updateModeBadge(serverBadge) {
    const badgeEl = $("mode-badge");
    const textEl = $("mode-badge-text");
    const dirtyBadge = $("tuning-dirty-badge");
    if (!badgeEl || !textEl) return;

    const mods = getModifiedKnobsList();
    if (dirtyBadge) {
      if (mods.length > 0) {
        dirtyBadge.classList.remove("hidden");
        dirtyBadge.textContent = `${mods.length} ajuste${mods.length > 1 ? "s" : ""}`;
      } else {
        dirtyBadge.classList.add("hidden");
      }
    }

    let mode = serverBadge || null;
    if (!mode) {
      if (mods.length > 0) mode = "MODO_AJUSTE";
      else if (isWindowCropped()) mode = "CANONICO_RECORTADO";
      else mode = "CANONICO_EXACTO";
    }

    badgeEl.classList.remove("mode-canonical", "mode-cropped", "mode-tuning");
    if (mode === "MODO_AJUSTE") {
      badgeEl.classList.add("mode-tuning");
      textEl.textContent = "MODO AJUSTE (NO CANÓNICO)";
    } else if (mode === "CANONICO_RECORTADO") {
      badgeEl.classList.add("mode-cropped");
      textEl.textContent = "CANÓNICO RECORTADO";
    } else {
      badgeEl.classList.add("mode-canonical");
      textEl.textContent = "CANÓNICO EXACTO";
    }
  }

  /* ==========================================================================
     CATALOG & SELECTOR RENDERING (PASO 1)
     ========================================================================== */

  function renderPresets(filterText) {
    const container = $("presets-container");
    if (!container || !state.catalog) return;
    const presets = Array.isArray(state.catalog.presets) ? state.catalog.presets : [];
    const q = (filterText || "").trim().toLowerCase();

    const filtered = presets.filter((p) => {
      if (!q) return true;
      const hay = `${p.title || ""} ${p.tensor_id || ""} ${p.country_iso3 || ""} ${p.badge || ""} ${p.why || ""} ${p.family || ""}`.toLowerCase();
      return hay.includes(q);
    });

    if (!filtered.length) {
      container.innerHTML = `<div class="skeleton-loader">Ningún preset coincide con "${escapeHtml(filterText)}".</div>`;
      return;
    }

    const grouped = new Map();
    const preferredOrder = ["USA_OPTIMAS", "GLOBAL_TRIMESTRALES_OPTIMAS", "HALLAZGOS_CLAVE_STAGE2"];
    preferredOrder.forEach((g) => grouped.set(g, []));

    filtered.forEach((p) => {
      const grp = p.group || "OTRAS";
      if (!grouped.has(grp)) grouped.set(grp, []);
      grouped.get(grp).push(p);
    });

    const htmlParts = [];
    grouped.forEach((items, grp) => {
      if (!items.length) return;
      const grpTitle = GROUP_LABELS[grp] || grp.replace(/_/g, " ");
      htmlParts.push(`<div class="preset-group"><div class="preset-group-title">${escapeHtml(grpTitle)}</div><div class="preset-group-list">`);
      items.forEach((p) => {
        const isActive =
          state.series && state.series.kind === "canonical" && state.series.tensor_id === p.tensor_id;
        const causalClass = (p.causal_class || "").toUpperCase();
        const causalBadgeClass = causalClass === "A" ? "badge-emerald" : "badge-violet";
        const yearsTxt =
          isNum(p.year_start) && isNum(p.year_end) ? `${p.year_start}–${p.year_end}` : "";
        htmlParts.push(`
          <button type="button" class="preset-card${isActive ? " active" : ""}" data-preset-id="${escapeHtml(p.id || p.tensor_id)}" data-tensor-id="${escapeHtml(p.tensor_id)}">
            <div class="preset-card-top">
              <span class="preset-card-title">${escapeHtml(p.title || p.tensor_id)}</span>
            </div>
            <div class="preset-card-badges">
              <span class="mini-badge ${causalBadgeClass}">Tipo ${escapeHtml(causalClass || "?")}</span>
              ${isNum(p.n_obs) ? `<span class="mini-badge badge-slate">N=${p.n_obs}</span>` : ""}
              ${yearsTxt ? `<span class="mini-badge badge-slate">${escapeHtml(yearsTxt)}</span>` : ""}
              ${p.badge ? `<span class="mini-badge badge-cyan">${escapeHtml(p.badge)}</span>` : ""}
            </div>
            ${p.why ? `<p class="preset-card-why">${escapeHtml(p.why)}</p>` : ""}
          </button>
        `);
      });
      htmlParts.push("</div></div>");
    });

    container.innerHTML = htmlParts.join("");
    container.querySelectorAll(".preset-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tid = btn.getAttribute("data-tensor-id");
        const pid = btn.getAttribute("data-preset-id");
        const presetObj = presets.find((p) => (p.id || p.tensor_id) === pid) || presets.find((p) => p.tensor_id === tid);
        state.activePresetId = pid;
        const recWin =
          presetObj && Array.isArray(presetObj.recommended_window) && presetObj.recommended_window.length === 2
            ? presetObj.recommended_window
            : null;
        loadCanonicalSeries(tid, recWin);
      });
    });
  }

  function populateCatalogFilters() {
    if (!state.catalog) return;
    const cat = state.catalog;
    const countrySel = $("cat-country");
    const familySel = $("cat-family");
    const clockSel = $("cat-clock");
    const totalEl = $("cat-total");

    if (totalEl) totalEl.textContent = String(cat.total_tensors || (cat.tensors ? cat.tensors.length : 0));

    if (countrySel) {
      const countries = Array.isArray(cat.countries) ? cat.countries : [];
      countrySel.innerHTML =
        `<option value="">Todos los países (${countries.length})</option>` +
        countries.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
    }
    if (familySel) {
      const families = Array.isArray(cat.families) ? cat.families : [];
      familySel.innerHTML =
        `<option value="">Todas las familias (${families.length})</option>` +
        families.map((f) => `<option value="${escapeHtml(f)}">${escapeHtml(f)}</option>`).join("");
    }
    if (clockSel) {
      const clocks = Array.isArray(cat.clocks) ? cat.clocks : [];
      clockSel.innerHTML =
        `<option value="">Todas</option>` +
        clocks
          .map((cl) => `<option value="${escapeHtml(cl)}">${escapeHtml(CLOCK_LABELS[cl] || cl)}</option>`)
          .join("");
    }

    filterCatalogTensors();
  }

  function filterCatalogTensors() {
    if (!state.catalog) return;
    const tensors = Array.isArray(state.catalog.tensors) ? state.catalog.tensors : [];
    const country = $("cat-country")?.value || "";
    const family = $("cat-family")?.value || "";
    const clock = $("cat-clock")?.value || "";
    const q = ($("cat-search")?.value || "").trim().toLowerCase();

    const matches = tensors.filter((t) => {
      if (country && t.country_iso3 !== country) return false;
      if (family && t.family !== family) return false;
      if (clock && t.clock_type !== clock) return false;
      if (q) {
        const hay = `${t.tensor_id || ""} ${t.country_iso3 || ""} ${t.family || ""} ${t.verdict || ""} ${t.stage2_tag || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const countEl = $("cat-count");
    if (countEl) countEl.textContent = String(matches.length);

    const sel = $("cat-tensor-select");
    if (!sel) return;
    const currentVal = state.series && state.series.kind === "canonical" ? state.series.tensor_id : "";
    sel.innerHTML = matches
      .map((t) => {
        const yrs = isNum(t.year_start) && isNum(t.year_end) ? `${t.year_start}–${t.year_end}` : "";
        const tag = t.stage2_tag ? ` · ${t.stage2_tag}` : "";
        const label = `${t.tensor_id} [N=${t.n_obs ?? "?"} · ${yrs}${tag}]`;
        return `<option value="${escapeHtml(t.tensor_id)}"${t.tensor_id === currentVal ? " selected" : ""}>${escapeHtml(label)}</option>`;
      })
      .join("");
  }

  function populateOracles() {
    if (!state.catalog) return;
    const oracles = Array.isArray(state.catalog.oracle_presets) ? state.catalog.oracle_presets : [];
    const sel = $("oracle-select");
    if (!sel) return;
    sel.innerHTML = oracles
      .map((o) => `<option value="${escapeHtml(o.oracle_id)}">${escapeHtml(o.title || o.oracle_id)}</option>`)
      .join("");

    if (oracles.length > 0) {
      applyOraclePresetDefaults(oracles[0].oracle_id);
    }
  }

  function applyOraclePresetDefaults(oracleId) {
    if (!state.catalog) return;
    const oracles = Array.isArray(state.catalog.oracle_presets) ? state.catalog.oracle_presets : [];
    const found = oracles.find((o) => o.oracle_id === oracleId) || oracles[0];
    if (!found) return;

    const p = found.default_params || {};
    state.oracleParams = {
      oracle_id: found.oracle_id,
      r_cycles: isNum(p.r_cycles) ? p.r_cycles : 3.2,
      zeta: isNum(p.zeta) ? p.zeta : 0.08,
      n_obs: isNum(p.n_obs) ? p.n_obs : 120,
      span_yr: isNum(p.span_yr) ? p.span_yr : 60.0,
      seed: isNum(p.seed) ? p.seed : 20261120,
      regime: p.regime || "GSJS_OPT",
    };

    const descEl = $("oracle-description");
    if (descEl) descEl.textContent = found.description || "";
    syncOracleControlsFromState();
  }

  function syncOracleControlsFromState() {
    const p = state.oracleParams;
    if ($("oracle-select")) $("oracle-select").value = p.oracle_id;
    if ($("oracle-r-cycles")) $("oracle-r-cycles").value = String(p.r_cycles);
    if ($("oracle-r-cycles-val")) $("oracle-r-cycles-val").textContent = p.r_cycles.toFixed(1);
    if ($("oracle-zeta")) $("oracle-zeta").value = String(p.zeta);
    if ($("oracle-zeta-val")) $("oracle-zeta-val").textContent = p.zeta.toFixed(2);
    if ($("oracle-n-obs")) $("oracle-n-obs").value = String(p.n_obs);
    if ($("oracle-n-obs-val")) $("oracle-n-obs-val").textContent = String(p.n_obs);
    if ($("oracle-span-yr")) $("oracle-span-yr").value = String(p.span_yr);
    if ($("oracle-span-yr-val")) $("oracle-span-yr-val").textContent = String(p.span_yr);
    if ($("oracle-seed")) $("oracle-seed").value = String(p.seed);
  }

  /* ==========================================================================
     SERIES LOADING & PHASE 1 RENDERING
     ========================================================================== */

  async function loadCanonicalSeries(tensorId, recommendedWindow) {
    if (!tensorId || state.isLoadingSeries) return;
    state.isLoadingSeries = true;
    try {
      const data = await apiFetchJson(`/api/series?tensor_id=${encodeURIComponent(tensorId)}`);
      onSeriesLoaded(data, recommendedWindow);
    } catch (err) {
      showToast(`Error cargando serie: ${err.message}`, "error");
      setGlobalAlert(`No se pudo cargar el tensor ${tensorId}: ${err.message}`, false);
    } finally {
      state.isLoadingSeries = false;
    }
  }

  async function loadOracleSeries() {
    if (state.isLoadingSeries) return;
    state.isLoadingSeries = true;
    const btn = $("btn-generate-oracle");
    if (btn) btn.disabled = true;
    try {
      const p = state.oracleParams;
      const qs = new URLSearchParams({
        oracle_id: p.oracle_id,
        seed: String(p.seed),
        r_cycles: String(p.r_cycles),
        zeta: String(p.zeta),
        n_obs: String(p.n_obs),
        span_yr: String(p.span_yr),
      });
      const data = await apiFetchJson(`/api/series?${qs.toString()}`);
      onSeriesLoaded(data, null);
      showToast(`Oráculo ${p.oracle_id} generado (N=${data.n_obs})`, "success");
    } catch (err) {
      showToast(`Error generando oráculo: ${err.message}`, "error");
      setGlobalAlert(`Error generando oráculo sintético: ${err.message}`, false);
    } finally {
      state.isLoadingSeries = false;
      if (btn) btn.disabled = false;
    }
  }

  function onSeriesLoaded(series, recommendedWindow) {
    state.series = series;
    state.analysis = null;
    state.lastAnalyzeRequest = null;
    state.previewCandidateIdx = null;
    state.zoomPending = null;

    // Reset zoom CTA & Phase 2 UI
    $("btn-use-zoom")?.classList.add("hidden");
    $("post-run-overlay-toggles")?.classList.add("hidden");
    $("phase2-results")?.classList.add("hidden");
    $("phase2-empty")?.classList.remove("hidden");
    $("phase2-run-subtitle").textContent = "";
    $("phase2-bridge-badge")?.classList.add("hidden");
    $("runtime-badge")?.classList.add("hidden");
    setExportButtonsEnabled(false);

    // Initialize window bounds
    const tMin = isNum(series.t_min) ? series.t_min : 0;
    const tMax = isNum(series.t_max) ? series.t_max : 100;
    let tStart = tMin;
    let tEnd = tMax;
    if (Array.isArray(recommendedWindow) && recommendedWindow.length === 2) {
      const r0 = Number(recommendedWindow[0]);
      const r1 = Number(recommendedWindow[1]);
      if (isNum(r0) && isNum(r1) && r1 > r0) {
        tStart = Math.max(tMin, Math.min(tMax, r0));
        tEnd = Math.max(tStart, Math.min(tMax, r1));
      }
    }
    state.window = { tStart, tEnd };

    configureWindowSliders(tMin, tMax);
    populateChannelSelectors(series);
    renderSeriesHeader(series);
    renderChannelMetaStrip(series);
    updateWindowStatsAndWarnings();
    updateModeBadge(null);
    renderPhase1Chart();

    // Update active highlight on presets
    renderPresets($("preset-filter-input")?.value || "");
  }

  function configureWindowSliders(tMin, tMax) {
    const rStart = $("range-t-start");
    const rEnd = $("range-t-end");
    const iStart = $("input-t-start");
    const iEnd = $("input-t-end");
    const span = Math.max(0.1, tMax - tMin);
    const isQuarterAligned = Math.abs(span * 4 - Math.round(span * 4)) < 1e-4;
    const rangeStep = isQuarterAligned ? 0.25 : Number(Math.max(0.01, span / 400).toFixed(3));

    [rStart, rEnd].forEach((el) => {
      if (!el) return;
      el.min = String(tMin);
      el.max = String(tMax);
      el.step = String(rangeStep);
    });
    [iStart, iEnd].forEach((el) => {
      if (!el) return;
      el.min = String(tMin);
      el.max = String(tMax);
      el.step = "any";
    });

    // Enable/disable quick window presets based on span
    document.querySelectorAll("[data-window-preset]").forEach((btn) => {
      const mode = btn.getAttribute("data-window-preset");
      if (mode === "post1945") btn.disabled = tMax <= 1945.5 || tMin >= 1945;
      else if (mode === "post1980") btn.disabled = tMax <= 1980.5 || tMin >= 1980;
      else if (mode === "pre1996") btn.disabled = tMin >= 1995.5 || tMax <= 1996;
      else btn.disabled = false;
    });

    syncWindowInputsFromState();
  }

  function syncWindowInputsFromState() {
    if (!state.series) return;
    const tMin = state.series.t_min;
    const tMax = state.series.t_max;
    const { tStart, tEnd } = state.window;

    if ($("range-t-start")) $("range-t-start").value = String(tStart);
    if ($("range-t-end")) $("range-t-end").value = String(tEnd);
    if ($("input-t-start")) $("input-t-start").value = tStart.toFixed(2);
    if ($("input-t-end")) $("input-t-end").value = tEnd.toFixed(2);

    const fill = $("dual-range-fill");
    if (fill && tMax > tMin) {
      const pctLeft = Math.max(0, Math.min(100, ((tStart - tMin) / (tMax - tMin)) * 100));
      const pctRight = Math.max(0, Math.min(100, ((tMax - tEnd) / (tMax - tMin)) * 100));
      fill.style.left = `${pctLeft}%`;
      fill.style.right = `${pctRight}%`;
    }
  }

  function getCroppedObsCount() {
    if (!state.series || !Array.isArray(state.series.t_years)) return 0;
    const { tStart, tEnd } = state.window;
    let cnt = 0;
    for (let i = 0; i < state.series.t_years.length; i += 1) {
      const t = state.series.t_years[i];
      if (isNum(t) && t >= tStart - 1e-6 && t <= tEnd + 1e-6) cnt += 1;
    }
    return cnt;
  }

  function updateWindowStatsAndWarnings() {
    if (!state.series) return;
    const nSel = getCroppedObsCount();
    const span = Math.max(0, state.window.tEnd - state.window.tStart);
    const clock = CLOCK_LABELS[state.series.clock_type] || state.series.clock_type || "—";

    if ($("crop-stat-n")) $("crop-stat-n").textContent = String(nSel);
    if ($("crop-stat-span")) $("crop-stat-span").textContent = `${span.toFixed(1)} yr`;
    if ($("crop-stat-clock")) $("crop-stat-clock").textContent = clock;

    const warnEl = $("crop-warning-chip");
    if (!warnEl) return;
    const minNobs = state.overrides.wsindy_min_nobs;
    if (nSel < 6) {
      warnEl.className = "warning-chip danger";
      warnEl.textContent = `N=${nSel} < 6: observaciones insuficientes para ejecutar el motor PoliTopus.`;
    } else if (nSel < 12) {
      warnEl.className = "warning-chip";
      warnEl.textContent = `Tramo muy corto (N=${nSel} < 12): resultados espectrales y WSINDy serán altamente inestables.`;
    } else if (nSel < minNobs) {
      warnEl.className = "warning-chip";
      warnEl.textContent = `Advertencia: N=${nSel} < wsindy_min_nobs (${minNobs}). WSINDy puede quedar limitado o inactivo.`;
    } else {
      warnEl.className = "warning-chip hidden";
      warnEl.textContent = "";
    }
  }

  function populateChannelSelectors(series) {
    const channels = Array.isArray(series.channels) ? series.channels : [];
    const ch0Sel = $("knob-ch0");
    const ch1Sel = $("knob-ch1");
    if (!ch0Sel || !ch1Sel) return;

    const formatOptLabel = (ch) => {
      const flags = [];
      if (ch.deterministic_counter) flags.push("🔒 contador det.");
      else if (ch.wsindy_derivative_allowed === false) flags.push("🔒 no derivable");
      return `[${ch.index}] ${ch.name}${flags.length ? " (" + flags.join(", ") + ")" : ""}`;
    };

    ch0Sel.innerHTML = channels
      .map((ch) => `<option value="${escapeHtml(ch.name)}">${escapeHtml(formatOptLabel(ch))}</option>`)
      .join("");

    ch1Sel.innerHTML =
      `<option value="${DERIVED_AXIS_VALUE}">Automático / Derivada dX/dt (1D)</option>` +
      channels
        .map((ch) => `<option value="${escapeHtml(ch.name)}">${escapeHtml(formatOptLabel(ch))}</option>`)
        .join("");

    const plane = series.canonical_plane;
    const planeChs = plane && Array.isArray(plane.channel_names) ? plane.channel_names : [];
    const availableNames = new Set(channels.map((c) => c.name));

    let def0 = channels[0] ? channels[0].name : "";
    let def1 = DERIVED_AXIS_VALUE;

    if (planeChs[0] && availableNames.has(planeChs[0])) def0 = planeChs[0];
    if (plane && !plane.is_derived && planeChs[1] && availableNames.has(planeChs[1])) {
      def1 = planeChs[1];
    } else if (!plane && channels.length >= 2) {
      def1 = channels[1].name;
    }

    state.defaultChannels = [def0, def1];
    state.selectedChannels = [def0, def1];
    ch0Sel.value = def0;
    ch1Sel.value = def1;
    updateChannelLockWarning();
  }

  function updateChannelLockWarning() {
    const warn = $("channel-lock-warning");
    if (!warn || !state.series) return;
    const channels = Array.isArray(state.series.channels) ? state.series.channels : [];
    const picked = state.selectedChannels.filter((n) => n && n !== DERIVED_AXIS_VALUE);
    const locked = channels.filter(
      (c) => picked.includes(c.name) && (c.deterministic_counter || c.wsindy_derivative_allowed === false)
    );
    if (locked.length > 0 && isCustomChannelsActive()) {
      warn.className = "warning-chip";
      warn.textContent = `Canal protegido seleccionado (${locked.map((c) => c.name).join(", ")}): marcado como contador determinista o no derivable; el motor puede emitir DerivativeGuardError.`;
    } else {
      warn.className = "warning-chip hidden";
      warn.textContent = "";
    }
  }

  function renderSeriesHeader(series) {
    $("hdr-tensor-id").textContent = series.tensor_id || "—";
    $("hdr-country").textContent = series.country_iso3 || (series.kind === "oracle" ? "ORÁCULO" : "—");

    const ccEl = $("hdr-causal-class");
    const cc = (series.causal_class || "?").toUpperCase();
    ccEl.textContent = `Tipo ${cc}`;
    ccEl.className = `pill ${cc === "A" ? "pill-emerald" : "pill-violet"}`;

    const verdictEl = $("hdr-verdict");
    verdictEl.textContent = series.verdict || (series.kind === "oracle" ? "SINTÉTICO" : "—");
    verdictEl.className = `pill ${series.verdict === "ESPECTRAL" ? "pill-cyan" : "pill-slate"}`;

    const sealedPill = $("hdr-sealed-pill");
    const sealed = series.context_overlays && series.context_overlays.sealed_reference;
    if (series.kind === "oracle") {
      sealedPill.textContent = "VERDAD CONOCIDA";
      sealedPill.className = "pill pill-amber";
    } else if (sealed && sealed.source && sealed.source !== "NONE") {
      sealedPill.textContent = `Sellado: ${sealed.source}`;
      sealedPill.className = "pill pill-violet";
    } else {
      sealedPill.className = "pill pill-violet hidden";
    }

    $("hdr-family").textContent = series.family || "—";
    const plane = series.canonical_plane;
    $("hdr-plane").textContent = plane
      ? `Plano: ${plane.plane_id} (${plane.pair_mode})`
      : "Plano: proyección automática";

    const qs = series.quality_summary || {};
    $("hdr-span").textContent = isNum(series.span_yr)
      ? `${fmtYear(series.t_min)}–${fmtYear(series.t_max)} (${series.span_yr.toFixed(1)} yr)`
      : "—";
    $("hdr-nobs").textContent = isNum(series.n_obs) ? String(series.n_obs) : "—";
    $("hdr-snr").textContent = isNum(qs.m5_min_snr_db) ? `${qs.m5_min_snr_db.toFixed(1)} dB` : "—";
    $("hdr-maxgap").textContent = isNum(qs.m2_max_gap_yr) ? `${qs.m2_max_gap_yr.toFixed(2)} yr` : "—";
  }

  function renderChannelMetaStrip(series) {
    const strip = $("channel-meta-strip");
    if (!strip) return;
    const channels = Array.isArray(series.channels) ? series.channels : [];
    if (!channels.length) {
      strip.innerHTML = "";
      return;
    }

    const active0 = state.selectedChannels[0];
    const active1 = state.selectedChannels[1];

    strip.innerHTML = channels
      .map((ch) => {
        const isX = ch.name === active0;
        const isY = ch.name === active1;
        const axisBadge = isX
          ? `<span class="mini-badge badge-cyan">Eje X</span>`
          : isY
          ? `<span class="mini-badge badge-violet">Eje Y</span>`
          : "";
        const cc = (ch.causal_class || "?").toUpperCase();
        const ccClass = cc === "A" ? "badge-emerald" : "badge-violet";
        const derivBlocked = ch.deterministic_counter || ch.wsindy_derivative_allowed === false;
        const derivBadge = derivBlocked
          ? `<span class="mini-badge badge-rose">🔒 ${ch.deterministic_counter ? "Contador det." : "No derivable"}</span>`
          : `<span class="mini-badge badge-emerald">Derivable</span>`;
        return `
          <div class="channel-card${isX || isY ? " is-active-axis" : ""}">
            <div class="channel-card-top">
              <span class="channel-name" title="${escapeHtml(ch.name)}">[${ch.index}] ${escapeHtml(ch.name)}</span>
              <div>${axisBadge} <span class="mini-badge ${ccClass}">Tipo ${escapeHtml(cc)}</span></div>
            </div>
            <div class="channel-card-metrics">
              <span>SNR: <strong>${isNum(ch.snr_db) ? ch.snr_db.toFixed(1) + " dB" : "—"}</strong></span>
              <span>N_eff: <strong>${isNum(ch.n_eff_raw) ? ch.n_eff_raw.toFixed(1) : "—"}</strong></span>
              <span>M6 logit: <strong>${ch.logit_applied ? "Sí" : "No"}</strong></span>
              ${derivBadge}
            </div>
          </div>
        `;
      })
      .join("");
  }

  function renderPhase1Chart() {
    if (!state.series || !window.PoliTopusCharts) return;
    const activeNames = state.selectedChannels.filter((n) => n && n !== DERIVED_AXIS_VALUE);
    window.PoliTopusCharts.renderTimeSeries("chart-timeseries", state.series, {
      tStart: state.window.tStart,
      tEnd: state.window.tEnd,
      showSE: state.visualOpts.showSE,
      showCabinets: state.visualOpts.showCabinets,
      showPelt: state.visualOpts.showPelt,
      zScore: state.visualOpts.zScore,
      useRaw: state.overrides.use_raw_instead_of_unbounded,
      activeChannelNames: activeNames,
      analysis: state.analysis,
      showSpline: state.visualOpts.showSpline,
      showOde1Step: state.visualOpts.showOde1Step,
      onRelayoutZoom: (x0, x1) => {
        const btn = $("btn-use-zoom");
        if (!btn || !state.series) return;
        if (isNum(x0) && isNum(x1) && x1 > x0) {
          const clamped0 = Math.max(state.series.t_min, x0);
          const clamped1 = Math.min(state.series.t_max, x1);
          if (clamped1 - clamped0 > 0.25) {
            state.zoomPending = { x0: clamped0, x1: clamped1 };
            btn.classList.remove("hidden");
            btn.textContent = `Usar zoom (${clamped0.toFixed(1)}–${clamped1.toFixed(1)}) como tramo`;
            return;
          }
        }
        state.zoomPending = null;
        btn.classList.add("hidden");
      },
    });
  }

  /* ==========================================================================
     EXECUTE ENGINE (POST /api/analyze) & PHASE 2 RENDERING
     ========================================================================== */

  function buildAnalyzePayload() {
    const customCh = getActiveCustomChannelsPayload();
    const mods = getModifiedKnobsList();
    const isOracle = state.series && state.series.kind === "oracle";

    const cropped = isWindowCropped();

    return {
      kind: isOracle ? "oracle" : "canonical",
      tensor_id: state.series ? state.series.tensor_id : null,
      oracle: isOracle ? Object.assign({}, state.oracleParams) : null,
      t_start: cropped ? Number(state.window.tStart.toFixed(4)) : null,
      t_end: cropped ? Number(state.window.tEnd.toFixed(4)) : null,
      canonical_mode: mods.length === 0,
      surrogate_speed: state.surrogateSpeed,
      overrides: {
        use_raw_instead_of_unbounded: Boolean(state.overrides.use_raw_instead_of_unbounded),
        custom_channels: customCh,
        pair_mode: state.overrides.pair_mode || null,
        noise_regime: state.overrides.noise_regime || "GSJS",
        spline_lambda_scale: Number(state.overrides.spline_lambda_scale),
        wsindy_min_nobs: Number(state.overrides.wsindy_min_nobs),
        wsindy_n_test_funcs: Number(state.overrides.wsindy_n_test_funcs),
        wsindy_support_frac: Number(state.overrides.wsindy_support_frac),
        wsindy_stlsq_thresholds: [...state.overrides.wsindy_stlsq_thresholds],
        gls_min_cycles_in_span: Number(state.overrides.gls_min_cycles_in_span),
        gls_nyquist_factor: Number(state.overrides.gls_nyquist_factor),
        compute_wwz: Boolean(state.overrides.compute_wwz),
        run_exploratory_extremes: Boolean(state.overrides.run_exploratory_extremes),
      },
    };
  }

  async function runAnalysis() {
    if (!state.series || state.isAnalyzing) return;
    const nSel = getCroppedObsCount();
    if (nSel < 6) {
      showToast("Selecciona un tramo con al menos 6 observaciones (N >= 6).", "warn");
      return;
    }

    // Parse threshold text fresh right before sending
    const stlsqInput = $("knob-stlsq-thresholds");
    if (stlsqInput) {
      state.overrides.wsindy_stlsq_thresholds = parseThresholds(stlsqInput.value);
    }

    const payload = buildAnalyzePayload();
    state.isAnalyzing = true;
    setAnalyzeBusy(true);
    setGlobalAlert(null);

    try {
      const result = await apiFetchJson("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      state.analysis = result;
      state.lastAnalyzeRequest = payload;
      state.previewCandidateIdx = null;

      renderAnalysisResults(result);
      showToast(
        `Motor completado en ${isNum(result.meta?.runtime_ms) ? result.meta.runtime_ms.toFixed(0) + " ms" : "—"} · ${result.verdict?.selected_library || "OK"}`,
        "success"
      );
    } catch (err) {
      showToast(`Error en el motor PoliTopus: ${err.message}`, "error");
      setGlobalAlert(`Error al ejecutar /api/analyze: ${err.message}`, false);
    } finally {
      state.isAnalyzing = false;
      setAnalyzeBusy(false);
    }
  }

  function setAnalyzeBusy(busy) {
    const btn = $("btn-analyze");
    const inviteBtn = $("btn-invite-run");
    const spinner = $("analyze-spinner");
    const icon = $("analyze-icon");
    const label = $("btn-analyze-label");
    if (btn) btn.disabled = busy;
    if (inviteBtn) inviteBtn.disabled = busy;
    if (spinner) spinner.classList.toggle("hidden", !busy);
    if (icon) icon.classList.toggle("hidden", busy);
    if (label) label.textContent = busy ? "Ejecutando motor..." : "Aplicar Motor PoliTopus";
  }

  function setExportButtonsEnabled(enabled) {
    if ($("btn-export-md")) $("btn-export-md").disabled = !enabled;
    if ($("btn-export-json")) $("btn-export-json").disabled = !enabled;
  }

  function renderAnalysisResults(res) {
    const meta = res.meta || {};
    const verdict = res.verdict || {};

    // Top bar badges
    updateModeBadge(meta.mode_badge || null);
    const rtBadge = $("runtime-badge");
    if (rtBadge) {
      if (isNum(meta.runtime_ms)) {
        rtBadge.textContent = `${meta.runtime_ms.toFixed(0)} ms`;
        rtBadge.classList.remove("hidden");
      } else {
        rtBadge.classList.add("hidden");
      }
    }

    // Phase 1 post-run overlays
    $("post-run-overlay-toggles")?.classList.remove("hidden");
    renderPhase1Chart();

    // Reveal Phase 2
    $("phase2-empty")?.classList.add("hidden");
    $("phase2-results")?.classList.remove("hidden");
    setExportButtonsEnabled(true);

    $("phase2-run-subtitle").textContent =
      `[${fmtYear(meta.t_start)}–${fmtYear(meta.t_end)}] · N=${meta.n_obs ?? "—"} · ${meta.plane_id || meta.pair_mode || ""}`;

    const bridgeBadge = $("phase2-bridge-badge");
    if (bridgeBadge) {
      bridgeBadge.textContent = `bridge: ${meta.bridge_mode || "live"}`;
      bridgeBadge.classList.remove("hidden");
    }

    // Warnings
    const warnBox = $("analysis-warnings");
    const warnings = Array.isArray(meta.warnings) ? meta.warnings.filter(Boolean) : [];
    if (warnBox) {
      if (warnings.length > 0) {
        warnBox.classList.remove("hidden");
        warnBox.innerHTML = warnings.map((w) => `<div>⚠ ${escapeHtml(w)}</div>`).join("");
      } else {
        warnBox.classList.add("hidden");
        warnBox.innerHTML = "";
      }
    }

    // Diagnostic hints
    renderDiagnosticHints(res.diagnostic_hints);

    // Sealed comparison OR Oracle truth
    renderComparisonStrip(res);

    // 8 KPI cards
    renderKpiGrid(res);

    // Phase portrait + eigenvalues
    renderPhasePortraitPanel(res);

    // Symbolic ODEs + BIC table + E-SINDy bars
    renderSymbolicOdePanel(res);

    // Dock summary pills & active dock tab chart
    renderDockPills(res);
    renderRawDockTab(res);
    renderActiveDockChart();
  }

  function renderDiagnosticHints(hints) {
    const list = $("diagnostic-hints-list");
    const badge = $("hints-count-badge");
    if (!list) return;
    const arr = Array.isArray(hints) ? hints.filter(Boolean) : [];
    if (badge) badge.textContent = String(arr.length);
    if (!arr.length) {
      list.innerHTML = `<li class="muted">Sin observaciones adicionales reportadas para esta ejecución.</li>`;
      return;
    }
    list.innerHTML = arr.map((h) => `<li>${escapeHtml(h)}</li>`).join("");
  }

  function renderComparisonStrip(res) {
    const titleEl = $("comparison-card-title");
    const srcEl = $("comparison-source-badge");
    const bodyEl = $("comparison-card-body");
    if (!bodyEl) return;

    const verdict = res.verdict || {};

    // Case A: Synthetic Oracle -> compare against oracle_truth
    if (state.series && state.series.kind === "oracle" && state.series.oracle_truth) {
      const truth = state.series.oracle_truth;
      titleEl.textContent = "Contraste con Verdad Conocida (Oráculo)";
      srcEl.textContent = truth.oracle_id || state.oracleParams.oracle_id;
      srcEl.className = "mini-badge badge-amber";

      const chips = [];
      const expectedPeriod =
        truth.true_period_yr ??
        truth.period_yr ??
        (isNum(state.oracleParams.span_yr) && isNum(state.oracleParams.r_cycles) && state.oracleParams.r_cycles > 0
          ? state.oracleParams.span_yr / state.oracleParams.r_cycles
          : null);

      if (expectedPeriod !== null && truth.oracle_id !== "N2_OU1D") {
        chips.push({
          k: "T real vs T_GLS / T_ODE",
          v: `${fmtNum(expectedPeriod, 2)} yr`,
          sub: `GLS: ${fmtNum(verdict.gls_peak_period_yr, 2)} · ODE: ${fmtNum(verdict.wsindy_linear_period_yr, 2)}`,
          cls: "",
        });
      }

      Object.entries(truth).forEach(([k, val]) => {
        if (val === null || val === undefined || typeof val === "object") return;
        chips.push({
          k,
          v: isNum(val) ? fmtNum(val, 3) : String(val),
          sub: "verdad teórica",
          cls: "",
        });
      });

      chips.push({
        k: "Detectado por Motor",
        v: verdict.selected_library || "—",
        sub: `Ciclo: ${verdict.cycle_detected ? "SÍ" : "NO"} · p_GLS=${fmtPVal(verdict.p_gls)}`,
        cls: verdict.cycle_detected ? "cmp-match" : "",
      });

      bodyEl.innerHTML = chips
        .slice(0, 8)
        .map(
          (c) =>
            `<div class="cmp-chip ${c.cls}"><span class="k">${escapeHtml(c.k)}</span><span class="v">${escapeHtml(c.v)}</span><span class="sub">${escapeHtml(c.sub)}</span></div>`
        )
        .join("");
      return;
    }

    // Case B: Sealed Stage 1 / Stage 2 reference
    const sc = res.sealed_comparison;
    titleEl.textContent = "Comparación Referencia Sellada";
    if (!sc || !sc.available || !sc.sealed_values || !Object.keys(sc.sealed_values).length) {
      srcEl.textContent = sc && sc.source ? sc.source : "SIN REFERENCIA";
      srcEl.className = "mini-badge badge-slate";
      bodyEl.innerHTML = `<div class="muted small">Este tensor o tramo no cuenta con una fila sellada directa en Stage 1/2 para comparación 1:1.</div>`;
      return;
    }

    srcEl.textContent = sc.source || "SELLADO";
    srcEl.className = "mini-badge badge-violet";

    const sv = sc.sealed_values;
    const pairs = buildSealedComparisonRows(verdict, sv);
    bodyEl.innerHTML = pairs
      .slice(0, 6)
      .map((row) => {
        const cls = row.match === true ? "cmp-match" : row.match === false ? "cmp-diff" : "";
        return `
          <div class="cmp-chip ${cls}">
            <span class="k">${escapeHtml(row.label)}</span>
            <span class="v">${escapeHtml(row.liveText)}</span>
            <span class="sub">Sellado: ${escapeHtml(row.sealedText)}</span>
          </div>
        `;
      })
      .join("");
  }

  function buildSealedComparisonRows(verdict, sv) {
    const specs = [
      { label: "Biblioteca WSINDy", live: verdict.selected_library, keys: ["selected_library", "wsindy_selected_library", "library"], type: "str" },
      { label: "Ciclo detectado", live: verdict.cycle_detected, keys: ["cycle_detected", "confirmed_cycle", "is_cycle"], type: "bool" },
      { label: "Régimen", live: verdict.regime_class, keys: ["regime_class", "wsindy_physical_regime", "regime"], type: "str" },
      { label: "p_GLS", live: verdict.p_gls, keys: ["p_gls", "gls_p_value"], type: "num", tol: 0.05 },
      { label: "T_GLS (yr)", live: verdict.gls_peak_period_yr, keys: ["gls_peak_period_yr", "t_gls_yr", "peak_period_yr"], type: "num", tol: 0.5 },
      { label: "T_ODE (yr)", live: verdict.wsindy_linear_period_yr, keys: ["wsindy_linear_period_yr", "t_ode_yr"], type: "num", tol: 1.0 },
      { label: "L_z (conjugado)", live: verdict.lz_trap_conjugate, keys: ["lz_trap_conjugate"], type: "num", tol: 0.05 },
      { label: "L_z (observado XY)", live: verdict.lz_trap_observed_xy, keys: ["lz_trap_observed_xy", "lz"], type: "num", tol: 0.05 },
      { label: "p_chir", live: verdict.chirality_p_value, keys: ["chirality_p_value", "p_chir"], type: "num", tol: 0.05 },
      { label: "BIC seleccionado", live: verdict.selected_bic, keys: ["selected_bic", "bic"], type: "num", tol: 0.05 },
      { label: "bag P(ℂ)", live: verdict.bag_prob_complex, keys: ["bag_prob_complex", "bag_p_complex"], type: "num", tol: 0.05 },
    ];

    const rows = [];
    const usedKeys = new Set();

    specs.forEach((s) => {
      let matchedKey = null;
      for (let i = 0; i < s.keys.length; i += 1) {
        if (Object.prototype.hasOwnProperty.call(sv, s.keys[i]) && sv[s.keys[i]] !== null && sv[s.keys[i]] !== undefined) {
          matchedKey = s.keys[i];
          break;
        }
      }
      if (!matchedKey) return;
      usedKeys.add(matchedKey);
      const sval = sv[matchedKey];
      let match = null;
      let liveText = "—";
      let sealedText = "—";

      if (s.type === "bool") {
        liveText = s.live === true ? "SÍ" : s.live === false ? "NO" : "—";
        sealedText = sval === true ? "SÍ" : sval === false ? "NO" : String(sval);
        if (typeof s.live === "boolean" && typeof sval === "boolean") match = s.live === sval;
      } else if (s.type === "num") {
        liveText = isNum(s.live) ? fmtNum(s.live, 4) : "—";
        sealedText = isNum(sval) ? fmtNum(sval, 4) : String(sval);
        if (isNum(s.live) && isNum(sval)) match = Math.abs(s.live - sval) <= (s.tol || 0.05);
      } else {
        liveText = s.live ? String(s.live) : "—";
        sealedText = String(sval);
        if (s.live) match = String(s.live).toUpperCase() === String(sval).toUpperCase();
      }
      rows.push({ label: s.label, liveText, sealedText, match });
    });

    // Include remaining scalar sealed fields for completeness
    Object.entries(sv).forEach(([k, v]) => {
      if (usedKeys.has(k) || v === null || v === undefined || typeof v === "object") return;
      rows.push({
        label: k,
        liveText: "—",
        sealedText: isNum(v) ? fmtNum(v, 4) : String(v),
        match: null,
      });
    });

    return rows;
  }

  function renderKpiGrid(res) {
    const grid = $("kpi-grid");
    if (!grid) return;
    const v = res.verdict || {};
    const ov = res.series_overlay || {};
    const meta = res.meta || {};

    const lib = v.selected_library || "—";
    const libAccent = v.cycle_detected
      ? "accent-emerald"
      : lib.startsWith("L1") || lib.startsWith("L2") || lib.startsWith("L3")
      ? "accent-cyan"
      : "";

    const glsAccent = isNum(v.p_gls) && v.p_gls < 0.05 ? "accent-emerald" : "";
    const odeAccent = isNum(v.bag_prob_complex) && v.bag_prob_complex >= 0.7 ? "accent-cyan" : "";
    const lzVal = isNum(v.lz_trap_conjugate) ? v.lz_trap_conjugate : v.lz_trap_observed_xy;
    const chirAccent = isNum(v.chirality_p_value) && v.chirality_p_value < 0.05 ? "accent-emerald" : "";
    const r2Val = ov.ode_1step_r2;
    const r2Accent = isNum(r2Val) ? (r2Val >= 0.7 ? "accent-emerald" : r2Val >= 0.3 ? "accent-cyan" : "accent-amber") : "";
    const conicAccent = v.conic_type === "ELIPSE" ? "accent-cyan" : "";
    const poincAccent = v.cycle_detected ? "accent-emerald" : "";

    const cards = [
      {
        label: "Régimen Físico (WSINDy)",
        value: lib,
        sub: `${v.wsindy_physical_regime || v.regime_class || "—"}`,
        accent: libAccent,
      },
      {
        label: "BIC & N_eff Residual",
        value: isNum(v.selected_bic) ? fmtNum(v.selected_bic, 4) : "—",
        sub: `N_eff compartido: ${isNum(v.neff_residual_shared) ? v.neff_residual_shared.toFixed(1) : "—"}`,
        accent: "",
      },
      {
        label: "Espectro GLS",
        value: `p = ${fmtPVal(v.p_gls)}`,
        sub: `T_GLS = ${isNum(v.gls_peak_period_yr) ? v.gls_peak_period_yr.toFixed(2) + " yr" : "—"}`,
        accent: glsAccent,
      },
      {
        label: "Período ODE & bag P(ℂ)",
        value: isNum(v.wsindy_linear_period_yr) ? `${v.wsindy_linear_period_yr.toFixed(2)} yr` : "—",
        sub: `bag P(ℂ) = ${fmtPct(v.bag_prob_complex, 1)}`,
        accent: odeAccent,
      },
      {
        label: "Quiralidad L_z",
        value: isNum(lzVal) ? lzVal.toFixed(4) : "—",
        sub: `p_chir = ${fmtPVal(v.chirality_p_value)}`,
        accent: chirAccent,
      },
      {
        label: "Winding & Cónica",
        value: v.conic_type || "—",
        sub: `Winding: ${isNum(v.winding_turns) ? v.winding_turns.toFixed(2) + " v." : "—"} · Sampson: ${fmtNum(v.sampson_residual, 3)}`,
        accent: conicAccent,
      },
      {
        label: "Régimen Poincaré",
        value: v.poincare_regime || "—",
        sub: `Ciclo confirmado: ${v.cycle_detected ? "SÍ" : "NO"}`,
        accent: poincAccent,
      },
      {
        label: "Ajuste R² 1-Paso ODE",
        value: isNum(r2Val) ? r2Val.toFixed(4) : "—",
        sub: `Plano: ${meta.pair_mode || "—"}`,
        accent: r2Accent,
      },
    ];

    grid.innerHTML = cards
      .map(
        (c) => `
        <article class="kpi-card ${c.accent}">
          <span class="kpi-label">${escapeHtml(c.label)}</span>
          <span class="kpi-value">${escapeHtml(c.value)}</span>
          <span class="kpi-sub">${escapeHtml(c.sub)}</span>
        </article>
      `
      )
      .join("");
  }

  function renderPhasePortraitPanel(res) {
    if (window.PoliTopusCharts) {
      window.PoliTopusCharts.renderPhasePortrait("chart-phase", res, state.phaseOpts);
    }

    const bar = $("eigenvalues-bar");
    if (!bar) return;
    const pp = res.phase_portrait || {};
    const eigs = Array.isArray(pp.jacobian_eigenvalues) ? pp.jacobian_eigenvalues : [];

    const fmtEig = (e) => {
      if (!e || !isNum(e.re)) return "—";
      const re = e.re.toFixed(3);
      if (!isNum(e.im) || Math.abs(e.im) < 1e-4) return `${re}`;
      const sign = e.im >= 0 ? "+" : "−";
      return `${re} ${sign} ${Math.abs(e.im).toFixed(3)}i`;
    };

    const eigTxt =
      eigs.length >= 2
        ? `λ₁ = ${fmtEig(eigs[0])}   |   λ₂ = ${fmtEig(eigs[1])}`
        : eigs.length === 1
        ? `λ₁ = ${fmtEig(eigs[0])}`
        : "Autovalores Jacobiano: —";

    bar.innerHTML = `
      <span><strong>Autovalores J:</strong> ${escapeHtml(eigTxt)}</span>
      <span class="mini-badge badge-slate">${escapeHtml(pp.plane_kind || "2D")}</span>
    `;
  }

  /* ==========================================================================
     SYMBOLIC ODEs (KaTeX + Fallback), BIC TABLE & E-SINDy BARS
     ========================================================================== */

  function renderMathEquations(container, latexList, plainList) {
    if (!container) return;
    const ltx = Array.isArray(latexList) ? latexList.filter(Boolean) : [];
    const pln = Array.isArray(plainList) ? plainList.filter(Boolean) : [];
    const items = ltx.length ? ltx : pln;

    if (!items.length) {
      container.innerHTML = `<code class="math-fallback">Ecuación simbólica no disponible para este modelo.</code>`;
      return;
    }

    container.innerHTML = "";
    items.forEach((expr, idx) => {
      const line = document.createElement("div");
      line.className = "ode-math-line";
      let renderedWithKatex = false;

      if (window.katex && typeof window.katex.render === "function" && ltx.length > 0) {
        try {
          window.katex.render(expr, line, {
            displayMode: true,
            throwOnError: false,
            strict: "ignore",
          });
          renderedWithKatex = true;
        } catch (_) {
          renderedWithKatex = false;
        }
      }

      if (!renderedWithKatex) {
        const code = document.createElement("code");
        code.className = "math-fallback";
        code.textContent = pln[idx] || expr;
        line.appendChild(code);
      }
      container.appendChild(line);
    });
  }

  function renderSymbolicOdePanel(res) {
    const odes = res.symbolic_odes || {};
    const candidates = Array.isArray(odes.candidate_models) ? odes.candidate_models : [];
    const displayEl = $("ode-equation-display");
    const metaEl = $("ode-equation-meta");
    const previewBadge = $("ode-preview-badge");
    const resetBtn = $("btn-ode-reset-selected");

    const previewCand =
      state.previewCandidateIdx !== null && candidates[state.previewCandidateIdx]
        ? candidates[state.previewCandidateIdx]
        : null;

    if (previewCand && !previewCand.is_selected) {
      renderMathEquations(displayEl, previewCand.latex, previewCand.plain);
      previewBadge.textContent = `Vista previa: ${previewCand.library}`;
      previewBadge.className = "mini-badge badge-cyan";
      resetBtn?.classList.remove("hidden");
      metaEl.textContent = `Biblioteca: ${previewCand.library} · Umbral: ${fmtNum(previewCand.threshold, 3)} · k=${previewCand.k_params ?? "—"} · BIC=${fmtNum(previewCand.bic, 4)}`;
    } else {
      renderMathEquations(displayEl, odes.selected_latex, odes.selected_plain);
      previewBadge.textContent = `Seleccionado: ${odes.selected_library || "—"}`;
      previewBadge.className = "mini-badge badge-emerald";
      resetBtn?.classList.add("hidden");
      metaEl.textContent = `Modo: ${odes.mode || "—"} · Biblioteca: ${odes.selected_library || "—"} · Umbral STLSQ: ${fmtNum(odes.selected_threshold, 3)}`;
    }

    // BIC Candidates Table
    const tbody = $("bic-candidates-tbody");
    if (tbody) {
      if (!candidates.length) {
        tbody.innerHTML = `<tr><td colspan="7" class="muted">Sin tabla de modelos candidatos disponible.</td></tr>`;
      } else {
        const bestBic = candidates.reduce(
          (acc, c) => (isNum(c.bic) && c.bic < acc ? c.bic : acc),
          Infinity
        );
        tbody.innerHTML = candidates
          .map((c, idx) => {
            const dbic = isNum(c.bic) && isNum(bestBic) ? c.bic - bestBic : null;
            const isSel = Boolean(c.is_selected);
            const isPrev = state.previewCandidateIdx === idx;
            const trClass = [isSel ? "row-selected" : "", isPrev ? "row-previewing" : ""].filter(Boolean).join(" ");
            const statusHtml = isSel
              ? `<span class="mini-badge badge-emerald">ÓPTIMO</span>`
              : isPrev
              ? `<span class="mini-badge badge-cyan">PREVIA</span>`
              : `<span class="muted">Candidato</span>`;
            return `
              <tr class="${trClass}" data-cand-idx="${idx}" title="Haz clic para ver la ecuación simbólica de ${escapeHtml(c.library)}">
                <td><strong>${escapeHtml(c.library || c.proposed_library || "—")}</strong></td>
                <td>${fmtNum(c.threshold, 2)}</td>
                <td>${c.k_params ?? "—"}</td>
                <td>${fmtNum(c.rss, 3)}</td>
                <td>${fmtNum(c.bic, 4)}</td>
                <td>${isNum(dbic) ? (dbic === 0 ? "0.000" : "+" + dbic.toFixed(3)) : "—"}</td>
                <td>${statusHtml}</td>
              </tr>
            `;
          })
          .join("");

        tbody.querySelectorAll("tr[data-cand-idx]").forEach((tr) => {
          tr.addEventListener("click", () => {
            const idx = Number(tr.getAttribute("data-cand-idx"));
            state.previewCandidateIdx = candidates[idx]?.is_selected ? null : idx;
            renderSymbolicOdePanel(state.analysis);
          });
        });
      }
    }

    // E-SINDy Inclusion Probabilities
    const barsEl = $("esindy-bars");
    if (barsEl) {
      const probs = odes.inclusion_probabilities && typeof odes.inclusion_probabilities === "object"
        ? odes.inclusion_probabilities
        : {};
      const activeSet = new Set(Array.isArray(odes.active_esindy_terms) ? odes.active_esindy_terms : []);
      const entries = Object.entries(probs)
        .filter(([, val]) => isNum(val))
        .sort((a, b) => b[1] - a[1]);

      if (!entries.length) {
        barsEl.innerHTML = `<div class="muted small">Sin probabilidades de inclusión E-SINDy para este tramo.</div>`;
      } else {
        barsEl.innerHTML = entries
          .map(([term, prob]) => {
            const pct = Math.max(0, Math.min(100, prob * 100));
            const isAct = prob >= 0.6 || activeSet.has(term);
            return `
              <div class="esindy-row">
                <span class="esindy-term${isAct ? " active" : ""}" title="${escapeHtml(term)}">${escapeHtml(term)}</span>
                <div class="esindy-track">
                  <div class="esindy-fill${isAct ? " active" : ""}" style="width: ${pct.toFixed(1)}%"></div>
                  <div class="esindy-threshold-line" title="Umbral 0.60"></div>
                </div>
                <span class="esindy-pct">${pct.toFixed(0)}%</span>
              </div>
            `;
          })
          .join("");
      }
    }
  }

  /* ==========================================================================
     DEEP-DIAGNOSTICS DOCK (TABS 1–5)
     ========================================================================== */

  function renderDockPills(res) {
    const sp = res.spectral || {};
    const wwz = sp.wwz || {};
    const ov = res.series_overlay || {};
    const hs = res.horseshoe || {};
    const v = res.verdict || {};

    const glsPills = $("gls-summary-pills");
    if (glsPills) {
      glsPills.innerHTML = `
        <span class="pill ${isNum(sp.p_value) && sp.p_value < 0.05 ? "pill-emerald" : "pill-slate"}">p_GLS = ${fmtPVal(sp.p_value ?? v.p_gls)}</span>
        <span class="pill pill-cyan">T_GLS = ${isNum(sp.peak_period_yr) ? sp.peak_period_yr.toFixed(2) + " yr" : "—"}</span>
        <span class="pill pill-violet">T_ODE = ${isNum(v.wsindy_linear_period_yr) ? v.wsindy_linear_period_yr.toFixed(2) + " yr" : "—"}</span>
      `;
    }

    const resPills = $("residuals-summary-pills");
    if (resPills) {
      resPills.innerHTML = `
        <span class="pill pill-cyan">R² 1-paso = ${fmtNum(ov.ode_1step_r2, 4)}</span>
        <span class="pill pill-slate">Puntos ODE = ${Array.isArray(ov.ode_1step_t) ? ov.ode_1step_t.length : 0}</span>
      `;
    }

    const wwzPills = $("wwz-summary-pills");
    if (wwzPills) {
      wwzPills.innerHTML = wwz.available
        ? `
          <span class="pill pill-cyan">WWZ Máx = ${fmtNum(wwz.wwz_max, 2)}</span>
          <span class="pill pill-slate">COI válida = ${fmtPct(wwz.coi_valid_fraction, 1)}</span>
        `
        : `<span class="pill pill-slate">WWZ desactivado o no disponible</span>`;
    }

    const hsPills = $("horseshoe-summary-pills");
    if (hsPills) {
      hsPills.innerHTML = hs.evaluated
        ? `
          <span class="pill ${hs.horseshoe_detected ? "pill-emerald" : "pill-slate"}">Herradura H1c: ${hs.horseshoe_detected ? "DETECTADA" : "NO"}</span>
          <span class="pill pill-amber">γ = ${fmtNum(hs.gamma_d2p_di2, 3)}</span>
          <span class="pill pill-cyan">t_HAC = ${fmtNum(hs.t_hac, 2)}</span>
          <span class="pill pill-slate">I* = ${fmtNum(hs.vertex_ic, 3)}</span>
          <span class="pill ${hs.lind_mehlum_two_poles ? "pill-emerald" : "pill-slate"}">Lind-Mehlum: ${hs.lind_mehlum_two_poles ? "2 polos" : "No"}</span>
          <span class="pill pill-slate">p = ${fmtPVal(hs.p_value)}</span>
        `
        : `<span class="pill pill-slate">Herradura H1c no evaluada en este plano</span>`;
    }
  }

  function renderRawDockTab(res) {
    const tbody = $("sealed-diff-tbody");
    const srcBadge = $("raw-sealed-source");
    const sc = res.sealed_comparison;

    if (srcBadge) {
      srcBadge.textContent = sc && sc.available ? sc.source || "SELLADO" : "SIN REFERENCIA";
    }

    if (tbody) {
      if (sc && sc.available && sc.sealed_values && Object.keys(sc.sealed_values).length > 0) {
        const rows = buildSealedComparisonRows(res.verdict || {}, sc.sealed_values);
        tbody.innerHTML = rows
          .map((r) => {
            const st =
              r.match === true
                ? `<span class="mini-badge badge-emerald">Coincide</span>`
                : r.match === false
                ? `<span class="mini-badge badge-amber">Difiere</span>`
                : `<span class="muted">Ref.</span>`;
            return `<tr><td>${escapeHtml(r.label)}</td><td>${escapeHtml(r.liveText)}</td><td>${escapeHtml(r.sealedText)}</td><td>${st}</td></tr>`;
          })
          .join("");
      } else {
        tbody.innerHTML = `<tr><td colspan="4" class="muted">Sin datos sellados Stage 1/2 asociados a esta serie.</td></tr>`;
      }
    }

    const acc = $("raw-json-accordions");
    if (acc) {
      const er = res.engine_raw || {};
      const sections = [
        ["verdict", res.verdict],
        ["meta", res.meta],
        ["engine_raw.decision", er.decision],
        ["engine_raw.wsindy", er.wsindy],
        ["engine_raw.gls", er.gls],
        ["engine_raw.geometry", er.geometry],
        ["engine_raw.wwz", er.wwz],
        ["engine_raw.extremes", er.extremes],
      ];
      acc.innerHTML = sections
        .map(
          ([title, obj], idx) => `
          <details class="json-details"${idx === 0 ? " open" : ""}>
            <summary>${escapeHtml(title)}</summary>
            <pre>${escapeHtml(JSON.stringify(obj ?? null, null, 2))}</pre>
          </details>
        `
        )
        .join("");
    }
  }

  function renderActiveDockChart() {
    if (!state.analysis || !window.PoliTopusCharts) return;
    const tab = state.activeDockTab;
    if (tab === "gls") {
      window.PoliTopusCharts.renderGlsSpectrum("chart-gls", state.analysis, { xAxisMode: state.glsAxisMode });
    } else if (tab === "residuals") {
      window.PoliTopusCharts.renderResidualsAndVelocity("chart-residuals", state.analysis);
    } else if (tab === "wwz") {
      window.PoliTopusCharts.renderWwzSpectrogram("chart-wwz", state.analysis);
    } else if (tab === "horseshoe") {
      window.PoliTopusCharts.renderHorseshoe("chart-horseshoe", state.analysis);
    }
  }

  /* ==========================================================================
     RESET TO CANONICAL
     ========================================================================== */

  function resetToCanonical() {
    state.surrogateSpeed = "canonical";
    state.overrides = cloneCanonicalOverrides();
    state.selectedChannels = [...state.defaultChannels];

    if (state.series) {
      state.window = { tStart: state.series.t_min, tEnd: state.series.t_max };
      syncWindowInputsFromState();
      updateWindowStatsAndWarnings();
    }

    syncTuningControlsFromState();
    updateChannelLockWarning();
    updateModeBadge(null);
    if (state.series) {
      renderChannelMetaStrip(state.series);
      renderPhase1Chart();
    }
    showToast("Parámetros y tramo restaurados a modo Canónico Exacto.", "success");
  }

  function syncTuningControlsFromState() {
    const ov = state.overrides;
    document.querySelectorAll("[data-surrogate-speed]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-surrogate-speed") === state.surrogateSpeed);
    });
    if ($("knob-ch0")) $("knob-ch0").value = state.selectedChannels[0] || "";
    if ($("knob-ch1")) $("knob-ch1").value = state.selectedChannels[1] || DERIVED_AXIS_VALUE;
    if ($("knob-use-raw")) $("knob-use-raw").checked = Boolean(ov.use_raw_instead_of_unbounded);
    if ($("knob-pair-mode")) $("knob-pair-mode").value = ov.pair_mode || "";
    if ($("knob-noise-regime")) $("knob-noise-regime").value = ov.noise_regime;

    if ($("knob-spline-lambda")) $("knob-spline-lambda").value = String(ov.spline_lambda_scale);
    if ($("knob-spline-lambda-val")) $("knob-spline-lambda-val").textContent = ov.spline_lambda_scale.toFixed(1);

    if ($("knob-wsindy-ntest")) $("knob-wsindy-ntest").value = String(ov.wsindy_n_test_funcs);
    if ($("knob-wsindy-ntest-val")) $("knob-wsindy-ntest-val").textContent = String(ov.wsindy_n_test_funcs);

    if ($("knob-wsindy-support")) $("knob-wsindy-support").value = String(ov.wsindy_support_frac);
    if ($("knob-wsindy-support-val")) $("knob-wsindy-support-val").textContent = ov.wsindy_support_frac.toFixed(2);

    if ($("knob-wsindy-min-nobs")) $("knob-wsindy-min-nobs").value = String(ov.wsindy_min_nobs);
    if ($("knob-wsindy-min-nobs-val")) $("knob-wsindy-min-nobs-val").textContent = String(ov.wsindy_min_nobs);

    if ($("knob-stlsq-thresholds")) $("knob-stlsq-thresholds").value = ov.wsindy_stlsq_thresholds.join(", ");

    if ($("knob-gls-min-cycles")) $("knob-gls-min-cycles").value = String(ov.gls_min_cycles_in_span);
    if ($("knob-gls-min-cycles-val")) $("knob-gls-min-cycles-val").textContent = ov.gls_min_cycles_in_span.toFixed(2);

    if ($("knob-gls-nyquist")) $("knob-gls-nyquist").value = String(ov.gls_nyquist_factor);
    if ($("knob-gls-nyquist-val")) $("knob-gls-nyquist-val").textContent = ov.gls_nyquist_factor.toFixed(2);

    if ($("knob-compute-wwz")) $("knob-compute-wwz").checked = Boolean(ov.compute_wwz);
    if ($("knob-eval-horseshoe")) $("knob-eval-horseshoe").checked = Boolean(ov.run_exploratory_extremes);
  }

  /* ==========================================================================
     DIAGNOSTIC EXPORT (MARKDOWN & JSON)
     ========================================================================== */

  function makeTimestamp() {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;
  }

  function safeFileId(id) {
    return String(id || "serie").replace(/[^a-zA-Z0-9_-]+/g, "_");
  }

  function triggerDownload(filename, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function exportMarkdown() {
    if (!state.analysis || !state.series) {
      showToast("Ejecuta primero 'Aplicar Motor PoliTopus' para exportar el diagnóstico.", "warn");
      return;
    }
    const res = state.analysis;
    const s = state.series;
    const m = res.meta || {};
    const v = res.verdict || {};
    const odes = res.symbolic_odes || {};
    const ov = res.series_overlay || {};
    const hs = res.horseshoe || {};
    const sc = res.sealed_comparison || {};
    const req = state.lastAnalyzeRequest || {};

    const lines = [];
    lines.push(`# Diagnóstico PoliTopus Studio · \`${s.tensor_id}\``);
    lines.push("");
    lines.push(`- **Generado:** ${new Date().toISOString()}`);
    lines.push(`- **Modo de ejecución:** \`${m.mode_badge || "—"}\` (bridge: \`${m.bridge_mode || "—"}\`, runtime: \`${isNum(m.runtime_ms) ? m.runtime_ms.toFixed(1) + " ms" : "—"}\`)`);
    lines.push(`- **País / Familia:** \`${s.country_iso3 || "—"}\` · \`${s.family || "—"}\``);
    lines.push(`- **Clase Causal / Veredicto Calidad:** \`Tipo ${s.causal_class || "?"}\` · \`${s.verdict || "—"}\``);
    lines.push(`- **Tramo analizado:** \`[${fmtYear(m.t_start)}, ${fmtYear(m.t_end)}]\` (N = \`${m.n_obs ?? "—"}\`, Span = \`${fmtNum(m.span_yr, 2)} yr\`, recortado = \`${Boolean(m.is_window_cropped)}\`)`);
    lines.push(`- **Plano y Ejes:** \`${m.plane_id || "—"}\` (\`${m.pair_mode || "—"}\`) · \`${(m.axis_labels || []).join(" vs ")}\``);
    lines.push("");

    lines.push("## 1. Parámetros Activos");
    lines.push("```json");
    lines.push(
      JSON.stringify(
        {
          surrogate_speed: req.surrogate_speed,
          modified_params: m.modified_params || [],
          overrides: req.overrides || {},
        },
        null,
        2
      )
    );
    lines.push("```");
    lines.push("");

    lines.push("## 2. Veredicto Físico y KPIs");
    lines.push("| Métrica | Valor |");
    lines.push("| :--- | :--- |");
    lines.push(`| Ciclo confirmado | ${v.cycle_detected ? "**SÍ**" : "NO"} |`);
    lines.push(`| Régimen físico | \`${v.wsindy_physical_regime || v.regime_class || "—"}\` |`);
    lines.push(`| Biblioteca seleccionada | \`${v.selected_library || "—"}\` |`);
    lines.push(`| BIC seleccionado / N_eff | \`${fmtNum(v.selected_bic, 4)}\` / \`${fmtNum(v.neff_residual_shared, 1)}\` |`);
    lines.push(`| p_GLS / T_GLS (yr) | \`${fmtPVal(v.p_gls)}\` / \`${fmtNum(v.gls_peak_period_yr, 2)} yr\` |`);
    lines.push(`| T_ODE (yr) / bag P(ℂ) | \`${fmtNum(v.wsindy_linear_period_yr, 2)} yr\` / \`${fmtPct(v.bag_prob_complex, 1)}\` |`);
    lines.push(`| Quiralidad L_z / p_chir | \`${fmtNum(v.lz_trap_conjugate ?? v.lz_trap_observed_xy, 4)}\` / \`${fmtPVal(v.chirality_p_value)}\` |`);
    lines.push(`| Winding / Cónica / Sampson | \`${fmtNum(v.winding_turns, 2)}\` / \`${v.conic_type || "—"}\` / \`${fmtNum(v.sampson_residual, 4)}\` |`);
    lines.push(`| Régimen Poincaré | \`${v.poincare_regime || "—"}\` |`);
    lines.push(`| Ajuste R² 1-paso ODE | \`${fmtNum(ov.ode_1step_r2, 4)}\` |`);
    if (hs.evaluated) {
      lines.push(`| Herradura H1c (γ / t_HAC / p) | \`${hs.horseshoe_detected ? "SÍ" : "NO"}\` (\`γ=${fmtNum(hs.gamma_d2p_di2, 3)}\`, \`t=${fmtNum(hs.t_hac, 2)}\`, \`p=${fmtPVal(hs.p_value)}\`) |`);
    }
    lines.push("");

    lines.push("## 3. Ecuación Simbólica WSINDy Seleccionada");
    if (Array.isArray(odes.selected_latex) && odes.selected_latex.length) {
      lines.push("$$");
      lines.push(odes.selected_latex.join(" \\\\\n"));
      lines.push("$$");
    }
    if (Array.isArray(odes.selected_plain) && odes.selected_plain.length) {
      lines.push("```text");
      lines.push(odes.selected_plain.join("\n"));
      lines.push("```");
    }
    lines.push("");

    const cands = Array.isArray(odes.candidate_models) ? odes.candidate_models : [];
    if (cands.length) {
      lines.push("### Modelos Candidatos (L0–L3)");
      lines.push("| Biblioteca | Umbral | k | RSS | BIC | Seleccionado | Ecuación |");
      lines.push("| :--- | ---: | ---: | ---: | ---: | :---: | :--- |");
      cands.forEach((c) => {
        const eq = Array.isArray(c.plain) ? c.plain.join("; ") : "—";
        lines.push(
          `| \`${c.library}\` | ${fmtNum(c.threshold, 2)} | ${c.k_params ?? "—"} | ${fmtNum(c.rss, 3)} | ${fmtNum(c.bic, 4)} | ${c.is_selected ? "**SÍ**" : "No"} | \`${eq}\` |`
        );
      });
      lines.push("");
    }

    const hints = Array.isArray(res.diagnostic_hints) ? res.diagnostic_hints : [];
    lines.push("## 4. Pistas Físicas de Diagnóstico");
    if (hints.length) {
      hints.forEach((h) => lines.push(`- ${h}`));
    } else {
      lines.push("- Sin pistas adicionales.");
    }
    lines.push("");

    if (sc.available && sc.sealed_values && Object.keys(sc.sealed_values).length) {
      lines.push(`## 5. Comparación con Referencia Sellada (\`${sc.source}\`)`);
      lines.push("| Métrica | Ejecución Viva | Sellado |");
      lines.push("| :--- | :--- | :--- |");
      buildSealedComparisonRows(v, sc.sealed_values).forEach((r) => {
        lines.push(`| ${r.label} | \`${r.liveText}\` | \`${r.sealedText}\` |`);
      });
      lines.push("");
    } else if (s.kind === "oracle" && s.oracle_truth) {
      lines.push("## 5. Verdad Conocida del Oráculo Sintético");
      lines.push("```json");
      lines.push(JSON.stringify(s.oracle_truth, null, 2));
      lines.push("```");
      lines.push("");
    }

    const fname = `politopus_diag_${safeFileId(s.tensor_id)}_${makeTimestamp()}.md`;
    triggerDownload(fname, lines.join("\n"), "text/markdown;charset=utf-8");
    showToast(`Informe exportado: ${fname}`, "success");
  }

  function exportJson() {
    if (!state.analysis || !state.series) {
      showToast("Ejecuta primero 'Aplicar Motor PoliTopus' para exportar el JSON.", "warn");
      return;
    }
    const snapshot = {
      exported_at: new Date().toISOString(),
      request: state.lastAnalyzeRequest,
      series_summary: {
        kind: state.series.kind,
        tensor_id: state.series.tensor_id,
        country_iso3: state.series.country_iso3,
        family: state.series.family,
        clock_type: state.series.clock_type,
        causal_class: state.series.causal_class,
        verdict: state.series.verdict,
        n_obs: state.series.n_obs,
        t_min: state.series.t_min,
        t_max: state.series.t_max,
        oracle_truth: state.series.oracle_truth || null,
      },
      analysis: state.analysis,
    };
    const fname = `politopus_diag_${safeFileId(state.series.tensor_id)}_${makeTimestamp()}.json`;
    triggerDownload(fname, JSON.stringify(snapshot, null, 2), "application/json;charset=utf-8");
    showToast(`Snapshot JSON exportado: ${fname}`, "success");
  }

  /* ==========================================================================
     EVENT WIRING
     ========================================================================== */

  function bindEvents() {
    // Top bar actions
    $("btn-analyze")?.addEventListener("click", runAnalysis);
    $("btn-invite-run")?.addEventListener("click", runAnalysis);
    $("btn-reset-canonical")?.addEventListener("click", resetToCanonical);
    $("btn-export-md")?.addEventListener("click", exportMarkdown);
    $("btn-export-json")?.addEventListener("click", exportJson);

    $("btn-toggle-sidebar")?.addEventListener("click", () => {
      $("sidebar")?.classList.toggle("sidebar-hidden");
      window.setTimeout(() => window.PoliTopusCharts?.resizeAllVisible(), 120);
    });

    // Keyboard shortcut Ctrl+Enter / Cmd+Enter
    document.addEventListener("keydown", (ev) => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {
        ev.preventDefault();
        runAnalysis();
      }
    });

    // Collapsible sidebar sections
    document.querySelectorAll(".section-toggle").forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetId = btn.getAttribute("data-target");
        const body = $(targetId);
        if (!body) return;
        const collapsed = body.classList.toggle("collapsed");
        btn.setAttribute("aria-expanded", String(!collapsed));
        const chev = btn.querySelector(".chevron");
        if (chev) chev.textContent = collapsed ? "▸" : "▾";
      });
    });

    // Paso 1 source tabs
    document.querySelectorAll("[data-source-tab]").forEach((tabBtn) => {
      tabBtn.addEventListener("click", () => {
        const tab = tabBtn.getAttribute("data-source-tab");
        state.sourceTab = tab;
        document.querySelectorAll("[data-source-tab]").forEach((b) => {
          const act = b.getAttribute("data-source-tab") === tab;
          b.classList.toggle("active", act);
          b.setAttribute("aria-selected", String(act));
        });
        document.querySelectorAll(".source-pane").forEach((p) => {
          p.classList.toggle("active", p.id === `source-pane-${tab}`);
        });
      });
    });

    // Preset filter
    $("preset-filter-input")?.addEventListener("input", (e) => {
      renderPresets(e.target.value);
    });

    // Catalog filters
    ["cat-country", "cat-family", "cat-clock"].forEach((id) => {
      $(id)?.addEventListener("change", filterCatalogTensors);
    });
    $("cat-search")?.addEventListener("input", filterCatalogTensors);
    $("cat-tensor-select")?.addEventListener("dblclick", () => {
      const tid = $("cat-tensor-select").value;
      if (tid) loadCanonicalSeries(tid, null);
    });
    $("btn-load-selected-tensor")?.addEventListener("click", () => {
      const tid = $("cat-tensor-select")?.value;
      if (tid) loadCanonicalSeries(tid, null);
    });

    // Oracle controls
    $("oracle-select")?.addEventListener("change", (e) => {
      applyOraclePresetDefaults(e.target.value);
    });
    const bindOracleSlider = (id, key, fmt) => {
      $(id)?.addEventListener("input", (e) => {
        const val = Number(e.target.value);
        state.oracleParams[key] = val;
        const valEl = $(`${id}-val`);
        if (valEl) valEl.textContent = fmt(val);
      });
    };
    bindOracleSlider("oracle-r-cycles", "r_cycles", (v) => v.toFixed(1));
    bindOracleSlider("oracle-zeta", "zeta", (v) => v.toFixed(2));
    bindOracleSlider("oracle-n-obs", "n_obs", (v) => String(Math.round(v)));
    bindOracleSlider("oracle-span-yr", "span_yr", (v) => String(Math.round(v)));

    $("oracle-seed")?.addEventListener("change", (e) => {
      const v = parseInt(e.target.value, 10);
      if (Number.isFinite(v)) state.oracleParams.seed = v;
    });
    $("btn-random-seed")?.addEventListener("click", () => {
      const rnd = Math.floor(10000000 + Math.random() * 89999999);
      state.oracleParams.seed = rnd;
      if ($("oracle-seed")) $("oracle-seed").value = String(rnd);
    });
    $("btn-generate-oracle")?.addEventListener("click", loadOracleSeries);

    // Paso 2 Dual range & numeric inputs
    const onWindowChange = (newStart, newEnd) => {
      if (!state.series) return;
      const tMin = state.series.t_min;
      const tMax = state.series.t_max;
      let a = Math.max(tMin, Math.min(tMax, newStart));
      let b = Math.max(tMin, Math.min(tMax, newEnd));
      if (a > b) [a, b] = [b, a];
      state.window = { tStart: a, tEnd: b };
      syncWindowInputsFromState();
      updateWindowStatsAndWarnings();
      updateModeBadge(null);
      renderPhase1Chart();
    };

    $("range-t-start")?.addEventListener("input", (e) => {
      const val = Number(e.target.value);
      onWindowChange(Math.min(val, state.window.tEnd), state.window.tEnd);
    });
    $("range-t-end")?.addEventListener("input", (e) => {
      const val = Number(e.target.value);
      onWindowChange(state.window.tStart, Math.max(val, state.window.tStart));
    });
    $("input-t-start")?.addEventListener("change", (e) => {
      const val = Number(e.target.value);
      if (isNum(val)) onWindowChange(val, state.window.tEnd);
    });
    $("input-t-end")?.addEventListener("change", (e) => {
      const val = Number(e.target.value);
      if (isNum(val)) onWindowChange(state.window.tStart, val);
    });

    // Quick window presets
    document.querySelectorAll("[data-window-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!state.series) return;
        const mode = btn.getAttribute("data-window-preset");
        const { t_min, t_max } = state.series;
        if (mode === "full") onWindowChange(t_min, t_max);
        else if (mode === "post1945") onWindowChange(Math.max(t_min, 1945.0), t_max);
        else if (mode === "post1980") onWindowChange(Math.max(t_min, 1980.0), t_max);
        else if (mode === "pre1996") onWindowChange(t_min, Math.min(t_max, 1995.75));
      });
    });

    // Apply Plotly zoom to window
    $("btn-use-zoom")?.addEventListener("click", () => {
      if (!state.zoomPending) return;
      const { x0, x1 } = state.zoomPending;
      state.zoomPending = null;
      $("btn-use-zoom")?.classList.add("hidden");
      onWindowChange(x0, x1);
      showToast(`Tramo actualizado a [${x0.toFixed(2)}, ${x1.toFixed(2)}].`, "success");
    });

    // Phase 1 visual toggles
    const bindVisualOpt = (id, key) => {
      $(id)?.addEventListener("change", (e) => {
        state.visualOpts[key] = Boolean(e.target.checked);
        renderPhase1Chart();
      });
    };
    bindVisualOpt("opt-show-se", "showSE");
    bindVisualOpt("opt-show-cabinets", "showCabinets");
    bindVisualOpt("opt-show-pelt", "showPelt");
    bindVisualOpt("opt-zscore", "zScore");
    bindVisualOpt("opt-overlay-spline", "showSpline");
    bindVisualOpt("opt-overlay-ode", "showOde1Step");

    // Paso 3 Tuning knobs
    document.querySelectorAll("[data-surrogate-speed]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.surrogateSpeed = btn.getAttribute("data-surrogate-speed");
        document.querySelectorAll("[data-surrogate-speed]").forEach((b) => {
          b.classList.toggle("active", b.getAttribute("data-surrogate-speed") === state.surrogateSpeed);
        });
        updateModeBadge(null);
      });
    });

    $("knob-ch0")?.addEventListener("change", (e) => {
      state.selectedChannels[0] = e.target.value;
      updateChannelLockWarning();
      updateModeBadge(null);
      if (state.series) {
        renderChannelMetaStrip(state.series);
        renderPhase1Chart();
      }
    });
    $("knob-ch1")?.addEventListener("change", (e) => {
      state.selectedChannels[1] = e.target.value;
      updateChannelLockWarning();
      updateModeBadge(null);
      if (state.series) {
        renderChannelMetaStrip(state.series);
        renderPhase1Chart();
      }
    });
    $("knob-use-raw")?.addEventListener("change", (e) => {
      state.overrides.use_raw_instead_of_unbounded = Boolean(e.target.checked);
      updateModeBadge(null);
      renderPhase1Chart();
    });
    $("knob-pair-mode")?.addEventListener("change", (e) => {
      state.overrides.pair_mode = e.target.value || null;
      updateModeBadge(null);
    });
    $("knob-noise-regime")?.addEventListener("change", (e) => {
      state.overrides.noise_regime = e.target.value || "GSJS";
      updateModeBadge(null);
    });

    const bindKnobSlider = (id, key, fmt, postFn) => {
      $(id)?.addEventListener("input", (e) => {
        const val = Number(e.target.value);
        state.overrides[key] = val;
        const valEl = $(`${id}-val`);
        if (valEl) valEl.textContent = fmt(val);
        updateModeBadge(null);
        if (typeof postFn === "function") postFn();
      });
    };
    bindKnobSlider("knob-spline-lambda", "spline_lambda_scale", (v) => v.toFixed(1));
    bindKnobSlider("knob-wsindy-ntest", "wsindy_n_test_funcs", (v) => String(Math.round(v)));
    bindKnobSlider("knob-wsindy-support", "wsindy_support_frac", (v) => v.toFixed(2));
    bindKnobSlider("knob-wsindy-min-nobs", "wsindy_min_nobs", (v) => String(Math.round(v)), updateWindowStatsAndWarnings);
    bindKnobSlider("knob-gls-min-cycles", "gls_min_cycles_in_span", (v) => v.toFixed(2));
    bindKnobSlider("knob-gls-nyquist", "gls_nyquist_factor", (v) => v.toFixed(2));

    $("knob-stlsq-thresholds")?.addEventListener("change", (e) => {
      const parsed = parseThresholds(e.target.value);
      state.overrides.wsindy_stlsq_thresholds = parsed;
      e.target.value = parsed.join(", ");
      updateModeBadge(null);
    });
    document.querySelectorAll("[data-stlsq-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.getAttribute("data-stlsq-preset");
        const parsed = parseThresholds(val);
        state.overrides.wsindy_stlsq_thresholds = parsed;
        if ($("knob-stlsq-thresholds")) $("knob-stlsq-thresholds").value = parsed.join(", ");
        updateModeBadge(null);
      });
    });

    $("knob-compute-wwz")?.addEventListener("change", (e) => {
      state.overrides.compute_wwz = Boolean(e.target.checked);
      updateModeBadge(null);
    });
    $("knob-eval-horseshoe")?.addEventListener("change", (e) => {
      state.overrides.run_exploratory_extremes = Boolean(e.target.checked);
      updateModeBadge(null);
    });

    // Phase portrait local toggles
    const bindPhaseOpt = (id, key) => {
      $(id)?.addEventListener("change", (e) => {
        state.phaseOpts[key] = Boolean(e.target.checked);
        if (state.analysis) renderPhasePortraitPanel(state.analysis);
      });
    };
    bindPhaseOpt("phase-opt-vf", "showVectorField");
    bindPhaseOpt("phase-opt-conic", "showConic");
    bindPhaseOpt("phase-opt-raw", "showRaw");
    bindPhaseOpt("phase-opt-arrows", "showArrows");

    // ODE preview reset button
    $("btn-ode-reset-selected")?.addEventListener("click", () => {
      state.previewCandidateIdx = null;
      if (state.analysis) renderSymbolicOdePanel(state.analysis);
    });

    // Deep-diagnostics dock tabs
    document.querySelectorAll("[data-dock-tab]").forEach((tabBtn) => {
      tabBtn.addEventListener("click", () => {
        const tab = tabBtn.getAttribute("data-dock-tab");
        state.activeDockTab = tab;
        document.querySelectorAll("[data-dock-tab]").forEach((b) => {
          const act = b.getAttribute("data-dock-tab") === tab;
          b.classList.toggle("active", act);
          b.setAttribute("aria-selected", String(act));
        });
        document.querySelectorAll(".dock-pane").forEach((pane) => {
          pane.classList.toggle("active", pane.id === `dock-pane-${tab}`);
        });
        renderActiveDockChart();
        window.setTimeout(() => window.PoliTopusCharts?.resizeAllVisible(), 40);
      });
    });

    // GLS axis toggle (period vs freq)
    document.querySelectorAll("[data-gls-axis]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.glsAxisMode = btn.getAttribute("data-gls-axis");
        document.querySelectorAll("[data-gls-axis]").forEach((b) => {
          b.classList.toggle("active", b.getAttribute("data-gls-axis") === state.glsAxisMode);
        });
        if (state.analysis && state.activeDockTab === "gls") {
          renderActiveDockChart();
        }
      });
    });

    // Copy raw JSON
    $("btn-copy-raw-json")?.addEventListener("click", async () => {
      if (!state.analysis) return;
      try {
        await navigator.clipboard.writeText(JSON.stringify(state.analysis, null, 2));
        showToast("JSON del motor copiado al portapapeles.", "success");
      } catch (_) {
        showToast("No se pudo acceder al portapapeles. Usa 'Exportar JSON'.", "warn");
      }
    });

    // Workspace tab switcher: Motor Diagnóstico vs Física B (Sandbox 4P + Oráculos)
    document.querySelectorAll("[data-workspace-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tab = btn.getAttribute("data-workspace-tab") || "diagnostic";
        switchWorkspaceTab(tab);
      });
    });

    // Physics B chart sub-mode toggles
    document.querySelectorAll("[data-pb-wear-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const m = btn.getAttribute("data-pb-wear-mode") || "trajectories";
        state.physicsB.wearMode = m;
        document.querySelectorAll("[data-pb-wear-mode]").forEach((b) => b.classList.toggle("active", b === btn));
        if (state.physicsB.data) {
          window.PoliTopusCharts?.renderPhysicsBWithinTermWear("chart-pb-wear", state.physicsB.data.within_term_wear, m);
        }
      });
    });

    document.querySelectorAll("[data-pb-haz-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const m = btn.getAttribute("data-pb-haz-mode") || "hazard";
        state.physicsB.hazMode = m;
        document.querySelectorAll("[data-pb-haz-mode]").forEach((b) => b.classList.toggle("active", b === btn));
        if (state.physicsB.data) {
          window.PoliTopusCharts?.renderPhysicsBHazardAndVote(
            "chart-pb-hazard",
            state.physicsB.data.alternation_hazard,
            state.physicsB.data.vote_loss,
            m
          );
        }
      });
    });

    document.querySelectorAll("[data-pb-era-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const m = btn.getAttribute("data-pb-era-mode") || "km";
        state.physicsB.eraMode = m;
        document.querySelectorAll("[data-pb-era-mode]").forEach((b) => b.classList.toggle("active", b === btn));
        if (state.physicsB.data) {
          window.PoliTopusCharts?.renderPhysicsBPrePost1996("chart-pb-era", state.physicsB.data.pre_post_1996_contrast, m);
        }
      });
    });

    $("pb-btn-reload-oracle")?.addEventListener("click", () => {
      const sVal = parseInt($("pb-oracle-seed")?.value || "20261130", 10);
      state.physicsB.seed = Number.isFinite(sVal) ? sVal : 20261130;
      loadPhysicsBTarget(state.physicsB.activeTarget);
    });

    // Window resize
    let resizeTimer = null;
    window.addEventListener("resize", () => {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(() => window.PoliTopusCharts?.resizeAllVisible(), 120);
    });
  }

  /* ==========================================================================
     FISICA B TAB CONTROLLER (SANDBOX 4P + SYNTHETIC ORACLES)
     ========================================================================== */

  function switchWorkspaceTab(tab) {
    state.workspaceTab = tab === "physics-b" ? "physics-b" : "diagnostic";
    const isPB = state.workspaceTab === "physics-b";

    document.querySelectorAll("[data-workspace-tab]").forEach((b) => {
      const active = b.getAttribute("data-workspace-tab") === state.workspaceTab;
      b.classList.toggle("active", active);
      b.setAttribute("aria-selected", active ? "true" : "false");
    });

    $("diagnostic-workspace")?.classList.toggle("hidden", isPB);
    $("diagnostic-workspace")?.classList.toggle("active", !isPB);
    $("physics-b-workspace")?.classList.toggle("hidden", !isPB);
    $("physics-b-workspace")?.classList.toggle("active", isPB);
    $("pb-global-lock-pill")?.classList.toggle("hidden", !isPB);
    document.querySelector(".workspace-shell")?.classList.toggle("mode-physics-b", isPB);

    if (isPB) {
      ensurePhysicsBLoaded();
    }
    window.setTimeout(() => window.PoliTopusCharts?.resizeAllVisible(), 80);
  }

  async function ensurePhysicsBLoaded() {
    if (!state.physicsB.catalog) {
      try {
        const cat = await apiFetchJson("/api/physics-b/catalog");
        state.physicsB.catalog = cat;
        renderPhysicsBSelectors(cat);
        await loadPhysicsBTarget(cat.default_target || "ESP");
      } catch (err) {
        setGlobalAlert(`Error al cargar catálogo Física B: ${err.message}`, false);
      }
    } else if (!state.physicsB.data) {
      await loadPhysicsBTarget(state.physicsB.activeTarget || "ESP");
    } else {
      window.PoliTopusCharts?.resizeAllVisible();
    }
  }

  function renderPhysicsBSelectors(cat) {
    const sbRow = $("pb-sandbox-buttons");
    const orRow = $("pb-oracle-buttons");
    if (sbRow) {
      sbRow.innerHTML = "";
      (cat.sandbox_countries || []).forEach((item) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "pb-target-btn";
        btn.setAttribute("data-pb-target", item.id);
        btn.textContent = `${item.id} · ${item.name.split(" (")[0]}`;
        btn.title = item.description || "";
        btn.addEventListener("click", () => loadPhysicsBTarget(item.id));
        sbRow.appendChild(btn);
      });
    }
    if (orRow) {
      orRow.innerHTML = "";
      (cat.synthetic_oracles || []).forEach((item) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "pb-target-btn pb-oracle-btn";
        btn.setAttribute("data-pb-target", item.id);
        btn.textContent = item.name.replace("Oráculo ", "");
        btn.title = item.description || "";
        btn.addEventListener("click", () => loadPhysicsBTarget(item.id));
        orRow.appendChild(btn);
      });
    }
  }

  async function loadPhysicsBTarget(targetId) {
    const seq = ++state.physicsB.reqSeq;
    state.physicsB.isLoading = true;
    state.physicsB.activeTarget = targetId;

    document.querySelectorAll("[data-pb-target]").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-pb-target") === targetId);
    });

    try {
      const qs = new URLSearchParams({ target: targetId, seed: String(state.physicsB.seed) });
      const data = await apiFetchJson(`/api/physics-b/inspect?${qs.toString()}`);
      if (seq !== state.physicsB.reqSeq) return;
      state.physicsB.data = data;
      renderPhysicsBView(data);
    } catch (err) {
      if (seq !== state.physicsB.reqSeq) return;
      showToast(`Física B bloqueó o falló en ${targetId}: ${err.message}`, "error");
    } finally {
      if (seq === state.physicsB.reqSeq) {
        state.physicsB.isLoading = false;
      }
    }
  }

  function renderPhysicsBView(d) {
    if (!d) return;
    if ($("pb-target-title")) $("pb-target-title").textContent = d.name || d.target_id;
    if ($("pb-target-badge")) $("pb-target-badge").textContent = d.badge || d.kind;
    if ($("pb-stratum-badge")) {
      $("pb-stratum-badge").textContent = d.term_limit_confounded ? `${d.stratum} (Límite mandato)` : d.stratum;
    }
    const fw = d.firewall_audit || {};
    if ($("pb-firewall-badge")) {
      $("pb-firewall-badge").textContent = `non_sandbox_opened = ${fw.non_sandbox_files_opened_count ?? 0} · 44 Vírgenes OK`;
    }
    if ($("pb-target-desc")) $("pb-target-desc").textContent = d.description || "";
    $("pb-seed-controls")?.classList.toggle("hidden", d.kind !== "synthetic_oracle");

    // Render KPI Cards
    const kpiGrid = $("pb-kpi-grid");
    if (kpiGrid) {
      const mp = d.marpor_forcing || {};
      const wr = d.within_term_wear || {};
      const hz = d.alternation_hazard || {};
      const vl = d.vote_loss || {};
      const pp = d.pre_post_1996_contrast || {};
      const cox = pp.cox_ph_era || {};

      const cards = [
        {
          k: "Forzamiento Centrado",
          v: `${mp.centered_sign_flips ?? "—"} giros`,
          s: `Crudo: ${mp.raw_pct_negative ?? "—"}% neg → Centrado: ${mp.centered_pct_negative ?? "—"}% neg`,
          tone: "cyan",
        },
        {
          k: "Desgaste Intraleg. (H_B1a)",
          v: wr.available && isNum(wr.mean_wear_rate_per_yr) ? `${wr.mean_wear_rate_per_yr >= 0 ? "+" : ""}${wr.mean_wear_rate_per_yr.toFixed(2)} pts/a` : "Sin EAD",
          s: wr.available ? `p_wild = ${fmtPVal(wr.p_wear_wild)} · Tipo ${wr.causal_class} (cero s·raw)` : "Solo brazos electorales Tipo A",
          tone: wr.available && isNum(wr.mean_wear_rate_per_yr) && wr.mean_wear_rate_per_yr < 0 ? "emerald" : "slate",
        },
        {
          k: "Aceleración Hooke θ₂ (H_B1b)",
          v: wr.available && isNum(wr.theta2_hooke) ? `${wr.theta2_hooke >= 0 ? "+" : ""}${wr.theta2_hooke.toFixed(2)}` : "—",
          s: wr.available ? `p = ${fmtPVal(wr.p_theta2)} · ${wr.n_mandates ?? 0} mandatos` : "Requiere serie trimestral",
          tone: wr.available && isNum(wr.theta2_hooke) && wr.theta2_hooke > 0 ? "cyan" : "slate",
        },
        {
          k: "Weibull Alternancia k (H_B2)",
          v: isNum(hz.k_weibull_hat) ? `k = ${hz.k_weibull_hat.toFixed(2)}` : "—",
          s: `${isNum(hz.k_weibull_bc) ? `k_bc=${hz.k_weibull_bc.toFixed(2)} · ` : ""}p_Markov = ${fmtPVal(hz.p_markov_sim)} · ${hz.n_alternations ?? 0}/${hz.n_transitions ?? 0} flips`,
          tone: d.term_limit_confounded ? "amber" : isNum(hz.k_weibull_hat) && hz.k_weibull_hat > 1.2 ? "emerald" : "slate",
        },
        {
          k: "Pérdida Voto ΔV_inc (H_B3)",
          v: isNum(vl.mean_delta_v_inc) ? `${vl.mean_delta_v_inc >= 0 ? "+" : ""}${vl.mean_delta_v_inc.toFixed(2)} pp` : "—",
          s: `ψ_ten=${fmtNum(vl.psi_vs_tenure, 2)} (p=${fmtPVal(vl.p_vs_tenure)}) · ψ_|E₄|=${fmtNum(vl.psi_vs_abs_e4, 2)}`,
          tone: isNum(vl.mean_delta_v_inc) && vl.mean_delta_v_inc < 0 ? "rose" : "slate",
        },
        {
          k: "Cox PH Post-1996 (H_B4)",
          v: isNum(cox.hr_era_post1996) ? `HR = ${cox.hr_era_post1996.toFixed(2)}` : "—",
          s: `β_era=${fmtNum(cox.beta_era, 3)} (p=${fmtPVal(cox.p_two_sided)}) · cens post=${((pp.censored_frac_post1996 || 0) * 100).toFixed(0)}%`,
          tone: "violet",
        },
      ];

      kpiGrid.innerHTML = cards
        .map(
          (c) => `
          <div class="kpi-card kpi-${c.tone}">
            <span class="kpi-label">${escapeHtml(c.k)}</span>
            <span class="kpi-value mono">${escapeHtml(c.v)}</span>
            <span class="kpi-sub">${escapeHtml(c.s)}</span>
          </div>`
        )
        .join("");
    }

    // Footnotes
    const corr = (d.marpor_forcing && d.marpor_forcing.sign_corrections) || [];
    if ($("pb-sign-corrections-bar")) {
      $("pb-sign-corrections-bar").textContent = corr.length
        ? `Signos corregidos (crudo → centrado): ${corr.map((c) => `${c.calendar_year ?? Math.floor(c.year)} (${c.r_cab_raw} → ${c.delta_r_centered > 0 ? "+" : ""}${c.delta_r_centered})`).join(" | ")}`
        : `Elecciones MARPOR: N=${d.marpor_forcing?.n_elections ?? 0} (${d.marpor_forcing?.year_range?.join("–") || "—"}) · Giros centrados: ${d.marpor_forcing?.centered_sign_flips ?? 0}.`;
    }
    if ($("pb-wear-note")) {
      $("pb-wear-note").textContent = d.within_term_wear?.available
        ? `Serie: ${d.within_term_wear.series_label} | Prohibido s(t)·raw_net (activo) | Pre-1996: ${fmtNum(d.within_term_wear.wear_pre1996_mean, 2)} vs Post-1996: ${fmtNum(d.within_term_wear.wear_post1996_mean, 2)} pts/año.`
        : d.within_term_wear?.note || "Sin datos trimestrales de aprobación.";
    }
    if ($("pb-hazard-note")) {
      const hz = d.alternation_hazard || {};
      const fls = isNum(hz.mean_d_flip_yr) && isNum(hz.mean_d_stay_yr)
        ? `Duración media Flip=${hz.mean_d_flip_yr}a vs Stay=${hz.mean_d_stay_yr}a | `
        : "";
      $("pb-hazard-note").textContent = `${fls}${d.vote_loss?.fix_note || ""}`;
    }
    if ($("pb-era-note")) {
      const pp = d.pre_post_1996_contrast || {};
      const cox = pp.cox_ph_era || {};
      $("pb-era-note").textContent = `Fuente: ${pp.survival_source || "—"} | Pre-1996 n=${pp.n_pre1996} (med=${pp.median_dur_pre1996_yr ?? "—"}a, cens=${((pp.censored_frac_pre1996 || 0) * 100).toFixed(0)}%) vs Post-1996 n=${pp.n_post1996} (med=${pp.median_dur_post1996_yr ?? "—"}a, cens=${((pp.censored_frac_post1996 || 0) * 100).toFixed(0)}%) | Cox β_era=${fmtNum(cox.beta_era, 3)}.`;
    }

    // Render all 4 Plotly charts
    window.PoliTopusCharts?.renderPhysicsBMarporForcing("chart-pb-marpor", d.marpor_forcing);
    window.PoliTopusCharts?.renderPhysicsBWithinTermWear("chart-pb-wear", d.within_term_wear, state.physicsB.wearMode);
    window.PoliTopusCharts?.renderPhysicsBHazardAndVote("chart-pb-hazard", d.alternation_hazard, d.vote_loss, state.physicsB.hazMode);
    window.PoliTopusCharts?.renderPhysicsBPrePost1996("chart-pb-era", d.pre_post_1996_contrast, state.physicsB.eraMode);
  }

  /* ==========================================================================
     BOOTSTRAP
     ========================================================================== */

  async function checkHealth() {
    const pill = $("health-pill");
    const txt = $("health-text");
    try {
      const h = await apiFetchJson("/api/health");
      if (pill) pill.className = "health-pill health-ok";
      const bridge = h.bridge_mode || h.engine_bridge || "OK";
      if (txt) txt.textContent = `Motor ${bridge}`;
    } catch (err) {
      if (pill) pill.className = "health-pill health-err";
      if (txt) txt.textContent = "Sin conexión";
      setGlobalAlert(`No se pudo conectar con /api/health: ${err.message}`, false);
    }
  }

  async function bootstrap() {
    bindEvents();

    if (!window.Plotly) {
      setGlobalAlert(
        "Aviso: Plotly.js no se cargó desde el CDN (cdn.plot.ly). Los datos, tablas y ecuaciones KaTeX siguen operativos, pero los gráficos interactivos requieren acceso al CDN.",
        true
      );
    }

    await Promise.all([
      checkHealth(),
      (async () => {
        try {
          const catalog = await apiFetchJson("/api/catalog");
          state.catalog = catalog;
          renderPresets("");
          populateCatalogFilters();
          populateOracles();

          // Auto-load first optimal preset so Phase 1 opens populated
          const presets = Array.isArray(catalog.presets) ? catalog.presets : [];
          if (presets.length > 0) {
            const first = presets[0];
            state.activePresetId = first.id || first.tensor_id;
            const recWin =
              Array.isArray(first.recommended_window) && first.recommended_window.length === 2
                ? first.recommended_window
                : null;
            await loadCanonicalSeries(first.tensor_id, recWin);
          } else if (Array.isArray(catalog.tensors) && catalog.tensors.length > 0) {
            await loadCanonicalSeries(catalog.tensors[0].tensor_id, null);
          }
        } catch (err) {
          setGlobalAlert(`Error al cargar el catálogo (/api/catalog): ${err.message}`, false);
          if ($("presets-container")) {
            $("presets-container").innerHTML = `<div class="skeleton-loader">No se pudo cargar el catálogo.</div>`;
          }
        }
      })(),
    ]);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootstrap);
  } else {
    bootstrap();
  }
})();
