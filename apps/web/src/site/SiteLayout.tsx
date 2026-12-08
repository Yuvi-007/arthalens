import "./site.css";
import "lenis/dist/lenis.css";
import Lenis from "lenis";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useOutlet } from "react-router-dom";
import { CommandPalette } from "./CommandPalette";
import { Footer } from "./Footer";
import { Navbar } from "./Navbar";
import { ScrollContext, type ScrollTo } from "./scroll";
import { prefersReducedMotion } from "./ui";

/**
 * Shell for the public pages only. Lenis smooth scrolling is created here and destroyed before the
 * workspace or matrix renders; it never starts when the visitor prefers reduced motion.
 */
export function SiteLayout() {
  const reduce = useReducedMotion();
  const location = useLocation();
  const outlet = useOutlet();
  const lenis = useRef<Lenis | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    if (prefersReducedMotion()) return;
    const instance = new Lenis({ autoRaf: true, lerp: 0.11, anchors: false });
    lenis.current = instance;
    return () => {
      instance.destroy();
      lenis.current = null;
    };
  }, []);

  const scrollTo = useCallback<ScrollTo>((target) => {
    const offset = typeof target === "number" ? 0 : -84;
    if (lenis.current) lenis.current.scrollTo(target, { offset, immediate: target === 0 });
    else if (typeof target === "number") window.scrollTo(0, target);
    else target.scrollIntoView({ block: "start" });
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
      <div className="site">
        <a href="#main" className="skip-link">
          Skip to content
        </a>
        <Navbar onOpenPalette={() => setPaletteOpen(true)} />
        <AnimatePresence mode="wait" initial={false}>
          <motion.main
            id="main"
            key={location.pathname}
            className="site-main"
            initial={{ opacity: 0, y: reduce ? 0 : 14 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: reduce ? 0 : -8 }}
            transition={{ duration: reduce ? 0 : 0.3, ease: [0.2, 0.8, 0.2, 1] }}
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
