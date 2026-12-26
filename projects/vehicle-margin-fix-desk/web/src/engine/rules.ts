import type { Rules } from "./model";

export const RULES: Rules = {
  shipDays: 26, bar: 90, closeout: 3, delivery: 25, dvNeed: 2000, gasDays: 36, wetLimit: 500, water: 236, residual: 4,
  mission: 120, leak: 42, leakSd: 8, power: 1500, powerPct: 2, radiator: 335, radiatorPct: 3, thrustCal: 1.2, cellCal: 0.8,
};

export type Field = { key: keyof Rules; label: string; unit: string; min: number; max: number };
export const FIELDS: { title: string; fields: Field[] }[] = [
  { title: "What it must do", fields: [
    { key: "shipDays", label: "Working days until it ships", unit: "days", min: 0, max: 400 },
    { key: "dvNeed", label: "Delta-v needed", unit: "m/s", min: 1, max: 20000 },
    { key: "gasDays", label: "Longest time to turn the water into gas", unit: "days", min: 1, max: 2000 },
    { key: "wetLimit", label: "Launch mass limit", unit: "kg", min: 1, max: 1e6 },
  ] },
  { title: "The vehicle", fields: [
    { key: "water", label: "Water loaded", unit: "kg", min: 1, max: 1e6 },
    { key: "residual", label: "Water that stays in the tank", unit: "kg", min: 0, max: 1e5 },
    { key: "mission", label: "Mission length for leaks", unit: "days", min: 0, max: 5000 },
    { key: "leak", label: "Measured leak", unit: "g a day", min: 0, max: 1e5 },
    { key: "leakSd", label: "Leak, one sigma", unit: "g a day", min: 0, max: 1e5 },
    { key: "power", label: "Orbit average power to the electrolyser", unit: "W", min: 1, max: 1e6 },
    { key: "powerPct", label: "Power, one sigma", unit: "%", min: 0, max: 30 },
    { key: "radiator", label: "Heat the radiator can shed", unit: "W", min: 1, max: 1e6 },
    { key: "radiatorPct", label: "Radiator, one sigma", unit: "%", min: 0, max: 30 },
  ] },
  { title: "How sure is sure", fields: [
    { key: "bar", label: "Chance each condition must reach", unit: "%", min: 50, max: 99.9 },
    { key: "delivery", label: "Doubt in what a fix promises, one sigma", unit: "%", min: 0, max: 60 },
    { key: "thrustCal", label: "Hot-fire meters, one sigma", unit: "%", min: 0, max: 20 },
    { key: "cellCal", label: "Electrolyser meters, one sigma", unit: "%", min: 0, max: 20 },
    { key: "closeout", label: "Close-out after the last fix", unit: "days", min: 0, max: 100 },
  ] },
];
