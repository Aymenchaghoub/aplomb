// PROTOTYPE, throwaway. Content of public/positions.json, written by extract.py.
export type Rect = [number, number, number, number];
export type Zone = { raw_text: string; restored_text: string; rects: Rect[] };
export type Cell = { row: Zone | null; column: Zone; group: Zone | null; group_rule: Rect | null };
export type Passage = Zone & {
  title: string;
  page: number;
  occurrence: number;
  status: "located" | "uncertain" | "empty";
  reason: string;
  cell?: Cell;
};
export type Document = { title: string; sha256: string; passages: Record<string, Passage> };
export type Positions = { extractor: string; documents: Record<string, Document> };
