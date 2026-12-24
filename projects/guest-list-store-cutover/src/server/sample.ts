import type { ChangeEvent, Dataset, FirebaseParty, Party, Phone, Rsvp, WeddingInput } from "../shared/types.ts";
import { addDays } from "../shared/rules.ts";

export const SAMPLE_MONDAY = "2027-05-03";

interface Unsent { party: string; after: Party }
export interface SamplePhone extends Phone {
  /** Answer typed while offline. It goes straight to Firebase when the phone comes back. */
  unsent?: Unsent;
  /** Change the same guest makes on the website in the meantime. */
  website?: Unsent;
}
export interface Sample extends Dataset { weddings: (WeddingInput & { phones: SamplePhone[] })[] }

type Story = "twice" | "overwritten" | "brought-back" | "direct" | "late-but-right";
/** couple, days until the wedding, parties, stories, old phone: days silent */
type Row = [string, number, number, Story[], number?];

const ROWS: Row[] = [
  ["Harlow & Reyes", 3, 38, []],
  ["Lindqvist & Osei", 6, 31, ["late-but-right"]],
  ["Marchetti & Cole", 10, 44, ["overwritten"]],
  ["Abara & Whitlock", 12, 29, ["twice", "late-but-right"]],
  ["Novak & Ferreira", 15, 40, ["twice"]],
  ["Tanaka & Bloom", 16, 36, ["brought-back"]],
  ["Castell & Moreau", 17, 33, ["direct"], 4],
  ["Ellery & Santos", 19, 27, []],
  ["Bakshi & Thorne", 20, 42, ["overwritten"]],
  ["Vance & Adeyemi", 24, 35, ["late-but-right"], 41],
  ["Kovacs & Hartley", 26, 30, ["direct"]],
  ["Delacroix & Penn", 27, 39, ["overwritten", "twice"]],
  ["Rosales & Quist", 31, 28, []],
  ["Imani & Fairchild", 33, 45, ["twice"]],
  ["Sorensen & Malik", 34, 32, ["brought-back", "overwritten"]],
  ["Whitaker & Duarte", 38, 37, []],
  ["Petrova & Langley", 40, 26, ["overwritten"]],
  ["Guerrin & Achterberg", 41, 34, ["late-but-right"], 52],
  ["Mbeki & Rowntree", 45, 43, [], 2],
  ["Yilmaz & Carver", 47, 30, ["brought-back"]],
  ["Finch & Oduya", 52, 25, ["twice"]],
  ["Romero & Tindall", 55, 41, ["late-but-right"]],
  ["Halvorsen & Iqbal", 61, 36, ["direct", "twice"], 9],
  ["Beaumont & Castillo", 68, 29, []],
];

const NAMES = ["Alder", "Bishop", "Calloway", "Dunmore", "Eze", "Fontaine", "Grieve", "Hussain", "Ibarra", "Jansen",
  "Keller", "Lomax", "Mensah", "Nakata", "Ortega", "Pryce", "Quigley", "Rahman", "Sandoval", "Tremblay", "Ueda",
  "Varga", "Winslow", "Xu", "Yardley", "Zielinski", "Amari", "Brandt", "Cho", "Diallo", "Espinoza", "Farrow", "Gallo",
  "Hoang", "Isaksen", "Jurado", "Kaplan", "Laurent", "Mistry", "Nyberg", "Okafor", "Pavlov", "Ramires", "Sato", "Toure"];
const MEALS = ["Beef", "Fish", "Vegetarian", "Children's plate"];

function random(seed: number): () => number {
  let s = seed;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const slug = (couple: string): string => couple.toLowerCase().replace(/[^a-z]+/g, "-");

export function buildSample(): Sample {
  const next = random(25);
  const weddings: Sample["weddings"] = [];
  const events: ChangeEvent[] = [];
  let serial = 0;

  ROWS.forEach(([couple, daysLeft, size, stories, silent], row) => {
    const wedding = slug(couple);
    let minute = 0;
    const stamp = (): string => {
      minute += 1 + Math.floor(next() * 9);
      return new Date(Date.parse("2027-04-26T08:00:00Z") + (row * 37 + minute) * 60_000).toISOString().replace("Z", "000Z");
    };
    const change = (party: string, before: Party | null, after: Party | null): ChangeEvent => ({
      id: `chg-${String(++serial).padStart(4, "0")}`, wedding, party, op: after ? "set" : "delete",
      updateTime: stamp(), before, after, direct: false,
    });
    const parties: FirebaseParty[] = [];
    const queue: ChangeEvent[] = [];
    const offset = Math.floor(next() * NAMES.length);

    for (let i = 0; i < size; i++) {
      const id = `party-${String(i + 1).padStart(2, "0")}`;
      const roll = next();
      const rsvp: Rsvp = roll < 0.74 ? "yes" : roll < 0.86 ? "no" : "pending";
      const doc = (r: Rsvp, seats: number): Party => ({
        name: `${NAMES[(offset + i) % NAMES.length]} party`, rsvp: r, seats, meal: MEALS[(offset + i * 3) % MEALS.length]!,
      });
      const invited = doc("pending", 2);
      const story = i % 7 === 3 ? stories[Math.floor(i / 7)] : undefined;
      if (!story) {
        const final = rsvp === "pending" ? invited : doc(rsvp, rsvp === "no" ? 0 : 1 + Math.floor(next() * 4));
        const only = change(id, null, final);
        queue.push(only);
        parties.push({ id, updateTime: only.updateTime, party: final });
        continue;
      }
      const a = change(id, null, invited);
      const b = change(id, invited, doc("yes", 2));
      const c = change(id, b.after, doc("yes", 4));
      const keep = (e: ChangeEvent) => parties.push({ id, updateTime: e.updateTime, party: e.after! });
      if (story === "twice") {
        queue.push(a, b, c, c);
        keep(c);
      } else if (story === "overwritten") {
        const d = change(id, c.after, doc("no", 0));
        queue.push(a, b, d, c);
        keep(d);
      } else if (story === "brought-back") {
        queue.push(a, b, change(id, c.after, null), c);
      } else if (story === "late-but-right") {
        const d = change(id, c.after, doc("yes", 3));
        queue.push(a, c, b, d);
        keep(d);
      } else {
        queue.push(a, b);
        keep(c);
      }
    }
    events.push(...queue);

    const phones: SamplePhone[] = [{ owner: "Phone of the couple", app: "7.2", lastSeen: addDays(SAMPLE_MONDAY, -1) }];
    if (silent !== undefined) {
      const phone: SamplePhone = { owner: "Phone of a parent", app: "5.8", lastSeen: addDays(SAMPLE_MONDAY, -silent) };
      if (silent > 30) {
        const target = parties.find((p) => p.party.rsvp === "yes" && p.party.seats >= 2)!;
        phone.unsent = { party: target.id, after: { ...target.party, seats: target.party.seats + 1 } };
        if (silent > 50) phone.website = { party: target.id, after: { ...target.party, rsvp: "no", seats: 0 } };
      }
      phones.push(phone);
    }
    weddings.push({ id: wedding, couple, date: addDays(SAMPLE_MONDAY, daysLeft), parties, phones });
  });
  return { asOf: SAMPLE_MONDAY, weddings, events };
}
