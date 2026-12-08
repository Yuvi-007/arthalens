import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import { toViewportRect } from "../lib/bbox";
import type { Citation } from "../lib/citation";

pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString();

// Range requests: pdf.js fetches only the byte ranges it needs, so a 118-page deck opens fast.
const PDF_OPTIONS = {
  disableAutoFetch: true,
  disableStream: true, // range requests only: never download the whole filing up front
  rangeChunkSize: 65536,
  wasmUrl: "/pdfjs/wasm/",
  cMapUrl: "/pdfjs/cmaps/",
  cMapPacked: true,
  standardFontDataUrl: "/pdfjs/standard_fonts/",
  iccUrl: "/pdfjs/iccs/",
};
const ZOOMS = [0.75, 1, 1.25, 1.5, 2];
const WINDOW = 2; // pages rendered either side of the visible one

interface Props {
  url: string;
  title: string;
  citation: Citation;
  position: string;
  onClose: () => void;
}

export function PdfViewer({ url, title, citation, position, onClose }: Props) {
  const scroller = useRef<HTMLDivElement>(null);
  const pageRefs = useRef(new Map<number, HTMLDivElement>());
  const [width, setWidth] = useState(640);
  const [zoomIndex, setZoomIndex] = useState(1);
  const [pages, setPages] = useState(0);
  const [visible, setVisible] = useState(citation.page);
  const [pagePts, setPagePts] = useState<Record<number, { w: number; h: number }>>({});
  const file = useMemo(() => ({ url }), [url]);
  const renderWidth = Math.round(width * ZOOMS[zoomIndex]);
  const fallback = pagePts[citation.page] ?? Object.values(pagePts)[0] ?? { w: 612, h: 792 };

  useLayoutEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.max(280, entry.contentRect.width - 48)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Track which page is in view so only nearby pages are rendered.
  useEffect(() => {
    const el = scroller.current;
    if (!el || !pages) return;
    const io = new IntersectionObserver(
      (entries) => {
        const top = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
        if (top) setVisible(Number((top.target as HTMLElement).dataset.page));
      },
      { root: el, threshold: 0.15 },
    );
    pageRefs.current.forEach((node) => io.observe(node));
    return () => io.disconnect();
  }, [pages]);

  // Jump to the cited page as soon as the document knows its page count, then to the box.
  const target = pagePts[citation.page];
  useEffect(() => {
    const node = pageRefs.current.get(citation.page);
    const el = scroller.current;
    if (!node || !el) return;
    if (!target) {
      el.scrollTo({ top: node.offsetTop - 24 }); // jump near the page; refine once its size is known
      return;
    }
    // Centre the box in the visible area (offsetTop is relative to the positioned scroller).
    const rect = toViewportRect(citation.box, target.w, renderWidth);
    const centre = node.offsetTop + rect.top + rect.height / 2 - el.clientHeight / 2;
    const top = Math.min(Math.max(0, centre), node.offsetTop + rect.top - 24);
    const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollTo({ top, behavior: smooth ? "smooth" : "auto" });
  }, [citation, pages, target, renderWidth]);

  return (
    <section aria-label="Source document" className="flex h-full min-h-0 flex-col bg-[var(--surface)]">
      <header className="flex items-center gap-3 border-b border-[var(--line)] bg-[var(--surface)] px-5 py-3 text-sm">
        <div className="min-w-0 flex-1">
          <p className="truncate font-semibold tracking-[-0.01em]">{title}</p>
          <p className="num text-xs text-[var(--ink-muted)]">
            page {visible} of {pages || "…"} · citation {position}
          </p>
        </div>
        <div className="flex items-center gap-1" role="group" aria-label="Zoom">
          <button
            type="button"
            className="h-8 w-8 rounded-full border border-[var(--line)] hover:border-[var(--ink)] disabled:opacity-40"
            onClick={() => setZoomIndex((z) => Math.max(0, z - 1))}
            disabled={zoomIndex === 0}
            aria-label="Zoom out"
          >
            −
          </button>
          <span className="num w-12 text-center text-xs">{Math.round(ZOOMS[zoomIndex] * 100)}%</span>
          <button
            type="button"
            className="h-8 w-8 rounded-full border border-[var(--line)] hover:border-[var(--ink)] disabled:opacity-40"
            onClick={() => setZoomIndex((z) => Math.min(ZOOMS.length - 1, z + 1))}
            disabled={zoomIndex === ZOOMS.length - 1}
            aria-label="Zoom in"
          >
            +
          </button>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="h-8 rounded-full bg-[var(--ink)] px-4 font-medium text-[var(--bg)]"
        >
          Close <kbd className="num ml-1 text-xs opacity-60">Esc</kbd>
        </button>
      </header>
      <div ref={scroller} className="relative min-h-0 flex-1 overflow-auto bg-[var(--bg-2)] px-6 py-6" data-testid="pdf-scroller">
        <Document
          file={file}
          options={PDF_OPTIONS}
          onLoadSuccess={(pdf) => setPages(pdf.numPages)}
          loading={<p className="text-sm text-[var(--ink-muted)]">Opening the filing…</p>}
          error={<p className="text-sm text-[var(--crimson)]">The filing could not be opened. The link may have expired; click the citation again.</p>}
        >
          {Array.from({ length: pages }, (_, i) => i + 1).map((n) => {
            const pts = pagePts[n] ?? fallback;
            const height = Math.round((renderWidth * pts.h) / pts.w);
            const near = Math.abs(n - visible) <= WINDOW || Math.abs(n - citation.page) <= WINDOW;
            const box = n === citation.page && pagePts[n] ? toViewportRect(citation.box, pagePts[n].w, renderWidth) : null;
            return (
              <div
                key={n}
                data-page={n}
                ref={(node) => {
                  if (node) pageRefs.current.set(n, node);
                  else pageRefs.current.delete(n);
                }}
                className="relative mx-auto mb-4 bg-white shadow-[0_10px_30px_-14px_rgb(0_0_0/0.5)]"
                style={{ width: renderWidth, height }}
              >
                {near ? (
                  <Page
                    pageNumber={n}
                    width={renderWidth}
                    renderTextLayer={false}
                    renderAnnotationLayer={false}
                    onLoadSuccess={(page) =>
                      setPagePts((prev) =>
                        prev[n] ? prev : { ...prev, [n]: { w: page.originalWidth, h: page.originalHeight } },
                      )
                    }
                  />
                ) : null}
                {box ? (
                  <div
                    key={`${citation.box.x0}-${citation.box.y0}-${renderWidth}`}
                    className="highlight"
                    data-testid="citation-box"
                    style={{ left: box.left, top: box.top, width: box.width, height: box.height }}
                  />
                ) : null}
              </div>
            );
          })}
        </Document>
      </div>
    </section>
  );
}
