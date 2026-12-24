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
  ed: /\b(ED|ER|[Ee]mergency)\b/,
};
const NUMBERS: Record<string, number> = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6 };
const num = (s: string): number => NUMBERS[s.toLowerCase()] ?? Number(s);
const N = "\\b(\\d|a|an|one|two|three|four|five|six)";
const ADMITS = new RegExp(`${N}\\s+(?:(?:new\\s+|more\\s+)?(?:admits?|admissions?|patients? (?:coming|arriving|incoming))|(?:new|more) patients?)`, "i");
const LEAVING = new RegExp(`${N}\\s+(?:discharges?|transfers? out)`, "i");
const ONE_TO_ONE = /\b(?:1:1|one[- ]to[- ]one|sitter|crashing|on a vent|intubated|crrt)\b/i;

export interface Reading {
  changes: Change[];
  rejected: { line: string; reason: string }[];
}

const unitIn = (text: string): UnitId | undefined =>
  UNIT_IDS.map((u) => ({ u, at: text.search(ALIASES[u]) })).filter((x) => x.at >= 0).sort((a, b) => a.at - b.at)[0]?.u;

/** "Kofi's mother" is not Kofi, but "Kofi's sick" is. */
const mentions = (text: string, name: string): boolean =>
  new RegExp(`\\b${name.split(" ")[0]}\\b(?!['’]s\\s+(?=\\S)(?!sick\\b|out\\b|off\\b|call(?:ed|ing)\\b|not\\b))`, "i").test(text);

const DENIAL = /\b(?:not|never|nobody|no one|no longer)\b|n['’]t\b/i;
const OUT = /\b(?:(?:called|calling|calls) (?:out|off)|sick(?!\s+(?:patient|child|kid)))\b/i;
const NOT_THE_NURSE = /\b(?:was|were) sick\b|\bpatients?\b.*\bsick\b/i;
const ABSENT =
  /(?:\bnot|n['’]t) coming\b|\b(?:can['’]?t|cannot|can not) make it\b|\b(?:won['’]?t|will not) be in\b|\b(?:is|are) out(?=\s+(?:tonight|today)\b|\s*(?:[,;.!\n]|$))/gi;

/** True when the words are there and nothing before them says otherwise. */
const states = (clause: string, what: RegExp): boolean => {
  const at = clause.search(what);
  const denied = clause.search(DENIAL);
  return at >= 0 && (denied < 0 || denied > at);
};

const clausesOf = (note: string): string[] =>
  note
    .replace(ABSENT, " called out")
    .split(/(?<=[.!?;])\s+|\n/)
    .filter((sentence) => !sentence.trim().endsWith("?"))
    .flatMap((sentence) => sentence.split(/[,;.!]|\b(?:but|and|because|so)\b/i))
    .map((clause) => clause.trim())
    .filter(Boolean);

const onShift = (shift: Shift): Nurse[] => shift.nurses.filter((n) => n.status === "on_shift" && !isAgency(n));

/** "Ana, Ben and Carla are sick" is three people; "Dana is fine, Ben is sick" is one. */
function whoIsOut(note: string, shift: Shift): { out: Set<Nurse>; denied: Set<Nurse> } {
  const out = new Set<Nurse>();
  const denied = new Set<Nurse>();
  let list: Nurse[] = [];
  let subject: Nurse[] = [];
  for (const clause of clausesOf(note)) {
    const named = onShift(shift).filter((n) => mentions(clause, n.name));
    const names = named.flatMap((n) => n.name.split(" ")).join("|");
    const onlyNames = named.length > 0 && !/\w/.test(clause.replace(new RegExp(`\\b(?:${names})\\b`, "gi"), ""));
    if (onlyNames) {
      list.push(...named);
      subject = list;
      continue;
    }
    let about = [...list, ...named];
    if (!about.length && /^(?:she|he|they|called|calling|is)\b/i.test(clause)) about = subject;
    if (states(clause, OUT) && !NOT_THE_NURSE.test(clause)) {
      for (const n of about) out.add(n);
      list = [];
    } else if (named.length) {
      for (const n of about) {
        out.delete(n);
        if (OUT.test(clause)) denied.add(n);
      }
      list = [];
    }
    const touched = onShift(shift).filter((n) => new RegExp(`\\b${n.name.split(" ")[0]}\\b`, "i").test(clause));
    if (touched.length) subject = touched;
  }
  return { out, denied };
}

/** Offline reader: works with no model, one clause at a time. */
export function readWithRules(note: string, shift: Shift): Reading {
  const changes: Change[] = [...whoIsOut(note, shift).out].map((n) => ({ type: "call_out", nurseId: n.id }));
  let last = unitIn(note);
  for (const clause of clausesOf(note)) {
    const without = (word: string): string => clause.replace(new RegExp(`\\b${word}\\s+(?:the\\s+)?[\\w.-]+`, "gi"), " ");
    const here = unitIn(clause) ?? last;
    last = here;
    if (!here) continue;
    const admits = states(clause, ADMITS) && clause.match(ADMITS);
    if (admits) changes.push({ type: "census", unit: unitIn(without("from")) ?? here, delta: num(admits[1]) });
    const leaving = states(clause, LEAVING) && clause.match(LEAVING);
    if (leaving) changes.push({ type: "census", unit: unitIn(without("to")) ?? here, delta: -num(leaving[1]) });
    if (states(clause, ONE_TO_ONE) && !/\b(?:off|no)\b/i.test(clause)) changes.push({ type: "one_to_one", unit: here, delta: 1 });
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
      else if (whoIsOut(note, shift).denied.has(n) || !clausesOf(note).some((c) => mentions(c, n.name)))
        reject("the note does not say this person is out");
      else if (!seen.has(n.id)) { seen.add(n.id); changes.push({ type: "call_out", nurseId: n.id }); }
      continue;
    }
    const type = kind.toUpperCase() === "CENSUS" ? "census" : kind.toUpperCase() === "ONE_TO_ONE" ? "one_to_one" : null;
    if (!type) { reject("unknown kind of change"); continue; }
    const unit = UNIT_IDS.find((u) => u === a.toLowerCase());
    const delta = Number(b);
    if (delta === 0) continue;
    if (!unit) reject("unknown unit");
    else if (!ALIASES[unit].test(note)) reject("the note does not mention this unit");
    else if (!Number.isInteger(delta) || Math.abs(delta) > 6) reject("number missing or implausible");
    else if (!seen.has(type + unit)) { seen.add(type + unit); changes.push({ type, unit, delta }); }
  }
  return { changes, rejected };
}
