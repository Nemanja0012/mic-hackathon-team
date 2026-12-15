// Settings screen: parameters (built from GET /api/params/{kind}), detector selector, Back, Run.
import { getParams, createJob } from "./api.js";
import { pending } from "./state.js";
import { icons } from "./icons.js";

const DETECTOR_LABELS = { il: "IL (InLens)", se: "SE (SE2)", both: "Both" };

export function showSettings(app) {
  if (!pending.file) { location.hash = "#/"; return; } // the file is lost on reload: go back and choose again
  const kind = pending.kind;
  app.innerHTML = `
    <div>
      <h2 class="page-title">${kind.toUpperCase()} settings</h2>
      <p class="page-sub">${icons.file} ${pending.file.name} (${(pending.file.size / 1048576).toFixed(1)} MB)</p>
    </div>
    <div class="grid-settings">
      <div class="box">
        <h2>${icons.sliders} Parameters</h2>
        <div id="params">loading...</div>
        <button id="reset" class="btn" disabled>${icons.reset} Reset to defaults</button>
      </div>
      <div class="box">
        <h2>${icons.detector} Detector</h2>
        <div id="detectors">loading...</div>
        <p id="both-note" class="hint" hidden>Both is stored with the job, but the server does not use it yet.</p>
      </div>
    </div>
    <div class="box">
      <div class="row">
        <button id="back" class="btn">${icons.back} Back</button>
        <button id="run" class="btn primary" disabled>${icons.play} Run</button>
        <span id="run-state" class="grow"></span>
      </div>
      <p id="run-error" class="error"></p>
    </div>`;
  const $ = (id) => document.getElementById(id);
  let spec = null;
  const inputs = {}; // name -> input element

  function readParams() {
    const values = {};
    let ok = true;
    for (const [name, s] of Object.entries(spec)) {
      const el = inputs[name];
      const err = document.getElementById("err-" + name);
      err.textContent = "";
      if (s.type === "bool") {
        values[name] = el.checked;
      } else {
        const v = Number(el.value);
        if (el.value.trim() === "" || !Number.isInteger(v)) {
          err.textContent = "enter a whole number";
          ok = false;
        } else if (v < s.min || v > s.max) {
          err.textContent = `must be between ${s.min} and ${s.max}`;
          ok = false;
        }
        values[name] = v;
      }
    }
    return { values, ok };
  }

  function update() {
    $("run").disabled = !readParams().ok;
    const detector = document.querySelector('input[name="detector"]:checked');
    $("both-note").hidden = !(detector && detector.value === "both");
  }

  function fillDefaults() {
    for (const [name, s] of Object.entries(spec)) {
      if (s.type === "bool") inputs[name].checked = s.default;
      else inputs[name].value = s.default;
    }
    update();
  }

  getParams(kind).then((schema) => {
    spec = schema.params;
    const box = $("params");
    box.innerHTML = "";
    for (const [name, s] of Object.entries(spec)) {
      const row = document.createElement("div");
      row.className = "row";
      const range = s.type === "bool" ? "" : ` (${s.min} to ${s.max})`;
      row.innerHTML = `<label class="field grow"><span class="name">${s.label}${range}</span> </label><span class="error" id="err-${name}"></span>`;
      const input = document.createElement("input");
      if (s.type === "bool") {
        input.type = "checkbox";
      } else {
        input.type = "number";
        input.min = s.min;
        input.max = s.max;
        input.step = 1;
        input.style.width = "7rem";
      }
      input.oninput = update;
      input.onchange = update;
      row.querySelector("label").appendChild(input);
      inputs[name] = input;
      box.appendChild(row);
    }
    const det = $("detectors");
    det.innerHTML = "";
    for (const d of schema.detectors) {
      const label = document.createElement("label");
      label.className = "choice";
      label.innerHTML = `<input type="radio" name="detector" value="${d}" ${d === "il" ? "checked" : ""}> ${DETECTOR_LABELS[d] || d}`;
      label.querySelector("input").onchange = update;
      det.appendChild(label);
    }
    $("reset").disabled = false;
    fillDefaults();
  }).catch((e) => {
    $("params").textContent = "";
    $("detectors").textContent = "";
    $("run-error").textContent = e.message;
  });

  $("reset").onclick = fillDefaults;
  $("back").onclick = () => { location.hash = "#/"; };

  $("run").onclick = async () => {
    const { values, ok } = readParams();
    if (!ok) return;
    const detector = document.querySelector('input[name="detector"]:checked').value;
    $("run").disabled = true;
    $("back").disabled = true;
    $("run-error").textContent = "";
    $("run-state").textContent = "Uploading...";
    try {
      const { job_id } = await createJob(kind, pending.file, values, detector);
      location.hash = "#/job/" + job_id;
    } catch (e) {
      $("run-state").textContent = "Failed.";
      $("run-error").textContent = e.message;
      $("run").disabled = false;
      $("back").disabled = false;
    }
  };
}
