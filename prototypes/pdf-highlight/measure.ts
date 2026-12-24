// PROTOTYPE, throwaway (issue #9). Compare the highlight with the text really displayed.
// Method and tolerance: README.md, written before the first measurement.
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { chromium, type Browser, type BrowserContext, type Page } from "playwright";
import { PNG } from "pngjs";
import { createServer } from "vite";

const HERE = import.meta.dirname;
const CASES = ["simple_sentence", "two_lines", "repeated_text", "ligature", "hyphenated_word"];
const ZOOMS = [1, 1.6];
const DENSITIES = [1, 2];

const INK = 64; // out of 255, on the darkest channel: subpixel antialiasing colours the edges
const HIGHLIGHT_COLOUR = [0xbf, 0xe3, 0xda];
const TOLERANCE = { outsidePx: 1, foreignInk: 0, sidePt: 1, verticalPt: 3, roundingPx: 1 };

type Rect = [number, number, number, number];
type Passage = { page: number; occurrence: number; raw_text: string; rects: Rect[] };
type Extent = { left: number; top: number; right: number; bottom: number };
type LineResult = { left: number; right: number; top: number; bottom: number; foreignInk: number; ok: boolean };

const positions = JSON.parse(await readFile(`${HERE}/public/positions.json`, "utf8"));

/** Extent of each group of rows that contains marked pixels: one group per line of text. */
function extents(width: number, height: number, isMarked: (index: number) => boolean): Extent[] {
  const found: Extent[] = [];
  let line: Extent | null = null;
  for (let y = 0; y < height; y++) {
    let left = -1;
    let right = -1;
    for (let x = 0; x < width; x++) {
      if (!isMarked(y * width + x)) continue;
      if (left < 0) left = x;
      right = x + 1;
    }
    if (left < 0) line = null;
    else if (!line) found.push((line = { left, top: y, right, bottom: y + 1 }));
    else {
      line.left = Math.min(line.left, left);
      line.right = Math.max(line.right, right);
      line.bottom = y + 1;
    }
  }
  return found;
}

/** All distances are in screen pixels. Positive: the highlight extends beyond the ink. */
function compare(plain: PNG, witness: PNG, highlighted: PNG, pxPerPt: number, lineCount: number) {
  const { width, height } = plain;
  const channel = (image: PNG, index: number, c: number) => image.data[index * 4 + c];
  const isInk = (image: PNG, index: number) =>
    [0, 1, 2].some((c) => 255 - channel(image, index, c) >= INK);
  const isPassage = (index: number) => isInk(plain, index) && !isInk(witness, index);
  const isFill = (index: number) =>
    HIGHLIGHT_COLOUR.every((value, c) => Math.abs(channel(highlighted, index, c) - value) <= 2);

  // Erasing text can only lighten a pixel. A glyph that moved would darken some. No margin.
  let darker = 0;
  for (let index = 0; index < width * height; index++) {
    if ([0, 1, 2].some((c) => channel(witness, index, c) < channel(plain, index, c))) darker++;
  }
  if (darker) throw new Error(`Witness rejected: ${darker} darker pixels`);

  const ink = extents(width, height, isPassage);
  const fill = extents(width, height, isFill);
  if (ink.length !== lineCount) throw new Error(`Witness rejected: ${ink.length} lines`);
  if (fill.length !== lineCount) return { lines: [] as LineResult[], ok: false };

  const lines = ink.map((text, number): LineResult => {
    const box = fill[number];
    let foreignInk = 0;
    for (let y = box.top; y < box.bottom; y++) {
      for (let x = box.left; x < box.right; x++) {
        const index = y * width + x;
        if (isInk(witness, index)) foreignInk++;
      }
    }
    const side = [text.left - box.left, box.right - text.right];
    const vertical = [text.top - box.top, box.bottom - text.bottom];
    const within = (distances: number[], limitPt: number) =>
      distances.every(
        (px) => px >= -TOLERANCE.outsidePx && px <= limitPt * pxPerPt + TOLERANCE.roundingPx,
      );
    return {
      left: side[0],
      right: side[1],
      top: vertical[0],
      bottom: vertical[1],
      foreignInk,
      ok:
        foreignInk <= TOLERANCE.foreignInk &&
        within(side, TOLERANCE.sidePt) &&
        within(vertical, TOLERANCE.verticalPt),
    };
  });
  return { lines, ok: lines.every((line) => line.ok) };
}

async function open(page: Page, url: string, name: string, zoom: number, refusal = "") {
  await page.goto(`${url}?${new URLSearchParams({ case: name, zoom: String(zoom), refusal })}`);
  const state = page.locator(".state:not([data-status=loading])");
  await state.waitFor();
  await page.evaluate(() => scrollTo(0, 0));
  return (await state.getAttribute("data-status"))!;
}

const shoot = async (page: Page) => PNG.sync.read(await page.locator("canvas").screenshot());

/** The same page three times: without highlight, with the passage erased, with the highlight. */
async function measure(
  context: BrowserContext,
  url: string,
  name: string,
  zoom: number,
  density: number,
  forged?: Passage,
) {
  const page = await context.newPage();
  if (forged) {
    const passages = { ...positions.passages, [name]: forged };
    await page.route("**/positions.json", (route) => route.fulfill({ json: { ...positions, passages } }));
  }
  const status = await open(page, url, name, zoom);
  const highlights = await page.locator(".highlight").count();
  if (status !== "reliable") {
    await page.close();
    return { status, highlights, lines: [] as LineResult[], ok: false };
  }
  const highlighted = await shoot(page);
  if (!forged) {
    const { top, bottom } = await page.locator(".page").evaluate((element) => {
      const boxes = [...element.querySelectorAll(".highlight")].map((box) => box.getBoundingClientRect());
      return { top: Math.min(...boxes.map((b) => b.top)), bottom: Math.max(...boxes.map((b) => b.bottom)) };
    });
    const box = (await page.locator("canvas").boundingBox())!;
    const margin = 30 * zoom;
    await page.screenshot({
      path: `${HERE}/captures/${name}-zoom${zoom * 100}-dpr${density}.png`,
      clip: { x: box.x + 95 * zoom, y: top - margin, width: 422 * zoom, height: bottom - top + 2 * margin },
    });
  }
  await page.addStyleTag({ content: ".highlight { visibility: hidden }" });
  const plain = await shoot(page);
  await page.route("**/fixture.pdf", (route) => route.fulfill({ path: `${HERE}/witnesses/${name}.pdf` }));
  await open(page, url, name, zoom);
  const witness = await shoot(page);
  await page.close();
  const lineCount = positions.passages[name].raw_text.split("\n").length;
  return { status, highlights, ...compare(plain, witness, highlighted, zoom * density, lineCount) };
}

async function measureAll(browser: Browser, url: string) {
  const runs = DENSITIES.flatMap((density) => ZOOMS.map((zoom) => ({ density, zoom })));
  const results = await Promise.all(
    runs.map(async ({ density, zoom }) => {
      const viewport = { width: 1400, height: 1300 };
      const context = await browser.newContext({ viewport, deviceScaleFactor: density });
      const rows = [];
      for (const name of CASES) {
        rows.push({ name, zoom, density, ...(await measure(context, url, name, zoom, density)) });
      }
      await context.close();
      return rows;
    }),
  );
  return CASES.flatMap((name) => results.flat().filter((row) => row.name === name));
}

/** Wrong positions on purpose: each one must be refused by the page or caught by the measure. */
async function measureTraps(browser: Browser, url: string) {
  const simple: Passage = positions.passages.simple_sentence;
  const shift = (dx: number, dy: number): Passage => ({
    ...simple,
    rects: simple.rects.map(([x0, y0, x1, y1]): Rect => [x0 + dx, y0 + dy, x1 + dx, y1 + dy]),
  });
  const [x0, y0, x1, y1] = simple.rects[0];
  const traps: [string, string, Passage][] = [
    ["Mauvais exemplaire du texte répété", "repeated_text", positions.wrong_copy],
    ["Zone décalée de 3 pt à droite", "simple_sentence", shift(3, 0)],
    ["Zone décalée de 3 pt vers le haut", "simple_sentence", shift(0, 3)],
    ["Zone décalée de 3 pt vers le bas", "simple_sentence", shift(0, -3)],
    ["Zone trop courte de 3 pt", "simple_sentence", { ...simple, rects: [[x0, y0, x1 - 3, y1]] }],
  ];
  const context = await browser.newContext({ viewport: { width: 1400, height: 1300 } });
  const rows = await Promise.all(
    traps.map(async ([label, name, forged]) => {
      const { status, ok } = await measure(context, url, name, 1, 1, forged);
      return { label, refusedByPage: status !== "reliable", caughtByMeasure: status === "reliable" && !ok };
    }),
  );
  await context.close();
  return rows;
}

async function checkRefusals(browser: Browser, url: string) {
  const context = await browser.newContext({ viewport: { width: 1000, height: 1000 } });
  const page = await context.newPage();
  const rows = [];
  for (const refusal of ["fingerprint", "text", "zone"]) {
    for (const name of CASES) {
      const status = await open(page, url, name, 1, refusal);
      const warning = await page.locator("[role=alert]").innerText();
      const highlights = await page.locator(".highlight").count();
      const image = await shoot(page);
      const pageIsDrawn = image.data.some((value) => value < 128);
      const ok = status === "uncertain" && highlights === 0 && pageIsDrawn;
      rows.push({ refusal, name, status, highlights, pageIsDrawn, warning, ok });
      if (name === "simple_sentence") {
        await page.screenshot({ path: `${HERE}/captures/refusal-${refusal}.png` });
      }
    }
  }
  await open(page, url, "two_lines", 1);
  await page.screenshot({ path: `${HERE}/captures/overview.png` });
  await context.close();
  return rows;
}

await mkdir(`${HERE}/captures`, { recursive: true });
const server = await createServer({ root: HERE, logLevel: "error", server: { port: 5199 } });
await server.listen();
const url = server.resolvedUrls!.local[0];
const browser = await chromium.launch();
try {
  const [cases, traps, refusals] = await Promise.all([
    measureAll(browser, url),
    measureTraps(browser, url),
    checkRefusals(browser, url),
  ]);
  const report = { browser: `Chromium ${browser.version()}`, tolerance: TOLERANCE, cases, traps, refusals };
  await writeFile(`${HERE}/captures/results.json`, `${JSON.stringify(report, null, 2)}\n`);

  const pt = (px: number, row: { zoom: number; density: number }) => (px / row.zoom / row.density).toFixed(2);
  for (const row of cases) {
    console.log(row.ok ? "OK    " : "ECHEC ", row.name, `zoom ${row.zoom} densité ${row.density}`, row.status);
    for (const line of row.lines) {
      const sides = (["left", "right", "top", "bottom"] as const).map((k) => `${k} ${line[k]}px/${pt(line[k], row)}pt`);
      console.log("       ", sides.join("  "), ` foreign ${line.foreignInk}`);
    }
  }
  console.table(traps);
  console.table(refusals.map(({ warning, ...row }) => row));
  const passed =
    cases.every((row) => row.ok) &&
    traps.every((row) => row.refusedByPage || row.caughtByMeasure) &&
    refusals.every((row) => row.ok);
  console.log(passed ? "TOUT PASSE" : "AU MOINS UN ECHEC");
  process.exitCode = passed ? 0 : 1;
} finally {
  await browser.close();
  await server.close();
}
