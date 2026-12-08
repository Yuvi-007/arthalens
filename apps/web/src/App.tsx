import { Grid3x3, Moon, ScanSearch, Sun } from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Answer, type Done, type Sentence } from "./components/Answer";
import { Matrix } from "./components/Matrix";
import { ask, type Company, companies as loadCompanies, type DocLink, devToken, docLink, shortLabel } from "./lib/api";
import { parseCitation } from "./lib/citation";
import { EXAMPLE_QUESTIONS } from "./lib/examples";
import { usePageMeta } from "./lib/seo";
import { useTheme } from "./lib/theme";
import { Wordmark } from "./site/Wordmark";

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
  const { theme, toggle: toggleTheme } = useTheme();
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

  return (
    <div className="app flex h-full flex-col">
      <a href="#answer" className="skip-link">
        Skip to answer
      </a>
      <header className="app-bar flex h-14 shrink-0 items-center gap-3 border-b border-[var(--line)] px-4 sm:gap-4 sm:px-5">
        <Link to="/" className="rounded-md" aria-label="ArthaLens home">
          <span className="hidden sm:inline">
            <Wordmark />
          </span>
          <span className="sm:hidden">
            <Wordmark compact />
          </span>
        </Link>
        <span className="hidden h-5 w-px bg-[var(--line-strong)] md:block" aria-hidden="true" />
        <nav aria-label="Workspace" className="app-modes flex gap-0.5 rounded-[10px] border border-[var(--line)] bg-[var(--surface)] p-[3px] text-sm">
          {(["ask", "matrix"] as const).map((m) => {
            const Icon = m === "ask" ? ScanSearch : Grid3x3;
            return (
              <button
                key={m}
                type="button"
                aria-pressed={mode === m}
                onClick={() => switchMode(m)}
                className={`inline-flex items-center gap-1.5 rounded-[7px] px-3 py-1 transition-colors ${mode === m ? "bg-[var(--surface-3)] font-medium text-[var(--ink)]" : "text-[var(--ink-muted)] hover:text-[var(--ink)]"}`}
              >
                <Icon size={14} aria-hidden="true" />
                {m === "ask" ? "Question" : "Matrix"}
              </button>
            );
          })}
        </nav>
        <span className="hidden text-[13px] text-[var(--ink-muted)] lg:inline">HDFC Bank and Bajaj Finserv filings, Q2 FY27</span>
        <span className="flex-1" />
        <span className="hidden items-center gap-1.5 text-[11px] text-[var(--ink-muted)] xl:flex" aria-label="Keyboard shortcuts">
          <kbd className="app-kbd num">Ctrl K</kbd> question
          <kbd className="app-kbd num ml-2">J</kbd>
          <kbd className="app-kbd num">K</kbd> citations
          <kbd className="app-kbd num ml-2">Esc</kbd> close
        </span>
        <button
          type="button"
          onClick={toggleTheme}
          className="grid h-9 w-9 place-items-center rounded-[10px] border border-[var(--line)] hover:bg-[var(--surface-2)]"
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
        >
          {theme === "dark" ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
        </button>
      </header>

      <div className="flex min-h-0 flex-1">
        <main
          id="answer"
          className={`app-main min-h-0 overflow-auto px-5 py-8 lg:px-10 ${viewerOpen ? `w-full ${mode === "matrix" ? "lg:w-[55%]" : "lg:w-[42%]"} lg:border-r lg:border-[var(--line)]` : "w-full"}`}
        >
          {mode === "matrix" ? (
            token ? (
              <Matrix
                token={token}
                companies={companyList}
                links={links}
                active={active}
                onCite={open}
                onCitations={collectMatrixCitations}
              />
            ) : (
              <p className="text-sm text-[var(--crimson)]">{authError ?? "Signing in…"}</p>
            )
          ) : (
            <div className="mx-auto max-w-[70ch]">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void submit(question);
                }}
                className="app-ask flex items-center gap-2 rounded-[14px] border border-[var(--line-strong)] bg-[var(--surface)] p-2 transition-shadow focus-within:border-[var(--accent)] focus-within:shadow-[0_0_0_4px_var(--accent-fill)]"
              >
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
                  className="min-w-0 flex-1 bg-transparent px-2 py-2 text-[16px] outline-none placeholder:text-[var(--ink-muted)]"
                />
                <button
                  type="submit"
                  disabled={!token || !question.trim()}
                  className="h-10 rounded-[10px] bg-[var(--accent-solid)] px-5 text-sm font-semibold text-[var(--on-accent)] transition-opacity disabled:opacity-40"
                >
                  Ask
                </button>
              </form>
              {authError ? <p className="mt-3 text-sm text-[var(--crimson)]">{authError}</p> : null}

              {asked ? (
                <section aria-labelledby="asked" className="mt-10">
                  <h1 id="asked" className="mb-5 text-[22px] font-semibold leading-snug tracking-tight [font-stretch:108%]">
                    {asked}
                  </h1>
                  <Answer sentences={sentences} done={done} stage={stage} links={links} active={active} onCite={open} />
                </section>
              ) : (
                <section className="mt-14" aria-labelledby="empty-title">
                  <h1 id="empty-title" className="text-[clamp(28px,3.4vw,40px)] font-semibold leading-[1.05] tracking-[-0.03em] [font-stretch:115%]">
                    What do you want to know?
                  </h1>
                  <p className="mt-4 max-w-[58ch] text-[15px] text-[var(--ink-muted)]">
                    Every sentence cites the filing page it came from. Figures that need arithmetic are computed from reported numbers,
                    never by the model.
                  </p>
                  <p className="mt-10 text-[13px] font-medium text-[var(--ink-muted)]">Try one of these</p>
                  <ul className="mt-3 grid gap-2">
                    {EXAMPLE_QUESTIONS.map((q) => (
                      <li key={q}>
                        <button
                          type="button"
                          className="w-full rounded-[12px] border border-[var(--line)] bg-[var(--surface)] px-4 py-3 text-left text-[15px] text-[var(--ink)] transition-colors hover:border-[var(--accent)] hover:bg-[var(--accent-fill)]"
                          onClick={() => {
                            setQuestion(q);
                            void submit(q);
                          }}
                        >
                          {q}
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </div>
          )}
        </main>

        {viewerOpen && activeCitation ? (
          <aside className={`fixed top-14 bottom-0 right-0 z-20 w-full border-l border-[var(--line)] shadow-2xl sm:w-[88%] lg:static lg:inset-auto lg:z-auto lg:shadow-none ${mode === "matrix" ? "lg:w-[45%]" : "lg:w-[58%]"}`}>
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
