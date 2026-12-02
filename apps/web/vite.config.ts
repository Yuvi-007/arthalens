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

export default defineConfig({
  plugins: [react(), tailwindcss(), pdfjsAssets()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    port: 5173,
    strictPort: true,
    // The API stays on 127.0.0.1:8001; the browser only talks to this origin.
    proxy: { "/v1": { target: "http://127.0.0.1:8001", changeOrigin: false } },
  },
  test: { include: ["src/**/*.test.ts"] },
});
