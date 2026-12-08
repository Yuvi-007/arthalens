import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { FileText, MousePointerClick } from "lucide-react";
import { useId, useState } from "react";
import { DEMO_CASES } from "./content";

/**
 * The hero's interactive proof: pick a question, read the answer, click the figure, and the source
 * paragraph appears with the same amber box the workspace draws on the real PDF.
 */
export function VerifyDemo() {
  const [index, setIndex] = useState(0);
  const [open, setOpen] = useState(false);
  const reduce = useReducedMotion();
  const sourceId = useId();
  const c = DEMO_CASES[index];
  const [srcBefore, srcAfter] = c.source.split(c.figure);

  return (
    <div className="vd" aria-label="Try it: check where a number comes from" role="group">
      <div className="vd__questions" role="radiogroup" aria-label="Pick a question">
        {DEMO_CASES.map((d, i) => (
          <button
            key={d.id}
            type="button"
            role="radio"
            aria-checked={i === index}
            className="vd__q"
            onClick={() => {
              setIndex(i);
              setOpen(false);
            }}
          >
            {d.question}
          </button>
        ))}
      </div>

      <div className="vd__body" data-open={open || undefined}>
        <div className="vd__answer">
          <p className="vd__label">Answer</p>
          <p className="vd__text">
            {c.before}
            <button
              type="button"
              className="vd__figure num"
              aria-expanded={open}
              aria-controls={sourceId}
              onClick={() => setOpen((o) => !o)}
            >
              {c.figure}
            </button>
            {c.after}
          </p>
          <button type="button" className="vd__chip num" aria-expanded={open} aria-controls={sourceId} onClick={() => setOpen((o) => !o)}>
            <FileText size={13} aria-hidden="true" />
            {c.chip}
          </button>
          {!open ? (
            <p className="vd__hint">
              <MousePointerClick size={15} aria-hidden="true" /> Click the number to see where it came from
            </p>
          ) : null}
        </div>

        <div id={sourceId} className="vd__source" aria-live="polite">
          <AnimatePresence mode="wait" initial={false}>
            {open ? (
              <motion.article
                key={c.id}
                className="paper"
                aria-label={`Source: page ${c.page} of the HDFC Bank results`}
                initial={{ opacity: 0, y: reduce ? 0 : 16, rotate: reduce ? 0 : 0.6 }}
                animate={{ opacity: 1, y: 0, rotate: 0 }}
                exit={{ opacity: 0, y: reduce ? 0 : -8 }}
                transition={{ duration: reduce ? 0 : 0.35, ease: [0.2, 0.8, 0.2, 1] }}
              >
                <p className="paper__meta num">
                  <span>HDFC Bank · Q2 FY27 results</span>
                  <span>Page {c.page}</span>
                </p>
                <h3 className="paper__heading">{c.heading}</h3>
                {c.lead ? <p className="paper__dim">{c.lead}</p> : null}
                <p className="paper__hit">
                  <motion.span
                    className="paper__box"
                    aria-hidden="true"
                    initial={{ clipPath: reduce ? "inset(0 0 0 0)" : "inset(0 100% 0 0)" }}
                    animate={{ clipPath: "inset(0 0 0 0)" }}
                    transition={{ duration: reduce ? 0 : 0.7, delay: reduce ? 0 : 0.25, ease: [0.65, 0, 0.35, 1] }}
                  />
                  {srcBefore}
                  <mark className="num">{c.figure}</mark>
                  {srcAfter}
                </p>
                <p className="paper__dim">{c.trail}</p>
              </motion.article>
            ) : (
              <motion.div
                key="placeholder"
                className="vd__placeholder"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: reduce ? 0 : 0.2 }}
              >
                <span className="vd__lines" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                  <span />
                </span>
                <span>The source page opens here</span>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
