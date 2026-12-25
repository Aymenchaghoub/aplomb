import { type ReactNode, useId, useRef } from "react";
import type { Answer, Article, Claim, Passage, Provenance } from "../api";
import { Failure } from "../components/Failure";
import { PassageTools } from "./PassageTools";
import { otherOf, proofOf, STATUS, type Target } from "./target";
import type { Writing } from "./useWriting";

const PLACES = {
  cell: "unité lue dans le tableau",
  header: "unité lue dans le tableau",
  caption: "unité lue dans la légende",
  passage: "unité lue dans le passage",
};

/** The sentence, with the figures that were found again. */
function Sentence({ claim }: { claim: Claim }) {
  const letters = Array.from(claim.sentence); // the server counts whole characters
  const parts: ReactNode[] = [];
  let from = 0;
  for (const { start, end } of claim.status === "to_check" ? [] : claim.figures) {
    parts.push(letters.slice(from, start).join(""));
    parts.push(<strong key={start}>{letters.slice(start, end).join("")}</strong>);
    from = end;
  }
  parts.push(letters.slice(from).join(""));
  return <span className="claim__sentence">{parts}</span>;
}

/** Where the claim comes from, in words. What is not known is left out. */
export function facts(place: Provenance): [string, string, boolean][] {
  const all: [string, string | null | undefined, boolean][] = [
    ["Ligne", place.row, true],
    ["Mesure", place.group, true],
    [place.group ? "Condition" : "Colonne", place.column, true],
    ["Unité", place.unit_is_missing ? "unité non précisée" : unitOf(place), false],
    [place.table ? "Tableau" : "Section", place.table ?? place.section, !place.table],
    ["Page", String(place.page), false],
  ];
  return all.filter((fact): fact is [string, string, boolean] => Boolean(fact[1]));
}

const unitOf = ({ unit, unit_from }: Provenance) =>
  unit && unit_from ? `${unit}, ${PLACES[unit_from]}` : unit;

function Origin({ place }: { place: Provenance }) {
  return (
    <dl className="origin">
      {facts(place).map(([name, value, isQuoted]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd lang={isQuoted ? "en" : undefined}>{value.replace(/^Tableau /, "")}</dd>
        </div>
      ))}
    </dl>
  );
}

type ClaimProps = {
  answer: Answer;
  claim: Claim;
  number: number;
  article: Article;
  target: Target | null;
  isPlaced: boolean | null;
  onChoose: (target: Target | null) => void;
  onUnfold: () => void;
};

function ClaimItem(props: ClaimProps) {
  const { answer, claim, number, article, target, isPlaced, onChoose, onUnfold } = props;
  const key = `claim-${number}`;
  const main = proofOf(answer, claim, key);
  const other = otherOf(answer, claim, key);
  const chosen = target?.kind === "proof" ? target.key : null;
  const isChosen = chosen === key || chosen === `${key}-other`;
  const { status } = claim;
  return (
    <li className="claim" data-status={status} data-chosen={isChosen || undefined}>
      <button
        type="button"
        className="claim__main"
        aria-current={isChosen ? "true" : undefined}
        data-thread={isChosen || undefined}
        onClick={() => onChoose(main)}
      >
        <span className="claim__number">[{number}]</span>
        <Sentence claim={claim} />
        <span className="claim__status">{STATUS[status]}</span>
      </button>
      {status === "two_values" && claim.other && (
        <div className="claim__values">
          <p>
            Aplomb a trouvé ces deux valeurs pour la même ligne et la même condition. Il ne choisit
            pas&nbsp;: lis les deux endroits. L’article peut en contenir d’autres.
          </p>
          <button
            type="button"
            className="button button--quiet"
            aria-pressed={chosen === key}
            onClick={() => onChoose(main)}
          >
            <strong lang="en">{claim.other.claimed}</strong>{" "}
            {claim.provenance.table ?? "dans le texte"}, page {claim.page}
          </button>
          <button
            type="button"
            className="button button--quiet"
            aria-pressed={chosen === `${key}-other`}
            onClick={() => onChoose(other)}
          >
            <strong lang="en">{claim.other.value}</strong> {claim.other.table ?? "dans le texte"},
            page {claim.other.page}
          </button>
        </div>
      )}
      {isChosen && target && (
        <div className="claim__detail">
          <Origin
            place={
              chosen === key
                ? claim.provenance
                : { page: target.passage.page, section: target.passage.section }
            }
          />
          {status === "text" && (
            <p className="claim__limit">
              Vérifie à quel modèle et à quelle condition il se rapporte.
            </p>
          )}
          {status === "to_check" && (
            <p className="claim__limit">
              Aplomb n’a pas contrôlé cette phrase. Lis le passage pour savoir s’il la soutient.
            </p>
          )}
          {isPlaced && (
            <button type="button" className="button button--quiet" onClick={onUnfold}>
              Déplier la preuve
            </button>
          )}
          <PassageTools article={article} passage={target.passage} isPlaced={isPlaced} />
        </div>
      )}
    </li>
  );
}

/** Withdrawn or not checked. Opening this list moves nothing else. */
function Unconfirmed({
  answer,
  claims,
  onChoose,
}: {
  answer: Answer;
  claims: Claim[];
  onChoose: (target: Target) => void;
}) {
  const count = answer.withdrawn.length + claims.length;
  if (!count) return null;
  const passage = (id: number) => answer.passages.find((p) => p.id === id);
  const open = (id: number, kind: "near" | "unsure") => {
    const found = passage(id);
    if (found) onChoose({ kind, passage: found });
  };
  return (
    <details className="unconfirmed">
      <summary>
        {count > 1 ? `${count} affirmations non confirmées` : "1 affirmation non confirmée"}
      </summary>
      <ul>
        {claims.map((claim, rank) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: an answer never changes
          <li key={`unchecked-${rank}`}>
            <p>{claim.message}</p>
            <button
              type="button"
              className="button button--quiet"
              onClick={() => open(claim.passage_id, "unsure")}
            >
              Ouvrir la page {claim.page}
            </button>
          </li>
        ))}
        {answer.withdrawn.map((place, rank) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: an answer never changes
          <li key={`withdrawn-${rank}`}>
            <p>Une affirmation a été retirée&nbsp;: elle ne correspondait pas au passage cité.</p>
            <button
              type="button"
              className="button button--quiet"
              onClick={() => open(place.passage_id, "near")}
            >
              Voir le passage, page {place.page}
            </button>
          </li>
        ))}
      </ul>
    </details>
  );
}

/** An empty plumb, hanging: nothing holds the thread. */
function EmptyPlumb() {
  return (
    <svg className="empty-plumb" viewBox="0 0 20 64" aria-hidden="true">
      <path d="M10 0V38" />
      <path d="M4 38h12v9l-6 13-6-13z" />
    </svg>
  );
}

function NotFound({ part }: { part: string | null }) {
  return (
    <div className="not-found">
      <EmptyPlumb />
      <div>
        <h3>
          <span className="claim__number">[ ]</span> Preuve non trouvée
        </h3>
        {part && <p className="not-found__part">Pour&nbsp;: «&nbsp;{part}&nbsp;»</p>}
        <p>
          La rédaction déclare que les passages proches ne répondent pas. La réponse est peut-être
          ailleurs dans l’article.
        </p>
      </div>
    </div>
  );
}

type Props = {
  writing: Writing;
  article: Article;
  passages: Passage[];
  target: Target | null;
  isPlaced: boolean | null;
  onChoose: (target: Target | null) => void;
  onUnfold: () => void;
};

const LIMIT = "Aplomb contrôle les chiffres, pas le sens\u00a0: une phrase peut être fausse.";

const PROGRESS: Record<string, string> = {
  waiting: "En attente du modèle…",
  reading: "Le modèle lit les passages…",
  writing: "Le modèle rédige, puis Aplomb contrôlera les chiffres…",
};

export function AnswerSection(props: Props) {
  const { writing, article, passages, target, isPlaced, onChoose, onUnfold } = props;
  const { status, answer, progress, failure } = writing;
  const id = useId();
  const title = useRef<HTMLHeadingElement>(null);
  if (!passages.length || !status?.enabled) return null;
  if (status.state !== "ready" && !answer && !failure) return null;
  // Each button gives way to another one: the focus waits on the title.
  const act = (action: () => void) => {
    title.current?.focus();
    action();
  };
  const claims = answer?.claims.filter((claim) => claim.status !== "uncheckable") ?? [];
  const unchecked = answer?.claims.filter((claim) => claim.status === "uncheckable") ?? [];
  return (
    <section className="answer" aria-labelledby={id}>
      <h2 id={id} ref={title} tabIndex={-1}>
        {answer ? "Réponse rédigée" : "Rédiger une réponse"}
      </h2>
      <p role="status" className="ask__status">
        {progress && PROGRESS[progress]}
        {answer && <span className="visually-hidden">Réponse affichée</span>}
      </p>
      {progress && (
        <>
          <p className="answer__note">
            Compte 30 à 60 secondes, parfois deux minutes. Les passages proches sont déjà plus
            bas&nbsp;: tu peux lire l’article en attendant. Une autre question arrête cette
            rédaction.
          </p>
          <button
            type="button"
            className="button button--quiet"
            onClick={() => act(() => writing.cancel())}
          >
            Annuler la rédaction
          </button>
        </>
      )}
      {failure && !progress && (
        <Failure failure={failure}>
          <p>Les passages proches restent consultables, plus bas.</p>
        </Failure>
      )}
      {answer && (
        <>
          <p className="answer__note">{LIMIT}</p>
          <details className="answer__model">
            <summary>Comment elle est écrite</summary>
            <p>
              Le modèle {answer.model} l’a écrite à partir des passages proches. Les lignes de
              tableau, elles, sont recopiées par Aplomb.
            </p>
          </details>
          {answer.state === "not_found" && <NotFound part={null} />}
          {claims.length > 0 && (
            <ol className="answer__claims">
              {claims.map((claim, rank) => (
                <ClaimItem
                  // biome-ignore lint/suspicious/noArrayIndexKey: an answer never changes
                  key={rank}
                  answer={answer}
                  claim={claim}
                  number={rank + 1}
                  article={article}
                  target={target}
                  isPlaced={isPlaced}
                  onChoose={onChoose}
                  onUnfold={onUnfold}
                />
              ))}
            </ol>
          )}
          {answer.state !== "not_found" && claims.length === 0 && (
            <p className="answer__nothing">
              Aucune affirmation n’a passé les contrôles d’Aplomb. Cela ne veut pas dire que
              l’information est absente de l’article&nbsp;: lis les passages proches.
            </p>
          )}
          {answer.missing && <NotFound part={answer.missing} />}
          <Unconfirmed answer={answer} claims={unchecked} onChoose={onChoose} />
        </>
      )}
      {!progress && status.state === "ready" && (
        <>
          {!answer && !failure && (
            <>
              <p className="answer__note">
                Expérimental. {LIMIT}
                {!status.is_local &&
                  " Ta question et des passages partent vers l’autre machine que tu as réglée."}
              </p>
              <details className="answer__model">
                <summary>Comment elle est écrite</summary>
                <p>
                  Le modèle {status.model} l’écrit{" "}
                  {status.is_local ? "sur ta machine" : "sur l’autre machine"}, à partir des
                  passages proches. Compte 30 à 60 secondes, parfois deux minutes.
                </p>
              </details>
            </>
          )}
          <button
            type="button"
            className={`button ${answer || failure ? "button--quiet" : "button--dark"}`}
            onClick={() => act(() => writing.write())}
          >
            {answer || failure ? "Rédiger de nouveau" : "Rédiger une réponse"}
          </button>
        </>
      )}
    </section>
  );
}

/** Writing is off until the reader turns it on, knowing what it does not guarantee. */
export function WritingSwitch({ writing }: { writing: Writing }) {
  const { status } = writing;
  if (!status || !["ready", "no_model"].includes(status.state)) return null;
  return (
    <details className="fold switch">
      <summary>
        <h2>Rédaction expérimentale</h2>
      </summary>
      <p>
        Un petit modèle peut écrire une réponse en français à partir des passages proches.{" "}
        {status.is_local
          ? "Tout reste sur ta machine."
          : "Tu as réglé une autre machine : ta question et des passages de l’article y seront envoyés."}
      </p>
      <p>
        Aplomb retire les chiffres absents du passage cité. Il ne contrôle pas le sens&nbsp;: des
        phrases fausses peuvent rester.
      </p>
      <p>
        Lors d’un essai sur 12 questions, une seule réponse a été jugée utile et bien appuyée. C’est
        pourquoi la rédaction est désactivée au départ.
      </p>
      {status.state === "no_model" ? (
        <p>
          Il manque le modèle {status.model}. Pour l’installer, lance dans un terminal&nbsp;:{" "}
          <code>ollama pull {status.model}</code>, puis recharge la page.
        </p>
      ) : (
        <button
          type="button"
          className="button button--quiet"
          onClick={() => writing.switchTo(!status.enabled)}
        >
          {status.enabled ? "Désactiver la rédaction" : "Activer la rédaction"}
        </button>
      )}
    </details>
  );
}
