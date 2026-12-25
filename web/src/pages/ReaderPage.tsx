import { type FormEvent, useCallback, useEffect, useId, useRef, useState } from "react";
import {
  type Article,
  api,
  type Box,
  type Failure as FailureData,
  failureOf,
  type Passage,
} from "../api";
import { Failure } from "../components/Failure";
import { IdentityDialog } from "../components/IdentityDialog";
import { type PdfHandle, PdfView, WrongFileError } from "../components/PdfView";
import { Shell, Wordmark } from "../components/Shell";
import { AskPanel } from "../reading/AskPanel";
import { NearMark } from "../reading/NearMark";
import { isInPlace } from "../reading/zone";
import { Link } from "../router";

/** The smallest zone that holds both. */
const around = (a: Box, b: Box): Box => [
  Math.min(a[0], b[0]),
  Math.min(a[1], b[1]),
  Math.max(a[2], b[2]),
  Math.max(a[3], b[3]),
];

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
  const [chosen, setChosen] = useState<Passage | null>(null);
  const [isPlaced, setIsPlaced] = useState<boolean | null>(null);
  const [isPdfOpen, setIsPdfOpen] = useState(false);
  const [side, setSide] = useState<"ask" | "page">("ask");
  const pdf = useRef<PdfHandle>(null);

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
    if (chosen && window.matchMedia("(max-width: 62rem)").matches) pdf.current?.focus();
  }, [chosen]);

  // The page opens at once. The highlight waits for the second reading of the zone.
  useEffect(() => {
    setIsPlaced(null);
    const page = chosen && isPdfOpen && pdf.current?.page(chosen.page);
    if (!chosen || !page) return;
    if (chosen.problem) {
      setIsPlaced(false);
      pdf.current?.goTo(chosen.page);
      return;
    }
    pdf.current?.goTo(chosen.page, chosen.rects.reduce(around));
    let isCurrent = true;
    isInPlace(page, chosen).then(
      (found) => isCurrent && setIsPlaced(found),
      () => isCurrent && setIsPlaced(false),
    );
    return () => {
      isCurrent = false;
    };
  }, [chosen, isPdfOpen]);

  const choose = useCallback((passage: Passage | null) => {
    // A new object each time: choosing the same passage again brings its page back.
    setChosen(passage && { ...passage });
    if (passage) setSide("page");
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
      <main className="reader__body" data-side={side}>
        <section className="reader__ask" aria-label="Questions">
          <AskPanel article={article} chosen={chosen} isPlaced={isPlaced} onChoose={choose} />
        </section>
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
            {chosen && isPlaced && `Passage entouré, page ${chosen.page}.`}
          </p>
          <p className="reader__doubt" role="status">
            {chosen && isPlaced === false && (
              <>
                <strong>Position incertaine.</strong> Le passage est à la page {chosen.page}, mais
                Aplomb n’est pas sûr de l’endroit exact : il ne surligne rien.
              </>
            )}
          </p>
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
              chosen && isPlaced && sheet.pageNumber === chosen.page ? (
                <NearMark passage={chosen} page={sheet} scale={scale} />
              ) : null
            }
          />
        </div>
      </main>
      {isSheetOpen && <IdentityDialog id={article.id} onClose={() => setIsSheetOpen(false)} />}
    </div>
  );
}
