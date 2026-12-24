import type { Brief, Item, Kind, Op, Priority, Project, Request, Use } from "../src/core/types";

export const brief: Brief = {
  siteW: 400, siteD: 400, statusDate: "2027-03-01", freezeDate: "2027-03-26", drawingDays: 3, contingency: 100_000,
  seatsOnSale: 0, paraSeatsOnSale: 0, paraWheelchairPct: 1, laneClear: 20, tentGap: 20, tentGroupMax: 15_000,
  gateInchPerPerson: 0.2, approachDepth: 25, moveFee: 1000, creditPct: 50,
  rates: { stand: 100, wheelchair: 500, camera: 10, tent: 10, structure: 10, vehicle: 1, generator: 5000, gate: 100 },
};

export const item = (id: string, kind: Kind, x: number, y: number, w: number, d: number, h = 0, use: Use = ""): Item =>
  ({ id, name: id, kind, use, x, y, w, d, h });

export const field = item("F", "field", 150, 175, 100, 50);

/** Four 24 ft gates: 288 in each, 1,440 people each, 5,760 in all. */
export const gates = [
  item("G1", "gate", 40, 0, 24, 3), item("G2", "gate", 300, 0, 24, 3),
  item("G3", "gate", 40, 397, 24, 3), item("G4", "gate", 300, 397, 24, 3),
];

export const add = (i: Item): Op => ({ action: "add", item: i });
export const req = (id: string, ops: Op[], priority: Priority = "Should"): Request => ({ id, from: "Team", title: id, priority, ops });

export const project = (plan: Item[], requests: Request[] = [], b: Partial<Brief> = {}): Project =>
  ({ venue: "Test", revision: 1, brief: { ...brief, ...b }, plan: [field, ...gates, ...plan], requests, reviewers: [] });
