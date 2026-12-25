import { type FormEvent, useCallback, useEffect, useId, useRef, useState } from "react";
import {
  type Article,
  api,
  type Failure as FailureData,
  failureOf,
  type MarkName,
  type Passage,
  type Question,
  type Reading,
} from "../api";
import { Failure } from "../components/Failure";
import { plain, typeset } from "../typography";
import { AnswerSection, WritingSwitch } from "./AnswerSection";
import { EncoderNotice, useEncoder } from "./EncoderNotice";
import { Glossary } from "./Glossary";
import { Outline } from "./Outline";
import { PassageCard } from "./PassageCard";
import { PassageTools } from "./PassageTools";
import { Places } from "./Places";
import { ReadingPlaces } from "./ReadingPlaces";
import type { Target } from "./target";
import { useWriting } from "./useWriting";

/** The six reading marks of the spec. Each one can also be sent alone to the search. */
const MARKS: [MarkName, string][] = [
  ["problem", "Quel problème l’article veut-il résoudre ?"],
  ["method", "Quelle méthode les auteurs proposent-ils ?"],
  ["data", "Sur quelles données la méthode est-elle testée ?"],
  ["measure", "Comment les auteurs mesurent-ils les performances de la méthode ?"],
  [
    "results",
    "Quels résultats la méthode obtient-elle, et par rapport à quelles autres méthodes ?",
  ],
  ["limits", "Quelles limites les auteurs reconnaissent-ils ?"],
];

type Found = { question: string; passages: Passage[]; hasNoSection: boolean };
type Guide = { question: string; reading: Reading };

type Props = {
  article: Article;
  target: Target | null;
  isPlaced: boolean | null;
  onChoose: (target: Target | null) => void;
  onUnfold: () => void;
};

const NOTHING: Passage[] = [];

export function AskPanel({ article, target, isPlaced, onChoose, onUnfold }: Props) {
  const articleId = article.id;
  const id = useId();
  const encoder = useEncoder();
  const [draft, setDraft] = useState("");
  const [found, setFound] = useState<Found | null>(null);
  const [guide, setGuide] = useState<Guide | null>(null);
  const [searching, setSearching] = useState(false);
  const [failure, setFailure] = useState<FailureData | null>(null);
  const [asked, setAsked] = useState<Question[]>([]);
  const request = useRef<AbortController | null>(null);
  const passages = found?.passages ?? NOTHING;
  const writing = useWriting(articleId, found?.question ?? null, passages);
  const chosen = target?.kind === "near" ? target.passage : null;

  const listAsked = useCallback(
    (signal?: AbortSignal) =>
      api.questions(articleId, signal).then(setAsked, () => {
        // The list is a shortcut. Without it, the search works all the same.
      }),
    [articleId],
  );

  useEffect(() => {
    const listing = new AbortController();
    listAsked(listing.signal);
    return () => {
      listing.abort();
      request.current?.abort();
    };
  }, [listAsked]);

  // The notice has just left with the focus: give it to the field it was hiding.
  const field = useRef<HTMLTextAreaElement>(null);
  const submitter = useRef<HTMLButtonElement>(null);
  const wasWaiting = useRef(false);
  useEffect(() => {
    if (!encoder.isReady) wasWaiting.current = encoder.status !== null;
    else if (wasWaiting.current && document.activeElement === document.body) field.current?.focus();
  }, [encoder.isReady, encoder.status]);

  function begin(text: string) {
    request.current?.abort();
    const mine = new AbortController();
    request.current = mine;
    setDraft(typeset(text));
    setFailure(null);
    setFound(null);
    setGuide(null);
    setSearching(true);
    onChoose(null);
    return mine;
  }

  /** The six questions are known in advance: the titles of the article say where to read. */
  async function read(mark: MarkName, question: string) {
    const mine = begin(question);
    try {
      const reading = (await api.marks(articleId, mine.signal))[mark];
      if (mine.signal.aborted) return;
      if (!reading.sections.length) return search(question, true);
      setGuide({ question, reading });
    } catch (error) {
      if (mine.signal.aborted) return;
      setFailure(failureOf(error));
    }
    setSearching(false);
  }

  async function search(question: string, hasNoSection = false) {
    const text = plain(question).trim();
    if (!text) return;
    const mine = begin(text);
    try {
      const passages = await api.search(articleId, text, mine.signal);
      if (mine.signal.aborted) return;
      setFound({ question: text, passages, hasNoSection });
      listAsked();
    } catch (error) {
      if (mine.signal.aborted) return;
      const reason = failureOf(error);
      if (reason.code === "encoder_changed" || reason.code === "no_encoder") encoder.reload();
      setFailure(reason);
    } finally {
      if (!mine.signal.aborted) setSearching(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    search(draft);
  }

  async function forget(question: Question) {
    try {
      await api.forgetQuestion(articleId, question.id);
      setAsked((list) => list.filter((other) => other.id !== question.id));
    } catch (error) {
      setFailure(failureOf(error));
    }
  }

  const former = asked.filter((question) => question.text !== found?.question).slice(0, 6);
  const questions = (
    <>
      <form className="ask" onSubmit={submit}>
        <label htmlFor={id}>Ta question sur cet article</label>
        <textarea
          ref={field}
          id={id}
          rows={2}
          maxLength={2000}
          value={draft}
          placeholder="Sur quelles données…"
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
            event.preventDefault();
            search(draft);
          }}
        />
        <button
          ref={submitter}
          type="submit"
          className="button button--main"
          disabled={!draft.trim()}
        >
          Chercher
        </button>
      </form>

      <p role="status" className="ask__status">
        {searching && "Recherche en cours…"}
        {found && (
          <span className="visually-hidden">
            {found.hasNoSection && "Aucune section reconnue. "}
            {found.passages.length
              ? `${found.passages.length} passages proches affichés`
              : "Aucun passage trouvé"}
          </span>
        )}
        {guide && <span className="visually-hidden">Endroits où lire affichés</span>}
      </p>
      {failure && <Failure failure={failure} />}

      {guide && (
        <ReadingPlaces
          question={typeset(guide.question)}
          reading={guide.reading}
          target={target}
          onChoose={onChoose}
          onSearch={() => {
            // The button leaves with the places: the focus goes to the one that does the same.
            submitter.current?.focus();
            search(guide.question);
          }}
        />
      )}

      {found?.hasNoSection && (
        <p className="near__note">
          Aplomb n’a reconnu aucune section pour cette question. Voici la recherche habituelle.
        </p>
      )}
      {found && (
        <AnswerSection
          writing={writing}
          article={article}
          passages={passages}
          target={target}
          isPlaced={isPlaced}
          onChoose={onChoose}
          onUnfold={onUnfold}
        />
      )}

      {found && (
        <section className="near" aria-labelledby={`${id}-near`}>
          {found.passages.length ? (
            <>
              <h2 id={`${id}-near`}>Passages les plus proches</h2>
              <p className="near__asked">Pour&nbsp;: «&nbsp;{typeset(found.question)}&nbsp;»</p>
              <p className="near__warning">Ils ne répondent peut-être pas à ta question.</p>
              <ol>
                {found.passages.map((passage) => (
                  <li key={passage.id}>
                    <PassageCard
                      passage={passage}
                      isChosen={chosen?.id === passage.id}
                      onChoose={() => onChoose({ kind: "near", passage })}
                    />
                    {chosen?.id === passage.id && (
                      <PassageTools article={article} passage={passage} isPlaced={isPlaced} />
                    )}
                  </li>
                ))}
              </ol>
            </>
          ) : (
            <h2 id={`${id}-near`}>Aucun passage trouvé</h2>
          )}
        </section>
      )}

      <section className="marks" aria-labelledby={`${id}-marks`}>
        <h2 id={`${id}-marks`}>Par où commencer&nbsp;?</h2>
        <ul>
          {MARKS.map(([mark, question]) => (
            <li key={mark}>
              <button type="button" onClick={() => read(mark, question)}>
                {typeset(question)}
              </button>
            </li>
          ))}
        </ul>
      </section>

      {former.length > 0 && (
        <section className="marks" aria-labelledby={`${id}-former`}>
          <h2 id={`${id}-former`}>Tes dernières questions</h2>
          <p className="marks__note">
            «&nbsp;Oublier&nbsp;» efface la question et sa réponse rédigée.
          </p>
          <ul>
            {former.map((question) => (
              <li key={question.id}>
                <button type="button" onClick={() => search(question.text)}>
                  {typeset(question.text)}
                </button>
                <button
                  type="button"
                  className="marks__forget"
                  aria-label={`Oublier la question\u00a0: ${question.text}`}
                  onClick={() => forget(question)}
                >
                  Oublier
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
  // The tools below need no model: they stay in place when the notice gives way to the questions.
  return (
    <>
      {encoder.isReady ? questions : <EncoderNotice encoder={encoder} />}
      <Outline articleId={articleId} target={target} onChoose={onChoose} />
      <Places articleId={articleId} target={target} onChoose={onChoose} />
      <Glossary />
      {encoder.isReady && <WritingSwitch writing={writing} />}
    </>
  );
}
