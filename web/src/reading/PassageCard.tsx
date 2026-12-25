import type { Passage } from "../api";

type Props = { passage: Passage; isChosen: boolean; onChoose: () => void };

export function PassageCard({ passage, isChosen, onChoose }: Props) {
  return (
    <button
      type="button"
      className="passage"
      aria-current={isChosen ? "true" : undefined}
      onClick={onChoose}
    >
      <span className="passage__place">
        Page {passage.page}
        {passage.section && (
          <>
            , <span lang="en">{passage.section}</span>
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
