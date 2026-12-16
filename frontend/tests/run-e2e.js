import { spawn } from "node:child_process";
import { rm } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const databaseName = `machinepulse-e2e-${Date.now()}-${process.pid}.db`;
const databasePath = path.join(frontendDir, "test-results", databaseName);
const playwrightCli = path.join(frontendDir, "node_modules", "@playwright", "test", "cli.js");
const runner = spawn(process.execPath, [playwrightCli, "test", ...process.argv.slice(2)], {
  cwd: frontendDir,
  env: { ...process.env, E2E_DATABASE_NAME: databaseName },
  stdio: "inherit",
});

runner.on("error", (error) => {
  console.error(error);
  process.exitCode = 1;
});

runner.on("exit", async (code, signal) => {
  await Promise.all([
    rm(databasePath, { force: true }),
    rm(`${databasePath}-wal`, { force: true }),
    rm(`${databasePath}-shm`, { force: true }),
  ]);
  process.exitCode = code ?? (signal ? 1 : 0);
});
