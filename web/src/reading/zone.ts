import { OPS, type PDFPageProxy, Util } from "pdfjs-dist";
import type { Box, Passage } from "../api";

/**
 * Read a zone of the page again with PDF.js, the program that draws it (ADR 0001, check 3).
 *
 * The place was computed by another program when the article was imported. If the two disagree,
 * the highlight would be drawn on other words: nothing is highlighted then.
 */

type Matrix = number[];
type Glyph = { unicode: string; width: number; isSpace: boolean };
type Mark = { text: string; x: number; y: number; size: number };
type State = {
  page: Matrix;
  line: Matrix;
  x: number;
  y: number;
  startX: number;
  startY: number;
  font: string;
  size: number;
  leading: number;
  letter: number;
  word: number;
  stretch: number;
  rise: number;
};

const SAME: Matrix = [1, 0, 0, 1, 0, 0];
const START: State = {
  page: SAME,
  line: SAME,
  x: 0,
  y: 0,
  startX: 0,
  startY: 0,
  font: "",
  size: 0,
  leading: 0,
  letter: 0,
  word: 0,
  stretch: 1,
  rise: 0,
};
/** Smaller characters are exponents and notes: they stand out of the line, on purpose. */
const SMALL = 0.8;
const LIGATURES: Record<string, string> = { ﬀ: "ff", ﬁ: "fi", ﬂ: "fl", ﬃ: "ffi", ﬄ: "ffl" };

/** Only what both programs decode the same way: plain letters and digits. */
function plain(text: string): string {
  return text
    .replace(/[ﬀ-ﬄ]/g, (letter) => LIGATURES[letter])
    .normalize("NFC")
    .replace(/[^A-Za-z0-9]/g, "");
}

function unitOf(page: PDFPageProxy, font: string): Promise<number> {
  return new Promise((resolve) => {
    page.commonObjs.get(font, (found: { fontMatrix?: number[] }) =>
      resolve(found?.fontMatrix?.[0] ?? 0.001),
    );
  });
}

async function readMarks(page: PDFPageProxy): Promise<Mark[]> {
  const { fnArray, argsArray } = await page.getOperatorList();
  const units = new Map<string, number>();
  const marks: Mark[] = [];
  let now = { ...START };
  const saved: State[] = [];
  const restore = () => {
    now = saved.pop() ?? { ...START };
  };
  const newLine = (x: number, y: number) => {
    now.startX += x;
    now.startY += y;
    now.x = now.startX;
    now.y = now.startY;
  };
  const from = (line: Matrix) => {
    Object.assign(now, { line, x: 0, y: 0, startX: 0, startY: 0 });
  };

  for (let i = 0; i < fnArray.length; i++) {
    const args = argsArray[i];
    switch (fnArray[i]) {
      case OPS.save:
        saved.push({ ...now });
        break;
      case OPS.restore:
      case OPS.paintFormXObjectEnd:
        restore();
        break;
      case OPS.paintFormXObjectBegin:
        saved.push({ ...now });
        if (args[0]) now.page = Util.transform(now.page, args[0]);
        break;
      case OPS.transform:
        now.page = Util.transform(now.page, args);
        break;
      case OPS.beginText:
        from(SAME);
        break;
      case OPS.setTextMatrix:
        from(Array.from((args.length === 6 ? args : args[0]) as number[]));
        break;
      case OPS.moveText:
        newLine(args[0], args[1]);
        break;
      case OPS.setLeadingMoveText:
        now.leading = args[1];
        newLine(args[0], args[1]);
        break;
      case OPS.setLeading:
        now.leading = -args[0];
        break;
      case OPS.nextLine:
        newLine(0, now.leading);
        break;
      case OPS.setCharSpacing:
        now.letter = args[0];
        break;
      case OPS.setWordSpacing:
        now.word = args[0];
        break;
      case OPS.setHScale:
        now.stretch = args[0] / 100;
        break;
      case OPS.setTextRise:
        now.rise = args[0];
        break;
      case OPS.setFont:
        [now.font, now.size] = args;
        break;
      case OPS.setGState:
        for (const [key, value] of args[0]) if (key === "Font") [now.font, now.size] = value;
        break;
      case OPS.showText: {
        let unit = units.get(now.font);
        if (unit === undefined) {
          unit = await unitOf(page, now.font);
          units.set(now.font, unit);
        }
        const toPage = Util.transform(now.page, now.line);
        const size = Math.abs(now.size) * Math.hypot(toPage[2], toPage[3]);
        for (const glyph of args[0] as (Glyph | number | null)[]) {
          if (typeof glyph === "number") {
            now.x -= (glyph / 1000) * now.size * now.stretch;
          } else if (glyph) {
            const width = glyph.width * unit * now.size * now.stretch;
            const [x, y] = [now.x + width / 2, now.y + now.rise + 0.25 * now.size];
            marks.push({
              text: plain(glyph.unicode),
              x: toPage[0] * x + toPage[2] * y + toPage[4],
              y: toPage[1] * x + toPage[3] * y + toPage[5],
              size,
            });
            now.x += width + (now.letter + (glyph.isSpace ? now.word : 0)) * now.stretch;
          }
        }
        break;
      }
    }
  }
  return marks;
}

const known = new WeakMap<PDFPageProxy, Promise<Mark[]>>();

function marksOf(page: PDFPageProxy): Promise<Mark[]> {
  let marks = known.get(page);
  if (!marks) {
    marks = readMarks(page);
    known.set(page, marks);
  }
  return marks;
}

/** The letters of the first text that the second one does not have, each counted once. */
function without(text: string, other: string): string {
  const left = new Map<string, number>();
  for (const letter of other) left.set(letter, (left.get(letter) ?? 0) + 1);
  return Array.from(text)
    .filter((letter) => {
      const count = left.get(letter) ?? 0;
      left.set(letter, count - 1);
      return count <= 0;
    })
    .join("");
}

const letters = (marks: Mark[]) => marks.map((mark) => mark.text).join("");

/** Whether the digits drawn in a zone are those of a figure, in the same order. */
export async function isDrawnAt(page: PDFPageProxy, zone: Box, figure: string): Promise<boolean> {
  const [left, bottom, right, top] = zone;
  const drawn = (await marksOf(page))
    .filter((m) => left <= m.x && m.x <= right && bottom <= m.y && m.y <= top)
    .sort((a, b) => a.x - b.x);
  const digits = figure.replace(/\D/g, "");
  return digits !== "" && letters(drawn).replace(/\D/g, "") === digits;
}

/** Whether PDF.js draws the passage, and nothing else, where the import found it. */
export async function isInPlace(page: PDFPageProxy, passage: Passage): Promise<boolean> {
  const marks = await marksOf(page);
  const within = (mark: Mark, margin = 0) =>
    passage.rects.some(
      ([left, bottom, right, top]) =>
        left <= mark.x && mark.x <= right && bottom - margin <= mark.y && mark.y <= top + margin,
    );
  const inside = marks.filter((mark) => within(mark));
  const size = Math.max(0, ...inside.map((mark) => mark.size));
  const isSmall = (mark: Mark) => mark.size < SMALL * size;
  const wanted = plain(passage.raw);
  if (!wanted || !inside.length) return false;
  // The same digits in another order are another number.
  for (const { text, rects } of passage.numbers) {
    if (rects.length !== 1) continue;
    const [left, bottom, right, top] = rects[0];
    const drawn = marks
      .filter((m) => left <= m.x && m.x <= right && bottom <= m.y && m.y <= top)
      .sort((a, b) => a.x - b.x);
    if (plain(text).replace(/\D/g, "") !== letters(drawn).replace(/\D/g, "")) return false;
  }
  // Exponents and notes rise out of the line: one may be just outside, or come from the next line.
  const missing = without(wanted, letters(inside));
  const extra = without(letters(inside), wanted);
  const around = marks.filter((mark) => isSmall(mark) && !within(mark) && within(mark, size));
  return (
    without(missing, letters(around)) === "" &&
    without(extra, letters(inside.filter(isSmall))) === ""
  );
}
