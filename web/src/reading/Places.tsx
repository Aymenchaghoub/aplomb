import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import {
  api,
  type Failure as FailureData,
  type Places as Found,
  failureOf,
  type Place,
} from "../api";
import { Failure } from "../components/Failure";
import { placeOf } from "./PassageCard";
import type { Target } from "./target";

type Props = { articleId: number; target: Target | null; onChoose: (target: Target) => void };

/** A doubtful reading opens the page alone. A number in letters has no frame, only its passage. */
const targetOf = ({ passage, problem, rects, place, value }: Place): Target =>
  problem
    ? { kind: "unsure", passage }
    : { kind: "near", passage, figures: rects, expected: place === null ? null : value };

const said = ({ total, places }: Found) => {
  if (!total)
    return (
      "Aplomb n’a pas trouvé ce nombre dans le texte et les tableaux qu’il a pu lire. " +
      "Il peut être dans une figure, une formule, ou écrit autrement."
    );
  if (total > places.length) return `${total} endroits. Voici les ${places.length} premiers.`;
  return total > 1 ? `${total} endroits` : "1 endroit";
};

/** « Où est ce chiffre ? »: no model, no answer, only the places where a number is printed. */
export function Places({ articleId, target, onChoose }: Props) {
  const id = useId();
  const [draft, setDraft] = useState("");
  const [found, setFound] = useState<Found | null>(null);
  const [chosen, setChosen] = useState<number | null>(null);
  const [failure, setFailure] = useState<FailureData | null>(null);
  const request = useRef<AbortController | null>(null);

  useEffect(() => () => request.current?.abort(), []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    request.current?.abort();
    const mine = new AbortController();
    request.current = mine;
    setFailure(null);
    setFound(null);
    setChosen(null);
    try {
      const places = await api.places(articleId, draft, mine.signal);
      if (!mine.signal.aborted) setFound(places);
    } catch (error) {
      if (!mine.signal.aborted) setFailure(failureOf(error));
    }
  }

  return (
    <details className="glossary">
      <summary>
        <h2>Où est ce chiffre&nbsp;?</h2>
      </summary>
      <p className="tools__note">
        Aplomb montre où l’article imprime un nombre. Il ne dit pas si ce nombre est juste.
      </p>
      <form className="places__form" onSubmit={submit}>
        <label htmlFor={id}>Nombre à retrouver</label>
        <input
          id={id}
          type="text"
          autoComplete="off"
          maxLength={60}
          value={draft}
          placeholder="41,8"
          onChange={(event) => setDraft(event.target.value)}
        />
        <button type="submit" className="button button--quiet" disabled={!draft.trim()}>
          Retrouver
        </button>
      </form>
      <p role="status" className="tools__note">
        {found && said(found)}
      </p>
      {failure && <Failure failure={failure} />}
      {found && found.places.length > 0 && (
        <ol className="places">
          {found.places.map((place, rank) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: the list is replaced as a whole
            <li key={rank}>
              <button
                type="button"
                className="passage"
                aria-current={target !== null && chosen === rank ? "true" : undefined}
                onClick={() => {
                  setChosen(rank);
                  onChoose(targetOf(place));
                }}
              >
                <span className="passage__place">
                  Page {place.passage.page}
                  {placeOf(place.passage) && (
                    <>
                      , <span lang="en">{placeOf(place.passage)}</span>
                    </>
                  )}
                </span>
                <span lang="en">
                  {place.place && `${place.place}\u00a0: `}
                  {place.sentence || <strong>{place.value}</strong>}
                </span>
                {place.problem && (
                  <span className="passage__doubt">
                    {place.problem}&nbsp;: lis ce nombre dans le PDF.
                  </span>
                )}
              </button>
            </li>
          ))}
        </ol>
      )}
    </details>
  );
}
