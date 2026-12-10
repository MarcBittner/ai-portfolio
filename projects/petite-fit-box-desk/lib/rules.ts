import { garment } from "./data";
import type { Area, Direction, Note, Signal } from "./types";

const AREA_WORDS: [Area, RegExp][] = [
  ["sleeve", /\b(sleeves?|cuffs?|arms?)\b/i],
  ["shoulder", /\bshoulders?\b/i],
  ["waist", /\b(waist(band)?|middle|tummy|stomach)\b/i],
  ["inseam", /\b(inseam|ankles?|hems?|legs?)\b/i],
];

const DIRECTION_WORDS: [Direction, RegExp][] = [
  ["good", /\b(perfect(ly)?|fit(s|ted)? (great|well)|just right|spot on)\b/i],
  ["too_long", /\b(too long|long on me|a (bit|little) long|bunch(ed|ing|es)?|dragg?(ed|ing)|swallowed|past my|mid-?shin|pooled)\b/i],
  ["too_short", /\b(too short|short on me|a (bit|little) short|rode up|ankle-?bearing)\b/i],
  ["too_tight", /\b(too tight|tight|snug|dug in|pinch(ed|ing|es)?|squeez\w*|too small)\b/i],
  ["too_loose", /\b(too loose|loose|baggy|gap(ed|ing|s)?|too big|(a )?bit big|boxy)\b/i],
];

const STRONG = /\b(way|really|very|so|super|swallowed|couldn'?t)\b/i;

function defaultArea(itemId: string, direction: Direction): Area {
  const category = garment(itemId)?.category;
  if (direction === "too_long" || direction === "too_short") {
    if (category === "dress") return "length";
    return category === "jeans" || category === "trousers" ? "inseam" : "sleeve";
  }
  return "waist";
}

export function parseWithRules(note: Note): Signal[] {
  const clauses = note.text.split(/[.!?;,]|\bbut\b|\band\b/i).map((c) => c.trim()).filter(Boolean);
  const out: Signal[] = [];
  for (const clause of clauses) {
    const direction = DIRECTION_WORDS.find(([, re]) => re.test(clause))?.[0];
    if (!direction) continue;
    const named = AREA_WORDS.find(([, re]) => re.test(clause))?.[0];
    if (!named && direction === "good") continue;
    let area = named ?? defaultArea(note.itemId, direction);
    // "Dress was long, hit my ankles" is about the dress length, not a leg inseam.
    if (area === "inseam" && garment(note.itemId)?.category === "dress") area = "length";
    if (out.some((s) => s.area === area)) continue;
    out.push({ itemId: note.itemId, area, direction, strong: STRONG.test(clause), evidence: clause });
  }
  return out;
}
