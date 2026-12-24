// PROTOTYPE, throwaway (issue #9). Question: can PDF.js highlight exactly a passage that PyMuPDF
// located? Never merged, no import from or to the application.
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { getDocument, GlobalWorkerOptions, type PageViewport } from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { normalize } from "./normalize.ts";
import { readZone, type Rect } from "./readZone.ts";
import "./style.css";

GlobalWorkerOptions.workerSrc = workerUrl;

type Passage = { page: number; occurrence: number; raw_text: string; rects: Rect[] };
type Positions = { extractor: string; sha256: string; passages: Record<string, Passage> };
type Box = { left: number; top: number; width: number; height: number };
type Result = {
  shownSha256: string;
  readText: string;
  warnings: string[];
  boxes: Box[];
};

const CASES: Record<string, string> = {
  simple_sentence: "Phrase simple",
  two_lines: "Passage sur deux lignes",
  repeated_text: "Texte répété, 2e exemplaire",
  ligature: "Ligatures",
  hyphenated_word: "Mot coupé",
};
const ZOOMS: Record<string, string> = { "1": "100 %", "1.6": "160 %" };
const REFUSALS: Record<string, string> = {
  "": "Aucune",
  fingerprint: "Empreinte différente",
  text: "Texte différent d'une lettre",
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
  if (refusal === "text") return { ...passage, raw_text: passage.raw_text.replace("e", "a") };
  if (refusal === "zone") {
    const rects = passage.rects.map(([x0, y0, x1, y1]): Rect => [x0, 2 * y0 - y1, x1, y0]);
    return { ...passage, rects };
  }
  return passage;
}

async function sha256(data: BufferSource): Promise<string> {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  return Array.from(digest, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function show(
  canvas: HTMLCanvasElement,
  passage: Passage,
  importedSha256: string,
  zoom: number,
  refusal: string,
): Promise<Result> {
  const url = refusal === "fingerprint" ? "/fixture-other.pdf" : "/fixture.pdf";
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
  let readText = "";
  try {
    readText = await readZone(page, passage.rects);
    if (normalize(readText) !== normalize(passage.raw_text)) {
      warnings.push("Le texte relu dans la zone n'est pas celui du passage.");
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

function PageView(props: { passage: Passage; positions: Positions; zoom: string; refusal: string }) {
  const { passage, positions, zoom, refusal } = props;
  const canvas = useRef<HTMLCanvasElement>(null);
  const [result, setResult] = useState<Result | null>(null);

  useEffect(() => {
    let current = true;
    show(canvas.current!, passage, positions.sha256, Number(zoom), refusal).then((value) => {
      if (current) setResult(value);
    });
    return () => {
      current = false;
    };
  }, []);

  useEffect(() => {
    document.querySelector(".highlight")?.scrollIntoView({ block: "center" });
  }, [result]);

  const status = !result ? "loading" : result.warnings.length ? "uncertain" : "reliable";
  return (
    <>
      <section className="state" data-status={status}>
        <h2>
          {{ loading: "Contrôle en cours", uncertain: "Position incertaine", reliable: "Position fiable" }[status]}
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
          <dt>Texte attendu</dt>
          <dd className="text">{passage.raw_text}</dd>
          <dt>Texte relu dans la zone par PDF.js</dt>
          <dd className="text">{result?.readText}</dd>
          <dt>Comparés après normalisation</dt>
          <dd>{normalize(passage.raw_text)}</dd>
          <dd>{normalize(result?.readText ?? "")}</dd>
          <dt>Empreinte importée, puis affichée</dt>
          <dd>{positions.sha256.slice(0, 16)}…</dd>
          <dd>{result?.shownSha256.slice(0, 16)}…</dd>
          <dt>Zones en points PDF, {positions.extractor}</dt>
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
      case: params.get("case") ?? "simple_sentence",
      zoom: params.get("zoom") ?? "1",
      refusal: params.get("refusal") ?? "",
    };
  });

  useEffect(() => {
    fetch("/positions.json")
      .then((response) => response.json())
      .then(setPositions);
  }, []);

  const change = (part: Partial<typeof query>) => {
    const next = { ...query, ...part };
    history.replaceState(null, "", `?${new URLSearchParams(next)}`);
    setQuery(next);
  };

  return (
    <main>
      <header>
        <h1>Prototype jetable, issue #9</h1>
        <Choice title="Cas" options={CASES} value={query.case} onChange={(value) => change({ case: value })} />
        <Choice title="Zoom" options={ZOOMS} value={query.zoom} onChange={(value) => change({ zoom: value })} />
        <Choice
          title="Anomalie simulée"
          options={REFUSALS}
          value={query.refusal}
          onChange={(value) => change({ refusal: value })}
        />
      </header>
      {positions && (
        <PageView
          key={Object.values(query).join()}
          passage={sabotage(positions.passages[query.case], query.refusal)}
          positions={positions}
          zoom={query.zoom}
          refusal={query.refusal}
        />
      )}
    </main>
  );
}

// No StrictMode: its double effect would start two PDF.js renders on the same canvas.
createRoot(document.getElementById("root")!).render(<App />);
