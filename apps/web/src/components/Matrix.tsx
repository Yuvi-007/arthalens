import { FileSpreadsheet } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { type Company, type DocLink, exportMatrix, type MatrixColumn, runMatrix, shortLabel } from "../lib/api";
import { parseCitation } from "../lib/citation";
import { moveCell, type Pos } from "../lib/grid";
import { IsoIcon } from "../site/iso";

const PRESETS: MatrixColumn[] = [
  { id: "gnpa", label: "Gross NPA ratio", kind: "question", prompt: "What is the gross NPA ratio?" },
  { id: "income", label: "Total income, consolidated Q2 FY27", kind: "metric", metric: "total_income", basis: "consolidated", fiscal_period: "FY2027-Q2", op: "value" },
  { id: "np_yoy", label: "Standalone net profit YoY", kind: "metric", metric: "net_profit", basis: "standalone", fiscal_period: "FY2027-Q2", op: "yoy" },
  { id: "capital", label: "Capital adequacy or solvency", kind: "question", prompt: "What is the capital adequacy or solvency ratio?" },
  { id: "interest", label: "Interest earned, standalone Q2 FY27", kind: "metric", metric: "interest_earned", basis: "standalone", fiscal_period: "FY2027-Q2", op: "value" },
];
const DEFAULT_COLUMNS = new Set(["gnpa", "income", "np_yoy"]);

interface Cell {
  row: string;
  col: string;
  status: string;
  reason?: string;
  sentences?: { text: string; citations: string[] }[];
  citations: string[];
  display?: string;
  unit?: string;
  formula?: string;
}

function figure(cell: Cell): string {
  if (cell.unit === "INR_CRORE") return `₹${Number(cell.display).toLocaleString("en-IN", { minimumFractionDigits: 2 })} Cr`;
  if (cell.unit === "percent" || cell.unit === "PERCENT") return `${cell.display}%`;
  if (cell.unit === "percentage_points") return `${cell.display} pp`;
  return cell.display ?? "";
}

const STATUS: Record<string, string> = {
  not_disclosed: "Not disclosed",
  refused: "Refused",
  error: "Could not compute",
};

interface Props {
  token: string;
  companies: Company[];
  links: Record<string, DocLink>;
  active: string | null;
  onCite: (raw: string) => void;
  onCitations: (raws: string[]) => void;
}

export function Matrix({ token, companies, links, active, onCite, onCitations }: Props) {
  const [rows, setRows] = useState<Set<string>>(() => new Set(companies.map((c) => c.isin)));
  const [columns, setColumns] = useState<MatrixColumn[]>(() => PRESETS.filter((p) => DEFAULT_COLUMNS.has(p.id)));
  const [custom, setCustom] = useState("");
  const [cells, setCells] = useState<Record<string, Cell>>({});
  const [running, setRunning] = useState(false);
  const [matrixId, setMatrixId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [focus, setFocus] = useState<Pos>({ r: 0, c: 0 });
  const grid = useRef<HTMLTableElement>(null);
  const abort = useRef<AbortController | null>(null);
  const shownRows = companies.filter((c) => rows.has(c.isin));

  useEffect(() => setRows(new Set(companies.map((c) => c.isin))), [companies]);

  const run = useCallback(async () => {
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    setCells({});
    setMatrixId(null);
    setError(null);
    setRunning(true);
    try {
      for await (const event of runMatrix({ isins: shownRows.map((r) => r.isin), columns }, token, controller.signal)) {
        if (event.type === "cell") {
          const cell = event as unknown as Cell;
          setCells((prev) => ({ ...prev, [`${cell.row}|${cell.col}`]: cell }));
          onCitations(cell.citations);
        }
        if (event.type === "done") setMatrixId(String(event.matrix_id));
      }
    } catch (e) {
      if (!controller.signal.aborted) setError(String((e as Error).message ?? e));
    } finally {
      setRunning(false);
    }
  }, [columns, shownRows, token, onCitations]);

  const onGridKey = (e: React.KeyboardEvent) => {
    const next = moveCell(focus, e.key, { rows: shownRows.length, cols: columns.length });
    if (next) {
      e.preventDefault();
      setFocus(next);
      grid.current?.querySelector<HTMLElement>(`[data-cell="${next.r}-${next.c}"]`)?.focus();
      return;
    }
    if (e.key === "Enter") {
      const cell = cells[`${shownRows[focus.r]?.isin}|${columns[focus.c]?.id}`];
      if (cell?.citations[0]) onCite(cell.citations[0]);
    }
  };

  const toggleColumn = (preset: MatrixColumn) =>
    setColumns((prev) => (prev.some((c) => c.id === preset.id) ? prev.filter((c) => c.id !== preset.id) : [...prev, preset].slice(0, 8)));

  return (
    <div className="space-y-6">
      <header className="flex items-end justify-between gap-6">
        <div>
          <p className="mb-4 inline-flex items-center gap-2 text-[13px] font-medium text-[var(--ink-muted)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--amber)]" aria-hidden="true" />
            Research Matrix
          </p>
          <h1 className="text-[clamp(32px,4vw,52px)] font-[560] leading-[1.02] tracking-[-0.045em]">Compare companies side by side</h1>
          <p className="mt-3 max-w-[60ch] text-[15px] text-[var(--ink-muted)]">
            Pick companies and columns, run it, and every cell fills in with a cited figure or answer. Export keeps the sources.
          </p>
        </div>
        <span className="hidden sm:block">
          <IsoIcon kind="grid" size={112} />
        </span>
      </header>

      <div className="rounded-[24px] border border-[var(--line)] bg-[var(--surface)] shadow-[var(--shadow-sm)]">
        <div className="grid gap-6 p-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] lg:gap-10">
          <fieldset className="min-w-0 space-y-3">
            <legend className="mb-3 flex items-center gap-2 text-[13px] font-semibold">
              <span className="num grid h-5 w-5 place-items-center rounded-full bg-[var(--ink)] text-[10px] text-[var(--bg)]" aria-hidden="true">1</span>
              Companies
            </legend>
            <div className="flex flex-wrap gap-2">
              {companies.map((c) => (
                <label key={c.isin} className="flex cursor-pointer items-center gap-2 rounded-full border border-[var(--line)] bg-[var(--surface)] px-3.5 py-2 text-sm transition-colors hover:border-[var(--line-strong)] has-[:checked]:border-[var(--ink)] has-[:checked]:bg-[var(--ink)] has-[:checked]:text-[var(--bg)]">
                  <input
                    type="checkbox"
                    className="accent-[var(--amber)]"
                    checked={rows.has(c.isin)}
                    onChange={() =>
                      setRows((prev) => {
                        const next = new Set(prev);
                        if (next.has(c.isin)) next.delete(c.isin);
                        else next.add(c.isin);
                        return next;
                      })
                    }
                  />
                  {c.name.replace(/\s+Limited$/, "")}
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset className="min-w-0 space-y-3">
            <legend className="mb-3 flex items-center gap-2 text-[13px] font-semibold">
              <span className="num grid h-5 w-5 place-items-center rounded-full bg-[var(--ink)] text-[10px] text-[var(--bg)]" aria-hidden="true">2</span>
              Columns
            </legend>
            <div className="flex flex-wrap gap-2">
              {PRESETS.map((p) => (
                <label key={p.id} className="flex cursor-pointer items-center gap-2 rounded-full border border-[var(--line)] bg-[var(--surface)] px-3.5 py-2 text-sm transition-colors hover:border-[var(--line-strong)] has-[:checked]:border-[var(--ink)] has-[:checked]:bg-[var(--ink)] has-[:checked]:text-[var(--bg)]">
                  <input type="checkbox" className="accent-[var(--amber)]" checked={columns.some((c) => c.id === p.id)} onChange={() => toggleColumn(p)} />
                  {p.label}
                  <span className="text-xs opacity-60">{p.kind === "metric" ? "reported figure" : "cited answer"}</span>
                </label>
              ))}
            </div>
            <form
              className="flex gap-2 pt-1"
              onSubmit={(e) => {
                e.preventDefault();
                const prompt = custom.trim();
                if (!prompt) return;
                setColumns((prev) => [...prev, { id: `q${Date.now()}`, label: prompt.slice(0, 60), kind: "question" as const, prompt }].slice(0, 8));
                setCustom("");
              }}
            >
              <label htmlFor="custom-column" className="sr-only">
                Add a question column
              </label>
              <input
                id="custom-column"
                value={custom}
                onChange={(e) => setCustom(e.target.value)}
                placeholder="Add a question column, e.g. What did management say about margins?"
                className="min-w-0 flex-1 rounded-full border border-[var(--line)] bg-[var(--bg)] px-4 py-2.5 text-sm outline-none focus:border-[var(--ink)]"
              />
              <button type="submit" className="shrink-0 rounded-full border border-[var(--line-strong)] bg-[var(--surface)] px-4 text-sm font-medium hover:border-[var(--ink)]">
                Add column
              </button>
            </form>
          </fieldset>
        </div>

        <div className="flex flex-wrap items-center gap-3 border-t border-[var(--line)] px-6 py-4">
          <button
            type="button"
            onClick={() => void run()}
            disabled={running || !shownRows.length || !columns.length}
            className="h-11 whitespace-nowrap rounded-full bg-[var(--accent-solid)] px-6 text-sm font-semibold text-[var(--on-accent)] disabled:opacity-35"
          >
            {running ? "Running…" : "Run matrix"}
          </button>
          <button
            type="button"
            onClick={() => matrixId && exportMatrix(matrixId, token).catch((e: Error) => setError(e.message))}
            disabled={!matrixId || running}
            className="inline-flex h-11 items-center gap-2 whitespace-nowrap rounded-full border border-[var(--line-strong)] bg-[var(--surface)] px-5 text-sm font-medium hover:border-[var(--ink)] disabled:opacity-35"
          >
            <FileSpreadsheet size={15} aria-hidden="true" className="text-[var(--emerald)]" />
            Export to Excel
          </button>
          <span className="num ml-auto text-[11px] text-[var(--ink-muted)]">
            {shownRows.length * columns.length} cells · question cells are paced for the model's rate limit
          </span>
        </div>
      </div>
      {error ? <p className="text-sm text-[var(--crimson)]">{error}</p> : null}

      {Object.keys(cells).length || running ? (
        <div className="overflow-auto rounded-[24px] border border-[var(--line)] bg-[var(--surface)] shadow-[var(--shadow-sm)]">
          <table ref={grid} role="grid" aria-label="Research matrix" onKeyDown={onGridKey} className="w-full border-collapse text-sm">
            <thead>
              <tr>
                <th scope="col" className="sticky left-0 z-10 min-w-44 border-b border-[var(--line)] bg-[var(--surface-2)] px-4 py-3 text-left text-[12px] font-semibold text-[var(--ink-muted)]">
                  Company
                </th>
                {columns.map((c) => (
                  <th key={c.id} scope="col" className="min-w-56 border-b border-l border-[var(--line)] bg-[var(--surface-2)] px-4 py-3 text-left text-[12px] font-semibold text-[var(--ink-muted)]">
                    {c.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shownRows.map((row, r) => (
                <tr key={row.isin}>
                  <th scope="row" className="sticky left-0 z-10 border-b border-[var(--line)] bg-[var(--surface)] px-4 py-4 text-left align-top text-[14px] font-semibold">
                    {row.name.replace(/\s+Limited$/, "")}
                  </th>
                  {columns.map((col, c) => {
                    const cell = cells[`${row.isin}|${col.id}`];
                    return (
                      <td
                        key={col.id}
                        role="gridcell"
                        data-cell={`${r}-${c}`}
                        data-testid="matrix-cell"
                        data-status={cell?.status ?? "pending"}
                        tabIndex={focus.r === r && focus.c === c ? 0 : -1}
                        onFocus={() => setFocus({ r, c })}
                        className="border-b border-l border-[var(--line)] px-4 py-4 align-top transition-colors focus:bg-[var(--amber-fill)] focus:outline-none"
                      >
                        {!cell ? (
                          <span aria-label="Waiting for this cell" className="block h-4 w-3/4 animate-pulse rounded-full bg-[var(--surface-3)] motion-reduce:animate-none" />
                        ) : cell.status !== "answered" ? (
                          <span className="text-[var(--ink-muted)]">{STATUS[cell.status] ?? cell.status}</span>
                        ) : (
                          <>
                            {cell.display !== undefined ? (
                              <span className="num text-[18px] tracking-[-0.02em]">{figure(cell)}</span>
                            ) : (
                              <span className="line-clamp-4 leading-relaxed">{cell.sentences?.map((s) => s.text).join(" ")}</span>
                            )}
                            {cell.formula ? <span className="num mt-1 block text-[11px] text-[var(--ink-muted)]">sandbox: {cell.formula}</span> : null}
                            <span className="mt-2 flex flex-wrap gap-1">
                              {cell.citations.map((raw) => {
                                const cite = parseCitation(raw);
                                if (!cite) return null;
                                return (
                                  <button
                                    key={raw}
                                    type="button"
                                    tabIndex={-1}
                                    onClick={() => onCite(raw)}
                                    aria-pressed={active === raw}
                                    data-testid="citation-chip"
                                    className={`num whitespace-nowrap rounded-full border px-2 text-[10.5px] leading-5 ${active === raw ? "border-[var(--amber)] bg-[var(--amber-fill)]" : "border-[var(--amber)]/50"} text-[var(--amber-ink)]`}
                                  >
                                    {shortLabel(links[cite.docId], cite.page)}
                                  </button>
                                );
                              })}
                            </span>
                          </>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="grid place-items-center gap-3 rounded-[24px] border border-dashed border-[var(--line-strong)] px-6 py-14 text-center text-[14px] text-[var(--ink-muted)]">
          <IsoIcon kind="bars" size={72} />
          Choose companies and columns, then press Run matrix. Cells fill in one by one.
        </div>
      )}
      {Object.keys(cells).length ? (
        <p className="text-xs text-[var(--ink-muted)]">Arrow keys move between cells; Enter opens the first source of a cell.</p>
      ) : null}
    </div>
  );
}
