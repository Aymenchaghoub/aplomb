import { expect, test } from "@playwright/test";
import { draw, type Route, route, type Zone } from "../../src/reading/route";

/** A line of text, given by its left, its right and its baseline. */
const line = (left: number, right: number, base: number): Zone => ({
  left,
  right,
  top: base - 9,
  bottom: base + 2,
});
const lines = (left: number, right: number, first: number, count: number, step = 14) =>
  Array.from({ length: count }, (_, i) => line(left, right, first + i * step));

/** Whether a stretch of the thread runs over something printed. */
function crossed({ points }: Route, text: Zone[]): Zone[] {
  return text.filter((zone) =>
    points.slice(1).some(([x, y], i) => {
      const [fromX, fromY] = points[i];
      return (
        zone.left < Math.max(x, fromX) + 0.5 &&
        Math.min(x, fromX) - 0.5 < zone.right &&
        zone.top < Math.max(y, fromY) + 0.4 &&
        Math.min(y, fromY) - 0.4 < zone.bottom
      );
    }),
  );
}

test("in a paragraph, the thread comes down in the margin and runs under the line", () => {
  const text = lines(100, 500, 100, 12);
  const figure = { left: 300, right: 322, top: 161, bottom: 172 };
  const way = route(text, figure, true);
  expect(crossed(way, text)).toEqual([]);
  expect(way.touches).toBe(true);
  expect(way.plumb[0]).toBeLessThan(100);
  expect(way.points.at(-1)).toEqual([322, way.plumb[1]]);
  expect(way.plumb[1]).toBeGreaterThan(figure.bottom);
});

test("with nothing above and beside the figure, it comes straight down", () => {
  const figure = line(300, 322, 90);
  const way = route([line(100, 200, 90), line(300, 322, 90)], figure, true);
  expect(way.points).toHaveLength(2);
  expect(way.plumb[0]).toBeLessThan(300);
  expect(way.plumb[0]).toBeGreaterThan(200);
  // The top of the page is out of the view: coming from there would run over the page.
  expect(route([line(100, 200, 90)], figure, false).points).toHaveLength(3);
});

test("in the right column, it comes down between the columns", () => {
  const left = [...lines(60, 280, 100, 4), ...lines(60, 280, 170, 12)];
  const right = lines(306, 530, 105, 16);
  const figure = { left: 400, right: 420, top: 236, bottom: 247 };
  const way = route([...left, ...right], figure, false);
  expect(way.touches).toBe(true);
  expect(crossed(way, [...left, ...right])).toEqual([]);
  expect(way.plumb[0]).toBeGreaterThan(280);
  expect(way.plumb[0]).toBeLessThan(306);
});

test("without any free way, it stops in the margin instead of crossing the text", () => {
  const wall = [{ left: 60, right: 280, top: 40, bottom: 700 }, ...lines(284, 530, 100, 30, 11)];
  const figure = { left: 400, right: 420, top: 201, bottom: 212 };
  const way = route(wall, figure, false);
  expect(way.touches).toBe(false);
  expect(crossed(way, wall)).toEqual([]);
  expect(way.plumb[0]).toBeLessThan(60);
});

test("two neighbouring figures of a table do not get the same end", () => {
  const row = [line(100, 180, 200), line(220, 244, 200), line(262, 286, 200)];
  const text = [...lines(100, 300, 100, 5), ...row, ...lines(100, 300, 216, 4, 16)];
  const [, first, second] = row;
  const [one, two] = [route(text, first, false), route(text, second, false)];
  expect(one.points.at(-1)?.[0]).toBe(first.right);
  expect(two.points.at(-1)?.[0]).toBe(second.right);
  expect(crossed(one, text)).toEqual([]);
  expect(crossed(two, text)).toEqual([]);
});

test("a path goes through its ends", () => {
  expect(
    draw([
      [0, 0],
      [0, 40],
      [50, 40],
    ]),
  ).toBe("M0 0L0 32Q0 40 8 40L50 40");
  expect(
    draw([
      [0, 0],
      [0, 0],
      [50, 0],
    ]),
  ).toBe("M0 0L50 0");
});
