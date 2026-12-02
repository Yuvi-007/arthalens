import { describe, expect, it } from "vitest";
import { parseCitation } from "./citation";

describe("parseCitation", () => {
  it("reads doc id, page and top-left box", () => {
    expect(parseCitation("[1a25f460842bbd8e:2:270.26,184.32,300.07,189.21]")).toEqual({
      docId: "1a25f460842bbd8e",
      page: 2,
      box: { x0: 270.26, y0: 184.32, x1: 300.07, y1: 189.21 },
    });
  });

  it.each([
    "",
    "[1a25f460842bbd8e:2]",
    "[XYZ:2:1,2,3,4]",
    "[1a25f460842bbd8e:0:1,2,3,4]",
    "[1a25f460842bbd8e:2:5,2,3,4]",
    "[1a25f460842bbd8e:2:1,2,3]",
    "1a25f460842bbd8e:2:1,2,3,4",
  ])("rejects %s", (raw) => {
    expect(parseCitation(raw)).toBeNull();
  });
});
