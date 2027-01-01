export const SCENES = ["whole", "dial", "inside", "home"] as const;
export type Scene = (typeof SCENES)[number];

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const ease = (t: number) => t * t * (3 - 2 * t);
// The camera moves while one block of words leaves and the next arrives.
const HOLD = 0.47;

function locate(y: number, tops: number[]): { scene: number; part: number } {
  let i = 0;
  while (i < tops.length - 1 && y >= tops[i + 1]!) i++;
  if (i === tops.length - 1) return { scene: i, part: 0 };
  return { scene: i, part: clamp((y - tops[i]!) / (tops[i + 1]! - tops[i]!), 0, 1) };
}

/** A pure function of the scroll position: reading it back and forth gives the same picture. */
export function scenePosition(y: number, tops: number[], motion: boolean): number {
  const { scene, part } = locate(y, tops);
  if (!motion) return Math.min(tops.length - 1, scene + Math.round(part));
  return scene + ease(clamp((part - HOLD) / (1 - HOLD), 0, 1));
}

export function keepSpot(y: number, tops: number[]) {
  const spot = locate(y, tops);
  // Past the last scene's start there is no next top to measure against, so keep pixels.
  if (spot.scene === tops.length - 1) spot.part = y - tops[spot.scene]!;
  return spot;
}

export function scrollFor(spot: { scene: number; part: number }, tops: number[]): number {
  const start = tops[spot.scene]!;
  const next = tops[spot.scene + 1];
  return Math.round(next === undefined ? start + spot.part : start + spot.part * (next - start));
}

export const turn = (angle: number, by: number) => (((angle + by) % 360) + 360) % 360;

export function spoken(angle: number, market: Record<string, string>): string {
  const a = turn(angle, 0);
  const side = ({ 0: "view.front", 90: "view.left", 180: "view.back", 270: "view.right" } as Record<number, string>)[a];
  const degrees = `${a} ${market["view.degrees"]}`;
  if (!side) return degrees;
  return a === 0 ? market[side]! : `${market[side]}, ${degrees}`;
}

/** Which of the three compositions fits a frame of this width to height. */
export type Shape = "tall" | "mid" | "wide";
export const shapeOf = (aspect: number): Shape => (aspect < 0.7 ? "tall" : aspect < 1 ? "mid" : "wide");
