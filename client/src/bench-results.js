// Result screen for one bench run (docs/decisions/0003, "Result mode"). State comes from the server
// (GET /api/runs/{id}) and the URL, so any tab can show the same run. Returns a dispose function.
import { getRun, runFileUrl, cancelRun } from "./bench-api.js";
import { showViewer } from "./viewer.js";
import { icons } from "./icons.js";
import { labelOf } from "./units.js";
import { when } from "./time.js";
import { mapPanels, attachPixelReadout, errorLegend, loadJson, pixelSizeOf } from "./maps.js";
import { stackFrames, showFrames } from "./frames.js";
import { buildReportPdf, canPickFolder, pickFolder, exportRun, downloadBytes } from "./report.js";

const POLL_MS = 1000;
const SCORE_KEYS = ["score", "in_focus_fraction", "height_rms_nm", "f_score", "precision", "recall", "tau_nm",
  "chamfer_nm", "time_s", "aperture_um"];

function fmt(v) {
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(4);
  if (Array.isArray(v)) return v.map(fmt).join(", ");
  return String(v);
}

// One table for the whole run, in three groups: how it was run (setup), the solver's parameters, and the score.
// Units go in square brackets: "height rms [nm]".
// The rows of that table as plain text, in groups. The page table and the PDF report both use them.
function summaryGroups(run) {
  const setup = [
    ["task", run.task], ["solver", run.solver], ["seed", run.seed],
    ["microscope", run.microscope ? run.microscope.label : run.backend], ["sample", run.sample],
    ["started", run.created ? when(run.created) : null],
    ["instrument time [s]", run.instrument_time_s != null ? run.instrument_time_s.toFixed(1) : null],
    ["wall time [s]", run.wall_time_s != null ? run.wall_time_s.toFixed(1) : null],
  ].filter(([, v]) => v !== null && v !== undefined && v !== "");
  const params = Object.entries(run.params || {}).map(([k, v]) => [labelOf(k), fmt(v)]);
  const score = run.score ? SCORE_KEYS.filter((k) => run.score[k] !== undefined)
    .map((k) => [labelOf(k), fmt(run.score[k])]) : [];
  return [{ title: "Setup", rows: setup }, { title: "Solver parameters", rows: params }, { title: "Score", rows: score }]
    .filter((g) => g.rows.length || g.title === "Score");
}

function summaryTable(run) {
  const group = (g) => g.rows.length
    ? `<tr class="group"><th colspan="2">${g.title}</th></tr>${g.rows.map(([k, v]) => `<tr><td>${k}</td><td>${g.title === "Score" ? `<b>${v}</b>` : v}</td></tr>`).join("")}`
    : '<tr class="group"><th colspan="2">Score</th></tr><tr><td colspan="2" class="hint">no score yet</td></tr>';
  return `<table class="runs-table compact summary"><caption>Quality report</caption>
    <tr><th>Parameter</th><th>Value</th></tr>
    ${summaryGroups(run).map(group).join("")}
  </table>`;
}

export function showBenchResults(app, runId) {
  app.innerHTML = `
    <div class="box">
      <div class="row">
        <span class="grow">Run <code>${runId}</code> <span class="status" id="status">checking...</span></span>
        <button id="cancel" class="btn" hidden>${icons.trash} Cancel</button>
        <button id="report" class="btn" hidden title="A PDF with the quality report table and the four result maps">${icons.file} Report (PDF)</button>
        <button id="export" class="btn" hidden title="Save the report and the result files (arrays, maps) into a folder you choose">${icons.upload} Export to folder…</button>
        <button id="new" class="btn">${icons.plus} New run</button>
      </div>
      <div id="export-state" class="hint" role="status" aria-live="polite"></div>
      <div id="progress" class="hint" role="status" hidden></div>
      <div class="run-summary"><div id="info"></div></div>
      <p id="error" class="error"></p>
    </div>
    <div id="result"></div>`;

  const $ = (id) => document.getElementById(id);
  let stopped = false;
  let timer = null;
  let disposeResult = null;
  let shown = false;

  $("new").onclick = () => { location.hash = "#/run"; };

  // Report and export. `finished` is set once the run is done (see render below).
  let finished = null;
  async function reportPdf() {
    const { run, files } = finished;
    const images = [];
    if (run.task.startsWith("S2")) {
      const meta = files.includes("meta.json") ? await loadJson(runFileUrl(runId, "meta.json")) : null;
      const scale = pixelSizeOf(meta);
      images.push({ title: "Merged image", url: runFileUrl(runId, "result/image.png"), scale },
        { title: "Height map", url: runFileUrl(runId, "result/height_preview.png") + "?colours=2", scale },
        { title: "Working distance map", url: `/api/runs/${encodeURIComponent(runId)}/wd_preview.png?colours=2`, scale });
      if (files.includes("diagnostics/height_error.png"))
        images.push({ title: "Height error (practice seeds)", url: runFileUrl(runId, "diagnostics/height_error.png"), scale });
    }
    return buildReportPdf({ title: "Quality report", runId, groups: summaryGroups(run), images });
  }
  $("report").onclick = async () => {
    const btn = $("report"), note = $("export-state");
    btn.disabled = true; note.textContent = "Making the report…";
    try { downloadBytes(await reportPdf(), runId + "_quality_report.pdf"); note.textContent = "Report saved to your downloads folder."; }
    catch (e) { note.textContent = "Could not make the report: " + e.message; }
    btn.disabled = false;
  };
  $("export").onclick = async () => {
    const btn = $("export"), note = $("export-state");
    if (!canPickFolder()) { note.textContent = "This browser cannot save into a folder. Use Chrome or Edge, or use Report (PDF) for the download."; return; }
    btn.disabled = true;
    try {
      const dir = await pickFolder();                      // first, so the click still counts as the user's choice
      if (!dir) { note.textContent = ""; btn.disabled = false; return; }
      note.textContent = "Making the report…";
      const pdfBytes = await reportPdf();
      const r = await exportRun(dir, { runId, files: finished.files, urlOf: (f) => runFileUrl(runId, f), pdfBytes,
        onProgress: (i, n, name) => { note.textContent = `Saving ${i} of ${n}: ${name}`; } });
      note.textContent = `Saved ${r.files} files to ${r.folder}.`;
    } catch (e) { note.textContent = "Could not export: " + e.message; }
    btn.disabled = false;
  };
  $("cancel").onclick = async () => {
    $("cancel").disabled = true;
    try { await cancelRun(runId); } catch (e) { $("error").textContent = e.message; }
  };

  // While the run is queued or running: what it is doing, frames so far, elapsed and instrument time.
  function showProgress(run) {
    const live = run.status === "queued" || run.status === "running";
    $("cancel").hidden = !live;
    $("progress").hidden = !live;
    if (!live) return;
    const p = run.progress || {};
    const since = run.started || run.created;
    const elapsed = since ? Math.max(0, (Date.now() - new Date(since).getTime()) / 1000) : null;
    const mmss = (s) => Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");
    const frames = p.n_frames != null ? `frame ${p.n_frames}${p.planned_frames ? " of " + p.planned_frames : ""}` : null;
    $("progress").textContent = run.cancel_requested
      ? "Cancel requested. The run stops at its next instrument call (a frame that is being recorded finishes first)."
      : [run.status === "queued" ? "Waiting for the microscope" : (p.step || "running"), frames,
         elapsed != null ? "elapsed " + mmss(elapsed) : null,
         p.t_clock_s != null ? "instrument time " + p.t_clock_s.toFixed(1) + " s" : null].filter(Boolean).join("  ·  ");
    if (run.cancel_requested) $("cancel").disabled = true;
  }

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
    $("info").innerHTML = summaryTable(run);
    showProgress(run);

    if (run.status === "cancelled") {
      $("error").textContent = run.error || "The run was cancelled.";
      return;
    }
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
    const files = (run.files || []).map((f) => f.replace(/\\/g, "/"));   // a Windows server lists paths with backslashes
    $("info").innerHTML = summaryTable(run);                  // the score arrives with the finished run
    if (run.status !== "done") return null;
    finished = { run, files };
    $("report").hidden = $("export").hidden = false;
    if (run.task.startsWith("S2")) {
      const hasErr = files.includes("diagnostics/height_error.png");
      const lim = run.diagnostics && run.diagnostics.height_error_p99_um;
      const extra = hasErr ? `<div class="box"><h2>${icons.alert} Height error (practice seeds)</h2><img class="pixmap" src="${runFileUrl(runId, "diagnostics/height_error.png")}" alt="height error">${errorLegend(lim)}</div>` : "";
      box.innerHTML = mapPanels({
        imageUrl: runFileUrl(runId, "result/image.png"),
        heightUrl: runFileUrl(runId, "result/height_preview.png") + "?colours=2",   // bump when the server's colours change
        wdUrl: `/api/runs/${encodeURIComponent(runId)}/wd_preview.png?colours=2`,
        ranges: run.color_ranges, extra,
      });
      // meta.json gives the pixel size (scale bar) and the recorded frames (focus stack viewer at the end)
      const pixelUrl = (x, y) => `/api/runs/${encodeURIComponent(runId)}/pixel?x=${x}&y=${y}`;
      const metaOf = files.includes("meta.json") ? loadJson(runFileUrl(runId, "meta.json")) : Promise.resolve(null);
      let stopFrames = null;
      metaOf.then((meta) => {
        if (stopped) return;
        attachPixelReadout(box, pixelUrl, { scale: pixelSizeOf(meta) });
        const frames = stackFrames(meta, run.color_ranges && run.color_ranges.wd_levels).filter((f) => files.includes(f.file));
        const thumbOf = (file) => {
          const t = file.replace(/^frames\/(.*)\.png$/, "thumbs/$1.jpg");
          return files.includes(t) ? runFileUrl(runId, t) : null;
        };
        stopFrames = showFrames(box, frames, (file) => runFileUrl(runId, file), thumbOf);
      });
      return () => { if (stopFrames) stopFrames(); };
    }
    box.innerHTML = `<div id="viewer-box"></div>`;
    return showViewer($("viewer-box"), (name) => runFileUrl(runId, name), files);
  }

  poll();
  return () => {
    stopped = true;
    clearTimeout(timer);
    if (disposeResult) disposeResult();
  };
}
