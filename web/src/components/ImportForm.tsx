import { type FormEvent, useId, useRef, useState } from "react";
import { api, type Failure as FailureData, failureOf } from "../api";
import { navigate } from "../router";

export function ImportForm({ initial = "" }: { initial?: string }) {
  const [text, setText] = useState(initial);
  const [failure, setFailure] = useState<FailureData | null>(null);
  const [sending, setSending] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const id = useId();

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (sending) return;
    if (!text.trim()) {
      setFailure({ code: "empty", message: "Colle d’abord un lien ou un identifiant arXiv." });
      input.current?.focus();
      return;
    }
    setSending(true);
    setFailure(null);
    try {
      const job = await api.startImport(text);
      navigate(`/import/${job.id}`);
    } catch (error) {
      setFailure(failureOf(error));
      setSending(false);
      input.current?.focus();
    }
  }

  return (
    <form className="import-form" onSubmit={submit} noValidate>
      <label htmlFor={id}>Lien ou identifiant arXiv</label>
      <div className="import-form__row">
        <input
          id={id}
          ref={input}
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="arxiv.org/abs/1706.03762"
          autoComplete="off"
          spellCheck={false}
          maxLength={300}
          aria-invalid={failure !== null}
          aria-describedby={failure ? `${id}-error` : `${id}-help`}
        />
        <button type="submit" className="button button--main" aria-disabled={sending}>
          Importer
        </button>
      </div>
      {failure ? (
        <p id={`${id}-error`} className="import-form__error" role="alert">
          {failure.message}
        </p>
      ) : (
        <p id={`${id}-help`} className="import-form__help">
          Sans numéro de version, Aplomb importe la dernière et te l’indique.
        </p>
      )}
    </form>
  );
}
