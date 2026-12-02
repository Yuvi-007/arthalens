import { describe, expect, it } from "vitest";
import { toViewportRect } from "./bbox";

const box = { x0: 270.26, y0: 184.32, x1: 300.07, y1: 189.21 };

describe("toViewportRect", () => {
  it("scales PDF points to rendered pixels", () => {
    const r = toViewportRect(box, 595.44, 1190.88, 0);
    expect(r.left).toBeCloseTo(540.52, 2);
    expect(r.top).toBeCloseTo(368.64, 2);
    expect(r.width).toBeCloseTo(59.62, 2);
    expect(r.height).toBeCloseTo(9.78, 2);
  });

  it("keeps the same relative position at any zoom", () => {
    const at1 = toViewportRect(box, 595.44, 600, 0);
    const at3 = toViewportRect(box, 595.44, 1800, 0);
    expect(at3.left / at1.left).toBeCloseTo(3, 6);
    expect(at3.height / at1.height).toBeCloseTo(3, 6);
  });

  it("pads outward and never leaves the page", () => {
    const r = toViewportRect({ x0: 0.5, y0: 0.5, x1: 10, y1: 10 }, 100, 100, 4);
    expect(r.left).toBe(0);
    expect(r.top).toBe(0);
    expect(r.width).toBeCloseTo(14, 6);
  });

  it("rejects a zero-width page", () => {
    expect(() => toViewportRect(box, 0, 600)).toThrow();
  });
});
