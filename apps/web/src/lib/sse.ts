export type StreamEvent = Record<string, unknown> & { type?: string };

/** Minimal Server-Sent Events parser over text chunks (fetch + ReadableStream). */
export async function* parseSSE(chunks: AsyncIterable<string>): AsyncGenerator<StreamEvent> {
  let buffer = "";
  const flush = function* (block: string): Generator<StreamEvent> {
    const data = block
      .split("\n")
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).replace(/^ /, ""))
      .join("\n");
    if (!data) return;
    try {
      yield JSON.parse(data) as StreamEvent;
    } catch {
      // Malformed event: skip it rather than break the whole answer.
    }
  };
  for await (const chunk of chunks) {
    buffer += chunk.replace(/\r\n?/g, "\n");
    let end: number;
    while ((end = buffer.indexOf("\n\n")) !== -1) {
      yield* flush(buffer.slice(0, end));
      buffer = buffer.slice(end + 2);
    }
  }
  if (buffer.trim()) yield* flush(buffer);
}
