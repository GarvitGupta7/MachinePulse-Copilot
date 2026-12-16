import { spawn } from "node:child_process";
import { mkdir, rm } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const backendDir = path.resolve(frontendDir, "..", "backend");
const resultsDir = path.join(frontendDir, "test-results");
const databasePath = path.join(resultsDir, process.env.E2E_DATABASE_NAME).replace(/\\/g, "/");
const databaseUrl = `sqlite:///${databasePath}`;

await mkdir(resultsDir, { recursive: true });

const backend = spawn(
  process.env.E2E_PYTHON,
  ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", process.env.E2E_BACKEND_PORT],
  {
    cwd: backendDir,
    env: { ...process.env, DATABASE_URL: databaseUrl },
    stdio: "inherit",
  },
);

const stopBackend = () => backend.kill();
process.on("SIGINT", stopBackend);
process.on("SIGTERM", stopBackend);
backend.on("exit", async (code) => {
  await Promise.all([
    rm(databasePath, { force: true }),
    rm(`${databasePath}-wal`, { force: true }),
    rm(`${databasePath}-shm`, { force: true }),
  ]);
  process.exit(code ?? 0);
});
