import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const question = (page: Page) => page.getByLabel("Ta question sur cet article");
const cards = (page: Page) => page.locator(".passage");
const outline = (page: Page) => page.locator(".mark__block");

/** The tests share one library, where the first one imports the article and gets the model. */
async function open(page: Page) {
  await page.goto("/bibliotheque");
  await page.getByRole("link", { name: /^Quillon/ }).click();
  await expect(page).toHaveURL(/\/article\/\d+$/);
  await expect(page.locator(".pdf__page").first()).toBeAttached();
}

test.beforeAll(async ({ request }) => {
  const known = await (await request.get("/api/articles")).json();
  if (known.length) return;
  await request.post("/api/imports", { data: { reference: "2401.00001" } });
  await expect.poll(async () => (await (await request.get("/api/articles")).json()).length).toBe(1);
});

async function ask(page: Page, text: string) {
  await question(page).fill(text);
  await question(page).press("Enter");
  await expect(cards(page).first()).toBeVisible();
}

/** How far the panel around it was scrolled, and how much of a text is cut. */
const scrolled = (element: Element) => {
  let far = 0;
  for (let up: Element | null = element; up; up = up.parentElement) far += up.scrollTop;
  return far;
};
const hidden = (element: Element) => element.scrollHeight - element.clientHeight;

async function violations(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    // The text layer of PDF.js is transparent on purpose: the page image shows the text.
    .exclude(".textLayer")
    .analyze();
  return violations.map(({ id, nodes }) => [id, ...nodes.map((node) => node.html.slice(0, 120))]);
}

test("a number is found without any model, in its cell and in its sentence", async ({ page }) => {
  await open(page);
  await page.getByRole("heading", { name: "Où est ce chiffre ?" }).click();
  const field = page.getByLabel("Nombre à retrouver");
  await field.fill("27,53");
  await field.press("Enter");
  await expect(page.getByText("3 endroits")).toBeVisible();
  const cell = page.getByRole("button", { name: /Table 1 .*Quillon \(base\), BLEU, EN-DE/ });
  await cell.click();
  await expect(cell).toHaveAttribute("aria-current", "true");
  await expect(page.locator(".fold [aria-current]")).toHaveCount(1);
  const frame = page.locator(".mark__figure");
  await expect(frame).toHaveCount(1);
  await expect(frame).toBeInViewport({ ratio: 1 });
  // With the title of the table and the names of its columns.
  for (const text of [/^Table 1/, /^EN-DE$/])
    await expect(
      page.locator('[data-page="2"] .textLayer span', { hasText: text }).first(),
    ).toBeInViewport({ ratio: 0.99 });
  // The frame is on the number itself, in the text layer of the page.
  const number = page.locator('[data-page="2"] .textLayer span', { hasText: /^27\.53$/ });
  const [inside, around] = await Promise.all([number.boundingBox(), frame.boundingBox()]);
  if (!inside || !around) throw new Error("nothing on the page");
  expect(Math.abs(inside.x + inside.width / 2 - around.x - around.width / 2)).toBeLessThan(4);
  expect(Math.abs(inside.y + inside.height / 2 - around.y - around.height / 2)).toBeLessThan(6);
  expect(await violations(page)).toEqual([]);

  // The thread leads to the place that was chosen, on the ruler then down to its line.
  const plumb = page.locator(".thread__plumb");
  await expect(plumb).toHaveCount(1);
  await expect(page.locator(".thread__carriage")).toHaveCount(1);
  const [weight, row] = await Promise.all([plumb.boundingBox(), frame.boundingBox()]);
  if (!weight || !row) throw new Error("no thread");
  expect(Math.abs(weight.y + weight.height / 2 - row.y - row.height / 2)).toBeLessThan(16);
  await expect(page.getByText("Il ne dit pas si ce nombre est juste.")).toBeVisible();

  // In letters, the passage is outlined, and no digit is framed.
  await field.fill("12");
  await field.press("Enter");
  await page.getByRole("button", { name: /the large model has twelve/ }).click();
  await expect(outline(page)).toHaveCount(1);
  await expect(frame).toHaveCount(0);
  await expect(page.getByText("Chiffre non contrôlé.")).toHaveCount(0);

  // « Not found » never says « absent from the article ».
  await field.fill("99,99");
  await field.press("Enter");
  await expect(page.getByText(/dans le texte et les tableaux qu’il a pu lire/)).toBeVisible();
  await field.fill("un score");
  await field.press("Enter");
  await expect(page.getByRole("alert")).toContainText("Écris un seul nombre");
});

test("only what the page shows is marked as current", async ({ page }) => {
  await open(page);
  await page.getByRole("heading", { name: "Où est ce chiffre ?" }).click();
  await page.getByLabel("Nombre à retrouver").fill("27,53");
  await page.getByLabel("Nombre à retrouver").press("Enter");
  const place = page.getByRole("button", { name: /Table 1 .*Quillon \(base\), BLEU, EN-DE/ });
  await place.click();
  await expect(place).toHaveAttribute("aria-current", "true");
  await page.getByRole("heading", { name: "Plan de l’article" }).click();
  await page.getByRole("button", { name: "4 Limitations page 3" }).click();
  await expect(page.locator(".fold [aria-current]")).toHaveCount(1);
  await expect(place).not.toHaveAttribute("aria-current");
});

test("an opened article takes the focus at its title", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
});

test("the outline opens a section without any model", async ({ page }) => {
  await open(page);
  await page.getByRole("heading", { name: "Plan de l’article" }).click();
  const section = page.getByRole("button", { name: "4 Limitations page 3" });
  await section.click();
  await expect(section).toHaveAttribute("aria-current", "true");
  await expect(page.locator(".fold [aria-current]")).toHaveCount(1);
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("3");
  await expect(outline(page)).toHaveCount(1);
  await expect(outline(page)).toBeInViewport({ ratio: 1 });
  const words = page.locator('[data-page="3"] .textLayer span', { hasText: "The gate looks at" });
  const [inside, around] = await Promise.all([words.boundingBox(), outline(page).boundingBox()]);
  if (!inside || !around) throw new Error("nothing on the page");
  expect(inside.y).toBeGreaterThan(around.y);
  expect(inside.y + inside.height).toBeLessThan(around.y + around.height);
  expect(await violations(page)).toEqual([]);
});

test("the model is offered with its size and source, then the question field takes the focus", async ({
  page,
}) => {
  const outlines: string[] = [];
  page.on("request", (request) => request.url().endsWith("/outline") && outlines.push("one"));
  await open(page);
  await page.getByRole("heading", { name: "Plan de l’article" }).click();
  const section = page.getByRole("button", { name: "4 Limitations page 3" });
  await expect(section).toBeVisible();
  const notice = page.getByRole("region", { name: "Poser des questions sur l’article" });
  await expect(notice).toContainText("Taille");
  await expect(notice).toContainText("huggingface.co");
  await expect(notice).toContainText("Tu peux lire l’article sans attendre.");
  expect(await violations(page)).toEqual([]);

  await notice.getByRole("button", { name: "Télécharger le modèle" }).click();
  await expect(notice.getByRole("button", { name: "Annuler" })).toBeVisible();
  // The answer to « Annuler » may come after the next click: it must not undo it.
  await page.route("**/api/encoder", async (route) => {
    if (route.request().method() !== "DELETE") return route.fallback();
    const response = await route.fetch();
    await page.waitForTimeout(1500);
    await route.fulfill({ response }).catch(() => {});
  });
  await notice.getByRole("button", { name: "Annuler" }).click();
  await notice.getByRole("button", { name: "Télécharger le modèle" }).click();
  await page.waitForTimeout(2000);
  await expect(question(page)).toBeFocused();
  // What was open below stays open.
  await expect(section).toBeVisible();
  expect(outlines).toHaveLength(1);
});

test("a French question brings English passages, and the chosen one is outlined", async ({
  page,
}) => {
  await open(page);
  await ask(page, "Quelles sont les limites ?");
  await expect(cards(page)).toHaveCount(5);
  await expect(page.getByText("Ils ne répondent peut-être pas à ta question.")).toBeVisible();
  const card = cards(page).filter({ hasText: "The gate looks at one token" });
  await expect(card).toContainText("Page 3, 4 Limitations");
  // The reader chooses: nothing is opened for them, and three passages are there to compare.
  await expect(outline(page)).toHaveCount(0);
  await expect(page.locator(".passage[aria-current]")).toHaveCount(0);
  for (const rank of [0, 1, 2]) await expect(cards(page).nth(rank)).toBeInViewport({ ratio: 1 });
  expect(await page.locator(".near").evaluate(scrolled)).toBe(0);
  const text = card.locator(".passage__text");
  expect(await text.evaluate(hidden)).toBeGreaterThan(0); // three lines, then the rest once chosen
  await expect(page.getByRole("button", { name: "Copier avec la référence" })).toHaveCount(0);

  await card.click();
  await expect(card).toHaveAttribute("aria-current", "true");
  expect(await text.evaluate(hidden)).toBe(0);
  await expect(outline(page)).toHaveCount(1);
  await expect(outline(page)).toBeInViewport({ ratio: 1 });
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("3");
  await expect(page.getByText("Passage surligné, page 3.")).toBeAttached();
  // A near passage is not a proof: no thread, and nothing orange.
  await expect(page.locator(".thread, .mark__figure, .mark[data-proof]")).toHaveCount(0);
  expect(await violations(page)).toEqual([]);

  // The outline surrounds the very words of the passage.
  const words = page.locator('[data-page="3"] .textLayer span', { hasText: "The gate looks at" });
  const [inside, around] = await Promise.all([words.boundingBox(), outline(page).boundingBox()]);
  if (!inside || !around) throw new Error("nothing on screen");
  expect(inside.y).toBeGreaterThan(around.y);
  expect(inside.y + inside.height).toBeLessThan(around.y + around.height);
  expect(inside.x).toBeGreaterThan(around.x);

  await page.getByRole("button", { name: "Agrandir" }).click();
  await expect(outline(page)).toBeInViewport();
});

test("a table is named by its number, and outlined with its caption", async ({ page }) => {
  await open(page);
  await ask(page, "Quels sont les scores BLEU et le coût ?");
  const card = cards(page).filter({ hasText: "Table 1: BLEU scores" });
  await expect(card).toContainText("Page 2, Table 1");
  await card.click();
  await expect(outline(page)).toHaveCount(2);
});

test("a passage read with doubt opens its page without any mark", async ({ page }) => {
  await page.route("**/search", async (route) => {
    const response = await route.fetch();
    const answer = await response.json();
    answer[0].problem = "Invented doubt.";
    await route.fulfill({ response, json: answer });
  });
  await open(page);
  await ask(page, "Quelles sont les limites ?");
  await expect(cards(page).first()).toContainText("Position incertaine");
  await cards(page).first().click();
  await expect(page.getByText("Position incertaine.", { exact: true })).toBeVisible();
  await expect(outline(page)).toHaveCount(0);
});

test("a doubtful number is named, and never copied as if it were sure", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.route("**/search", async (route) => {
    const response = await route.fetch();
    const answer = await response.json();
    const [first] = answer;
    first.text = `𝑥 28.41 ${first.text}`;
    first.numbers = [{ text: "28.41", start: 2, end: 7, rects: [], doubtful: true }];
    await route.fulfill({ response, json: answer });
  });
  await open(page);
  await ask(page, "Quelles sont les limites ?");
  const card = cards(page).first();
  await expect(card).toContainText("Lecture douteuse : « 28.41 ». Lis ce nombre dans le PDF.");
  await expect(page.getByText("Pour : « Quelles sont les limites ? »")).toBeVisible();
  await card.click();
  await page.getByRole("button", { name: "Copier avec la référence" }).click();
  await expect
    .poll(() => page.evaluate(() => navigator.clipboard.readText()))
    .toContain("28.41 [lecture à vérifier]");
});

test("a number drawn with its digits in another order is refused", async ({ page }) => {
  await page.route("**/search", async (route) => {
    const response = await route.fetch();
    const answer = await response.json();
    for (const passage of answer)
      for (const number of passage.numbers) number.text = [...number.text].reverse().join("");
    await route.fulfill({ response, json: answer });
  });
  await open(page);
  await ask(page, "Quels sont les scores BLEU et le coût ?");
  const card = cards(page)
    .filter({ hasText: /\d{2}\.\d/ })
    .first();
  await card.click();
  await expect(page.getByText("Position incertaine.", { exact: true })).toBeVisible();
});

test("a wrong position is caught by the second reading, in the browser", async ({ page }) => {
  await page.route("**/search", async (route) => {
    const response = await route.fetch();
    const answer = await response.json();
    for (const passage of answer)
      passage.rects = passage.rects.map(([a, b, c, d]: number[]) => [a, b - 30, c, d - 30]);
    await route.fulfill({ response, json: answer });
  });
  await open(page);
  await ask(page, "Quelles sont les limites ?");
  await cards(page).first().click();
  await expect(page.getByText("Position incertaine.", { exact: true })).toBeVisible();
  await expect(outline(page)).toHaveCount(0);
});

test("the six reading marks, the former questions, and forgetting one", async ({ page }) => {
  await open(page);
  const marks = page.getByRole("region", { name: "Par où commencer ?" });
  await expect(marks.getByRole("button")).toHaveCount(6);
  await marks
    .getByRole("button", { name: "Quelles limites les auteurs reconnaissent-ils ?" })
    .click();
  await expect(question(page)).toHaveValue(
    "Quelles limites les auteurs reconnaissent-ils\u00a0?", // never alone on the next line
  );
  const places = page.getByRole("region", { name: "Où lire dans l’article" });
  await expect(places).toContainText("Ce sont des endroits à lire, pas des réponses.");
  await expect(cards(page)).toHaveCount(0);
  const limits = places.getByRole("button", { name: "4 Limitations page 3" });
  await limits.click();
  await expect(limits).toHaveAttribute("aria-current", "true");
  await expect(outline(page)).toBeInViewport({ ratio: 1 });
  expect(await violations(page)).toEqual([]);

  // Reading a mark is not a question: only a search is kept.
  await page.reload();
  await expect(marks).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Oublier la question : Quelles limites les auteurs" }),
  ).toHaveCount(0);
  await marks
    .getByRole("button", { name: "Quelles limites les auteurs reconnaissent-ils ?" })
    .click();
  const sent = page.waitForRequest((request) => request.url().endsWith("/search"));
  await places.getByRole("button", { name: "Chercher dans tout l’article" }).click();
  // The search receives the plain question, without the space made for the screen.
  expect((await sent).postDataJSON().question).toBe(
    "Quelles limites les auteurs reconnaissent-ils ?",
  );
  await expect(cards(page).first()).toBeVisible();
  await expect(places).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Chercher", exact: true })).toBeFocused();

  await page.reload();
  const former = page.getByRole("region", { name: "Tes dernières questions" });
  const mark = former.getByRole("button", {
    name: "Quelles limites les auteurs reconnaissent-ils ?",
    exact: true,
  });
  await expect(mark).toBeVisible();
  await former
    .getByRole("button", { name: "Oublier la question : Quelles limites les auteurs" })
    .click();
  await expect(mark).toHaveCount(0);
  await page.reload();
  await expect(marks).toBeVisible();
  await expect(mark).toHaveCount(0);
});

test("the results come with their tables", async ({ page }) => {
  await open(page);
  await page.getByRole("button", { name: /^Quels résultats la méthode obtient-elle/ }).click();
  const places = page.getByRole("region", { name: "Où lire dans l’article" });
  await expect(places.getByRole("heading", { name: "Tableaux de ces sections" })).toBeVisible();
  await places.getByRole("button", { name: "Table 1 page 2" }).click();
  await expect(outline(page).first()).toBeInViewport();
});

test("a mark without any section says so, and falls back to the search", async ({ page }) => {
  await page.route("**/api/articles/*/marks", async (route) => {
    const response = await route.fetch();
    const marks = await response.json();
    marks.data = { sections: [], tables: [], is_named: false };
    await route.fulfill({ response, json: marks });
  });
  await open(page);
  await page.getByRole("button", { name: "Sur quelles données la méthode" }).click();
  await expect(page.getByText("Aplomb n’a reconnu aucune section")).toBeVisible();
  await expect(page.locator(".ask__status")).toContainText("Aucune section reconnue.");
  await expect(cards(page).first()).toBeVisible();
  await expect(page.getByRole("region", { name: "Où lire dans l’article" })).toHaveCount(0);
});

test("on a small screen, a passage opens the page at a readable size", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  await open(page);
  await ask(page, "Quelles sont les limites ?");
  expect(await violations(page)).toEqual([]);
  await page.screenshot({ path: test.info().outputPath("ask-375.png") });
  await cards(page).filter({ hasText: "The gate looks at one token" }).click();
  // At its printed size, a line is wider than the screen: it opens on its first words.
  await expect(page.getByLabel("Niveau de zoom")).toHaveText("100 %");
  await expect(outline(page)).toBeInViewport({ ratio: 0.5 });
  const [around, view] = await Promise.all([
    outline(page).boundingBox(),
    page.locator(".pdf").boundingBox(),
  ]);
  if (!around || !view) throw new Error("nothing on screen");
  expect(around.x).toBeGreaterThanOrEqual(0);
  expect(Math.abs(around.y + around.height / 2 - view.y - view.height / 2)).toBeLessThan(4);
  await expect(page.getByRole("region", { name: "PDF de l’article" })).toBeFocused();
  await expect(page.getByRole("button", { name: "Article", exact: true })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  const spare = await page
    .locator("html")
    .evaluate((element) => element.scrollWidth - element.clientWidth);
  expect(spare).toBeLessThanOrEqual(0);
  await page.screenshot({ path: test.info().outputPath("page-375.png") });

  await page.getByRole("button", { name: "Questions", exact: true }).click();
  await expect(cards(page).first()).toBeVisible();
});

test("on a small screen, the thread stays with the article", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await open(page);
  await page.getByRole("heading", { name: "Où est ce chiffre ?" }).click();
  await page.getByLabel("Nombre à retrouver").fill("27,53");
  await page.keyboard.press("Enter");
  await page.locator(".places .passage").filter({ hasText: "Table" }).first().click();
  const plumb = page.locator(".thread__plumb");
  await expect(plumb).toBeVisible();
  await page.getByRole("button", { name: "Questions", exact: true }).click();
  await expect(plumb).toBeHidden();
  await page.getByRole("button", { name: "Article", exact: true }).click();
  await expect(plumb).toBeVisible();
});

for (const width of [320, 360, 390]) {
  test(`at ${width} pixels, the bar and the tools take one line each`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await open(page);
    await page.getByRole("button", { name: "Article", exact: true }).click();
    const bar = page.locator(".reader__bar");
    const tools = page.locator(".reader__tools");
    for (const line of [bar, tools]) {
      const [height, spare] = await line.evaluate((element) => [
        element.clientHeight,
        element.scrollWidth - element.clientWidth,
      ]);
      expect(height).toBeLessThanOrEqual(56);
      expect(spare).toBeLessThanOrEqual(0);
    }
    for (const name of ["Fiche d’identité", "Largeur"])
      await expect(page.getByRole("button", { name })).toBeInViewport({ ratio: 1 });
    await expect(page.getByRole("link", { name: "Bibliothèque" })).toBeInViewport({ ratio: 1 });
    expect(await violations(page)).toEqual([]);
  });
}

test("the whole search works with the keyboard alone", async ({ page }) => {
  await open(page);
  await question(page).focus();
  await page.keyboard.type("Quelles sont les limites ?");
  await page.keyboard.press("Enter");
  await expect(cards(page).first()).toBeVisible();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await expect(cards(page).first()).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(outline(page).first()).toBeInViewport();
  await expect(cards(page).first()).toBeFocused();
});

test("a passage is copied with its page and reference, and its words are explained", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await open(page);
  await ask(page, "Quel corpus, avec quelles phrases ?");
  const card = cards(page).filter({ hasText: "Meadow, an invented parallel corpus" });
  await card.click();
  await expect(outline(page)).toHaveCount(1);
  const reference = page.getByText("https://arxiv.org/abs/2401.00001v");
  await expect(reference).toHaveCount(0);
  await page.getByRole("button", { name: "Copier avec la référence" }).click();
  await expect(page.getByText("Extrait et référence copiés.")).toBeVisible();
  await expect(reference).toBeVisible();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toMatch(/^« .*Meadow.* » \(Fictive & Inventé, 2024, p\. 2\)\n\nFictive, A\., & /s);
  expect(copied).toContain("https://arxiv.org/abs/2401.00001v");

  await page.getByRole("heading", { name: "Mots de ce passage" }).click();
  const words = page.locator(".tools__words");
  await expect(words).toContainText("Explication d’Aplomb, absente de l’article.");
  await words.locator(".terms summary").first().click();
  await expect(words.getByRole("link").first()).toHaveAttribute("href", /^https:/);
  expect(await violations(page)).toEqual([]);
  await page.screenshot({ path: test.info().outputPath("tools.png") });
});

test("the glossary is searched in French or in English", async ({ page }) => {
  await open(page);
  await page.getByRole("heading", { name: "Glossaire" }).click();
  const field = page.getByLabel("Chercher un mot en français ou en anglais");
  await field.fill("ENTROPIE");
  await expect(page.locator(".glossary:not(.switch) .terms > li")).toHaveCount(1);
  await field.fill("zzz");
  await expect(page.locator(".glossary:not(.switch)")).toContainText("Aucun mot ne correspond.");
  expect(await violations(page)).toEqual([]);
});
