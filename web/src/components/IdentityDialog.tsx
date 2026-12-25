import { type ReactNode, useEffect, useRef, useState } from "react";
import { api, type Failure as FailureData, failureOf, type Sheet } from "../api";
import { navigate } from "../router";
import { Failure } from "./Failure";

const day = new Intl.DateTimeFormat("fr-FR", { dateStyle: "long", timeZone: "UTC" });
const moment = new Intl.DateTimeFormat("fr-FR", { dateStyle: "long", timeStyle: "short" });

/** arXiv dates are given in universal time. An unreadable one is not guessed. */
function on(date: string): string {
  const time = Date.parse(date);
  return Number.isNaN(time) ? "date non vérifiée" : `du ${day.format(time)}`;
}

const at = (date: string) => moment.format(Date.parse(date));

const UNKNOWN = "Non vérifié";

function Source({
  title,
  origin,
  children,
}: {
  title: string;
  origin: string;
  children: ReactNode;
}) {
  return (
    <section>
      <h3>{title}</h3>
      <p className="sheet__origin">{origin}</p>
      <dl>{children}</dl>
    </section>
  );
}

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function withdrawal(sheet: Sheet): string {
  const { versions } = sheet.identity;
  if (!versions) return UNKNOWN;
  if (!versions.some((v) => v.number === sheet.version))
    return `${UNKNOWN}\u00a0: l’historique reçu ne contient pas la version ${sheet.version}.`;
  const last = versions[versions.length - 1];
  if (last.withdrawn && last.number > sheet.version)
    return (
      `arXiv signale l’article comme retiré depuis la version ${last.number}. ` +
      "La raison est normalement dans la notice de cette version, qu’Aplomb n’a pas consultée."
    );
  const gone = versions.filter((v) => v.withdrawn).map((v) => v.number);
  if (gone.length === 0) return "arXiv n’en signalait aucun à cette date.";
  if (gone.includes(sheet.version))
    return `La version ${sheet.version}, celle que tu lis, est retirée.`;
  return gone.length === 1
    ? `La version ${gone[0]} est retirée.`
    : `Les versions ${gone.join(", ")} sont retirées.`;
}

function Facts({ sheet }: { sheet: Sheet }) {
  const { record, versions, stamp } = sheet.identity;
  const newest = versions?.at(-1);
  const canUpdate = newest && newest.number > sheet.version && !newest.withdrawn;
  const [failure, setFailure] = useState<FailureData | null>(null);

  async function importNewest(number: number) {
    try {
      const job = await api.startImport(`${sheet.arxiv_id}v${number}`);
      navigate(`/import/${job.id}`);
    } catch (error) {
      setFailure(failureOf(error));
    }
  }

  return (
    <>
      <Source
        title="Notice de l’article"
        origin={`Source\u00a0: arXiv, notice de ${sheet.arxiv_id}v${sheet.version}, consultée le ${at(
          sheet.identity.record_checked_at,
        )}.`}
      >
        <Fact name="Titre">
          <span lang="en">{record.title}</span>
        </Fact>
        <Fact name="Auteurs">{record.authors.join(", ") || UNKNOWN}</Fact>
        <Fact name="Version lue">
          Version {sheet.version}, {on(record.version_date)}
        </Fact>
        <Fact name="Commentaire des auteurs">
          {record.comment ? (
            <q lang="en">{record.comment}</q>
          ) : (
            `${UNKNOWN}\u00a0: la notice n’en contient pas.`
          )}
        </Fact>
      </Source>
      <Source
        title="Versions"
        origin={
          sheet.identity.versions_checked_at
            ? `Source : arXiv, historique des versions, consulté le ${at(
                sheet.identity.versions_checked_at,
              )}.`
            : "arXiv n’a pas donné l’historique des versions."
        }
      >
        <Fact name="Historique">
          {versions ? (
            <ul>
              {versions.map((version) => (
                <li key={version.number}>
                  Version {version.number}, {on(version.date)}
                  {version.number === sheet.version && ", celle que tu lis"}
                  {version.withdrawn && ", retirée"}
                </li>
              ))}
            </ul>
          ) : (
            UNKNOWN
          )}
          {canUpdate && (
            <button
              type="button"
              className="button button--quiet"
              onClick={() => importNewest(newest.number)}
            >
              Importer la version {newest.number}
            </button>
          )}
          {failure && <Failure failure={failure} />}
        </Fact>
        <Fact name="Retrait">{withdrawal(sheet)}</Fact>
      </Source>
      <Source
        title="Fichier"
        origin={`Source\u00a0: le PDF enregistré sur cette machine le ${at(sheet.imported_at)}.`}
      >
        <Fact name="Repère imprimé">
          {stamp ? `arXiv:${stamp}` : `${UNKNOWN} : aucun repère arXiv lu en première page.`}
        </Fact>
        <Fact name="Pages">{sheet.page_count}</Fact>
      </Source>
    </>
  );
}

export function IdentityDialog({ id, onClose }: { id: number; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [failure, setFailure] = useState<FailureData | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [said, setSaid] = useState("");

  useEffect(() => {
    dialog.current?.showModal();
    const request = new AbortController();
    api
      .identity(id, request.signal)
      .then(setSheet)
      .catch((error) => request.signal.aborted || setFailure(failureOf(error)));
    return () => request.abort();
  }, [id]);

  async function refresh() {
    if (isBusy || !sheet) return;
    setIsBusy(true);
    setFailure(null);
    setSaid("Consultation d’arXiv en cours…");
    try {
      const fresh = await api.refreshIdentity(id);
      setSheet(fresh);
      setSaid(
        fresh.identity.versions_checked_at !== fresh.identity.record_checked_at
          ? "Notice actualisée. arXiv n’a pas donné l’historique des versions."
          : "Fiche actualisée.",
      );
    } catch (error) {
      setFailure(failureOf(error));
      setSaid("");
    }
    setIsBusy(false);
  }

  return (
    <dialog ref={dialog} className="dialog sheet" aria-labelledby="sheet-title" onClose={onClose}>
      <div className="sheet__head">
        <h2 id="sheet-title">Fiche d’identité</h2>
        <button
          type="button"
          className="button button--quiet"
          onClick={() => dialog.current?.close()}
        >
          Fermer
        </button>
      </div>
      <p className="sheet__notice">
        arXiv diffuse des prépublications. Y figurer ne prouve pas une relecture par des pairs.
      </p>
      {sheet && <Facts sheet={sheet} />}
      {failure && <Failure failure={failure} />}
      <div className="dialog__actions">
        <p role="status">{said}</p>
        <button
          type="button"
          className="button button--dark"
          onClick={refresh}
          aria-disabled={isBusy || !sheet}
        >
          Actualiser depuis arXiv
        </button>
      </div>
    </dialog>
  );
}
