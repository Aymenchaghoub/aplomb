// PROTOTYPE, throwaway. Comparison rules of ADR 0001, and nothing more.
const LIGATURES: Record<string, string> = { ﬀ: "ff", ﬁ: "fi", ﬂ: "fl", ﬃ: "ffi", ﬄ: "ffl" };

export function normalize(text: string): string {
  return text
    .normalize("NFC")
    .replace(/(?<=\p{L})-\n(?=\p{L})/gu, "")
    .replace(/[ﬀﬁﬂﬃﬄ]/g, (ligature) => LIGATURES[ligature])
    .split(/\s+/)
    .filter(Boolean)
    .join(" ");
}
