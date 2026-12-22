import type { Message } from "./contract.js";

export const FLEET = [
  { equipment: "EX-101", name: "Excavator 20t", site: "North interchange", device: "trk-01", firmware: "3.8", hours: 4182.4, lat: 40.5187, lon: -74.4121 },
  { equipment: "EX-114", name: "Excavator 36t", site: "North interchange", device: "trk-02", firmware: "3.8", hours: 6920.1, lat: 40.5191, lon: -74.4135 },
  { equipment: "WL-207", name: "Wheel loader", site: "Quarry yard", device: "trk-03", firmware: "3.8", hours: 2755.8, lat: 40.5602, lon: -74.3357 },
  { equipment: "DZ-031", name: "Dozer D6", site: "Quarry yard", device: "trk-04", firmware: "3.8", hours: 8311.0, lat: 40.5611, lon: -74.3349 },
  { equipment: "SS-412", name: "Skid steer", site: "Harbor lot", device: "trk-05", firmware: "4.1", hours: 1204.6, lat: 40.6689, lon: -74.1452 },
  { equipment: "CR-009", name: "Crawler crane", site: "Harbor lot", device: "trk-06", firmware: "4.1", hours: 3490.2, lat: 40.6694, lon: -74.1447 },
  { equipment: "GR-055", name: "Motor grader", site: "Route 9 widening", device: "trk-07", firmware: "4.1", hours: 5127.9, lat: 40.4312, lon: -74.3021 },
  { equipment: "CP-120", name: "Road compactor", site: "Route 9 widening", device: "trk-08", firmware: "4.4", hours: 1873.3, lat: 40.4318, lon: -74.3010 },
  { equipment: "GN-640", name: "Generator 100kW", site: "Route 9 widening", device: "trk-09", firmware: "4.4", hours: 9655.7, lat: 40.4321, lon: -74.3015 },
  { equipment: "HT-318", name: "Haul truck", site: "Quarry yard", device: "trk-10", firmware: "4.4", hours: 7044.5, lat: 40.5598, lon: -74.3362 },
];

export type Unit = (typeof FLEET)[number];

/** Older firmware never sends battery_pct; only 4.4 sends fuel_pct. */
export function message(unit: Unit, step: number, at: Date, eventId: string): Message {
  const m: Message = {
    event_id: eventId,
    device_id: unit.device,
    equipment_id: unit.equipment,
    firmware: unit.firmware,
    recorded_at: at.toISOString(),
    lat: Number((unit.lat + step * 0.0001).toFixed(5)),
    lon: Number((unit.lon - step * 0.0001).toFixed(5)),
    engine_hours: Number((unit.hours + step * 0.1).toFixed(1)),
  };
  if (unit.firmware !== "3.8") m.battery_pct = 90 - (step % 40);
  if (unit.firmware === "4.4") m.fuel_pct = 70 - (step % 30);
  return m;
}

export const recordedCorpus = (): Message[] =>
  FLEET.flatMap((unit) => [0, 1, 2].map((i) => message(unit, i, new Date(Date.UTC(2026, 0, 5, 14, i * 5)), `rec-${unit.device}-${i}`)));
