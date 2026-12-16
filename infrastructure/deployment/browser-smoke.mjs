import assert from "node:assert/strict";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(path.resolve("frontend", "package.json"));
const { chromium } = require("playwright");
const frontendUrl = process.env.FRONTEND_URL ?? "http://127.0.0.1:5173";

const browser = await chromium.launch({ headless: true });

try {
  const page = await browser.newPage();
  const pageErrors = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  const machinesResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/machines") && response.ok(),
    { timeout: 20_000 },
  );
  const response = await page.goto(frontendUrl, { waitUntil: "domcontentloaded" });
  assert.equal(response?.status(), 200, "frontend should serve the app");
  await page.getByText("MachinePulse", { exact: true }).waitFor();
  await machinesResponse;

  await page.getByRole("button", { name: "Machines", exact: true }).click();
  await page.getByRole("heading", { name: "Assets", exact: true }).waitFor();
  assert.deepEqual(pageErrors, [], "browser should not report uncaught errors");

  console.log("Browser smoke test passed: frontend loaded, API connected, navigation works.");
} finally {
  await browser.close();
}
