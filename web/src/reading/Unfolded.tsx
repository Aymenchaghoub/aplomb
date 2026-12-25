import type { PDFPageProxy } from "pdfjs-dist";
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Box, Passage } from "../api";
import type { Target } from "./target";

type Proof = Extract<Target, { kind: "proof" }>;

/** The passage as it was read, with the figures found again in a frame. */
function Extract({ passage, figures }: { passage: Passage; figures: Box[] }) {
  const letters = Array.from(passage.text);
  const parts: ReactNode[] = [];
  let from = 0;
  const isFramed = (rects: Box[]) =>
    rects.some((rect) => figures.some((figure) => figure.join() === rect.join()));
  for (const { start, end, rects } of passage.numbers) {
    if (!isFramed(rects)) continue;
    parts.push(letters.slice(from, start).join(""));
    parts.push(<mark key={start}>{letters.slice(start, end).join("")}</mark>);
    from = end;
  }
  parts.push(letters.slice(from).join(""));
  return <p lang="en">{parts}</p>;
}

const PAGE_WIDTH = 640;
const HEIGHT = 250;

/** The strip of the real page around the proof, drawn from the PDF. */
function Strip({ target, page }: { target: Proof; page: PDFPageProxy }) {
  // A small screen shows a narrower piece of the page, not smaller letters.
  const [width] = useState(() => (window.innerWidth < 640 ? 320 : PAGE_WIDTH));
  const canvas = useRef<HTMLCanvasElement>(null);
  const zones = target.figures.length ? target.figures : target.passage.rects;
  const scale = PAGE_WIDTH / page.getViewport({ scale: 1 }).width;
  const view = page.getViewport({ scale });
  const boxes = zones.map(([x0, y0, x1, y1]) => {
    const [ax, ay] = view.convertToViewportPoint(x0, y0);
    const [bx, by] = view.convertToViewportPoint(x1, y1);
    return {
      left: Math.min(ax, bx),
      top: Math.min(ay, by),
      right: Math.max(ax, bx),
      bottom: Math.max(ay, by),
    };
  });
  const middle = (boxes[0].top + boxes[0].bottom) / 2;
  const top = Math.min(Math.max(0, middle - HEIGHT / 2), Math.max(0, view.height - HEIGHT));
  const center = (boxes[0].left + boxes[0].right) / 2;
  const left = Math.min(Math.max(0, center - width / 2), PAGE_WIDTH - width);

  useEffect(() => {
    const element = canvas.current;
    if (!element) return;
    const density = Math.min(window.devicePixelRatio || 1, 2);
    element.width = width * density;
    element.height = HEIGHT * density;
    const task = page.render({
      canvas: element,
      viewport: page.getViewport({ scale }),
      transform: [density, 0, 0, density, -left * density, -top * density],
    });
    task.promise.catch(() => undefined); // closed before the end
    return () => task.cancel();
  }, [page, scale, top, left, width]);

  const share = (value: number, of: number) => `${(100 * value) / of}%`;
  return (
    <div className="strip" style={{ aspectRatio: `${width} / ${HEIGHT}` }}>
      <canvas ref={canvas} role="img" aria-label={`Extrait de la page ${page.pageNumber}`} />
      {boxes
        .filter((box) => box.top >= top && box.bottom <= top + HEIGHT)
        .map((box) => (
          <i
            key={`${box.left} ${box.top}`}
            data-framed={target.figures.length > 0 || undefined}
            style={{
              left: share(box.left - left - 2, width),
              top: share(box.top - top - 2, HEIGHT),
              width: share(box.right - box.left + 4, width),
              height: share(box.bottom - box.top + 4, HEIGHT),
            }}
          />
        ))}
    </div>
  );
}

type Props = { target: Proof; page: PDFPageProxy; onClose: () => void };

/** Three sheets, from what was written down to what is printed. Everything here is also flat. */
export function Unfolded({ target, page, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => dialog.current?.showModal(), []);
  return (
    <dialog
      ref={dialog}
      className="dialog unfolded"
      aria-labelledby="unfolded-title"
      onClose={onClose}
    >
      <div className="sheet__head">
        <h2 id="unfolded-title">La preuve, dépliée</h2>
        <button
          type="button"
          className="button button--quiet"
          onClick={() => dialog.current?.close()}
        >
          Fermer
        </button>
      </div>
      <ol className="planes" data-dashed={target.isDashed || undefined}>
        <li className="plane">
          <h3>Réponse</h3>
          <p className="plane__sentence">{target.sentence}</p>
          <p>{target.status}</p>
        </li>
        <li className="plane">
          <h3>Passage, page {target.passage.page}</h3>
          <Extract passage={target.passage} figures={target.figures} />
          {target.cell && (
            <p className="plane__cell" lang="en">
              {target.cell.place}&nbsp;: <mark>{target.cell.value}</mark>
            </p>
          )}
        </li>
        <li className="plane">
          <h3>Page {target.passage.page} du PDF</h3>
          <Strip target={target} page={page} />
        </li>
      </ol>
    </dialog>
  );
}
