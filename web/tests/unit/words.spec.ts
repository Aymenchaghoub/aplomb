import { expect, test } from "@playwright/test";
import type { Article, Passage } from "../../src/api";
import { quotation, reference } from "../../src/reading/citation";
import { addressOf, GLOSSARY, termsIn } from "../../src/reading/glossary";

const article = {
  arxiv_id: "2401.00001",
  version: 2,
  title: "An Invented Title",
  version_date: "2024-02-02T10:00:00Z",
} as Article;
const by = (...authors: string[]) => reference({ ...article, authors });

test("the reference follows APA and points to the version being read", () => {
  expect(by("Ada Fictive", "Bruno M. Inventé")).toBe(
    "Fictive, A., & Inventé, B. M. (2024). An Invented Title (arXiv:2401.00001v2). arXiv. " +
      "https://arxiv.org/abs/2401.00001v2",
  );
});

test("names: particles, hyphens, suffixes, groups, single names", () => {
  expect(by("Jan van der Exemple")).toMatch(/^van der Exemple, J\. \(2024\)/);
  expect(by("Anne-Marie Essai")).toMatch(/^Essai, A\.-M\. \(2024\)/);
  expect(by("Paul Essai Jr.")).toMatch(/^Essai, P\., Jr\. \(2024\)/);
  expect(by("The Invented Collaboration")).toMatch(/^The Invented Collaboration \(2024\)/);
  expect(by("Inventia")).toMatch(/^Inventia \(2024\)/);
  expect(by()).toMatch(/^An Invented Title \(2024\)/);
});

test("more than twenty authors: the first nineteen, then the last", () => {
  const many = Array.from({ length: 21 }, (_, i) => `Ada Nom${i + 1}`);
  expect(by(...many.slice(0, 20))).toContain("Nom19, A., & Nom20, A. (2024)");
  expect(by(...many)).toContain("Nom19, A., … Nom21, A. (2024)");
  expect(by(...many)).not.toContain("Nom20");
});

test("the copy holds the extract, the page and the doubt about it", () => {
  const passage = { text: "An invented sentence.", page: 3, numbers: [] as unknown } as Passage;
  const two = { ...article, authors: ["Ada Fictive", "Bruno Inventé"] };
  expect(quotation(two, passage, true)).toMatch(
    /^« An invented sentence\. » \(Fictive & Inventé, 2024, p\. 3\)\n\nFictive, A\./,
  );
  expect(quotation(two, passage, false)).toContain("p. 3, à vérifier)");
  const three = { ...article, authors: ["Ada Fictive", "Bruno Inventé", "Chloé Essai"] };
  expect(quotation(three, passage, true)).toContain("(Fictive et al., 2024, p. 3)");
});

const words = (text: string) => termsIn(text).map((term) => term.english);

test("the glossary finds whole words, the longest expression first", () => {
  expect(words("We train a semi-supervised language model with two encoders.")).toEqual([
    "semi-supervised learning",
    "language model",
    "encoder",
  ]);
  expect(words("Multi-head attention is a state-of-the-art idea.")).toEqual([
    "multi-head attention",
    "state of the art",
  ]);
  expect(words("the agency returned the labels")).toEqual(["label"]);
});

test("a short name keeps its capitals", () => {
  expect(words("We use LoRA and Adam.")).toEqual(["LoRA", "optimizer"]);
  expect(words("lora, adam, bleu")).toEqual([]);
});

test("every entry has a text, a source and its own name", () => {
  expect(GLOSSARY.length).toBeGreaterThan(40);
  expect(new Set(GLOSSARY.map((term) => term.english)).size).toBe(GLOSSARY.length);
  for (const term of GLOSSARY) {
    expect(term.text.length, term.english).toBeGreaterThan(30);
    expect(addressOf(term), term.english).toMatch(/^https:\/\/\S+[^/#]$/);
  }
});
