import { day } from "./dates";
import type { Kind, Kit, Program, Rules, Venue } from "./types";

export const RULES: Rules = {
  stepDays: { rack: 3, seats: 8, effects: 3, projection: 6 },
  commissionDays: 6,
  shiftSaves: 3,
  shiftCost: 24_000,
  seaDays: 30,
  airDays: 7,
  airCost: { rack: 12_000, seats: 88_000, effects: 21_000, projection: 34_000 },
  moveDays: 3,
  moveCost: 12_000,
  travelDays: 2,
  rebookCost: 6_000,
  impactLead: 40,
  singleLineLead: 21,
  networkLead: 10,
};

const MOTION: Kind[] = ["rack", "seats", "effects"];
const WIDE: Kind[] = ["rack", "projection"];
const BOTH: Kind[] = ["rack", "seats", "effects", "projection"];

const venue = (
  name: string, film: string, target: string, needs: Kind[], power: string, seats: number, screen: number,
  room: string, impact: string, singleLine: string, network: string, manuals: string,
  missLoss: number, dayLoss: number, crew: string, visit: number, pilot = false,
): Venue => ({
  id: name, name, pilot, film, target: day(target), power, seats, screen, needs, room: day(room), impact: day(impact),
  singleLine: day(singleLine), network: day(network), manuals: day(manuals), missLoss, dayLoss, crew, visit,
  shift: false, hold: false,
});

const kit = (id: string, kind: Kind, power: string, size: number, venueId: string, state: Kit["state"], date: string): Kit =>
  ({ id, kind, power, size, venue: venueId, state, date: day(date), air: false, added: 0 });

const N = "208 V 60 Hz";
const S = "380 V 50 Hz";

/** The set whose acceptance test has just failed, and how much later a second failure would make it. */
export const STORY_KIT = "SEAT-01";
export const SECOND_FAILURE = 10;

export function sample(): Program {
  return {
    today: day("2027-01-11"),
    venues: [
      venue("Dallas", "The Long Orbit", "2027-02-12", MOTION, N, 128, 0, "2027-01-15", "2026-11-16", "2026-12-07", "2026-12-14", "2027-02-01", 420_000, 9_000, "Crew A", 1),
      venue("Atlanta", "The Long Orbit", "2027-02-12", WIDE, N, 0, 18, "2027-01-18", "2026-11-23", "2026-12-14", "2026-12-21", "2027-02-01", 310_000, 7_000, "Crew B", 1),
      venue("Toronto", "Deepwater Nine", "2027-03-05", MOTION, N, 120, 0, "2027-01-25", "2026-12-07", "2027-01-15", "2027-01-18", "2027-02-15", 360_000, 8_000, "Crew B", 2),
      venue("Monterrey", "Deepwater Nine", "2027-03-05", BOTH, N, 132, 16, "2027-01-29", "2026-12-14", "2027-01-04", "2027-01-11", "2027-02-22", 380_000, 8_000, "Crew C", 1),
      venue("Bogotá", "Deepwater Nine", "2027-03-05", MOTION, N, 96, 0, "2027-02-01", "2026-12-14", "2027-01-08", "2027-01-15", "2027-02-22", 190_000, 5_000, "Crew A", 2),
      venue("Santiago", "Iron Meridian", "2027-03-26", MOTION, S, 104, 0, "2027-02-15", "2026-12-28", "2027-01-18", "2027-01-25", "2027-03-08", 240_000, 6_000, "Crew A", 3),
      venue("São Paulo", "Iron Meridian", "2027-03-26", WIDE, N, 0, 16, "2027-02-22", "2027-01-08", "2027-01-22", "2027-02-01", "2027-03-08", 280_000, 6_000, "Crew B", 3),
      venue("Pilot room", "Global funding review", "2027-03-15", ["rack", "effects"], N, 24, 0, "2027-01-18", "2026-11-30", "2026-12-14", "2026-12-21", "2027-02-01", 150_000, 2_000, "Crew C", 2, true),
    ],
    kits: [
      kit("SEAT-01", "seats", N, 132, "Dallas", "factory", "2027-02-12"),
      kit("SEAT-02", "seats", N, 128, "Toronto", "stock", "2027-01-13"),
      kit("SEAT-03", "seats", N, 140, "Monterrey", "moving", "2027-02-04"),
      kit("SEAT-04", "seats", N, 128, "Bogotá", "moving", "2027-02-09"),
      kit("SEAT-05", "seats", S, 104, "Santiago", "factory", "2027-01-20"),
      kit("FX-01", "effects", N, 132, "Dallas", "stock", "2027-01-14"),
      kit("FX-02", "effects", N, 132, "Toronto", "moving", "2027-01-28"),
      kit("FX-03", "effects", N, 140, "Monterrey", "moving", "2027-02-08"),
      kit("FX-04", "effects", N, 128, "Bogotá", "factory", "2027-01-15"),
      kit("FX-05", "effects", S, 104, "Santiago", "factory", "2027-01-25"),
      kit("FX-06", "effects", N, 40, "Pilot room", "stock", "2027-01-20"),
      kit("PROJ-01", "projection", "any", 18, "Atlanta", "moving", "2027-01-28"),
      kit("PROJ-02", "projection", "any", 18, "Monterrey", "moving", "2027-02-10"),
      kit("PROJ-03", "projection", "any", 16, "São Paulo", "factory", "2027-01-27"),
      kit("RACK-01", "rack", N, 0, "Dallas", "stock", "2027-01-12"),
      kit("RACK-02", "rack", N, 0, "Atlanta", "stock", "2027-01-15"),
      kit("RACK-03", "rack", N, 0, "Toronto", "stock", "2027-01-18"),
      kit("RACK-04", "rack", N, 0, "Monterrey", "stock", "2027-01-25"),
      kit("RACK-05", "rack", N, 0, "Bogotá", "stock", "2027-01-29"),
      kit("RACK-06", "rack", S, 0, "Santiago", "moving", "2027-02-10"),
      kit("RACK-07", "rack", N, 0, "São Paulo", "moving", "2027-02-15"),
      kit("RACK-08", "rack", N, 0, "Pilot room", "stock", "2027-01-15"),
    ],
    crews: [
      { id: "Crew A", free: day("2027-01-18"), fee: 0 },
      { id: "Crew B", free: day("2027-01-25"), fee: 0 },
      { id: "Crew C", free: day("2027-02-01"), fee: 0 },
      { id: "HQ crew", free: day("2027-02-08"), fee: 95_000 },
    ],
    rules: structuredClone(RULES),
    levers: { move: true, air: true, crews: true, shift: true, hire: true },
    limit: 250_000,
    committed: 0,
  };
}
