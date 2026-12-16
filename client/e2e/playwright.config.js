// Builds the client, starts the server on port 8765 with an empty data folder, and runs the tests in Chromium.
import { defineConfig, devices } from "@playwright/test";

const PORT = 8765;

export default defineConfig({
  testDir: ".",
  testMatch: "*.spec.js",
  globalSetup: "./global-setup.js",
  timeout: 180_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    acceptDownloads: true,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command:
      `npm --prefix .. run build && cd ../../server && ` +
      `SERVER_DATA_DIR="$(mktemp -d)" JOB_WORKERS=2 .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port ${PORT}`,
    url: `http://127.0.0.1:${PORT}/api/health`,
    timeout: 180_000,
    reuseExistingServer: false,
  },
});
