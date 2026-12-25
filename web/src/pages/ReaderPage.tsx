import type { PDFPageProxy } from "pdfjs-dist";
import { type FormEvent, useCallback, useEffect, useId, useRef, useState } from "react";
import { type Article, api, type Box, type Failure as FailureData, failureOf } from "../api";
import { Failure } from "../components/Failure";
import { IdentityDialog } from "../components/IdentityDialog";
import { type PdfHandle, PdfView, WrongFileError } from "../components/PdfView";
import { Shell, Wordmark } from "../components/Shell";
import { AskPanel } from "../reading/AskPanel";
import { Mark } from "../reading/Mark";
import { Thread } from "../reading/Thread";
import type { Target } from "../reading/target";
import { Unfolded } from "../reading/Unfolded";
import { isDrawnAt, isInPlace } from "../reading/zone";
import { Link } from "../router";

/** The smallest zone that holds both. */
const around = (a: Box, b: Box): Box => [
  Math.min(a[0], b[0]),
  Math.min(a[1], b[1]),
  Math.max(a[2], b[2]),
  Math.max(a[3], b[3]),
];

/** Second reading with PDF.js: the passage, then the figure the control read in a table. */
async function isWhereItWasRead(page: PDFPageProxy, target: Target): Promise<boolean> {
  if (!(await isInPlace(page, target.passage))) return false;
  if (target.kind === "unsure" || !target.figures?.length || !target.expected) return true;
  return isDrawnAt(page, target.figures[0], target.expected);
}

/** What is best to see together, down to what must be seen. A table comes with its title. */
function zonesOf(target: Target): Box[] {
  const { passage } = target;
  const title = passage.rects.reduce(around);
  const table = passage.table && !passage.table.problem ? passage.table.rect : null;
  if (target.kind === "unsure" || !target.figures?.length)
    return table ? [around(title, table), title] : [title];
  const [figure] = target.figures;
  const [left, bottom, right, top] = figure;
  const [start, , end] = table ?? title;
  const row: Box = [Math.min(start, left), bottom, Math.max(end, right), top];
  if (!table) return [row, figure];
  // From its first line, which names the columns, down to the figure.
  const columns = around([table[0], table[3], table[2], table[3]], row);
  return [around(title, columns), columns, row, figure];
}

const ZOOMS = [0.5, 0.75, 1, 1.25, 1.5, 2, 3];

function PageField({
  page,
  count,
  onGo,
}: {
  page: number;
  count: number;
  onGo: (p: number) => void;
}) {
  const id = useId();
  const [draft, setDraft] = useState<string | null>(null);
  function submit(event: FormEvent) {
    event.preventDefault();
    const wanted = Number(draft);
    if (Number.isInteger(wanted) && wanted >= 1 && wanted <= count) onGo(wanted);
    setDraft(null);
  }
  return (
    <form className="page-field" onSubmit={submit}>
      <label htmlFor={id}>Page</label>
      <input
        id={id}
        inputMode="numeric"
        value={draft ?? page}
        size={3}
        aria-describedby={`${id}-count`}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={() => setDraft(null)}
      />
      <span id={`${id}-count`}>sur {count}</span>
    </form>
  );
}

export function ReaderPage({ id }: { id: number }) {
  const [article, setArticle] = useState<Article | null>(null);
  const [failure, setFailure] = useState<FailureData | null>(null);
  const [page, setPage] = useState(1);
  const [zoom, setZoom] = useState<number | null>(null);
  const [scale, setScale] = useState(1);
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const [target, setTarget] = useState<Target | null>(null);
  const [isUnfolded, setIsUnfolded] = useState(false);
  const [isPlaced, setIsPlaced] = useState<boolean | null>(null);
  const [isPdfOpen, setIsPdfOpen] = useState(false);
  const [side, setSide] = useState<"ask" | "page">("ask");
  const pdf = useRef<PdfHandle>(null);
  const body = useRef<HTMLElement>(null);

  useEffect(() => {
    const request = new AbortController();
    api
      .article(id, request.signal)
      .then((found) => {
        document.title = `${found.title}, Aplomb`;
        setPage(found.last_page);
        setArticle(found);
      })
      .catch((error) => request.signal.aborted || setFailure(failureOf(error)));
    return () => request.abort();
  }, [id]);

  // The bookmark follows the reading, without a request for every scrolled page.
  const isOpen = article !== null;
  const unsaved = useRef<(() => void) | null>(null);
  useEffect(() => {
    if (!isOpen) return;
    const save = () => {
      unsaved.current = null;
      api.rememberPage(id, page).catch(() => undefined);
    };
    unsaved.current = save;
    const timer = window.setTimeout(save, 500);
    return () => window.clearTimeout(timer);
  }, [id, isOpen, page]);

  // Leaving at once must not lose the bookmark.
  useEffect(() => {
    const leave = () => unsaved.current?.();
    window.addEventListener("pagehide", leave);
    return () => {
      window.removeEventListener("pagehide", leave);
      leave();
    };
  }, []);

  // On a small screen the list of passages has just been hidden: the focus follows the reader.
  useEffect(() => {
    if (target && window.matchMedia("(max-width: 62rem)").matches) pdf.current?.focus();
  }, [target]);

  // The page opens at once. The highlight waits for the second reading of the zone.
  useEffect(() => {
    setIsPlaced(null);
    const number = target?.passage.page ?? 0;
    const page = target && isPdfOpen && pdf.current?.page(number);
    if (!target || !page) return;
    if (target.passage.problem || target.kind === "unsure") {
      setIsPlaced(false);
      pdf.current?.goTo(number);
      return;
    }
    pdf.current?.goTo(number, zonesOf(target));
    let isCurrent = true;
    isWhereItWasRead(page, target).then(
      (found) => isCurrent && setIsPlaced(found),
      () => isCurrent && setIsPlaced(false),
    );
    return () => {
      isCurrent = false;
    };
  }, [target, isPdfOpen]);

  const choose = useCallback((target: Target | null) => {
    // A new object each time: choosing the same passage again brings its page back.
    setTarget(target && { ...target });
    if (target) setSide("page");
  }, []);

  const refuse = useCallback((error: unknown) => {
    setFailure(
      error instanceof WrongFileError
        ? {
            code: "pdf_changed",
            message:
              "Le PDF reçu n’est pas celui qui a été importé. Aplomb ne l’affiche pas, car les " +
              "positions des passages seraient fausses.",
          }
        : failureOf(error),
    );
  }, []);

  if (failure) {
    return (
      <Shell>
        <section className="message">
          <h1 tabIndex={-1}>Impossible d’ouvrir cet article</h1>
          <Failure failure={failure} />
          <Link href="/" className="button button--main">
            Revenir à l’accueil
          </Link>
        </section>
      </Shell>
    );
  }
  if (!article) return null;
  const chosenPage = target?.passage.page;
  const marked = target?.kind === "unsure" ? null : target;
  // A thread leads to a proof, or to the figure the reader looks for. Never to a near passage.
  const isLed = marked && (marked.kind === "proof" || !!marked.figures?.length);
  const ledPage = isLed && isPlaced ? pdf.current?.page(marked.passage.page) : undefined;

  return (
    <div className="reader">
      <header className="reader__bar">
        <Wordmark />
        <div className="reader__title">
          <h1 tabIndex={-1} title={article.title}>
            {article.title}
          </h1>
          <p>
            {article.arxiv_id}, version {article.version}
          </p>
        </div>
        <button type="button" className="reader__sheet" onClick={() => setIsSheetOpen(true)}>
          Fiche d’identité
        </button>
        <nav aria-label="Principale">
          <Link href="/bibliotheque">Bibliothèque</Link>
        </nav>
      </header>
      <div className="reader__sides">
        <button type="button" aria-pressed={side === "ask"} onClick={() => setSide("ask")}>
          Questions
        </button>
        <button type="button" aria-pressed={side === "page"} onClick={() => setSide("page")}>
          Article
        </button>
      </div>
      <main className="reader__body" data-side={side} ref={body}>
        <section className="reader__ask" aria-label="Questions">
          <AskPanel
            article={article}
            target={target}
            isPlaced={isPlaced}
            onChoose={choose}
            onUnfold={() => setIsUnfolded(true)}
          />
        </section>
        <div className="reader__rail" aria-hidden="true" />
        <div className="reader__main">
          <div className="reader__tools">
            <PageField page={page} count={article.page_count} onGo={(p) => pdf.current?.goTo(p)} />
            <fieldset className="zoom">
              <legend className="visually-hidden">Zoom</legend>
              <button
                type="button"
                aria-label="Réduire"
                disabled={scale <= ZOOMS[0] + 0.01}
                onClick={() => setZoom(ZOOMS.findLast((step) => step < scale - 0.01) ?? ZOOMS[0])}
              >
                −
              </button>
              <output aria-label="Niveau de zoom">{Math.round(scale * 100)} %</output>
              <button
                type="button"
                aria-label="Agrandir"
                disabled={scale >= 2.99}
                onClick={() => setZoom(ZOOMS.find((step) => step > scale + 0.01) ?? 3)}
              >
                +
              </button>
              <button type="button" aria-pressed={zoom === null} onClick={() => setZoom(null)}>
                Largeur
              </button>
            </fieldset>
          </div>
          <p className="visually-hidden" role="status">
            {isPlaced &&
              (target?.kind === "proof"
                ? `Preuve surlignée, page ${chosenPage}.`
                : `Passage surligné, page ${chosenPage}.`)}
          </p>
          <p className="reader__doubt" role="status">
            {target?.kind === "unsure" && (
              <>
                <strong>Chiffre non contrôlé.</strong> Lis-le directement page {chosenPage}&nbsp;:
                Aplomb ne surligne rien.
              </>
            )}
            {target && target.kind !== "unsure" && isPlaced === false && (
              <>
                <strong>Position incertaine.</strong> Le passage est à la page {chosenPage}, mais
                Aplomb n’est pas sûr de l’endroit exact&nbsp;: il ne surligne rien.
              </>
            )}
          </p>
          <div className="ruler" aria-hidden="true" />
          <PdfView
            ref={pdf}
            articleId={article.id}
            sha256={article.sha256}
            initialPage={article.last_page}
            zoom={zoom}
            onScale={setScale}
            onZoom={setZoom}
            onPage={setPage}
            onError={refuse}
            onOpen={() => setIsPdfOpen(true)}
            overlay={(sheet, scale) =>
              marked && isPlaced && sheet.pageNumber === chosenPage ? (
                <Mark
                  passage={marked.passage}
                  figures={marked.figures}
                  isProof={marked.kind === "proof"}
                  page={sheet}
                  scale={scale}
                />
              ) : null
            }
          />
        </div>
        {marked && ledPage && (
          <Thread
            key={`${marked.passage.id} ${marked.figures?.[0]}`}
            body={body}
            page={ledPage}
            previous={pdf.current?.page(ledPage.pageNumber - 1)}
            scale={(scale * 96) / 72}
            isCell={marked.passage.kind === "table" && !!marked.figures?.length}
            isDashed={marked.kind === "proof" && marked.isDashed}
          />
        )}
      </main>
      {isUnfolded && target?.kind === "proof" && ledPage && (
        <Unfolded target={target} page={ledPage} onClose={() => setIsUnfolded(false)} />
      )}
      {isSheetOpen && <IdentityDialog id={article.id} onClose={() => setIsSheetOpen(false)} />}
    </div>
  );
}
