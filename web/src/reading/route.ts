/**
 * The way of the thread on the page, in the coordinates of the page on screen.
 *
 * It hangs from the ruler above the page, and never runs over something printed. To a figure of a
 * table, it comes down beside it, or in the margin with a line that joins it to the figure. To a
 * line of a paragraph, it comes straight down in the margin, at its height, without any line.
 */

export type Zone = { left: number; top: number; right: number; bottom: number };
export type Point = [number, number];
export type Route = {
  points: Point[];
  /** Where the plumb hangs. */
  plumb: Point;
};

/** Half of the plumb, and a little air. */
const HALF = 9;
const BELOW = 6;
const STEP = 0.5;
/** Farther than that, the line would no longer be read as belonging to the figure. */
const FARTHEST = 160;

const crosses = (zones: Zone[], left: number, right: number, top: number, bottom: number) =>
  zones.filter((z) => z.left < right && left < z.right && z.top < bottom && top < z.bottom);

const isFree = (text: Zone[], x: number, half: number, top: number, bottom: number) =>
  !crosses(text, x - half, x + half, top, bottom).length;

/** The margin of the page: nothing is printed on its left, from the ruler down to the figure. */
const marginOf = (text: Zone[], figure: Zone, from: number) =>
  Math.min(
    figure.left,
    ...crosses(text, 0, figure.left, from, figure.bottom + BELOW).map((zone) => zone.left),
  ) -
  HALF -
  5;

/** Straight down to this point, or along the margin and across between two lines. */
function descend(
  text: Zone[],
  [x, y]: Point,
  half: number,
  margin: number,
  from: number,
): Point[] | null {
  if (isFree(text, x, half, from, y))
    return [
      [x, from],
      [x, y],
    ];
  for (let across = y - STEP; across > y - FARTHEST; across -= 1) {
    if (!isFree(text, x, half, across, y)) return null;
    if (crosses(text, margin, x, across - 1, across + 1).length) continue;
    return [
      [margin, from],
      [margin, across],
      [x, across],
      [x, y],
    ];
  }
  return null;
}

/** To a figure of a table. « from » is where the thread appears, at the page top or above it. */
export function routeToCell(text: Zone[], figure: Zone, from = 0): Route {
  const middle = (figure.top + figure.bottom) / 2;
  const beside = figure.left - HALF - 2;
  if (isFree(text, beside, HALF, from, figure.bottom))
    return {
      points: [
        [beside, from],
        [beside, middle],
      ],
      plumb: [beside, middle],
    };

  const margin = marginOf(text, figure, from);
  // A line just under the figure, where nothing is printed.
  for (let y = figure.bottom + 1; y <= figure.bottom + BELOW; y += STEP) {
    const blocking = crosses(text, margin, figure.right, y - 0.5, y + 0.5);
    // Another column may be in the way: come down between the two columns.
    const x = blocking.length ? Math.max(...blocking.map((z) => z.right)) + HALF + 1 : margin;
    if (blocking.length && x + HALF > figure.left) continue;
    const way = descend(text, [x, y], blocking.length ? HALF : 0, margin, from);
    if (way) return { points: [...way, [figure.right, y]], plumb: [x, y] };
  }
  return {
    points: [
      [margin, from],
      [margin, middle],
    ],
    plumb: [margin, middle],
  };
}

/**
 * To a line of a paragraph, as wide as its column. « from » is the top of the view: what is
 * hidden above it is not crossed. The thread is straight, beside its own column when it can be.
 */
export function routeToLine(text: Zone[], line: Zone, from = 0): Route {
  const middle = (line.top + line.bottom) / 2;
  const beside = [
    [line.left - HALF - 5, HALF],
    [line.left - 10, 5], // the space between two columns may be narrow
    [line.right + HALF + 5, HALF],
  ].find(([x, half]) => isFree(text, x, half, from, line.bottom));
  const x = beside ? beside[0] : marginOf(text, line, from);
  return {
    points: [
      [x, from],
      [x, middle],
    ],
    plumb: [x, middle],
  };
}

/** A path with rounded corners. */
export function draw(points: Point[], radius = 8): string {
  const [first, ...rest] = points;
  let path = `M${first[0]} ${first[1]}`;
  rest.forEach(([x, y], i) => {
    const next = rest[i + 1];
    if (!next) {
      path += `L${x} ${y}`;
      return;
    }
    const [fromX, fromY] = i ? rest[i - 1] : first;
    const before = Math.hypot(x - fromX, y - fromY);
    const after = Math.hypot(next[0] - x, next[1] - y);
    const r = Math.min(radius, before / 2, after / 2);
    if (!r) return;
    const towards = (toX: number, toY: number, length: number) =>
      `${x + ((toX - x) * r) / length} ${y + ((toY - y) * r) / length}`;
    path += `L${towards(fromX, fromY, before)}Q${x} ${y} ${towards(next[0], next[1], after)}`;
  });
  return path;
}
