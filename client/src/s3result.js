// The S3 result: the 3D model and the depth map, with a switch for what to show (3D model, depth map, or both).
// Used by the job result screen and the bench run screen. Returns { dispose, depth } where `depth` is the promise of the
// depth map picture (for the PDF report).
import { showViewer } from "./viewer.js";
import { renderDepthMap, showDepthMap } from "./depthmap.js";
import { icons } from "./icons.js";

export function showS3Result(box, urlFor, files, name = "result") {
  box.innerHTML = `
    <div class="view-switch" role="group" aria-label="What to show">
      <button type="button" data-view="3d">${icons.cube} 3D model</button>
      <button type="button" data-view="depth">${icons.height} Depth map</button>
      <button type="button" data-view="both">${icons.image} Both</button>
    </div>
    <div class="s3-views" id="s3-views">
      <div id="s3-3d"></div>
      <div id="s3-depth"></div>
    </div>`;
  const views = box.querySelector("#s3-views");
  const slot3d = box.querySelector("#s3-3d"), slotDepth = box.querySelector("#s3-depth");
  const depth = renderDepthMap(urlFor, files);
  depth.catch(() => {});                       // the panel shows the error; the report reads the same promise
  showDepthMap(slotDepth, depth, name + "_depth_map.png");

  // The 3D viewer holds a WebGL context and a render loop, so it only exists while it is on screen.
  let stop3d = null;
  const choose = (view) => {
    views.className = "s3-views " + view;
    slot3d.hidden = view === "depth";
    slotDepth.hidden = view === "3d";
    for (const b of box.querySelectorAll(".view-switch button")) b.classList.toggle("active", b.dataset.view === view);
    if (view === "depth") { if (stop3d) { stop3d(); stop3d = null; slot3d.innerHTML = ""; } }
    else if (!stop3d) stop3d = showViewer(slot3d, urlFor, files);
  };
  for (const b of box.querySelectorAll(".view-switch button")) b.onclick = () => choose(b.dataset.view);
  choose("both");

  return { depth, dispose: () => { if (stop3d) stop3d(); stop3d = null; } };
}
