import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Answer, type Done, type Sentence } from "./components/Answer";
import { Matrix } from "./components/Matrix";
import { ask, type Company, companies as loadCompanies, type DocLink, devToken, docLink, shortLabel } from "./lib/api";
import { parseCitation } from "./lib/citation";
import { EXAMPLE_QUESTIONS as EXAMPLES } from "./lib/examples";
import { usePageMeta } from "./lib/seo";
import { useTheme } from "./lib/theme";

// pdf.js is most of the bundle: load it only when a citation is opened (preloaded on first citation).
const loadViewer = () => import("./components/PdfViewer");
const PdfViewer = lazy(() => loadViewer().then((m) => ({ default: m.PdfViewer })));

const META = {
  ask: {
    title: "Workspace",
    description: "Ask a question about HDFC Bank and Bajaj Finserv filings and read each cited answer beside the original PDF page.",
    path: "/workspace",
  },
  matrix: {
    title: "Research Matrix",
    description: "Compare companies side by side, with every cell cited to its filing page and one-click Excel export.",
    path: "/matrix",
  },
} as const;

/** The signed-in app. Mounted once as a layout route for /workspace and /matrix, so switching keeps state. */
export function WorkspaceApp() {
  const { pathname, search } = useLocation();
  const navigate = useNavigate();
  const mode: "ask" | "matrix" = pathname === "/matrix" ? "matrix" : "ask";
  usePageMeta({ ...META[mode], noindex: true });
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
  const askedFromLink = useRef(false);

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
    const raw = new URLSearchParams(window.location.search).get("cite");
    if (raw && parseCitation(raw)) open(raw);
  }, [token, open]);

  // The homepage command palette links to /workspace?q=...: ask that question once signed in.
  useEffect(() => {
    if (!token || askedFromLink.current || mode !== "ask") return;
    const q = new URLSearchParams(search).get("q")?.trim();
    if (!q) return;
    askedFromLink.current = true;
    setQuestion(q);
    void submit(q);
  }, [token, search, mode, submit]);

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

  return (
    <div className="flex h-full flex-col">
      <a href="#answer" className="skip-link">
        Skip to answer
      </a>
      <header className="flex h-12 shrink-0 items-center gap-4 border-b border-[var(--line)] px-5">
        <Link to="/" className="text-[15px] font-semibold tracking-tight" aria-label="ArthaLens home">
          ArthaLens
        </Link>
        <span className="hidden text-sm text-[var(--ink-muted)] sm:inline">HDFC Bank and Bajaj Finserv filings, Q2 FY27</span>
        <nav aria-label="Workspace" className="flex gap-1 rounded border border-[var(--line)] p-0.5 text-sm">
          {(["ask", "matrix"] as const).map((m) => (
            <button
              key={m}
              type="button"
              aria-pressed={mode === m}
              onClick={() => {
                if (m !== mode) navigate(m === "ask" ? "/workspace" : "/matrix");
                setActive(null);
              }}
              className={`rounded px-3 py-1 ${mode === m ? "bg-[var(--surface-2)] text-[var(--ink)]" : "text-[var(--ink-muted)] hover:text-[var(--ink)]"}`}
            >
              {m === "ask" ? "Question" : "Matrix"}
            </button>
          ))}
        </nav>
        <span className="flex-1" />
        <kbd className="num hidden text-xs text-[var(--ink-muted)] md:inline">Ctrl K to ask · J/K citations · Esc close</kbd>
        <button
          type="button"
          onClick={toggleTheme}
          className="h-8 rounded border border-[var(--line)] px-3 text-sm hover:bg-[var(--surface-2)]"
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
        >
          {theme === "dark" ? "Light" : "Dark"}
        </button>
      </header>

      <div className="flex min-h-0 flex-1">
        <main
          id="answer"
          className={`min-h-0 overflow-auto px-6 py-6 lg:px-10 ${viewerOpen ? `w-full ${mode === "matrix" ? "lg:w-[55%]" : "lg:w-[42%]"} lg:border-r lg:border-[var(--line)]` : "w-full"}`}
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
          <div className="mx-auto max-w-[68ch]">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void submit(question);
              }}
              className="flex items-center gap-2 rounded-md border border-[var(--line)] bg-[var(--surface)] p-1.5 focus-within:border-[var(--amber)]"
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
                className="min-w-0 flex-1 bg-transparent px-2 py-1.5 text-[15px] outline-none placeholder:text-[var(--ink-muted)]"
              />
              <button
                type="submit"
                disabled={!token || !question.trim()}
                className="h-9 rounded bg-[var(--ink)] px-4 text-sm font-medium text-[var(--bg)] disabled:opacity-40"
              >
                Ask
              </button>
            </form>
            {authError ? <p className="mt-3 text-sm text-[var(--crimson)]">{authError}</p> : null}

            {asked ? (
              <section aria-labelledby="asked" className="mt-8">
                <h1 id="asked" className="mb-4 text-lg font-medium leading-snug tracking-tight">
                  {asked}
                </h1>
                <Answer sentences={sentences} done={done} stage={stage} links={links} active={active} onCite={open} />
              </section>
            ) : (
              <section className="mt-10 text-sm text-[var(--ink-muted)]">
                <p>Every sentence cites the filing page it came from. Figures that need arithmetic are computed from reported numbers, never by the model.</p>
                <p className="mt-6 text-[var(--ink)]">Try one of these:</p>
                <ul className="mt-2 space-y-1">
                  {EXAMPLES.map((q) => (
                    <li key={q}>
                      <button
                        type="button"
                        className="text-left text-[var(--ink)] underline decoration-[var(--line)] underline-offset-4 hover:decoration-[var(--amber)]"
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
          <aside className={`fixed top-12 bottom-0 right-0 z-20 w-full border-l border-[var(--line)] shadow-2xl sm:w-[88%] lg:static lg:inset-auto lg:z-auto lg:shadow-none ${mode === "matrix" ? "lg:w-[45%]" : "lg:w-[58%]"}`}>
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
