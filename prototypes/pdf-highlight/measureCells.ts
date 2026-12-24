// PROTOTYPE, throwaway (issue #10). Verdict of each table position and exponent against the
// annotations, which were read from the page image before any extraction.
import { mkdir, readFile } from "node:fs/promises";
import type { BrowserContext, Page } from "playwright";
import type { LineResult } from "./compare.ts";
import { normalize } from "./src/normalize.ts";
import type { Passage, Positions, Rect } from "./src/positions.ts";

type Annotation = {
  table: {
    groups: { name: string; columns: string[] }[];
    rows: { label: string; cells: (string | null | { merged: string })[] }[];
  };
  passages: Record<string, { raw_text: string; restored_text?: string; expected: "reliable" | "uncertain" }>;
};
type Content = { text: string; row: string; column: string; group: string };
type Kind = "value" | "empty" | "merged" | "passage" | "footnote";
type Case = { id: string; kind: Kind; wanted: Content; lineCount: number };
type Verdict = "exacte" | "incertaine" | "fausse";
type Configuration = { zoom: number; density: number; context: BrowserContext };
type Run = { zoom: number; density: number; status: string; highlights: number; verdict: Verdict; lines: LineResult[] };
type Row = { id: string; kind: Kind; verdict: Verdict; warning: string; wanted: Content; shown: Content; runs: Run[] };

type Compare = (
  page: Page,
  url: string,
  doc: string,
  name: string,
  zoom: number,
  density: number,
  witnessPath: string,
  lineCount: number,
) => Promise<{ lines: LineResult[]; ok: boolean }>;

export type Tools = {
  here: string;
  url: string;
  positions: Positions;
  open: (page: Page, url: string, doc: string, name: string, zoom: number) => Promise<string>;
  capture: (page: Page, path: string, zoom: number) => Promise<void>;
  forge: (page: Page, doc: string, name: string, forged: Passage) => Promise<void>;
  compareWithWitness: Compare;
  compareByLine: Compare;
};

const PAGES_PER_BROWSER = 2;

// The spaces around these signs are typographic blanks: README.md, fixed before measuring.
const comparable = (text: string) => normalize(text).replace(/ ?([·×]) ?/g, "$1");
const same = (a: Content, b: Content) =>
  (["text", "row", "column", "group"] as const).every((key) => comparable(a[key]) === comparable(b[key]));

async function readCases(here: string, doc: string): Promise<Case[]> {
  const folder = doc === "fixture" ? "annotations" : "local/annotations";
  const { table, passages }: Annotation = JSON.parse(await readFile(`${here}/${folder}/${doc}.json`, "utf8"));
  const columns = table.groups.flatMap((group) => group.columns.map((column) => ({ column, group: group.name })));
  const cells = table.rows.flatMap((row, r) =>
    row.cells.map((cell, c): Case => {
      const merged = cell !== null && typeof cell === "object";
      const text = merged ? cell.merged : (cell ?? "");
      return {
        id: `r${r + 1}c${merged ? `${c + 1}-${c + 2}` : c + 1}`,
        kind: merged ? "merged" : cell === null ? "empty" : "value",
        wanted: { text, row: row.label, ...columns[c] },
        lineCount: 1,
      };
    }),
  );
  const others = Object.entries(passages).map(
    ([id, { raw_text, restored_text, expected }]): Case => ({
      id,
      kind: expected === "uncertain" ? "footnote" : "passage",
      wanted: { text: restored_text ?? raw_text, row: "", column: "", group: "" },
      lineCount: raw_text.split("\n").length,
    }),
  );
  return [...cells, ...others];
}

async function readShown(page: Page): Promise<Content> {
  const read = async (name: string) => {
    const field = page.locator(`[data-field=${name}]`);
    return (await field.count()) ? ((await field.textContent()) ?? "") : "";
  };
  return {
    text: await read("restored"),
    row: await read("row"),
    column: await read("column"),
    group: await read("group"),
  };
}

function judge(kind: Kind, status: string, highlights: number, content: boolean, geometry: boolean): Verdict {
  if (status === "uncertain") return highlights === 0 ? "incertaine" : "fausse";
  if (status === "empty") return kind === "empty" && highlights === 0 ? "exacte" : "fausse";
  const canBeReliable = kind === "value" || kind === "passage";
  return canBeReliable && content && geometry ? "exacte" : "fausse";
}

async function measureCase(tools: Tools, doc: string, item: Case, configuration: Configuration) {
  const { here, url } = tools;
  const { zoom, density, context } = configuration;
  const page = await context.newPage();
  const status = await tools.open(page, url, doc, item.id, zoom);
  const highlights = await page.locator(".highlight").count();
  const shown = await readShown(page);
  const alert = page.locator("[role=alert] p");
  const warning = (await alert.count()) ? await alert.first().innerText() : "";
  const file = `${item.id}-zoom${zoom * 100}-dpr${density}.png`;
  const path = `${here}/local/captures/${doc}/${file}`;
  let result = { lines: [] as LineResult[], ok: false };
  if (status === "reliable") {
    await tools.capture(page, path, zoom);
    if (item.kind === "value" || item.kind === "passage") {
      const witness = `${here}/local/witnesses/${doc}/${item.id}.pdf`;
      const compare = item.lineCount > 1 ? tools.compareByLine : tools.compareWithWitness;
      result = await compare(page, url, doc, item.id, zoom, density, witness, item.lineCount);
    }
  } else if (zoom === 1) await page.screenshot({ path });
  await page.close();
  const verdict = judge(item.kind, status, highlights, same(shown, item.wanted), result.ok);
  return { shown, warning, run: { zoom, density, status, highlights, verdict, lines: result.lines } };
}

export async function measureDocument(tools: Tools, doc: string, configurations: Configuration[]): Promise<Row[]> {
  await mkdir(`${tools.here}/local/captures/${doc}`, { recursive: true });
  const cases = await readCases(tools.here, doc);
  const located = tools.positions.documents[doc].passages;
  const isCell = (id: string) => /^r\d+c/.test(id);
  const invented = Object.keys(located).filter((id) => isCell(id) && !cases.some((item) => item.id === id));
  if (invented.length) console.log("Positions absentes de l'annotation :", invented.join(", "));

  // A position that extraction does not report under the annotated columns is a failure, with no run.
  const pairs = [...new Set(configurations.map(({ zoom, density }) => `${zoom} ${density}`))];
  const perConfiguration = await Promise.all(
    pairs.map(async (pair) => {
      const rows: (Awaited<ReturnType<typeof measureCase>> | null)[] = cases.map(() => null);
      // Sentences first: they take the longest.
      const queue = [...cases.entries()].filter(([, { id }]) => located[id]).reverse();
      const browsers = configurations.filter(({ zoom, density }) => `${zoom} ${density}` === pair);
      const work = async (configuration: Configuration) => {
        for (let next = queue.shift(); next; next = queue.shift()) {
          rows[next[0]] = await measureCase(tools, doc, next[1], configuration);
        }
      };
      const workers = Array.from({ length: PAGES_PER_BROWSER }, () => browsers).flat();
      await Promise.all(workers.map(work));
      return rows;
    }),
  );
  return cases.map((item, index): Row => {
    const found = perConfiguration.map((rows) => rows[index]).filter((row) => row !== null);
    const runs = found.map(({ run }) => run);
    const has = (verdict: Verdict) => runs.some((run) => run.verdict === verdict);
    const verdict = !runs.length || has("fausse") ? "fausse" : has("incertaine") ? "incertaine" : "exacte";
    const nothing = { text: "", row: "", column: "", group: "" };
    return {
      id: item.id,
      kind: item.kind,
      verdict,
      warning: found[0]?.warning ?? "Position non rendue par l'extraction",
      wanted: item.wanted,
      shown: found[0]?.shown ?? nothing,
      runs,
    };
  });
}

/** Wrong cells on purpose: the page must refuse each one, or the verdict must be "fausse". */
export async function measureCellTraps(tools: Tools, doc: string, context: BrowserContext) {
  const { passages } = tools.positions.documents[doc];
  // The target, the same column one row above, and the same subheading under the other group.
  const [targetId, aboveId, otherId] = doc === "fixture" ? ["r4c1", "r3c1", "r4c3"] : ["r10c1", "r9c1", "r8c3"];
  const [target, above, other] = [passages[targetId], passages[aboveId], passages[otherId]];
  if (!target.cell || !above.cell || !other.cell) throw new Error("Traps need three located cells");
  const { cell } = target;
  const shift = (dx: number, dy: number): Rect[] =>
    target.rects.map(([x0, y0, x1, y1]) => [x0 + dx, y0 + dy, x1 + dx, y1 + dy]);
  const [x0, y0, x1, y1] = target.rects[0];
  const traps: [string, Passage][] = [
    ["Zone de la ligne du dessus, texte de la bonne cellule", { ...target, rects: above.rects }],
    ["Valeur de la ligne du dessus, intitulé de la bonne ligne", { ...above, cell }],
    ["Zone d'intitulé prise sur la ligne du dessus", { ...target, cell: { ...cell, row: { ...cell.row!, rects: above.cell.row!.rects } } }],
    ["Bonne valeur, autre colonne EN-DE", { ...target, cell: { ...cell, column: other.cell.column } }],
    ["Bonne valeur, autre groupe et son filet", { ...target, cell: { ...cell, group: other.cell.group, group_rule: other.cell.group_rule } }],
    ["Bonne valeur, autre colonne EN-DE et son groupe", { ...target, cell: { ...other.cell, row: cell.row } }],
    ["Zone décalée de 3 pt à droite", { ...target, rects: shift(3, 0) }],
    ["Zone décalée de 3 pt vers le haut", { ...target, rects: shift(0, 3) }],
    ["Zone décalée de 3 pt vers le bas", { ...target, rects: shift(0, -3) }],
    ["Zone trop courte de 3 pt", { ...target, rects: [[x0, y0, x1 - 3, y1]] }],
  ];
  const item = (await readCases(tools.here, doc)).find(({ id }) => id === targetId)!;
  const run = async ([label, forged]: [string, Passage]) => {
    const page = await context.newPage();
    await tools.forge(page, doc, targetId, forged);
    const status = await tools.open(page, tools.url, doc, targetId, 1);
    let verdict: Verdict = "incertaine";
    if (status !== "uncertain") {
      const shown = await readShown(page);
      const witness = `${tools.here}/local/witnesses/${doc}/${targetId}.pdf`;
      const { ok } = await tools.compareWithWitness(page, tools.url, doc, targetId, 1, 1, witness, 1);
      verdict = judge("value", status, 1, same(shown, item.wanted), ok);
    }
    await page.close();
    return { label, refusedByPage: status === "uncertain", caught: verdict !== "exacte" };
  };
  return Promise.all(traps.map(run));
}

export function summary(rows: Row[]) {
  const count = (kinds: Kind[]) => {
    const kept = rows.filter((row) => kinds.includes(row.kind));
    const of = (verdict: Verdict) => kept.filter((row) => row.verdict === verdict).length;
    return { total: kept.length, exactes: of("exacte"), incertaines: of("incertaine"), fausses: of("fausse") };
  };
  return {
    cellules: count(["value", "empty", "merged"]),
    valeurs: count(["value"]),
    casesVides: count(["empty"]),
    fusionnees: count(["merged"]),
    passages: count(["passage"]),
    appelsDeNote: count(["footnote"]),
  };
}

export function printCells(doc: string, rows: Row[], traps: object[], counts: object) {
  console.log(`\n=== ${doc}`);
  for (const row of rows) {
    const gaps = row.runs.flatMap(({ zoom, density, lines }) =>
      lines.map((l) => [l.left, l.right, l.top, l.bottom].map((px) => (px / zoom / density).toFixed(2)).join("/") + ` f${l.foreignInk}`),
    );
    const { text, row: label, column, group } = row.shown;
    console.log(row.verdict.padEnd(10), row.id.padEnd(12), [text, label, group, column].filter(Boolean).join(" | "), row.warning);
    if (gaps.length) console.log("           ", gaps.join("  "));
  }
  console.table(traps);
  console.table(counts);
}
