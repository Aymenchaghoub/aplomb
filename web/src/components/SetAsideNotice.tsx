import { useEffect, useState } from "react";
import { api, type Failure as FailureData, failureOf, type SetAside } from "../api";
import { navigate } from "../router";
import { Failure } from "./Failure";

/** Shown only if some PDFs have no article: the database was lost, or an older one came back. */
export function SetAsideNotice() {
  const [aside, setAside] = useState<SetAside | null>(null);
  const [failure, setFailure] = useState<FailureData | null>(null);
  const [isSending, setIsSending] = useState(false);

  useEffect(() => {
    const request = new AbortController();
    api
      .setAside(request.signal)
      .then(setAside)
      .catch((error) => request.signal.aborted || setFailure(failureOf(error)));
    return () => request.abort();
  }, []);

  async function restore(reference: string) {
    if (isSending) return;
    setIsSending(true);
    setFailure(null);
    try {
      navigate(`/import/${(await api.startImport(reference)).id}`);
    } catch (error) {
      setFailure(failureOf(error));
      setIsSending(false);
    }
  }

  if (!aside?.pdfs.length) return failure && <Failure failure={failure} />;
  const count = aside.pdfs.length;
  return (
    <section className="aside" aria-labelledby="aside-title">
      <h2 id="aside-title">{count > 1 ? `${count} PDF mis de côté` : "1 PDF mis de côté"}</h2>
      <p>
        Ta bibliothèque ne {count > 1 ? "les" : "le"} connaît pas. Cela arrive quand sa base est
        perdue, ou remplacée par une plus ancienne. Aplomb ne supprime rien dans ce dossier&nbsp;:
      </p>
      <p className="aside__folder">{aside.folder}</p>
      <p>
        Tu as une sauvegarde de la base&nbsp;? Remets-la en place et relance Aplomb&nbsp;: les PDF
        reviennent avec tes marque-pages et tes questions. Sinon, restaure-les ici, un par un, avec
        une connexion à arXiv. Les marque-pages et les questions, eux, ne reviendront pas.
      </p>
      {failure && <Failure failure={failure} />}
      <ul>
        {aside.pdfs.map(({ name, reference, is_present }) => (
          <li key={name}>
            <span>{reference ? `arXiv ${reference}` : name}</span>
            {is_present ? (
              <span>Déjà dans ta bibliothèque</span>
            ) : reference ? (
              <button
                type="button"
                className="button button--quiet"
                aria-disabled={isSending}
                aria-label={`Restaurer arXiv ${reference}`}
                onClick={() => restore(reference)}
              >
                Restaurer
              </button>
            ) : (
              <span>Article non reconnu. Ouvre le fichier, puis importe l’article.</span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
