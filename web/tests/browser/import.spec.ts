import { expect, type Page, test } from "@playwright/test";

async function importArticle(page: Page, reference: string) {
  await page.goto("/");
  await page.getByLabel("Lien ou identifiant arXiv").fill(reference);
  await page.getByRole("button", { name: "Importer" }).click();
}

/** Dark pixels of the page image: an empty canvas has none. */
async function ink(page: Page, number: number) {
  return page.locator(`[data-page="${number}"] canvas`).evaluate((canvas: HTMLCanvasElement) => {
    const context = canvas.getContext("2d") as CanvasRenderingContext2D;
    const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
    let dark = 0;
    for (let i = 0; i < data.length; i += 4) if (data[i + 3] > 0 && data[i] < 128) dark++;
    return dark;
  });
}

test("paste an identifier, import, see the article, open its PDF", async ({ page }) => {
  const outside: string[] = [];
  const errors: string[] = [];
  page.on("request", (request) => {
    const { protocol, host } = new URL(request.url());
    if (protocol.startsWith("http") && host !== "127.0.0.1:8410") outside.push(request.url());
  });
  page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
  page.on("pageerror", (error) => errors.push(error.message));

  await importArticle(page, "https://arxiv.org/abs/2401.00001");

  await expect(page).toHaveURL(/\/article\/\d+$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/Quillon/);
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("1");
  await expect(page.locator('[data-page="1"] canvas')).toBeVisible();
  expect(await ink(page, 1)).toBeGreaterThan(5000);
  await expect(page.locator('[data-page="1"] .textLayer')).toContainText("Quillon");

  expect(outside).toEqual([]);
  expect(errors).toEqual([]);
});

test("the reader resumes at the last page read", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /Quillon/ }).click();
  const field = page.getByLabel("Page", { exact: true });
  await expect(page.locator('[data-page="1"] canvas')).toBeVisible();
  const saved = page.waitForResponse((r) => r.url().endsWith("/page") && r.ok());
  await field.fill("3");
  await field.press("Enter");
  await expect(field).toHaveValue("3");
  await saved;

  await page.goto("/");
  await expect(page.getByRole("link", { name: /Quillon/ })).toContainText("page 3 sur 3");
  await page.getByRole("link", { name: /Quillon/ }).click();
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("3");
  await expect(page.locator('[data-page="3"]')).toBeInViewport({ ratio: 0.4 });
});

test("zooming keeps the page in view and changes its size", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /Quillon/ }).click();
  const field = page.getByLabel("Page", { exact: true });
  await expect(page.locator(".pdf canvas").first()).toBeVisible();
  await field.fill("2");
  await field.press("Enter");
  await expect(field).toHaveValue("2");
  const second = page.locator('[data-page="2"]');
  const before = (await second.boundingBox())?.width ?? 0;
  await page.getByRole("button", { name: "Agrandir" }).click();
  await expect.poll(async () => (await second.boundingBox())?.width).toBeGreaterThan(before);
  await expect(field).toHaveValue("2");
  await page.getByRole("button", { name: "Largeur" }).click();
  await expect.poll(async () => (await second.boundingBox())?.width).toBeCloseTo(before, 0);
});

test("a wrong reference is explained next to the field", async ({ page }) => {
  await importArticle(page, "attention is all you need");
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.getByLabel("Lien ou identifiant arXiv")).toBeFocused();
  await expect(page).toHaveURL("/");
});

test("importing the same version twice creates no duplicate", async ({ page }) => {
  await importArticle(page, "2401.00001v1");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/déjà dans ta bibliothèque/);
  await page.getByRole("link", { name: "Ouvrir l’article" }).click();
  await expect(page).toHaveURL(/\/article\/\d+$/);
});
