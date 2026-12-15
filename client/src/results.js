// Results screen. State comes only from the server (GET /api/jobs/{id}) and the URL, so any number of tabs can show
// the same job. Returns a dispose function that stops polling and frees the 3D viewer.
import { getJob, fileUrl } from "./api.js";
import { showViewer } from "./viewer.js";

const POLL_MS = 700;

export function showResults(app, jobId) {
  app.innerHTML = `
    <div id="mock" class="mock" hidden>MOCK RESULT: synthetic data, not a real reconstruction</div>
    <div class="box">
      <div class="row">
        <span class="grow">Job <code>${jobId}</code>: <strong id="status">checking...</strong></span>
        <button id="new">New job</button>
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

  $("new").onclick = () => { location.hash = "#/"; };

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
    if (job.kind === "s2") {
      box.innerHTML = `
        <div class="panels">
          <div class="box"><h2>All in focus</h2><img src="${fileUrl(jobId, "all_in_focus.png")}" alt="all-in-focus image"></div>
          <div class="box"><h2>Height map</h2><img src="${fileUrl(jobId, "height_preview.png")}" alt="height map"></div>
        </div>`;
      return null;
    }
    return showViewer(box, jobId, job.files || []);
  }

  poll();
  return () => {
    stopped = true;
    clearTimeout(timer);
    if (disposeResult) disposeResult();
  };
}
