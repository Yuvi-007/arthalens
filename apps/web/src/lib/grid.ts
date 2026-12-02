export interface Pos {
  r: number;
  c: number;
}

/** Arrow keys, Home and End inside a rows x cols grid; null for any other key. */
export function moveCell(pos: Pos, key: string, size: { rows: number; cols: number }): Pos | null {
  const clampR = (r: number) => Math.min(size.rows - 1, Math.max(0, r));
  const clampC = (c: number) => Math.min(size.cols - 1, Math.max(0, c));
  switch (key) {
    case "ArrowRight":
      return { r: pos.r, c: clampC(pos.c + 1) };
    case "ArrowLeft":
      return { r: pos.r, c: clampC(pos.c - 1) };
    case "ArrowDown":
      return { r: clampR(pos.r + 1), c: pos.c };
    case "ArrowUp":
      return { r: clampR(pos.r - 1), c: pos.c };
    case "Home":
      return { r: pos.r, c: 0 };
    case "End":
      return { r: pos.r, c: size.cols - 1 };
    default:
      return null;
  }
}
