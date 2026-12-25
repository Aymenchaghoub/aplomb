import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

/** One application for each project, on its own new library. */
const APPS = [
  { name: "app", port: 8410, articles: 0, testMatch: /import\.spec\.ts/ },
  { name: "sheet", port: 8412, articles: 0, testMatch: /identity\.spec\.ts/ },
  { name: "read", port: 8415, articles: 0, testMatch: /reading\.spec\.ts/ },
  { name: "answer", port: 8417, articles: 0, testMatch: /answer\.spec\.ts/ },
  { name: "pile", port: 8411, articles: 100, testMatch: /library\.spec\.ts/ },
];
const address = (port: number) => `http://127.0.0.1:${port}`;
// The workers read the same path from the environment.
process.env.APLOMB_TEST_DATA ??= mkdtempSync(join(tmpdir(), "aplomb-"));

/** « --project reading » starts one application, not all of them. */
const asked = process.argv.flatMap((word, rank, words) =>
  word === "--project" ? [words[rank + 1]] : word.startsWith("--project=") ? [word.slice(10)] : [],
);
const isStarted = ({ name }: { name: string }) => !asked.length || asked.includes(name);

export default defineConfig({
  testDir: "tests",
  fullyParallel: false,
  // The files run side by side, each on its own application.
  workers: 4,
  retries: 0,
  forbidOnly: true,
  reporter: "list",
  timeout: 20_000,
  use: {
    actionTimeout: 5_000,
    ...devices["Desktop Chrome"],
    viewport: { width: 1440, height: 900 },
    locale: "fr-FR",
  },
  projects: [
    { name: "unit", testMatch: /unit\/.*\.spec\.ts/ },
    // This one stops and starts its application itself.
    { name: "restore", testMatch: /restore\.spec\.ts/, use: { baseURL: address(8419) } },
    ...APPS.map(({ name, port, testMatch }) => ({
      name,
      testMatch,
      use: { baseURL: address(port) },
    })),
  ],
  webServer: APPS.filter(isStarted).map(({ name, port, articles }) => ({
    command: `uv run python -m tests.support.serve --port ${port} --articles ${articles} --data ${join(
      process.env.APLOMB_TEST_DATA as string,
      name,
    )}`,
    cwd: "..",
    url: `${address(port)}/api/health`,
    reuseExistingServer: false,
  })),
});
