import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { FileSpreadsheet, Grid3x3, Highlighter, Link2, ScrollText } from "lucide-react";
import { type KeyboardEvent, type ReactNode, useId, useRef, useState } from "react";
import { Link } from "react-router-dom";

type Tab = { id: string; label: string; icon: typeof Highlighter; title: string; body: string; cta?: { to: string; label: string }; visual: ReactNode };

function AnswerVisual() {
  return (
    <div className="mkt-vis mkt-vis--answer">
      <p className="mkt-vis__q">What is HDFC Bank's net interest margin?</p>
      <p>
        HDFC Bank's net interest margin was at <span className="num">3.16%</span> on total assets, and{" "}
        <span className="num">3.32%</span> based on interest earning assets for the quarter ended September 30, 2026.{" "}
        <span className="mkt-chip num">HDFC Bank Results FY27:p19</span>
      </p>
      <p className="mkt-vis__keys">
        <kbd className="num">J</kbd> next citation <kbd className="num">K</kbd> previous <kbd className="num">Esc</kbd> close the filing
      </p>
    </div>
  );
}

function MatrixVisual() {
  const rows = [
    { co: "HDFC Bank", cells: ["PAT ₹20,700 cr", "CAR 18.9%", "GNPA 1.11% vs 1.24%"] },
    { co: "Bajaj Finserv", cells: ["Total income ₹43,416 cr", "Solvency 229%", null] },
  ];
  return (
    <div className="mkt-vis mkt-vis--matrix" role="img" aria-label="Research Matrix preview: two companies, three questions, one cell still streaming">
      <div className="mkt-mx" aria-hidden="true">
        <span className="mkt-mx__h" />
        <span className="mkt-mx__h">Q2 FY27 headline</span>
        <span className="mkt-mx__h">Capital strength</span>
        <span className="mkt-mx__h">Against last year</span>
        {rows.map((r) => (
          <div key={r.co} className="mkt-mx__row">
            <span className="mkt-mx__co">{r.co}</span>
            {r.cells.map((c, i) =>
              c ? (
                <span key={i} className="mkt-mx__cell num">
                  {c}
                  <i className="mkt-mx__pill">cited</i>
                </span>
              ) : (
                <span key={i} className="mkt-mx__cell mkt-mx__cell--live">
                  <i className="mkt-shimmer" />
                  <i className="mkt-shimmer mkt-shimmer--short" />
                </span>
              ),
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

function ExcelVisual() {
  return (
    <div className="mkt-vis mkt-vis--excel" role="img" aria-label="Excel export preview with a live growth formula and citation links">
      <div className="mkt-xl__bar num" aria-hidden="true">
        <span className="mkt-xl__ref">E2</span>
        <span>=C2/D2-1</span>
      </div>
      <table className="mkt-xl num" aria-hidden="true">
        <thead>
          <tr>
            <th />
            <th>B Company</th>
            <th>C Sep 2026</th>
            <th>D Sep 2025</th>
            <th>E Growth</th>
            <th>F Source</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>2</td>
            <td>HDFC Bank</td>
            <td>9,712</td>
            <td>8,770</td>
            <td className="mkt-xl__formula">10.74%</td>
            <td className="mkt-xl__link">open page</td>
          </tr>
          <tr>
            <td>3</td>
            <td colSpan={5} className="mkt-xl__note">
              Average CASA deposits, ₹ billion. Sheets: Matrix, Sources, Audit
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function AuditVisual() {
  const rows = [
    ["query", "received question"],
    ["retrieval", "8 passages, HDFC Bank only"],
    ["computation", "yoy(9712, 8770)"],
    ["answer", "1 sentence, 1 citation"],
    ["export", "matrix.xlsx"],
  ];
  return (
    <div className="mkt-vis mkt-vis--audit" role="img" aria-label="Illustration of the audit ledger: five linked entries for one question">
      <ol className="mkt-ledger" aria-hidden="true">
        {rows.map(([kind, what], i) => (
          <li key={kind}>
            <span className="mkt-ledger__kind">{kind}</span>
            <span className="mkt-ledger__what">{what}</span>
            <span className="mkt-ledger__link num">
              <Link2 size={12} aria-hidden="true" />
              {i === 0 ? "genesis" : "prev hash"}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

const TABS: Tab[] = [
  {
    id: "answers",
    label: "Cited answers",
    icon: Highlighter,
    title: "Every sentence points at its page.",
    body: "Click a citation and the filing opens beside the answer, scrolled to the page, with the source paragraph boxed in amber. You check the claim in seconds instead of hunting through a 40-page PDF.",
    cta: { to: "/workspace", label: "Ask a question" },
    visual: <AnswerVisual />,
  },
  {
    id: "matrix",
    label: "Research Matrix",
    icon: Grid3x3,
    title: "Many companies, one grid.",
    body: "Pick companies as rows and questions or reported figures as columns. Cells fill in as they're answered, each with its own citation, and missing figures say 'Not disclosed' rather than guessing.",
    cta: { to: "/matrix", label: "Build a matrix" },
    visual: <MatrixVisual />,
  },
  {
    id: "excel",
    label: "Excel export",
    icon: FileSpreadsheet,
    title: "A spreadsheet you can audit.",
    body: "Figures stay real numbers, derived columns are live formulas, and every cell links back to the page it came from. The file is built on the server, so the browser can't alter a figure.",
    visual: <ExcelVisual />,
  },
  {
    id: "audit",
    label: "Audit trail",
    icon: ScrollText,
    title: "A record that can't be quietly edited.",
    body: "Each question, search, calculation, answer and export is written to an append-only ledger where every entry carries the hash of the one before it. It is kept for five years, as SEBI record-keeping expects.",
    visual: <AuditVisual />,
  },
];

export function FeatureTabs() {
  const [active, setActive] = useState(TABS[0].id);
  const reduce = useReducedMotion();
  const base = useId();
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const tab = TABS.find((t) => t.id === active) ?? TABS[0];

  const onKey = (e: KeyboardEvent, i: number) => {
    const keys: Record<string, number> = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 };
    let next: number | null = null;
    if (e.key in keys) next = (i + keys[e.key] + TABS.length) % TABS.length;
    if (e.key === "Home") next = 0;
    if (e.key === "End") next = TABS.length - 1;
    if (next === null) return;
    e.preventDefault();
    setActive(TABS[next].id);
    refs.current[next]?.focus();
  };

  return (
    <div className="mkt-tabs">
      <div role="tablist" aria-label="What ArthaLens does" aria-orientation="vertical" className="mkt-tabs__list">
        {TABS.map((t, i) => {
          const Icon = t.icon;
          const on = t.id === active;
          return (
            <button
              key={t.id}
              ref={(el) => {
                refs.current[i] = el;
              }}
              type="button"
              role="tab"
              id={`${base}-tab-${t.id}`}
              aria-selected={on}
              aria-controls={`${base}-panel-${t.id}`}
              tabIndex={on ? 0 : -1}
              className="mkt-tabs__tab"
              onClick={() => setActive(t.id)}
              onKeyDown={(e) => onKey(e, i)}
            >
              {on ? <motion.span layoutId={`${base}-rail`} className="mkt-tabs__rail" transition={{ duration: reduce ? 0 : 0.25 }} /> : null}
              <Icon size={17} aria-hidden="true" />
              {t.label}
            </button>
          );
        })}
      </div>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={tab.id}
          role="tabpanel"
          id={`${base}-panel-${tab.id}`}
          aria-labelledby={`${base}-tab-${tab.id}`}
          tabIndex={0}
          className="mkt-tabs__panel"
          initial={{ opacity: 0, y: reduce ? 0 : 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: reduce ? 0 : 0.2 }}
        >
          <div className="mkt-tabs__copy">
            <h3 className="mkt-h3">{tab.title}</h3>
            <p>{tab.body}</p>
            {tab.cta ? (
              <Link to={tab.cta.to} className="mkt-btn mkt-btn--ghost">
                {tab.cta.label}
              </Link>
            ) : null}
          </div>
          {tab.visual}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
