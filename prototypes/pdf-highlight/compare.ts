// PROTOTYPE, throwaway. Compare three screenshots of the same page, in worker threads.
import { availableParallelism } from "node:os";
import { isMainThread, parentPort, Worker } from "node:worker_threads";
import { PNG } from "pngjs";

type Shots = {
  /** Whole passage erased. Only needed when `witness` erases one of its lines. */
  allErased?: Uint8Array;
  plain: Uint8Array; witness: Uint8Array; highlighted: Uint8Array; pxPerPt: number; lineCount: number };
export type Comparison = { lines: LineResult[]; ok: boolean };

const INK = 64; // out of 255, on the darkest channel: subpixel antialiasing colours the edges
const HIGHLIGHT_COLOUR = [0xbf, 0xe3, 0xda];
export const TOLERANCE = { outsidePx: 1, foreignInk: 0, sidePt: 1, verticalPt: 3, roundingPx: 1 };

type Extent = { left: number; top: number; right: number; bottom: number };
export type LineResult = { left: number; right: number; top: number; bottom: number; foreignInk: number; ok: boolean };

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
function compare(shots: Shots) {
  const { pxPerPt, lineCount } = shots;
  const [plain, witness, highlighted] = [shots.plain, shots.witness, shots.highlighted].map((png) =>
    PNG.sync.read(Buffer.from(png)),
  );
  const { width, height } = plain;
  const [before, after, erased] = [plain.data, highlighted.data, witness.data];
  const plainInk = new Uint8Array(width * height);
  const witnessInk = new Uint8Array(width * height);
  let foreignMask = witnessInk;
  const fillMask = new Uint8Array(width * height);
  // Erasing text can only lighten a pixel. A glyph that moved would darken some. No margin.
  let darker = 0;
  for (let index = 0, at = 0; index < width * height; index++, at += 4) {
    let isDarker = false;
    let changed = false;
    // The fill multiplies what lies under it, so antialiased edges count too. A short number can
    // leave no plain background pixel on a whole row.
    let multiplied = true;
    for (let c = 0; c < 3; c++) {
      const value = before[at + c];
      if (255 - value >= INK) plainInk[index] = 1;
      if (255 - erased[at + c] >= INK) witnessInk[index] = 1;
      if (erased[at + c] < value) isDarker = true;
      if (after[at + c] !== value) changed = true;
      if (Math.abs(after[at + c] - (HIGHLIGHT_COLOUR[c] * value) / 255) > 2) multiplied = false;
    }
    if (isDarker) darker++;
    if (changed && multiplied) fillMask[index] = 1;
  }
  if (shots.allErased) {
    // Another line of the same passage is not foreign ink.
    const erasedAll = PNG.sync.read(Buffer.from(shots.allErased)).data;
    foreignMask = new Uint8Array(width * height);
    for (let index = 0; index < width * height; index++) {
      if ([0, 1, 2].some((c) => 255 - erasedAll[index * 4 + c] >= INK)) foreignMask[index] = 1;
    }
  }
  if (darker) throw new Error(`Witness rejected: ${darker} darker pixels`);
  const isPassage = (index: number) => plainInk[index] === 1 && witnessInk[index] === 0;
  const isFill = (index: number) => fillMask[index] === 1;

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
        foreignInk += foreignMask[index];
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

if (!isMainThread) {
  parentPort!.on("message", (shots: Shots) => {
    try {
      parentPort!.postMessage({ result: compare(shots) });
    } catch (error) {
      parentPort!.postMessage({ error: String(error) });
    }
  });
}

export function comparePool() {
  const size = Math.min(4, availableParallelism());
  const idle = Array.from({ length: size }, () => new Worker(new URL(import.meta.url)));
  const all = [...idle];
  const waiting: ((worker: Worker) => void)[] = [];
  return {
    async run(shots: Shots): Promise<Comparison> {
      const worker = idle.pop() ?? (await new Promise<Worker>((resolve) => waiting.push(resolve)));
      const answer = await new Promise<{ result: Comparison; error?: string }>((resolve, reject) => {
        worker.once("message", resolve);
        worker.once("error", reject);
        worker.postMessage(shots);
      });
      worker.removeAllListeners("error");
      const next = waiting.shift();
      if (next) next(worker);
      else idle.push(worker);
      if (answer.error) throw new Error(answer.error);
      return answer.result;
    },
    close: () => Promise.all(all.map((worker) => worker.terminate())),
  };
}
