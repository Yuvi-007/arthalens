import type { DocLink } from "../lib/api";
import { shortLabel } from "../lib/api";
import { parseCitation } from "../lib/citation";

export interface Sentence {
  text: string;
  citations: string[];
  computed?: string[];
}

export interface Done {
  status: "answered" | "refused" | "not_disclosed";
  text?: string;
  reason?: string;
  dropped?: number;
}

const REASONS: Record<string, string> = {
  unindexed_company: "RetailEdge has no filings for that company yet.",
  no_supported_sentences: "The indexed filings don't support an answer to this question.",
  model_error: "The answer service didn't respond. Ask again in a moment.",
};

interface Props {
  sentences: Sentence[];
  done: Done | null;
  stage: string | null;
  links: Record<string, DocLink>;
  active: string | null;
  onCite: (raw: string) => void;
}

export function Answer({ sentences, done, stage, links, active, onCite }: Props) {
  return (
    <div aria-live="polite" aria-busy={!done && stage !== null} className="space-y-4">
      {sentences.map((s, i) => (
        <p key={i} className="text-[16px] leading-[1.75]">
          {s.text}{" "}
          {s.citations.map((raw) => {
            const c = parseCitation(raw);
            if (!c) return null;
            const isActive = active === raw;
            return (
              <button
                key={raw}
                type="button"
                onClick={() => onCite(raw)}
                aria-pressed={isActive}
                aria-label={`Open source: ${shortLabel(links[c.docId], c.page)}`}
                data-testid="citation-chip"
                className={`num mx-0.5 inline-flex items-center rounded-full border px-2 align-baseline text-[11.5px] leading-5 transition-colors ${
                  isActive
                    ? "border-[var(--amber)] bg-[var(--amber-fill)] text-[var(--amber-ink)]"
                    : "border-[var(--amber)]/50 bg-[var(--surface)] text-[var(--amber-ink)] hover:border-[var(--amber)] hover:bg-[var(--amber-fill)]"
                }`}
              >
                {shortLabel(links[c.docId], c.page)}
              </button>
            );
          })}
          {s.computed?.map((f) => (
            <span key={f} className="num mt-1 block text-xs text-[var(--ink-muted)]">
              Computed by the sandbox from cited figures: {f}
            </span>
          ))}
        </p>
      ))}
      {!done && stage ? (
        <p className="text-sm text-[var(--ink-muted)]">
          {stage === "retrieving" ? "Searching the filings…" : stage === "calculating" ? "Calculating from reported figures…" : "Writing a cited answer…"}
        </p>
      ) : null}
      {done && done.status === "refused" ? (
        <div role="status" className="rounded-r-[10px] border-l-2 border-[var(--crimson)] bg-[rgb(255_122_135/0.08)] py-3 pl-4 pr-3 text-sm">
          <p className="font-medium">Not answered: this asks for investment advice.</p>
          <p className="mt-1 text-[var(--ink-muted)]">{done.text}</p>
        </div>
      ) : null}
      {done && done.status === "not_disclosed" ? (
        <div role="status" className="rounded-r-[10px] border-l-2 border-[var(--line-strong)] bg-[var(--surface)] py-3 pl-4 pr-3 text-sm">
          <p className="font-medium">Not disclosed in indexed filings.</p>
          <p className="mt-1 text-[var(--ink-muted)]">{REASONS[done.reason ?? ""] ?? ""}</p>
        </div>
      ) : null}
      {done && done.status === "answered" && (done.dropped ?? 0) > 0 ? (
        <p className="text-xs text-[var(--ink-muted)]">
          {done.dropped} unsupported {done.dropped === 1 ? "sentence was" : "sentences were"} removed before display.
        </p>
      ) : null}
    </div>
  );
}
