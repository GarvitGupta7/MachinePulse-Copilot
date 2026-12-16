import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const frontendDir = path.dirname(fileURLToPath(import.meta.url));
const projectDir = path.resolve(frontendDir, "..");
const platformVenvPath = (venvDir) => process.platform === "win32"
  ? path.join(projectDir, venvDir, "Scripts", "python.exe")
  : path.join(projectDir, venvDir, "bin", "python");
const backendVenvPython = platformVenvPath(path.join("backend", ".venv"));
const projectVenvPython = platformVenvPath(".venv");
const venvPythonCandidates = [backendVenvPython, projectVenvPython].filter((candidate) => existsSync(candidate));
const pythonCandidates = process.env.PYTHON
  ? [process.env.PYTHON]
  : [...venvPythonCandidates, "python"];
const python = pythonCandidates.find((candidate) =>
  spawnSync(candidate, ["-c", "import fastapi, pydantic_settings, sqlalchemy, uvicorn"], { stdio: "ignore" }).status === 0,
) || pythonCandidates[0];
const backendPort = 8001;
const frontendPort = 5174;
const databaseName = process.env.E2E_DATABASE_NAME || `machinepulse-e2e-${Date.now()}-${process.pid}.db`;
process.env.E2E_BACKEND_PORT = String(backendPort);
process.env.E2E_FRONTEND_PORT = String(frontendPort);

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: "list",
  globalSetup: "./tests/global-setup.js",
  use: {
    baseURL: `http://localhost:${frontendPort}`,
    browserName: "chromium",
    headless: true,
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "node tests/start-backend.js",
      cwd: frontendDir,
      url: `http://localhost:${backendPort}/api/v1/health`,
      env: {
        E2E_BACKEND_PORT: String(backendPort),
        E2E_DATABASE_NAME: databaseName,
        E2E_PYTHON: python,
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort} --strictPort`,
      cwd: frontendDir,
      url: `http://localhost:${frontendPort}`,
      env: {
        E2E_FRONTEND_PORT: String(frontendPort),
        VITE_API_BASE_URL: `http://localhost:${backendPort}/api/v1`,
        VITE_TELEMETRY_WS_BASE_URL: `ws://localhost:${backendPort}/api/v1/ws/telemetry`,
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
