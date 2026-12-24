// PROTOTYPE, throwaway. Read the text of a zone with PDF.js only, glyph by glyph.
//
// getTextContent gives whole lines without the place of each letter, and the text layer places
// letters with a substitute font. The operator list gives the exact advance of each glyph, the
// same way PDF.js draws it. Spaces and line ends come from getTextContent.
import { OPS, Util, type PDFPageProxy } from "pdfjs-dist";

export type Rect = [number, number, number, number];

type Glyph = { unicode: string; width: number; isSpace: boolean };
// `x` is the middle of the glyph and `y` its baseline, both in PDF coordinates.
type Char = { text: string; x: number; y: number };

const IDENTITY = [1, 0, 0, 1, 0, 0];

async function readGlyphs(page: PDFPageProxy): Promise<Char[]> {
  const { fnArray, argsArray } = await page.getOperatorList();
  const chars: Char[] = [];
  const initial = {
    ctm: IDENTITY,
    text: IDENTITY,
    x: 0,
    y: 0,
    lineX: 0,
    lineY: 0,
    leading: 0,
    size: 0,
    unit: 0.001,
    charSpacing: 0,
    wordSpacing: 0,
    hScale: 1,
    rise: 0,
  };
  let state = { ...initial };
  const stack: (typeof initial)[] = [];
  const move = (x: number, y: number) => {
    state.x = state.lineX += x;
    state.y = state.lineY += y;
  };

  fnArray.forEach((fn, index) => {
    const args = argsArray[index];
    if (fn === OPS.save) stack.push({ ...state });
    else if (fn === OPS.restore) state = stack.pop() ?? { ...initial };
    else if (fn === OPS.transform) state.ctm = Util.transform(state.ctm, args);
    else if (fn === OPS.beginText) {
      Object.assign(state, { text: IDENTITY, x: 0, y: 0, lineX: 0, lineY: 0 });
    } else if (fn === OPS.setTextMatrix) {
      Object.assign(state, { text: args[0], x: 0, y: 0, lineX: 0, lineY: 0 });
    } else if (fn === OPS.moveText) move(args[0], args[1]);
    else if (fn === OPS.setLeadingMoveText) {
      state.leading = args[1];
      move(args[0], args[1]);
    } else if (fn === OPS.setLeading) state.leading = -args[0];
    else if (fn === OPS.nextLine) move(0, state.leading);
    else if (fn === OPS.setCharSpacing) state.charSpacing = args[0];
    else if (fn === OPS.setWordSpacing) state.wordSpacing = args[0];
    else if (fn === OPS.setHScale) state.hScale = args[0] / 100;
    else if (fn === OPS.setTextRise) state.rise = args[0];
    else if (fn === OPS.setFont) {
      state.size = args[1];
      state.unit = page.commonObjs.get(args[0]).fontMatrix?.[0] ?? 0.001;
    } else if (fn === OPS.showText) {
      const toPage = Util.transform(state.ctm, state.text);
      for (const glyph of args[0] as (Glyph | number)[]) {
        if (typeof glyph === "number") {
          state.x -= (glyph / 1000) * state.size * state.hScale;
          continue;
        }
        const width = glyph.width * state.unit * state.size * state.hScale;
        const point = [state.x + width / 2, state.y + state.rise];
        Util.applyTransform(point, toPage);
        chars.push({ text: glyph.unicode, x: point[0], y: point[1] });
        const spacing = state.charSpacing + (glyph.isSpace ? state.wordSpacing : 0);
        state.x += width + spacing * state.hScale;
      }
    }
  });
  return chars;
}

export async function readZone(page: PDFPageProxy, rects: Rect[]): Promise<string> {
  const glyphs = await readGlyphs(page);
  const { items } = await page.getTextContent({ disableNormalization: true });
  const flow = items.map((item) => ("str" in item ? item.str + (item.hasEOL ? "\n" : "") : ""));
  const isInside = ({ x, y }: Char) =>
    rects.some(([x0, y0, x1, y1]) => x0 < x && x < x1 && y0 < y && y < y1);

  // Both lists follow the content stream: walk them together to give each glyph its separators.
  const text = flow.join("");
  let read = "";
  let separator = "";
  let cursor = 0;
  for (const glyph of glyphs) {
    if (!glyph.text.trim()) continue;
    while (/\s/.test(text[cursor] ?? "")) separator += text[cursor++];
    if (!text.startsWith(glyph.text, cursor)) {
      throw new Error(`Lecture PDF.js incohérente près de « ${text.slice(cursor, cursor + 20)} »`);
    }
    cursor += glyph.text.length;
    if (isInside(glyph)) {
      read += (read && separator) + glyph.text;
      separator = "";
    } else if (!read) separator = "";
  }
  return read;
}
