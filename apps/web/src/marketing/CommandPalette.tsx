import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { CornerDownLeft, MessageSquareText, MoonStar, Navigation } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { EXAMPLE_QUESTIONS } from "../lib/examples";
import { useTheme } from "../lib/theme";

type Command = { id: string; label: string; group: "Go to" | "Ask" | "Settings"; run: () => void };

/** Ctrl K on marketing pages: jump to a page or start the workspace with an example question. */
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
      { id: "workspace", label: "Workspace", group: "Go to", run: () => navigate("/workspace") },
      { id: "matrix", label: "Research Matrix", group: "Go to", run: () => navigate("/matrix") },
      { id: "how", label: "How it works", group: "Go to", run: () => navigate("/how-it-works") },
      { id: "evals", label: "Eval results", group: "Go to", run: () => navigate("/#evals") },
      ...EXAMPLE_QUESTIONS.map((q, i) => ({
        id: `q${i}`,
        label: q,
        group: "Ask" as const,
        run: () => navigate(`/workspace?q=${encodeURIComponent(q)}`),
      })),
      { id: "theme", label: "Switch light or dark theme", group: "Settings", run: toggle },
    ],
    [navigate, toggle],
  );

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? commands.filter((c) => c.label.toLowerCase().includes(q)) : commands;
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

  return (
    <AnimatePresence>
      {open ? (
        <motion.div
          className="mkt-palette"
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
            className="mkt-palette__panel"
            initial={{ y: reduce ? 0 : -10, scale: reduce ? 1 : 0.98 }}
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
                e.preventDefault(); // focus stays in the dialog; arrows move the selection
              }
            }}
          >
            <input
              ref={input}
              className="mkt-palette__input"
              placeholder="Jump to a page or ask an example question"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              role="combobox"
              aria-expanded="true"
              aria-controls={listId}
              aria-activedescendant={results[cursor] ? `${listId}-${results[cursor].id}` : undefined}
              aria-label="Search pages and example questions"
            />
            <ul id={listId} role="listbox" className="mkt-palette__list">
              {results.length === 0 ? <li className="mkt-palette__empty">No match. Try "matrix" or "NPA".</li> : null}
              {results.map((c, i) => {
                const Icon = c.group === "Ask" ? MessageSquareText : c.group === "Settings" ? MoonStar : Navigation;
                return (
                  <li
                    key={c.id}
                    id={`${listId}-${c.id}`}
                    role="option"
                    aria-selected={i === cursor}
                    className="mkt-palette__option"
                    onPointerMove={() => setCursor(i)}
                    onClick={() => run(c)}
                  >
                    <Icon size={16} aria-hidden="true" />
                    <span className="mkt-palette__label">{c.label}</span>
                    <span className="mkt-palette__group">{c.group}</span>
                    {i === cursor ? <CornerDownLeft size={14} aria-hidden="true" className="mkt-palette__enter" /> : null}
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
