import type { Fault, Guard, Outcome, Scenario, Step, Verdict } from "../../server/types";

export const STEPS: { step: Step; title: string; about: string }[] = [
  { step: "read", title: "Model reads the message", about: "Turns the message into field changes" },
  { step: "approve", title: "Editor approves", about: "A person says yes to the changes" },
  { step: "record", title: "Update the business record", about: "The system can compare versions" },
  { step: "post", title: "Post on the map listing", about: "The service recognises a repeated key" },
  { step: "proof", title: "Order the print proof", about: "No keys, but orders can be looked up" },
  { step: "email", title: "Email the customer", about: "No keys and nothing to look up" },
];

const FAULTS: Record<Fault, string> = {
  down: "Model is down",
  cut: "Answer cut off",
  invents: "Model invents a value",
  edited: "Record edited meanwhile",
  "kill-before": "Killed before the call",
  "kill-after": "Killed after the call",
  lost: "Answer gets lost",
  refused: "Refused with 503",
};
export const faultName = (s: Scenario) => (s.step === "approve" && s.fault === "kill-before" ? "Killed while waiting" : FAULTS[s.fault]);

export const VERDICTS: Record<Verdict, string> = { right: "Right", asks: "Asks a person", twice: "Done twice", missing: "Not done", wrong: "Wrong value" };
export const isBad = (v: Verdict) => v === "twice" || v === "missing" || v === "wrong";

export const GUARD_WORDS: Record<Guard, { title: string; about: string }> = {
  check: { title: "Check the model's answer", about: "A value must stand in the message word for word. If not, or if the model is down, read by rule." },
  version: { title: "Tie the approval to the record version", about: "If the record changed after the approval, ask the editor again." },
  journal: { title: "Write each step down", about: "A new worker reads the journal and goes on where the killed one stopped." },
  keys: { title: "Same key on a repeat", about: "The map service then knows that it has already posted." },
  lookup: { title: "Look before ordering again", about: "Search the proof orders for this run's number first." },
  ask: { title: "Stop when nobody can know", about: "After an unanswered email, a person decides. Without this it is sent again." },
};
export const GUARD_ORDER: Guard[] = ["check", "version", "journal", "keys", "lookup", "ask"];

const runs = (n: number) => (n === 1 ? "1 run" : `${n} runs`);

export function headline(outcomes: Outcome[], total: number): string {
  if (outcomes.length < total) return "This AI workflow passes its demo. Does it survive one failure?";
  const bad = outcomes.filter((o) => isBad(o.verdict)).length, asks = outcomes.filter((o) => o.verdict === "asks").length;
  if (bad) return `It passes its demo. With one failure, ${bad} of ${total} runs go wrong.`;
  return asks ? `One failure each, ${runs(total)}: none goes wrong, ${asks} stop and ask a person.` : `One failure each, ${runs(total)}: none goes wrong.`;
}

/** "8 do something twice, 2 do not finish, 2 leave a wrong value". */
export function tally(outcomes: Outcome[]): string {
  const n = (v: Verdict) => outcomes.filter((o) => o.verdict === v).length;
  const say = (v: Verdict, one: string, more: string) => (n(v) ? `${n(v)} ${n(v) === 1 ? one : more}` : "");
  return [
    say("twice", "does something twice", "do something twice"), say("wrong", "leaves a wrong value", "leave a wrong value"), say("missing", "gives up and tells nobody", "give up and tell nobody"),
    say("asks", "asks a person", "ask a person"), say("right", "ends right", "end right"),
  ].filter(Boolean).join(", ");
}

/** What a change of guards did, against the run before. */
export function difference(before: Outcome[] | null, now: Outcome[]): string {
  if (!before || before.length !== now.length) return "";
  const worse = now.filter((o, i) => isBad(o.verdict) && !isBad(before[i]!.verdict)).length;
  const better = now.filter((o, i) => !isBad(o.verdict) && isBad(before[i]!.verdict)).length;
  if (!worse && !better) return "Against the last rehearsal: no run went from good to bad or back.";
  return `Against the last rehearsal: ${[better && `${runs(better)} saved`, worse && `${runs(worse)} broken`].filter(Boolean).join(", ")}.`;
}
