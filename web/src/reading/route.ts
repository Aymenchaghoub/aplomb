/**
 * The way of the thread on the page, in the coordinates of the page on screen.
 *
 * It comes down beside the figure, never on it. If it had to cross text, it comes down in the
 * margin, or between two columns, and a horizontal line joins it to the figure.
 */

export type Zone = { left: number; top: number; right: number; bottom: number };
export type Point = [number, number];
export type Route = {
  points: Point[];
  /** Where the plumb hangs. */
  plumb: Point;
  /** False if no free way leads to the figure: the thread then stops in the margin, facing it. */
  touches: boolean;
};

/** Half of the plumb, and a little air. */
const HALF = 9;
const BELOW = 6;
const STEP = 0.5;
/** Farther than that, the line would no longer be read as belonging to the figure. */
const FARTHEST = 160;

const crosses = (zones: Zone[], left: number, right: number, top: number, bottom: number) =>
  zones.filter((z) => z.left < right && left < z.right && z.top < bottom && top < z.bottom);

export function route(text: Zone[], figure: Zone, isTopInView: boolean): Route {
  const middle = (figure.top + figure.bottom) / 2;
  const beside = figure.left - HALF - 2;
  if (isTopInView && !crosses(text, beside - HALF, beside + HALF, 0, figure.bottom).length)
    return {
      points: [
        [beside, 0],
        [beside, middle],
      ],
      plumb: [beside, middle],
      touches: true,
    };

  // Text that turns along the margin, such as the mark of arXiv, does not move the margin.
  const near = crosses(text, 0, figure.left, figure.top - FARTHEST, figure.bottom + BELOW);
  const margin = Math.min(figure.left, ...near.map((zone) => zone.left)) - HALF - 5;

  // A line just under the figure, where nothing is printed.
  for (let y = figure.bottom + 1; y <= figure.bottom + BELOW; y += STEP) {
    const blocking = crosses(text, margin, figure.right, y - 0.5, y + 0.5);
    if (!blocking.length)
      return {
        points: [
          [margin, 0],
          [margin, y],
          [figure.right, y],
        ],
        plumb: [margin, y],
        touches: true,
      };
    // Another column is in the way: come down between the two columns.
    const gap = Math.max(...blocking.map((zone) => zone.right)) + HALF + 1;
    if (gap + HALF > figure.left) continue;
    if (crosses(text, gap, figure.right, y - 0.5, y + 0.5).length) continue;
    for (let across = y - STEP; across > y - FARTHEST; across -= 1) {
      if (crosses(text, margin, gap, across - 1, across + 1).length) continue;
      if (crosses(text, gap - HALF, gap + HALF, across, y).length) break;
      return {
        points: [
          [margin, 0],
          [margin, across],
          [gap, across],
          [gap, y],
          [figure.right, y],
        ],
        plumb: [gap, y],
        touches: true,
      };
    }
  }
  return {
    points: [
      [margin, 0],
      [margin, middle],
    ],
    plumb: [margin, middle],
    touches: false,
  };
}

/** Without a figure to join, the thread ends at the edge of the passage: nothing is underlined. */
export function routeToPassage(text: Zone[], firstLine: Zone): Route {
  const edge = { ...firstLine, left: firstLine.left - 1, right: firstLine.left - 1 };
  return route(text, edge, false);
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
