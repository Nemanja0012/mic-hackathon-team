// Router. The job lives in the URL (#/job/<id>), so a reload or a second tab shows the same thing.
// The only thing kept in memory is the file chosen on the start screen (a File cannot go in a URL).
import "./style.css";
import { health } from "./api.js";
import { showStart } from "./start.js";

const app = document.getElementById("app");

function route() {
  const hash = location.hash.replace(/^#/, "") || "/";
  const job = hash.match(/^\/job\/([A-Za-z0-9]+)$/);
  if (hash === "/settings") {
    app.innerHTML = '<div class="box">The settings screen is not built yet.</div>';
  } else if (job) {
    app.innerHTML = '<div class="box">The results screen is not built yet. Job: ' + job[1] + "</div>";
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

window.addEventListener("hashchange", route);
checkServer();
route();
