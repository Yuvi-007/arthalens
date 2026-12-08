import { useEffect } from "react";

export const SITE_URL = (import.meta.env.VITE_SITE_URL || "https://arthalens.app").replace(/\/+$/, "");
export const SITE_NAME = "ArthaLens";

export type PageMeta = { title: string; description: string; path: string; noindex?: boolean };

/** Absolute canonical URL for a route path. */
export function canonical(path: string): string {
  return `${SITE_URL}${path === "/" ? "/" : path}`;
}

function upsert(selector: string, create: () => HTMLElement, attr: string, value: string) {
  let el = document.head.querySelector<HTMLElement>(selector);
  if (!el) {
    el = create();
    document.head.appendChild(el);
  }
  el.setAttribute(attr, value);
}

const meta = (key: "name" | "property", id: string, content: string) =>
  upsert(
    `meta[${key}="${id}"]`,
    () => {
      const m = document.createElement("meta");
      m.setAttribute(key, id);
      return m;
    },
    "content",
    content,
  );

/** Sets title, description, canonical, OpenGraph and Twitter tags for the current route. */
export function applyPageMeta({ title, description, path, noindex }: PageMeta) {
  const fullTitle = title === SITE_NAME ? title : `${title} | ${SITE_NAME}`;
  const url = canonical(path);
  document.title = fullTitle;
  meta("name", "description", description);
  meta("name", "robots", noindex ? "noindex, nofollow" : "index, follow");
  meta("property", "og:title", fullTitle);
  meta("property", "og:description", description);
  meta("property", "og:url", url);
  meta("property", "og:type", "website");
  meta("property", "og:site_name", SITE_NAME);
  meta("name", "twitter:card", "summary_large_image");
  meta("name", "twitter:title", fullTitle);
  meta("name", "twitter:description", description);
  upsert(
    'link[rel="canonical"]',
    () => {
      const l = document.createElement("link");
      l.rel = "canonical";
      return l;
    },
    "href",
    url,
  );
}

export function usePageMeta(page: PageMeta) {
  const { title, description, path, noindex } = page;
  useEffect(() => applyPageMeta({ title, description, path, noindex }), [title, description, path, noindex]);
}
