import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath, URL } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

// pdf.js loads decoders (JPEG 2000 / JBIG2 for scanned filings), CMaps and fonts at runtime.
// Serve them from node_modules in dev and emit them into the build under /pdfjs/.
const PDFJS = fileURLToPath(new URL("./node_modules/pdfjs-dist/", import.meta.url));
const ASSET_DIRS = ["wasm", "cmaps", "standard_fonts", "iccs"];

function pdfjsAssets(): Plugin {
  return {
    name: "pdfjs-assets",
    configureServer(server) {
      server.middlewares.use("/pdfjs/", (req, res, next) => {
        const rel = decodeURIComponent((req.url ?? "").split("?")[0]).replace(/^\/+/, "");
        const [dir] = rel.split("/");
        if (!ASSET_DIRS.includes(dir) || rel.includes("..")) return next();
        try {
          res.end(readFileSync(join(PDFJS, rel)));
        } catch {
          next();
        }
      });
    },
    generateBundle() {
      for (const dir of ASSET_DIRS) {
        for (const name of readdirSync(join(PDFJS, dir))) {
          const path = join(PDFJS, dir, name);
          if (statSync(path).isFile()) {
            this.emitFile({ type: "asset", fileName: `pdfjs/${dir}/${name}`, source: readFileSync(path) });
          }
        }
      }
    },
  };
}

// Public origin for canonical links, OpenGraph, robots.txt and sitemap.xml (override with VITE_SITE_URL).
const SITE_URL = (process.env.VITE_SITE_URL || "https://retailedge.app").replace(/\/+$/, "");
process.env.VITE_SITE_URL = SITE_URL;
// Keep in sync with PUBLIC_PATHS in src/routes.tsx.
const PUBLIC_PATHS = ["/", "/product", "/filings", "/how-it-works", "/trust"];

function seoFiles(): Plugin {
  const robots = () =>
    ["User-agent: *", "Allow: /", "Disallow: /workspace", "Disallow: /matrix", "", `Sitemap: ${SITE_URL}/sitemap.xml`, ""].join("\n");
  const sitemap = () =>
    [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
      ...PUBLIC_PATHS.map(
        (p) => `  <url><loc>${SITE_URL}${p}</loc><changefreq>weekly</changefreq><priority>${p === "/" ? "1.0" : "0.8"}</priority></url>`,
      ),
      "</urlset>",
      "",
    ].join("\n");
  return {
    name: "seo-files",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.url === "/robots.txt") {
          res.setHeader("Content-Type", "text/plain; charset=utf-8");
          return res.end(robots());
        }
        if (req.url === "/sitemap.xml") {
          res.setHeader("Content-Type", "application/xml; charset=utf-8");
          return res.end(sitemap());
        }
        next();
      });
    },
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "robots.txt", source: robots() });
      this.emitFile({ type: "asset", fileName: "sitemap.xml", source: sitemap() });
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), pdfjsAssets(), seoFiles()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    port: 5173,
    strictPort: true,
    // The API stays on 127.0.0.1:8001; the browser only talks to this origin.
    proxy: { "/v1": { target: "http://127.0.0.1:8001", changeOrigin: false } },
  },
  test: {
    include: ["src/**/*.test.ts", "src/**/*.test.tsx"],
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
