import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const slabs = (page: Page) => page.locator(".slab__link");
const field = (page: Page) => page.getByLabel("Chercher un titre ou un auteur");

test.beforeEach(async ({ page }) => {
  await page.goto("/bibliotheque");
  await expect(slabs(page).first()).toBeVisible();
});

test("one hundred articles, their version and the last page read", async ({ page }) => {
  await expect(page.getByRole("status")).toHaveText("100 articles");
  await expect(slabs(page)).toHaveCount(100);
  await field(page).fill("Study 33");
  await expect(slabs(page)).toHaveCount(1);
  await expect(slabs(page).first()).toContainText("Version 1, page 34 sur 42");
});

for (const width of [1440, 375]) {
  test(`the pile is compact at ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    const heights = await page
      .locator(".slab")
      .evaluateAll((all) => all.map((one) => one.getBoundingClientRect().height));
    expect(Math.min(...heights)).toBeGreaterThanOrEqual(56);
    expect(Math.max(...heights)).toBeLessThanOrEqual(76);
    // On a phone, the lines of the title set the height.
    if (width > 1000) expect(new Set(heights).size).toBeGreaterThan(5);
  });
}

test("a bookmark means that the reading went on, and shows how far", async ({ page }) => {
  const pile = await page.locator(".slab").evaluateAll((all) =>
    all.map((one) => {
      const [, last, count] = /page (\d+) sur (\d+)/.exec(one.textContent ?? "") ?? [];
      const mark = one.querySelector(".slab__bookmark")?.getBoundingClientRect();
      const { top, height } = one.getBoundingClientRect();
      return {
        read: Number(last ?? 1) / Number(count ?? 1),
        last: Number(last ?? 1),
        at: mark && (mark.top - top) / (height - mark.height),
      };
    }),
  );
  for (const { last, read, at } of pile) {
    if (last > 1) expect(Math.abs((at as number) - read)).toBeLessThan(0.1);
    else expect(at).toBeUndefined();
  }
  expect(pile.some(({ last }) => last > 1)).toBe(true);
  expect(pile.some(({ last }) => last === 1)).toBe(true);
});

for (const width of [1440, 375]) {
  test(`importing an article is always in view at ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    const add = page.getByRole("link", { name: "Importer un article" });
    await expect(add).toBeInViewport({ ratio: 1 });
    await slabs(page).nth(60).scrollIntoViewIfNeeded();
    await expect(add).toBeInViewport({ ratio: 1 });
    // Going back up with the arrows, the bar never hides the article that has the focus.
    await slabs(page).nth(60).focus();
    for (let i = 0; i < 15; i++) await page.keyboard.press("ArrowUp");
    const [bar, reached] = await Promise.all([
      page.locator(".shell__bar").boundingBox(),
      slabs(page).nth(45).boundingBox(),
    ]);
    if (!bar || !reached) throw new Error("nothing on screen");
    expect(reached.y).toBeGreaterThanOrEqual(bar.y + bar.height);
    await add.click();
    await expect(page.getByLabel("Lien ou identifiant arXiv")).toBeVisible();
  });
}

test("search by author, without accents, and sort", async ({ page }) => {
  await field(page).fill("elise modele relays");
  await expect(page.getByRole("status")).toHaveText(/^\d+ articles sur 100$/);
  for (const text of await slabs(page).allTextContents()) expect(text).toMatch(/^Relays/);

  await field(page).fill("");
  await page.getByLabel("Trier par").selectOption("Titre");
  await expect(slabs(page)).toHaveCount(100);
  await expect(async () => {
    const titles = await page.locator(".slab__link strong").allTextContents();
    expect(titles).toEqual([...titles].sort((a, b) => a.localeCompare(b, "fr")));
  }).toPass({ timeout: 5000 });
});

test("a clear message when nothing matches", async ({ page }) => {
  await field(page).fill("introuvable");
  await expect(page.getByText("Aucun article ne correspond à « introuvable ».")).toBeVisible();
  await page.getByRole("button", { name: "Effacer la recherche" }).click();
  await expect(slabs(page)).toHaveCount(100);
  await expect(field(page)).toBeFocused();
});

test("the pile is used with the keyboard alone", async ({ page }) => {
  await field(page).focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await expect(slabs(page).nth(0)).toBeFocused();
  for (let i = 0; i < 12; i++) await page.keyboard.press("ArrowDown");
  await expect(slabs(page).nth(12)).toBeFocused();
  await expect(slabs(page).nth(12)).toBeInViewport({ ratio: 1 });
  await page.keyboard.press("End");
  await expect(slabs(page).nth(99)).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: /^Options de/ }).nth(99)).toBeFocused();
  // One more Tab leaves the pile, whatever the number of articles.
  await page.keyboard.press("Tab");
  expect(await page.evaluate(() => !!document.activeElement?.closest(".pile"))).toBe(false);
});

test("the filter and the place are kept on return", async ({ page }) => {
  await field(page).fill("study");
  await page.getByLabel("Trier par").selectOption("Nombre de pages");
  const chosen = slabs(page).nth(40);
  await chosen.scrollIntoViewIfNeeded();
  const title = await chosen.locator("strong").textContent();
  const before = await page.evaluate(() => window.scrollY);
  expect(before).toBeGreaterThan(1000);
  await chosen.click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(title as string);

  await page.goBack();
  await expect(field(page)).toHaveValue("study");
  await expect(page.getByLabel("Trier par")).toHaveValue("pages");
  await expect(slabs(page).filter({ hasText: title as string })).toBeFocused();
  await expect(slabs(page).filter({ hasText: title as string })).toBeInViewport();
});

test("deletion asks first, then erases the article", async ({ page }) => {
  await field(page).fill("Study 57");
  await expect(slabs(page)).toHaveCount(1);
  const options = page.getByRole("button", { name: /^Options de/ });
  await options.click();
  await page.getByRole("button", { name: "Supprimer" }).click();
  const dialog = page.getByRole("dialog", { name: "Supprimer cet article ?" });
  await expect(dialog).toContainText("Invented Study 57");
  await expect(dialog).toContainText("tes questions, leurs réponses rédigées");
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(slabs(page)).toHaveCount(1);
  await expect(slabs(page)).toBeFocused();

  await options.click();
  await page.getByRole("button", { name: "Supprimer" }).click();
  await dialog.getByRole("button", { name: "Supprimer" }).click();
  await expect(page.getByText("Aucun article ne correspond")).toBeVisible();
  await expect(field(page)).toBeFocused();
  await page.reload();
  await expect(page.getByRole("status")).toHaveText("0 article sur 99");
});

for (const width of [1440, 375, 320]) {
  test(`no accessibility fault and no sideways scroll at ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    const { violations } = await new AxeBuilder({ page }).analyze();
    expect(violations.map((v) => `${v.id}: ${v.nodes[0]?.html}`)).toEqual([]);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBe(0);
    // Nothing leaves the bar for the margin, and the pages are never cut.
    const cut = await page
      .locator(".shell__bar, .slab__place")
      .evaluateAll((parts) => parts.filter((e) => e.scrollWidth > e.clientWidth).length);
    expect(cut).toBe(0);
  });
}

test("an article already deleted from another tab leaves the pile", async ({ page }) => {
  const before = await slabs(page).count();
  const title = (await slabs(page).first().locator("strong").textContent()) as string;
  await page.route("**/api/articles/*", async (route) => {
    if (route.request().method() === "DELETE") await route.fetch();
    await route.continue();
  });
  await page
    .getByRole("button", { name: /^Options de/ })
    .first()
    .click();
  await page.getByRole("button", { name: "Supprimer" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Supprimer" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(slabs(page)).toHaveCount(before - 1);
  await expect(slabs(page).filter({ hasText: title })).toHaveCount(0);
});
