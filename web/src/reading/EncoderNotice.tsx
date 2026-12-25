import { useCallback, useEffect, useRef, useState } from "react";
import { api, type EncoderStatus, type Failure as FailureData, failureOf } from "../api";
import { Failure } from "../components/Failure";

const size = (bytes: number) => `${Math.round(bytes / 1_000_000)} Mo`;

export type EncoderState = {
  status: EncoderStatus | null;
  failure: FailureData | null;
  isReady: boolean;
  reload: () => void;
  download: () => void;
  cancel: () => void;
};

export function useEncoder(): EncoderState {
  const [status, setStatus] = useState<EncoderStatus | null>(null);
  const [failure, setFailure] = useState<FailureData | null>(null);

  // Only the last request counts: a late answer to « Annuler » would hide a new download.
  const last = useRef<Promise<EncoderStatus> | null>(null);
  const follow = useCallback((answer: Promise<EncoderStatus>, signal?: AbortSignal) => {
    last.current = answer;
    const isStale = () => signal?.aborted || last.current !== answer;
    answer.then(
      (found) => {
        if (isStale()) return;
        setStatus(found);
        setFailure(null);
      },
      (error) => isStale() || setFailure(failureOf(error)),
    );
  }, []);

  const reload = useCallback(() => follow(api.encoder()), [follow]);

  useEffect(() => {
    const request = new AbortController();
    follow(api.encoder(request.signal), request.signal);
    return () => request.abort();
  }, [follow]);

  // Each answer asks for the next one, half a second later, as long as the download runs.
  useEffect(() => {
    if (status?.state !== "downloading") return;
    const request = new AbortController();
    const timer = window.setTimeout(() => follow(api.encoder(request.signal), request.signal), 500);
    return () => {
      window.clearTimeout(timer);
      request.abort();
    };
  }, [status, follow]);

  return {
    status,
    failure,
    isReady: status?.state === "ready",
    reload,
    download: () => follow(api.downloadEncoder()),
    cancel: () => follow(api.cancelEncoder()),
  };
}

export function EncoderNotice({ encoder }: { encoder: EncoderState }) {
  const { status, failure } = encoder;
  const title = useRef<HTMLHeadingElement>(null);
  if (failure)
    return (
      <Failure failure={failure}>
        <button type="button" className="button button--quiet" onClick={encoder.reload}>
          Réessayer
        </button>
      </Failure>
    );
  if (!status) return null;
  // Each button gives way to the other one: the focus waits on the title.
  const act = (action: () => void) => {
    title.current?.focus();
    action();
  };
  const share = Math.floor((100 * status.done) / status.total);
  return (
    <section className="notice" aria-labelledby="notice-title">
      <h2 id="notice-title" ref={title} tabIndex={-1}>
        Poser des questions sur l’article
      </h2>
      <p>
        Aplomb a besoin d’un modèle de langue pour comparer ta question aux passages. Il se
        télécharge une seule fois. Ensuite, la recherche marche sans connexion, et tes questions
        restent sur cette machine.
      </p>
      <dl>
        <div>
          <dt>Taille</dt>
          <dd>{size(status.total)}</dd>
        </div>
        <div>
          <dt>Source</dt>
          <dd>
            {status.source}, {status.name}, licence {status.licence}
          </dd>
        </div>
      </dl>
      {status.error && (
        <p className="notice__error" role="alert">
          {status.error}
        </p>
      )}
      {status.state === "downloading" ? (
        <>
          <label className="notice__progress">
            Téléchargement&nbsp;: {size(status.done)} sur {size(status.total)}
            <progress max={100} value={share} />
          </label>
          <button
            type="button"
            className="button button--quiet"
            onClick={() => act(encoder.cancel)}
          >
            Annuler
          </button>
        </>
      ) : (
        <button type="button" className="button button--main" onClick={() => act(encoder.download)}>
          Télécharger le modèle
        </button>
      )}
      <p className="notice__later">Tu peux lire l’article sans attendre.</p>
    </section>
  );
}
