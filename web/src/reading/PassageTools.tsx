import { useMemo, useState } from "react";
import type { Article, Passage } from "../api";
import { quotation, reference } from "./citation";
import { TermList } from "./Glossary";
import { termsIn } from "./glossary";

type Props = {
  article: Article;
  passage: Passage;
  /** Null while the second reading of the zone is not finished. */
  isPlaced: boolean | null;
};

/**
 * What can be done with the chosen passage: quote it, and understand its words. Both stay folded:
 * the next passages, just below, may be better ones.
 */
export function PassageTools({ article, passage, isPlaced }: Props) {
  const [said, setSaid] = useState("");
  const terms = useMemo(() => termsIn(passage.text), [passage.text]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(quotation(article, passage, isPlaced === true));
      setSaid("Extrait et référence copiés.");
    } catch {
      setSaid("La copie n’a pas marché. Sélectionne le texte de la référence à la main.");
    }
  }

  return (
    <div className="tools">
      <section aria-label="Citer ce passage">
        <button type="button" className="button button--quiet" onClick={copy}>
          Copier avec la référence
        </button>
        <p role="status" className="tools__said">
          {said}
        </p>
        {said && (
          <>
            <p className="tools__reference">{reference(article)}</p>
            <p className="tools__note">
              Référence APA d’après la notice arXiv. L’ordre nom et prénom est déduit&nbsp;:
              vérifie-le.
            </p>
          </>
        )}
      </section>
      {terms.length > 0 && (
        <details className="tools__words">
          <summary>
            <h3>Mots de ce passage</h3>
          </summary>
          <p className="tools__note">Explication d’Aplomb, absente de l’article.</p>
          <TermList terms={terms} />
        </details>
      )}
    </div>
  );
}
