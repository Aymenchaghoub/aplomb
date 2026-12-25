import AxeBuilder from "@axe-core/playwright";
import { type APIRequestContext, expect, type Page, test } from "@playwright/test";

// The outputs of the model are recorded by hand in tests/support/recorded.py. None is a measure.
const SCORES = "Quels sont les scores BLEU et le coût ?";
const LIMITS = "Quelles limites les auteurs reconnaissent-ils ?";

const LIMIT = "Aplomb contrôle les chiffres, pas le sens\u00a0: une phrase peut être fausse.";

const claims = (page: Page) => page.locator(".claim");
const main = (page: Page, rank: number) => page.locator(".claim__main").nth(rank);
const thread = (page: Page) => page.locator(".thread__line");
const framed = (page: Page) => page.locator(".mark__figure");

test.beforeAll(async ({ request }) => {
  await request.post("/api/imports", { data: { reference: "2401.00001" } });
  await expect.poll(async () => (await (await request.get("/api/articles")).json()).length).toBe(1);
  await request.post("/api/encoder");
  // Preparing the models may be slow on a busy machine. It is not what these tests measure.
  await expect
    .poll(async () => (await (await request.get("/api/encoder")).json()).state, {
      timeout: 20_000,
    })
    .toBe("ready");
});

const enable = (request: APIRequestContext, enabled = true) =>
  request.put("/api/writing", { data: { enabled } });

async function open(page: Page) {
  const [{ id }] = await (await page.request.get("/api/articles")).json();
  await page.goto(`/article/${id}`);
  await expect(page.locator(".pdf__page").first()).toBeAttached();
}

async function ask(page: Page, question: string) {
  await page.getByLabel("Ta question sur cet article").fill(question);
  await page.keyboard.press("Enter");
  await expect(page.getByText(`Pour : « ${question} »`)).toBeVisible();
}

async function write(page: Page, question: string) {
  await enable(page.request);
  await open(page);
  await ask(page, question);
  await page.getByRole("button", { name: /^(Rédiger une réponse|Rédiger de nouveau)$/ }).click();
  await expect(page.locator(".answer").getByText("Réponse affichée")).toBeAttached();
}

async function violations(page: Page) {
  const { violations } = await new AxeBuilder({ page }).exclude(".textLayer").analyze();
  return violations.map(({ id, nodes }) => [id, ...nodes.map((node) => node.html.slice(0, 120))]);
}

const box = async (locator: ReturnType<Page["locator"]>) => {
  const found = await locator.boundingBox();
  if (!found) throw new Error("nothing on screen");
  return found;
};

test("writing is off until the reader turns it on, and says it is experimental", async ({
  page,
}) => {
  await enable(page.request, false);
  await open(page);
  await ask(page, SCORES);
  await expect(page.getByRole("button", { name: "Rédiger une réponse" })).toHaveCount(0);

  await page.getByRole("heading", { name: "Rédaction expérimentale" }).click();
  await expect(page.getByText("Il ne contrôle pas le sens")).toBeVisible();
  expect(await violations(page)).toEqual([]);
  await page.getByRole("button", { name: "Activer la rédaction" }).click();
  await expect(page.getByRole("button", { name: "Rédiger une réponse" })).toBeVisible();
  await expect(page.locator(".answer__note")).toContainText("Expérimental.");
  await expect(page.locator(".answer__note")).toContainText(LIMIT);
});

test("the limit is always in view, the name of the model is one click away", async ({ page }) => {
  await write(page, SCORES);
  await expect(page.locator(".answer__note")).toHaveText(LIMIT);
  const detail = page.locator(".answer__model");
  await expect(detail.locator("p")).toBeHidden();
  await detail.getByText("Comment elle est écrite").click();
  const { model } = await (await page.request.get("/api/writing")).json();
  expect(model).toBeTruthy();
  await expect(detail.locator("p")).toContainText(model);
  await expect(page.locator(".answer__note")).toBeInViewport();
  expect(await violations(page)).toEqual([]);
});

test("each claim has its status, and the thread goes to its own figure", async ({ page }) => {
  await write(page, SCORES);
  await expect(claims(page)).toHaveCount(2);
  await expect(claims(page).nth(0)).toContainText("Chiffre retrouvé dans le tableau");
  await expect(claims(page).nth(1)).toContainText("Chiffre retrouvé dans le passage");
  // Nothing moves before the reader chooses.
  await expect(thread(page)).toHaveCount(0);

  await main(page, 0).click();
  await expect(framed(page)).toHaveCount(1);
  await expect(framed(page)).toBeInViewport({ ratio: 1 });
  await expect(page.getByText("Preuve surlignée, page 2.")).toBeAttached();
  await expect(claims(page).nth(0).locator("dl")).toContainText("Quillon (large)");
  await expect(claims(page).nth(0).locator("dl")).toContainText("unité non précisée");

  // The frame is around 28.16, not around 27.53 just above it.
  const cell = page.locator('[data-page="2"] .textLayer span', { hasText: /^28\.16$/ });
  const [frame, printed, plumb] = await Promise.all([
    box(framed(page)),
    box(cell),
    box(page.locator(".thread__plumb")),
  ]);
  expect(Math.abs(frame.x + frame.width / 2 - (printed.x + printed.width / 2))).toBeLessThan(4);
  expect(Math.abs(frame.y + frame.height / 2 - (printed.y + printed.height / 2))).toBeLessThan(6);
  // The plumb hangs in the margin, at the height of the row.
  expect(Math.abs(plumb.y + plumb.height / 2 - (frame.y + frame.height / 2))).toBeLessThan(16);
  expect(plumb.x + plumb.width).toBeLessThan(frame.x);
  await expect(thread(page)).not.toHaveAttribute("data-dashed");
  expect(await violations(page)).toEqual([]);
});

test("a sentence that has to be read is dashed, with no frame around a figure", async ({
  page,
}) => {
  await write(page, LIMITS);
  await expect(claims(page).first()).toContainText("À vérifier dans le passage");
  await main(page, 0).click();
  await expect(thread(page)).toHaveAttribute("data-dashed", "true");
  await expect(framed(page)).toHaveCount(0);
  await expect(page.getByText("Aplomb n’a pas contrôlé cette phrase.")).toBeVisible();
});

test("the proof unfolds down to the real page, and closes with the keyboard", async ({ page }) => {
  await write(page, SCORES);
  await main(page, 0).click();
  const unfold = page.getByRole("button", { name: "Déplier la preuve" });
  await unfold.click();
  const dialog = page.getByRole("dialog", { name: "La preuve, dépliée" });
  await expect(dialog.getByRole("heading", { level: 3 })).toHaveText([
    "Réponse",
    "Passage, page 2",
    "Page 2 du PDF",
  ]);
  await expect(dialog.locator(".plane__cell mark")).toHaveText("28.16");
  // The strip is drawn: not a blank canvas.
  await expect
    .poll(() =>
      dialog.locator("canvas").evaluate((canvas: HTMLCanvasElement) => {
        const { data } =
          canvas.getContext("2d")?.getImageData(0, 0, canvas.width, canvas.height) ?? {};
        return data?.some((value, index) => index % 4 < 3 && value < 100 && data[index | 3] > 200);
      }),
    )
    .toBe(true);
  expect(await violations(page)).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(unfold).toBeFocused();
});

test("no proof found, everything withdrawn, and a breakdown are three different things", async ({
  page,
}) => {
  await write(page, "Quel matériel a servi ?");
  await expect(page.getByRole("heading", { name: "Preuve non trouvée" })).toBeVisible();
  await expect(page.locator(".answer")).toContainText("La rédaction déclare");
  await expect(claims(page)).toHaveCount(0);

  await write(page, "Que faut-il retirer ?");
  await expect(page.getByText("Aucune affirmation n’a passé les contrôles")).toBeVisible();
  await expect(page.locator(".answer")).not.toContainText("987");
  await expect(page.getByRole("heading", { name: "Preuve non trouvée" })).toHaveCount(0);

  await ask(page, "Une question sans suite ?");
  await page.getByRole("button", { name: "Rédiger une réponse" }).click();
  await expect(page.getByText("La rédaction n’a pas fourni de réponse exploitable.")).toBeVisible();
  await expect(page.locator(".passage").first()).toBeVisible();
  expect(await violations(page)).toEqual([]);
});

test("the unconfirmed list says no false figure, and moves nothing", async ({ page }) => {
  await write(page, SCORES);
  await main(page, 0).click();
  await expect(framed(page)).toBeInViewport();
  const pdf = page.locator(".pdf");
  await expect(pdf).toHaveJSProperty("scrollTop", await pdf.evaluate((e) => e.scrollTop));
  const before = await pdf.evaluate((element) => element.scrollTop);
  await page.getByText("1 affirmation non confirmée").click();
  await expect(page.locator(".unconfirmed")).toContainText("Une affirmation a été retirée");
  await expect(page.locator(".unconfirmed")).not.toContainText("27,35");
  await expect(main(page, 0)).toHaveAttribute("aria-current", "true");
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("2");
  expect(await pdf.evaluate((element) => element.scrollTop)).toBe(before);
});

test("the writing can be cancelled, and the passages stay", async ({ page }) => {
  await enable(page.request);
  await open(page);
  await ask(page, "Quelles sont les limites de la porte ?");
  await page.getByRole("button", { name: "Rédiger une réponse" }).click();
  await page.getByRole("button", { name: "Annuler la rédaction" }).click();
  await expect(page.getByRole("button", { name: "Rédiger une réponse" })).toBeVisible();
  await expect(page.locator(".answer h2")).toBeFocused();
  await expect(page.locator(".passage").first()).toBeVisible();
  await expect(claims(page)).toHaveCount(0);
});

/** Start an answer that takes several seconds, and return its address. */
async function writeSlowly(page: Page) {
  await enable(page.request);
  await open(page);
  await ask(page, "Quelles sont, lentement, les limites ?");
  const started = page.waitForResponse(
    (one) => one.request().method() === "POST" && one.url().endsWith("/answers"),
  );
  await page.getByRole("button", { name: "Rédiger une réponse" }).click();
  const { id } = await (await started).json();
  await expect(page.getByText("Compte 30 à 60 secondes, parfois deux minutes.")).toBeVisible();
  return `/api/answers/${id}`;
}

const stateOf = async (page: Page, address: string) =>
  (await (await page.request.get(address)).json()).state;

test("the passages do not wait for the model, and the article is read meanwhile", async ({
  page,
}) => {
  const address = await writeSlowly(page);
  await page.locator(".passage").nth(1).click();
  await expect(page.locator(".mark").first()).toBeAttached();
  expect(["reading", "writing"]).toContain(await stateOf(page, address));
  expect(await violations(page)).toEqual([]);
  // The next test must not wait behind this answer.
  await page.getByRole("button", { name: "Annuler la rédaction" }).click();
  await expect.poll(() => stateOf(page, address)).toBe("cancelled");
});

for (const [name, leave] of [
  ["another question", (page: Page) => ask(page, SCORES)],
  ["a reload", (page: Page) => page.reload()],
  ["another page", (page: Page) => page.getByRole("link", { name: /Bibliothèque/ }).click()],
] as const) {
  test(`${name} stops the model`, async ({ page }) => {
    const address = await writeSlowly(page);
    await leave(page);
    await expect.poll(() => stateOf(page, address), { timeout: 3000 }).toBe("cancelled");
  });
}

test("the answer is kept, and is there again after a reload", async ({ page }) => {
  await write(page, SCORES);
  await open(page);
  await ask(page, SCORES);
  await expect(claims(page)).toHaveCount(2);
});

test("the last of five quick choices wins", async ({ page }) => {
  await write(page, SCORES);
  for (const rank of [0, 1, 0, 1, 0]) await main(page, rank).click();
  await expect(framed(page)).toHaveCount(1);
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("2");
  await expect(thread(page)).toHaveCount(1);
  await expect(main(page, 0)).toHaveAttribute("aria-current", "true");
  await expect(main(page, 1)).not.toHaveAttribute("aria-current", "true");
});

test("the thread runs along the ruler, follows the reading, and leaves with its figure", async ({
  page,
}) => {
  await write(page, SCORES);
  await main(page, 0).click();
  const plumb = page.locator(".thread__plumb");
  const carriage = page.locator(".thread__carriage");
  const pdf = page.locator(".pdf");
  await expect(plumb).toHaveCount(1);
  const [ruler, top, hung] = await Promise.all([
    box(page.locator(".ruler")),
    box(carriage),
    box(plumb),
  ]);
  expect(top.y).toBeGreaterThanOrEqual(ruler.y - 2);
  expect(top.y + top.height).toBeLessThanOrEqual(ruler.y + ruler.height + 2);

  // The plumb follows its line, and the carriage stays on the ruler.
  await pdf.evaluate((element) => element.scrollBy(0, 60));
  await expect.poll(async () => (await box(plumb)).y).toBeCloseTo(hung.y - 60, 0);
  expect((await box(carriage)).y).toBeCloseTo(top.y, 0);
  await page.getByRole("button", { name: "Agrandir" }).click();
  await expect(page.getByLabel("Niveau de zoom")).toHaveText("125 %");
  await framed(page).scrollIntoViewIfNeeded();
  await expect
    .poll(async () => {
      const [figure, weight] = await Promise.all([box(framed(page)), box(plumb)]);
      return Math.abs(weight.y + weight.height / 2 - figure.y - figure.height / 2);
    })
    .toBeLessThan(18);

  // Out of the view, the figure takes its thread away. It comes back with it.
  const { height } = await box(pdf);
  await pdf.evaluate((element, far) => element.scrollBy(0, -far), height);
  await expect(thread(page)).toHaveCount(0);
  await expect(framed(page)).toHaveCount(1);
  await pdf.evaluate((element, far) => element.scrollBy(0, far), height);
  await expect(thread(page)).toHaveCount(1);

  await page.getByLabel("Page", { exact: true }).fill("1");
  await page.keyboard.press("Enter");
  await expect(thread(page)).toHaveCount(0);
  await expect(carriage).toHaveCount(0);
});

test("two values are both shown, and Aplomb does not choose", async ({ page }) => {
  // The invented article holds no such case: the kept answer is changed on its way.
  await write(page, SCORES);
  await page.route("**/answers/kept", async (route) => {
    const answer = await (await route.fetch()).json();
    const [table, text] = answer.claims;
    table.status = "two_values";
    table.other = { ...text, value: "27.53" };
    answer.claims = [table];
    await route.fulfill({ json: answer });
  });
  await open(page);
  await ask(page, SCORES);
  const claim = claims(page).first();
  await expect(claim).toContainText("Deux valeurs dans l’article");
  await expect(claim).toContainText("Il ne choisit pas");
  const other = claim.getByRole("button", { name: /27\.53 dans le texte, page 1/ });
  await expect(other).toHaveCSS("column-gap", "5.6px");
  await other.click();
  await expect(other).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("1");
  await expect(framed(page)).toHaveCount(1);
  expect(await violations(page)).toEqual([]);
});

test("a figure that could not be checked opens its page, without any mark", async ({ page }) => {
  await write(page, SCORES);
  await page.route("**/answers/kept", async (route) => {
    const answer = await (await route.fetch()).json();
    const message = "Un chiffre de ce tableau n’a pas pu être contrôlé.";
    answer.claims[0] = { ...answer.claims[0], status: "uncheckable", sentence: "", message };
    await route.fulfill({ json: answer });
  });
  await open(page);
  await ask(page, SCORES);
  await expect(claims(page)).toHaveCount(1);
  await page.getByText("2 affirmations non confirmées").click();
  await page.getByRole("button", { name: "Ouvrir la page 2" }).click();
  await expect(page.getByText("Chiffre non contrôlé.")).toBeVisible();
  await expect(page.getByLabel("Page", { exact: true })).toHaveValue("2");
  await expect(framed(page)).toHaveCount(0);
  await expect(thread(page)).toHaveCount(0);
});

for (const [name, width, height] of [
  ["a phone", 390, 780],
  ["a zoom of 200 %", 720, 450],
] as const) {
  test(`with ${name}, a claim opens the page on its figure`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await write(page, SCORES);
    const overflow = () =>
      page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(await overflow()).toBeLessThanOrEqual(0);
    await main(page, 0).click();
    await expect(framed(page)).toBeInViewport({ ratio: 1 });
    expect(await overflow()).toBeLessThanOrEqual(0);
    await page.getByRole("button", { name: "Questions" }).click();
    await page.getByRole("button", { name: "Déplier la preuve" }).click();
    const mark = page.locator(".plane__cell mark");
    await mark.scrollIntoViewIfNeeded();
    await expect(mark).toBeInViewport({ ratio: 1 });
    expect(await violations(page)).toEqual([]);
  });
}

test("with reduced motion, nothing is animated and the proof stays flat", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await write(page, SCORES);
  await main(page, 0).click();
  await expect(thread(page)).toHaveCount(1);
  await page.getByRole("button", { name: "Déplier la preuve" }).click();
  await expect(page.locator(".plane").first()).toHaveCSS("transform", "none");
  const running = await page.evaluate(
    () => document.getAnimations().filter((one) => one.playState === "running").length,
  );
  expect(running).toBe(0);
});
