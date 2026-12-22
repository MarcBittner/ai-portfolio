import type { Alert } from "./types.js";

export const ALERTS: Alert[] = [
  { id: "A1", source: "vehicle", at: "14:02:05", lat: 40.71210, lon: -74.00610, accuracyM: 8, address: "Ferry Rd at 4th Ave", device: { type: "crash", people: "2" }, note: "Automatic crash report. Front airbags deployed." },
  { id: "A2", source: "text to 911", at: "14:02:40", lat: 40.71225, lon: -74.00630, accuracyM: 60, device: {}, note: "we crashed on ferry rd, my dad is bleeding and the car is leaking fuel" },
  { id: "A3", source: "watch", at: "14:03:10", lat: 40.71215, lon: -74.00605, accuracyM: 25, device: {}, note: "Hard impact detected. Wearer has not responded." },
  { id: "B1", source: "building sensor", at: "14:05:00", lat: 40.72000, lon: -73.99000, accuracyM: 5, address: "88 Alder St", device: { type: "fire" }, note: "Smoke detector, 3rd floor corridor." },
  { id: "B2", source: "panic button", at: "14:05:45", lat: 40.72004, lon: -73.99003, accuracyM: 15, address: "88 Alder St", device: { type: "medical" }, note: "Resident button, apt 2B. Says chest pain, no smoke here." },
  { id: "B3", source: "text to 911", at: "14:06:20", lat: 40.72010, lon: -73.99012, accuracyM: 40, device: {}, note: "smoke coming from the 3rd floor, two kids still inside, side door is open" },
  { id: "C1", source: "watch", at: "14:09:00", lat: 40.70500, lon: -74.01500, accuracyM: 20, address: "12 Harbor Ct", device: { type: "fall", people: "1" }, note: "Fall detected, wearer age 81. Door code 4471." },
  { id: "C2", source: "text to 911", at: "14:10:30", lat: 40.70503, lon: -74.01496, accuracyM: 30, device: {}, note: "mom fell in the kitchen, she is awake but cant move her hip" },
  { id: "D1", source: "text to 911", at: "14:12:00", lat: 40.73100, lon: -73.98200, accuracyM: 900, device: {}, note: "someone is breaking in, he has a knife, i am in the bathroom" },
  { id: "E1", source: "building sensor", at: "14:15:00", lat: 40.69800, lon: -73.97500, accuracyM: 5, address: "300 Mill Way", device: { type: "gas" }, note: "Carbon monoxide alarm, basement." },
  { id: "F1", source: "text to 911", at: "14:18:00", lat: 40.74400, lon: -74.00100, accuracyM: 35, device: {}, note: "car went in the creek by the old bridge, nobody hurt, no fire" },
];

export const TRUTH: Record<string, { alerts: string[]; facts: string[] }> = {
  A: { alerts: ["A1", "A2", "A3"], facts: ["type:crash", "people:2", "injury:bleeding", "injury:unconscious", "hazard:fuel leak"] },
  B: { alerts: ["B1", "B3"], facts: ["type:fire", "hazard:smoke", "people:2", "access:3rd floor", "access:side door is open"] },
  Bm: { alerts: ["B2"], facts: ["type:medical", "injury:chest pain", "access:apt 2B"] },
  C: { alerts: ["C1", "C2"], facts: ["type:fall", "people:1", "injury:hurt", "access:Door code 4471"] },
  D: { alerts: ["D1"], facts: ["type:threat", "hazard:weapon"] },
  E: { alerts: ["E1"], facts: ["type:gas"] },
  F: { alerts: ["F1"], facts: ["type:crash"] },
};
