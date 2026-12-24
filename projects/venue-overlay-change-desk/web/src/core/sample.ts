import type { Brief, Item, Kind, Project, Request, Reviewer, Use } from "./types";

const i = (id: string, name: string, kind: Kind, x: number, y: number, w: number, d: number, h = 0, use: Use = ""): Item => ({ id, name, kind, use, x, y, w, d, h });

const plan: Item[] = [
  i("FOP", "Field of play", "field", 260, 165, 120, 90),
  i("ST-N", "North stand", "stand", 240, 89, 160, 66),
  i("ST-S", "South stand", "stand", 240, 265, 160, 66),
  i("ST-W", "West stand", "stand", 206, 165, 44, 90),
  i("ST-E", "East stand", "stand", 390, 165, 44, 90),
  i("AC-N", "North accessible deck", "wheelchair", 270, 147, 100, 8, 2),
  i("AC-S", "South accessible deck", "wheelchair", 270, 265, 100, 8, 2),
  i("AC-E", "East accessible deck", "wheelchair", 426, 170, 8, 80, 20),
  i("LN-N", "North fire lane", "lane", 0, 40, 640, 26),
  i("LN-E", "East fire lane", "lane", 500, 66, 26, 374),
  i("BC", "Broadcast compound", "vehicle", 300, 4, 140, 34, 13, "office"),
  i("GEN-1", "Generator set 1", "generator", 470, 10, 24, 16, 10),
  i("OPS", "Operations cabins", "structure", 545, 90, 70, 60, 12, "office"),
  i("PAV", "Park pavilion", "building", 545, 330, 60, 50, 18),
  i("HOS", "Hospitality marquee", "tent", 20, 200, 100, 100, 18, "hospitality"),
  i("VOL", "Volunteer tent", "tent", 40, 140, 60, 50, 14, "office"),
  i("KIT", "Catering kitchen", "tent", 140, 230, 40, 40, 14, "kitchen"),
  i("GA", "Gate A", "gate", 60, 437, 30, 3),
  i("GB", "Gate B", "gate", 300, 437, 34, 3),
  i("GC", "Gate C", "gate", 0, 95, 3, 20),
  i("GD", "Gate D", "gate", 637, 200, 3, 16),
];

const requests: Request[] = [
  { id: "CR-21", from: "Hospitality", title: "Extend the marquee by 30 ft", priority: "Should", ops: [{ action: "change", id: "HOS", to: { d: 130 } }] },
  { id: "CR-22", from: "Broadcast", title: "Deepen the compound for two more trucks", priority: "Must", ops: [{ action: "change", id: "BC", to: { d: 40 } }] },
  { id: "CR-23", from: "Energy", title: "Backup generator beside the north stand", priority: "Should", ops: [{ action: "add", item: i("GEN-2", "Generator set 2", "generator", 400, 62, 30, 18, 10) }] },
  { id: "CR-24", from: "Broadcast", title: "Main camera platform at the touchline", priority: "Must", ops: [{ action: "add", item: i("CAM-1", "Main camera platform", "camera", 312, 156, 16, 8, 8) }] },
  { id: "CR-25", from: "Event management", title: "Widen Gate A by 6 ft", priority: "Should", ops: [{ action: "change", id: "GA", to: { w: 36 } }] },
  { id: "CR-26", from: "Accessibility", title: "Fourth accessible deck, west stand", priority: "Must", ops: [{ action: "add", item: i("AC-W", "West accessible deck", "wheelchair", 206, 180, 8, 60, 20) }] },
  { id: "CR-27", from: "Sport", title: "Athlete call room at the field corner", priority: "Could", ops: [{ action: "add", item: i("CALL", "Athlete call room", "structure", 405, 262, 20, 20, 10, "office") }] },
  { id: "CR-28", from: "Partnerships", title: "Partner showcase tent inside Gate B", priority: "Could", ops: [{ action: "add", item: i("SHOW", "Partner showcase", "tent", 290, 385, 40, 35, 14, "standing") }] },
];

const reviewers: Reviewer[] = [
  { id: "ticketing", name: "Ticketing", stage: "internal", days: 5, watches: ["views"] },
  { id: "access", name: "Accessibility", stage: "internal", days: 3, watches: ["wheelchair", "gates"] },
  { id: "broadcast", name: "Broadcast", stage: "internal", days: 2, watches: ["broadcast"] },
  { id: "hospitality", name: "Hospitality", stage: "internal", days: 4, watches: ["hospitality"] },
  { id: "event", name: "Event management", stage: "internal", days: 3, watches: ["gates", "load"] },
  { id: "federation", name: "Sport federations", stage: "outside", days: 12, watches: ["field"] },
  { id: "fire", name: "Fire authority", stage: "outside", days: 8, watches: ["fire", "gates", "load"] },
  { id: "building", name: "Building plan check", stage: "outside", days: 10, watches: ["structures", "load"] },
];

const brief: Brief = {
  siteW: 640, siteD: 440, statusDate: "2027-03-01", freezeDate: "2027-03-26", drawingDays: 3, contingency: 215_000,
  seatsOnSale: 4950, paraSeatsOnSale: 4500, paraWheelchairPct: 1.2, laneClear: 20, tentGap: 20, tentGroupMax: 15_000,
  gateInchPerPerson: 0.2, approachDepth: 25, moveFee: 4500, creditPct: 50,
  rates: { stand: 160, wheelchair: 1900, camera: 95, tent: 24, structure: 70, vehicle: 9, generator: 46_000, gate: 900 },
};

export const sample = (): Project => structuredClone({ venue: "Harbor Court, temporary arena", revision: 14, brief, plan, requests, reviewers });
