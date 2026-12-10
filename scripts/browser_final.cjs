const { chromium } = require(
  process.env.QV_PLAYWRIGHT_MODULE || "playwright-core",
);
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = process.env.QV_BROWSER_FIXTURE;
assert.ok(root, "Set QV_BROWSER_FIXTURE to a disposable browser fixture");
const api = "http://127.0.0.1:5000";
const web = "http://127.0.0.1:5173";

async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.QV_CHROMIUM || "/usr/bin/chromium",
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1200, height: 920 },
    });
    const marker = await page.request.get(api + "/api/browser-test-fixture");
    assert.ok(marker.ok());
    assert.equal(
      (await marker.json()).token,
      fs.readFileSync(path.join(root, "browser-test.marker"), "utf8"),
    );
    await page.route("**/*", (route) => {
      const origin = new URL(route.request().url()).origin;
      return origin === web || origin === api
        ? route.continue()
        : route.abort();
    });
    const errors = [];
    const cameraPosts = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("response", (response) => {
      if (
        response.url() === api + "/api/inspection-sessions" &&
        response.request().method() === "POST"
      )
        cameraPosts.push(response.status());
    });
    await page.addInitScript(() => {
      let attempts = 0;
      const tracks = [];
      const canvas = document.createElement("canvas");
      canvas.width = 320;
      canvas.height = 240;
      const ctx = canvas.getContext("2d");
      let scene = "empty";
      function draw() {
        ctx.fillStyle = "#222";
        ctx.fillRect(0, 0, 320, 240);
        if (scene === "product") {
          for (let y = 40; y < 200; y += 10)
            for (let x = 50; x < 260; x += 10) {
              ctx.fillStyle = (x + y) % 20 === 0 ? "#eee" : "#639cba";
              ctx.fillRect(x, y, 10, 10);
            }
        }
      }
      window.qvCameraFixture = {
        showProduct() {
          scene = "product";
        },
        states() {
          return tracks.map((track) => track.readyState);
        },
      };
      Object.defineProperty(navigator.mediaDevices, "getUserMedia", {
        configurable: true,
        value: async (options) => {
          if (options.audio !== false)
            throw Error("Camera requested unexpected audio");
          if (++attempts === 1)
            throw new DOMException(
              "fixture permission denied",
              "NotAllowedError",
            );
          scene = "empty";
          draw();
          const stream = canvas.captureStream(8);
          const track = stream.getVideoTracks()[0];
          tracks.push(track);
          const timer = setInterval(() => {
            if (track.readyState === "ended") clearInterval(timer);
            else draw();
          }, 125);
          return stream;
        },
      });
    });

    const post = async (url, data) => {
      const response = await page.request.post(api + url, { data });
      assert.ok(response.ok(), await response.text());
      return response.json();
    };
    const supplier = await post("/api/suppliers", {
      name: "Final browser supplier " + Date.now(),
    });
    const products = await (
      await page.request.get(api + "/api/products")
    ).json();
    const product = products.find((item) => item.category === "bottle");
    const batch = await post("/api/batches", {
      supplier_id: supplier.id,
      product_id: product.id,
      quantity: 2,
      manufacture_date: new Date().toISOString().slice(0, 10),
    });
    const transit = await page.request.patch(
      api + `/api/batches/${batch.id}/status`,
      { data: { delivery_status: "In transit" } },
    );
    assert.ok(transit.ok(), await transit.text());

    await page.goto(web + "/delivery", { waitUntil: "networkidle" });
    await page.getByLabel("Batch ID lookup").fill(String(batch.id));
    const delivery = page
      .locator("article")
      .filter({ hasText: batch.batch_code });
    await delivery.getByLabel("Actual quantity").fill("2");
    await delivery.getByRole("button", { name: "Mark received" }).click();
    await delivery.getByRole("link", { name: "Start live inspection" }).click();
    await page.getByRole("button", { name: "Start camera" }).click();
    await page.getByText(/Camera permission was denied/).waitFor();
    await page.getByRole("button", { name: "Start camera" }).click();
    await page.getByRole("button", { name: "Set empty background" }).click();
    await page.getByText(/Waiting for a visible foreground/).waitFor();
    await page.evaluate(() => window.qvCameraFixture.showProduct());
    const cameraRun = page.getByRole("link", { name: /Open general session/ });
    await cameraRun.waitFor({ timeout: 25_000 });
    await page
      .getByText("Similar frame already captured")
      .waitFor({ timeout: 125_000 });
    assert.deepEqual(cameraPosts, [202]);
    await page.getByRole("button", { name: "Stop camera" }).click();
    assert.deepEqual(
      await page.evaluate(() => window.qvCameraFixture.states()),
      ["ended"],
    );
    await page.getByRole("button", { name: "Start camera" }).click();
    await page.getByRole("button", { name: "Stop camera" }).waitFor();
    await cameraRun.click();
    assert.deepEqual(
      await page.evaluate(() => window.qvCameraFixture.states()),
      ["ended", "ended"],
    );
    await page.getByText(/Whole image · uncertain/).click();
    await page.getByLabel("Human review").selectOption("Rejected");
    await page
      .getByLabel("Review evidence")
      .fill("Visible deviation observed in this fixture.");
    await page.getByRole("button", { name: "Save human review" }).click();
    await page.getByText("Review saved").waitFor();

    await page.goto(web + "/reports?batch=" + batch.id, {
      waitUntil: "networkidle",
    });
    await page.getByText("Hold for review", { exact: true }).waitFor();
    await page
      .getByText("Link reviewed observations to physical units")
      .click();
    await page.getByLabel(/Physical unit ID/).fill("FIXTURE-01");
    await page.getByRole("button", { name: "Save unit link" }).click();
    await page.getByText("50.0%", { exact: true }).waitFor();
    await page.getByRole("checkbox", { name: /general #/ }).check();
    await page.getByRole("button", { name: "Create NCR snapshot" }).click();
    for (const type of ["PDF", "CSV"]) {
      const download = page.waitForEvent("download");
      await page
        .getByRole("link", { name: new RegExp(`^${type} NCR-`) })
        .click();
      assert.match((await download).suggestedFilename(), /NCR-\d+\.(pdf|csv)$/);
    }

    await page.goto(web + "/reports", { waitUntil: "networkidle" });
    await page.getByText("Compare suppliers in one category").waitFor();
    await page
      .getByRole("row")
      .filter({ hasText: supplier.name })
      .first()
      .waitFor();
    assert.deepEqual(errors, []);
    console.log(
      "PASS mocked webcam: denial/retry, reference and auto-capture, duplicate avoidance, stop and navigation cleanup",
    );
    console.log(
      "PASS browser: Batch ID lookup, receipt association, unit link, supplier category and NCR PDFs/CSVs",
    );
  } finally {
    await browser.close();
  }
}
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
