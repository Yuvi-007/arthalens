/// <reference types="vite/client" />
/// <reference types="vitest/config" />

interface ImportMetaEnv {
  /** Public origin used for canonical links, OpenGraph URLs, robots.txt and sitemap.xml. */
  readonly VITE_SITE_URL?: string;
}
