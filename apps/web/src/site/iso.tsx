import { animate, motion, type MotionValue, useMotionValue, useTransform } from "framer-motion";
import { useEffect, useId } from "react";
import { prefersReducedMotion } from "./ui";

/*
 * Isometric chrome-and-gold objects drawn in SVG. The hero scene is a bar chart that rises like a
 * metric growing, with the tallest gold bar outlined by the same citation box the workspace uses.
 */

const COS = Math.cos(Math.PI / 6);
type Tone = "chrome" | "gold";
type P = [number, number];

const proj = (s: number, x: number, y: number, z: number): P => [(x - y) * COS * s, (x + y) * 0.5 * s - z * s];
const path = (pts: P[]) => `M${pts.map(([x, y]) => `${x.toFixed(2)} ${y.toFixed(2)}`).join("L")}Z`;

export type PrismSpec = { x: number; y: number; w: number; d: number; h: number; z?: number; tone: Tone };

/** The three visible faces of a box (top, left, right) at height h. */
function faces(s: number, { x, y, w, d, z = 0 }: PrismSpec, h: number) {
  const p = (px: number, py: number, pz: number) => proj(s, px, py, pz);
  const top = z + h;
  return {
    top: path([p(x, y, top), p(x + w, y, top), p(x + w, y + d, top), p(x, y + d, top)]),
    left: path([p(x, y + d, z), p(x + w, y + d, z), p(x + w, y + d, top), p(x, y + d, top)]),
    right: path([p(x + w, y, z), p(x + w, y + d, z), p(x + w, y + d, top), p(x + w, y, top)]),
  };
}

function Gradients({ id }: { id: string }) {
  const stops = (a: string, b: string) => (
    <>
      <stop offset="0" style={{ stopColor: `var(${a})` }} />
      <stop offset="1" style={{ stopColor: `var(${b})` }} />
    </>
  );
  return (
    <defs>
      <linearGradient id={`${id}-chrome-top`} x1="0" y1="0" x2="1" y2="1">
        {stops("--chrome-top", "--chrome-right")}
      </linearGradient>
      <linearGradient id={`${id}-chrome-left`} x1="0" y1="0" x2="1" y2="0">
        {stops("--chrome-right", "--chrome-left")}
      </linearGradient>
      <linearGradient id={`${id}-chrome-right`} x1="0" y1="0" x2="1" y2="1">
        {stops("--chrome-top", "--chrome-edge")}
      </linearGradient>
      <linearGradient id={`${id}-gold-top`} x1="0" y1="0" x2="1" y2="1">
        {stops("--gold-top", "--gold-right")}
      </linearGradient>
      <linearGradient id={`${id}-gold-left`} x1="0" y1="0" x2="1" y2="0">
        {stops("--gold-right", "--gold-left")}
      </linearGradient>
      <linearGradient id={`${id}-gold-right`} x1="0" y1="0" x2="1" y2="1">
        {stops("--gold-top", "--gold-left")}
      </linearGradient>
      <radialGradient id={`${id}-sphere`} cx="0.35" cy="0.3" r="0.75">
        <stop offset="0" stopColor="#ffffff" />
        <stop offset="0.25" style={{ stopColor: "var(--chrome-top)" }} />
        <stop offset="0.7" style={{ stopColor: "var(--chrome-left)" }} />
        <stop offset="1" style={{ stopColor: "var(--chrome-edge)" }} />
      </radialGradient>
      <radialGradient id={`${id}-coin`} cx="0.35" cy="0.3" r="0.8">
        <stop offset="0" style={{ stopColor: "var(--gold-top)" }} />
        <stop offset="0.6" style={{ stopColor: "var(--gold-right)" }} />
        <stop offset="1" style={{ stopColor: "var(--gold-left)" }} />
      </radialGradient>
      <linearGradient id={`${id}-ribs`} x1="0" y1="0" x2="0.18" y2="0" spreadMethod="repeat">
        <stop offset="0" style={{ stopColor: "var(--chrome-left)" }} />
        <stop offset="0.5" style={{ stopColor: "var(--chrome-top)" }} />
        <stop offset="1" style={{ stopColor: "var(--chrome-left)" }} />
      </linearGradient>
      <filter id={`${id}-blur`} x="-50%" y="-50%" width="200%" height="200%">
        <feGaussianBlur stdDeviation="18" />
      </filter>
    </defs>
  );
}

function StaticPrism({ id, s, spec }: { id: string; s: number; spec: PrismSpec }) {
  const f = faces(s, spec, spec.h);
  return (
    <g>
      <path d={f.left} fill={`url(#${id}-${spec.tone}-left)`} />
      <path d={f.right} fill={`url(#${id}-${spec.tone}-right)`} />
      <path d={f.top} fill={`url(#${id}-${spec.tone}-top)`} />
    </g>
  );
}

function RisingPrism({ id, s, spec, progress }: { id: string; s: number; spec: PrismSpec; progress: MotionValue<number> }) {
  const left = useTransform(progress, (v) => faces(s, spec, spec.h * v).left);
  const right = useTransform(progress, (v) => faces(s, spec, spec.h * v).right);
  const top = useTransform(progress, (v) => faces(s, spec, spec.h * v).top);
  return (
    <g>
      <motion.path d={left} fill={`url(#${id}-${spec.tone}-left)`} />
      <motion.path d={right} fill={`url(#${id}-${spec.tone}-right)`} />
      <motion.path d={top} fill={`url(#${id}-${spec.tone}-top)`} />
    </g>
  );
}

const S = 40;
const BASE: PrismSpec = { x: -0.4, y: -0.2, w: 8.6, d: 5.4, h: 0.22, tone: "chrome" };
// Painted back to front so nearer bars cover farther ones.
const BARS: PrismSpec[] = (
  [
    { x: 0.4, y: 0.6, w: 1.4, d: 1.4, h: 0.9, z: 0.22, tone: "chrome" },
    { x: 2.6, y: 0.4, w: 1.2, d: 1.2, h: 1.5, z: 0.22, tone: "chrome" },
    { x: 5.0, y: 0.6, w: 1.4, d: 1.4, h: 1.1, z: 0.22, tone: "chrome" },
    { x: 0.2, y: 3.4, w: 1.1, d: 1.1, h: 1.2, z: 0.22, tone: "chrome" },
    { x: 1.8, y: 3.4, w: 1.1, d: 1.1, h: 2.0, z: 0.22, tone: "chrome" },
    { x: 3.4, y: 3.4, w: 1.1, d: 1.1, h: 3.6, z: 0.22, tone: "gold" },
    { x: 5.0, y: 3.4, w: 1.1, d: 1.1, h: 2.2, z: 0.22, tone: "chrome" },
    { x: 6.6, y: 3.4, w: 1.1, d: 1.1, h: 2.8, z: 0.22, tone: "gold" },
  ] as PrismSpec[]
).sort((a, b) => a.x + a.y - (b.x + b.y));
const HIGHLIGHT = BARS.findIndex((b) => b.h === 3.6);

/** The hero scene. Decorative: the headline beside it carries the meaning. */
export function IsoScene() {
  const id = useId().replace(/:/g, "");
  const reduce = prefersReducedMotion();
  const start = reduce ? 1 : 0.12;
  // One value per bar (fixed count, so hooks stay in a stable order).
  const p0 = useMotionValue(start);
  const p1 = useMotionValue(start);
  const p2 = useMotionValue(start);
  const p3 = useMotionValue(start);
  const p4 = useMotionValue(start);
  const p5 = useMotionValue(start);
  const p6 = useMotionValue(start);
  const p7 = useMotionValue(start);
  const progress = [p0, p1, p2, p3, p4, p5, p6, p7];

  useEffect(() => {
    if (reduce) return;
    const bars = [p0, p1, p2, p3, p4, p5, p6, p7];
    const controls = bars.map((mv, i) => animate(mv, 1, { duration: 1.1, delay: 0.25 + i * 0.09, ease: [0.2, 0.8, 0.2, 1] }));
    // After the rise the bars keep breathing a little, like a live market. The cited bar stays still.
    const timer = window.setTimeout(() => {
      bars.forEach((mv, i) => {
        if (i === HIGHLIGHT) return;
        controls.push(animate(mv, [1, 0.88 + (i % 3) * 0.03, 1], { duration: 4 + (i % 4), repeat: Infinity, ease: "easeInOut", delay: i * 0.35 }));
      });
    }, 2200);
    return () => {
      window.clearTimeout(timer);
      controls.forEach((c) => c.stop());
    };
  }, [reduce, p0, p1, p2, p3, p4, p5, p6, p7]);

  const hi = BARS[HIGHLIGHT];
  const z = hi.z ?? 0;
  const [hx1] = proj(S, hi.x, hi.y + hi.d, 0);
  const [hx2] = proj(S, hi.x + hi.w, hi.y, 0);
  const [, hyTop] = proj(S, hi.x, hi.y, z + hi.h);
  const [, hyBot] = proj(S, hi.x + hi.w, hi.y + hi.d, z);
  const box = { x: hx1 - 10, y: hyTop - 10, w: hx2 - hx1 + 20, h: hyBot - hyTop + 20 };

  const float = (dy: number, duration: number, delay = 0) =>
    reduce ? {} : { animate: { y: [0, -dy, 0] }, transition: { duration, repeat: Infinity, ease: "easeInOut" as const, delay } };

  const [sx, sy] = proj(S, 6.2, 0.2, 3.0);
  const [cx, cy] = proj(S, 0.4, 1.4, 3.2);
  const [kx, ky] = proj(S, 8.4, 4.4, 1.1);

  return (
    <svg className="iso-scene" viewBox="-300 -190 660 460" aria-hidden="true">
      <Gradients id={id} />
      <ellipse cx="40" cy="225" rx="300" ry="34" fill="var(--scene-shadow)" filter={`url(#${id}-blur)`} />
      <StaticPrism id={id} s={S} spec={BASE} />
      {BARS.map((b, i) => (
        <RisingPrism key={i} id={id} s={S} spec={b} progress={progress[i]} />
      ))}

      {/* the number this chart is about has an address */}
      <motion.rect
        x={box.x}
        y={box.y}
        width={box.w}
        height={box.h}
        rx="8"
        fill="none"
        stroke="var(--amber)"
        strokeWidth="2"
        strokeDasharray="6 5"
        initial={{ opacity: reduce ? 1 : 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: reduce ? 0 : 1.5, duration: 0.5 }}
      />
      <motion.g
        initial={{ opacity: reduce ? 1 : 0, y: reduce ? 0 : 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: reduce ? 0 : 1.7, duration: 0.4 }}
      >
        <rect x={box.x + box.w / 2 - 56} y={box.y - 36} width="112" height="26" rx="13" fill="var(--ink)" />
        <text x={box.x + box.w / 2} y={box.y - 19} textAnchor="middle" className="iso-scene__label">
          1.11% · p21
        </text>
      </motion.g>

      <motion.g {...float(10, 5)}>
        <circle cx={sx} cy={sy} r="30" fill={`url(#${id}-sphere)`} />
      </motion.g>
      <motion.g {...float(8, 6, 0.8)}>
        <ellipse cx={cx + 5} cy={cy} rx="22" ry="27" fill="var(--gold-left)" />
        <ellipse cx={cx} cy={cy} rx="22" ry="27" fill={`url(#${id}-coin)`} />
        <ellipse cx={cx} cy={cy} rx="15" ry="19" fill="none" stroke="var(--gold-left)" strokeOpacity="0.5" />
      </motion.g>
      <motion.g {...float(6, 7, 1.6)}>
        <ellipse cx={kx} cy={ky + 8} rx="22" ry="8" fill="var(--chrome-left)" />
        <rect x={kx - 22} y={ky - 26} width="44" height="34" fill={`url(#${id}-ribs)`} />
        <ellipse cx={kx} cy={ky - 26} rx="22" ry="8" fill="var(--chrome-top)" stroke="var(--chrome-left)" strokeWidth="0.6" />
      </motion.g>
    </svg>
  );
}

export type IconKind = "bars" | "cube" | "stack" | "grid" | "coin" | "sphere";

const ICONS: Record<Exclude<IconKind, "coin" | "sphere">, PrismSpec[]> = {
  bars: [
    { x: 0, y: 1.2, w: 0.8, d: 0.8, h: 0.9, tone: "chrome" },
    { x: 1, y: 1.2, w: 0.8, d: 0.8, h: 1.7, tone: "gold" },
    { x: 2, y: 1.2, w: 0.8, d: 0.8, h: 1.2, tone: "chrome" },
  ],
  cube: [{ x: 0.4, y: 0.4, w: 1.6, d: 1.6, h: 1.6, tone: "gold" }],
  stack: [
    { x: 0.2, y: 0.2, w: 2, d: 2, h: 0.4, tone: "chrome" },
    { x: 0.5, y: 0.5, w: 1.4, d: 1.4, h: 0.4, z: 0.5, tone: "chrome" },
    { x: 0.8, y: 0.8, w: 0.8, d: 0.8, h: 0.4, z: 1, tone: "gold" },
  ],
  grid: [
    { x: 0, y: 0, w: 0.9, d: 0.9, h: 0.6, tone: "chrome" },
    { x: 1.1, y: 0, w: 0.9, d: 0.9, h: 1.1, tone: "gold" },
    { x: 0, y: 1.1, w: 0.9, d: 0.9, h: 0.9, tone: "chrome" },
    { x: 1.1, y: 1.1, w: 0.9, d: 0.9, h: 0.5, tone: "chrome" },
  ],
};

/** Small isometric object used as a card icon. Decorative. */
export function IsoIcon({ kind, size = 56 }: { kind: IconKind; size?: number }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg className="iso-icon" width={size} height={size} viewBox="-36 -36 72 72" aria-hidden="true">
      <Gradients id={id} />
      {kind === "sphere" ? (
        <circle cx="0" cy="0" r="24" fill={`url(#${id}-sphere)`} />
      ) : kind === "coin" ? (
        <g>
          <ellipse cx="5" cy="0" rx="20" ry="25" fill="var(--gold-left)" />
          <ellipse cx="0" cy="0" rx="20" ry="25" fill={`url(#${id}-coin)`} />
          <ellipse cx="0" cy="0" rx="13" ry="17" fill="none" stroke="var(--gold-left)" strokeOpacity="0.55" />
        </g>
      ) : (
        <g transform="translate(0 10)">
          {[...ICONS[kind]]
            .sort((a, b) => a.x + a.y + (a.z ?? 0) - (b.x + b.y + (b.z ?? 0)))
            .map((spec, i) => (
              <StaticPrism key={i} id={id} s={17} spec={{ ...spec, x: spec.x - 1.2, y: spec.y - 1.2 }} />
            ))}
        </g>
      )}
    </svg>
  );
}
