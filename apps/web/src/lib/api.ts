import { parseSSE, type StreamEvent } from "./sse";

export interface DocLink {
  doc_id: string;
  url: string;
  expires_in: number;
  company: string;
  doc_type: string;
  fiscal_year: string;
}

/** Local development only. The endpoint does not exist unless the API runs with APP_ENV=dev. */
export async function devToken(): Promise<string> {
  const r = await fetch("/v1/dev/token", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
  });
  if (!r.ok) throw new Error(`Sign-in failed (${r.status}). Is the API running with APP_ENV=dev?`);
  return ((await r.json()) as { token: string }).token;
}

export async function* ask(question: string, token: string, signal: AbortSignal): AsyncGenerator<StreamEvent> {
  const r = await fetch("/v1/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ question }),
    signal,
  });
  if (!r.ok || !r.body) throw new Error(`The answer service returned ${r.status}.`);
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  async function* text() {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      yield value;
    }
  }
  yield* parseSSE(text());
}

const links = new Map<string, Promise<DocLink>>();

/** Presigned link per document, fetched once and reused until shortly before it expires. */
export function docLink(docId: string, token: string): Promise<DocLink> {
  const cached = links.get(docId);
  if (cached) return cached;
  const pending = fetch(`/v1/documents/${docId}/url`, { headers: { Authorization: `Bearer ${token}` } }).then(
    async (r) => {
      if (!r.ok) throw new Error(r.status === 404 ? "This document is not available to you." : `Error ${r.status}`);
      const link = (await r.json()) as DocLink;
      setTimeout(() => links.delete(docId), Math.max(0, link.expires_in - 30) * 1000);
      return link;
    },
  );
  links.set(docId, pending);
  pending.catch(() => links.delete(docId));
  return pending;
}

const TYPE_LABEL: Record<string, string> = {
  results: "Results",
  investor_presentation: "Deck",
  concall_transcript: "Call",
};

/** "HDFC Bank · Results FY27 · p2"-style label pieces for a chip. */
export function shortLabel(link: DocLink | undefined, page: number): string {
  if (!link) return `p${page}`;
  const company = link.company.replace(/\s+(Limited|Ltd\.?)$/i, "");
  return `${company} ${TYPE_LABEL[link.doc_type] ?? link.doc_type} ${link.fiscal_year.replace("FY20", "FY")}:p${page}`;
}

export interface Company {
  isin: string;
  name: string;
}

export interface MatrixColumn {
  id: string;
  label: string;
  kind: "question" | "metric";
  prompt?: string;
  metric?: string;
  basis?: "standalone" | "consolidated";
  fiscal_period?: string;
  op?: "value" | "yoy" | "qoq" | "change";
}

export async function companies(token: string): Promise<Company[]> {
  const r = await fetch("/v1/companies", { headers: { Authorization: `Bearer ${token}` } });
  if (!r.ok) throw new Error(`Could not load companies (${r.status}).`);
  return (await r.json()) as Company[];
}

export async function* runMatrix(
  body: { isins: string[]; columns: MatrixColumn[] },
  token: string,
  signal: AbortSignal,
): AsyncGenerator<StreamEvent> {
  const r = await fetch("/v1/matrix", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
    signal,
  });
  if (!r.ok || !r.body) throw new Error(`The matrix could not start (${r.status}).`);
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  async function* text() {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      yield value;
    }
  }
  yield* parseSSE(text());
}

/** Downloads the server-built workbook; the browser never sends cell values back. */
export async function exportMatrix(matrixId: string, token: string): Promise<void> {
  const r = await fetch(`/v1/matrix/${matrixId}/export`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!r.ok) throw new Error(r.status === 404 ? "This matrix has expired. Run it again to export." : `Export failed (${r.status}).`);
  const name = /filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") ?? "")?.[1] ?? "retailedge-matrix.xlsx";
  const url = URL.createObjectURL(await r.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
