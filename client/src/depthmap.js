// Depth map of an S3 model: a top view (looking down the z axis) of the PLY, coloured by height z [um].
// It is drawn in the browser from the model the server already made (model_lod.ply, or model.ply when there is no
// preview model), so it needs nothing new from the server. Returns a PNG as a data URL plus the numbers for the legend.
import * as THREE from "three";
import { PLYLoader } from "three/examples/jsm/loaders/PLYLoader.js";

// Low to high. Same colours for the picture and for the legend bar.
export const DEPTH_STOPS = [[0, "#30123b"], [0.15, "#4662d7"], [0.3, "#36aaf9"], [0.45, "#1ae4b6"], [0.6, "#72fe5e"], [0.75, "#d2e935"], [0.9, "#fe9b2d"], [1, "#d93806"]];
export const depthGradientCss = () => "linear-gradient(to right, " + DEPTH_STOPS.map(([t, c]) => `${c} ${(t * 100).toFixed(0)}%`).join(", ") + ")";

function colourStrip() {
  const c = document.createElement("canvas");
  c.width = 256; c.height = 1;
  const g = c.getContext("2d");
  const grad = g.createLinearGradient(0, 0, 256, 0);
  for (const [t, col] of DEPTH_STOPS) grad.addColorStop(t, col);
  g.fillStyle = grad; g.fillRect(0, 0, 256, 1);
  return c;
}

// z range without the extreme outliers (0.5 % at each end), so one stray point does not flatten the picture.
function zRange(position) {
  const n = position.count, step = Math.max(1, Math.floor(n / 200000));
  const zs = [];
  for (let i = 0; i < n; i += step) zs.push(position.getZ(i));
  zs.sort((a, b) => a - b);
  const lo = zs[Math.floor(zs.length * 0.005)], hi = zs[Math.min(zs.length - 1, Math.ceil(zs.length * 0.995))];
  return hi > lo ? [lo, hi] : [zs[0], zs[0] + 1];
}

/** urlFor(name) -> URL; files: names the job or run lists. Resolves to { dataUrl, zMin, zMax, widthUm, heightUm, px }, or null without a model. */
export async function renderDepthMap(urlFor, files, maxPx = 1400) {
  const lod = files.find((f) => f.endsWith("model_lod.ply"));
  const full = files.find((f) => f.endsWith("model.ply") && f !== lod);
  const name = lod || full;
  if (!name) return null;
  const geometry = await new Promise((res, rej) => new PLYLoader().load(urlFor(name), res, undefined, rej));
  if (!geometry.attributes.position || !geometry.attributes.position.count) throw new Error("The model file has no points.");
  geometry.computeBoundingBox();
  const bb = geometry.boundingBox;
  const [zMin, zMax] = zRange(geometry.attributes.position);
  const wUm = bb.max.x - bb.min.x || 1, hUm = bb.max.y - bb.min.y || 1;
  const k = maxPx / Math.max(wUm, hUm);
  const w = Math.max(2, Math.round(wUm * k)), h = Math.max(2, Math.round(hUm * k));

  const renderer = new THREE.WebGLRenderer({ antialias: false, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(w, h, false);
  renderer.setClearColor(0x000000, 0);
  const strip = new THREE.CanvasTexture(colourStrip());
  strip.minFilter = strip.magFilter = THREE.LinearFilter;
  const material = new THREE.ShaderMaterial({
    side: THREE.DoubleSide,
    uniforms: { map: { value: strip }, zMin: { value: zMin }, zMax: { value: zMax } },
    vertexShader: "varying float vZ; void main() { vZ = position.z; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_PointSize = 4.0; }",
    fragmentShader: "varying float vZ; uniform sampler2D map; uniform float zMin; uniform float zMax; void main() { float t = clamp((vZ - zMin) / (zMax - zMin), 0.0, 1.0); gl_FragColor = vec4(texture2D(map, vec2(t, 0.5)).rgb, 1.0); }",
  });
  const object = geometry.index ? new THREE.Mesh(geometry, material) : new THREE.Points(geometry, material);
  const scene = new THREE.Scene();
  scene.add(object);
  const cx = (bb.min.x + bb.max.x) / 2, cy = (bb.min.y + bb.max.y) / 2;
  const camera = new THREE.OrthographicCamera(-wUm / 2, wUm / 2, hUm / 2, -hUm / 2, 0.01, bb.max.z - bb.min.z + 10);
  camera.position.set(cx, cy, bb.max.z + 5);
  camera.lookAt(cx, cy, bb.min.z);
  renderer.render(scene, camera);
  const dataUrl = renderer.domElement.toDataURL("image/png");
  geometry.dispose(); material.dispose(); strip.dispose(); renderer.dispose(); renderer.forceContextLoss();
  return { dataUrl, zMin, zMax, widthUm: wUm, heightUm: hUm, px: [w, h] };
}

/** The depth map panel. `depth` is the promise from renderDepthMap. Returns nothing to dispose (the picture is a plain image). */
export function showDepthMap(box, depth, fileName = "depth_map.png") {
  box.innerHTML = `
    <div class="box depth-box">
      <div class="row">
        <h2 class="grow">Depth map</h2>
        <a id="dm-download" class="btn" download="${fileName}" hidden>↓ Depth map (PNG)</a>
      </div>
      <div id="dm-body" class="hint">Drawing the depth map…</div>
    </div>`;
  const body = box.querySelector("#dm-body");
  depth.then((d) => {
    if (!d) { body.textContent = "This result has no model file, so there is no depth map."; return; }
    const f = (v) => v.toFixed(Math.abs(v) < 10 ? 2 : 1);
    body.className = "";
    body.innerHTML = `
      <img class="pixmap depth-img" alt="depth map: top view of the model, coloured by height">
      <div class="depth-legend" aria-label="Height colour scale">
        <span>${f(d.zMin)}</span><span class="bar" style="background:${depthGradientCss()}"></span><span>${f(d.zMax)} µm</span>
      </div>
      <p class="hint">Top view of the model. Colour is the height z [um]. Field of view ${f(d.widthUm)} × ${f(d.heightUm)} µm.</p>`;
    body.querySelector("img").src = d.dataUrl;
    const a = box.querySelector("#dm-download");
    a.href = d.dataUrl; a.hidden = false;
  }).catch((e) => { body.className = "error"; body.textContent = "Could not draw the depth map: " + (e && e.message ? e.message : e); });
}
