// Result screen for one bench run (docs/decisions/0003, "Result mode"). State comes from the server
// (GET /api/runs/{id}) and the URL, so any tab can show the same run. Returns a dispose function.
import { getRun, runFileUrl } from "./bench-api.js";
import { showViewer } from "./viewer.js";
import { icons } from "./icons.js";

const POLL_MS = 1000;
const SCORE_KEYS = ["score", "in_focus_fraction", "height_rms_nm", "f_score", "precision", "recall", "tau_nm",
  "chamfer_nm", "time_s", "aperture_um"];

function fmt(v) {
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(4);
  if (Array.isArray(v)) return v.map(fmt).join(", ");
  return String(v);
}

function scoreCard(score) {
  if (!score) return '<p class="hint">no score yet</p>';
  const rows = SCORE_KEYS.filter((k) => score[k] !== undefined);
  return `<table class="runs-table">${rows.map((k) => `<tr><td>${k.replace(/_/g, " ")}</td><td><b>${fmt(score[k])}</b></td></tr>`).join("")}</table>`;
}

export function showBenchResults(app, runId) {
  app.innerHTML = `
    <div class="box">
      <div class="row">
        <span class="grow">Run <code>${runId}</code> <span class="status" id="status">checking...</span></span>
        <button id="new" class="btn">${icons.plus} New run</button>
      </div>
      <p id="info" class="hint"></p>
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
    $("info").textContent = [
      run.task, run.solver, "seed " + run.seed,
      run.instrument_time_s != null ? `instrument time ${run.instrument_time_s.toFixed(1)} s` : "",
      run.wall_time_s != null ? `wall ${run.wall_time_s.toFixed(1)} s` : "",
    ].filter(Boolean).join("  |  ");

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
          <div class="box"><h2>${icons.height} Height map</h2><img src="${runFileUrl(runId, "result/height_preview.png")}" alt="height map"></div>
          ${hasErr ? `<div class="box"><h2>${icons.alert} Height error (practice seeds)</h2><img src="${runFileUrl(runId, "diagnostics/height_error.png")}" alt="height error"></div>` : ""}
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
