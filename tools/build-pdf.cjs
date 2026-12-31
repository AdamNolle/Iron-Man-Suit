const fs = require("node:fs");
const { pathToFileURL } = require("node:url");
fs.mkdirSync("build", { recursive: true });
const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  try {
    const p = await b.newPage({ viewport: { width: 1140, height: 850 } });
    const errors = [];
    p.on("pageerror", (error) => errors.push(error.message));
    await p.goto(pathToFileURL("fit/measurements.html").href);
    await p.screenshot({ path: "build/desktop.png" });
    await p.pdf({
      path: "build/mark46-measurements.pdf",
      preferCSSPageSize: true,
      printBackground: true,
    });
    assert.equal(await p.locator("section").count(), 7);
    assert.equal(await p.locator("input[type=number]").count(), 134);
    for (const width of [1140, 735, 390, 320]) {
      await p.setViewportSize({ width, height: 820 });
      for (let i = 0; i < 7; i++) {
        await p.selectOption("#jump", String(i));
        assert.equal(
          await p.evaluate(() => document.documentElement.scrollWidth),
          width,
        );
        if (width === 390 && i === 3)
          await p.screenshot({ path: "build/phone.png" });
      }
    }
    await p.click("#next");
    await p.fill("[name=stature]", "1810");
    await p.fill("[name=start_notes]", "Test only");
    await p.selectOption("#jump", "3");
    await p.fill("[name=upper_arm_left]", "310.5");
    await p.fill("[name=upper_arm_right]", "0");
    await p.click("#save");
    assert.equal(
      await p.evaluate(() => document.activeElement.name),
      "upper_arm_right",
    );
    await p.fill("[name=upper_arm_right]", "308");
    const wait = p.waitForEvent("download");
    await p.click("#save");
    const d = await wait;
    const path = await d.path();
    const data = JSON.parse(require("fs").readFileSync(path));
    assert.deepEqual(data.measurements, {
      stature: 1810,
      upper_arm_left: 310.5,
      upper_arm_right: 308,
    });
    await p.reload();
    await p.setInputFiles("#file", path);
    await p.waitForFunction(() =>
      document.getElementById("notice").textContent.startsWith("Loaded"),
    );
    assert.equal(await p.inputValue("[name=start_notes]"), "Test only");
    assert.equal(await p.inputValue("[name=upper_arm_left]"), "310.5");
    await p.setInputFiles("#file", {
      name: "error.json",
      mimeType: "application/json",
      buffer: Buffer.from('{"unit":"cm"}'),
    });
    await p.waitForFunction(() =>
      document.getElementById("notice").textContent.startsWith("Could not"),
    );
    assert.equal(await p.inputValue("[name=stature]"), "1810");
    await p.pdf({ path: "build/filled.pdf", preferCSSPageSize: true });
    assert.deepEqual(errors, []);
    console.log("Verified");
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
