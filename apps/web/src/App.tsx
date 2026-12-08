import { ArrowUpRight, Grid3x3, ScanSearch } from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Answer, type Done, type Sentence } from "./components/Answer";
import { Matrix } from "./components/Matrix";
import { ask, type Company, companies as loadCompanies, type DocLink, devToken, docLink, shortLabel } from "./lib/api";
import { parseCitation } from "./lib/citation";
import { EXAMPLE_QUESTIONS } from "./lib/examples";
import { usePageMeta } from "./lib/seo";
import { type IconKind, IsoIcon } from "./site/iso";
import { Navbar } from "./site/Navbar";

const EXAMPLE_ICONS: IconKind[] = ["bars", "coin", "sphere"];
const EXAMPLE_TAGS = ["HDFC Bank · asset quality", "HDFC Bank · growth", "Bajaj Finserv · insurance"];

// pdf.js is most of the bundle: load it only when a citation is opened (preloaded on first citation).
const loadViewer = () => import("./components/PdfViewer");
const PdfViewer = lazy(() => loadViewer().then((m) => ({ default: m.PdfViewer })));

/**
 * The research app behind /workspace (questions) and /matrix (comparison grid). One component serves
 * both routes so switching keeps answers, matrix results and opened citations.
 */
export function WorkspaceApp() {
  const location = useLocation();
  const navigate = useNavigate();
  const mode: "ask" | "matrix" = location.pathname.startsWith("/matrix") ? "matrix" : "ask";
  const [token, setToken] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [sentences, setSentences] = useState<Sentence[]>([]);
  const [stage, setStage] = useState<string | null>(null);
  const [done, setDone] = useState<Done | null>(null);
  const [links, setLinks] = useState<Record<string, DocLink>>({});
  const [active, setActive] = useState<string | null>(null);
  const [viewerError, setViewerError] = useState<string | null>(null);
  const [companyList, setCompanyList] = useState<Company[]>([]);
  const [matrixCitations, setMatrixCitations] = useState<string[]>([]);
  const input = useRef<HTMLInputElement>(null);
  const abort = useRef<AbortController | null>(null);
  const handledQuery = useRef<string | null>(null);

  usePageMeta(
    mode === "matrix"
      ? { title: "Research Matrix", description: "Compare companies side by side from their filings and export to Excel.", path: "/matrix", noindex: true }
      : { title: "Workspace", description: "Ask a question about the indexed company filings and check every cited page.", path: "/workspace", noindex: true },
  );

  useEffect(() => {
    if (!import.meta.env.DEV) {
      setAuthError("Sign-in is not configured for this build.");
      return;
    }
    devToken().then(setToken, (e: Error) => setAuthError(e.message));
  }, []);

  const askCitations = useMemo(() => [...new Set(sentences.flatMap((s) => s.citations))], [sentences]);
  const citations = mode === "matrix" ? matrixCitations : askCitations;

  useEffect(() => {
    if (token) loadCompanies(token).then(setCompanyList, () => setCompanyList([]));
  }, [token]);
  const activeCitation = active ? parseCitation(active) : null;
  const activeLink = activeCitation ? links[activeCitation.docId] : undefined;

  const prefetch = useCallback(
    (raws: string[]) => {
      if (!token) return;
      void loadViewer();
      for (const raw of raws) {
        const c = parseCitation(raw);
        if (!c) continue;
        docLink(c.docId, token).then(
          (link) => setLinks((prev) => (prev[c.docId] ? prev : { ...prev, [c.docId]: link })),
          () => undefined,
        );
      }
    },
    [token],
  );

  const submit = useCallback(
    async (q: string) => {
      const text = q.trim();
      if (!text || !token) return;
      abort.current?.abort();
      const controller = new AbortController();
      abort.current = controller;
      setAsked(text);
      setSentences([]);
      setDone(null);
      setActive(null);
      setStage("retrieving");
      try {
        for await (const event of ask(text, token, controller.signal)) {
          if (event.type === "status") setStage(String(event.stage));
          if (event.type === "sentence") {
            const s = event as unknown as Sentence;
            setSentences((prev) => [...prev, s]);
            prefetch(s.citations);
          }
          if (event.type === "done") setDone(event as unknown as Done);
        }
      } catch (e) {
        if (!controller.signal.aborted) setDone({ status: "not_disclosed", reason: "model_error", text: String(e) });
      }
    },
    [token, prefetch],
  );

  const open = useCallback(
    (raw: string) => {
      const c = parseCitation(raw);
      if (!c || !token) return;
      setActive(raw);
      setViewerError(null);
      docLink(c.docId, token).then(
        (link) => setLinks((prev) => ({ ...prev, [c.docId]: link })),
        (e: Error) => setViewerError(e.message),
      );
    },
    [token],
  );

  // Excel exports link to /?cite=[doc:page:bbox]: open that citation once signed in.
  useEffect(() => {
    if (!token) return;
    const raw = new URLSearchParams(location.search).get("cite");
    if (raw && parseCitation(raw)) open(raw);
  }, [token, open, location.search]);

  // Links from the public site (/workspace?q=...) start that question once signed in.
  useEffect(() => {
    if (!token || mode !== "ask") return;
    const q = new URLSearchParams(location.search).get("q")?.trim();
    if (!q || handledQuery.current === q) return;
    handledQuery.current = q;
    setQuestion(q);
    void submit(q);
  }, [token, mode, location.search, submit]);

  const collectMatrixCitations = useCallback(
    (raws: string[]) => {
      if (!raws.length) return;
      setMatrixCitations((prev) => [...new Set([...prev, ...raws])]);
      prefetch(raws);
    },
    [prefetch],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        input.current?.focus();
        input.current?.select();
        return;
      }
      if (e.key === "Escape" && active) {
        setActive(null);
        return;
      }
      const typing = e.target instanceof HTMLElement && ["INPUT", "TEXTAREA"].includes(e.target.tagName);
      if (typing || !citations.length || e.metaKey || e.ctrlKey || e.altKey) return;
      const key = e.key.toLowerCase();
      if (key !== "j" && key !== "k") return;
      const i = active ? citations.indexOf(active) : -1;
      const next = key === "j" ? (i + 1) % citations.length : (i - 1 + citations.length) % citations.length;
      open(citations[next]);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [active, citations, open]);

  const viewerOpen = Boolean(activeCitation);
  const switchMode = (m: "ask" | "matrix") => {
    setActive(null);
    if (m !== mode) navigate(m === "matrix" ? "/matrix" : "/workspace");
  };

  const modeSwitch = (
    <div aria-label="Workspace" role="group" className="flex items-center rounded-full border border-[var(--line)] bg-[var(--surface)] p-[3px] text-[13px] shadow-[var(--shadow-sm)]">
      {(["ask", "matrix"] as const).map((m) => {
        const Icon = m === "ask" ? ScanSearch : Grid3x3;
        return (
          <button
            key={m}
            type="button"
            aria-pressed={mode === m}
            onClick={() => switchMode(m)}
            className={`inline-flex h-8 items-center gap-1.5 rounded-full px-3.5 font-medium transition-colors ${mode === m ? "bg-[var(--ink)] text-[var(--bg)]" : "text-[var(--ink-muted)] hover:text-[var(--ink)]"}`}
          >
            <Icon size={14} aria-hidden="true" />
            {m === "ask" ? "Question" : "Matrix"}
          </button>
        );
      })}
    </div>
  );

  const shortcuts = (
    <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 px-2 text-[12px] text-[var(--ink-muted)]" aria-label="Keyboard shortcuts">
      <span>
        <kbd className="app-kbd">Ctrl K</kbd> question
      </span>
      <span>
        <kbd className="app-kbd">J</kbd> <kbd className="app-kbd">K</kbd> next and previous citation
      </span>
      <span>
        <kbd className="app-kbd">Esc</kbd> close the source
      </span>
    </p>
  );

  return (
    <div className="app flex h-full flex-col bg-[var(--bg)]">
      <a href="#answer" className="skip-link">
        Skip to answer
      </a>
      <Navbar app={modeSwitch} />

      <div className="flex min-h-0 flex-1">
        <main
          id="answer"
          className={`app-main min-h-0 overflow-auto px-5 pb-16 pt-10 lg:px-10 ${viewerOpen ? `w-full ${mode === "matrix" ? "lg:w-[55%]" : "lg:w-[42%]"} lg:border-r lg:border-[var(--line)]` : "w-full"}`}
        >
          {mode === "matrix" ? (
            token ? (
              <div className="mx-auto max-w-[1200px]">
                <Matrix
                  token={token}
                  companies={companyList}
                  links={links}
                  active={active}
                  onCite={open}
                  onCitations={collectMatrixCitations}
                />
              </div>
            ) : (
              <p className="text-sm text-[var(--crimson)]">{authError ?? "Signing in…"}</p>
            )
          ) : (
            <div className={`mx-auto ${asked ? "max-w-[74ch]" : "max-w-[920px]"}`}>
              {asked ? null : (
                <header className="mb-8 flex items-end justify-between gap-6">
                  <div>
                    <p className="mb-4 inline-flex items-center gap-2 text-[13px] font-medium text-[var(--ink-muted)]">
                      <span className="h-1.5 w-1.5 rounded-full bg-[var(--amber)]" aria-hidden="true" />
                      HDFC Bank and Bajaj Finserv filings, Q2 FY27
                    </p>
                    <h1 id="empty-title" className="text-[clamp(34px,4.4vw,56px)] font-[560] leading-[1.02] tracking-[-0.045em]">
                      What do you want to know?
                    </h1>
                  </div>
                  <span className="hidden sm:block">
                    <IsoIcon kind="bars" size={120} />
                  </span>
                </header>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void submit(question);
                }}
                className="app-ask flex items-center gap-2 rounded-[22px] border border-[var(--line)] bg-[var(--surface)] p-2 pl-3 shadow-[var(--shadow-lg)] transition-[border-color] focus-within:border-[var(--ink)]"
              >
                <ScanSearch size={18} aria-hidden="true" className="shrink-0 text-[var(--ink-muted)]" />
                <label htmlFor="question" className="sr-only">
                  Question about the indexed filings
                </label>
                <input
                  id="question"
                  ref={input}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask about the filings, e.g. HDFC Bank's gross NPA ratio"
                  autoComplete="off"
                  className="min-w-0 flex-1 bg-transparent px-1 py-3 text-[16px] outline-none placeholder:text-[var(--ink-muted)]"
                />
                <button
                  type="submit"
                  disabled={!token || !question.trim()}
                  className="h-11 shrink-0 rounded-full bg-[var(--accent-solid)] px-6 text-sm font-semibold text-[var(--on-accent)] transition-opacity disabled:opacity-35"
                >
                  Ask
                </button>
              </form>
              {shortcuts}
              {authError ? <p className="mt-3 text-sm text-[var(--crimson)]">{authError}</p> : null}

              {asked ? (
                <section aria-labelledby="asked" className="mt-10">
                  <h1 id="asked" className="mb-5 text-[26px] font-[560] leading-tight tracking-[-0.035em]">
                    {asked}
                  </h1>
                  <div className="rounded-[24px] border border-[var(--line)] bg-[var(--surface)] p-6 shadow-[var(--shadow-sm)] sm:p-8">
                    <Answer sentences={sentences} done={done} stage={stage} links={links} active={active} onCite={open} />
                  </div>
                </section>
              ) : (
                <section className="mt-12" aria-labelledby="examples-title">
                  <h2 id="examples-title" className="mb-4 text-[13px] font-semibold text-[var(--ink-muted)]">
                    Try one of these
                  </h2>
                  <ul className="grid gap-3 md:grid-cols-3">
                    {EXAMPLE_QUESTIONS.map((q, i) => (
                      <li key={q}>
                        <button
                          type="button"
                          className="group flex h-full w-full flex-col items-start gap-4 rounded-[22px] border border-[var(--line)] bg-[var(--surface)] p-5 text-left shadow-[var(--shadow-sm)] transition-[transform,box-shadow] hover:-translate-y-0.5 hover:shadow-[var(--shadow-lg)]"
                          onClick={() => {
                            setQuestion(q);
                            void submit(q);
                          }}
                        >
                          <IsoIcon kind={EXAMPLE_ICONS[i] ?? "cube"} size={48} />
                          <span className="text-[12px] font-medium text-[var(--ink-muted)]">{EXAMPLE_TAGS[i]}</span>
                          <span className="text-[16px] font-medium leading-snug tracking-[-0.01em] text-[var(--ink)]">{q}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-10 grid gap-3 sm:grid-cols-2">
                    <p className="rounded-[22px] border border-[var(--line)] bg-[var(--surface)] p-5 text-[14px] text-[var(--ink-muted)]">
                      <span className="mb-1 block font-semibold text-[var(--ink)]">Every sentence has a source</span>
                      Click a gold citation and the filing opens beside the answer, scrolled to the paragraph. Growth rates are worked
                      out by a calculator, never by the AI.
                    </p>
                    <Link
                      to="/filings"
                      className="group flex items-start justify-between gap-4 rounded-[22px] bg-[var(--ink)] p-5 text-[14px] text-[var(--bg)]"
                    >
                      <span>
                        <span className="mb-1 block font-semibold">See what's been read</span>
                        <span className="opacity-70">Six NSE filings from HDFC Bank and Bajaj Finserv, with questions to try.</span>
                      </span>
                      <ArrowUpRight size={18} aria-hidden="true" className="shrink-0 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
                    </Link>
                  </div>
                </section>
              )}
            </div>
          )}
        </main>

        {viewerOpen && activeCitation ? (
          <aside className={`fixed top-16 bottom-0 right-0 z-20 w-full border-l border-[var(--line)] shadow-2xl sm:w-[88%] lg:static lg:inset-auto lg:z-auto lg:shadow-none ${mode === "matrix" ? "lg:w-[45%]" : "lg:w-[58%]"}`}>
            {activeLink ? (
              <Suspense fallback={<div className="h-full bg-[var(--surface)]" />}>
                <PdfViewer
                  url={activeLink.url}
                  title={shortLabel(activeLink, activeCitation.page)}
                  citation={activeCitation}
                  position={`${citations.indexOf(active!) + 1} of ${citations.length}`}
                  onClose={() => setActive(null)}
                />
              </Suspense>
            ) : (
              <div className="flex h-full items-center justify-center bg-[var(--surface)] p-6 text-sm text-[var(--ink-muted)]">
                {viewerError ?? "Fetching the filing…"}
              </div>
            )}
          </aside>
        ) : null}
      </div>
    </div>
  );
}
