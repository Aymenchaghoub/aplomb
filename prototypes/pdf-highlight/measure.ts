// PROTOTYPE, throwaway (issues #9 and #10). Compare the highlight with the text really displayed.
// Method, tolerance and verdicts: README.md, written before the first measurement.
//   node measure.ts sentences [firefox]    node measure.ts cells [fixture|attention]
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { chromium, firefox, type Browser, type BrowserContext, type Page } from "playwright";
import { PNG } from "pngjs";
import { comparePool, TOLERANCE, type LineResult } from "./compare.ts";
import { createServer } from "vite";
import { measureDocument, measureCellTraps, printCells, summary, type Tools } from "./measureCells.ts";
import type { Passage, Positions, Rect } from "./src/positions.ts";

const HERE = import.meta.dirname;
const CASES = ["simple_sentence", "two_lines", "repeated_text", "ligature", "hyphenated_word"];
const ZOOMS = [1, 1.6];
const DENSITIES = [1, 2];

const suite = process.argv[2];
const browserName = suite === "sentences" && process.argv[3] === "firefox" ? "firefox" : "chromium";
const CAPTURES = `${HERE}/captures${browserName === "firefox" ? "/firefox" : ""}`;
const positions: Positions = JSON.parse(await readFile(`${HERE}/public/positions.json`, "utf8"));

async function open(page: Page, url: string, doc: string, name: string, zoom: number, refusal = "") {
  await page.goto(`${url}?${new URLSearchParams({ doc, case: name, zoom: String(zoom), refusal })}`);
  const state = page.locator(".state:not([data-status=loading])");
  await state.waitFor();
  await page.evaluate(() => scrollTo(0, 0));
  return (await state.getAttribute("data-status"))!;
}

const shoot = (page: Page) => page.locator("canvas").screenshot();

/** Replace one located passage by a wrong one before the page reads it. */
async function forge(page: Page, doc: string, name: string, forged: Passage) {
  const json: Positions = structuredClone(positions);
  json.documents[doc].passages[name] = forged;
  await page.route("**/positions.json", (route) => route.fulfill({ json }));
}

async function capture(page: Page, path: string, zoom: number) {
  const { top, bottom } = await page.locator(".page").evaluate((element) => {
    const boxes = [...element.querySelectorAll(".highlight")].map((box) => box.getBoundingClientRect());
    return { top: Math.min(...boxes.map((b) => b.top)), bottom: Math.max(...boxes.map((b) => b.bottom)) };
  });
  const box = (await page.locator("canvas").boundingBox())!;
  const margin = 30 * zoom;
  await page.screenshot({
    path,
    clip: { x: box.x + 95 * zoom, y: top - margin, width: 422 * zoom, height: bottom - top + 2 * margin },
  });
}

const plainShots = new Map<string, Promise<Buffer>>();

/** The open page twice more: without highlight, then with the passage erased. */
async function compareWithWitness(
  page: Page,
  url: string,
  doc: string,
  name: string,
  zoom: number,
  density: number,
  witnessPath: string,
  lineCount: number,
) {
  const highlighted = await shoot(page);
  // The page without highlight is the same for every passage it holds: one screenshot is enough.
  const key = [doc, positions.documents[doc].passages[name].page, zoom, density].join();
  if (!plainShots.has(key)) {
    plainShots.set(
      key,
      page.addStyleTag({ content: ".highlight { visibility: hidden }" }).then(() => shoot(page)),
    );
  }
  const plain = await plainShots.get(key)!;
  await page.route(`**/${doc}.pdf`, (route) => route.fulfill({ path: witnessPath }));
  await open(page, url, doc, name, zoom);
  return comparison.run({ plain, witness: await shoot(page), highlighted, pxPerPt: zoom * density, lineCount });
}

/** Same comparison, one line at a time, for lines so tight that their ink touches. */
async function compareByLine(
  page: Page,
  url: string,
  doc: string,
  name: string,
  zoom: number,
  density: number,
  witnessPath: string,
  lineCount: number,
) {
  const highlights = page.locator(".highlight");
  if ((await highlights.count()) !== lineCount) return { lines: [] as LineResult[], ok: false };
  const numbers = Array.from({ length: lineCount }, (_, index) => index + 1);
  const showOnly = (kept: number) =>
    highlights.evaluateAll((boxes, kept) => {
      boxes.forEach((box, index) => ((box as HTMLElement).style.visibility = index + 1 === kept ? "" : "hidden"));
    }, kept);
  const highlighted: Buffer[] = [];
  for (const number of numbers) {
    await showOnly(number);
    highlighted.push(await shoot(page));
  }
  await showOnly(0);
  const plain = await shoot(page);
  const erase = async (path: string) => {
    await page.route(`**/${doc}.pdf`, (route) => route.fulfill({ path }));
    await open(page, url, doc, name, zoom);
    return shoot(page);
  };
  const allErased = await erase(witnessPath);
  const results = [];
  for (const number of numbers) {
    const witness = await erase(witnessPath.replace(".pdf", `-line${number}.pdf`));
    const shots = { plain, witness, allErased, highlighted: highlighted[number - 1] };
    results.push(await comparison.run({ ...shots, pxPerPt: zoom * density, lineCount: 1 }));
  }
  return { lines: results.flatMap(({ lines }) => lines), ok: results.every(({ ok }) => ok) };
}

async function measure(
  context: BrowserContext,
  url: string,
  name: string,
  zoom: number,
  density: number,
  forged?: Passage,
) {
  const page = await context.newPage();
  if (forged) await forge(page, "fixture", name, forged);
  const status = await open(page, url, "fixture", name, zoom);
  const highlights = await page.locator(".highlight").count();
  if (status !== "reliable") {
    await page.close();
    return { status, highlights, lines: [] as LineResult[], ok: false };
  }
  if (!forged) await capture(page, `${CAPTURES}/${name}-zoom${zoom * 100}-dpr${density}.png`, zoom);
  const lineCount = positions.documents.fixture.passages[name].raw_text.split("\n").length;
  const witness = `${HERE}/witnesses/${name}.pdf`;
  const result = await compareWithWitness(page, url, "fixture", name, zoom, density, witness, lineCount);
  await page.close();
  return { status, highlights, ...result };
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
  const { passages } = positions.documents.fixture;
  const simple = passages.simple_sentence;
  const shift = (dx: number, dy: number): Passage => ({
    ...simple,
    rects: simple.rects.map(([x0, y0, x1, y1]): Rect => [x0 + dx, y0 + dy, x1 + dx, y1 + dy]),
  });
  const [x0, y0, x1, y1] = simple.rects[0];
  const traps: [string, string, Passage][] = [
    ["Mauvais exemplaire du texte répété", "repeated_text", passages.wrong_copy],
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
      const status = await open(page, url, "fixture", name, 1, refusal);
      const warning = await page.locator("[role=alert]").innerText();
      const highlights = await page.locator(".highlight").count();
      const image = PNG.sync.read(await shoot(page));
      const pageIsDrawn = image.data.some((value) => value < 128);
      const ok = status === "uncertain" && highlights === 0 && pageIsDrawn;
      rows.push({ refusal, name, status, highlights, pageIsDrawn, warning, ok });
      if (name === "simple_sentence") {
        await page.screenshot({ path: `${CAPTURES}/refusal-${refusal}.png` });
      }
    }
  }
  await open(page, url, "fixture", "two_lines", 1);
  await page.screenshot({ path: `${CAPTURES}/overview.png` });
  await context.close();
  return rows;
}

async function measureSentences(browser: Browser, url: string): Promise<boolean> {
  const [cases, traps, refusals] = await Promise.all([
    measureAll(browser, url),
    measureTraps(browser, url),
    checkRefusals(browser, url),
  ]);
  const name = browserName === "firefox" ? "Firefox" : "Chromium";
  const report = { browser: `${name} ${browser.version()}`, tolerance: TOLERANCE, cases, traps, refusals };
  await writeFile(`${CAPTURES}/results.json`, `${JSON.stringify(report, null, 2)}\n`);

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
  return (
    cases.every((row) => row.ok) &&
    traps.every((row) => row.refusedByPage || row.caughtByMeasure) &&
    refusals.every((row) => row.ok)
  );
}

async function measureCells(browser: Browser, url: string): Promise<boolean> {
  const tools: Tools = { here: HERE, url, positions, open, capture, forge, compareWithWitness, compareByLine };
  let passed = true;
  const documents = process.argv[3] ? [process.argv[3]] : Object.keys(positions.documents);
  for (const doc of documents) {
    const contexts = await Promise.all(
      // Each pair of zoom and density twice: the cases are shared between the two.
      [...DENSITIES, ...DENSITIES].flatMap((density) =>
        ZOOMS.map(async (zoom) => {
          // One browser each: a single one takes its screenshots one after the other.
          const own = await chromium.launch();
          const viewport = { width: 1400, height: 1300 };
          return { zoom, density, own, context: await own.newContext({ viewport, deviceScaleFactor: density }) };
        }),
      ),
    );
    const trapContext = await browser.newContext({ viewport: { width: 1400, height: 1300 } });
    const [cases, traps] = await Promise.all([
      measureDocument(tools, doc, contexts),
      measureCellTraps(tools, doc, trapContext),
    ]);
    const counts = summary(cases);
    const report = { browser: `Chromium ${browser.version()}`, tolerance: TOLERANCE, counts, cases, traps };
    await mkdir(`${HERE}/local/results`, { recursive: true });
    await writeFile(`${HERE}/local/results/${doc}.json`, `${JSON.stringify(report, null, 2)}\n`);
    // The article is not redistributed: its versioned results hold no text from it.
    const measures = doc === "fixture" ? cases : cases.map(({ wanted, shown, ...rest }) => rest);
    await writeFile(`${CAPTURES}/results-${doc}.json`, `${JSON.stringify({ ...report, cases: measures }, null, 2)}\n`);
    printCells(doc, cases, traps, counts);
    passed &&= cases.every((row) => row.verdict !== "fausse") && traps.every((row) => row.caught);
    await Promise.all(contexts.map(({ own }) => own.close()));
  }
  return passed;
}

const comparison = comparePool();
await mkdir(CAPTURES, { recursive: true });
const server = await createServer({ root: HERE, logLevel: "error", server: { port: 5199 + Math.floor(Math.random() * 500) } });
await server.listen();
const url = server.resolvedUrls!.local[0];
// Playwright drives the Firefox already installed on the machine through WebDriver BiDi.
const installedFirefox = { channel: "moz-firefox", executablePath: process.env.FIREFOX ?? "/usr/lib64/firefox/firefox" };
const browser = browserName === "firefox" ? await firefox.launch(installedFirefox) : await chromium.launch();
try {
  const passed = await (suite === "cells" ? measureCells : measureSentences)(browser, url);
  console.log(passed ? "TOUT PASSE" : "AU MOINS UN ECHEC");
  process.exitCode = passed ? 0 : 1;
} finally {
  await browser.close();
  await server.close();
  await comparison.close();
}
