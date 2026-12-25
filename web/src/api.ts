export type Article = {
  id: number;
  arxiv_id: string;
  version: number;
  title: string;
  authors: string[];
  /** When the version being read was published. */
  version_date: string;
  page_count: number;
  sha256: string;
  imported_at: string;
  last_page: number;
  opened_at: string | null;
};

/** What arXiv and the PDF say, each answer with its date of consultation. */
export type Sheet = Article & {
  identity: {
    record: {
      title: string;
      authors: string[];
      comment: string | null;
      first_date: string;
      version_date: string;
    };
    record_checked_at: string;
    versions: { number: number; date: string; withdrawn: boolean }[] | null;
    versions_checked_at: string | null;
    stamp: string | null;
  };
};

/** Left, bottom, right, top, in the coordinates of the PDF. */
export type Box = [number, number, number, number];

export type Passage = {
  id: number;
  page: number;
  section: string | null;
  kind: "paragraph" | "caption" | "table" | "reference";
  raw: string;
  text: string;
  rects: Box[];
  /** Why the place on the page is not certain, or nothing. */
  problem: string;
  table: { problem: string; rect: Box } | null;
  /** The numbers of the text. A mark glued to one makes its reading doubtful. */
  numbers: { text: string; start: number; end: number; rects: Box[]; doubtful: boolean }[];
};

/** Where a number is printed. A doubtful reading says why, and has no zone to frame. */
export type Place = {
  passage: Passage;
  sentence: string;
  value: string;
  place: string | null;
  problem: string;
  rects: Box[];
};
export type Places = { number: string; total: number; places: Place[] };

/** A section the import recognised, and the passage where its text begins. */
export type Section = { title: string; passage: Passage };

export type MarkName = "problem" | "method" | "data" | "measure" | "results" | "limits";

/** Where to read for a reading mark, from the titles of the article. No section: none was found. */
export type Reading = {
  sections: Section[];
  tables: Passage[];
  /** A title names the subject. Otherwise the sections are only the most likely ones. */
  is_named: boolean;
};

export type Question = { id: number; text: string; asked_at: string };

export type WritingStatus = {
  /** An address outside this machine is refused, unless it was allowed on purpose. */
  state: "refused" | "absent" | "no_model" | "ready";
  model: string;
  enabled: boolean;
  /** False if the address was set to another machine: the texts are sent there. */
  is_local: boolean;
};

/** Where a claim comes from. What is not known is absent, never invented. */
export type Provenance = {
  page: number;
  section?: string | null;
  row?: string;
  column?: string;
  group?: string | null;
  table?: string | null;
  value?: string;
  unit?: string | null;
  unit_from?: "cell" | "header" | "caption" | "passage" | null;
  unit_is_missing?: boolean;
};

export type Claim = {
  status: "table" | "text" | "two_values" | "to_check" | "uncheckable";
  sentence: string;
  /** Said instead of a sentence whose figure could not be checked. */
  message: string;
  passage_id: number;
  page: number;
  provenance: Provenance;
  figures: { start: number; end: number }[];
  rects: Box[];
  place_is_sure: boolean;
  other: {
    passage_id: number;
    page: number;
    section: string | null;
    value: string;
    /** The value of the sentence, as the article prints it. */
    claimed: string;
    rects: Box[];
    /** Where the other value is, when it is in a table. */
    table: string | null;
    place: string | null;
  } | null;
};

export type Answer = {
  question: string;
  model: string;
  written_at: string;
  state: "answer" | "not_found" | "withdrawn";
  claims: Claim[];
  /** The part of the question the writer declared without an answer. */
  missing: string | null;
  withdrawn: { passage_id: number; page: number }[];
  passage_ids: number[];
  passages: Passage[];
};

export type AnswerJob = {
  id: string;
  state: "waiting" | "reading" | "writing" | "done" | "failed" | "cancelled";
  answer: Answer | null;
  error: Failure | null;
};

export type EncoderStatus = {
  state: "absent" | "downloading" | "ready";
  name: string;
  licence: string;
  source: string;
  done: number;
  total: number;
  error: string | null;
};

export type Failure = {
  code: string;
  message: string;
  comment?: string | null;
  arxiv_id?: string;
  other_versions?: number[];
};

export type ImportState =
  "waiting" | "identity" | "download" | "reading" | "saving" | "done" | "failed" | "cancelled";

export type ImportJob = {
  id: string;
  reference: string;
  state: ImportState;
  title: string | null;
  version: number | null;
  done: number;
  total: number | null;
  article_id: number | null;
  already_present: boolean;
  error: Failure | null;
};

export class ApiError extends Error {
  readonly failure: Failure;

  constructor(failure: Failure) {
    super(failure.message);
    this.failure = failure;
  }
}

const OFFLINE: Failure = {
  code: "aplomb_stopped",
  message: "Aplomb ne répond plus. Vérifie qu’il est toujours lancé, puis recharge la page.",
};

/**
 * The library this page was opened on. Another one may take its place at the same address, with
 * the same article numbers: the server then refuses, instead of deleting the wrong article.
 */
let library: string | null = null;

function remember(response: Response) {
  library ??= response.headers.get("X-Aplomb-Library");
}

function headersFor(body: unknown): Record<string, string> {
  return {
    ...(library ? { "X-Aplomb-Library": library } : {}),
    ...(body === undefined ? {} : { "Content-Type": "application/json" }),
  };
}

async function call<T>(
  method: string,
  path: string,
  body?: unknown,
  signal?: AbortSignal,
  keepalive = false,
) {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      signal,
      keepalive,
      headers: headersFor(body),
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(OFFLINE);
  }
  remember(response);
  if (response.status === 204) return undefined as T;
  const answer = await response.json().catch(() => OFFLINE);
  if (!response.ok) throw new ApiError(answer as Failure);
  return answer as T;
}

export function failureOf(error: unknown): Failure {
  return error instanceof ApiError
    ? error.failure
    : { code: "unexpected", message: "Une erreur inattendue est survenue. Recharge la page." };
}

/** PDFs that the database does not know, kept in a folder until the reader decides. */
export type SetAside = {
  folder: string;
  pdfs: { name: string; reference: string | null; is_present: boolean }[];
};

export const api = {
  setAside: (signal?: AbortSignal) => call<SetAside>("GET", "/set-aside", undefined, signal),
  articles: (signal?: AbortSignal) => call<Article[]>("GET", "/articles", undefined, signal),
  article: (id: number, signal?: AbortSignal) =>
    call<Article>("GET", `/articles/${id}`, undefined, signal),
  identity: (id: number, signal?: AbortSignal) =>
    call<Sheet>("GET", `/articles/${id}/identity`, undefined, signal),
  refreshIdentity: (id: number) => call<Sheet>("POST", `/articles/${id}/identity`),
  deleteArticle: (id: number) => call<void>("DELETE", `/articles/${id}`),
  /** The answer may arrive after the page is closed: the browser still sends the request. */
  rememberPage: (id: number, page: number) =>
    call<Article>("PUT", `/articles/${id}/page`, { page }, undefined, true),
  encoder: (signal?: AbortSignal) => call<EncoderStatus>("GET", "/encoder", undefined, signal),
  downloadEncoder: () => call<EncoderStatus>("POST", "/encoder"),
  cancelEncoder: () => call<EncoderStatus>("DELETE", "/encoder"),
  search: (id: number, question: string, signal?: AbortSignal) =>
    call<Passage[]>("POST", `/articles/${id}/search`, { question }, signal),
  outline: (id: number, signal?: AbortSignal) =>
    call<Section[]>("GET", `/articles/${id}/outline`, undefined, signal),
  marks: (id: number, signal?: AbortSignal) =>
    call<Record<MarkName, Reading>>("GET", `/articles/${id}/marks`, undefined, signal),
  places: (id: number, number: string, signal?: AbortSignal) =>
    call<Places>("POST", `/articles/${id}/places`, { number }, signal),
  questions: (id: number, signal?: AbortSignal) =>
    call<Question[]>("GET", `/articles/${id}/questions`, undefined, signal),
  forgetQuestion: (id: number, question: number) =>
    call<void>("DELETE", `/articles/${id}/questions/${question}`),
  writing: (signal?: AbortSignal) => call<WritingStatus>("GET", "/writing", undefined, signal),
  switchWriting: (enabled: boolean) => call<WritingStatus>("PUT", "/writing", { enabled }),
  write: (id: number, question: string, passage_ids: number[]) =>
    call<AnswerJob>("POST", `/articles/${id}/answers`, { question, passage_ids }),
  answerJob: (id: string, signal?: AbortSignal) =>
    call<AnswerJob>("GET", `/answers/${id}`, undefined, signal),
  /** Sent even while the page closes: the model must not go on for nobody. */
  cancelAnswer: (id: string) =>
    call<AnswerJob>("DELETE", `/answers/${id}`, undefined, undefined, true),
  keptAnswer: (id: number, question: string, signal?: AbortSignal) =>
    call<Answer | null>("POST", `/articles/${id}/answers/kept`, { question }, signal),
  startImport: (reference: string) => call<ImportJob>("POST", "/imports", { reference }),
  importStatus: (id: string, signal?: AbortSignal) =>
    call<ImportJob>("GET", `/imports/${id}`, undefined, signal),
  cancelImport: (id: string) => call<ImportJob>("DELETE", `/imports/${id}`),
};

export async function fetchPdf(id: number, signal: AbortSignal): Promise<ArrayBuffer> {
  let response: Response;
  try {
    response = await fetch(`/api/articles/${id}/pdf`, { signal, headers: headersFor(undefined) });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new ApiError(OFFLINE);
  }
  if (!response.ok) throw new ApiError((await response.json()) as Failure);
  return response.arrayBuffer();
}
