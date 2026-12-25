import type { PDFPageProxy } from "pdfjs-dist";
import { type RefObject, useEffect, useId, useState } from "react";
import { draw, type Point, routeToCell, routeToLine, type Zone } from "./route";

type Item = { str: string; width: number; transform: number[] };

const known = new WeakMap<PDFPageProxy, Promise<Item[]>>();

/** What is printed on the page, line by line, in the coordinates of the PDF. */
function printed(page: PDFPageProxy): Promise<Item[]> {
  let items = known.get(page);
  if (!items) {
    items = page
      .getTextContent()
      .then((found) =>
        found.items.filter(
          (item): item is Item & typeof item => "str" in item && !!item.str.trim(),
        ),
      );
    known.set(page, items);
  }
  return items;
}

function zonesOf(items: Item[], page: PDFPageProxy, scale: number): Zone[] {
  const view = page.getViewport({ scale });
  return items
    .filter(({ transform }) => Math.abs(transform[1]) < 0.01) // a mark printed along the margin
    .map(({ transform: [, , , height, x, y], width }) => {
      const [left, top] = view.convertToViewportPoint(x, y + 0.72 * height);
      const [right, bottom] = view.convertToViewportPoint(x + width, y - 0.16 * height);
      return { left, top, right, bottom };
    });
}

/** What is printed: on the page of the figure, and on the page before, which may be seen above. */
type Printed = { here: Zone[]; before: Zone[] };
type Shape = { path: string; plumb: Point; carriage: Point };

const clamp = (value: number, low: number, high: number) => Math.min(Math.max(value, low), high);
const shift = (zone: Zone, x: number, y: number): Zone => ({
  left: zone.left + x,
  top: zone.top + y,
  right: zone.right + x,
  bottom: zone.bottom + y,
});

/**
 * Everything is measured on screen: scrolling, zooming or resizing gives a new shape. Null when
 * the figure or the place of the plumb is out of the view: a thread always leads to something.
 */
function measure(body: HTMLElement, text: Printed, isCell: boolean): Shape | null {
  const lead = body.querySelector("[data-lead]");
  const sheetElement = lead?.closest(".pdf__page");
  const figure = lead?.getBoundingClientRect();
  const sheet = sheetElement?.getBoundingClientRect();
  const view = body.querySelector(".pdf")?.getBoundingClientRect();
  const ruler = body.querySelector(".ruler")?.getBoundingClientRect();
  if (!lead || !figure || !sheet || !view || !ruler) return null;
  const isSeen = (x: number, y: number) =>
    x > view.left + 4 && x < view.right - 4 && y > view.top + 4 && y < view.bottom - 4;
  if (!isSeen((figure.left + figure.right) / 2, (figure.top + figure.bottom) / 2)) return null;

  // Zoomed far out, a third page is seen above: the thread would cross it without knowing its text.
  const third = sheetElement?.previousElementSibling?.previousElementSibling;
  if (third && third.getBoundingClientRect().bottom > view.top) return null;
  const previous = sheetElement?.previousElementSibling?.getBoundingClientRect();
  const printed = previous
    ? [
        ...text.here,
        ...text.before.map((z) => shift(z, previous.left - sheet.left, previous.top - sheet.top)),
      ]
    : text.here;
  const from = view.top - sheet.top;
  const onPage = shift(figure, -sheet.left, -sheet.top);
  // The lines of its column: the first line of a paragraph starts farther than the others.
  const column = [...body.querySelectorAll(".mark__line")]
    .map((line) => line.getBoundingClientRect())
    .filter((line) => line.left < figure.right && figure.left < line.right);
  const way = isCell
    ? routeToCell(printed, onPage, Math.min(from, 0)) // the same way while the page is scrolled
    : routeToLine(
        printed,
        {
          ...onPage,
          left: Math.min(figure.left, ...column.map((line) => line.left)) - sheet.left,
          right: Math.max(figure.right, ...column.map((line) => line.right)) - sheet.left,
        },
        from,
      );

  const at = body.getBoundingClientRect();
  const moved = ([x, y]: Point): Point => [x + sheet.left - at.left, y + sheet.top - at.top];
  const plumb = moved(way.plumb);
  if (!isSeen(plumb[0] + at.left, plumb[1] + at.top)) return null;
  const rail = (ruler.top + ruler.bottom) / 2 - at.top;
  const carriage: Point = [moved(way.points[0])[0], rail];
  const points = [carriage, ...way.points.slice(1).map(moved)];

  // On a small screen, one side at a time: the thread hangs from the ruler alone.
  const gap = body.querySelector(".reader__rail")?.getBoundingClientRect();
  const chosen = body.querySelector("[data-thread]")?.getBoundingClientRect();
  const panel = body.querySelector(".reader__ask")?.getBoundingClientRect();
  if (gap?.width && chosen?.width && panel) {
    const x = gap.left - at.left + gap.width / 2;
    const y = clamp(chosen.top + 22, panel.top + 6, panel.bottom - 6) - at.top;
    points.unshift([chosen.right - at.left, y], [x, y], [x, rail]);
  }
  return { path: draw(points), plumb, carriage };
}

type Props = {
  body: RefObject<HTMLElement | null>;
  page: PDFPageProxy;
  /** The page above, if there is one. */
  previous?: PDFPageProxy;
  scale: number;
  /** A figure of a table: the thread comes to it, not only to its line. */
  isCell: boolean;
  /** Dashes: the claim has to be read against its passage. */
  isDashed: boolean;
};

/** From what is chosen to the figure: along the ruler, then down. Decorative: words say it. */
export function Thread({ body, page, previous, scale, isCell, isDashed }: Props) {
  const id = useId();
  const [shape, setShape] = useState<Shape | null>(null);

  useEffect(() => {
    const element = body.current;
    if (!element) return;
    let text: Printed | null = null;
    let frame = 0;
    let isGone = false;
    const update = () => {
      frame = 0;
      if (text) setShape(measure(element, text, isCell));
    };
    const plan = () => {
      frame ||= window.requestAnimationFrame(update);
    };
    Promise.all([printed(page), previous ? printed(previous) : []]).then(
      ([here, before]) => {
        if (isGone) return;
        text = {
          here: zonesOf(here, page, scale),
          before: previous ? zonesOf(before, previous, scale) : [],
        };
        plan();
      },
      () => undefined, // no thread: the claim keeps its page and its passage
    );
    const sizes = new ResizeObserver(plan);
    for (const part of element.querySelectorAll(".answer, .fold, .reader__ask, .pdf"))
      sizes.observe(part);
    element.addEventListener("scroll", plan, { capture: true, passive: true });
    window.addEventListener("resize", plan);
    return () => {
      isGone = true;
      window.cancelAnimationFrame(frame);
      sizes.disconnect();
      element.removeEventListener("scroll", plan, { capture: true });
      window.removeEventListener("resize", plan);
    };
  }, [body, page, previous, scale, isCell]);

  if (!shape) return null;
  const { path, plumb, carriage } = shape;
  return (
    <svg className="thread" aria-hidden="true">
      <mask id={id} maskUnits="userSpaceOnUse" x="0" y="0" width="100%" height="100%">
        <path className="thread__drawn" d={path} pathLength={1} />
      </mask>
      <path
        className="thread__line"
        d={path}
        data-dashed={isDashed || undefined}
        mask={`url(#${id})`}
      />
      <path
        className="thread__carriage"
        d="M-9 -5h18v7h-18z"
        transform={`translate(${carriage[0]} ${carriage[1]})`}
      />
      <path
        className="thread__plumb"
        d="M-4 -7h8v6l-4 8l-4 -8z"
        transform={`translate(${plumb[0]} ${plumb[1]})`}
      />
    </svg>
  );
}
