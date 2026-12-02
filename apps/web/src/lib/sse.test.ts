import { describe, expect, it } from "vitest";
import { parseSSE } from "./sse";

async function* chunks(...parts: string[]) {
  for (const p of parts) yield p;
}

async function collect(parts: string[]) {
  const out = [];
  for await (const e of parseSSE(chunks(...parts))) out.push(e);
  return out;
}

describe("parseSSE", () => {
  it("parses events split across chunks with CRLF", async () => {
    const events = await collect([
      'event: status\r\ndata: {"type":"sta',
      'tus","stage":"retrieving"}\r\n\r\nevent: done\r\ndata: {"type":"done","status":"answered"}\r\n\r\n',
    ]);
    expect(events).toEqual([
      { type: "status", stage: "retrieving" },
      { type: "done", status: "answered" },
    ]);
  });

  it("ignores comments and keep-alive pings", async () => {
    expect(await collect([": ping - 2026\r\n\r\n", 'data: {"type":"done"}\n\n'])).toEqual([
      { type: "done" },
    ]);
  });

  it("joins multi-line data", async () => {
    expect(await collect(['data: {"type":\ndata: "sentence"}\n\n'])).toEqual([{ type: "sentence" }]);
  });

  it("flushes a final event without a trailing blank line", async () => {
    expect(await collect(['data: {"type":"done"}'])).toEqual([{ type: "done" }]);
  });

  it("skips malformed JSON instead of throwing", async () => {
    expect(await collect(["data: {oops\n\n", 'data: {"type":"done"}\n\n'])).toEqual([{ type: "done" }]);
  });

  it("handles CRLF split across chunks", async () => {
    expect(await collect(['data: {"type":"a"}\r', '\n\r\ndata: {"type":"b"}\r\n\r\n'])).toEqual([
      { type: "a" },
      { type: "b" },
    ]);
  });

  it("does not split one event on a chunk ending in CR", async () => {
    expect(await collect(["event: x\r", '\ndata: {"type":"c"}\r\n\r\n'])).toEqual([{ type: "c" }]);
  });
});
