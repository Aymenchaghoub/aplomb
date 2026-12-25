import type { Passage } from "../api";

/** A table or a figure floats on its page: the section around it says nothing about it. */
const FLOATING = /^(Table|Figure|Fig\.|Algorithm)\s*[A-Z]?\d+/;

const placeOf = ({ kind, section, text }: Passage) =>
  kind === "table" || kind === "caption" ? FLOATING.exec(text)?.[0] : section;

type Props = { passage: Passage; isChosen: boolean; onChoose: () => void };

export function PassageCard({ passage, isChosen, onChoose }: Props) {
  const place = placeOf(passage);
  return (
    <button
      type="button"
      className="passage"
      aria-current={isChosen ? "true" : undefined}
      onClick={onChoose}
    >
      <span className="passage__place">
        Page {passage.page}
        {place && (
          <>
            , <span lang="en">{place}</span>
          </>
        )}
      </span>
      <span className="passage__text" lang="en">
        {passage.text}
      </span>
      {passage.problem && (
        <span className="passage__doubt">
          Position incertaine : la page s’ouvre sans surlignage.
        </span>
      )}
    </button>
  );
}
