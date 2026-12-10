const { chromium } = require(
  process.env.QV_PLAYWRIGHT_MODULE || "playwright-core",
);
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const fixture = process.env.QV_BROWSER_FIXTURE;
const token = fs.readFileSync(
  path.join(fixture, "browser-test.marker"),
  "utf8",
);
const web = "http://127.0.0.1:5173";
const api = "http://127.0.0.1:5000";
const image = (index) => path.join(fixture, "image-" + index + ".png");
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.QV_CHROMIUM || "/usr/bin/chromium",
  });
  const page = await browser.newPage({
    viewport: { width: 1240, height: 900 },
  });
  const pageErrors = [];
  page.on("pageerror", (error) => {
    pageErrors.push(error.message);
    console.error("Page error:", error.message);
  });
  await page.route("**/*", (route) => {
    const url = route.request().url();
    return url.startsWith(web) || url.startsWith(api)
      ? route.continue()
      : route.abort();
  });
  const post = async (url, data) => {
    const response = await page.request.post(api + url, { data });
    assert.ok(response.ok(), await response.text());
    return response.json();
  };
  try {
    const marker = await page.request.get(api + "/api/browser-test-fixture");
    assert.ok(marker.ok(), "Refusing to write outside the test fixture API");
    assert.equal((await marker.json()).token, token);
    await page.goto(web + "/products");
    await page.locator("article").filter({ hasText: "QV-BTL-001" }).waitFor();
    const existing = await page.request.get(api + "/api/products");
    let product = (await existing.json()).find((row) => row.sku === "BROWSER");
    if (!product) {
      await page.getByRole("textbox", { name: "sku" }).fill("BROWSER");
      await page.getByRole("textbox", { name: "name" }).fill("Browser Fixture");
      await page.getByRole("textbox", { name: "category" }).fill("custom");
      const registered = page.waitForResponse(
        (response) =>
          response.url() === api + "/api/products" &&
          response.request().method() === "POST",
      );
      await page.getByRole("button", { name: "Register", exact: true }).click();
      product = await (await registered).json();
    }
    const article = page
      .locator("article")
      .filter({ hasText: "Browser Fixture" });
    await article
      .getByRole("button", { name: "Reference images and training" })
      .click();
    const needsTraining = !product.model_ready;
    if (needsTraining) {
      const files = article.getByLabel("Normal reference images");
      for (const indices of [
        Array.from({ length: 20 }, (_, i) => i),
        Array.from({ length: 10 }, (_, i) => i + 20),
      ]) {
        await files.setInputFiles(indices.map(image));
        const uploaded = page.waitForResponse(
          (response) =>
            response.url().endsWith("/references") &&
            response.request().method() === "POST",
        );
        await article
          .getByRole("button", { name: "Upload references" })
          .click();
        assert.ok((await uploaded).ok());
      }
      await article.getByText("30 normal reference images stored").waitFor();
      await article
        .getByRole("button", { name: "Train local version" })
        .click();
      await article
        .getByText(/patchcore-product-.*Complete/)
        .waitFor({ timeout: 90000 });
    }
    console.log(
      needsTraining
        ? "PASS browser product registration and CPU training"
        : "PASS browser product with existing trained test fixture",
    );

    const supplier = await post("/api/suppliers", {
      name: "Browser Supplier " + Date.now(),
    });
    const batch = await post("/api/batches", {
      supplier_id: supplier.id,
      product_id: product.id,
      quantity: 10,
      manufacture_date: "2026-12-01",
    });
    await page.goto(web + "/delivery");
    const delivery = page
      .locator("article")
      .filter({ hasText: batch.batch_code });
    await delivery.getByRole("button", { name: /in transit/i }).waitFor();
    const qrPath = path.join(fixture, "label.png");
    const label = await page.request.get(api + batch.qr_url);
    assert.equal(label.headers()["content-type"], "image/png");
    fs.writeFileSync(qrPath, await label.body());
    await page.getByLabel("Find batch by QR image").setInputFiles(qrPath);
    await page.getByRole("button", { name: "Show all batches" }).waitFor();
    await delivery.getByRole("button", { name: /in transit/i }).click();
    await delivery.getByLabel("Actual quantity").fill("8");
    await delivery.getByRole("button", { name: /received/i }).click();
    await delivery.getByText("Received 8 · Short 2 · Excess 0").waitFor();
    console.log("PASS browser QR decoding, transit, receipt and shortage");

    await page.goto(web + "/inspect?batch=" + batch.id);
    await page
      .getByLabel("Received batch")
      .locator("option[value='" + batch.id + "']")
      .waitFor({ state: "attached" });
    await page.locator("input[type=file]").setInputFiles(image(30));
    await page.getByRole("button", { name: "Run inspection" }).click();
    await page
      .getByRole("button", { name: "Save review" })
      .waitFor({ timeout: 45000 });
    await page.getByRole("radio", { name: "Rejected" }).click();
    await page
      .getByRole("textbox", { name: /Review notes/ })
      .fill("Browser fixture review");
    await page.getByRole("button", { name: "Save review" }).click();
    await page.getByText("Review saved").waitFor();

    const run = async (mode, files, check) => {
      await page.getByLabel("Inspection mode").selectOption(mode);
      await page.getByLabel("Inspection media").setInputFiles(files);
      await page.getByRole("button", { name: "Start session" }).click();
      await page.getByText(check).waitFor({ timeout: 45000 });
    };
    await run("bulk", [image(30), image(31)], /2 successful, 0 failed of 2/);
    await run("group", image(30), /2 successful, 0 failed of 2/);
    await run(
      "video",
      path.join(fixture, "video.avi"),
      /6 successful, 0 failed of 6/,
    );
    console.log(
      "PASS browser single/review, bulk, group and tracked video with real CPU inference",
    );

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(web + "/reports?batch=" + batch.id);
    await page.getByRole("heading", { name: /Batch report/ }).waitFor();
    await page.getByRole("heading", { name: "Inspection sessions" }).waitFor();
    assert.ok(
      await page.getByRole("button", { name: "Print report" }).isEnabled(),
    );
    const pdf = await page.pdf({ format: "A4" });
    assert.ok(pdf.length > 1000);
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Export CSV" }).click();
    assert.equal((await download).suggestedFilename(), "inspections.csv");
    await page.goto(web + "/reports");
    await page.getByText("Daily observations by product").waitFor();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    assert.ok(overflow <= 2, "Mobile reports overflow by " + overflow);
    assert.deepEqual(pageErrors, []);
    console.log("PASS browser mobile reports, CSV download and no page errors");
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
