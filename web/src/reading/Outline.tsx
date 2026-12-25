import { useEffect, useState } from "react";
import { api, type Failure as FailureData, failureOf, type Section } from "../api";
import { Failure } from "../components/Failure";
import type { Target } from "./target";

type Props = { articleId: number; target: Target | null; onChoose: (target: Target) => void };

/** The sections the import recognised. No model: a title here opens the page of its text. */
export function Outline({ articleId, target, onChoose }: Props) {
  const [sections, setSections] = useState<Section[] | null>(null);
  const [failure, setFailure] = useState<FailureData | null>(null);

  useEffect(() => {
    const request = new AbortController();
    api
      .outline(articleId, request.signal)
      .then(setSections)
      .catch((error) => request.signal.aborted || setFailure(failureOf(error)));
    return () => request.abort();
  }, [articleId]);

  return (
    <details className="fold">
      <summary>
        <h2>Plan de l’article</h2>
      </summary>
      <p className="tools__note">
        {sections?.length === 0
          ? "Aplomb n’a reconnu aucun titre dans ce PDF."
          : "Titres reconnus dans le PDF : il peut en manquer. Un titre ouvre la page où commence son texte."}
      </p>
      {failure && <Failure failure={failure} />}
      <ol className="outline">
        {sections?.map(({ title, passage }) => (
          <li key={passage.id}>
            <button
              type="button"
              aria-current={
                target?.kind === "near" && target.passage.id === passage.id ? "true" : undefined
              }
              onClick={() => onChoose({ kind: "near", passage })}
            >
              <span lang="en">{title}</span>
              <span className="outline__page">page {passage.page}</span>
            </button>
          </li>
        ))}
      </ol>
    </details>
  );
}
