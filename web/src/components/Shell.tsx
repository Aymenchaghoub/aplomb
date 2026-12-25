import type { ReactNode } from "react";
import { Link, usePath } from "../router";
import { WEIGHT } from "./Plumb";

export function Wordmark() {
  return (
    <Link href="/" className="wordmark" aria-label="Aplomb, accueil">
      <svg viewBox="0 0 20 42" aria-hidden="true">
        <path className="wordmark__thread" d="M10 0V14" />
        <path className="wordmark__weight" d={WEIGHT} />
      </svg>
      Aplomb
    </Link>
  );
}

/** Large green surface of the home, library and import screens. */
export function Shell({ children }: { children: ReactNode }) {
  const path = usePath();
  const isLibrary = path === "/bibliotheque";
  return (
    <div className="shell">
      <header className="shell__bar" data-stays={isLibrary || undefined}>
        <Wordmark />
        {isLibrary && (
          <Link href="/" className="button button--main">
            Importer un article
          </Link>
        )}
        <nav aria-label="Principale">
          <Link href="/bibliotheque" aria-current={isLibrary ? "page" : undefined}>
            Bibliothèque
          </Link>
        </nav>
      </header>
      <main>{children}</main>
      <footer className="shell__foot">
        <p>
          arXiv diffuse des prépublications. Y figurer ne prouve pas une relecture par des pairs.
        </p>
        <p lang="en">Thank you to arXiv for use of its open access interoperability.</p>
      </footer>
    </div>
  );
}
