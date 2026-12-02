import type { Box } from "./citation";

export interface Rect {
  left: number;
  top: number;
  width: number;
  height: number;
}

/**
 * Map a top-left box in PDF points onto a page rendered `renderedWidthPx` wide.
 * One scale factor for both axes, so the box tracks the page at any zoom.
 */
export function toViewportRect(box: Box, pageWidthPts: number, renderedWidthPx: number, padPx = 3): Rect {
  if (!(pageWidthPts > 0)) throw new Error("page width must be positive");
  const s = renderedWidthPx / pageWidthPts;
  const left = Math.max(0, box.x0 * s - padPx);
  const top = Math.max(0, box.y0 * s - padPx);
  return { left, top, width: box.x1 * s + padPx - left, height: box.y1 * s + padPx - top };
}
