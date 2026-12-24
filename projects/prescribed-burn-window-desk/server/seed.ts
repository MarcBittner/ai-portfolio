import type { Compass, Receptor, Unit, Weather } from "./rules";

const u = (id: string, name: string, acres: number, lat: number, lon: number, fuel: string, t: [number, number], rh: [number, number], w: [number, number], windFrom: Compass[]): Unit =>
  ({ id, name, acres, lat, lon, fuel, tempMin: t[0], tempMax: t[1], rhMin: rh[0], rhMax: rh[1], windMin: w[0], windMax: w[1], windFrom });

export const UNITS: Unit[] = [
  u("BU-01", "Aspen Draw", 140, 39.06, -105.13, "Ponderosa pine litter", [40, 70], [20, 45], [4, 12], ["W", "NW", "SW"]),
  u("BU-02", "Cedar Bench", 310, 39.02, -105.09, "Grass and timber", [45, 75], [18, 40], [3, 10], ["W", "SW"]),
  u("BU-03", "Lost Spring", 85, 39.11, -105.16, "Slash piles", [20, 55], [25, 70], [0, 15], ["N", "NW", "W", "SW", "S"]),
  u("BU-04", "Quartz Ridge", 420, 38.97, -105.17, "Mixed conifer", [40, 65], [25, 45], [4, 10], ["NW", "N"]),
  u("BU-05", "Meadow Fork", 225, 39.095, -105.03, "Tall grass", [45, 72], [22, 45], [5, 14], ["W", "NW"]),
  u("BU-06", "Burnt Timber Gulch", 175, 39.00, -105.22, "Shrub and oak", [50, 78], [15, 35], [3, 9], ["SW", "S", "W"]),
];

export const RECEPTORS: Receptor[] = [
  { id: "R1", name: "Pine Valley School", kind: "School", lat: 39.062, lon: -105.075 },
  { id: "R2", name: "County Road 7", kind: "Highway", lat: 39.025, lon: -105.045 },
  { id: "R3", name: "Elk Meadows homes", kind: "Homes", lat: 39.10, lon: -105.11 },
  { id: "R4", name: "Valley Clinic", kind: "Clinic", lat: 38.955, lon: -105.12 },
];

const DAYS: [number, number, number, Compass][] = [
  [58, 31, 8, "W"], [64, 24, 9, "SW"], [71, 16, 17, "SW"], [49, 42, 7, "NW"], [42, 55, 5, "N"], [55, 33, 6, "W"], [61, 27, 11, "NW"],
];

// Small per-unit offsets stand in for elevation and aspect.
export function sampleForecast(unitIndex: number, day: number): Weather {
  const [t, rh, w, dir] = DAYS[day]!;
  return { tempF: t - (unitIndex % 3) * 2, rh: rh + (unitIndex % 4), windMph: w + (unitIndex % 2), windDir: dir };
}
export const DAY_COUNT = DAYS.length;
