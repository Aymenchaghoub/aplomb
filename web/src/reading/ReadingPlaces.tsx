import { useId } from "react";
import type { Passage, Reading } from "../api";
import { placeOf } from "./PassageCard";
import type { Target } from "./target";

type Props = {
  question: string;
  reading: Reading;
  target: Target | null;
  onChoose: (target: Target) => void;
  onSearch: () => void;
};

/** Where to read for one of the six reading marks. The titles are the source, not a model. */
export function ReadingPlaces({ question, reading, target, onChoose, onSearch }: Props) {
  const id = useId();
  const { sections, tables, is_named } = reading;

  const place = (name: string, passage: Passage) => (
    <button
      type="button"
      aria-current={target?.passage === passage ? "true" : undefined}
      onClick={() => onChoose({ kind: "near", passage })}
    >
      <span lang="en">{name}</span>
      <span className="outline__page">page {passage.page}</span>
    </button>
  );

  return (
    <section className="near" aria-labelledby={id}>
      <h2 id={id}>Où lire dans l’article</h2>
      <p className="near__asked">Pour&nbsp;: «&nbsp;{question}&nbsp;»</p>
      <p className="near__note">
        D’après les titres de l’article. Ce sont des endroits à lire, pas des réponses.
        {!is_named && " Aucun titre n’en parle directement : ces sections sont les plus probables."}
      </p>
      <ul className="outline">
        {sections.map(({ title, passage }) => (
          <li key={`${title}-${passage.id}`}>{place(title, passage)}</li>
        ))}
      </ul>
      {tables.length > 0 && (
        <>
          <h3 className="near__tables">Tableaux de ces sections</h3>
          <ul className="outline">
            {tables.map((table) => (
              <li key={table.id}>{place(placeOf(table) ?? "Tableau", table)}</li>
            ))}
          </ul>
        </>
      )}
      <button type="button" className="button button--quiet near__search" onClick={onSearch}>
        Chercher dans tout l’article
      </button>
    </section>
  );
}
