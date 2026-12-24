import { type Nurse, type Shift, UNIT_IDS, type UnitId } from "./domain.ts";
import { type Change, isAgency } from "./engine.ts";

export const SAMPLES = [
  { label: "ICU sick call", note: "Ana called out sick for ICU tonight." },
  { label: "Surge from the ED", note: "Two admits coming to ICU. Bed 3 in step-down is on a vent now. Ben is not coming." },
  { label: "Bad flu night", note: "Med-surg has 5 admits. Tele is getting four admissions. Pia called out. Nia is sick." },
  { label: "Move the engine can run", note: "Step-down has 3 discharges. Pia called out." },
];

const ALIASES: Record<UnitId, RegExp> = {
  icu: /\b(icu|intensive care)\b/i,
  stepdown: /\b(step[- ]?down|sdu)\b/i,
  tele: /\b(tele|telemetry)\b/i,
  medsurg: /\b(med[- /]?surg)\b/i,
  ed: /\b(ED|E\.D\.|ER|[Ee]mergency)\b/,
};
const NUMBERS: Record<string, number> = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6 };
const num = (s: string): number => NUMBERS[s.toLowerCase()] ?? Number(s);
const N = "(\\d|a|an|one|two|three|four|five|six)";

export interface Reading {
  changes: Change[];
  rejected: { line: string; reason: string }[];
}

const unitIn = (text: string): UnitId | undefined => UNIT_IDS.find((u) => ALIASES[u].test(text));

/** "Kofi's mother" is not Kofi, but "Kofi's sick" is. */
const mentions = (text: string, name: string): boolean =>
  new RegExp(`\\b${name.split(" ")[0]}\\b(?!['’]s\\s+(?=\\S)(?!sick\\b|out\\b|off\\b|call(?:ed|ing)\\b|not\\b))`, "i").test(text);

const DENIAL = /\b(?:not|never|nobody|no one|no longer)\b|n['’]t\b/i;

/** Drops each part of the text that says somebody is not out, so "not sick, but Ben called out" keeps Ben. */
const withoutDenials = (text: string): string =>
  text
    .replace(/(?:\bnot|n['’]t) coming\b/gi, " called out")
    .split(/[,;:.!?\n]|\b(?:but|and|because)\b/i)
    .filter((part) => {
      const denied = part.search(DENIAL);
      return denied < 0 || denied > part.search(/\b(?:sick|out)\b/i);
    })
    .join(", ");

const onShift = (shift: Shift): Nurse[] => shift.nurses.filter((n) => n.status === "on_shift" && !isAgency(n));

/** Offline reader: works with no model, one sentence at a time. */
export function readWithRules(note: string, shift: Shift): Reading {
  const changes: Change[] = [];
  let unit: UnitId | undefined;
  for (const s of note.split(/(?<=[.!?;\n])\s+/)) {
    unit = unitIn(s) ?? unit;
    const said = withoutDenials(s);
    if (/\b(sick|called out|calling out|calls out)\b/i.test(said)) {
      for (const n of onShift(shift))
        if (mentions(said, n.name)) changes.push({ type: "call_out", nurseId: n.id });
    }
    if (!unit) continue;
    const admits = s.match(new RegExp(`\\b${N}\\s+(?:new\\s+)?(?:admits?|admissions?|patients? (?:coming|arriving|incoming))`, "i"));
    if (admits) changes.push({ type: "census", unit, delta: num(admits[1]) });
    const leaving = s.match(new RegExp(`\\b${N}\\s+(?:discharges?|transfers? out)`, "i"));
    if (leaving) changes.push({ type: "census", unit, delta: -num(leaving[1]) });
    if (/\b(1:1|one[- ]to[- ]one|sitter|crashing|on a vent|intubated|crrt)\b/i.test(s))
      changes.push({ type: "one_to_one", unit, delta: 1 });
  }
  return { changes, rejected: [] };
}

export function buildMessages(note: string) {
  return [
    {
      role: "system",
      content:
        "Turn a hospital charge nurse note into lines. Formats:\nCENSUS | unit | +n or -n\nONE_TO_ONE | unit | +1\nSICK | first name\n" +
        "Units: icu, stepdown, tele, medsurg, ed. Reply only with lines. Reply NONE if nothing changes.",
    },
    { role: "user", content: "Med-surg is getting 3 admits. Pia called out." },
    { role: "assistant", content: "CENSUS | medsurg | +3\nSICK | Pia" },
    { role: "user", content: note },
  ];
}

/** A model line counts only if it names a real unit or nurse that the note itself mentions. */
export function checkModelAnswer(answer: string, note: string, shift: Shift): Reading {
  const changes: Change[] = [];
  const rejected: Reading["rejected"] = [];
  const seen = new Set<string>();
  for (const raw of answer.split("\n")) {
    const line = raw.trim();
    if (!line || /^none\.?$/i.test(line)) continue;
    const [kind = "", a = "", b = ""] = line.split("|").map((x) => x.trim());
    const reject = (reason: string) => rejected.push({ line: line.slice(0, 80), reason });
    if (kind.toUpperCase() === "SICK") {
      const n = onShift(shift).find((x) => x.name.split(" ")[0].toLowerCase() === a.split(" ")[0].toLowerCase());
      if (!n) reject("no nurse on shift has that name");
      else if (!mentions(note, n.name)) reject("the note does not mention this person");
      else if (!mentions(withoutDenials(note), n.name)) reject("the note says this person is not out");
      else if (!seen.has(n.id)) { seen.add(n.id); changes.push({ type: "call_out", nurseId: n.id }); }
      continue;
    }
    const type = kind.toUpperCase() === "CENSUS" ? "census" : kind.toUpperCase() === "ONE_TO_ONE" ? "one_to_one" : null;
    if (!type) { reject("unknown kind of change"); continue; }
    const unit = UNIT_IDS.find((u) => u === a.toLowerCase());
    const delta = Number(b);
    if (!unit) reject("unknown unit");
    else if (!ALIASES[unit].test(note)) reject("the note does not mention this unit");
    else if (!Number.isInteger(delta) || delta === 0 || Math.abs(delta) > 6) reject("number missing or implausible");
    else if (!seen.has(type + unit)) { seen.add(type + unit); changes.push({ type, unit, delta }); }
  }
  return { changes, rejected };
}
