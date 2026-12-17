// Start screen: S2/S3 tabs and a zip upload area with a picture preview.
import { pending } from "./state.js";
import { icons } from "./icons.js";
import { showZipPreview } from "./zippreview.js";
import { buildSubset } from "./subset.js";

export function showStart(app) {
  app.innerHTML = `
    <div>
      <h2 class="page-title">Start a reconstruction</h2>
      <p class="page-sub">Choose the task, then upload a frame set.</p>
    </div>
    <div class="tabs">
      <button id="tab-s2">${icons.stack} S2 focus stack</button>
      <button id="tab-s3">${icons.cube} S3 tilt series</button>
    </div>
    <div class="box">
        <h2>${icons.upload} Upload a frame set</h2>
        <div class="dropzone" id="drop">${icons.upload}Drop a .zip here or click to choose one</div>
        <input type="file" id="file" accept=".zip" hidden />
        <div class="file-chip empty" id="chip">
          ${icons.file}<span id="file-info" aria-live="polite">No file chosen.</span>
          <button type="button" id="remove-file" aria-label="Remove selected file" title="Remove selected file" hidden>${icons.trash}</button>
        </div>
        <div id="zip-preview" class="zip-preview"></div>
        <div class="row">
          <button id="next" class="btn primary" disabled>Next: settings ${icons.next}</button>
          <span class="grow"></span>
          <button id="connect-sem" class="btn" title="Record the frames on the GeminiSEM twin instead of uploading them">${icons.play} Connect to GeminiSEM</button>
        </div>
    </div>`;

  const $ = (id) => document.getElementById(id);
  const drop = $("drop");
  const input = $("file");

  // The picture preview of the chosen zip. Redrawn only when the file itself changes, not on a tab switch.
  let previewOf = null;
  let stopPreview = null;
  let selectedN = null; // how many frames are ticked in the preview (null until the preview has read the zip)
  function renderPreview() {
    if (previewOf === pending.file) return;
    previewOf = pending.file;
    if (stopPreview) { stopPreview(); stopPreview = null; }
    selectedN = null;
    if (pending.file) stopPreview = showZipPreview($("zip-preview"), pending.file, {
      excluded: pending.excluded,
      get dropMissing() { return pending.dropMissing; },
      setDrop(n) { pending.dropMissing = n; pending.sendFile = null; },
      onChange(n) { selectedN = n; pending.sendFile = null; $("next").disabled = !pending.file || n === 0; },
    });
  }

  function refresh() {
    $("tab-s2").classList.toggle("active", pending.kind === "s2");
    $("tab-s3").classList.toggle("active", pending.kind === "s3");
    $("file-info").textContent = pending.file
      ? `${pending.file.name} (${(pending.file.size / 1048576).toFixed(1)} MB)`
      : "No file chosen.";
    $("chip").classList.toggle("empty", !pending.file);
    $("remove-file").hidden = !pending.file;
    $("next").disabled = !pending.file || selectedN === 0;
    document.getElementById("step-2").classList.toggle("disabled", !pending.file);
    renderPreview();
  }

  $("remove-file").onclick = () => choose(null);
  function choose(file) {
    input.value = ""; // Keep the File in pending and allow choosing the same ZIP again.
    if (file && !file.name.toLowerCase().endsWith(".zip")) {
      pending.file = null;
      refresh();
      $("file-info").textContent = "That is not a .zip file.";
      return;
    }
    if (file !== pending.file) { pending.excluded = new Set(); pending.dropMissing = 0; pending.sendFile = null; }   // a new zip starts with every frame on
    pending.file = file || null;
    refresh();
  }

  $("tab-s2").onclick = () => { pending.kind = "s2"; refresh(); };
  $("tab-s3").onclick = () => { pending.kind = "s3"; refresh(); };
  drop.onclick = () => input.click();
  input.onchange = () => choose(input.files[0]);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => {
    e.preventDefault();
    drop.classList.remove("over");
    choose(e.dataTransfer.files[0]);
  };
  $("next").onclick = async () => {
    // With frames switched off, settings and the upload use a copy of the zip that leaves them out.
    pending.sendFile = null;
    if (pending.excluded.size || pending.dropMissing) {
      const btn = $("next");
      btn.disabled = true;
      $("file-info").textContent = "Preparing the selected frames…";
      try { pending.sendFile = await buildSubset(pending.file, pending.excluded, pending.dropMissing > 0); }
      catch (e) { $("file-info").textContent = "Could not leave out the frames: " + e.message; btn.disabled = false; return; }
    }
    location.hash = "#/settings";
  };
  $("connect-sem").onclick = () => { location.hash = "#/sem/" + pending.kind; };

  refresh();
  return () => { if (stopPreview) stopPreview(); };   // frees the picture URLs when the screen is left
}
