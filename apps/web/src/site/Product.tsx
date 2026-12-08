import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { usePageMeta } from "../lib/seo";
import { SCENES } from "./content";
import { IsoIcon } from "./iso";
import { useHashScroll, useScrollTo } from "./scroll";

/** A small, honest picture of each feature, drawn from the real interface's parts. */
function SceneVisual({ id }: { id: string }) {
  switch (id) {
    case "ask":
      return (
        <div className="mock">
          <div className="mock__input">
            What is HDFC Bank's gross NPA ratio?<span className="mock__caret" aria-hidden="true" />
          </div>
          <div className="mock__row">
            <kbd className="num">Ctrl K</kbd> <span>jump here from anywhere</span>
          </div>
        </div>
      );
    case "cite":
      return (
        <div className="mock mock--split">
          <p className="mock__answer">
            Gross NPAs were at <b className="num">1.11%</b> of gross advances. <span className="chip num">p21</span>
          </p>
          <div className="mock__page">
            <span />
            <span />
            <span className="mock__hit" />
            <span />
          </div>
        </div>
      );
    case "compute":
      return (
        <div className="mock">
          <p className="mock__formula num">(9,712 − 8,770) ÷ 8,770 = 10.74%</p>
          <div className="mock__inputs">
            <span className="chip num">9,712 · p20</span>
            <span className="chip num">8,770 · p20</span>
          </div>
          <p className="mock__note">Worked out by a calculator, not the AI.</p>
        </div>
      );
    case "compare":
      return (
        <div className="mock mock--grid" role="img" aria-label="A grid with two companies and three columns">
          {["", "GNPA", "NIM", "CAR", "HDFC Bank", "1.11%", "3.16%", "18.9%", "Bajaj Finserv", "—", "—", "—"].map((cell, i) => (
            <span key={i} className={`num ${i < 4 || i % 4 === 0 ? "mock__head" : ""}`}>
              {cell}
            </span>
          ))}
        </div>
      );
    case "export":
      return (
        <div className="mock">
          <p className="mock__formula num">=(B2-C2)/C2</p>
          <div className="mock__sheets">
            <span>Matrix</span>
            <span>Sources</span>
            <span>Audit</span>
          </div>
          <p className="mock__note">Every cell links back to its page.</p>
        </div>
      );
    default:
      return (
        <ol className="mock mock--log">
          {["question", "search", "calculation", "answer", "export"].map((e, i) => (
            <li key={e} className="num">
              <span>#{1041 + i}</span> {e}
            </li>
          ))}
        </ol>
      );
  }
}

export function Product() {
  usePageMeta({
    title: "Product tour",
    description:
      "See how RetailEdge answers questions from company filings: ask, click a citation to see the source, check the maths, compare companies and export to Excel.",
    path: "/product",
    crumbs: [
      { name: "Home", path: "/" },
      { name: "Product tour", path: "/product" },
    ],
  });
  useHashScroll();
  const scrollTo = useScrollTo();
  const reduce = useReducedMotion();
  const [active, setActive] = useState(SCENES[0].id);
  const refs = useRef<Record<string, HTMLElement | null>>({});

  useEffect(() => {
    const io = new IntersectionObserver(
      (entries) => {
        const hit = entries.filter((e) => e.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (hit) setActive(hit.target.id);
      },
      { rootMargin: "-40% 0px -45% 0px", threshold: [0, 0.25, 0.5] },
    );
    Object.values(refs.current).forEach((el) => el && io.observe(el));
    return () => io.disconnect();
  }, []);

  const scene = SCENES.find((s) => s.id === active) ?? SCENES[0];

  return (
    <>
      <section className="page-hero" aria-labelledby="product-title">
        <div className="wrap page-hero__grid">
          <div>
          <p className="eyebrow">Product tour</p>
          <h1 id="product-title" className="display display--md">
            Everything RetailEdge does, in six short scenes
          </h1>
          <p className="page-hero__lede">Scroll through, or jump straight to the part you care about.</p>
          <nav aria-label="Tour scenes" className="jumps">
            {SCENES.map((s) => (
              <button
                key={s.id}
                type="button"
                className="jump"
                aria-current={active === s.id ? "step" : undefined}
                onClick={() => {
                  setActive(s.id);
                  const el = refs.current[s.id];
                  if (el) scrollTo(el);
                }}
              >
                {s.kicker}
              </button>
            ))}
          </nav>
          </div>
          <div className="page-hero__art">
            <IsoIcon kind="bars" size={148} />
          </div>
        </div>
      </section>

      <section className="tour wrap" aria-label="Tour">
        <div className="tour__stage" aria-hidden="true">
          <div className="tour__frame">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={scene.id}
                initial={{ opacity: 0, y: reduce ? 0 : 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: reduce ? 0 : -12 }}
                transition={{ duration: reduce ? 0 : 0.28 }}
              >
                <SceneVisual id={scene.id} />
              </motion.div>
            </AnimatePresence>
          </div>
        </div>
        <ol className="tour__scenes">
          {SCENES.map(({ id, kicker, title, body, icon: Icon }) => (
            <li
              key={id}
              id={id}
              ref={(el) => {
                refs.current[id] = el;
              }}
              className="tour__scene"
              data-active={active === id || undefined}
            >
              <p className="tour__kicker">
                <Icon size={16} aria-hidden="true" /> {kicker}
              </p>
              <h2 className="tour__title">{title}</h2>
              <p className="tour__body">{body}</p>
              <div className="tour__inline" aria-hidden="true">
                <SceneVisual id={id} />
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="cta" aria-labelledby="product-cta">
        <div className="wrap cta__inner">
          <h2 id="product-cta" className="s-h2">
            Ready to try it on a real filing?
          </h2>
          <div className="hero__ctas">
            <Link to="/workspace" className="btn btn--primary btn--lg">
              Open the workspace
            </Link>
            <Link to="/matrix" className="btn btn--ghost btn--lg">
              Open the Research Matrix
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
