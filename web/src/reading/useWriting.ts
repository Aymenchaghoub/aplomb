import { useCallback, useEffect, useRef, useState } from "react";
import {
  type Answer,
  type AnswerJob,
  api,
  type Failure,
  failureOf,
  type Passage,
  type WritingStatus,
} from "../api";

export type Writing = {
  status: WritingStatus | null;
  answer: Answer | null;
  /** What the model is doing, or nothing. */
  progress: AnswerJob["state"] | null;
  failure: Failure | null;
  switchTo: (enabled: boolean) => void;
  write: () => void;
  cancel: () => void;
};

/** The answer to one question. Another question stops the model and forgets the screen. */
export function useWriting(
  articleId: number,
  question: string | null,
  passages: Passage[],
): Writing {
  const [status, setStatus] = useState<WritingStatus | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [job, setJob] = useState<AnswerJob | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const running = useRef<string | null>(null);
  const asked = useRef(question);
  asked.current = question;

  useEffect(() => {
    const request = new AbortController();
    api.writing(request.signal).then(setStatus, () => {
      // Writing is optional: without its status, the page stays as it is.
    });
    return () => request.abort();
  }, []);

  const stop = useCallback(() => {
    if (running.current) api.cancelAnswer(running.current).catch(() => undefined);
    running.current = null;
    setJob(null);
  }, []);

  // The page may close, or leave this article, before the model has finished.
  const isHere = useRef(true);
  useEffect(() => {
    isHere.current = true;
    window.addEventListener("pagehide", stop);
    return () => {
      isHere.current = false;
      window.removeEventListener("pagehide", stop);
    };
  }, [stop]);

  const isEnabled = status?.enabled === true;
  useEffect(() => {
    setAnswer(null);
    setFailure(null);
    if (!question || !isEnabled) return;
    const request = new AbortController();
    api.keptAnswer(articleId, question, request.signal).then(
      (kept) => kept && setAnswer(kept),
      () => undefined,
    );
    return () => {
      request.abort();
      stop();
    };
  }, [articleId, question, isEnabled, stop]);

  // Each answer asks for the next one, as long as the model works.
  useEffect(() => {
    if (!job) return;
    const request = new AbortController();
    const timer = window.setTimeout(() => {
      api.answerJob(job.id, request.signal).then(
        (next) => {
          if (request.signal.aborted) return;
          const isOver = ["done", "failed", "cancelled"].includes(next.state);
          if (isOver) running.current = null;
          if (next.answer) setAnswer(next.answer);
          if (next.error) setFailure(next.error);
          setJob(isOver ? null : next);
        },
        (error) => {
          if (request.signal.aborted) return;
          running.current = null;
          setJob(null);
          setFailure(failureOf(error));
        },
      );
    }, 400);
    return () => {
      window.clearTimeout(timer);
      request.abort();
    };
  }, [job]);

  async function write() {
    if (!question || job) return;
    setFailure(null);
    setAnswer(null);
    try {
      const started = await api.write(
        articleId,
        question,
        passages.map((passage) => passage.id),
      );
      // Another question was asked meanwhile: nobody waits for this answer any more.
      if (asked.current !== question || !isHere.current) {
        api.cancelAnswer(started.id).catch(() => undefined);
        return;
      }
      running.current = started.id;
      setJob(started);
    } catch (error) {
      setFailure(failureOf(error));
    }
  }

  async function switchTo(enabled: boolean) {
    try {
      setStatus(await api.switchWriting(enabled));
    } catch (error) {
      setFailure(failureOf(error));
    }
  }

  return { status, answer, progress: job?.state ?? null, failure, switchTo, write, cancel: stop };
}
