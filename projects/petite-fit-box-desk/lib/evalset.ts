import { parseWithRules } from "./rules";
import { AREAS, type Area, type Direction } from "./types";

type Case = { itemId: string; text: string; expect: [Area, Direction][] };

export const CASES: Case[] = [
  { itemId: "jn-01", text: "Way too long, the hems dragged on the floor.", expect: [["inseam", "too_long"]] },
  { itemId: "tr-01", text: "The legs were a bit long.", expect: [["inseam", "too_long"]] },
  { itemId: "jn-02", text: "Too short, my ankles got cold.", expect: [["inseam", "too_short"]] },
  { itemId: "tr-03", text: "I had to roll them up twice.", expect: [["inseam", "too_long"]] },
  { itemId: "jk-01", text: "Sleeves were too long.", expect: [["sleeve", "too_long"]] },
  { itemId: "tp-01", text: "The cuffs went past my knuckles.", expect: [["sleeve", "too_long"]] },
  { itemId: "jk-04", text: "Arms were a little short on me.", expect: [["sleeve", "too_short"]] },
  { itemId: "dr-01", text: "It was long on me, hit mid-shin.", expect: [["length", "too_long"]] },
  { itemId: "dr-03", text: "Way too short for the office.", expect: [["length", "too_short"]] },
  { itemId: "dr-04", text: "I was drowning in fabric down to the floor.", expect: [["length", "too_long"]] },
  { itemId: "jn-05", text: "Waist was too loose.", expect: [["waist", "too_loose"]] },
  { itemId: "tr-02", text: "The waistband dug in when I sat.", expect: [["waist", "too_tight"]] },
  { itemId: "tp-04", text: "Really baggy around the middle.", expect: [["waist", "too_loose"]] },
  { itemId: "jn-02", text: "I couldn't get the button closed.", expect: [["waist", "too_tight"]] },
  { itemId: "jk-01", text: "Shoulders were a bit big.", expect: [["shoulder", "too_loose"]] },
  { itemId: "tp-02", text: "Tight across the shoulders.", expect: [["shoulder", "too_tight"]] },
  { itemId: "jn-01", text: "Waist was perfect but the legs bunched.", expect: [["waist", "good"], ["inseam", "too_long"]] },
  { itemId: "jk-01", text: "The sleeves swallowed my hands and the shoulders were loose.", expect: [["sleeve", "too_long"], ["shoulder", "too_loose"]] },
  { itemId: "tp-03", text: "Great color, I get compliments.", expect: [] },
  { itemId: "dr-02", text: "Arrived a day late.", expect: [] },
];

export function runEval() {
  const rows = AREAS.map((area) => ({ area, expected: 0, found: 0, wrong: 0 }));
  for (const c of CASES) {
    const got = parseWithRules(c).map((s) => `${s.area}:${s.direction}`);
    const want = c.expect.map(([a, d]) => `${a}:${d}`);
    for (const r of rows) {
      const w = want.filter((x) => x.startsWith(`${r.area}:`));
      const g = got.filter((x) => x.startsWith(`${r.area}:`));
      r.expected += w.length;
      r.found += w.filter((x) => g.includes(x)).length;
      r.wrong += g.filter((x) => !w.includes(x)).length;
    }
  }
  return { cases: CASES.length, rows };
}
