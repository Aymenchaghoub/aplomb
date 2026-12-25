import AxeBuilder from "@axe-core/playwright";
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
  await field.fill("3");
  await field.press("Enter");
  await expect(field).toHaveValue("3");

  // Leaves at once, before the reader has saved the page on its own.
  await page.goto("/");
  await expect(async () => {
    await page.reload();
    await expect(page.getByRole("link", { name: /Quillon/ })).toContainText("page 3 sur 3", {
      timeout: 1000,
    });
  }).toPass({ timeout: 10_000 });
  await page.getByRole("link", { name: /Quillon/ }).click();
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("3");
  await expect(page.locator('[data-page="3"]')).toBeInViewport({ ratio: 0.4 });
});

test("the plumb of the home page swings once, and only if motion is welcome", async ({ page }) => {
  const swings = () =>
    page
      .locator(".sheets__line")
      .evaluate((line) => line.getAnimations().map((one) => one.effect?.getTiming()));
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Lis l’article. Vérifie sur la page.",
  );
  const [timing] = await swings();
  expect(timing).toMatchObject({ duration: 1000, iterations: 1 });
  await expect.poll(async () => (await swings()).length).toBe(0);
  // It rests beside the cell, not on it.
  const [weight, cell] = await Promise.all([
    page.locator(".sheets__weight").boundingBox(),
    page.locator(".sheets__cell").boundingBox(),
  ]);
  if (!weight || !cell) throw new Error("nothing drawn");
  expect(weight.x + weight.width).toBeLessThanOrEqual(cell.x + 4);
  expect(cell.x - weight.x - weight.width).toBeLessThan(30);

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload();
  await expect(page.locator(".sheets")).toBeVisible();
  expect(await swings()).toEqual([]);

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator(".sheets")).toBeHidden();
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

const refused = [
  ["2401.09999", "Article introuvable"],
  ["2401.00004", "Cette version n’a pas de PDF"],
  ["2401.00005", "arXiv a renvoyé un autre article"],
  ["2401.00006", "Ce PDF ne contient pas de texte"],
];
for (const [reference, title] of refused) {
  test(`a refused import is explained: ${title}`, async ({ page }) => {
    await importArticle(page, reference);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
    await expect(page.getByRole("alert")).toContainText(/rien n’a été enregistré/i);
    await expect(page.locator(".plumb[data-empty]")).toBeVisible();
    await page.goto("/");
    await expect(page.getByLabel("Lien ou identifiant arXiv")).toBeVisible();
    await expect(page.getByRole("list").getByRole("link")).toHaveCount(1);
  });
}

test("a withdrawn version offers the others without choosing", async ({ page }) => {
  await importArticle(page, "2401.00003");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Cette version a été retirée");
  await expect(page.getByText("Withdrawn: invented.")).toBeVisible();
  await page.getByRole("button", { name: "Importer la version 1" }).click();
  await expect(page).toHaveURL(/\/article\/\d+$/);
});

test("a cancellation shows at once, and is no longer offered while saving", async ({ page }) => {
  let state = "identity";
  await page.route("**/api/imports/*", async (route) => {
    if (route.request().method() === "DELETE") return route.fulfill({ json: {} });
    const job = { id: "1", reference: "2401.00001", state, title: null, version: null };
    const rest = { done: 0, total: null, article_id: null, already_present: false, error: null };
    await route.fulfill({ json: { ...job, ...rest } });
  });
  await page.goto("/import/1");
  await page.getByRole("button", { name: "Annuler l’import" }).click();
  const asked = page.getByRole("button", { name: "Annulation en cours…" });
  await expect(asked).toBeFocused();
  await expect(asked).toHaveAttribute("aria-disabled", "true");
  await expect(page.getByText("Rien n’est enregistré")).toBeVisible();
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes[0]?.html}`)).toEqual([]);
  state = "saving";
  await expect(page.getByText("il est trop tard pour annuler")).toBeVisible();
  await expect(page.getByText("Rien n’est enregistré")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Annuler l’import" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
});

test("an import can be cancelled while it runs", async ({ page }) => {
  await importArticle(page, "2401.00007");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("A Slow Invented Article");
  await expect(page.getByRole("status")).toContainText("Téléchargement");
  await page.getByRole("button", { name: "Annuler l’import" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Import annulé");
  await page.goto("/");
  await expect(page.getByText("A Slow Invented Article")).toHaveCount(0);
});

test("an import lost by a restart is explained", async ({ page }) => {
  await page.goto("/import/gone");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Cet import n’existe plus");
});
