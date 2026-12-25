import { type KeyboardEvent, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { type Article, api, type Failure as FailureData, failureOf } from "../api";
import { DeleteDialog } from "../components/DeleteDialog";
import { Failure } from "../components/Failure";
import { ImportForm } from "../components/ImportForm";
import { SetAsideNotice } from "../components/SetAsideNotice";
import { Shell } from "../components/Shell";
import { Slab } from "../components/Slab";

const SORTS = {
  lecture: "Dernière lecture",
  import: "Date d’import",
  titre: "Titre",
  pages: "Nombre de pages",
};
type Sort = keyof typeof SORTS;

const compare: Record<Sort, (a: Article, b: Article) => number> = {
  lecture: (a, b) => (b.opened_at ?? "").localeCompare(a.opened_at ?? "") || compare.import(a, b),
  import: (a, b) => b.imported_at.localeCompare(a.imported_at) || b.id - a.id,
  titre: (a, b) => a.title.localeCompare(b.title, "fr") || b.version - a.version,
  pages: (a, b) => b.page_count - a.page_count || compare.titre(a, b),
};

/** Where the reader was, kept while the tab is open. */
type Place = { search: string; sort: Sort; scroll: number; article: number | null };
const KEY = "aplomb:bibliotheque";
const START: Place = { search: "", sort: "lecture", scroll: 0, article: null };

function savedPlace(): Place {
  try {
    const saved = { ...START, ...JSON.parse(window.sessionStorage.getItem(KEY) ?? "{}") };
    return saved.sort in SORTS ? saved : START;
  } catch {
    return START;
  }
}

const plain = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

function matches(article: Article, search: string): boolean {
  const text = plain([article.title, ...article.authors, article.arxiv_id].join(" "));
  return plain(search)
    .split(/\s+/)
    .every((word) => text.includes(word));
}

const count = (n: number) => `${n} article${n > 1 ? "s" : ""}`;

export function LibraryPage() {
  const [start] = useState(savedPlace);
  const place = useRef(start);
  const [articles, setArticles] = useState<Article[] | null>(null);
  const [failure, setFailure] = useState<FailureData | null>(null);
  const [search, setSearch] = useState(start.search);
  const [sort, setSort] = useState(start.sort);
  const [current, setCurrent] = useState(start.article);
  const [toDelete, setToDelete] = useState<Article | null>(null);
  const [said, setSaid] = useState("");
  const list = useRef<HTMLUListElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const wanted = useDeferredValue(search.trim());

  useEffect(() => {
    document.title = "Bibliothèque, Aplomb";
    const request = new AbortController();
    api
      .articles(request.signal)
      .then(setArticles)
      .catch((error) => request.signal.aborted || setFailure(failureOf(error)));
    return () => request.abort();
  }, []);

  const shown = useMemo(
    () => (articles ?? []).filter((a) => matches(a, wanted)).sort(compare[sort]),
    [articles, wanted, sort],
  );

  const isLoaded = articles !== null;
  useEffect(() => {
    if (!isLoaded) return;
    window.scrollTo(0, start.scroll);
    if (start.article !== null) focusArticle(list.current, start.article);
    const follow = () => {
      place.current.scroll = window.scrollY;
    };
    window.addEventListener("scroll", follow, { passive: true });
    return () => {
      window.removeEventListener("scroll", follow);
      window.sessionStorage.setItem(KEY, JSON.stringify(place.current));
    };
  }, [isLoaded, start]);

  useEffect(() => {
    place.current = { ...place.current, search, sort, article: current };
    window.sessionStorage.setItem(KEY, JSON.stringify(place.current));
  }, [search, sort, current]);

  // One Tab stop for the whole pile: the arrows go from one article to the next.
  const reachable = shown.some((a) => a.id === current) ? current : shown[0]?.id;

  function move(event: KeyboardEvent<HTMLUListElement>) {
    const from = shown.findIndex((a) => a.id === reachable);
    const to = { ArrowDown: from + 1, ArrowUp: from - 1, Home: 0, End: shown.length - 1 }[
      event.key
    ];
    if (to === undefined || !(event.target as HTMLElement).closest(".slab__link")) return;
    event.preventDefault();
    const next = shown[Math.max(0, Math.min(to, shown.length - 1))];
    setCurrent(next.id);
    focusArticle(list.current, next.id, true);
  }

  // The focus moves once the confirmation has left the page: before that, nothing else can take it.
  const awaiting = useRef<{ article: number | null } | null>(null);
  useEffect(() => {
    if (toDelete || !awaiting.current) return;
    const { article } = awaiting.current;
    awaiting.current = null;
    if (article === null) (field.current ?? document.querySelector("h1"))?.focus();
    else focusArticle(list.current, article);
  });

  function forget(deleted: Article) {
    const at = shown.findIndex((a) => a.id === deleted.id);
    const next = shown[at + 1] ?? shown[at - 1];
    setArticles((all) => (all ?? []).filter((a) => a.id !== deleted.id));
    setToDelete(null);
    setCurrent(next?.id ?? null);
    setSaid(`«\u00a0${deleted.title}\u00a0» est supprimé.`);
    awaiting.current = { article: next?.id ?? null };
  }

  if (failure) {
    return (
      <Shell>
        <section className="message">
          <h1 tabIndex={-1}>Bibliothèque</h1>
          <Failure failure={failure} />
        </section>
      </Shell>
    );
  }
  if (articles === null) {
    return (
      <Shell>
        <h1 tabIndex={-1} className="library__title">
          Bibliothèque
        </h1>
      </Shell>
    );
  }
  if (articles.length === 0) {
    return (
      <Shell>
        <section className="message">
          <h1 tabIndex={-1}>Ta bibliothèque est vide</h1>
          <p>Importe un premier article&nbsp;: il restera lisible ici, même sans connexion.</p>
          <ImportForm />
          <p role="status" className="visually-hidden">
            {said}
          </p>
        </section>
        <SetAsideNotice />
      </Shell>
    );
  }

  return (
    <Shell>
      <div className="library__head">
        <h1 tabIndex={-1} className="library__title">
          Bibliothèque
        </h1>
        <search className="library__tools">
          <label>
            <span>Chercher un titre ou un auteur</span>
            <input
              ref={field}
              type="search"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setSaid("");
              }}
            />
          </label>
          <label>
            <span>Trier par</span>
            <select
              value={sort}
              onChange={(event) => {
                setSort(event.target.value as Sort);
                setSaid("");
              }}
            >
              {Object.entries(SORTS).map(([value, name]) => (
                <option key={value} value={value}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        </search>
      </div>
      <p role="status" className="library__count">
        {said && <span className="visually-hidden">{said} </span>}
        {wanted ? `${count(shown.length)} sur ${articles.length}` : count(articles.length)}
      </p>
      {shown.length === 0 ? (
        <div className="library__none">
          <p>Aucun article ne correspond à «&nbsp;{wanted}&nbsp;».</p>
          <button
            type="button"
            className="button button--quiet"
            onClick={() => {
              setSearch("");
              field.current?.focus();
            }}
          >
            Effacer la recherche
          </button>
        </div>
      ) : (
        <>
          <p id="pile-help" className="visually-hidden">
            Les flèches haut et bas passent d’un article à l’autre.
          </p>
          <ul ref={list} className="pile" aria-describedby="pile-help" onKeyDown={move}>
            {shown.map((article) => (
              <Slab
                key={article.id}
                article={article}
                isReachable={article.id === reachable}
                onReach={() => setCurrent(article.id)}
                onDelete={() => setToDelete(article)}
              />
            ))}
          </ul>
        </>
      )}
      <SetAsideNotice />
      {toDelete && (
        <DeleteDialog
          article={toDelete}
          onKeep={() => {
            awaiting.current = { article: toDelete.id };
            setToDelete(null);
          }}
          onDeleted={() => forget(toDelete)}
        />
      )}
    </Shell>
  );
}

function focusArticle(list: HTMLUListElement | null, id: number, scroll = false) {
  const link = list?.querySelector<HTMLElement>(`[data-article="${id}"] .slab__link`);
  link?.focus({ preventScroll: true });
  if (scroll) link?.scrollIntoView({ block: "nearest" });
}
