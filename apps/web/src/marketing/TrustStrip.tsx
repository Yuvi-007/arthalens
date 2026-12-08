import { animate, useInView, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { EVAL_DATE, TRUST, type Trust } from "./content";

function Figure({ item, run }: { item: Trust; run: boolean }) {
  const reduce = useReducedMotion();
  const [shown, setShown] = useState(reduce || item.value === 0 ? item.value : 0);

  useEffect(() => {
    if (!run || reduce || item.value === 0) {
      setShown(item.value);
      return;
    }
    const controls = animate(0, item.value, { duration: 1.1, ease: [0.2, 0.8, 0.2, 1], onUpdate: (v) => setShown(Math.round(v)) });
    return () => controls.stop();
  }, [run, reduce, item.value]);

  return (
    <p className="mkt-trust__value num" aria-label={`${item.prefix ?? ""}${item.value}${item.suffix}`}>
      <span aria-hidden="true">
        {item.prefix ? <span className="mkt-trust__prefix">{item.prefix}</span> : null}
        {shown}
        <span className="mkt-trust__suffix">{item.suffix}</span>
      </span>
    </p>
  );
}

/** Live eval figures; counts up once when scrolled into view. */
export function TrustStrip() {
  const ref = useRef<HTMLElement>(null);
  const inView = useInView(ref, { once: true, amount: 0.35 });

  return (
    <section id="evals" ref={ref} className="mkt-section mkt-trust" aria-labelledby="evals-title">
      <div className="mkt-wrap">
        <div className="mkt-trust__head">
          <h2 id="evals-title" className="mkt-h2">
            Measured, not promised.
          </h2>
          <p className="mkt-lede">
            Results from the live evaluation of {EVAL_DATE}, run against the indexed filings with the same code you use.
          </p>
        </div>
        <ul className="mkt-trust__grid">
          {TRUST.map((item) => (
            <li key={item.label} className="mkt-trust__cell">
              <Figure item={item} run={inView} />
              <p className="mkt-trust__label">{item.label}</p>
              <p className="mkt-trust__note">{item.note}</p>
            </li>
          ))}
        </ul>
        <p className="mkt-trust__gap">
          <strong>Known weak spot:</strong> questions that compare two companies in one sentence passed 0 of 2 in the same run.
          Use the Research Matrix for side-by-side figures until that improves.
        </p>
      </div>
    </section>
  );
}
