// Start screen for the bench (docs/decisions/0003, "Run mode"): pick a registered solver, a task, a seed and its
// parameters, start a run on the harness, and see recent runs.
import { listSolvers, listRuns, listJobs, startRun, TASKS_OF } from "./bench-api.js";
import { icons } from "./icons.js";
import { labelOf } from "./units.js";
import { when, took } from "./time.js";

// One table row per parameter: name with its unit in [ ], then the input.
function fieldRow(key, value) {
  const id = "p-" + key;
  const label = labelOf(key);
  if (typeof value === "boolean") {
    return `<tr><td><label for="${id}">${label}</label></td><td><input type="checkbox" id="${id}" ${value ? "checked" : ""}></td></tr>`;
  }
  const escaped = String(value).replace(/"/g, "&quot;");
  const type = typeof value === "number" ? "number" : "text";
  const step = typeof value === "number" ? ' step="any"' : "";
  return `<tr><td><label for="${id}">${label}</label></td><td><input type="${type}" id="${id}" value="${escaped}"${step}></td></tr>`;
}

function readParams(defaults) {
  const out = {};
  for (const [key, def] of Object.entries(defaults || {})) {
    const el = document.getElementById("p-" + key);
    if (!el) continue;
    if (typeof def === "boolean") out[key] = el.checked;
    else if (typeof def === "number") out[key] = el.value.trim() === "" ? def : Number(el.value);
    else out[key] = el.value;
  }
  return out;
}

export function showBenchStart(app) {
  app.innerHTML = `
    <div>
      <h2 class="page-title">${icons.play} Start a bench run</h2>
      <p class="page-sub">Runs a registered solver on one task and seed, on the harness, and scores it
        (docs/decisions/0003). Only registered solvers can be started, never arbitrary code.</p>
    </div>
    <div class="grid-2">
      <div class="box">
        <h2>${icons.sliders} New run</h2>
        <div class="row">
          <label class="field grow"><span class="name">Solver</span>
            <select id="solver"><option>loading...</option></select></label>
        </div>
        <div class="row">
          <label class="field grow"><span class="name">Task</span> <select id="task"></select></label>
          <label class="field"><span class="name">Seed</span>
            <input type="number" id="seed" value="3" min="0" step="1" style="width:6rem"></label>
        </div>
        <h2 style="margin-top:1rem">${icons.sliders} Parameters</h2>
        <div id="params" class="hint">pick a solver</div>
        <div class="row">
          <button id="start" class="btn primary" disabled>${icons.play} Start run</button>
          <span id="start-state" class="grow"></span>
        </div>
        <p id="start-error" class="error"></p>
      </div>
      <div class="box">
        <div class="row"><h2 class="grow">${icons.stack} Recent runs</h2>
          <button id="refresh" class="btn">${icons.reset} Refresh</button></div>
        <div id="runs" class="hint">loading...</div>
        <p id="runs-error" class="error"></p>
      </div>
      <div class="box wide">
        <div class="row"><h2 class="grow">${icons.upload} Uploaded stacks</h2></div>
        <p class="hint">Image series uploaded on the Upload page (or an example): merged image, height map and working distance map, without a score. Kept for 3 days.</p>
        <div id="jobs" class="hint">loading...</div>
      </div>
    </div>`;

  const $ = (id) => document.getElementById(id);
  let solvers = [];
  let current = null;

  function fillTasks(solver) {
    const tasks = (solver.tasks || []).flatMap((t) => TASKS_OF[t] || [t]);
    $("task").innerHTML = tasks.map((t) => `<option value="${t}">${t}</option>`).join("") || "<option disabled>no task</option>";
  }

  function fillParams(solver) {
    current = solver;
    const entries = Object.entries(solver.params || {});
    $("params").innerHTML = entries.length
      ? `<table class="runs-table compact"><tr><th>Parameter</th><th>Value</th></tr>${entries.map(([k, v]) => fieldRow(k, v)).join("")}</table>`
      : '<p class="hint">this solver has no parameters</p>';
    $("start").disabled = false;
  }

  function onSolverChange() {
    const solver = solvers.find((s) => s.name === $("solver").value);
    if (!solver) return;
    fillTasks(solver);
    fillParams(solver);
  }

  listSolvers().then((list) => {
    solvers = list;
    $("solver").innerHTML = list.length
      ? list.map((s) => `<option value="${s.name}">${s.name}</option>`).join("")
      : "<option disabled>no solvers found under solvers/</option>";
    if (list.length) onSolverChange();
  }).catch((e) => {
    $("params").textContent = "";
    $("start-error").textContent = e.message;
  });

  $("solver").onchange = onSolverChange;

  $("start").onclick = async () => {
    const params = readParams(current && current.params);
    $("start").disabled = true;
    $("start-error").textContent = "";
    $("start-state").textContent = "Starting...";
    try {
      const { run_id } = await startRun($("solver").value, $("task").value, Number($("seed").value) || 0, params);
      location.hash = "#/run/" + run_id;
    } catch (e) {
      $("start-state").textContent = "Failed.";
      $("start-error").textContent = e.message;
      $("start").disabled = false;
    }
  };

  function loadRuns() {
    $("runs-error").textContent = "";
    listRuns().then((runs) => {
      if (!runs.length) { $("runs").innerHTML = '<p class="hint">no runs yet</p>'; return; }
      runs = runs.slice().sort((a, b) => String(b.created).localeCompare(String(a.created)));   // newest first
      $("runs").innerHTML = `<table class="runs-table">
        <thead><tr><th>Started</th><th>Task</th><th>Solver</th><th>Seed</th><th>Status</th><th>Score</th><th>Took</th><th></th></tr></thead>
        <tbody>${runs.map((r) => `<tr>
          <td title="${r.created || ""}">${when(r.created)}</td><td>${r.task}</td><td>${r.solver}</td><td>${r.seed}</td>
          <td><span class="status ${r.status}">${r.status}</span></td>
          <td>${r.score && r.score.score != null ? r.score.score.toFixed(4) : ""}</td>
          <td>${took(r.wall_time_s)}</td>
          <td><a href="#/run/${r.run_id}">${icons.next} open</a></td></tr>`).join("")}</tbody></table>`;
    }).catch((e) => {
      $("runs").innerHTML = "";
      $("runs-error").textContent = e.message;
    });
  }

  function loadJobs() {
    listJobs().then((jobs) => {
      const rows = jobs.filter((j) => j.kind === "s2");
      if (!rows.length) { $("jobs").innerHTML = '<p class="hint">none yet</p>'; return; }
      $("jobs").innerHTML = `<table class="runs-table">
        <thead><tr><th>Started</th><th>Set</th><th>Task</th><th>Frames</th><th>Status</th><th>Took</th><th></th></tr></thead>
        <tbody>${rows.map((j) => `<tr>
          <td title="${j.created || ""}">${when(j.created)}</td><td>${j.label || "upload"}${j.mock ? " (mock)" : ""}</td><td>${j.task || ""}</td><td>${j.n_frames ?? ""}</td>
          <td><span class="status ${j.status}">${j.status}</span></td><td>${took(j.total_s)}</td>
          <td><a href="#/job/${j.job_id}">${icons.next} open</a></td></tr>`).join("")}</tbody></table>`;
    }).catch((e) => { $("jobs").innerHTML = `<p class="error">${e.message}</p>`; });
  }

  $("refresh").onclick = () => { loadRuns(); loadJobs(); };
  loadRuns();
  loadJobs();
}
