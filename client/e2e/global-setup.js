// Makes 24 small S2 frame sets in .samples/ with the server's Python (numpy and Pillow are there).
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));

export default function globalSetup() {
  const python = path.join(here, "../../server/.venv/bin/python");
  execFileSync(python, [path.join(here, "make_samples.py"), path.join(here, ".samples"), "24"], { stdio: "inherit" });
}
