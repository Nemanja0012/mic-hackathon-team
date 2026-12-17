import { rememberJob } from "./recent.js";
// Results screen. State comes only from the server (GET /api/jobs/{id}) and the URL, so any number of tabs can show
// the same job. Returns a dispose function that stops polling and frees the 3D viewer.
import { getJob, fileUrl } from "./api.js";
import { showS3Result } from "./s3result.js";
import { icons } from "./icons.js";
import { mapPanels, attachPixelReadout } from "./maps.js";
import { listJobs } from "./bench-api.js";
import { labelOf } from "./units.js";
import { when } from "./time.js";
import { buildReportPdf, groupsTable, downloadBytes } from "./report.js";

const POLL_MS = 700;

export function showResults(app, jobId) {
  app.innerHTML = `
    <div id="mock" class="mock" hidden>${icons.alert} MOCK RESULT: synthetic data, not a real reconstruction</div>
    <div class="box">
      <div class="row">
        <span class="grow">Job <code>${jobId}</code> <span class="status" id="status">checking...</span></span>
        <button id="report" class="btn" hidden title="A PDF with the quality report table and the result maps">${icons.file} Quality report (PDF)</button>
        <button id="new" class="btn">${icons.plus} New job</button>
      </div>
      <div id="export-state" class="hint" role="status" aria-live="polite"></div>
      <p id="info" class="hint"></p>
      <div class="run-summary"><div id="quality"></div></div>
      <p id="error" class="error"></p>
    </div>
    <div id="result"></div>`;

  const $ = (id) => document.getElementById(id);
  let stopped = false;
  let timer = null;
  let disposeResult = null;
  let shown = false;

  $("new").onclick = () => { location.hash = "#/"; };

  // The quality report: the same table as for bench runs, built from what the job reports. `extra` is the job's
  // entry in the job list (created time, task, label, frame count), which the single-job answer does not carry.
  let finished = null;
  const num = (v) => (typeof v === "number" ? (Number.isInteger(v) ? String(v) : v.toFixed(4)) : String(v));
  let extra = null, s3 = null, depthInfo = null;
  function jobGroups(job, extra, depthInfo) {
    const kind = job.kind === "s2" ? "S2 focus stack" : job.kind === "s3" ? "S3 tilt series" : job.kind;
    const setup = [["job", jobId], ["task", extra && extra.task], ["label", extra && extra.label], ["kind", kind],
      ["detector", job.detector], ["frames", extra && extra.n_frames],
      ["created", extra && extra.created ? when(extra.created) : null],
      ["data", job.mock ? "mock (synthetic, not a real reconstruction)" : null]]
      .filter(([, v]) => v !== null && v !== undefined && v !== "");
    const settings = Object.entries(job.params || {}).map(([k, v]) => [labelOf(k), num(v)]);
    const timing = Object.entries(job.timings || {}).map(([k, v]) => [labelOf(k), num(v)]);
    const cr = job.color_ranges || {};
    const range = (r, d) => r && r.length === 2 ? r.map((v) => v.toFixed(d)).join(" to ") : null;
    const d = depthInfo;   // S3: measured on the model when the depth map was drawn
    const result = [["height range [um]", range(cr.height_um, 2) || (d ? range([d.zMin, d.zMax], 2) : null)],
      ["working distance range [mm]", range(cr.wd_mm, 4)],
      ["field of view [um]", d ? d.widthUm.toFixed(1) + " x " + d.heightUm.toFixed(1) : null]]
      .filter(([, v]) => v !== null);
    return [{ title: "Setup", rows: setup }, { title: "Settings", rows: settings },
      { title: "Timing", rows: timing }, { title: "Result", rows: result }].filter((g) => g.rows.length);
  }
  $("report").onclick = async () => {
    const btn = $("report"), note = $("export-state");
    btn.disabled = true; note.textContent = "Making the PDF…";
    try {
      const { job } = finished;
      let images = [];
      if (job.kind === "s2") images = [
        { title: "Merged image", url: fileUrl(jobId, "all_in_focus.png") },
        { title: "Height map", url: fileUrl(jobId, "height_preview.png") + "?colours=2" },
        { title: "Working distance map", url: `/api/jobs/${jobId}/wd_preview.png?colours=2` }];
      else if (s3) {
        const d = await s3.depth.catch(() => null);
        if (d) images = [{ title: "Depth map (top view, colour = height [um])", url: d.dataUrl }];
      }
      const bytes = await buildReportPdf({ title: "Quality report", runId: jobId, label: "Job", groups: finished.groups, images });
      downloadBytes(bytes, jobId + "_quality_report.pdf");
      note.textContent = "Quality report saved to your downloads folder.";
    } catch (e) { note.textContent = "Could not make the report: " + e.message; }
    btn.disabled = false;
  };

  async function poll() {
    if (stopped) return;
    let job;
    try {
      job = await getJob(jobId);
    } catch (e) {
      $("status").textContent = "error";
      $("error").textContent = e.message;
      return; // unknown job or server down: stop polling
    }
    if (stopped) return;
    $("status").textContent = job.status;
    $("status").className = "status " + job.status;
    $("mock").hidden = job.mock !== true;
    $("info").textContent = [
      job.kind ? job.kind.toUpperCase() : "",
      job.detector ? "detector: " + job.detector : "",
      job.params ? "params: " + JSON.stringify(job.params) : "",
    ].filter(Boolean).join("  |  ");

    if (job.status === "failed") {
      $("error").textContent = job.error || "The job failed without a message.";
      return;
    }
    if (job.status === "done") {
      rememberJob(jobId);
      if (!shown) {
        shown = true;
        disposeResult = render(job);
      }
      return;
    }
    timer = setTimeout(poll, POLL_MS);
  }

  function render(job) {
    const box = $("result");
    // Quality report table, shown with the result. The list entry adds created time, task and frame count when it can be read.
    const paintTable = () => {
      const groups = jobGroups(job, extra, depthInfo);
      finished = { job, groups };
      $("info").hidden = true;
      $("quality").innerHTML = groupsTable(groups);
      $("report").hidden = false;
    };
    listJobs().catch(() => []).then((all) => {
      if (stopped) return;
      extra = all.find((j) => j.job_id === jobId) || null;
      paintTable();
    });
    if (job.kind === "s2") {
      box.innerHTML = mapPanels({
        imageUrl: fileUrl(jobId, "all_in_focus.png"),
        heightUrl: fileUrl(jobId, "height_preview.png") + "?colours=2",   // bump when the server's colours change
        wdUrl: `/api/jobs/${jobId}/wd_preview.png?colours=2`,
        ranges: job.color_ranges,
      });
      const downloads = document.createElement("div");
      downloads.className = "row map-downloads";
      for (const [file, title] of [["all_in_focus.png", "Merged PNG"], ["height_um.npy", "Height (µm)"], ["focus_wd_mm.npy", "WD (mm)"]]) {
        if (!job.files.includes(file)) continue;
        const a = document.createElement("a");
        a.href = fileUrl(jobId, file);
        a.download = file;
        a.className = "btn";
        a.textContent = "↓ " + title;
        downloads.append(a);
      }
      box.append(downloads);
      attachPixelReadout(box, (x, y) => `/api/jobs/${jobId}/pixel?x=${x}&y=${y}`);
      return null;
    }
    // S3: the 3D model and the depth map, with a switch between them.
    s3 = showS3Result(box, (name) => fileUrl(jobId, name), job.files || [], jobId);
    s3.depth.then((d) => { depthInfo = d; if (finished) paintTable(); }).catch(() => {});
    return s3.dispose;
  }

  poll();
  return () => {
    stopped = true;
    clearTimeout(timer);
    if (disposeResult) disposeResult();
  };
}
