import { useEffect, useState } from "react";
import { api, type Failure as FailureData, failureOf, type ImportJob } from "../api";
import { Failure } from "../components/Failure";
import { ImportForm } from "../components/ImportForm";
import { EmptyPlumb } from "../components/Plumb";
import { Shell } from "../components/Shell";
import { Link, navigate } from "../router";

const RUNNING = ["waiting", "identity", "download", "reading", "saving"];

const TITLES: Record<string, string> = {
  wrong_article: "arXiv a renvoyé un autre article",
  no_text: "Ce PDF ne contient pas de texte",
  arxiv_unreachable: "arXiv ne répond pas",
  withdrawn: "Cette version a été retirée",
  no_pdf: "Cette version n’a pas de PDF",
  not_found: "Article introuvable",
  no_import: "Cet import n’existe plus",
};

const megabytes = (bytes: number) =>
  (bytes / 1e6).toLocaleString("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function describe(job: ImportJob): string {
  switch (job.state) {
    case "waiting":
      return "Un autre import est en cours. Celui-ci commence juste après.";
    case "identity":
      return "Aplomb demande à arXiv de quel article il s’agit.";
    case "download":
      return job.total
        ? `Téléchargement : ${megabytes(job.done)} Mo sur ${megabytes(job.total)} Mo.`
        : "Aplomb vérifie les versions, puis télécharge le PDF.";
    case "saving":
      return "Enregistrement dans ta bibliothèque.";
    default:
      return job.total ? `Lecture : page ${job.done} sur ${job.total}.` : "Lecture du PDF.";
  }
}

/** Share of the whole import, only used to place the plumb. The text gives the real figures. */
function depth(job: ImportJob): number {
  const share = job.total ? job.done / job.total : 0;
  if (job.state === "identity") return 0.08;
  if (job.state === "download") return 0.15 + 0.4 * share;
  if (job.state === "reading") return 0.55 + 0.45 * share;
  if (job.state === "saving") return 1;
  return 0;
}

function Progress({ job, onCancel }: { job: ImportJob; onCancel: () => void }) {
  const [isAsked, setIsAsked] = useState(false);
  const isSaving = job.state === "saving";
  const pages = job.state === "reading" ? Math.min(job.done, 60) : 0;
  return (
    <section className="importing">
      <div className="importing__text">
        <h1 tabIndex={-1}>{job.title ?? "Import en cours"}</h1>
        <p className="importing__reference">
          {job.version
            ? `${job.reference.replace(/v\d+$/, "")}, version ${job.version}`
            : job.reference}
        </p>
        <p role="status">{describe(job)}</p>
        <button
          type="button"
          className="button button--quiet"
          aria-disabled={isAsked || isSaving}
          onClick={() => {
            if (isAsked || isSaving) return;
            setIsAsked(true);
            onCancel();
          }}
        >
          {isAsked && !isSaving ? "Annulation en cours…" : "Annuler l’import"}
        </button>
        <p className="importing__note">
          {isSaving
            ? "La lecture est finie : il est trop tard pour annuler. Tu pourras supprimer l’article."
            : "Rien n’est enregistré tant que la lecture n’est pas finie."}
        </p>
      </div>
      <div className="plumbline" aria-hidden="true" style={{ "--depth": depth(job) }}>
        <div className="plumbline__thread" />
        <div className="plumbline__weight" />
        <div className="plumbline__stack">
          {Array.from({ length: pages }, (_, page) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: identical decorative pages
            <i key={page} />
          ))}
        </div>
      </div>
    </section>
  );
}

function Refused({ job, failure }: { job: ImportJob | null; failure: FailureData }) {
  const [again, setAgain] = useState<FailureData | null>(null);

  async function restart(reference: string) {
    try {
      const next = await api.startImport(reference);
      navigate(`/import/${next.id}`, { replace: true });
    } catch (error) {
      setAgain(failureOf(error));
    }
  }

  const retry = failure.code === "arxiv_unreachable" || failure.code === "no_import";
  return (
    <div className="hung">
      <section className="message">
        <h1 tabIndex={-1}>{TITLES[failure.code] ?? "L’import a échoué"}</h1>
        <Failure failure={again ?? failure} />
        {failure.comment && (
          <p>
            Commentaire des auteurs, cité tel quel&nbsp;: <q lang="en">{failure.comment}</q>
          </p>
        )}
        {failure.arxiv_id && !!failure.other_versions?.length && (
          <div className="versions">
            <p>Aplomb n’en choisit pas une autre à ta place. Versions disponibles&nbsp;:</p>
            <ul>
              {failure.other_versions.map((version) => (
                <li key={version}>
                  <button
                    type="button"
                    className="button button--quiet"
                    onClick={() => restart(`${failure.arxiv_id}v${version}`)}
                  >
                    Importer la version {version}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {retry && job && (
          <button
            type="button"
            className="button button--main"
            onClick={() => restart(job.reference)}
          >
            Réessayer
          </button>
        )}
        <ImportForm initial={retry ? "" : (job?.reference ?? "")} />
      </section>
      <EmptyPlumb className="plumb" />
    </div>
  );
}

export function ImportPage({ jobId }: { jobId: string }) {
  const [job, setJob] = useState<ImportJob | null>(null);
  const [failure, setFailure] = useState<FailureData | null>(null);

  useEffect(() => {
    document.title = "Import, Aplomb";
    const request = new AbortController();
    let timer = 0;
    async function follow() {
      try {
        const next = await api.importStatus(jobId, request.signal);
        setJob(next);
        if (next.state === "done" && !next.already_present) {
          navigate(`/article/${next.article_id}`, { replace: true });
        } else if (RUNNING.includes(next.state)) {
          timer = window.setTimeout(follow, 300);
        }
      } catch (error) {
        if (!request.signal.aborted) setFailure(failureOf(error));
      }
    }
    follow();
    return () => {
      request.abort();
      window.clearTimeout(timer);
    };
  }, [jobId]);

  async function cancel() {
    try {
      await api.cancelImport(jobId);
    } catch (error) {
      setFailure(failureOf(error));
    }
  }

  let content = null;
  if (failure) content = <Refused job={job} failure={failure} />;
  else if (job?.error) content = <Refused job={job} failure={job.error} />;
  else if (job?.state === "cancelled") {
    content = (
      <section className="message">
        <h1 tabIndex={-1}>Import annulé</h1>
        <p role="status">Rien n’a été enregistré.</p>
        <ImportForm initial={job.reference} />
      </section>
    );
  } else if (job?.state === "done" && job.already_present) {
    content = (
      <section className="message">
        <h1 tabIndex={-1}>Cet article est déjà dans ta bibliothèque</h1>
        <p role="status">
          {job.title}, version {job.version}. Aplomb garde ta copie et ta page de lecture, sans
          créer de doublon.
        </p>
        <Link href={`/article/${job.article_id}`} className="button button--main">
          Ouvrir l’article
        </Link>
      </section>
    );
  } else if (job && RUNNING.includes(job.state)) {
    content = <Progress job={job} onCancel={cancel} />;
  }
  return <Shell>{content}</Shell>;
}
