import type { Article, Passage } from "../api";

const PARTICLES = new Set(
  "al ben bin da das de del della den der di do dos du el ibn la le ten ter van von zu".split(" "),
);
const SUFFIX = /^(Jr\.?|Sr\.?|I{2,3}|IV)$/;
const COLLECTIVE = /\b(collaboration|consortium|group|project|team)\b/i;

type Name = { family: string; initials: string };

/**
 * arXiv gives « Given Family ». The family name is taken to be the last word, with its particles.
 * This is a guess, and the interface says so.
 */
function split(author: string): Name {
  const words = author.split(/\s+/).filter(Boolean);
  if (words.length < 2 || COLLECTIVE.test(author)) return { family: author, initials: "" };
  const suffix = words.length > 2 && SUFFIX.test(words[words.length - 1]) ? words.pop() : undefined;
  let start = words.length - 1;
  while (start > 1 && PARTICLES.has(words[start - 1].toLowerCase())) start--;
  const initials = words
    .slice(0, start)
    .map((word) =>
      word
        .split("-")
        .filter(Boolean)
        .map((part) => `${Array.from(part)[0].toUpperCase()}.`)
        .join("-"),
    )
    .join(" ");
  return {
    family: words.slice(start).join(" "),
    initials: suffix ? `${initials}, ${suffix}` : initials,
  };
}

const full = ({ family, initials }: Name) => (initials ? `${family}, ${initials}` : family);

/** APA 7: every author up to twenty, otherwise the first nineteen and the last one. */
function authorList(authors: string[]): string {
  const names = authors.map((author) => full(split(author)));
  if (names.length < 2) return names.join("");
  if (names.length > 20) return `${names.slice(0, 19).join(", ")}, … ${names[names.length - 1]}`;
  return `${names.slice(0, -1).join(", ")}, & ${names[names.length - 1]}`;
}

function shortList(authors: string[]): string {
  const families = authors.map((author) => split(author).family);
  if (families.length > 2) return `${families[0]} et al.`;
  return families.join(" & ");
}

const yearOf = ({ version_date }: Article) => /^\d{4}/.exec(version_date)?.[0] ?? "s. d.";

/** The reference in APA style, with the address of the very version being read. */
export function reference(article: Article): string {
  const start = article.authors.length
    ? `${authorList(article.authors)} (${yearOf(article)}). ${article.title}`
    : `${article.title} (${yearOf(article)})`;
  const version = `${article.arxiv_id}v${article.version}`;
  return `${start.replace(/^(.*?)\.\.( \()/, "$1.$2")} (arXiv:${version}). arXiv. https://arxiv.org/abs/${version}`;
}

/** A number whose reading is doubtful is not passed on as if it were sure. */
function extract({ text, numbers }: Passage): string {
  const letters = Array.from(text); // the server counts whole characters
  for (const { end } of numbers.filter((n) => n.doubtful))
    letters[end - 1] += " [lecture à vérifier]";
  return letters.join("");
}

/** The English extract, its page and its reference. A position that is not confirmed says so. */
export function quotation(article: Article, passage: Passage, isPlaced: boolean): string {
  const who = shortList(article.authors) || article.title;
  const page = `p. ${passage.page}${isPlaced ? "" : ", à vérifier"}`;
  return `« ${extract(passage)} » (${who}, ${yearOf(article)}, ${page})\n\n${reference(article)}`;
}
