/** Scroll position to shape: 0 the map, 1 the piles, 2 the people. Flat stretches let each shape rest. */
const KNOTS: [number, number][] = [[0, 0], [0.15, 0], [1.05, 1], [1.4, 1], [2.25, 2], [2.4, 2]];
const RESTS = [0, 1.22, 2.33];
export const TRACK = 2.4; // screen heights of scrolling

export function progressAt(scrolled: number, screen: number): number {
  const s = scrolled / screen;
  for (let k = 1; k < KNOTS.length; k++) {
    const [a, pa] = KNOTS[k - 1], [b, pb] = KNOTS[k];
    if (s <= b) return s <= a ? pa : pa + ((pb - pa) * (s - a)) / (b - a);
  }
  return 2;
}

export const scrollFor = (step: number, screen: number) => Math.round(RESTS[step] * screen);
