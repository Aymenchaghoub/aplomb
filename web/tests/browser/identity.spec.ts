import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

async function openSheet(page: Page, reference: string) {
  await page.goto("/");
  await page.getByLabel("Lien ou identifiant arXiv").fill(reference);
  await page.getByRole("button", { name: "Importer" }).click();
  await expect(page).toHaveURL(/\/article\/\d+$/);
  await page.getByRole("button", { name: "Fiche d’identité" }).click();
  const sheet = page.getByRole("dialog", { name: "Fiche d’identité" });
  await expect(sheet.getByText("Version lue")).toBeVisible();
  return sheet;
}

test("facts, sources, dates, and the way to the newest version", async ({ page }) => {
  const sheet = await openSheet(page, "2401.00002v2");
  await expect(sheet).toContainText("Version 2, du 2 février 2024");
  await expect(sheet).toContainText("Ada Fictive, Bruno Inventé");
  await expect(sheet.locator("q")).toHaveText("3 pages, invented results");
  await expect(
    sheet.getByText(/^Source\s: arXiv, notice de 2401\.00002v2, consultée le/),
  ).toBeVisible();
  await expect(
    sheet.getByText(/^Source\s: arXiv, historique des versions, consulté le/),
  ).toBeVisible();
  await expect(sheet).toContainText("celle que tu lis");
  await expect(sheet).toContainText("arXiv n’en signalait aucun à cette date.");
  await expect(sheet).toContainText("Y figurer ne prouve pas une relecture par des pairs.");
  // The PDF used for the test carries no arXiv mark: it is said, not hidden.
  await expect(sheet).toContainText("Non vérifié : aucun repère arXiv lu en première page.");

  await page.screenshot({ path: test.info().outputPath("sheet.png") });
  const { violations } = await new AxeBuilder({ page }).include("dialog").analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes[0]?.html}`)).toEqual([]);

  await sheet.getByRole("button", { name: "Importer la version 3" }).click();
  await expect(page).toHaveURL(/\/article\/\d+$/);
  await expect(page.locator(".reader__title")).toContainText("version 3");
});

test("missing facts are shown as not checked", async ({ page }) => {
  const sheet = await openSheet(page, "2401.00008");
  await expect(sheet).toContainText("Non vérifié : la notice n’en contient pas.");
});

test("refresh on demand, and the old sheet stays when arXiv fails", async ({ page }) => {
  const sheet = await openSheet(page, "2401.00001");
  await sheet.getByRole("button", { name: "Actualiser depuis arXiv" }).click();
  await expect(sheet.getByRole("status")).toHaveText("Fiche actualisée.");

  await page.route("**/identity", (route) =>
    route.request().method() === "POST"
      ? route.fulfill({
          status: 503,
          json: { code: "refresh_failed", message: "La fiche affichée reste celle d’avant." },
        })
      : route.continue(),
  );
  await sheet.getByRole("button", { name: "Actualiser depuis arXiv" }).click();
  await expect(sheet.getByRole("alert")).toContainText("La fiche affichée reste celle d’avant.");
  await expect(sheet).toContainText("Ada Fictive, Bruno Inventé");

  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
  await expect(page.getByRole("button", { name: "Fiche d’identité" })).toBeFocused();
});

test("the sheet fits a small screen", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  const sheet = await openSheet(page, "2401.00002v1");
  await expect(sheet).toBeInViewport({ ratio: 1 });
  for (const selector of ["html", "dialog", ".reader__bar"]) {
    const spare = await page
      .locator(selector)
      .evaluate((element) => element.scrollWidth - element.clientWidth);
    expect(spare, selector).toBeLessThanOrEqual(0);
  }
  await page.screenshot({ path: test.info().outputPath("sheet-375.png") });
});

test("a later withdrawal is told to who reads an older version", async ({ page }) => {
  const sheet = await openSheet(page, "2401.00003v1");
  await expect(sheet).toContainText("arXiv signale l’article comme retiré depuis la version 2.");
  await expect(sheet).toContainText("qu’Aplomb n’a pas consultée");
  await sheet.getByRole("button", { name: "Fermer" }).click();
  await expect(page.getByRole("button", { name: "Fiche d’identité" })).toBeFocused();
});

test("a history without the version being read proves nothing about it", async ({ page }) => {
  await page.route("**/identity", async (route) => {
    const response = await route.fetch();
    const sheet = await response.json();
    sheet.identity.versions = sheet.identity.versions.slice(0, 1);
    await route.fulfill({ response, json: sheet });
  });
  const sheet = await openSheet(page, "2401.00009v3");
  await expect(sheet).toContainText(
    "Non vérifié : l’historique reçu ne contient pas la version 3.",
  );
  await expect(sheet).not.toContainText("arXiv n’en signalait aucun");
});
