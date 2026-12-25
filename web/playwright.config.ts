import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

const port = 8410;
// A new library for every run. The workers read the same path from the environment.
process.env.APLOMB_TEST_DATA ??= mkdtempSync(join(tmpdir(), "aplomb-"));

export default defineConfig({
  testDir: "tests/browser",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: true,
  reporter: "list",
  timeout: 20_000,
  use: {
    actionTimeout: 5_000,
    ...devices["Desktop Chrome"],
    baseURL: `http://127.0.0.1:${port}`,
    viewport: { width: 1440, height: 900 },
    locale: "fr-FR",
  },
  webServer: {
    command: `uv run python -m tests.support.serve --port ${port} --data ${process.env.APLOMB_TEST_DATA}`,
    cwd: "..",
    url: `http://127.0.0.1:${port}/api/health`,
    reuseExistingServer: false,
  },
});
