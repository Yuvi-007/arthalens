import { animate, motion, useInView, useReducedMotion } from "framer-motion";
import { type ReactNode, useEffect, useRef, useState } from "react";

/** Detects reduced motion straight from the media query (Framer's hook caches its first answer). */
export function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * The site's one motion idea: a citation box that draws itself around content when it scrolls into
 * view, the same gesture the workspace uses to show a source. Static under reduced motion.
 */
export function TraceBox({ children, className = "", delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, amount: 0.6 });
  const reduce = useReducedMotion();
  return (
    <div ref={ref} className={`trace ${className}`}>
      {children}
      <svg className="trace__svg" aria-hidden="true" preserveAspectRatio="none">
        <motion.rect
          width="100%"
          height="100%"
          rx="8"
          pathLength={1}
          initial={{ pathLength: reduce ? 1 : 0, opacity: reduce ? 1 : 0 }}
          animate={inView ? { pathLength: 1, opacity: 1 } : undefined}
          transition={{ duration: reduce ? 0 : 0.9, delay: reduce ? 0 : delay, ease: [0.65, 0, 0.35, 1] }}
        />
      </svg>
    </div>
  );
}

/** Counts up once when visible; announces only the final value. */
export function Counter({ value, prefix = "", suffix = "" }: { value: number; prefix?: string; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, amount: 0.5 });
  const [shown, setShown] = useState(() => (prefersReducedMotion() || value === 0 ? value : 0));

  useEffect(() => {
    if (!inView || prefersReducedMotion() || value === 0) {
      if (inView) setShown(value);
      return;
    }
    const c = animate(0, value, { duration: 1.1, ease: [0.2, 0.8, 0.2, 1], onUpdate: (v) => setShown(Math.round(v)) });
    return () => c.stop();
  }, [inView, value]);

  return (
    <span ref={ref} className="num" aria-label={`${prefix}${value}${suffix}`}>
      <span aria-hidden="true">
        {prefix ? <span className="counter__affix">{prefix}</span> : null}
        {shown}
        {suffix ? <span className="counter__affix">{suffix}</span> : null}
      </span>
    </span>
  );
}

export function SectionHead({ id, title, lede, children }: { id: string; title: string; lede?: string; children?: ReactNode }) {
  return (
    <div className="s-head">
      <h2 id={id} className="s-h2">
        {title}
      </h2>
      {lede ? <p className="s-lede">{lede}</p> : null}
      {children}
    </div>
  );
}
