import { expect, test } from "@playwright/test";
import { draw, type Route, routeToCell, routeToLine, type Zone } from "../../src/reading/route";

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

test("to a line of a paragraph, it hangs in the margin and underlines nothing", () => {
  const text = lines(100, 500, 100, 12);
  const way = routeToLine(text, { left: 100, right: 500, top: 161, bottom: 172 });
  expect(crossed(way, text)).toEqual([]);
  expect(way.points).toHaveLength(2);
  expect(way.plumb).toEqual([86, 166.5]);
});

test("with nothing above and beside the figure, it comes straight down", () => {
  const text = [line(100, 200, 90), line(300, 322, 90)];
  const way = routeToCell(text, text[1]);
  expect(way.points).toHaveLength(2);
  expect(way.plumb[0]).toBeLessThan(300);
  expect(way.plumb[0]).toBeGreaterThan(200);
});

test("what is seen of the page before is not crossed either", () => {
  const before = lines(100, 500, -60, 3);
  const text = [...before, line(100, 200, 90), line(300, 322, 90)];
  const way = routeToCell(text, line(300, 322, 90), -80);
  expect(crossed(way, text)).toEqual([]);
  expect(way.points[0][1]).toBe(-80);
  expect(way.plumb[0]).toBeLessThan(100);
});

test("in a full table, it hangs in the margin and a line joins it to the figure", () => {
  const row = [line(100, 180, 200), line(220, 244, 200), line(262, 286, 200)];
  const text = [...lines(100, 300, 100, 5), ...row, ...lines(100, 300, 216, 4, 16)];
  const [, first, second] = row;
  for (const figure of [first, second]) {
    const way = routeToCell(text, figure);
    expect(crossed(way, text)).toEqual([]);
    expect(way.plumb[0]).toBeLessThan(100);
    // Two neighbouring figures do not get the same end.
    expect(way.points.at(-1)).toEqual([figure.right, way.plumb[1]]);
  }
});

test("when the line would run over the text, there is none", () => {
  const wall = [{ left: 60, right: 280, top: 40, bottom: 700 }, ...lines(284, 530, 100, 30, 11)];
  const way = routeToCell(wall, { left: 400, right: 420, top: 201, bottom: 212 });
  expect(way.points).toHaveLength(2);
  expect(crossed(way, wall)).toEqual([]);
  expect(way.plumb[0]).toBeLessThan(60);
});

test("in the right column, it hangs between the columns", () => {
  const left = [...lines(60, 280, 100, 4), ...lines(60, 280, 170, 12)];
  const right = lines(306, 530, 105, 16);
  const title = line(60, 530, 60);
  const figure = { left: 400, right: 420, top: 236, bottom: 247 };
  for (const text of [
    [...left, ...right],
    [title, ...left, ...right], // it cannot come straight down any more
  ]) {
    const way = routeToCell(text, figure);
    expect(crossed(way, text)).toEqual([]);
    expect(way.plumb[0]).toBeGreaterThan(280);
    expect(way.plumb[0]).toBeLessThan(306);
  }

  // To a paragraph it is always straight: between the columns, or on the other side.
  const text = [title, ...left, ...right];
  const own = { left: 306, right: 530, top: 236, bottom: 247 };
  const scrolled = routeToLine(text, own, 70);
  expect(scrolled.plumb).toEqual([292, 241.5]);
  const whole = routeToLine(text, own, 0);
  expect(whole.points).toHaveLength(2);
  expect(whole.plumb[0]).toBeGreaterThan(530);
  expect(crossed(whole, text)).toEqual([]);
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
