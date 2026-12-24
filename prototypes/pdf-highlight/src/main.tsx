// PROTOTYPE, throwaway (issues #9 and #10). Can PDF.js highlight exactly what PyMuPDF located:
// a sentence, a table cell, an exponent? Never merged, no import from or to the application.
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { getDocument, GlobalWorkerOptions, type PageViewport, type PDFPageProxy } from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { normalize } from "./normalize.ts";
import type { Cell, Passage, Positions, Rect } from "./positions.ts";
import { readZone } from "./readZone.ts";
import "./style.css";

GlobalWorkerOptions.workerSrc = workerUrl;

type Box = { left: number; top: number; width: number; height: number };
type Result = {
  shownSha256: string;
  readText: string;
  warnings: string[];
  boxes: Box[];
};

const ZOOMS: Record<string, string> = { "1": "100 %", "1.6": "160 %" };
const REFUSALS: Record<string, string> = {
  "": "Aucune",
  fingerprint: "Empreinte différente",
  text: "Texte différent d'un caractère",
  zone: "Zone décalée d'une ligne",
};

function toBox(viewport: PageViewport, [x0, y0, x1, y1]: Rect): Box {
  const [ax, ay] = viewport.convertToViewportPoint(x0, y0);
  const [bx, by] = viewport.convertToViewportPoint(x1, y1);
  return {
    left: Math.min(ax, bx),
    top: Math.min(ay, by),
    width: Math.abs(bx - ax),
    height: Math.abs(by - ay),
  };
}

function sabotage(passage: Passage, refusal: string): Passage {
  if (refusal === "text") {
    const raw_text = /e/.test(passage.raw_text)
      ? passage.raw_text.replace("e", "a")
      : passage.raw_text.replace(/\d/, (digit) => String((Number(digit) + 1) % 10));
    return { ...passage, raw_text };
  }
  if (refusal === "zone") {
    const rects = passage.rects.map(([x0, y0, x1, y1]): Rect => [x0, 2 * y0 - y1, x1, y0]);
    return { ...passage, rects };
  }
  return passage;
}

/** ADR 0001, check 4: the row and the headers are found again, by PDF.js and by their place. */
async function checkCell(page: PDFPageProxy, value: Rect, cell: Cell): Promise<string[]> {
  const warnings: string[] = [];
  const headers = [
    ["de l'intitulé de ligne", cell.row],
    ["de l'intitulé de colonne", cell.column],
    ["du groupe de colonnes", cell.group],
  ] as const;
  for (const [name, zone] of headers) {
    if (zone && normalize(await readZone(page, zone.rects)) !== normalize(zone.raw_text)) {
      warnings.push(`Le texte relu n'est pas celui ${name}.`);
    }
  }
  const shared = (a: Rect, b: Rect, axis: 0 | 1) =>
    Math.min(a[axis + 2], b[axis + 2]) - Math.max(a[axis], b[axis]);
  const row = cell.row?.rects[0];
  const column = cell.column.rects[0];
  if (!row || shared(value, row, 1) < Math.min(value[3] - value[1], row[3] - row[1]) / 2) {
    warnings.push("La valeur n'est pas à la hauteur de son intitulé de ligne.");
  }
  if (shared(value, column, 0) <= 0 || column[1] < value[3]) {
    warnings.push("La valeur n'est pas sous son intitulé de colonne.");
  }
  if (cell.group && cell.group_rule) {
    const [x0, y0, x1] = cell.group_rule;
    const group = cell.group.rects[0];
    const middle = (group[0] + group[2]) / 2;
    const isUnder = x0 - 1 <= column[0] && column[2] <= x1 + 1 && column[3] <= y0 + 1;
    if (!isUnder || middle < x0 || middle > x1 || group[1] < y0 - 1) {
      warnings.push("La colonne n'est pas sous son groupe.");
    }
  }
  return warnings;
}

async function sha256(data: BufferSource): Promise<string> {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  return Array.from(digest, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function show(
  canvas: HTMLCanvasElement,
  name: string,
  passage: Passage,
  importedSha256: string,
  zoom: number,
  refusal: string,
): Promise<Result> {
  const url = `/${name}${refusal === "fingerprint" ? "-other" : ""}.pdf`;
  const data = await (await fetch(url)).arrayBuffer();
  const shownSha256 = await sha256(data);

  const pdf = await getDocument({ data }).promise;
  const page = await pdf.getPage(passage.page);
  const viewport = page.getViewport({ scale: zoom });
  const density = window.devicePixelRatio || 1;
  canvas.width = Math.floor(viewport.width * density);
  canvas.height = Math.floor(viewport.height * density);
  // Exact ratio to the backing store: rounding the CSS size separately would stretch the page.
  canvas.style.width = `${canvas.width / density}px`;
  canvas.style.height = `${canvas.height / density}px`;
  await page.render({ canvas, viewport, transform: [density, 0, 0, density, 0, 0] }).promise;

  const warnings: string[] = [];
  if (shownSha256 !== importedSha256) {
    warnings.push("Le PDF affiché n'est pas celui qui a été importé.");
  }
  if (passage.status === "uncertain") warnings.push(passage.reason);
  let readText = "";
  try {
    readText = await readZone(page, passage.rects);
    if (normalize(readText) !== normalize(passage.raw_text)) {
      warnings.push("Le texte relu dans la zone n'est pas celui du passage.");
    }
    if (passage.cell && passage.status === "located") {
      warnings.push(...(await checkCell(page, passage.rects[0], passage.cell)));
    }
  } catch (error) {
    warnings.push(String(error));
  }
  await pdf.loadingTask.destroy();
  return {
    shownSha256,
    readText,
    warnings,
    boxes: warnings.length ? [] : passage.rects.map((rect) => toBox(viewport, rect)),
  };
}

function Choice(props: {
  title: string;
  options: Record<string, string>;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <fieldset>
      <legend>{props.title}</legend>
      {Object.entries(props.options).map(([value, label]) => (
        <label key={value}>
          <input
            type="radio"
            name={props.title}
            checked={value === props.value}
            onChange={() => props.onChange(value)}
          />
          {label}
        </label>
      ))}
    </fieldset>
  );
}

function PageView(props: {
  name: string;
  passage: Passage;
  importedSha256: string;
  extractor: string;
  zoom: string;
  refusal: string;
}) {
  const { name, passage, importedSha256, extractor, zoom, refusal } = props;
  const canvas = useRef<HTMLCanvasElement>(null);
  const [result, setResult] = useState<Result | null>(null);

  useEffect(() => {
    let current = true;
    show(canvas.current!, name, passage, importedSha256, Number(zoom), refusal).then((value) => {
      if (current) setResult(value);
    });
    return () => {
      current = false;
    };
  }, []);

  useEffect(() => {
    document.querySelector(".highlight")?.scrollIntoView({ block: "center" });
  }, [result]);

  const checked = result?.warnings.length ? "uncertain" : passage.status === "empty" ? "empty" : "reliable";
  const status = result ? checked : "loading";
  const { cell } = passage;
  return (
    <>
      <section className="state" data-status={status}>
        <h2>
          {
            {
              loading: "Contrôle en cours",
              uncertain: "Position incertaine",
              empty: "Case vide",
              reliable: "Position fiable",
            }[status]
          }
        </h2>
        {result && result.warnings.length > 0 && (
          <div role="alert">
            {result.warnings.map((warning) => (
              <p key={warning}>{warning}</p>
            ))}
            <p>La page {passage.page} est ouverte, sans surlignage.</p>
          </div>
        )}
        <dl>
          {cell && (
            <>
              <dt>Ligne, colonne, groupe</dt>
              <dd data-field="row">{cell.row?.raw_text}</dd>
              <dd data-field="column">{cell.column.raw_text}</dd>
              <dd data-field="group">{cell.group?.raw_text}</dd>
            </>
          )}
          <dt>Texte restitué</dt>
          <dd className="text" data-field="restored">{passage.restored_text}</dd>
          <dt>Texte brut extrait</dt>
          <dd className="text" data-field="raw">{passage.raw_text}</dd>
          <dt>Texte relu dans la zone par PDF.js</dt>
          <dd className="text">{result?.readText}</dd>
          <dt>Comparés après normalisation</dt>
          <dd>{normalize(passage.raw_text)}</dd>
          <dd>{normalize(result?.readText ?? "")}</dd>
          <dt>Empreinte importée, puis affichée</dt>
          <dd>{importedSha256.slice(0, 16)}…</dd>
          <dd>{result?.shownSha256.slice(0, 16)}…</dd>
          <dt>Zones en points PDF, {extractor}</dt>
          {passage.rects.map((rect) => (
            <dd key={rect.join()}>{rect.join(" ; ")}</dd>
          ))}
          <dt>Page, exemplaire, densité d'écran</dt>
          <dd>
            {passage.page}, {passage.occurrence}, {window.devicePixelRatio}
          </dd>
        </dl>
      </section>
      <div className="page">
        <canvas ref={canvas} />
        {result?.boxes.map((box) => (
          <div key={`${box.left} ${box.top}`} className="highlight" style={box} />
        ))}
      </div>
    </>
  );
}

function App() {
  const [positions, setPositions] = useState<Positions | null>(null);
  const [query, setQuery] = useState(() => {
    const params = new URLSearchParams(location.search);
    return {
      doc: params.get("doc") ?? "fixture",
      case: params.get("case") ?? "",
      zoom: params.get("zoom") ?? "1",
      refusal: params.get("refusal") ?? "",
    };
  });

  useEffect(() => {
    fetch("/positions.json")
      .then((response) => response.json())
      .then(setPositions);
  }, []);
  if (!positions) return null;

  const change = (part: Partial<typeof query>) => {
    const next = { ...query, ...part };
    history.replaceState(null, "", `?${new URLSearchParams(next)}`);
    setQuery(next);
  };
  const { passages, sha256: importedSha256 } = positions.documents[query.doc];
  const name = query.case || Object.keys(passages)[0];
  const titles = Object.entries(positions.documents).map(([key, { title }]) => [key, title]);

  return (
    <main>
      <header>
        <h1>Prototype jetable, issues #9 et #10</h1>
        <Choice
          title="Document"
          options={Object.fromEntries(titles)}
          value={query.doc}
          onChange={(value) => change({ doc: value, case: "" })}
        />
        <label>
          Passage ou cellule
          <select value={name} onChange={(event) => change({ case: event.target.value })}>
            {Object.entries(passages).map(
              ([key, { title }]) => title && <option key={key} value={key}>{title}</option>,
            )}
          </select>
        </label>
        <Choice title="Zoom" options={ZOOMS} value={query.zoom} onChange={(value) => change({ zoom: value })} />
        <Choice
          title="Anomalie simulée"
          options={REFUSALS}
          value={query.refusal}
          onChange={(value) => change({ refusal: value })}
        />
      </header>
      <PageView
        key={Object.values(query).join()}
        name={query.doc}
        passage={sabotage(passages[name], query.refusal)}
        importedSha256={importedSha256}
        extractor={positions.extractor}
        zoom={query.zoom}
        refusal={query.refusal}
      />
    </main>
  );
}

// No StrictMode: its double effect would start two PDF.js renders on the same canvas.
createRoot(document.getElementById("root")!).render(<App />);
