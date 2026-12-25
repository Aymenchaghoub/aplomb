import {
  GlobalWorkerOptions,
  getDocument,
  type PDFDocumentProxy,
  type PDFPageProxy,
  TextLayer,
} from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import {
  type ReactNode,
  type Ref,
  useCallback,
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { type Box, fetchPdf } from "../api";

GlobalWorkerOptions.workerSrc = workerUrl;

/** 100 % is the printed size on a 96 dpi screen. PDF.js counts in points, 72 per inch. */
const PRINTED = 96 / 72;
const GAP = 20;
const MARGIN = 24;
/** Under this zoom, the text of an article is hard to read: a chosen passage opens at full size. */
const READABLE = 0.7;
const MAX_PIXELS = 24_000_000;

type Loaded = { pdf: PDFDocumentProxy; pages: PDFPageProxy[] };

export type PdfHandle = {
  /**
   * Without zones, go to the top of the page. The zones go from what is best to see together to
   * what must be seen: the first one that fits the view is shown, and the last one always is.
   */
  goTo: (page: number, zones?: Box[]) => void;
  /** The page itself, once the PDF is open. */
  page: (page: number) => PDFPageProxy | undefined;
  focus: () => void;
};

type Props = {
  articleId: number;
  sha256: string;
  initialPage: number;
  /** Null fits the page to the width of the view. */
  zoom: number | null;
  onScale: (scale: number) => void;
  onZoom: (zoom: number) => void;
  onPage: (page: number) => void;
  onError: (error: unknown) => void;
  onOpen?: () => void;
  overlay?: (page: PDFPageProxy, scale: number) => ReactNode;
  ref?: Ref<PdfHandle>;
};

async function fingerprint(data: ArrayBuffer): Promise<string> {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  return Array.from(digest, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export class WrongFileError extends Error {}

export function PdfView(props: Props) {
  const {
    articleId,
    sha256,
    initialPage,
    zoom,
    onScale,
    onZoom,
    onPage,
    onError,
    onOpen,
    overlay,
    ref,
  } = props;
  const box = useRef<HTMLDivElement>(null);
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [width, setWidth] = useState(0);
  const [near, setNear] = useState<[number, number]>([initialPage, initialPage]);
  const callbacks = useRef({ onScale, onZoom, onPage, onError, onOpen });
  callbacks.current = { onScale, onZoom, onPage, onError, onOpen };

  useEffect(() => {
    const request = new AbortController();
    let task: ReturnType<typeof getDocument> | null = null;
    (async () => {
      const data = await fetchPdf(articleId, request.signal);
      // The positions were computed on the imported file: refuse to show any other one.
      if ((await fingerprint(data)) !== sha256) throw new WrongFileError();
      if (request.signal.aborted) return;
      task = getDocument({
        data,
        cMapUrl: "/pdfjs/cmaps/",
        standardFontDataUrl: "/pdfjs/standard_fonts/",
        wasmUrl: "/pdfjs/wasm/",
        iccUrl: "/pdfjs/iccs/",
        enableXfa: false,
      });
      const pdf = await task.promise;
      const pages = await Promise.all(
        Array.from({ length: pdf.numPages }, (_, index) => pdf.getPage(index + 1)),
      );
      if (!request.signal.aborted) setLoaded({ pdf, pages });
    })().catch((error) => request.signal.aborted || callbacks.current.onError(error));
    return () => {
      request.abort();
      task?.destroy();
    };
  }, [articleId, sha256]);

  useLayoutEffect(() => {
    const element = box.current;
    if (!element) return;
    const observer = new ResizeObserver(() => setWidth(element.clientWidth));
    observer.observe(element);
    setWidth(element.clientWidth);
    return () => observer.disconnect();
  }, []);

  const widest = loaded
    ? Math.max(...loaded.pages.map((page) => page.getViewport({ scale: 1 }).width))
    : 612;
  const fitted = Math.min(Math.max((width - 2 * MARGIN) / widest, 0.3), 1.6 * PRINTED);
  const scale = zoom === null ? fitted : zoom * PRINTED;

  useEffect(() => callbacks.current.onScale(scale / PRINTED), [scale]);

  const tops: number[] = [];
  let height = MARGIN;
  for (const page of loaded?.pages ?? []) {
    tops.push(height);
    height += page.getViewport({ scale }).height + GAP;
  }
  const layout = useRef({ tops, scale });
  const current = useRef({ page: initialPage, share: 0 });
  const awaited = useRef<{ page: number; zones: Box[] } | null>(null);

  const measure = useCallback(() => {
    const element = box.current;
    const { tops } = layout.current;
    if (!element || tops.length === 0) return;
    const at = (y: number) => Math.max(1, tops.findLastIndex((top) => top <= y) + 1);
    const { scrollTop, clientHeight } = element;
    const page = at(scrollTop + clientHeight * 0.4);
    const size = (tops[page] ?? tops[page - 1] + clientHeight) - tops[page - 1];
    current.current = { page, share: (scrollTop - tops[page - 1]) / size };
    callbacks.current.onPage(page);
    const next: [number, number] = [at(scrollTop - clientHeight), at(scrollTop + 2 * clientHeight)];
    setNear((old) => (old[0] === next[0] && old[1] === next[1] ? old : next));
  }, []);

  const show = (number: number, zones: Box[]) => {
    const element = box.current;
    const { tops, scale } = layout.current;
    const page = loaded?.pages[number - 1];
    if (!element || !page) return;
    const view = page.getViewport({ scale });
    const { clientWidth, clientHeight, scrollWidth } = element;
    const places = zones.map(([x0, y0, x1, y1]) => {
      const [ax, ay] = view.convertToViewportPoint(x0, y0);
      const [bx, by] = view.convertToViewportPoint(x1, y1);
      return {
        left: Math.min(ax, bx),
        right: Math.max(ax, bx),
        top: Math.min(ay, by),
        height: Math.abs(ay - by),
      };
    });
    const place =
      places.find((p) => p.height + 2 * GAP <= clientHeight) ?? places[places.length - 1];
    const must = places[places.length - 1];
    // It lands in the upper part of the view, with a little of what precedes it. On a page wider
    // than the screen, it lands in the middle.
    const spare = Math.max(GAP, clientHeight - place.height - GAP);
    const isWide = scrollWidth > clientWidth;
    const above = isWide ? (clientHeight - place.height) / 2 : 0.22 * clientHeight;
    const side = Math.max(MARGIN, (scrollWidth - view.width) / 2);
    const isNarrow = must.right - must.left + 2 * MARGIN <= clientWidth;
    const left = Math.max(
      place.left - MARGIN,
      isNarrow ? must.right + MARGIN - clientWidth : must.left - MARGIN,
    );
    element.scrollTo({
      top: tops[number - 1] + place.top - Math.min(Math.max(above, GAP), spare),
      left: isWide ? side + left : 0,
    });
  };

  // Zooming or resizing keeps the same point of the same page in view.
  const isLoaded = loaded !== null;
  const placed = useRef(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: runs when the layout changes
  useLayoutEffect(() => {
    layout.current = { tops, scale };
    const element = box.current;
    if (!element || !isLoaded || width === 0) return;
    const { page, share } = placed.current
      ? current.current
      : { page: Math.min(initialPage, tops.length), share: -0.02 };
    placed.current = true;
    const size = (tops[page] ?? height) - tops[page - 1];
    element.scrollTop = tops[page - 1] + share * size;
    if (awaited.current) show(awaited.current.page, awaited.current.zones);
    awaited.current = null;
    measure();
  }, [isLoaded, scale, width === 0]);

  useEffect(() => {
    if (isLoaded) callbacks.current.onOpen?.();
  }, [isLoaded]);

  // biome-ignore lint/correctness/useExhaustiveDependencies: `show` only reads refs and the PDF
  useImperativeHandle(
    ref,
    () => ({
      page: (number) => loaded?.pages[number - 1],
      focus: () => box.current?.focus({ preventScroll: true }),
      goTo(number, zones) {
        const element = box.current;
        const { tops, scale } = layout.current;
        if (!element || !loaded || !tops[number - 1]) return;
        if (!zones?.length) {
          element.scrollTo({ top: tops[number - 1] - GAP });
          return;
        }
        // On a small screen a whole page is too small to read: open it at its printed size.
        if (scale / PRINTED < READABLE) {
          awaited.current = { page: number, zones };
          callbacks.current.onZoom(1);
        } else show(number, zones);
      },
    }),
    [loaded],
  );

  return (
    <section
      className="pdf"
      ref={box}
      onScroll={measure}
      // biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must take the focus
      tabIndex={0}
      aria-label="PDF de l’article"
    >
      {loaded ? (
        loaded.pages.map((page) => (
          <PdfPage
            key={page.pageNumber}
            page={page}
            scale={scale}
            active={page.pageNumber >= near[0] && page.pageNumber <= near[1]}
          >
            {overlay?.(page, scale)}
          </PdfPage>
        ))
      ) : (
        <p className="pdf__wait" role="status">
          Ouverture du PDF…
        </p>
      )}
    </section>
  );
}

type PageProps = { page: PDFPageProxy; scale: number; active: boolean; children: ReactNode };

function PdfPage({ page, scale, active, children }: PageProps) {
  const holder = useRef<HTMLDivElement>(null);
  const text = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  const viewport = page.getViewport({ scale });

  useEffect(() => {
    const target = holder.current;
    const layer = text.current;
    if (!active || !target || !layer) return;
    const view = page.getViewport({ scale });
    // A page of any size gives a picture the browser can hold.
    const largest = Math.sqrt(MAX_PIXELS / (view.width * view.height));
    const density = Math.min(window.devicePixelRatio || 1, 3, largest);
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(view.width * density);
    canvas.height = Math.floor(view.height * density);
    const render = page.render({
      canvas,
      viewport: view,
      transform: [density, 0, 0, density, 0, 0],
    });
    let words: TextLayer | null = null;
    let stopped = false;
    render.promise
      .then(async () => {
        if (stopped) return;
        // The former canvas stays until the new one is ready: no blank page while zooming.
        target.replaceChildren(canvas);
        layer.replaceChildren();
        words = new TextLayer({
          textContentSource: page.streamTextContent(),
          container: layer,
          viewport: view,
        });
        await words.render();
      })
      .catch((error) => {
        if (stopped) return;
        console.error(error);
        setFailed(true);
      });
    return () => {
      stopped = true;
      render.cancel();
      words?.cancel();
    };
  }, [page, scale, active]);

  useEffect(() => {
    if (active) return;
    holder.current?.replaceChildren();
    text.current?.replaceChildren();
  }, [active]);

  return (
    <article
      className="pdf__page"
      aria-label={`Page ${page.pageNumber}`}
      data-page={page.pageNumber}
      style={{
        width: viewport.width,
        height: viewport.height,
        "--scale-factor": scale,
        "--total-scale-factor": scale,
      }}
    >
      <div className="pdf__canvas" ref={holder} aria-hidden="true" />
      <div className="textLayer" ref={text} lang="en" />
      {failed && (
        <p className="pdf__wait" role="alert">
          Cette page ne s’affiche pas. Le reste de l’article reste lisible.
        </p>
      )}
      {children}
    </article>
  );
}
