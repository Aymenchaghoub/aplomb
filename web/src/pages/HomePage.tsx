import { useEffect, useState } from "react";
import { type Article, api, type Failure as FailureData, failureOf } from "../api";
import { Failure } from "../components/Failure";
import { ImportForm } from "../components/ImportForm";
import { SetAsideNotice } from "../components/SetAsideNotice";
import { Sheets } from "../components/Sheets";
import { Shell } from "../components/Shell";
import { Link } from "../router";

const byLastReading = (a: Article, b: Article) =>
  (b.opened_at ?? b.imported_at).localeCompare(a.opened_at ?? a.imported_at);

export function HomePage() {
  const [articles, setArticles] = useState<Article[]>([]);
  const [failure, setFailure] = useState<FailureData | null>(null);

  useEffect(() => {
    document.title = "Aplomb";
    const request = new AbortController();
    api
      .articles(request.signal)
      .then((found) => setArticles(found.sort(byLastReading)))
      .catch((error) => request.signal.aborted || setFailure(failureOf(error)));
    return () => request.abort();
  }, []);

  return (
    <Shell>
      <section className="home hung">
        <div>
          <h1 tabIndex={-1}>Lis l’article. Vérifie sur la page.</h1>
          <p className="home__lead">
            Pose tes questions en français. Aplomb te montre où regarder dans l’article anglais,
            sans lire à ta place.
          </p>
          <ImportForm />
        </div>
        <Sheets />
      </section>
      {failure && <Failure failure={failure} />}
      <SetAsideNotice />
      {articles.length > 0 && (
        <section className="resume" aria-labelledby="resume-title">
          <h2 id="resume-title">Reprendre</h2>
          <ul>
            {articles.slice(0, 3).map((article) => (
              <li key={article.id}>
                <Link href={`/article/${article.id}`}>
                  <strong>{article.title}</strong>
                  <span>
                    Version {article.version}, page {article.last_page} sur {article.page_count}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          {articles.length > 3 && (
            <Link href="/bibliotheque" className="resume__all">
              Voir les {articles.length} articles
            </Link>
          )}
        </section>
      )}
    </Shell>
  );
}
