import type { Change, Plan } from "./model";

const c = (id: string, title: string, author: string, area: string, risk: Change["risk"], lines: number,
  promise: string | null, waited: number, missing: Change["missing"] = [], ready = 0): Change =>
  ({ id, title, author, area, risk, lines, promise, waited, missing, ready });

/** Invented team, promises and changes. */
export const sample = (): Plan => ({
  areas: ["Dispatch", "Driver app", "Tracking", "Billing"],
  people: [
    { id: "ines", name: "Ines", minutes: 90, away: [], owns: ["Dispatch", "Tracking"] },
    { id: "tomas", name: "Tomas", minutes: 120, away: [], owns: ["Driver app"] },
    { id: "priya", name: "Priya", minutes: 90, away: [], owns: ["Billing"] },
    { id: "caleb", name: "Caleb", minutes: 120, away: [], owns: ["Driver app"] },
    { id: "noor", name: "Noor", minutes: 150, away: [], owns: [] },
    { id: "mateo", name: "Mateo", minutes: 60, away: [4], owns: ["Billing"] },
  ],
  promises: [
    { id: "reroute", name: "Reroute when a driver drops out", due: 3, must: true, kind: "roadmap" },
    { id: "photo", name: "Photo proof at the door", due: 4, must: true, kind: "roadmap" },
    { id: "window", name: "Live arrival window", due: 4, must: false, kind: "roadmap" },
    { id: "refund", name: "Refund a missed time slot", due: 7, must: false, kind: "roadmap" },
    { id: "geocoder", name: "Retire the old address lookup", due: 8, must: false, kind: "health" },
  ],
  changes: [
    c("412", "Tidy dispatch log messages", "noor", "Dispatch", "low", 520, null, 6),
    c("415", "Move old address lookups to the new service", "caleb", "Dispatch", "medium", 480, "geocoder", 5),
    c("418", "Offer dropped stops to nearby drivers", "tomas", "Dispatch", "high", 420, "reroute", 4),
    c("421", "Take a photo before marking a stop done", "priya", "Driver app", "medium", 360, "photo", 4),
    c("424", "Recalculate arrival window on every ping", "mateo", "Tracking", "medium", 640, "window", 3),
    c("425", "Keep driver order when a route changes", "caleb", "Dispatch", "high", 260, "reroute", 2, ["tests", "run"]),
    c("427", "Refund rules for late slots", "ines", "Billing", "high", 300, "refund", 2),
    c("428", "Show the photo on the tracking page", "noor", "Tracking", "low", 280, "photo", 2),
    c("430", "Dark mode for the driver app", "noor", "Driver app", "low", 640, null, 1),
    c("431", "Text the customer when the window moves", "tomas", "Tracking", "medium", 430, "window", 0),
    c("433", "Delete the old address tables", "mateo", "Dispatch", "medium", 210, "geocoder", 0, ["plan"], 2),
  ],
  repairs: [{ id: "flaky-1", test: "assigns the nearest free driver", area: "Dispatch", holder: "ines", minutes: 150 }],
  reviews: [
    { id: "r1", reviewer: "ines", change: "398", area: "Dispatch", risk: "high", lines: 310, minutes: 95, escaped: false },
    { id: "r2", reviewer: "ines", change: "399", area: "Tracking", risk: "medium", lines: 420, minutes: 80, escaped: false },
    { id: "r3", reviewer: "ines", change: "401", area: "Dispatch", risk: "medium", lines: 380, minutes: 75, escaped: false },
    { id: "r4", reviewer: "ines", change: "404", area: "Dispatch", risk: "low", lines: 350, minutes: 50, escaped: false },
    { id: "r5", reviewer: "ines", change: "409", area: "Tracking", risk: "high", lines: 240, minutes: 70, escaped: false },
    { id: "r6", reviewer: "tomas", change: "400", area: "Driver app", risk: "medium", lines: 610, minutes: 25, escaped: true },
    { id: "r7", reviewer: "tomas", change: "403", area: "Driver app", risk: "medium", lines: 540, minutes: 20, escaped: false },
    { id: "r8", reviewer: "tomas", change: "407", area: "Driver app", risk: "low", lines: 90, minutes: 15, escaped: false },
    { id: "r9", reviewer: "caleb", change: "402", area: "Driver app", risk: "low", lines: 200, minutes: 30, escaped: false },
    { id: "r10", reviewer: "priya", change: "405", area: "Billing", risk: "medium", lines: 260, minutes: 55, escaped: false },
    { id: "r11", reviewer: "priya", change: "408", area: "Billing", risk: "high", lines: 150, minutes: 45, escaped: false },
    { id: "r12", reviewer: "mateo", change: "406", area: "Billing", risk: "low", lines: 120, minutes: 20, escaped: false },
  ],
  bar: { low: 400, medium: 300, high: 200 },
});
