// Result screen for one bench run (docs/decisions/0003, "Result mode"). State comes from the server
// (GET /api/runs/{id}) and the URL, so any tab can show the same run. Returns a dispose function.
import { getRun, runFileUrl } from "./bench-api.js";
import { showViewer } from "./viewer.js";
import { icons } from "./icons.js";
import { labelOf } from "./units.js";
import { when } from "./time.js";

const POLL_MS = 1000;
const SCORE_KEYS = ["score", "in_focus_fraction", "height_rms_nm", "f_score", "precision", "recall", "tau_nm",
  "chamfer_nm", "time_s", "aperture_um"];

function fmt(v) {
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(4);
  if (Array.isArray(v)) return v.map(fmt).join(", ");
  return String(v);
}

// Colour bars for the preview images. The server colours them with matplotlib "viridis" (height) and "RdBu_r"
// (error), so these stops match. The numbers come from the run record (color_ranges, diagnostics).
const VIRIDIS = ["#440154", "#472d7b", "#3b528b", "#2c728e", "#21918c", "#28ae80", "#5ec962", "#addc30", "#fde725"];
const RDBU_R = ["#053061", "#2166ac", "#4393c3", "#92c5de", "#f7f7f7", "#f4a582", "#d6604d", "#b2182b", "#67001f"];

function legend(stops, labels, caption) {
  return `<div class="legend">
    <div class="legend-bar" style="background: linear-gradient(to right, ${stops.join(", ")})"></div>
    <div class="legend-labels">${labels.map((l) => `<span>${l}</span>`).join("")}</div>
    <p class="hint">${caption}</p></div>`;
}

const UM = " \u00b5m";
const ticks = (lo, hi, n = 5) => Array.from({ length: n }, (_, i) => lo + ((hi - lo) * i) / (n - 1));

function heightLegend(run) {
  const r = run.color_ranges && run.color_ranges.height_um;
  if (!r) return legend(VIRIDIS, ["low", "", "", "", "high"], "Colour is height: dark purple is the lowest, yellow the highest. This run has no stored range.");
  return legend(VIRIDIS, ticks(0, r[1] - r[0]).map((v) => v.toFixed(2) + UM),
    "Height above the lowest part of the field (1st to 99th percentile, so a few extreme pixels are clipped). Dark purple is low, yellow is high.");
}

function errorLegend(run) {
  const lim = run.diagnostics && run.diagnostics.height_error_p99_um;
  if (lim == null) return legend(RDBU_R, ["too low", "", "right", "", "too high"], "Blue: the height map is lower than the truth. Red: higher. White: correct.");
  return legend(RDBU_R, ticks(-lim, lim).map((v) => (v > 0 ? "+" : v < 0 ? "\u2212" : "") + Math.abs(v).toFixed(2) + (v === 0 ? "" : UM)),
    "Estimated height minus true height, an overall offset removed. Blue: our map is too low. Red: too high. White: correct. The ends are the 99th percentile of the error.");
}

function scoreCard(score) {
  if (!score) return '<p class="hint">no score yet</p>';
  const rows = SCORE_KEYS.filter((k) => score[k] !== undefined);
  return `<table class="runs-table compact"><tr><th>Measure</th><th>Value</th></tr>${rows.map((k) => `<tr><td>${labelOf(k)}</td><td><b>${fmt(score[k])}</b></td></tr>`).join("")}</table>`;
}

// The run's parameters as a table: task, solver, seed and the two times, with units in [ ].
function infoTable(run) {
  const rows = [
    ["task", run.task], ["solver", run.solver], ["seed", run.seed],
    ["started", run.created ? when(run.created) : null],
    ["instrument time [s]", run.instrument_time_s != null ? run.instrument_time_s.toFixed(1) : null],
    ["wall time [s]", run.wall_time_s != null ? run.wall_time_s.toFixed(1) : null],
  ].filter(([, v]) => v !== null && v !== undefined && v !== "");
  const params = Object.entries(run.params || {});
  return `<table class="runs-table compact"><tr><th>Parameter</th><th>Value</th></tr>
    ${rows.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}
    ${params.map(([k, v]) => `<tr><td>${labelOf(k)}</td><td>${fmt(v)}</td></tr>`).join("")}</table>`;
}

export function showBenchResults(app, runId) {
  app.innerHTML = `
    <div class="box">
      <div class="row">
        <span class="grow">Run <code>${runId}</code> <span class="status" id="status">checking...</span></span>
        <button id="new" class="btn">${icons.plus} New run</button>
      </div>
      <div id="info"></div>
      <p id="error" class="error"></p>
    </div>
    <div id="result"></div>`;

  const $ = (id) => document.getElementById(id);
  let stopped = false;
  let timer = null;
  let disposeResult = null;
  let shown = false;

  $("new").onclick = () => { location.hash = "#/run"; };

  async function poll() {
    if (stopped) return;
    let run;
    try {
      run = await getRun(runId);
    } catch (e) {
      $("status").textContent = "error";
      $("error").textContent = e.message;
      return;
    }
    if (stopped) return;
    $("status").textContent = run.status;
    $("status").className = "status " + run.status;
    $("info").innerHTML = infoTable(run);

    if (run.status === "failed") {
      $("error").textContent = run.error || "The run failed without a message.";
      render(run);
      return;
    }
    if (run.status === "done") {
      if (!shown) { shown = true; disposeResult = render(run); }
      return;
    }
    timer = setTimeout(poll, POLL_MS);
  }

  function render(run) {
    const box = $("result");
    const files = run.files || [];
    const card = `<div class="box"><h2>${icons.sliders} Score</h2>${scoreCard(run.score)}</div>`;
    if (run.status !== "done") {
      box.innerHTML = card;
      return null;
    }
    if (run.task.startsWith("S2")) {
      const hasErr = files.includes("diagnostics/height_error.png");
      box.innerHTML = `
        <div class="panels">
          <div class="box"><h2>${icons.image} All in focus</h2><img src="${runFileUrl(runId, "result/image.png")}" alt="all-in-focus image"></div>
          <div class="box"><h2>${icons.height} Height map</h2><img src="${runFileUrl(runId, "result/height_preview.png")}" alt="height map">${heightLegend(run)}</div>
          ${hasErr ? `<div class="box"><h2>${icons.alert} Height error (practice seeds)</h2><img src="${runFileUrl(runId, "diagnostics/height_error.png")}" alt="height error">${errorLegend(run)}</div>` : ""}
          ${card}
        </div>`;
      return null;
    }
    box.innerHTML = `<div class="panels"><div id="viewer-box"></div>${card}</div>`;
    return showViewer($("viewer-box"), (name) => runFileUrl(runId, name), files);
  }

  poll();
  return () => {
    stopped = true;
    clearTimeout(timer);
    if (disposeResult) disposeResult();
  };
}
