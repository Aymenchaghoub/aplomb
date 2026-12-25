import type { PDFPageProxy } from "pdfjs-dist";
import { type RefObject, useEffect, useId, useState } from "react";
import { draw, type Point, route, routeToPassage, type Zone } from "./route";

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

type Shape = { path: string; plumb: Point | null; clip: Zone };

const clamp = (value: number, low: number, high: number) => Math.min(Math.max(value, low), high);

/** Everything is measured on screen: scrolling, zooming or resizing gives a new shape. */
function measure(body: HTMLElement, text: Zone[]): Shape | null {
  const figure = body.querySelector("[data-lead]")?.getBoundingClientRect();
  const sheet = body.querySelector("[data-lead]")?.closest(".pdf__page")?.getBoundingClientRect();
  const view = body.querySelector(".pdf")?.getBoundingClientRect();
  const claim = body.querySelector("[data-thread]")?.getBoundingClientRect();
  const panel = body.querySelector(".reader__ask")?.getBoundingClientRect();
  const rail = body.querySelector(".reader__rail")?.getBoundingClientRect();
  if (!figure || !sheet || !view || !claim || !panel) return null;
  const at = body.getBoundingClientRect();
  const onPage: Zone = {
    left: figure.left - sheet.left,
    top: figure.top - sheet.top,
    right: figure.right - sheet.left,
    bottom: figure.bottom - sheet.top,
  };
  const isFramed = body.querySelector(".proof-mark__figure") !== null;
  const way = isFramed
    ? route(text, onPage, sheet.top > view.top + 4)
    : routeToPassage(text, onPage);
  const points = way.points.map(
    ([x, y]): Point => [x + sheet.left - at.left, y + sheet.top - at.top],
  );
  const top = view.top - at.top;
  const bottom = top + view.height;
  const plumb: Point = [way.plumb[0] + sheet.left - at.left, way.plumb[1] + sheet.top - at.top];
  const isLow = plumb[1] > bottom - 4;
  const isHigh = plumb[1] < top + 4;
  const clip = { left: 0, top: 0, right: at.width, bottom: at.height };

  // On a small screen, one side at a time: the thread hangs from the top of the page.
  if (!rail?.width) {
    if (isLow || isHigh) return null;
    points[0] = [points[0][0], Math.max(points[0][1], top)];
    return { path: draw(points), plumb, clip: { ...clip, top } };
  }

  const from: Point = [
    claim.right - at.left,
    clamp(claim.top + 22 - at.top, panel.top - at.top + 6, panel.bottom - at.top - 6),
  ];
  const railX = rail.left - at.left + rail.width / 2;
  if (isLow || isHigh) {
    // The figure is out of the view: the rail shows on which side it is.
    const edge = isLow ? bottom - 6 : top + 6;
    return { path: draw([from, [railX, from[1]], [railX, edge]]), plumb: null, clip };
  }
  // The last stretch always comes down, as a plumb line does.
  const [downX, downY] = points[1];
  const crossing = Math.max(points[0][1] - 9, top + 6);
  const across = clamp(Math.min(from[1], downY - 28), Math.min(crossing, downY), downY);
  const isInMargin = points.length > 2 || !way.touches;
  const turn = isInMargin ? across : Math.min(crossing, downY);
  return {
    path: draw([from, [railX, from[1]], [railX, turn], [downX, turn], ...points.slice(1)]),
    plumb,
    clip,
  };
}

type Props = {
  body: RefObject<HTMLElement | null>;
  page: PDFPageProxy;
  scale: number;
  /** Dashes: the claim has to be read against its passage. */
  isDashed: boolean;
};

/** From the claim to the figure: along the rail, then down beside it. Decorative: words say it. */
export function Thread({ body, page, scale, isDashed }: Props) {
  const id = useId();
  const [shape, setShape] = useState<Shape | null>(null);

  useEffect(() => {
    const element = body.current;
    if (!element) return;
    let text: Zone[] | null = null;
    let frame = 0;
    let isGone = false;
    const update = () => {
      frame = 0;
      if (text) setShape(measure(element, text));
    };
    const plan = () => {
      frame ||= window.requestAnimationFrame(update);
    };
    printed(page).then(
      (items) => {
        if (isGone) return;
        text = zonesOf(items, page, scale);
        plan();
      },
      () => undefined, // no thread: the claim keeps its page and its passage
    );
    const sizes = new ResizeObserver(plan);
    for (const part of element.querySelectorAll(".answer, .reader__ask, .pdf")) sizes.observe(part);
    element.addEventListener("scroll", plan, { capture: true, passive: true });
    window.addEventListener("resize", plan);
    return () => {
      isGone = true;
      window.cancelAnimationFrame(frame);
      sizes.disconnect();
      element.removeEventListener("scroll", plan, { capture: true });
      window.removeEventListener("resize", plan);
    };
  }, [body, page, scale]);

  if (!shape) return null;
  const { path, plumb, clip } = shape;
  return (
    <svg className="thread" aria-hidden="true">
      <defs>
        <clipPath id={`${id}-clip`}>
          <rect
            x={clip.left}
            y={clip.top}
            width={clip.right - clip.left}
            height={Math.max(0, clip.bottom - clip.top)}
          />
        </clipPath>
        <mask id={`${id}-drawn`} maskUnits="userSpaceOnUse" x="0" y="0" width="100%" height="100%">
          <path className="thread__drawn" d={path} pathLength={1} />
        </mask>
      </defs>
      <g clipPath={`url(#${id}-clip)`}>
        <path
          className="thread__line"
          d={path}
          data-dashed={isDashed || undefined}
          mask={`url(#${id}-drawn)`}
        />
        {plumb && (
          <path
            className="thread__plumb"
            d="M-4 -7h8v6l-4 8l-4 -8z"
            transform={`translate(${plumb[0]} ${plumb[1]})`}
          />
        )}
      </g>
    </svg>
  );
}
