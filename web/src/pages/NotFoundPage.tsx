import { Shell } from "../components/Shell";
import { Link } from "../router";

export function NotFoundPage() {
  return (
    <Shell>
      <div className="message">
        <h1 tabIndex={-1}>Cette page n’existe pas</h1>
        <Link href="/" className="button button--main">
          Revenir à l’accueil
        </Link>
      </div>
    </Shell>
  );
}
