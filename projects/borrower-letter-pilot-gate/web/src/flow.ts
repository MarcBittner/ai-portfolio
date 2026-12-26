import type { Answer, Entry, Letter, Result, Route, Sheet, Status } from "./types";

export const ROUTES: Route[] = ["error", "info", "hardship", "general"];
export const NAMES: Record<string, string> = {
  error: "Notice of error", info: "Request for information", hardship: "Payment hardship",
  general: "Ordinary mail", person: "A person reads it",
};
export const VERDICT: Record<Status, string> = {
  not_yet: "Not yet", shadow: "Shadow run only", release: "Release with spot checks",
  not_worth: "Do not build it", cannot: "Cannot be judged",
};

export const money = (n: number) => `${n < 0 ? "−" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;

export function outcome(truth: Route, filed: string): string {
  if (truth === filed) return "Right";
  if (filed === "person") return "To a person";
  if (filed === "general") return "Missed clock";
  return truth === "general" ? "False alarm" : "Wrong desk";
}

/** What to tell the user when the taught words were not enough, or nothing when the letter now goes the right way. */
export function afterTeaching(letter: Letter, answer?: Answer): string {
  if (!answer || answer.route === letter.truth) return "";
  if (answer.route === "person") return `${letter.id} still goes to a person. ${answer.note}`;
  return `${letter.id} still goes to ${NAMES[answer.route]}, because of the words "${answer.quote}". `
    + `Take that wording off the sheet, or turn on "Two types".`;
}

/** Opening held-back letters ends their use as a test: they become practice, and the reserve is dealt. */
export function openHeldBack(letters: Letter[]): Letter[] {
  return letters.map((x) => ({ ...x, set: x.set === "held" ? "practice" : x.set === "reserve" ? "held" : x.set }));
}

export function missedPractice(letters: Letter[], answers: Answer[]): Letter[] {
  const by = new Map(answers.map((a) => [a.id, a.route]));
  return letters.filter((x) => x.set === "practice" && x.truth !== "general" && by.get(x.id) === "general");
}

export type Step = "reread" | "teach" | "net" | "open_held" | "add_letters" | "playbook";

export function nextStep(r: Result, sheet: Sheet, letters: Letter[], stale = false): Step {
  if (stale) return "reread";
  if (r.practice.missed) return "teach";
  if (r.held.missed && !sheet.unmatched_to_person) return "net";
  if (r.held.missed && letters.some((x) => x.set === "reserve")) return "open_held";
  if (r.held.missed || r.gate.status === "cannot") return "add_letters";
  return "playbook";
}

export function entry(what: string, r: Result): Entry {
  const s = r.modes.find((m) => m.mode === "sampling");
  return {
    what,
    practice: `${r.practice.missed} of ${r.practice.clock}`,
    held: `${r.held.missed} of ${r.held.clock}`,
    person: `${r.held.person} of ${r.held.n}`,
    net: s ? money(s.net) : "n/a",
    verdict: VERDICT[r.gate.status],
  };
}

export function mergeLetters(have: Letter[], fresh: Letter[]): Letter[] {
  const ids = new Set(have.map((x) => x.id));
  const twice = fresh.find((x) => ids.has(x.id));
  if (twice) throw new Error(`The id ${twice.id} is already used by a letter here. Give the new letters other ids.`);
  if (have.length + fresh.length > 200) throw new Error("At most 200 letters at a time.");
  return [...have, ...fresh];
}

/** Whole words only, as the phrase rules on the server match them. */
export function isIn(words: string, text: string): boolean {
  const flat = (s: string) => s.replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/\s+/g, " ").trim().toLowerCase();
  const w = flat(words).replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
  return flat(words).length > 1 && new RegExp(`(?<![\\p{L}\\p{N}_])${w}(?![\\p{L}\\p{N}_])`, "u").test(flat(text));
}
