import { useReducedMotion } from "framer-motion";
import { RotateCcw } from "lucide-react";
import { useState } from "react";
import { STEPS } from "./content";

/** Six steps as flip cards. Click, Enter or Space flips a card; each card is a toggle button. */
export function StepCards() {
  const [flipped, setFlipped] = useState<Set<string>>(new Set());
  const reduce = useReducedMotion();

  const toggle = (id: string) =>
    setFlipped((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  return (
    <ol className="mkt-flip-grid" data-reduced={reduce || undefined}>
      {STEPS.map((step, i) => {
        const on = flipped.has(step.id);
        const Icon = step.icon;
        return (
          <li key={step.id} className="mkt-flip">
            <button
              type="button"
              className="mkt-flip__inner"
              aria-pressed={on}
              data-flipped={on || undefined}
              data-testid={`step-card-${step.id}`}
              onClick={() => toggle(step.id)}
            >
              <span className="mkt-flip__face mkt-flip__front" aria-hidden={on}>
                <span className="mkt-flip__top">
                  <span className="mkt-flip__n num">{i + 1}</span>
                  <Icon size={20} aria-hidden="true" className="mkt-flip__icon" />
                </span>
                <span className="mkt-flip__title">{step.title}</span>
                <span className="mkt-flip__text">{step.summary}</span>
                <span className="mkt-flip__hint">
                  <RotateCcw size={13} aria-hidden="true" /> Flip for detail
                </span>
              </span>
              <span className="mkt-flip__face mkt-flip__back" aria-hidden={!on}>
                <span className="mkt-flip__top">
                  <span className="mkt-flip__n num">{i + 1}</span>
                  <span className="mkt-flip__title mkt-flip__title--sm">{step.title}</span>
                </span>
                <span className="mkt-flip__text">{step.detail}</span>
                <span className="mkt-flip__seen">{step.seen}</span>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
