import type { ReactNode } from "react";
import { Link } from "../router";

export function Wordmark() {
  return (
    <Link href="/" className="wordmark" aria-label="Aplomb, accueil">
      <svg viewBox="0 0 12 30" aria-hidden="true">
        <path d="M6 0v16" />
        <path d="M1.5 15h9L6 29z" />
      </svg>
      Aplomb
    </Link>
  );
}

/** Large green surface of the home, library and import screens. */
export function Shell({ children, actions }: { children: ReactNode; actions?: ReactNode }) {
  return (
    <div className="shell">
      <header className="shell__bar">
        <Wordmark />
        {actions}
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
