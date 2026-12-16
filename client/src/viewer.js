// S3 3D viewer (three.js). Loads model_lod.ply first (small, fast), then swaps in model.ply when it has downloaded.
// Mouse: left drag rotates, wheel zooms, right drag pans. Units are um, z is up.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { PLYLoader } from "three/examples/jsm/loaders/PLYLoader.js";
import { icons } from "./icons.js";

// urlFor(name): file name (as listed in `files`) -> URL. Lets both the job flow (/api/jobs) and the bench run
// flow (/api/runs) share this viewer.
export function showViewer(box, urlFor, files) {
  box.innerHTML = `
    <div class="box">
      <div class="row">
        <span class="grow" id="model-state">loading preview model...</span>
        <button id="reset" class="btn">${icons.reset} Reset view</button>
      </div>
      <div id="stage" class="stage"></div>
      <p id="model-error" class="error"></p>
      <p class="hint">Left drag: rotate. Wheel: zoom. Right drag: pan. Units: um, z up.</p>
    </div>`;
  const stage = box.querySelector("#stage");
  const stateEl = box.querySelector("#model-state");
  const errEl = box.querySelector("#model-error");

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  stage.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const BG = { light: new THREE.Color(0xefede4), dark: new THREE.Color(0x141413) };  // follows the theme switch
  scene.background = BG.light;
  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 1e6);
  camera.up.set(0, 0, 1);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  scene.add(new THREE.AmbientLight(0xffffff, 0.6));
  const light = new THREE.DirectionalLight(0xffffff, 1.2);
  scene.add(light);

  let object = null;
  let home = null; // {position, target} of the first fit, for Reset view

  function resize() {
    const w = stage.clientWidth || 600;
    const h = stage.clientHeight || 450;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(stage);
  resize();

  function fit(geometry) {
    geometry.computeBoundingSphere();
    const { center, radius } = geometry.boundingSphere;
    const dist = radius / Math.sin((camera.fov * Math.PI) / 360);
    camera.position.set(center.x + dist * 0.6, center.y - dist * 0.8, center.z + dist * 0.6);
    camera.near = radius / 100;
    camera.far = radius * 100;
    camera.updateProjectionMatrix();
    controls.target.copy(center);
    controls.update();
    home = { position: camera.position.clone(), target: center.clone() };
  }

  function show(geometry, first) {
    if (!geometry.attributes.normal && geometry.index) geometry.computeVertexNormals();
    const hasColor = !!geometry.attributes.color;
    let next;
    if (geometry.index) {
      next = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({
        color: hasColor ? 0xffffff : 0x8899aa, vertexColors: hasColor, side: THREE.DoubleSide, flatShading: !geometry.attributes.normal,
      }));
    } else {
      next = new THREE.Points(geometry, new THREE.PointsMaterial({ size: 1, sizeAttenuation: false, vertexColors: hasColor, color: hasColor ? 0xffffff : 0x335577 }));
    }
    if (object) {
      scene.remove(object);
      object.geometry.dispose();
      object.material.dispose();
    }
    object = next;
    scene.add(object);
    if (first) fit(geometry); // keep the user's camera when the full model replaces the preview
  }

  let disposed = false;
  const loader = new PLYLoader();
  const load = (name) => new Promise((res, rej) => loader.load(urlFor(name), res, undefined, rej));

  (async () => {
    const lod = files.find((f) => f.endsWith("model_lod.ply"));
    const full = files.find((f) => f.endsWith("model.ply") && f !== lod);
    try {
      if (lod) {
        const g = await load(lod);
        if (disposed) return;
        show(g, true);
        stateEl.textContent = full ? "showing preview model (model_lod.ply), loading full model..." : "showing model_lod.ply";
      }
      if (full) {
        const g = await load(full);
        if (disposed) return;
        show(g, !lod);
        stateEl.textContent = "showing full model (model.ply)";
      }
      if (!lod && !full) stateEl.textContent = "this job has no model file";
    } catch (e) {
      if (!disposed) {
        stateEl.textContent = "could not load the model";
        errEl.textContent = String(e && e.message ? e.message : e);
      }
    }
  })();

  box.querySelector("#reset").onclick = () => {
    if (!home) return;
    camera.position.copy(home.position);
    controls.target.copy(home.target);
    controls.update();
  };

  function animate() {
    if (disposed) return;
    requestAnimationFrame(animate);
    const want = document.documentElement.dataset.theme === "dark" ? BG.dark : BG.light;
    if (scene.background !== want) scene.background = want;
    light.position.copy(camera.position);
    controls.update();
    renderer.render(scene, camera);
  }
  animate();

  return () => {
    disposed = true;
    observer.disconnect();
    controls.dispose();
    if (object) {
      object.geometry.dispose();
      object.material.dispose();
    }
    renderer.dispose();
  };
}
