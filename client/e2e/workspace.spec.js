// What the user sees and clicks: workspaces, many samples, tabs, export and import, and the 3D viewer.
// Decision 0005. Written before the code, so these fail until it is built.
// Page hooks used here (data-testid names and window.__semStats) are listed in the decision, section 8.
import { test, expect } from "@playwright/test";
import { fileURLToPath } from "node:url";
import fs from "node:fs";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const sample = (i) => path.join(here, ".samples", `sample${String(i).padStart(2, "0")}.zip`);
const samples = (from, to) => Array.from({ length: to - from + 1 }, (_, k) => sample(from + k));

const WS_URL = /#\/w\/([A-Za-z0-9]{16,})$/;

async function openNewWorkspace(page) {
  await page.goto("/");
  await expect(page).toHaveURL(WS_URL);
  return page.url().match(WS_URL)[1];
}

const cards = (page) => page.getByTestId("sample-card");

async function upload(page, files) {
  await page.getByTestId("upload-input").setInputFiles(files);
}

async function expectAllDone(page, count, timeout = 120_000) {
  await expect(cards(page)).toHaveCount(count, { timeout });
  await expect(page.locator('[data-testid="sample-card"]:not([data-status="done"])')).toHaveCount(0, { timeout });
}

const stats = (page) => page.evaluate(() => ({ ...window.__semStats }));

async function openSample(page, n) {
  await cards(page).nth(n).getByTestId("sample-link").click();
  await expect(page).toHaveURL(/#\/w\/[A-Za-z0-9]+\/s\/[A-Za-z0-9]+$/);
  await expect(page.getByTestId("viewer")).toBeVisible();
  await expect.poll(async () => (await stats(page)).framesDrawn).toBeGreaterThan(0);
}

async function drag(page, locator) {
  const box = await locator.boundingBox();
  const x = box.x + box.width / 2, y = box.y + box.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  for (let k = 1; k <= 10; k++) await page.mouse.move(x + k * 12, y + k * 4);
  await page.mouse.up();
}

// ---------- opening the site ----------

test("opening the site starts an empty workspace and checks in with the server", async ({ page }) => {
  const ping = page.waitForRequest((r) => /\/api\/workspaces\/[A-Za-z0-9]+\/ping$/.test(r.url()) && r.method() === "POST");
  await openNewWorkspace(page);
  await ping;
  await expect(cards(page)).toHaveCount(0);
  await expect(page.getByTestId("sample-count")).toContainText("0");
  await expect(page.getByTestId("space-left")).toBeVisible();
});

// ---------- 16 samples, then 17 and 18 ----------

test("upload 16 samples, then 17 and 18: all 18 are kept, in order", async ({ page }) => {
  await openNewWorkspace(page);
  await upload(page, samples(1, 16));
  await expect(cards(page)).toHaveCount(16); // cards show up at once, before processing ends
  await expectAllDone(page, 16);
  await upload(page, samples(17, 18));
  await expectAllDone(page, 18);
  const names = await cards(page).evaluateAll((els) => els.map((e) => e.textContent));
  names.forEach((t, k) => expect(t).toContain(`sample${String(k + 1).padStart(2, "0")}`));
  await expect(page.getByTestId("sample-count")).toContainText("18");
});

// ---------- tabs ----------

test("a second tab of the same workspace sees new samples without reloading", async ({ context }) => {
  const a = await context.newPage();
  const wid = await openNewWorkspace(a);
  const b = await context.newPage();
  await b.goto(`/#/w/${wid}`);
  await expect(cards(b)).toHaveCount(0);
  await upload(a, samples(1, 2));
  await expect(cards(b)).toHaveCount(2, { timeout: 3_000 }); // tabs tell each other straight away
});

test("a sample opens in its own tab and stays in the same workspace", async ({ page, context }) => {
  const wid = await openNewWorkspace(page);
  await upload(page, samples(3, 4));
  await expectAllDone(page, 2);
  const href = await cards(page).nth(1).getByTestId("sample-link").getAttribute("href");
  expect(href).toMatch(new RegExp(`^#/w/${wid}/s/[A-Za-z0-9]+$`));
  const tab = await context.newPage();
  await tab.goto("/" + href);
  await expect(tab.getByTestId("viewer")).toBeVisible();
  await tab.getByTestId("back-to-workspace").click();
  await expect(tab).toHaveURL(new RegExp(`#/w/${wid}$`));
  await expect(cards(tab)).toHaveCount(2);
});

test("removing a sample in one tab removes it in the other", async ({ context }) => {
  const a = await context.newPage();
  const wid = await openNewWorkspace(a);
  await upload(a, samples(5, 7));
  await expectAllDone(a, 3);
  const b = await context.newPage();
  await b.goto(`/#/w/${wid}`);
  await expect(cards(b)).toHaveCount(3);
  a.once("dialog", (d) => d.accept());
  await cards(a).nth(0).getByTestId("sample-delete").click();
  await expect(cards(a)).toHaveCount(2);
  await expect(cards(b)).toHaveCount(2, { timeout: 3_000 });
});

// ---------- never stale ----------

test("a reload always shows what is on the server now", async ({ page, request }) => {
  const wid = await openNewWorkspace(page);
  await upload(page, samples(8, 10));
  await expectAllDone(page, 3);
  const ws = await (await request.get(`/api/workspaces/${wid}`)).json();
  // someone removes a sample from outside this tab (another browser, a script)
  expect((await request.delete(`/api/workspaces/${wid}/samples/${ws.samples[0].sample_id}`)).status()).toBe(204);
  await page.reload();
  await expect(page).toHaveURL(new RegExp(`#/w/${wid}$`)); // the workspace survives a hard reload
  await expect(cards(page)).toHaveCount(2);
});

// ---------- 3D viewer ----------

test("the sample grid runs no live 3D", async ({ page }) => {
  await openNewWorkspace(page);
  await upload(page, samples(11, 14));
  await expectAllDone(page, 4);
  expect((await stats(page)).liveViewers ?? 0).toBe(0);
  await expect(page.locator("[data-testid=sample-card] canvas")).toHaveCount(0);
});

test("the 3D viewer draws only while the user moves it", async ({ page }) => {
  await openNewWorkspace(page);
  await upload(page, samples(15, 15));
  await expectAllDone(page, 1);
  await openSample(page, 0);
  await page.waitForTimeout(1500); // let loading and settling finish
  const idle1 = (await stats(page)).framesDrawn;
  await page.waitForTimeout(1500);
  expect((await stats(page)).framesDrawn).toBe(idle1); // idle: no frames
  await drag(page, page.getByTestId("viewer"));
  const moved = (await stats(page)).framesDrawn;
  expect(moved).toBeGreaterThan(idle1);
  await page.waitForTimeout(1500); // the motion settles
  const settled = (await stats(page)).framesDrawn;
  await page.waitForTimeout(1500);
  expect((await stats(page)).framesDrawn).toBe(settled);
  expect((await stats(page)).liveViewers).toBe(1);
});

test("view modes and height scale redraw once and keep the camera", async ({ page }) => {
  await openNewWorkspace(page);
  await upload(page, samples(16, 16));
  await expectAllDone(page, 1);
  await openSample(page, 0);
  await page.waitForTimeout(1500);
  for (const mode of ["view-mode-height", "view-mode-wire", "view-mode-image"]) {
    const before = (await stats(page)).framesDrawn;
    await page.getByTestId(mode).click();
    await expect.poll(async () => (await stats(page)).framesDrawn).toBeGreaterThan(before);
  }
  const before = (await stats(page)).framesDrawn;
  await page.getByTestId("z-scale").fill("3");
  await expect.poll(async () => (await stats(page)).framesDrawn).toBeGreaterThan(before);
});

test("a tab keeps at most 4 models in memory", async ({ page }) => {
  const wid = await openNewWorkspace(page);
  await upload(page, samples(17, 22));
  await expectAllDone(page, 6);
  for (let n = 0; n < 6; n++) {
    await openSample(page, n);
    await page.getByTestId("back-to-workspace").click();
    await expect(page).toHaveURL(new RegExp(`#/w/${wid}$`));
  }
  const s = await stats(page);
  expect(s.cachedModels).toBeGreaterThan(0);
  expect(s.cachedModels).toBeLessThanOrEqual(4);
  expect(s.liveViewers ?? 0).toBe(0); // leaving a sample frees its viewer
});

test("compare shows up to 4 samples side by side", async ({ page }) => {
  await openNewWorkspace(page);
  await upload(page, samples(1, 5));
  await expectAllDone(page, 5);
  for (let n = 0; n < 4; n++) await cards(page).nth(n).getByTestId("sample-select").check();
  await expect(cards(page).nth(4).getByTestId("sample-select")).toBeDisabled();
  await page.getByTestId("compare").click();
  await expect(page.getByTestId("compare-view")).toHaveCount(4);
  await expect.poll(async () => (await stats(page)).liveViewers).toBe(4);
  await expect(page.locator("canvas")).toHaveCount(1); // one shared renderer for all views
  await page.waitForTimeout(1500);
  const idle = (await stats(page)).framesDrawn;
  await drag(page, page.getByTestId("compare-view").first());
  expect((await stats(page)).framesDrawn).toBeGreaterThan(idle);
});

// ---------- finishing, export and import ----------

test("leaving warns until the workspace is exported", async ({ context }) => {
  const page = await context.newPage();
  await openNewWorkspace(page);
  await upload(page, samples(6, 6));
  await expectAllDone(page, 1);
  await page.getByTestId("sample-count").click(); // a real user gesture, browsers need one for the warning
  const dialog = new Promise((res) => page.once("dialog", (d) => { res(d.type()); d.dismiss(); }));
  await page.close({ runBeforeUnload: true });
  expect(await dialog).toBe("beforeunload");

  const done = await context.newPage();
  await openNewWorkspace(done);
  await upload(done, samples(7, 7));
  await expectAllDone(done, 1);
  const dl = done.waitForEvent("download");
  await done.getByTestId("export").click();
  await (await dl).path();
  let warned = false;
  done.on("dialog", (d) => { warned = true; d.dismiss(); });
  await done.close({ runBeforeUnload: true });
  await new Promise((r) => setTimeout(r, 1000));
  expect(warned).toBe(false);
});

test("export, delete, then import later and carry on", async ({ page }) => {
  const wid = await openNewWorkspace(page);
  await upload(page, samples(8, 10));
  await expectAllDone(page, 3);

  const dl = page.waitForEvent("download");
  await page.getByTestId("export").click();
  const download = await dl;
  expect(download.suggestedFilename()).toMatch(/\.zip$/);
  const file = path.join(here, "test-results", `export-${wid}.zip`);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  await download.saveAs(file);
  expect(fs.statSync(file).size).toBeGreaterThan(1000);

  page.once("dialog", (d) => d.accept());
  await page.getByTestId("delete-workspace").click();
  await expect(page).toHaveURL(WS_URL);
  expect(page.url()).not.toContain(wid); // a fresh, empty workspace
  await expect(cards(page)).toHaveCount(0);

  await page.goto(`/#/w/${wid}`);
  await expect(page.getByTestId("workspace-gone")).toBeVisible();

  await page.getByTestId("import-input").setInputFiles(file);
  await expect(page).toHaveURL(WS_URL);
  const imported = page.url().match(WS_URL)[1];
  expect(imported).not.toBe(wid);
  await expectAllDone(page, 3, 5_000); // nothing is computed again
  await upload(page, samples(11, 11));
  await expectAllDone(page, 4);
});

test("a bad import file is refused with a message and creates nothing", async ({ page }) => {
  const wid = await openNewWorkspace(page);
  const junk = path.join(here, "test-results", "junk.zip");
  fs.mkdirSync(path.dirname(junk), { recursive: true });
  fs.writeFileSync(junk, "not a workspace");
  await page.getByTestId("import-input").setInputFiles(junk);
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`#/w/${wid}$`));
});
