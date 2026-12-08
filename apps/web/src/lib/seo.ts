import { useEffect } from "react";

export const SITE_URL = (import.meta.env.VITE_SITE_URL || "https://retailedge.app").replace(/\/+$/, "");
export const SITE_NAME = "RetailEdge";

export type Crumb = { name: string; path: string };
export type PageMeta = { title: string; description: string; path: string; noindex?: boolean; crumbs?: Crumb[] };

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

/** Breadcrumb JSON-LD for the current route (the site-wide graph lives in index.html). */
export function breadcrumbJsonLd(crumbs: Crumb[]) {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: crumbs.map((c, i) => ({ "@type": "ListItem", position: i + 1, name: c.name, item: canonical(c.path) })),
  };
}

/** Sets title, description, robots, canonical, OpenGraph, Twitter and breadcrumb tags for a route. */
export function applyPageMeta({ title, description, path, noindex, crumbs }: PageMeta) {
  const fullTitle = title === SITE_NAME ? `${SITE_NAME}: answers from company filings, with proof` : `${title} | ${SITE_NAME}`;
  const url = canonical(path);
  document.title = fullTitle;
  meta("name", "description", description);
  meta("name", "robots", noindex ? "noindex, nofollow" : "index, follow");
  meta("property", "og:title", fullTitle);
  meta("property", "og:description", description);
  meta("property", "og:url", url);
  meta("property", "og:type", "website");
  meta("property", "og:site_name", SITE_NAME);
  meta("property", "og:locale", "en_IN");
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

  const id = "route-jsonld";
  let script = document.getElementById(id) as HTMLScriptElement | null;
  if (crumbs?.length) {
    if (!script) {
      script = document.createElement("script");
      script.id = id;
      script.type = "application/ld+json";
      document.head.appendChild(script);
    }
    script.textContent = JSON.stringify(breadcrumbJsonLd(crumbs));
  } else {
    script?.remove();
  }
}

export function usePageMeta(page: PageMeta) {
  const { title, description, path, noindex, crumbs } = page;
  const crumbKey = JSON.stringify(crumbs ?? []);
  useEffect(
    () => applyPageMeta({ title, description, path, noindex, crumbs: JSON.parse(crumbKey) as Crumb[] }),
    [title, description, path, noindex, crumbKey],
  );
}
