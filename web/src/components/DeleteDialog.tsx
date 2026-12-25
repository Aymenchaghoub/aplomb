import { useEffect, useRef, useState } from "react";
import { type Article, api, type Failure as FailureData, failureOf } from "../api";
import { Failure } from "./Failure";

export function DeleteDialog({
  article,
  onKeep,
  onDeleted,
}: {
  article: Article;
  onKeep: () => void;
  onDeleted: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [failure, setFailure] = useState<FailureData | null>(null);

  useEffect(() => dialog.current?.showModal(), []);

  async function erase() {
    if (isBusy) return;
    setIsBusy(true);
    try {
      await api.deleteArticle(article.id);
      onDeleted();
    } catch (error) {
      const reason = failureOf(error);
      // Already deleted from another tab: the wish is granted.
      if (reason.code === "no_article") {
        onDeleted();
        return;
      }
      setFailure(reason);
      setIsBusy(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      className="dialog"
      aria-labelledby="delete-title"
      aria-describedby="delete-text"
      onCancel={(event) => {
        event.preventDefault();
        if (!isBusy) onKeep();
      }}
    >
      <h2 id="delete-title">Supprimer cet article&nbsp;?</h2>
      <p id="delete-text">
        <strong lang="en">{article.title}</strong>, version {article.version}. Son PDF, ses
        passages, tes questions, leurs réponses rédigées et ta page de lecture seront effacés de
        cette machine. Tu pourras l’importer de nouveau tant qu’arXiv propose cette version.
      </p>
      {failure && <Failure failure={failure} />}
      <div className="dialog__actions">
        <button
          type="button"
          className="button button--quiet"
          onClick={() => isBusy || onKeep()}
          aria-disabled={isBusy}
        >
          Garder
        </button>
        <button
          type="button"
          className="button button--dark"
          onClick={erase}
          aria-disabled={isBusy}
        >
          Supprimer
        </button>
      </div>
    </dialog>
  );
}
