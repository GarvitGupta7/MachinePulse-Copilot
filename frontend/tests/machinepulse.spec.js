import { expect, test } from "@playwright/test";

async function openApp(page) {
  const backendPort = process.env.E2E_BACKEND_PORT;
  await page.route(`http://localhost:${backendPort}/api/v1/**`, async (route) => {
    const requestedUrl = new URL(route.request().url());
    const response = await route.fetch({
      url: `${requestedUrl.origin}${requestedUrl.pathname}${requestedUrl.search}`,
      headers: { ...route.request().headers(), origin: "http://localhost:5173" },
    });
    await route.fulfill({
      response,
      headers: {
        ...response.headers(),
        "access-control-allow-origin": `http://localhost:${process.env.E2E_FRONTEND_PORT}`,
      },
    });
  });
  await page.goto("/");
  await expect(page.locator(".coreState")).toHaveText("Core online");
}

async function registerMachine(page, machineId, name) {
  await page.getByRole("button", { name: "Machines", exact: true }).click();
  await page.getByRole("button", { name: "+ Register machine" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Machine ID").fill(machineId);
  await dialog.getByLabel("Name").fill(name);
  await dialog.getByRole("button", { name: "Save machine" }).click();
  await expect(dialog).toBeHidden();
  await page.locator(".assetPicker select").selectOption(machineId);
  await expect(page.locator(".assetRow").filter({ hasText: machineId })).toBeVisible();
}

test("primary navigation opens each application workspace", async ({ page }) => {
  await openApp(page);
  await expect(page.getByRole("heading", { name: "Machine overview" })).toBeVisible();

  const navigation = page.locator(".workspaceNav nav");
  for (const [label, heading] of [
    ["Live telemetry", "Live telemetry"],
    ["Simulation lab", "Simulation lab"],
    ["Connections", "Connections"],
    ["Incidents", "Incidents"],
  ]) {
    await navigation.getByRole("button", { name: label, exact: true }).click();
    await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
  }

  await page.getByRole("button", { name: "Research", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Research", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Machines", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Machines", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Machine overview", exact: true })).toBeVisible();
});

test("machine registration, editing, search, and deactivation use the backend", async ({ page }) => {
  await openApp(page);
  await registerMachine(page, "e2e_machine_asset", "E2E Asset Motor");

  await page.getByRole("button", { name: "Edit", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill("E2E Updated Motor");
  await dialog.getByRole("button", { name: "Save machine" }).click();
  const updatedRow = page.locator(".assetRow").filter({ hasText: "e2e_machine_asset" });
  await expect(updatedRow).toContainText("E2E Updated Motor");

  await page.getByPlaceholder("Search machines").fill("no matching asset");
  await expect(page.getByText("No machines match this view.")).toBeVisible();
  await page.getByPlaceholder("Search machines").clear();
  page.on("dialog", (dialogEvent) => dialogEvent.accept());
  await updatedRow.getByRole("button", { name: "Deactivate" }).click();
  await expect(updatedRow).toContainText("Inactive");
  await expect(updatedRow.getByRole("button", { name: "Deactivate" })).toHaveCount(0);
  await expect(page.locator(".assetPicker select option[value='e2e_machine_asset']")).toHaveCount(0);

  await page.locator(".workspaceNav nav").getByRole("button", { name: "Incidents" }).click();
  await expect(page.locator(".incidentForm select option[value='e2e_machine_asset']")).toHaveCount(0);
});

test("device registration, source filtering, and deactivation use the backend", async ({ page }) => {
  await openApp(page);
  await registerMachine(page, "e2e_machine_devices", "E2E Device Motor");
  await page.locator(".workspaceNav nav").getByRole("button", { name: "Connections" }).click();
  await page.getByRole("button", { name: "+ Register device" }).click();

  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Device ID").fill("e2e_sensor_device");
  await dialog.getByLabel("Name").fill("E2E Simulation Sensor");
  await dialog.getByRole("button", { name: "Save device" }).click();
  const deviceRow = page.locator(".assetRow").filter({ hasText: "e2e_sensor_device" });
  await expect(deviceRow).toContainText("simulation · Active");

  await page.getByRole("button", { name: "Hardware", exact: true }).click();
  await expect(page.getByText("No connections match this view.")).toBeVisible();
  await page.getByRole("button", { name: "Simulation", exact: true }).click();
  await expect(deviceRow).toBeVisible();

  page.on("dialog", (dialogEvent) => dialogEvent.accept());
  await deviceRow.getByRole("button", { name: "Deactivate" }).click();
  await expect(deviceRow).toContainText("simulation · Inactive");
});

test("telemetry history is loaded and exported as a CSV download", async ({ page }) => {
  const api = `http://localhost:${process.env.E2E_BACKEND_PORT}/api/v1`;
  const machineResponse = await page.request.post(`${api}/machines`, {
    data: { machine_id: "e2e_machine_telemetry", name: "E2E Telemetry Motor", machine_type: "electric_motor" },
  });
  expect(machineResponse.status()).toBe(201);
  const deviceResponse = await page.request.post(`${api}/devices`, {
    data: { device_id: "e2e_sensor_telemetry", machine_id: "e2e_machine_telemetry", name: "E2E Telemetry Sensor", source: "simulation" },
  });
  expect(deviceResponse.status()).toBe(201);
  const telemetryResponse = await page.request.post(`${api}/telemetry`, {
    data: {
      device_id: "e2e_sensor_telemetry",
      machine_id: "e2e_machine_telemetry",
      timestamp: new Date().toISOString(),
      source: "simulation",
      sensor_type: "vibration",
      unit: "g",
      sampling_rate_hz: null,
      values: { magnitude: 0.42 },
      metadata: { signal_representation: "scalar_summary" },
    },
  });
  expect(telemetryResponse.status()).toBe(202);
  await openApp(page);
  await page.locator(".assetPicker select").selectOption("e2e_machine_telemetry");

  await page.locator(".workspaceNav nav").getByRole("button", { name: "Live telemetry" }).click();
  await page.getByRole("button", { name: "History", exact: true }).click();
  await page.locator(".pageHeader .iconAction").click();
  await expect(page.locator(".historyTable")).toContainText("vibration");
  await expect(page.locator(".historyTable")).toContainText('"magnitude":0.42');

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Export CSV" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("machinepulse-e2e_machine_telemetry.csv");
  const stream = await download.createReadStream();
  const chunks = [];
  for await (const chunk of stream) chunks.push(chunk);
  const csv = Buffer.concat(chunks).toString("utf8");
  expect(csv).toContain("timestamp,sensor_type,unit,values");
  expect(csv).toContain("vibration");
  expect(csv).toContain('""magnitude"":0.42');
});

test("Spectrum computes FFT from timestamped waveform samples and labels the demo", async ({ page }) => {
  const api = `http://localhost:${process.env.E2E_BACKEND_PORT}/api/v1`;
  const machineResponse = await page.request.post(`${api}/machines`, {
    data: { machine_id: "e2e_machine_spectrum", name: "E2E Spectrum Motor", machine_type: "electric_motor" },
  });
  expect(machineResponse.status()).toBe(201);
  const deviceResponse = await page.request.post(`${api}/devices`, {
    data: {
      device_id: "e2e_hardware_spectrum",
      machine_id: "e2e_machine_spectrum",
      name: "E2E Sampled Sensor",
      source: "hardware",
    },
  });
  expect(deviceResponse.status()).toBe(201);

  await openApp(page);
  await page.locator(".assetPicker select").selectOption("e2e_machine_spectrum");
  await page.locator(".workspaceNav nav").getByRole("button", { name: "Live telemetry" }).click();
  await page.getByRole("button", { name: "Spectrum", exact: true }).click();
  await expect(page.getByText("Synthetic waveform demo · not a measurement")).toBeVisible();
  await expect(page.locator(".spectrumPlot")).toBeVisible();
  await expect(page.locator(".spectrumReadouts")).toContainText("25.0 Hz");

  await expect(page.locator(".statusPill").filter({ hasText: "Stream connected" })).toBeVisible();
  const waveformSamples = Array.from({ length: 64 }, (_, index) =>
    Math.sin((2 * Math.PI * 8 * index) / 32),
  );
  const response = await page.request.post(`${api}/events`, {
    data: {
      device_id: "e2e_hardware_spectrum",
      machine_id: "e2e_machine_spectrum",
      timestamp: new Date(Date.now() - 2000).toISOString(),
      source: "hardware",
      sensor_type: "vibration",
      unit: "g",
      sampling_rate_hz: 32,
      values: { magnitude: Math.SQRT1_2 },
      metadata: { signal_representation: "waveform_window", axis: "x", samples: waveformSamples },
    },
  });
  expect(response.status()).toBe(202);

  await expect(page.getByText("Measured hardware waveform", { exact: true })).toBeVisible();
  await expect(page.locator(".spectrumNotice")).toContainText("64 contiguous x-axis hardware samples at 32 Hz");
  await expect(page.locator(".spectrumReadouts")).toContainText("8.0 Hz");
});

test("research pages render persisted run stages and robustness scenarios", async ({ page }) => {
  await openApp(page);
  let experimentStarted = false;
  let robustnessStarted = false;
  const experimentRun = {
    run_id: "e2e-progress-experiment",
    run_type: "experiment",
    created_at: new Date().toISOString(),
    status: "running",
    progress: {
      percent: 65,
      stage: "Evaluating the official FD001 test engines",
      checks: [
        { name: "Protocol and dataset integrity", status: "passed" },
        { name: "Engine-held-out validation", status: "passed" },
        { name: "Official FD001 test evaluation", status: "running" },
      ],
    },
    error: null,
    result: null,
  };
  const robustnessRun = {
    run_id: "e2e-progress-robustness",
    run_type: "robustness",
    created_at: new Date().toISOString(),
    status: "running",
    progress: {
      percent: 28,
      stage: "Completed scenario 1 of 9",
      checks: [
        { name: "Clean FD001 baseline", status: "passed", mae: 11.89, rmse: 17.0 },
        { name: "Gaussian sensor noise (10% of train standard deviation)", status: "passed", mae: 12.2, rmse: 17.4, delta_mae: 0.31 },
        { name: "Gaussian sensor noise (25% of train standard deviation)", status: "running" },
      ],
    },
    error: null,
    result: null,
  };

  await page.route("**/api/v1/research/experiments/run", (route) => {
    experimentStarted = true;
    return route.fulfill({ status: 202, contentType: "application/json", body: JSON.stringify({ ...experimentRun, status: "queued" }) });
  });
  await page.route("**/api/v1/research/robustness/run", (route) => {
    robustnessStarted = true;
    return route.fulfill({ status: 202, contentType: "application/json", body: JSON.stringify({ ...robustnessRun, status: "queued" }) });
  });
  await page.route("**/api/v1/research/runs?run_type=experiment", (route) =>
    route.fulfill({ json: experimentStarted ? [experimentRun] : [] }),
  );
  await page.route("**/api/v1/research/runs?run_type=robustness", (route) =>
    route.fulfill({ json: robustnessStarted ? [robustnessRun] : [] }),
  );

  await page.getByRole("button", { name: "Research", exact: true }).click();
  await page.getByRole("button", { name: "Experiments", exact: true }).click();
  await page.getByRole("button", { name: "Run baseline experiment" }).click();
  await expect(page.getByText("Official FD001 test evaluation", { exact: true })).toBeVisible();
  await expect(page.locator(".runProgress")).toContainText("65%");
  await expect(page.locator(".runProgress")).toContainText("Engine-held-out validation");

  await page.getByRole("button", { name: "Robustness", exact: true }).click();
  await page.getByRole("button", { name: "Run robustness suite" }).click();
  await expect(page.getByText("Gaussian sensor noise (10% of train standard deviation)", { exact: true })).toBeVisible();
  await expect(page.locator(".runProgress")).toContainText("MAE 12.20");
  await expect(page.locator(".runProgress")).toContainText("Gaussian sensor noise (25% of train standard deviation)");
});

test("simulation can start, pause, resume, and stop", async ({ page }) => {
  await openApp(page);
  await registerMachine(page, "e2e_machine_sim", "E2E Simulation Motor");
  await page.locator(".workspaceNav nav").getByRole("button", { name: "Simulation lab" }).click();

  await page.getByRole("button", { name: "Start virtual machine" }).click();
  await expect(page.getByRole("button", { name: "Pause", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await expect(page.getByRole("button", { name: "Resume", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Resume", exact: true }).click();
  await expect(page.getByRole("button", { name: "Pause", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await expect(page.getByRole("button", { name: "Start virtual machine" })).toBeVisible();
});

test("incident can be created, acknowledged, actioned, and resolved", async ({ page }) => {
  await openApp(page);
  await registerMachine(page, "e2e_machine_incident", "E2E Incident Motor");
  await page.locator(".workspaceNav nav").getByRole("button", { name: "Incidents" }).click();

  const incidentTitle = "E2E bearing inspection";
  await page.getByLabel("Title").fill(incidentTitle);
  await page.getByLabel("Description").fill("Integration test lifecycle verification.");
  await page.getByRole("button", { name: "Create incident with current evidence" }).click();
  const card = page.locator(".incidentCard").filter({ hasText: incidentTitle });
  await expect(card).toContainText("open");

  await card.getByRole("button", { name: "Acknowledge" }).click();
  await expect(card).toContainText("acknowledged");
  await card.getByPlaceholder("Record maintenance action").fill("Inspect bearing housing");
  await card.getByRole("button", { name: "Record action" }).click();
  await expect(card).toContainText("Inspect bearing housing");

  await card.getByPlaceholder("Resolution note required").fill("Inspection completed; operating normally.");
  await card.getByRole("button", { name: "Resolve" }).click();
  await expect(card).toContainText("resolved");
  await page.getByRole("button", { name: "Resolved", exact: true }).click();
  await expect(card).toBeVisible();
});

test("Research Models identifies FD001 as benchmark-only and incompatible with motor telemetry", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "Research", exact: true }).click();
  await page.getByRole("button", { name: "Models", exact: true }).click();

  const modelCard = page.locator(".researchCards article")
    .filter({ hasText: "cmapss_fd001_hist_gradient_boosting_rul" });
  await expect(modelCard).toBeVisible();
  await expect(modelCard).toContainText("NASA C-MAPSS FD001 simulated turbofan engines");
  await expect(modelCard).toContainText("Benchmark-only RUL inference");
  await expect(modelCard).toContainText("not compatible with local motor telemetry");
  await expect(modelCard).toContainText("never applied to the active machine");
});

test("research model registry failures stay scoped to the Research Models view", async ({ page }) => {
  await openApp(page);
  await page.route("**/api/v1/research/models", (route) =>
    route.fulfill({
      status: 404,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Not Found" }),
    }),
  );
  await page.getByRole("button", { name: "Refresh", exact: true }).click();

  await expect(page.locator(".coreState")).toHaveText("Core online");
  await expect(page.locator(".error")).toHaveCount(0);
  await page.getByRole("button", { name: "Research", exact: true }).click();
  await page.getByRole("button", { name: "Models", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Unable to load benchmark models" })).toBeVisible();
  await expect(page.locator(".researchStatus")).toContainText("Not Found");
});
