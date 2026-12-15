// Router. The job lives in the URL (#/job/<id>), so a reload or a second tab shows the same thing.
// The only thing kept in memory is the file chosen on the start screen (a File cannot go in a URL).
import "./style.css";
import { health } from "./api.js";
import { icons } from "./icons.js";
import { showStart } from "./start.js";
import { showResults } from "./results.js";
import { showSettings } from "./settings.js";

const app = document.getElementById("app");

let dispose = null; // stops polling and frees the 3D viewer of the screen being left

function route() {
  if (dispose) { dispose(); dispose = null; }
  const hash = location.hash.replace(/^#/, "") || "/";
  const job = hash.match(/^\/job\/([A-Za-z0-9]+)$/);
  const stepNow = hash === "/settings" ? 2 : job ? 3 : 1;
  for (const n of [1, 2, 3]) document.getElementById("step-" + n).classList.toggle("active", n === stepNow);
  if (hash === "/settings") {
    showSettings(app);
  } else if (job) {
    dispose = showResults(app, job[1]);
  } else {
    showStart(app);
  }
}

async function checkServer() {
  const el = document.getElementById("server-state");
  try {
    await health();
    el.textContent = "server: ok";
    el.className = "";
  } catch (e) {
    el.textContent = "server: " + e.message;
    el.className = "bad";
  }
}

document.getElementById("brand").innerHTML = icons.cube + " SEM 3D surfaces";
window.addEventListener("hashchange", route);
checkServer();
route();
