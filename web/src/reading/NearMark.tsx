import type { PDFPageProxy } from "pdfjs-dist";
import type { Box, Passage } from "../api";

type Zone = { left: number; top: number; right: number; bottom: number };

function onScreen(page: PDFPageProxy, scale: number, [x0, y0, x1, y1]: Box): Zone {
  const view = page.getViewport({ scale });
  const [ax, ay] = view.convertToViewportPoint(x0, y0);
  const [bx, by] = view.convertToViewportPoint(x1, y1);
  return {
    left: Math.min(ax, bx),
    top: Math.min(ay, by),
    right: Math.max(ax, bx),
    bottom: Math.max(ay, by),
  };
}

/** Lines that follow each other share one outline. A new column starts another one. */
function blocks(lines: Zone[]): Zone[] {
  const groups: Zone[] = [];
  for (const line of lines) {
    const last = groups.at(-1);
    const height = line.bottom - line.top;
    const follows =
      last &&
      line.top > last.top &&
      line.top - last.bottom < height &&
      line.left < last.right &&
      line.right > last.left;
    if (follows) {
      last.left = Math.min(last.left, line.left);
      last.right = Math.max(last.right, line.right);
      last.bottom = Math.max(last.bottom, line.bottom);
    } else groups.push({ ...line });
  }
  return groups;
}

const place = ({ left, top, right, bottom }: Zone, margin = 0) => ({
  left: left - margin,
  top: top - margin,
  width: right - left + 2 * margin,
  height: bottom - top + 2 * margin,
});

/** A near passage: pale green and a dotted outline. It is not a proof, so it is never orange. */
export function NearMark({
  passage,
  page,
  scale,
}: {
  passage: Passage;
  page: PDFPageProxy;
  scale: number;
}) {
  const lines = passage.rects.map((rect) => onScreen(page, scale, rect));
  const table = passage.table && !passage.table.problem ? passage.table.rect : null;
  const outlines = [...blocks(lines), ...(table ? [onScreen(page, scale, table)] : [])];
  return (
    <div className="near-mark" aria-hidden="true">
      {lines.map((line) => (
        <i key={`${line.left} ${line.top}`} className="near-mark__line" style={place(line, 1)} />
      ))}
      {outlines.map((zone) => (
        <i key={`${zone.left} ${zone.top}`} className="near-mark__outline" style={place(zone, 5)} />
      ))}
    </div>
  );
}
