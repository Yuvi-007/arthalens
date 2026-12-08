import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { CornerDownLeft, FileText, MessageSquareText, MoonStar, Search } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { EXAMPLE_QUESTIONS, workspaceLink } from "../lib/examples";
import { useTheme } from "../lib/theme";

type Command = { id: string; label: string; group: "Pages" | "Try a question" | "Settings"; keywords?: string; run: () => void };

/** Ctrl K on the public site: jump to any page, start an example question, or switch theme. */
export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const { toggle } = useTheme();
  const reduce = useReducedMotion();
  const [query, setQuery] = useState("");
  const [cursor, setCursor] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const restore = useRef<HTMLElement | null>(null);
  const listId = useId();

  const commands = useMemo<Command[]>(
    () => [
      { id: "home", label: "Home", group: "Pages", run: () => navigate("/") },
      { id: "workspace", label: "Workspace", group: "Pages", keywords: "ask question app", run: () => navigate("/workspace") },
      { id: "matrix", label: "Research Matrix", group: "Pages", keywords: "compare excel export", run: () => navigate("/matrix") },
      { id: "product", label: "Product tour", group: "Pages", keywords: "features demo", run: () => navigate("/product") },
      { id: "filings", label: "Filing explorer", group: "Pages", keywords: "documents pdf hdfc bajaj", run: () => navigate("/filings") },
      { id: "how", label: "How it works", group: "Pages", keywords: "pipeline calculator maths", run: () => navigate("/how-it-works") },
      { id: "trust", label: "Test results and safety", group: "Pages", keywords: "eval trust limits sebi", run: () => navigate("/trust") },
      ...EXAMPLE_QUESTIONS.map((q, i) => ({ id: `q${i}`, label: q, group: "Try a question" as const, run: () => navigate(workspaceLink(q)) })),
      { id: "theme", label: "Switch light or dark theme", group: "Settings", keywords: "dark light mode", run: toggle },
    ],
    [navigate, toggle],
  );

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? commands.filter((c) => `${c.label} ${c.keywords ?? ""}`.toLowerCase().includes(q)) : commands;
  }, [commands, query]);

  useEffect(() => {
    if (open) {
      restore.current = document.activeElement as HTMLElement | null;
      setQuery("");
      setCursor(0);
      requestAnimationFrame(() => input.current?.focus());
    } else {
      restore.current?.focus?.();
    }
  }, [open]);

  useEffect(() => setCursor(0), [query]);

  const run = (c: Command | undefined) => {
    if (!c) return;
    onClose();
    c.run();
  };

  let lastGroup = "";
  return (
    <AnimatePresence>
      {open ? (
        <motion.div
          className="palette"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: reduce ? 0 : 0.14 }}
          onPointerDown={(e) => e.target === e.currentTarget && onClose()}
          data-lenis-prevent
        >
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label="Quick jump"
            className="palette__panel"
            initial={{ y: reduce ? 0 : -12, scale: reduce ? 1 : 0.98 }}
            animate={{ y: 0, scale: 1 }}
            exit={{ y: reduce ? 0 : -6 }}
            transition={{ duration: reduce ? 0 : 0.18, ease: [0.2, 0.8, 0.2, 1] }}
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                e.preventDefault();
                onClose();
              } else if (e.key === "ArrowDown") {
                e.preventDefault();
                setCursor((c) => Math.min(c + 1, results.length - 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setCursor((c) => Math.max(c - 1, 0));
              } else if (e.key === "Enter") {
                e.preventDefault();
                run(results[cursor]);
              } else if (e.key === "Tab") {
                e.preventDefault(); // focus stays on the search box; arrows move the selection
              }
            }}
          >
            <div className="palette__search">
              <Search size={17} aria-hidden="true" />
              <input
                ref={input}
                className="palette__input"
                placeholder="Search pages or pick a question"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                role="combobox"
                aria-expanded="true"
                aria-controls={listId}
                aria-activedescendant={results[cursor] ? `${listId}-${results[cursor].id}` : undefined}
                aria-label="Search pages and example questions"
              />
              <kbd className="num">Esc</kbd>
            </div>
            <ul id={listId} role="listbox" aria-label="Results" className="palette__list">
              {results.length === 0 ? <li className="palette__empty">Nothing matches. Try “matrix” or “NPA”.</li> : null}
              {results.map((c, i) => {
                const header = c.group !== lastGroup ? c.group : null;
                lastGroup = c.group;
                const Icon = c.group === "Try a question" ? MessageSquareText : c.group === "Settings" ? MoonStar : FileText;
                return (
                  <li
                    key={c.id}
                    id={`${listId}-${c.id}`}
                    role="option"
                    aria-selected={i === cursor}
                    className="palette__option"
                    data-group-start={header ?? undefined}
                    onPointerMove={() => setCursor(i)}
                    onClick={() => run(c)}
                  >
                    <Icon size={16} aria-hidden="true" />
                    <span className="palette__label">{c.label}</span>
                    {i === cursor ? <CornerDownLeft size={14} aria-hidden="true" className="palette__enter" /> : null}
                  </li>
                );
              })}
            </ul>
          </motion.div>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
