import { at } from "./engine";
import type { Door, World } from "./engine";

const door = (id: string, a: string, b: string, x: number, y: number, liveFrom: number | null = 0, before: Door["before"] = "open"): Door => ({ id, a, b, x, y, liveFrom, before, guards: [] });

/** A plant that is still being fitted out: three doors are not ready on Monday. */
export function sample(): World {
  return {
    rooms: [
      { id: "north", name: "North corridor", zone: "staff", x: 180, y: 0, w: 820, h: 60 },
      { id: "lab", name: "Electronics lab", zone: "staff", x: 0, y: 0, w: 180, h: 240 },
      { id: "west", name: "West corridor", zone: "staff", x: 180, y: 60, w: 70, h: 250 },
      { id: "hall", name: "Integration hall", zone: "controlled", x: 250, y: 60, w: 370, h: 250 },
      { id: "test", name: "Test chamber room", zone: "controlled", x: 620, y: 60, w: 210, h: 250 },
      { id: "store", name: "Secure store", zone: "controlled", x: 830, y: 60, w: 170, h: 120 },
      { id: "dock", name: "Loading dock", zone: "public", x: 830, y: 180, w: 170, h: 130 },
      { id: "south", name: "South corridor", zone: "staff", x: 180, y: 310, w: 820, h: 70 },
      { id: "lobby", name: "Lobby", zone: "public", x: 0, y: 240, w: 180, h: 320 },
      { id: "meet", name: "Meeting room", zone: "staff", x: 180, y: 380, w: 230, h: 180 },
      { id: "office", name: "Open office", zone: "staff", x: 410, y: 380, w: 290, h: 180 },
      { id: "plant", name: "Plant room", zone: "staff", x: 700, y: 380, w: 300, h: 180 },
    ],
    doors: [
      door("D1", "lobby", "south", 180, 345), door("D2", "south", "meet", 375, 380), door("D3", "south", "office", 560, 380), door("D4", "south", "hall", 300, 310),
      door("D5", "south", "test", 725, 310), door("D6", "south", "dock", 915, 310), door("D7", "west", "south", 215, 310), door("D8", "west", "lab", 180, 130),
      door("D9", "north", "west", 215, 60), door("D10", "north", "hall", 430, 60, at(4, 8), "shut"), door("D11", "north", "store", 950, 60), door("D12", "hall", "test", 620, 190),
      door("D13", "south", "plant", 850, 380), door("D14", "dock", "store", 950, 180, at(3, 8), "open"), door("D15", "meet", "office", 410, 500), door("D16", "lobby", "meet", 180, 480, at(4, 8), "shut"),
    ],
    glass: [
      { id: "W1", a: "south", b: "hall", blind: true, down: [], x: 460, y: 310 },
      { id: "W2", a: "west", b: "hall", blind: false, down: [], x: 250, y: 200 },
    ],
    people: [
      { id: "dana", name: "Dana", us: true, checked: true, countries: ["United States"] }, { id: "owen", name: "Owen", us: true, checked: true, countries: ["United States"] },
      { id: "anke", name: "Anke", us: false, checked: true, countries: ["Germany"] }, { id: "lukas", name: "Lukas", us: false, checked: true, countries: ["Germany"] },
      { id: "paolo", name: "Paolo", us: false, checked: true, countries: ["Italy"] }, { id: "jonas", name: "Jonas", us: false, checked: true, countries: ["Turkey", "Germany"] },
      { id: "claire", name: "Claire", us: false, checked: true, countries: ["France"] }, { id: "hugo", name: "Hugo", us: false, checked: true, countries: ["France"] },
      { id: "andre", name: "Andre", us: false, checked: true, countries: ["Russia", "France"] },
      { id: "luis", name: "Luis", us: false, checked: false, countries: [] }, { id: "rob", name: "Rob", us: false, checked: false, countries: [] },
      { id: "grace", name: "Grace", us: true, checked: true, countries: ["United States"] }, { id: "neil", name: "Neil", us: true, checked: true, countries: ["United States"] },
    ],
    items: [
      { id: "payload", name: "Payload bench", law: "ITAR", category: "XV", room: "hall", from: at(2, 8), to: at(4, 18), crew: 4, canCover: true, covered: [] },
      { id: "tracker", name: "Reaction wheel", law: "EAR", category: "9A515", room: "store", from: at(1, 8), to: at(4, 18), crew: 2, canCover: true, covered: [] },
      { id: "valves", name: "Thruster valve", law: "ITAR", category: "IV", room: "test", from: at(3, 8), to: at(3, 18), crew: 3, canCover: false, covered: [] },
    ],
    licences: [
      { id: "TAA-1", law: "ITAR", category: "XV", countries: ["Germany", "Italy"], until: at(6, 0) },
      { id: "BIS-2", law: "EAR", category: "9A515", countries: ["Germany", "France", "Italy"], until: at(6, 0) },
    ],
    denied: ["Belarus", "Burma", "China", "Cuba", "Iran", "North Korea", "Russia", "Syria", "Venezuela"],
    visits: [
      { id: "v1", name: "Avionics review, European office", who: ["anke", "lukas", "paolo", "jonas"], entrance: "lobby", dest: "office", from: at(3, 10), to: at(3, 12), escort: "dana", avoid: [] },
      { id: "v2", name: "Electricians in the plant room", who: ["luis", "rob"], entrance: "dock", dest: "plant", from: at(1, 9), to: at(1, 15), escort: null, avoid: [] },
      { id: "v3", name: "Customer walks the hall", who: ["grace", "neil"], entrance: "lobby", dest: "hall", from: at(2, 13), to: at(2, 15), escort: "dana", avoid: [] },
      { id: "v4", name: "Witness the chamber test", who: ["andre"], entrance: "lobby", dest: "test", from: at(3, 14), to: at(3, 16), escort: "owen", avoid: [] },
      { id: "v5", name: "Launch interface meeting", who: ["claire", "hugo"], entrance: "lobby", dest: "meet", from: at(4, 9), to: at(4, 11), escort: "owen", avoid: [] },
    ],
  };
}

export interface News { id: string; text: string; short: string; apply: (w: World) => World }
const setDoor = (w: World, id: string, liveFrom: number) => ({ ...w, doors: w.doors.map((d) => (d.id === id ? { ...d, liveFrom } : d)) });
export const NEWS: News[] = [
  { id: "ready", text: "Door D16 is ready on Wednesday", short: "Door D16 works from Wed 08:00.", apply: (w) => setDoor(w, "D16", at(2, 8)) },
  { id: "fails", text: "The reader at D4 fails its test", short: "Door D4 has no working reader until Fri 08:00.", apply: (w) => setDoor(w, "D4", at(4, 8)) },
  { id: "early", text: "The payload arrives a day early", short: "The payload bench is in the hall from Tue 08:00.", apply: (w) => ({ ...w, items: w.items.map((i) => (i.id === "payload" ? { ...i, from: at(1, 8) } : i)) }) },
];
