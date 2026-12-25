import { type ChildProcess, spawn } from "node:child_process";
import { copyFileSync, mkdtempSync, readdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const PORT = "8419";
let data: string;
let app: ChildProcess | undefined;

async function start() {
  const command = ["run", "python", "-m", "tests.support.serve", "--port", PORT, "--data", data];
  app = spawn("uv", command, { cwd: "..", stdio: "ignore", detached: true });
  await expect
    .poll(
      () =>
        fetch(`http://127.0.0.1:${PORT}/api/health`).then(
          (answer) => answer.ok,
          () => false,
        ),
      { timeout: 15_000 },
    )
    .toBe(true);
}

async function stop() {
  if (!app?.pid || app.exitCode !== null) return;
  const ended = new Promise((resolve) => app?.once("exit", resolve));
  process.kill(-app.pid, "SIGINT");
  await ended;
}

async function read(page: Page, reference: string) {
  await page.goto("/");
  await page.getByLabel("Lien ou identifiant arXiv").fill(reference);
  await page.getByRole("button", { name: "Importer" }).click();
  await expect(page).toHaveURL(/\/article\/\d+$/);
  await expect(page.locator(".pdf__page").first()).toBeAttached();
}

const aside = (page: Page) => page.getByRole("region", { name: "1 PDF mis de côté" });
const file = (name: string) => join(data, name);

test.beforeEach(async () => {
  data = mkdtempSync(join(tmpdir(), "aplomb-restore-"));
  await start();
});
test.afterEach(async () => {
  await stop();
  rmSync(data, { recursive: true });
});

for (const damage of ["empty", "older"]) {
  test(`${damage} database: said, kept over restarts, and all is back with the right one`, async ({
    page,
  }) => {
    test.setTimeout(60_000);
    copyFileSync(file("aplomb.sqlite3"), file("older"));
    await read(page, "2401.00010");
    const address = page.url();
    // Page 1 is saved on opening: only the page that was reached counts.
    const saved = page.waitForResponse(
      (r) => r.url().endsWith("/page") && r.ok() && r.request().postDataJSON().page > 1,
    );
    await page.locator('[data-page="3"]').scrollIntoViewIfNeeded();
    await saved;
    await stop();
    copyFileSync(file("aplomb.sqlite3"), file("backup"));

    if (damage === "empty") writeFileSync(file("aplomb.sqlite3"), "");
    else renameSync(file("older"), file("aplomb.sqlite3"));
    for (let i = 0; i < 2; i++) {
      await start();
      for (const place of ["/", "/bibliotheque"]) {
        await page.goto(place);
        await expect(aside(page)).toContainText("arXiv 2401.00010v1");
        await expect(aside(page)).toContainText("pdf-sans-bibliotheque");
        const { violations } = await new AxeBuilder({ page }).analyze();
        expect(violations.map((v) => `${v.id}: ${v.nodes[0]?.html}`)).toEqual([]);
      }
      await stop();
      expect(readdirSync(file("pdf-sans-bibliotheque"))).toHaveLength(1);
    }

    renameSync(file("backup"), file("aplomb.sqlite3"));
    await start();
    await page.goto("/");
    await expect(page.getByRole("link", { name: /page [23] sur 3/ })).toBeVisible();
    await expect(aside(page)).toHaveCount(0);
    await page.goto(address);
    await expect(page.locator(".pdf__page canvas").first()).toBeVisible();
  });
}

test("without a backup, the PDF is restored from the application", async ({ page }) => {
  test.setTimeout(60_000);
  await read(page, "2401.00010");
  await stop();
  rmSync(file("aplomb.sqlite3"));
  await start();
  await page.goto("/bibliotheque");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Ta bibliothèque est vide");
  await aside(page).getByRole("button", { name: "Restaurer arXiv 2401.00010v1" }).click();
  await expect(page).toHaveURL(/\/article\/\d+$/);
  await expect(page.locator(".pdf__page canvas").first()).toBeVisible();
  await page.goto("/bibliotheque");
  await expect(page.locator(".slab")).toHaveCount(1);
  await expect(aside(page)).toHaveCount(0);
  expect(readdirSync(file("pdf-sans-bibliotheque"))).toHaveLength(0);
});
