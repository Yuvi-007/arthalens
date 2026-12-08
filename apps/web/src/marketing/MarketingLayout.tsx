import "@fontsource-variable/newsreader/opsz.css";
import "lenis/dist/lenis.css";
import "./marketing.css";
import Lenis from "lenis";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useLocation, useOutlet } from "react-router-dom";
import { CommandPalette } from "./CommandPalette";
import { Footer } from "./Footer";
import { Navbar } from "./Navbar";

type ScrollTo = (target: HTMLElement | number) => void;
const ScrollContext = createContext<ScrollTo>((t) => {
  if (typeof t === "number") window.scrollTo(0, t);
  else t.scrollIntoView();
});

/** Scrolls to the location hash (or the top) when a marketing page mounts or the hash changes. */
export function useHashScroll() {
  const scrollTo = useContext(ScrollContext);
  const { hash, pathname } = useLocation();
  useEffect(() => {
    const id = hash.slice(1);
    const el = id ? document.getElementById(decodeURIComponent(id)) : null;
    scrollTo(el ?? 0);
  }, [hash, pathname, scrollTo]);
}

/**
 * Shell for `/` and `/how-it-works` only. Lenis smooth scrolling lives here, so it is created when a
 * marketing page mounts and destroyed before the workspace or matrix renders.
 */
export function MarketingLayout() {
  const reduce = useReducedMotion();
  const location = useLocation();
  const outlet = useOutlet();
  const lenis = useRef<Lenis | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    // Read the media query directly on mount: Lenis must never start for users who asked for less motion.
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const instance = new Lenis({ autoRaf: true, lerp: 0.12, anchors: false });
    lenis.current = instance;
    return () => {
      instance.destroy();
      lenis.current = null;
    };
  }, []);

  const scrollTo = useCallback<ScrollTo>((target) => {
    const offset = typeof target === "number" ? 0 : -88;
    if (lenis.current) {
      lenis.current.scrollTo(target, { offset, immediate: target === 0 });
    } else if (typeof target === "number") {
      window.scrollTo(0, target);
    } else {
      target.scrollIntoView({ block: "start" });
    }
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((open) => !open);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <ScrollContext.Provider value={scrollTo}>
      <div className="mkt">
        <a href="#main" className="skip-link">
          Skip to content
        </a>
        <Navbar onOpenPalette={() => setPaletteOpen(true)} />
        <AnimatePresence mode="wait" initial={false}>
          <motion.main
            id="main"
            key={location.pathname}
            className="mkt-main"
            initial={{ opacity: 0, y: reduce ? 0 : 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: reduce ? 0 : -8 }}
            transition={{ duration: reduce ? 0 : 0.28, ease: [0.2, 0.8, 0.2, 1] }}
          >
            {outlet}
          </motion.main>
        </AnimatePresence>
        <Footer />
        <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
      </div>
    </ScrollContext.Provider>
  );
}
