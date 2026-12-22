import { CHILD, EVENTS, NAMES, PROTECTED, TODAY, addDays, label, weekday, type Calendar, type Parent } from "./family.js";
import { blame } from "./reader.js";

export interface Check {
  level: "ok" | "warn" | "block";
  rule: string;
  text: string;
}

export function checkSwap(cal: Calendar, give: string | null, take: string | null, note: string, asker: Parent = "dana"): Check[] {
  const other: Parent = asker === "dana" ? "sam" : "dana";
  const out: Check[] = [];
  const add = (level: Check["level"], rule: string, text: string) => out.push({ level, rule, text });

  if (!give || !(give in cal)) return [{ level: "block", rule: "Night", text: "Pick the night you need covered." }];
  if (cal[give] !== asker) add("block", "Night", `${label(give)} is already ${NAMES[cal[give]]}'s night.`);
  else add("ok", "Night", `${label(give)} is your night.`);

  if (give < addDays(TODAY, 3)) add("block", "Plan 4.1 notice", `Changes need 72 hours notice. The earliest night is ${label(addDays(TODAY, 3))}.`);
  else add("ok", "Plan 4.1 notice", "More than 72 hours notice.");

  for (const date of [give, take]) {
    if (date && PROTECTED[date]) add("block", "Plan 6.2 fixed dates", `${label(date)} is ${PROTECTED[date]}. It cannot be swapped.`);
  }

  if (!take) add("warn", "Plan 4.3 make-up night", `No night offered back. ${NAMES[other]} can still say yes, but nights drift apart.`);
  else if (cal[take] !== other) add("block", "Plan 4.3 make-up night", `${label(take)} is not ${NAMES[other]}'s night, so you cannot offer to take it.`);
  else if (take <= TODAY) add("block", "Plan 4.3 make-up night", `${label(take)} is too soon.`);
  else add("ok", "Plan 4.3 make-up night", `You take ${label(take)} back, so nights stay even.`);

  if (EVENTS[give]) add("warn", "Calendar", `${CHILD} has this on ${label(give)}: ${EVENTS[give]}. Whoever has the night takes her.`);
  const day = weekday(give);
  add("ok", "Plan 3.4 handoff", day >= 1 && day <= 4 ? "Handoff at school pickup, 3:15 pm." : "Handoff at 6 pm, at the other home.");

  const missing = [give, take].filter((d): d is string => !!d && !note.includes(label(d)));
  if (missing.length) add("block", "Note matches", `The note does not say ${missing.map(label).join(" or ")}.`);

  const words = blame(note);
  if (words.length) add("block", "Tone", `Remove blame before sending: "${words.join('", "')}".`);
  else add("ok", "Tone", "No blame in the note.");
  return out;
}

export function noteFor(give: string | null, take: string | null, reason: string, asker: Parent = "dana"): string {
  const other: Parent = asker === "dana" ? "sam" : "dana";
  if (!give) return "";
  const why = reason ? ` I have a ${reason}.` : "";
  const back = take ? ` I can take ${label(take)} instead.` : "";
  return `Hi ${NAMES[other]}, could you have ${CHILD} on ${label(give)}?${why}${back} Thank you.`;
}
