export interface Box {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface Citation {
  docId: string;
  page: number;
  box: Box;
}

const CITATION = /^\[([0-9a-f]{16}):(\d+):([\d.]+),([\d.]+),([\d.]+),([\d.]+)\]$/;

/** "[doc_id:page:x0,y0,x1,y1]" with a top-left box in PDF points. Null if malformed. */
export function parseCitation(raw: string): Citation | null {
  const m = CITATION.exec(raw);
  if (!m) return null;
  const [x0, y0, x1, y1] = m.slice(3).map(Number);
  const page = Number(m[2]);
  if (page < 1 || !(x1 > x0) || !(y1 > y0)) return null;
  return { docId: m[1], page, box: { x0, y0, x1, y1 } };
}
