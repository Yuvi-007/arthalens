import { createContext, useContext, useEffect } from "react";
import { useLocation } from "react-router-dom";

export type ScrollTo = (target: HTMLElement | number) => void;

export const ScrollContext = createContext<ScrollTo>((t) => {
  if (typeof t === "number") window.scrollTo(0, t);
  else t.scrollIntoView();
});

export const useScrollTo = () => useContext(ScrollContext);

/** Scrolls to the location hash (or the top) when a page mounts or the hash changes. */
export function useHashScroll() {
  const scrollTo = useScrollTo();
  const { hash, pathname } = useLocation();
  useEffect(() => {
    const id = hash.slice(1);
    const el = id ? document.getElementById(decodeURIComponent(id)) : null;
    scrollTo(el ?? 0);
  }, [hash, pathname, scrollTo]);
}
