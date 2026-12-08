import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { type ChangeEvent, type KeyboardEvent, useId, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { usePageMeta } from "../lib/seo";
import { PRESETS, STAGES } from "./content";
import { IsoIcon } from "./iso";
import { useHashScroll } from "./scroll";
import { SectionHead } from "./ui";

/** Year-on-year growth in percent, rounded to one decimal; null when the previous value can't divide. */
export function growth(current: number, prior: number): number | null {
  if (!Number.isFinite(current) || !Number.isFinite(prior) || prior <= 0) return null;
  return Math.round(((current - prior) / prior) * 1000) / 10;
}

const fmt = (n: number) => n.toLocaleString("en-IN", { maximumFractionDigits: 2 });

function Pipeline() {
  const [active, setActive] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const reduce = useReducedMotion();
  const base = useId();
  const stage = STAGES[active];

  const onKey = (e: KeyboardEvent) => {
    const next = { ArrowRight: active + 1, ArrowDown: active + 1, ArrowLeft: active - 1, ArrowUp: active - 1, Home: 0, End: STAGES.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    const i = (next + STAGES.length) % STAGES.length;
    setActive(i);
    tabs.current[i]?.focus();
  };

  return (
    <div className="pipe">
      <div role="tablist" aria-label="Steps in answering a question" aria-orientation="vertical" className="pipe__tabs" onKeyDown={onKey}>
        {STAGES.map((s, i) => {
          const Icon = s.icon;
          return (
            <button
              key={s.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              id={`${base}-tab-${s.id}`}
              role="tab"
              type="button"
              aria-selected={i === active}
              aria-controls={`${base}-panel`}
              tabIndex={i === active ? 0 : -1}
              className="pipe__tab"
              data-done={i < active || undefined}
              onClick={() => setActive(i)}
            >
              <span className="pipe__num num" aria-hidden="true">
                {i + 1}
              </span>
              <Icon size={17} aria-hidden="true" />
              <span className="pipe__name">{s.title}</span>
              <span className="pipe__short">{s.short}</span>
            </button>
          );
        })}
      </div>
      <div id={`${base}-panel`} role="tabpanel" aria-labelledby={`${base}-tab-${stage.id}`} className="pipe__panel" tabIndex={0}>
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={stage.id}
            initial={{ opacity: 0, x: reduce ? 0 : 12 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: reduce ? 0 : -12 }}
            transition={{ duration: reduce ? 0 : 0.22 }}
          >
            <p className="pipe__count num">
              Step {active + 1} of {STAGES.length}
            </p>
            <h3 className="pipe__title">{stage.title}</h3>
            <p className="pipe__body">{stage.body}</p>
            <p className="pipe__proof">{stage.proof}</p>
          </motion.div>
        </AnimatePresence>
        <div className="pipe__nav">
          <button type="button" className="btn btn--ghost" disabled={active === 0} onClick={() => setActive((a) => a - 1)}>
            Previous step
          </button>
          <button type="button" className="btn btn--primary" disabled={active === STAGES.length - 1} onClick={() => setActive((a) => a + 1)}>
            Next step
          </button>
        </div>
      </div>
    </div>
  );
}

function Sandbox() {
  const [presetId, setPresetId] = useState(PRESETS[0].id);
  const preset = PRESETS.find((p) => p.id === presetId);
  const [current, setCurrent] = useState(String(PRESETS[0].current));
  const [prior, setPrior] = useState(String(PRESETS[0].prior));
  const result = growth(Number(current), Number(prior));
  const matches = preset && result !== null && `${result}%` === preset.reported;

  const pick = (id: string) => {
    const p = PRESETS.find((x) => x.id === id)!;
    setPresetId(id);
    setCurrent(String(p.current));
    setPrior(String(p.prior));
  };
  const edit = (setter: (v: string) => void) => (e: ChangeEvent<HTMLInputElement>) => {
    setter(e.target.value);
    setPresetId("");
  };

  return (
    <div className="calc">
      <div className="segmented segmented--wrap" role="group" aria-label="Load a figure from HDFC Bank's Q2 FY27 results">
        {PRESETS.map((p) => (
          <button key={p.id} type="button" aria-pressed={presetId === p.id} onClick={() => pick(p.id)}>
            {p.label}
          </button>
        ))}
      </div>
      <div className="calc__grid">
        <label className="calc__field">
          <span>This year</span>
          <input className="num" inputMode="decimal" type="number" step="any" value={current} onChange={edit(setCurrent)} />
        </label>
        <label className="calc__field">
          <span>Last year</span>
          <input className="num" inputMode="decimal" type="number" step="any" value={prior} onChange={edit(setPrior)} />
        </label>
        <output className="calc__result" aria-live="polite">
          <span className="calc__label">Growth</span>
          <span className="calc__value num" data-testid="growth-result">
            {result === null ? "—" : `${result > 0 ? "+" : ""}${result}%`}
          </span>
        </output>
      </div>
      <p className="calc__formula num">
        {result === null
          ? "Enter a last-year value above zero."
          : `(${fmt(Number(current))} − ${fmt(Number(prior))}) ÷ ${fmt(Number(prior))} × 100 = ${result}%`}
      </p>
      {preset ? (
        <p className="calc__check" data-match={matches || undefined}>
          {matches
            ? `Matches the ${preset.reported} HDFC Bank reported on page ${preset.page}.`
            : `HDFC Bank reported ${preset.reported} on page ${preset.page}.`}{" "}
          Figures in {preset.unit}.
        </p>
      ) : (
        <p className="calc__check">Your own numbers. RetailEdge does exactly this sum, in code, for every growth rate.</p>
      )}
    </div>
  );
}

export function HowItWorks() {
  usePageMeta({
    title: "How it works",
    description:
      "Follow a question through RetailEdge in eight steps, from collecting NSE filings to citing the exact paragraph, and try the growth calculator it uses.",
    path: "/how-it-works",
    crumbs: [
      { name: "Home", path: "/" },
      { name: "How it works", path: "/how-it-works" },
    ],
  });
  useHashScroll();

  return (
    <>
      <section className="page-hero" aria-labelledby="how-title">
        <div className="wrap page-hero__grid">
          <div>
          <p className="eyebrow">How it works</p>
          <h1 id="how-title" className="display display--md">
            From a filing to a sentence you can check
          </h1>
          <p className="page-hero__lede">
            Every answer goes through the same eight steps. Click through them to see what happens to your question.
          </p>
          </div>
          <div className="page-hero__art">
            <IsoIcon kind="grid" size={148} />
          </div>
        </div>
      </section>

      <section className="section section--tight" aria-labelledby="pipeline-title">
        <div className="wrap">
          <h2 id="pipeline-title" className="sr-only">
            The eight steps
          </h2>
          <Pipeline />
        </div>
      </section>

      <section id="sandbox" className="section" aria-labelledby="sandbox-title">
        <div className="wrap">
          <SectionHead
            id="sandbox-title"
            title="Try the calculator"
            lede="The AI never does arithmetic. It picks a formula, and a calculator works out the answer from figures checked against the page. Load a figure, or type your own."
          />
          <Sandbox />
          <p className="section__after">
            Want the whole picture? <Link to="/trust">See the test results</Link>.
          </p>
        </div>
      </section>
    </>
  );
}
