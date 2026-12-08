import { motion, useMotionTemplate, useMotionValue, useReducedMotion, useSpring, useTransform } from "framer-motion";
import { type PointerEvent, useRef } from "react";

const MAX_TILT = 7;

/**
 * The hero's one orchestrated moment, built from a real eval answer: the question, the cited
 * sentence, then the filing page with the source paragraph boxed in amber, tilting with the pointer.
 */
export function TiltPreview() {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const px = useMotionValue(0.5);
  const py = useMotionValue(0.5);
  const spring = { stiffness: 160, damping: 20, mass: 0.6 };
  const rotateY = useSpring(useTransform(px, [0, 1], [-MAX_TILT, MAX_TILT]), spring);
  const rotateX = useSpring(useTransform(py, [0, 1], [MAX_TILT, -MAX_TILT]), spring);
  const gx = useTransform(px, (v) => `${v * 100}%`);
  const gy = useTransform(py, (v) => `${v * 100}%`);
  const glare = useMotionTemplate`radial-gradient(520px circle at ${gx} ${gy}, var(--m-glare), transparent 60%)`;

  const onMove = (e: PointerEvent<HTMLDivElement>) => {
    if (reduce || e.pointerType !== "mouse" || !ref.current) return;
    const r = ref.current.getBoundingClientRect();
    px.set((e.clientX - r.left) / r.width);
    py.set((e.clientY - r.top) / r.height);
  };
  const onLeave = () => {
    px.set(0.5);
    py.set(0.5);
  };

  const t = (delay: number) => ({ delay: reduce ? 0 : delay, duration: reduce ? 0 : 0.5, ease: [0.2, 0.8, 0.2, 1] as const });

  return (
    <div className="mkt-tilt" ref={ref} onPointerMove={onMove} onPointerLeave={onLeave}>
      <motion.figure
        className="mkt-tilt__card"
        style={reduce ? undefined : { rotateX, rotateY, transformPerspective: 1200 }}
        initial={{ opacity: 0, y: reduce ? 0 : 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={t(0.1)}
        aria-label="Preview: an ArthaLens answer with its citation open on the filing page"
      >
        {!reduce ? <motion.div className="mkt-tilt__glare" style={{ background: glare }} aria-hidden="true" /> : null}

        <div className="mkt-tilt__answer">
          <p className="mkt-tilt__q">What is HDFC Bank's gross NPA ratio?</p>
          <motion.p className="mkt-tilt__a" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={t(0.5)}>
            Gross non-performing assets were at <span className="num">1.11%</span> of gross advances as on September 30, 2026.{" "}
            <motion.span
              className="mkt-chip num"
              initial={{ boxShadow: "0 0 0 0 rgb(242 180 75 / 0)" }}
              animate={reduce ? undefined : { boxShadow: ["0 0 0 0 rgb(242 180 75 / 0)", "0 0 0 6px rgb(242 180 75 / 0.22)", "0 0 0 0 rgb(242 180 75 / 0)"] }}
              transition={{ delay: 1.1, duration: 0.7 }}
            >
              HDFC Bank Results FY27:p21
            </motion.span>
          </motion.p>
          <p className="mkt-tilt__meta">One sentence, one citation, checked against its source.</p>
        </div>

        <motion.div
          className="mkt-tilt__page"
          initial={{ opacity: 0, x: reduce ? 0 : 18 }}
          animate={{ opacity: 1, x: 0 }}
          transition={t(1.0)}
          aria-hidden="true"
        >
          <div className="mkt-tilt__pagehead">
            <span>HDFC Bank, Q2 FY27 results</span>
            <span className="num">page 21</span>
          </div>
          <div className="mkt-tilt__bars">
            <i style={{ width: "92%" }} />
            <i style={{ width: "86%" }} />
            <i style={{ width: "64%" }} />
          </div>
          <p className="mkt-tilt__h">Asset quality</p>
          <div className="mkt-tilt__para">
            <p>
              Gross non-performing assets were at 1.11% of gross advances as on September 30, 2026 (0.87% excluding NPAs in the
              agricultural segment), as against 1.17% as on June 30, 2026, and 1.24% as on September 30, 2025.
            </p>
            <motion.span
              className="mkt-tilt__box"
              initial={{ opacity: 0, scale: reduce ? 1 : 1.06 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={t(1.5)}
            />
          </div>
          <div className="mkt-tilt__bars">
            <i style={{ width: "88%" }} />
            <i style={{ width: "94%" }} />
            <i style={{ width: "71%" }} />
            <i style={{ width: "83%" }} />
          </div>
        </motion.div>
      </motion.figure>
    </div>
  );
}
