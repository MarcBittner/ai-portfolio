import type { Area, Program, Vehicle } from "../shared/types";

export const vehicles: Vehicle[] = [
  { id: "ridgeline-suv", name: "Ridgeline SUV", trim: "Touring AWD", msrp: 38450 },
  { id: "cove-sedan", name: "Cove Sedan", trim: "Sport", msrp: 27900 },
  { id: "summit-pickup", name: "Summit Pickup", trim: "Crew Cab 4x4", msrp: 46800 },
  { id: "volt-hatch", name: "Volt Hatch", trim: "Long Range EV", msrp: 34200 },
];

export const areas: Area[] = [
  { id: "coast", name: "Coastal metro" },
  { id: "valley", name: "Inland valley" },
  { id: "mountain", name: "Mountain region" },
];
const areaFactor: Record<string, number> = { coast: 0.985, valley: 0.955, mountain: 1.012 };

export const programs: Program[] = [
  { id: "public", name: "No program", memberSaving: 0, color: "#1d4ed8" },
  { id: "credit-union", name: "Harbor Credit Union", memberSaving: 500, color: "#0f766e" },
  { id: "warehouse", name: "Bulk Barn Club", memberSaving: 750, color: "#9f1239" },
];

export const dealers = [
  { id: "bayside", name: "Bayside Motors", miles: 4, spread: -0.028 },
  { id: "foothill", name: "Foothill Auto", miles: 11, spread: 0.002 },
  { id: "junction", name: "Junction Cars", miles: 23, spread: 0.031 },
];

function random(seed: string): () => number {
  let h = 2166136261;
  for (const c of seed) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return () => {
    h = Math.imul(h ^ (h >>> 15), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    return ((h ^= h >>> 16) >>> 0) / 4294967296;
  };
}

const round50 = (n: number) => Math.round(n / 50) * 50;

export function localSales(vehicle: Vehicle, areaId: string): number[] {
  const next = random(`${vehicle.id}:${areaId}`);
  const centre = vehicle.msrp * areaFactor[areaId];
  return Array.from({ length: 180 }, () => round50(centre + (next() + next() + next() - 1.5) * vehicle.msrp * 0.055))
    .sort((a, b) => a - b);
}

export const listPrice = (vehicle: Vehicle, areaId: string, spread: number) =>
  round50(vehicle.msrp * (areaFactor[areaId] + spread));
export const floorPrice = (vehicle: Vehicle) => round50(vehicle.msrp * 0.9);
export const ceilingPrice = (vehicle: Vehicle) => round50(vehicle.msrp * 1.15);
