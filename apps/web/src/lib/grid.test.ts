import { describe, expect, it } from "vitest";
import { moveCell } from "./grid";

const size = { rows: 2, cols: 3 };

describe("moveCell", () => {
  it.each([
    ["ArrowRight", { r: 0, c: 0 }, { r: 0, c: 1 }],
    ["ArrowLeft", { r: 0, c: 1 }, { r: 0, c: 0 }],
    ["ArrowDown", { r: 0, c: 2 }, { r: 1, c: 2 }],
    ["ArrowUp", { r: 1, c: 2 }, { r: 0, c: 2 }],
    ["Home", { r: 1, c: 2 }, { r: 1, c: 0 }],
    ["End", { r: 1, c: 0 }, { r: 1, c: 2 }],
  ])("%s moves within the grid", (key, from, to) => {
    expect(moveCell(from, key, size)).toEqual(to);
  });

  it.each([
    ["ArrowLeft", { r: 0, c: 0 }],
    ["ArrowUp", { r: 0, c: 1 }],
    ["ArrowRight", { r: 1, c: 2 }],
    ["ArrowDown", { r: 1, c: 2 }],
  ])("%s stops at the edge", (key, from) => {
    expect(moveCell(from, key, size)).toEqual(from);
  });

  it("returns null for keys it does not handle", () => {
    expect(moveCell({ r: 0, c: 0 }, "j", size)).toBeNull();
  });
});
