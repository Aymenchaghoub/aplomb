import type { Passage } from "../api";

/** A table or a figure floats on its page: the section around it says nothing about it. */
const FLOATING = /^(Table|Figure|Fig\.|Algorithm)\s*[A-Z]?\d+/;

export const placeOf = ({ kind, section, text }: Passage) =>
  kind === "table" || kind === "caption" ? FLOATING.exec(text)?.[0] : section;

type Props = { passage: Passage; isChosen: boolean; onChoose: () => void };

export function PassageCard({ passage, isChosen, onChoose }: Props) {
  const place = placeOf(passage);
  const doubtful = [...new Set(passage.numbers.filter((n) => n.doubtful).map((n) => n.text))];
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
      {doubtful.length > 0 && (
        <span className="passage__doubt">
          Lecture douteuse&nbsp;: {doubtful.map((text) => `«\u00a0${text}\u00a0»`).join(", ")}. Lis{" "}
          {doubtful.length > 1 ? "ces nombres" : "ce nombre"} dans le PDF.
        </span>
      )}
      {passage.problem && (
        <span className="passage__doubt">
          Position incertaine&nbsp;: la page s’ouvre sans surlignage.
        </span>
      )}
    </button>
  );
}
