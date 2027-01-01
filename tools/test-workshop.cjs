/* Functional smoke test for the localhost workshop and its GitHub Pages form.
   All writes are intercepted in the browser context; no real progress is changed. */
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require("playwright-core");

const ROOT = path.resolve(__dirname, "..");
const DASHBOARD = path.join(ROOT, "dashboard");
const LOCAL_URL = "http://127.0.0.1:48046/";
const EDGE = process.env.EDGE_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const CONTENT_TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml",
  ".webp": "image/webp", ".png": "image/png", ".glb": "model/gltf-binary",
  ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8",
};

function check(condition, message) {
  assert.ok(condition, message);
}

function contains(text, fragment, message) {
  assert.ok(String(text).includes(fragment), message || `Expected ${JSON.stringify(text)} to include ${JSON.stringify(fragment)}`);
}

async function text(locator) {
  return (await locator.innerText()).trim();
}

async function startStaticPagesServer() {
  const server = http.createServer((request, response) => {
    if (request.method !== "GET" && request.method !== "HEAD") {
      response.writeHead(405, { Allow: "GET, HEAD" });
      response.end();
      return;
    }
    let urlPath;
    try { urlPath = decodeURIComponent(new URL(request.url, "http://127.0.0.1").pathname); }
    catch { response.writeHead(400).end(); return; }
    const prefix = "/Iron-Man-Suit/";
    if (!urlPath.startsWith(prefix)) { response.writeHead(404).end(); return; }
    let relative = urlPath.slice(prefix.length);
    if (!relative || relative.endsWith("/")) relative += "index.html";
    const file = path.resolve(DASHBOARD, relative);
    if (file !== DASHBOARD && !file.startsWith(DASHBOARD + path.sep)) { response.writeHead(404).end(); return; }
    let stat;
    try { stat = fs.statSync(file); } catch { response.writeHead(404).end(); return; }
    if (!stat.isFile()) { response.writeHead(404).end(); return; }
    response.writeHead(200, {
      "Content-Type": CONTENT_TYPES[path.extname(file).toLowerCase()] || "application/octet-stream",
      "Content-Length": stat.size,
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    });
    if (request.method === "HEAD") response.end();
    else fs.createReadStream(file).pipe(response);
  });
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  return {
    server,
    url: `http://127.0.0.1:${server.address().port}/Iron-Man-Suit/`,
  };
}

async function guardWrites(context, ledger) {
  await context.route("**/*", async route => {
    const request = route.request();
    const method = request.method().toUpperCase();
    const url = new URL(request.url());
    if (method !== "GET" && method !== "HEAD") {
      ledger.blockedWrites.push({ method, pathname: url.pathname });
      if (method === "POST" && url.pathname === "/api/progress") {
        let body = {};
        try { body = request.postDataJSON() || {}; } catch { /* return a safe empty test result */ }
        ledger.syntheticProgressPosts.push({ id: body.id, state: body.state });
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            id: body.id, state: body.state, note: body.note || "", finish: body.finish || "raw",
            revision: Number(body.revision || 0) + 1, updated: "2026-12-31T00:00:00Z",
          }),
        });
      } else {
        await route.fulfill({ status: 403, contentType: "text/plain", body: "Blocked by functional test" });
      }
      return;
    }
    if (method === "GET" && (/\/workshop\/Plates\/[^/]+\.3mf$/i.test(url.pathname)
      || /\/project-file\/cad\/finish\/[^/]+\.3mf$/i.test(url.pathname))) {
      const filename = url.pathname.split("/").pop();
      ledger.syntheticDownloads.push({ pathname: url.pathname, filename });
      await route.fulfill({
        status: 200,
        headers: { "Content-Type": "application/octet-stream", "Content-Disposition": `attachment; filename="${filename}"` },
        body: Buffer.from("synthetic browser test download; not a real project file"),
      });
      return;
    }
    await route.continue();
  });
}

async function newSafeContext(browser, viewport) {
  const context = await browser.newContext({ viewport, acceptDownloads: true, serviceWorkers: "block" });
  const ledger = { blockedWrites: [], syntheticProgressPosts: [], syntheticDownloads: [] };
  await guardWrites(context, ledger);
  return { context, ledger };
}

function digest(buffer) {
  return crypto.createHash("sha256").update(buffer).digest("hex");
}

async function liveWorkbench(browser) {
  const { context, ledger } = await newSafeContext(browser, { width: 1440, height: 920 });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  await page.goto(LOCAL_URL, { waitUntil: "domcontentloaded" });
  await page.locator('#assembly[data-mode="3d"]').waitFor({ state: "attached", timeout: 60000 });
  await page.locator("#loading").waitFor({ state: "hidden", timeout: 60000 });
  check(await text(page.locator("#mark-number")) === "46", "localhost workbench should start on Mark 46");
  check((await text(page.locator("#model-mode"))).length > 0, "localhost should show its assembly mode label");
  check(/\d+ prints \/ \d+ stock/.test((await text(page.locator("#platform"))).toLowerCase()), "3D platform should expose print/stock counts");
  check(await page.locator("#printing").isVisible(), "local print plan should be visible");
  check(await page.locator("#price-grid").isVisible(), "local budget should be visible");

  await page.locator('[data-mark="43"]').click();
  check(await text(page.locator("#mark-number")) === "43", "Mark 43 switch should update the heading");
  check(await page.locator('[data-mark="43"]').getAttribute("aria-pressed") === "true", "Mark 43 button should be pressed");
  await page.locator('[data-mark="46"]').click();
  check(await text(page.locator("#mark-number")) === "46", "Mark 46 switch should restore the heading");

  await page.locator("#find-part").fill("C-C01");
  const commonButton = page.locator('#parts button[data-id="C-C01"]');
  await commonButton.waitFor({ state: "visible" });
  await commonButton.click();
  check(await text(page.locator("#part-code")) === "C-C01", "part search should select a common part");
  contains(await text(page.locator("#part-name")), "Integrated chest socket", "common part inspector name");
  await page.locator("#find-part").fill("");
  const faceplate = page.locator('#parts button[data-id="46-H10"]');
  await faceplate.waitFor({ state: "visible" });
  await faceplate.click();
  check(await text(page.locator("#part-code")) === "46-H10", "part index should select a Mark 46 part");
  contains(await text(page.locator("#part-name")), "Lift-up faceplate", "faceplate inspector name");
  check(await page.locator("#show-plate").isVisible(), "faceplate should expose its verified print plate");

  check(await page.locator("#build-topic").isVisible(), "Build log should be timestamped above the assembly");
  check(await page.locator('#display option[value="dock"]').count()===0,"Retired stand must not be shown");
  await page.locator("#display").selectOption("entry");
  const stages = new Set();
  for (let i = 0; i < 4; i++) {
    const step = page.locator('[data-step="'+i+'"]');
    await step.click();
    check(await step.getAttribute("aria-pressed")==="true","Pickup state "+i+" should be active");
    stages.add(digest(await page.locator("#viewport canvas").screenshot()));
  }
  check(stages.size===4,"Pickup poses should show four distinct physical positions");
  await page.locator("#display").selectOption("suit");
  await faceplate.click();
  for (const mode of ["armor", "ghost", "suit"]) {
    await page.locator("#display").selectOption(mode);
    check(await page.locator("#display").inputValue() === mode, `display mode ${mode} should be selectable`);
  }
  for (const camera of ["front", "back", "left", "right"]) {
    await page.locator(`[data-camera="${camera}"]`).click();
  }
  const canvas = page.locator("#viewport canvas");
  await page.locator('[data-camera="home"]').click();
  const before = digest(await canvas.screenshot());
  const box = await canvas.boundingBox();
  check(box && box.width > 100 && box.height > 100, "3D canvas should have a usable hit area");
  await page.mouse.move(box.x + box.width * 0.45, box.y + box.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.68, box.y + box.height * 0.56, { steps: 8 });
  await page.mouse.up();
  await page.waitForTimeout(150);
  const after = digest(await canvas.screenshot());
  check(before !== after, "dragging the WebGL canvas should change its rendered view");

  for (const pose of ["wing", "visor", "access"]) {
    const button = page.locator(`[data-pose="${pose}"]`);
    await button.click();
    check(await button.getAttribute("aria-pressed") === "true", `${pose} preview should toggle on`);
    await button.click();
    if (pose === "visor") {
      check(await button.getAttribute("aria-pressed") === "true", "visor removal is a second active preview state");
      contains(await text(button), "Refit visor", "visor removal control label");
      await button.click();
      check(await button.getAttribute("aria-pressed") === "false", "visor should return to the fitted state");
    } else {
      check(await button.getAttribute("aria-pressed") === "false", `${pose} preview should toggle off`);
    }
  }
  await page.locator("#focus").click();
  await page.locator("#isolate").click();
  check(await page.locator("#isolate").getAttribute("aria-pressed") === "true", "isolate control should toggle");
  await page.locator("#hide").click();
  check(await page.locator("#hide").getAttribute("aria-pressed") === "true", "hide control should toggle");
  await page.locator('[data-camera="home"]').click();
  check(await page.locator("#hide").getAttribute("aria-pressed") === "false", "home should clear hidden geometry");

  await page.locator('#parts button[data-id="46-H10"]').click();
  check(await text(page.locator("#part-code")) === "46-H10", "progress test should target the selected Mark 46 part");
  const state = page.locator("#piece-state");
  await state.selectOption("made");
  await page.waitForFunction(() => /Saved 46-H10 on this computer/.test(document.querySelector("#save-state")?.textContent || ""), null, { timeout: 10000 });
  check(ledger.syntheticProgressPosts.length === 1, "progress update should be intercepted exactly once");
  check(ledger.syntheticProgressPosts[0].id === "46-H10" && ledger.syntheticProgressPosts[0].state === "made",
    "intercepted progress write should carry the synthetic test selection");
  check(ledger.blockedWrites.every(row => row.method !== "GET" && row.method !== "HEAD"), "all unsafe requests must be intercepted");

  const actionLabels = (await page.locator("#print-actions a").allTextContents()).join(" ");
  contains(actionLabels, "Fit samples", "fit sample download label");
  contains(actionLabels, "Paint samples", "paint sample download label");
  contains(actionLabels, "Print book", "print book label");
  contains(actionLabels, "All plates", "plate archive label");
  await page.locator("#show-plate").click();
  await page.locator("#detail-dialog[open]").waitFor();
  const detailText = await text(page.locator("#detail-panel"));
  contains(detailText, "Download 3MF", "inspector plate download label");
  check(detailText.length > 30, "inspector should show the selected part's grouped plate details");
  const [plateDownload] = await Promise.all([
    page.waitForEvent("download"), page.locator('#detail-panel a[href$=".3mf"]').click(),
  ]);
  check(plateDownload.suggestedFilename().endsWith(".3mf"), "plate project should download as 3MF");
  check(ledger.syntheticDownloads.some(row => row.filename.endsWith(".3mf")), "download should be served by the synthetic route, not the real file");
  await page.locator("#detail-dialog .dialog-close").click();

  const price = page.locator("#price");
  check(/\$[\d,]+/.test(await text(price)), "budget should show a formatted amount");
  const originalPrice = await text(price);
  await page.locator("#with-paint").uncheck();
  check(await text(price) !== originalPrice,"Finish should update price");
  await page.locator("#with-paint").check();
  await page.locator("#scenario").selectOption("twoCompleteSets");
  check(await text(price) !== originalPrice, "budget scenario switch should recompute the amount");
  contains(await text(page.locator("#price-basis")), "Two wearable suits", "budget scenario explanation");

  if (await page.locator("#plate-drawer").isVisible()) {
    await page.locator("#plate-drawer summary").click();
    await page.waitForFunction(() => /\d+ of \d+ plates/.test(document.querySelector("#plate-count")?.textContent || ""), null, { timeout: 5000 });
    await page.locator("#find-plate").fill("");
    const row = page.locator("#plate-rack li").first();
    await row.waitFor({ state: "visible" });
    const plateLabels = await page.locator("#plate-rack").innerText();
    contains(plateLabels, "3MF", "plate download label");
    await page.locator("#unfinished").check();
    await row.waitFor({ state: "visible" });
  } else {
    check(await page.locator("#plate-drawer").isHidden(), "empty plate inventory should hide the optional plate rack");
  }

  const [csvDownload] = await Promise.all([
    page.waitForEvent("download"), page.locator("#export").click(),
  ]);
  check(csvDownload.suggestedFilename() === "Mark-43-46-progress.csv", "progress export should have its CSV filename");
  check(pageErrors.length === 0, `localhost page errors: ${pageErrors.join("; ")}`);
  await context.close();
  return { interceptedWrites: ledger.blockedWrites.length, syntheticDownloads: ledger.syntheticDownloads.length };
}

async function testStaticPages(browser, staticUrl) {
  const { context, ledger } = await newSafeContext(browser, { width: 1280, height: 860 });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  await page.goto(staticUrl, { waitUntil: "domcontentloaded" });
  await page.locator('#assembly[data-mode="3d"]').waitFor({ state: "attached", timeout: 60000 });
  await page.locator("#loading").waitFor({ state: "hidden", timeout: 60000 });
  check((await text(page.locator("#model-mode"))).length > 0, "Pages path should show its catalog mode label");
  check(await page.locator("#print-nav").isHidden(), "static display should not present private print plan");

  await page.locator('[data-mark="43"]').click();
  check(await text(page.locator("#mark-number")) === "43", "static Mark 43 switch");
  await page.locator('[data-mark="46"]').click();
  const search = page.locator("#find-part");
  await search.fill("46-H10");
  const result = page.locator('#parts button[data-id="46-H10"]');
  await result.waitFor({ state: "visible" });
  await result.click();
  check(await text(page.locator("#part-code")) === "46-H10", "static inspector should select a catalog part");

  const scenario = page.locator("#scenario");
  check(await scenario.isVisible(), "static budget should be visible");
  const initialBudget = await text(page.locator("#price"));
  await scenario.selectOption("mark43Alone");
  check(await text(page.locator("#price")) !== initialBudget, "static budget should react to scenario changes");
  contains(await text(page.locator("#price-basis")), "Mark 43", "static budget explanation");
  await page.locator("#search").fill("Budget");
  const budgetFile = page.locator('#file-list a[href*="Mark%2043%20and%2046%20Suit%20Budget.xlsx"], #file-list a[href*="Mark 43 and 46 Suit Budget.xlsx"]').first();
  await budgetFile.waitFor({ state: "visible" });
  check((await budgetFile.getAttribute("href")).includes("outputs/mark43-46-budget"), "static budget file should link to the repository file");

  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(100);
  const width = await page.evaluate(() => ({ viewport: document.documentElement.clientWidth, content: document.documentElement.scrollWidth }));
  check(width.content <= width.viewport + 1, `static mobile layout overflows horizontally (${width.content}/${width.viewport})`);
  check(await page.locator("#assembly").isVisible(), "static assembly remains available on mobile");
  check(ledger.blockedWrites.length === 0, "static demo should not issue non-GET/HEAD requests");
  check(pageErrors.length === 0, `static page errors: ${pageErrors.join("; ")}`);
  await context.close();
}

async function noWebglFallback(browser, staticUrl) {
  const { context, ledger } = await newSafeContext(browser, { width: 1280, height: 860 });
  await context.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (kind, ...args) {
      if (["webgl", "webgl2", "experimental-webgl"].includes(String(kind).toLowerCase())) return null;
      return original.call(this, kind, ...args);
    };
  });
  const page = await context.newPage();
  await page.goto(staticUrl, { waitUntil: "domcontentloaded" });
  await page.locator('#assembly[data-mode="still"]').waitFor({ state: "attached", timeout: 60000 });
  await page.locator("#still").waitFor({ state: "visible" });
  check((await page.locator("#still").getAttribute("src")).includes("Front-46.webp"), "no-WebGL fallback should show the current mark still");
  check(await page.locator("#isolate").isHidden(), "3D-only controls should be hidden without WebGL");
  await page.locator('[data-mark="43"]').click();
  check((await page.locator("#still").getAttribute("src")).includes("Front-43.webp"), "still fallback should track mark changes");
  await page.locator('[data-mark="46"]').click();
  await page.locator('#parts button[data-id="46-H10"]').click();
  check(await text(page.locator("#part-code")) === "46-H10", "part index and inspector should remain usable without WebGL");
  check(ledger.blockedWrites.length === 0, "no-WebGL display should not write progress");
  await context.close();
}

async function main() {
  check(fs.existsSync(EDGE), `Edge executable not found: ${EDGE}`);
  const staticServer = await startStaticPagesServer();
  const browser = await chromium.launch({
    executablePath: EDGE,
    headless: true,
    args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--no-first-run"],
  });
  try {
    console.log("Testing live localhost workbench with all unsafe requests intercepted...");
    const local = await liveWorkbench(browser);
    console.log(`Live workbench passed (${local.interceptedWrites} unsafe request(s) intercepted; ${local.syntheticDownloads} synthetic file download(s)).`);
    console.log("Testing static Pages path and mobile layout...");
    await testStaticPages(browser, staticServer.url);
    console.log("Static Pages and mobile checks passed.");
    console.log("Testing no-WebGL fallback...");
    await noWebglFallback(browser, staticServer.url);
    console.log("No-WebGL fallback checks passed.");
    console.log("All workshop browser functional checks passed.");
  } finally {
    await browser.close();
    await new Promise(resolve => staticServer.server.close(resolve));
  }
}

main().catch(error => {
  console.error(error.stack || error);
  process.exitCode = 1;
});
