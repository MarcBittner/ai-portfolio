import type { Measurement, Part } from "./engineering.js";

const PITCH = 25.4;

export function tubeField(radius = 90): { x: number; y: number }[] {
  const out: { x: number; y: number }[] = [];
  const rowH = (PITCH * Math.sqrt(3)) / 2;
  for (let row = -4; row <= 4; row++) {
    for (let col = -5; col <= 5; col++) {
      const x = Math.round((col * PITCH + (row & 1 ? PITCH / 2 : 0)) * 100) / 100;
      const y = Math.round(row * rowH * 100) / 100;
      if (Math.hypot(x, y) <= radius) out.push({ x, y });
    }
  }
  return out;
}

const circle = (x: number, y: number, dia: number, layer: string) => ["0", "CIRCLE", "8", layer, "10", `${x}`, "20", `${y}`, "40", `${dia / 2}`];
const text = (value: string, y: number) => ["0", "TEXT", "8", "NOTES", "10", "150", "20", `${y}`, "40", "4", "1", value];

function dxf(rev: string, holes: { x: number; y: number }[], extra: string[][], callouts: string[]) {
  return [
    "0", "SECTION", "2", "ENTITIES",
    ...circle(0, 0, 260, "OUTLINE"),
    ...holes.flatMap((h) => circle(h.x, h.y, 19.3, "TUBES")),
    ...extra.flat(),
    ...[`REV ${rev}`, ...callouts].flatMap((c, i) => text(c, 100 - i * 8)),
    "0", "ENDSEC", "0", "EOF",
  ].join("\n") + "\n";
}

export function seedDrawings() {
  const holes = tubeField();
  const tieRods = [[0, 110], [95, -55], [-95, -55]].map(([x, y]) => circle(x!, y!, 12.5, "TIE_RODS"));
  const drain = circle(0, -114, 10, "DRAIN");
  const drainB = circle(0, -106, 10, "DRAIN");
  return {
    A: dxf("A", holes, [...tieRods, drain], ["TUBE_HOLE_DIA 19.30 +0.15/-0.10", "PLATE_THICKNESS 38.00 +0.50/-0.50", "GROOVE_DEPTH 5.00 +0.25/-0.25", "MIN_LIGAMENT 4.00"]),
    B: dxf("B", holes, [...tieRods, drainB], ["TUBE_HOLE_DIA 19.30 +0.08/-0.05", "PLATE_THICKNESS 38.00 +0.50/-0.50", "GROOVE_DEPTH 5.20 +0.10/-0.05", "MIN_LIGAMENT 4.00"]),
  };
}

function mulberry32(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Invented inspection results: per part a mean offset for hole size and groove depth, plus noise. */
const PARTS: [string, Part["stage"], number, number, number][] = [
  ["TS-1041", "in stock", 19.31, 5.21, 38.1],
  ["TS-1042", "in stock", 19.27, 5.19, 37.9],
  ["TS-1043", "tubes rolled", 19.37, 5.02, 38.2],
  ["TS-1044", "machining", 19.23, 4.92, 38.0],
  ["TS-1045", "in stock", 19.3, 4.98, 37.8],
  ["TS-1046", "machining", 19.32, 5.22, 38.0],
  ["TS-1047", "in stock", 19.39, 5.2, 38.3],
  ["TS-1048", "machining", 19.3, 5.2, 38.1],
];

export function seedProduction(): { parts: Part[]; measurements: Measurement[] } {
  const rnd = mulberry32(7);
  const noise = (spread: number) => (rnd() + rnd() - 1) * spread;
  const count = tubeField().length;
  const round = (v: number) => Math.round(v * 1000) / 1000;
  const measurements: Measurement[] = [];
  for (const [serial, , hole, groove, plate] of PARTS) {
    for (let i = 1; i <= count; i++) measurements.push({ serial, feature: `TUBE_HOLE_DIA#${i}`, value: round(hole + noise(0.025)) });
    measurements.push({ serial, feature: "GROOVE_DEPTH", value: round(groove + noise(0.015)) });
    measurements.push({ serial, feature: "PLATE_THICKNESS", value: round(plate + noise(0.05)) });
  }
  return { parts: PARTS.map(([serial, stage]) => ({ serial, stage })), measurements };
}
