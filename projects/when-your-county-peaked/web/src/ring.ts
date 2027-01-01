/** The chosen county's ring. An open one: the largest count came before a border change. */
export function ringPath(x: number, y: number, r: number, open: boolean): string {
  const point = (a: number) => `${(x + r * Math.cos(a)).toFixed(1)},${(y + r * Math.sin(a)).toFixed(1)}`;
  const arc = (from: number, to: number) => `A${r},${r} 0 ${to - from > Math.PI ? 1 : 0} 1 ${point(to)}`;
  // Two arcs: one arc that ends where it starts draws nothing.
  const [from, to] = open ? [-0.25 * Math.PI, 1.35 * Math.PI] : [0, 2 * Math.PI];
  const half = (from + to) / 2;
  return `M${point(from)}${arc(from, half)}${arc(half, to)}${open ? "" : "Z"}`;
}
