import type { Answer, Box, Claim, Passage } from "../api";

export const STATUS: Record<Claim["status"], string> = {
  table: "Chiffre retrouvé dans le tableau",
  text: "Chiffre retrouvé dans le passage",
  two_values: "Deux valeurs dans l’article",
  to_check: "À vérifier dans le passage",
  uncheckable: "Chiffre non contrôlé",
};

/** What is shown on the page: a near passage, the proof of a claim, or a page to read alone. */
export type Target =
  | {
      kind: "near";
      passage: Passage;
      /** The number the reader looks for, framed in the passage. It proves nothing. */
      figures?: Box[];
      expected?: string | null;
    }
  | {
      kind: "proof";
      key: string;
      passage: Passage;
      /** The figures found again, framed on the page. None for a claim to check by reading. */
      figures: Box[];
      /** What the frame must hold, when the control read it in a table. */
      expected: string | null;
      /** The sentence itself has to be checked by reading: nothing in it was found again. */
      isDashed: boolean;
      sentence: string;
      status: string;
      /** The row, the column and the value read in the table. */
      cell: { place: string; value: string } | null;
    }
  /** A figure that could not be checked: the page opens with a warning, and nothing is marked. */
  | { kind: "unsure"; passage: Passage };

/** The place cited by a claim. Null if the passage is not in the answer. */
export function proofOf(answer: Answer, claim: Claim, key: string): Target | null {
  const passage = answer.passages.find((p) => p.id === claim.passage_id);
  if (!passage) return null;
  const { row, group, column, value } = claim.provenance;
  const expected = value ?? null;
  // The page is certain only if both the passage and the cell are.
  const problem = claim.place_is_sure ? passage.problem : passage.problem || "Position incertaine";
  return {
    kind: "proof",
    key,
    passage: { ...passage, problem },
    figures: claim.rects,
    expected,
    isDashed: claim.status === "to_check",
    sentence: claim.sentence,
    status: STATUS[claim.status],
    cell: value ? { place: [row, group, column].filter(Boolean).join(", "), value } : null,
  };
}

/** The other value of the article, printed in a sentence or in a table. */
export function otherOf(answer: Answer, claim: Claim, key: string): Target | null {
  const other = claim.other;
  const passage = answer.passages.find((p) => p.id === other?.passage_id);
  if (!other || !passage) return null;
  return {
    kind: "proof",
    key: `${key}-other`,
    passage,
    figures: other.rects,
    expected: other.table ? other.value : null,
    isDashed: false,
    sentence: claim.sentence,
    status: STATUS[claim.status],
    cell: other.place ? { place: other.place, value: other.value } : null,
  };
}
