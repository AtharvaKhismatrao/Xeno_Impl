/* ============================================================
   Sentinel SPA — vanilla JS, no framework, no build step.
   ============================================================ */
"use strict";

const API = "/api";
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const state = {
  templates: [],
  countries: [],
  dataset: "customers",
  file: null,
  csvHeaders: [],     // actual column names read from the uploaded CSV
  columnMap: {},      // {csv_col → template_col} mapping chosen by user
  issues: [],
  issueFilter: "all",
};

/* ---- Flaw 4: human-readable labels for every rule code ---- */
const RULE_LABELS = {
  "phone.length":      "Phone number has the wrong number of digits for this country",
  "phone.format":      "Phone number format doesn't match this country's pattern",
  "phone.country":     "Unrecognised country code — cannot validate phone number",
  "date.format":       "Date/time doesn't match any accepted format",
  "date.future":       "Date is in the future (future dates not allowed)",
  "date.min":          "Date is earlier than the minimum allowed",
  "date.max":          "Date is later than the maximum allowed",
  "required":          "Required field is empty or missing",
  "duplicate":         "Duplicate value — must be unique across the file",
  "enum.invalid":      "Value is not in the list of allowed options",
  "string.too_short":  "Text is too short (below minimum length)",
  "string.too_long":   "Text is too long (exceeds maximum length)",
  "string.pattern":    "Text doesn't match the required pattern",
  "integer.invalid":   "Expected a whole number",
  "integer.min":       "Number is below the minimum allowed value",
  "integer.max":       "Number exceeds the maximum allowed value",
  "decimal.invalid":   "Expected a decimal number (e.g. 1234.56)",
  "decimal.min":       "Amount is below the minimum allowed",
  "decimal.max":       "Amount exceeds the maximum allowed",
  "email.format":      "Email address format is invalid",
  "currency.invalid":  "Not a recognised ISO-4217 currency code",
  "country.invalid":   "Not a recognised ISO-2 country code",
  "boolean.invalid":   "Expected yes/no, true/false, or 1/0",
};

/* ---------------- helpers ---------------- */
const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n) => (n ?? 0).toLocaleString("en-US");
const fmtBytes = (b) => {
  if (b == null) return "";
  if (b < 1024) return `${b} B`;
  if (b < 1048576) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / 1048576).toFixed(1)} MB`;
};
async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
}
function show(view) {
  ["view-upload", "view-processing", "view-results"].forEach((v) =>
    $("#" + v).classList.toggle("hidden", v !== view));
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function parseCsvHeaderRow(line) {
  const headers = [];
  let value = "";
  let inQuotes = false;

  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        value += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
      continue;
    }

    if (ch === "," && !inQuotes) {
      headers.push(value.trim().replace(/^['"]|['"]$/g, ""));
      value = "";
      continue;
    }

    value += ch;
  }

  headers.push(value.trim().replace(/^['"]|['"]$/g, ""));
  return headers.filter((h) => h.length > 0);
}

/* ---------------- init ---------------- */
async function init() {
  checkHealth();
  try {
    const [templates, countries] = await Promise.all([
      getJSON(`${API}/config/templates`),
      getJSON(`${API}/config/countries`),
    ]);
    state.templates = templates;
    state.countries = countries;
    renderDatasetCards();
    renderCountrySelect();
    renderRules();
    updateCountryHint();
  } catch (e) {
    $("#upload-error").textContent = "Could not load configuration: " + e.message;
  }
  wireUploadControls();
  loadJobs();
}

async function checkHealth() {
  const el = $("#api-status");
  try {
    const h = await getJSON(`${API}/health`);
    el.classList.add("ok");
    $("#api-status-text").textContent = `API · v${h.version}`;
  } catch {
    el.classList.add("down");
    $("#api-status-text").textContent = "API offline";
  }
}

/* ---------------- dataset + config rendering ---------------- */
function renderDatasetCards() {
  $("#dataset-cards").innerHTML = state.templates
    .map((t) => `
      <div class="ds-card ${t.key === state.dataset ? "active" : ""}" data-key="${t.key}">
        <div class="ds-name">${esc(t.label)}</div>
        <div class="ds-desc">${esc(t.description)}</div>
        <div class="ds-meta">${t.fields.length} fields · key: ${esc(t.primary_key || "—")}</div>
      </div>`)
    .join("");
  $$(".ds-card").forEach((c) =>
    c.addEventListener("click", () => {
      state.dataset = c.dataset.key;
      renderDatasetCards();
      renderRules();
      // Re-check mapping when dataset type changes (Flaw 5)
      checkColumnMapping();
    }));
}

function renderCountrySelect() {
  $("#country-select").innerHTML = state.countries
    .map((c) => `<option value="${c.iso2}" ${c.iso2 === "IN" ? "selected" : ""}>${esc(c.name)} (${c.dialing_code})</option>`)
    .join("");
  $("#country-select").addEventListener("change", updateCountryHint);
}

function updateCountryHint() {
  const c = state.countries.find((x) => x.iso2 === $("#country-select").value);
  $("#country-hint").textContent = c
    ? `${c.name}: expects ${c.national_lengths.join("/")} national digits · e.g. ${c.example}`
    : "";
}

function renderRules() {
  const t = state.templates.find((x) => x.key === state.dataset);
  if (!t) return;
  $("#rules-dataset-label").textContent = t.label;
  const rows = t.fields
    .map((f) => {
      const flags = [];
      if (f.required) flags.push('<span class="tag req">required</span>');
      if (f.unique) flags.push('<span class="tag uniq">unique</span>');
      return `<tr>
        <td><strong>${esc(f.name)}</strong></td>
        <td><span class="tag type">${esc(f.type)}</span></td>
        <td>${flags.join(" ") || "—"}</td>
        <td>${esc(describeRules(f))}</td>
      </tr>`;
    })
    .join("");
  $("#rules-table-wrap").innerHTML = `
    <table class="rules-table">
      <thead><tr><th>Field</th><th>Type</th><th>Constraints</th><th>Rules</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>`;
}

function describeRules(f) {
  const r = f.rules || {};
  const parts = [];
  if (f.type === "phone") parts.push(r.country_field ? `country from '${r.country_field}'` : `country = ${r.default_country || "default"}`);
  if (r.values) parts.push(`one of: ${r.values.join(", ")}`);
  if (r.formats) parts.push(`formats: ${r.formats.length}`);
  if (r.allow_future === false) parts.push("no future dates");
  if (r.min != null) parts.push(`min ${r.min}`);
  if (r.max != null) parts.push(`max ${r.max}`);
  if (r.regex) parts.push(`pattern`);
  if (r.min_length) parts.push(`≥ ${r.min_length} chars`);
  return parts.join(" · ") || "format & integrity checks";
}

/* ---------------- upload controls ---------------- */
function wireUploadControls() {
  const dz = $("#dropzone");
  const input = $("#file-input");
  dz.addEventListener("click", () => input.click());
  dz.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") input.click(); });
  dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    if (e.dataTransfer.files.length) setFile(e.dataTransfer.files[0]);
  });
  input.addEventListener("change", () => { if (input.files.length) setFile(input.files[0]); });

  $("#load-sample").addEventListener("click", loadSample);
  $("#validate-btn").addEventListener("click", submitJob);
  $("#new-run-btn").addEventListener("click", resetToUpload);
  $("#refresh-jobs").addEventListener("click", loadJobs);
  $$("#issue-filters .chip").forEach((ch) =>
    ch.addEventListener("click", () => {
      state.issueFilter = ch.dataset.sev;
      $$("#issue-filters .chip").forEach((c) => c.classList.toggle("active", c === ch));
      renderIssues();
    }));
}

/* ---- Flaw 5: read CSV headers client-side to enable column mapping ---- */
async function readCsvHeaders(file) {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      const firstLine = ((e.target.result || "").split(/\r?\n/)[0] || "").replace(/^\uFEFF/, "");
      resolve(parseCsvHeaderRow(firstLine));
    };
    reader.onerror = () => resolve([]);
    reader.readAsText(file.slice(0, 8192));
  });
}

async function setFile(file) {
  state.file = file;
  state.columnMap = {};
  state.csvHeaders = [];
  $("#dz-file").textContent = `✓ ${file.name} (${fmtBytes(file.size)})`;
  $("#validate-btn").disabled = false;
  $("#upload-error").textContent = "";

  const headers = await readCsvHeaders(file);
  state.csvHeaders = headers;
  checkColumnMapping();
}

function checkColumnMapping() {
  const template = state.templates.find((t) => t.key === state.dataset);
  if (!template || !state.csvHeaders.length) {
    renderColumnMapUI(null, [], []);
    return;
  }
  const csvLower = new Set(state.csvHeaders.map((h) => h.toLowerCase()));
  const missingFields = template.fields
    .map((f) => f.name)
    .filter((f) => !csvLower.has(f.toLowerCase()));

  if (!missingFields.length) {
    state.columnMap = {};
    renderColumnMapUI(null, [], []);
    return;
  }
  renderColumnMapUI(template, missingFields, state.csvHeaders);
}

function renderColumnMapUI(template, missingFields, csvHeaders) {
  const container = $("#col-map-section");
  if (!template || !missingFields.length) {
    container.innerHTML = "";
    container.classList.add("hidden");
    return;
  }
  container.classList.remove("hidden");
  const rows = missingFields.map((field) => {
    // Pre-select a CSV header that looks similar (case-insensitive / partial match)
    const guessed = csvHeaders.find(
      (h) => h.toLowerCase() === field.toLowerCase() ||
             h.toLowerCase().replace(/[^a-z0-9]/g, "") === field.toLowerCase().replace(/[^a-z0-9]/g, "")
    ) || "";
    const opts = csvHeaders
      .map((h) => `<option value="${esc(h)}" ${h === guessed ? "selected" : ""}>${esc(h)}</option>`)
      .join("");
    return `<div class="col-map-row">
      <span class="col-map-target"><strong>${esc(field)}</strong></span>
      <span class="col-map-arrow">←</span>
      <select class="input col-map-select" data-field="${esc(field)}">
        <option value="">— not in my file —</option>
        ${opts}
      </select>
    </div>`;
  }).join("");
  container.innerHTML = `<div class="col-map-card">
    <div class="col-map-header">
      <span class="col-map-icon">⚠️</span>
      <div>
        <strong>Column name mismatch — map your headers</strong>
        <p class="muted small">Your CSV uses different column names. Tell us which CSV column maps to each expected field.</p>
      </div>
    </div>
    <div class="col-map-grid">${rows}</div>
  </div>`;
  $$(".col-map-select").forEach((sel) => sel.addEventListener("change", updateColumnMap));
  updateColumnMap();
}

function updateColumnMap() {
  const map = {};
  $$(".col-map-select").forEach((sel) => {
    if (sel.value) map[sel.value] = sel.dataset.field;
  });
  state.columnMap = map;
}

async function loadSample() {
  try {
    const text = await (await fetch(`${API}/config/sample/${state.dataset}`)).text();
    setFile(new File([text], `${state.dataset}_sample.csv`, { type: "text/csv" }));
  } catch (e) {
    $("#upload-error").textContent = "Could not load sample: " + e.message;
  }
}

async function submitJob() {
  if (!state.file) return;
  const btn = $("#validate-btn");
  btn.disabled = true;
  btn.textContent = "Uploading…";
  $("#upload-error").textContent = "";
  try {
    const fd = new FormData();
    fd.append("file", state.file);
    fd.append("dataset_type", state.dataset);
    fd.append("default_country", $("#country-select").value);
    fd.append("chunk_size", $("#chunk-size").value || "50000");
    // Flaw 5: include column mapping if the user set one
    if (state.columnMap && Object.keys(state.columnMap).length) {
      fd.append("column_map", JSON.stringify(state.columnMap));
    }
    const r = await fetch(`${API}/uploads`, { method: "POST", body: fd });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
    const job = await r.json();
    $("#proc-filename").textContent = job.filename;
    ["#pc-total", "#pc-valid", "#pc-invalid"].forEach((s) => ($(s).textContent = "0"));
    show("view-processing");
    pollJob(job.id);
  } catch (e) {
    $("#upload-error").textContent = "Upload failed: " + e.message;
  } finally {
    btn.disabled = false;
    btn.textContent = "Validate & process";
  }
}

async function pollJob(id) {
  let job;
  try {
    job = await getJSON(`${API}/jobs/${id}`);
  } catch {
    return setTimeout(() => pollJob(id), 1000);
  }
  $("#pc-total").textContent = fmt(job.total_rows);
  $("#pc-valid").textContent = fmt(job.valid_rows);
  $("#pc-invalid").textContent = fmt(job.invalid_rows);
  if (job.status === "completed" || job.status === "failed") {
    renderResults(job);
    loadJobs();
  } else {
    setTimeout(() => pollJob(id), 700);
  }
}

function resetToUpload() {
  state.file = null;
  state.csvHeaders = [];
  state.columnMap = {};
  $("#dz-file").textContent = "";
  $("#file-input").value = "";
  $("#validate-btn").disabled = true;
  renderColumnMapUI(null, [], []);
  show("view-upload");
}

/* ---------------- results ---------------- */
function renderResults(job) {
  show("view-results");
  if (job.status === "failed") {
    $("#stat-cards").innerHTML =
      `<div class="card" style="grid-column:1/-1"><h3 class="section-title">❌ Validation failed</h3>
       <p class="muted">${esc(job.error || "Unknown error")}</p></div>`;
    ["#severity-bars", "#column-bars", "#downloads", "#chunk-list"].forEach((s) => ($(s).innerHTML = ""));
    $("#issues-table").querySelector("tbody").innerHTML = "";
    $("#preview-table").querySelector("thead").innerHTML = "";
    $("#preview-table").querySelector("tbody").innerHTML = "";
    $("#res-filename").textContent = job.filename;
    $("#res-dataset").textContent = job.dataset_type;
    $("#res-time").textContent = "";
    return;
  }
  const s = job.summary || {};
  const t = s.totals || {};
  const totalRows = t.total_rows || 0;
  $("#res-filename").textContent = job.filename;
  $("#res-dataset").textContent = `${job.dataset_type} · default ${job.default_country}`;
  $("#res-time").textContent = `processed in ${s.processing_seconds ?? "?"}s`;

  // Flaw 1: quality score gets a color class based on the score value
  const score = t.quality_score ?? 0;
  const qualityCls = score >= 90 ? "quality-good" : score >= 60 ? "quality-ok" : "quality-bad";
  $("#stat-cards").innerHTML = [
    [qualityCls, `${score}%`, "Quality score"],
    ["", fmt(totalRows), "Total rows"],
    ["", fmt(t.valid_rows), "Valid"],
    ["", fmt(t.invalid_rows), "Rejected"],
    ["", fmt(t.rows_with_warnings), "With warnings"],
    ["", fmt(s.chunks?.count), "Output chunks"],
  ].map(([cls, val, label]) =>
    `<div class="stat ${cls}"><div class="stat-val">${val}</div><div class="stat-label">${label}</div></div>`).join("");

  // Flaw 3: normalization banner — warn when info-level changes are significant
  renderNormalizationBanner(s.issues_by_severity || {}, totalRows);

  renderSeverityBars(s.issues_by_severity || {});
  // Flaw 2: pass total rows so column bars show percentage
  renderColumnBars(s.issues_by_column || {}, totalRows);
  renderDownloads(job, s);
  renderChunks(job, s);

  state.issues = s.sample_issues || [];
  state.issueFilter = "all";
  $$("#issue-filters .chip").forEach((c) => c.classList.toggle("active", c.dataset.sev === "all"));
  renderIssues();
  loadPreview(job);
}

/* Flaw 3: normalization banner */
function renderNormalizationBanner(sevCounts, totalRows) {
  const container = $("#normalization-banner");
  const infoCount = sevCounts.info || 0;
  if (!infoCount || !totalRows || infoCount / totalRows < 0.02) {
    container.innerHTML = "";
    return;
  }
  const pct = Math.round((infoCount / totalRows) * 100);
  container.innerHTML = `<div class="info-banner">
    <strong>Auto-corrections applied:</strong> ${fmt(infoCount)} values (${pct}% of rows) were automatically
    normalised — phone numbers to E.164 format (+CC NNN…), dates to ISO-8601, and text casing adjusted.
    <strong>Please review the cleaned file before importing to Xeno</strong> to confirm these changes look correct.
  </div>`;
}

function renderSeverityBars(sev) {
  const order = [["error", "Errors"], ["warning", "Warnings"], ["info", "Normalised (auto-fixed)"]];
  const max = Math.max(1, ...order.map(([k]) => sev[k] || 0));
  $("#severity-bars").innerHTML = order.map(([k, label]) =>
    barRow(label, sev[k] || 0, max, k)).join("");
}

/* Flaw 2: column bars show percentage of affected rows */
function renderColumnBars(cols, totalRows) {
  const entries = Object.entries(cols).slice(0, 6);
  if (!entries.length) { $("#column-bars").innerHTML = '<p class="muted small">No column-level issues 🎉</p>'; return; }
  const max = Math.max(1, ...entries.map(([, v]) => v));
  $("#column-bars").innerHTML = entries.map(([k, v]) => {
    const pct = totalRows ? Math.round((v / totalRows) * 100) : null;
    const label = pct !== null ? `${k} (${pct}% of rows)` : k;
    return barRow(label, v, max, "col");
  }).join("");
}

function barRow(label, val, max, cls) {
  const pct = Math.round((val / max) * 100);
  return `<div class="bar-row">
    <span class="bar-label" title="${esc(label)}">${esc(label)}</span>
    <span class="bar-track"><span class="bar-fill ${cls}" style="width:${pct}%"></span></span>
    <span class="bar-val">${fmt(val)}</span>
  </div>`;
}

function renderDownloads(job, s) {
  const base = `${API}/jobs/${job.id}/download`;
  const items = [
    ["📄", "Cleaned CSV", `${fmt(job.valid_rows)} valid rows, normalised`, `${base}/cleaned`, job.valid_rows > 0],
    ["📊", "Cleaned Excel", `Excel-friendly sheet with text-safe phone numbers`, `${base}/excel`, job.valid_rows > 0],
    ["🚫", "Rejected rows", `${fmt(job.invalid_rows)} rows + reasons`, `${base}/rejected`, job.invalid_rows > 0],
    ["📦", "Full bundle (.zip)", `chunks + rejects + report${s.outputs?.bundle_size_bytes ? " · " + fmtBytes(s.outputs.bundle_size_bytes) : ""}`, `${base}/bundle`, true],
    ["🧾", "JSON report", "machine-readable summary", `${base}/report`, true],
  ];
  $("#downloads").innerHTML = items.map(([ic, main, sub, href, on]) =>
    `<a class="dl ${on ? "" : "disabled"}" href="${on ? href : "#"}" ${on ? "download" : ""}>
       <span class="dl-ic">${ic}</span>
       <span><span class="dl-main">${main}</span><br><span class="dl-sub">${esc(sub)}</span></span>
     </a>`).join("");
}

function renderChunks(job, s) {
  const files = s.chunks?.files || [];
  if (!files.length) { $("#chunk-list").innerHTML = '<p class="muted small">No chunks (no valid rows).</p>'; return; }
  $("#chunk-list").innerHTML = files.map((f, i) =>
    `<a class="chunk-pill" href="${API}/jobs/${job.id}/download/chunk/${i + 1}" download title="${fmtBytes(f.size_bytes)}">
       ${esc(f.name)}
     </a>`).join("");
}

function renderIssues() {
  const rows = state.issues
    .filter((i) => state.issueFilter === "all" || i.severity === state.issueFilter)
    .slice(0, 300)
    .map((i) => {
      // Flaw 4: show human-readable label; keep rule code as secondary mono text
      const friendlyRule = RULE_LABELS[i.rule]
        ? `${RULE_LABELS[i.rule]}<span class="rule-code">${esc(i.rule)}</span>`
        : `<span class="rule-code">${esc(i.rule)}</span>`;
      return `<tr>
        <td>${i.row}</td>
        <td>${esc(i.column)}</td>
        <td><span class="badge ${i.severity}">${i.severity}</span></td>
        <td class="wrap">${friendlyRule}</td>
        <td class="wrap">${esc(i.message)}</td>
        <td class="mono">${esc(i.value ?? "")}</td>
      </tr>`;
    }).join("");
  $("#issues-table").querySelector("tbody").innerHTML =
    rows || `<tr><td colspan="6" class="empty">No issues in this category 🎉</td></tr>`;
  const total = state.issues.length;
  $("#issues-note").textContent = total
    ? `Showing a sample of ${total} logged issues (capped for display). Download the JSON report or rejected-rows CSV for the complete list.`
    : "";
}

async function loadPreview(job) {
  const head = $("#preview-table").querySelector("thead");
  const body = $("#preview-table").querySelector("tbody");
  if (!job.valid_rows) {
    head.innerHTML = ""; body.innerHTML = `<tr><td class="empty">No valid rows to preview.</td></tr>`;
    return;
  }
  try {
    const { columns, rows } = await getJSON(`${API}/jobs/${job.id}/preview?rows=20`);
    head.innerHTML = `<tr>${columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>`;
    body.innerHTML = rows.map((r) =>
      `<tr>${columns.map((c) => `<td>${esc(r[c])}</td>`).join("")}</tr>`).join("");
  } catch {
    body.innerHTML = `<tr><td class="empty">Preview unavailable.</td></tr>`;
  }
}

/* ---------------- recent jobs ---------------- */
async function loadJobs() {
  const body = $("#jobs-table").querySelector("tbody");
  try {
    const jobs = await getJSON(`${API}/jobs?limit=25`);
    if (!jobs.length) { body.innerHTML = `<tr><td colspan="7" class="empty">No validations yet — upload a file to get started.</td></tr>`; return; }
    body.innerHTML = jobs.map((j) => `<tr>
      <td class="mono">${esc(j.filename)}</td>
      <td>${esc(j.dataset_type)}</td>
      <td><span class="badge ${j.status}">${j.status}</span></td>
      <td>${j.status === "completed" ? j.quality_score + "%" : "—"}</td>
      <td>${fmt(j.total_rows)}</td>
      <td class="muted small">${new Date(j.created_at).toLocaleString()}</td>
      <td>
        <button class="link-btn" data-view="${j.id}">View</button>
        &nbsp;·&nbsp;
        <button class="link-btn danger" data-del="${j.id}">Delete</button>
      </td>
    </tr>`).join("");
    body.querySelectorAll("[data-view]").forEach((b) =>
      b.addEventListener("click", async () => renderResults(await getJSON(`${API}/jobs/${b.dataset.view}`))));
    body.querySelectorAll("[data-del]").forEach((b) =>
      b.addEventListener("click", async () => {
        await fetch(`${API}/jobs/${b.dataset.del}`, { method: "DELETE" });
        loadJobs();
      }));
  } catch (e) {
    body.innerHTML = `<tr><td colspan="7" class="empty">Could not load jobs: ${esc(e.message)}</td></tr>`;
  }
}

document.addEventListener("DOMContentLoaded", init);
