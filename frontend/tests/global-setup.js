import { mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const resultsDir = path.join(frontendDir, "test-results");

export default async function globalSetup() {
  await mkdir(resultsDir, { recursive: true });
}
