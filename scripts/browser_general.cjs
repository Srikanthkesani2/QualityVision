const { chromium } = require(
  process.env.QV_PLAYWRIGHT_MODULE || "playwright-core",
);
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const fixture = process.env.QV_BROWSER_FIXTURE;
assert.ok(fixture, "Set QV_BROWSER_FIXTURE to a disposable browser fixture.");
const local = "http://127.0.0.1:5000";
const web = "http://127.0.0.1:5173";
const token = fs.readFileSync(
  path.join(fixture, "browser-test.marker"),
  "utf8",
);

async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.QV_CHROMIUM || "/usr/bin/chromium",
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 390, height: 844 },
    });
    const marker = await page.request.get(local + "/api/browser-test-fixture");
    assert.ok(marker.ok());
    assert.equal((await marker.json()).token, token);
    await page.route("**/*", (route) => {
      const address = new URL(route.request().url());
      return address.origin === local || address.origin === web
        ? route.continue()
        : route.abort();
    });
    const errors = [];
    const clientAdvance = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("request", (request) => {
      if (request.url().endsWith("/advance")) clientAdvance.push(request.url());
    });

    await page.goto(web + "/inspect", { waitUntil: "networkidle" });
    await page.getByLabel("Inspection engine").selectOption("general");
    await page.locator('select[name="mode"]').selectOption("video");
    const playable = process.env.QV_BROWSER_TIMELINE_FILE;
    await page
      .getByLabel("Inspection media")
      .setInputFiles(playable || path.join(fixture, "video.avi"));
    await page.getByLabel("Samples per second").fill(playable ? "0.5" : "0.25");
    await page.getByLabel("Manually inspect fixed grid slots").check();
    await page.getByLabel("Columns").fill("1");
    const submit = page.waitForResponse(
      (response) =>
        response.url() === local + "/api/inspection-sessions" &&
        response.request().method() === "POST",
    );
    await page
      .getByRole("button", { name: "Start general inspection" })
      .click();
    const created = await submit;
    assert.equal(created.status(), 202);
    const { id } = await created.json();
    // Close the page that started the run. The server, not a browser timer, advances it.
    await page.goto(web + "/reports");
    let result;
    const deadline = Date.now() + 150_000;
    while (Date.now() < deadline) {
      result = await (
        await page.request.get(local + "/api/inspection-sessions/general/" + id)
      ).json();
      if (["completed", "failed", "cancelled"].includes(result.status)) break;
      await new Promise((resolve) => setTimeout(resolve, 1000));
    }
    assert.equal(result.status, "completed", JSON.stringify(result));
    assert.equal(result.successfully_inspected, playable ? 2 : 1);
    assert.equal(result.uncertain, playable ? 2 : 1);
    assert.equal(result.detected, 0);
    assert.equal(result.frames[0].timestamp_ms, 0);
    if (playable) assert.equal(result.frames[1].timestamp_ms, 2000);
    assert.deepEqual(clientAdvance, []);

    await page.goto(web + "/inspect?general=" + id, {
      waitUntil: "networkidle",
    });
    await page.getByAltText("Annotated evidence").first().waitFor();
    const timeline = page.getByRole("region", {
      name: "Recorded evidence timeline",
    });
    await timeline.getByRole("button", { name: /0\.00 seconds/ }).click();
    assert.equal(
      await timeline
        .getByRole("button", { name: /0\.00 seconds/ })
        .getAttribute("aria-pressed"),
      "true",
    );
    if (playable) {
      await timeline.getByRole("button", { name: /2\.00 seconds/ }).click();
      await page.waitForFunction(() => {
        const player = document.querySelector(
          'video[aria-label="Original recorded video"]',
        );
        return player && player.currentTime >= 1.9;
      });
    }
    await page
      .getByText(/Manual grid slot · uncertain/i)
      .first()
      .click();
    await page.getByAltText(/WinCLIP response map/).waitFor();
    await page.getByLabel("Human review").selectOption("Rejected");
    await page
      .getByLabel("Review evidence")
      .fill("Browser validation of distinct human review");
    await page.getByRole("button", { name: "Save human review" }).click();
    await page.getByText("Review saved").waitFor();
    await page.getByText("Human confirmed defects 1").waitFor();
    const downloaded = page.waitForEvent("download");
    await page.getByRole("link", { name: "Download JSON report" }).click();
    assert.equal(
      (await downloaded).suggestedFilename(),
      `general-inspection-${id}.json`,
    );
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth <= 2,
      ),
    );
    assert.deepEqual(errors, []);
    console.log(
      "PASS production browser: offline video scoring after navigation, persisted uncertainty/evidence, independent review and report",
    );
  } finally {
    await browser.close();
  }
}
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
