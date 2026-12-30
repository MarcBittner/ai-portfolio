/** Checks each sentence of a draft answer against the records, whoever wrote the draft. */
import { AS_OF } from "./data.js";
import { fetchEntry } from "./register.js";
import { get, ids, termEnd } from "./tools.js";

export interface Checked { sentence: string; result: "supported" | "contradicted" | "not checked"; reason: string }

const OWNED = /\b(?:owned|held) by ([A-Z][A-Za-z]*(?: [A-Z][A-Za-z]*)*)/;

export function checkSentence(sentence: string): Checked {
  const out = (result: Checked["result"], reason: string): Checked => ({ sentence, result, reason });
  const [id, ...more] = ids(sentence);
  const d = id && !more.length ? get(id) : undefined;
  if (!d) return out("not checked", "name exactly one patent from the corpus");
  const { entry } = fetchEntry(d.id);
  const end = termEnd(d.filed);
  const wrong: string[] = [];
  const open: string[] = [];
  let claims = 0;

  const owned = OWNED.exec(sentence);
  if (owned) {
    claims++;
    if (!entry.owner) open.push("the register gives no current owner");
    else if (entry.owner !== owned[1]) wrong.push(`the register gives ${entry.owner} as current owner`);
  }
  const force = /\b(in force|lapsed|expired)\b/i.exec(sentence)?.[1].toLowerCase();
  if (force) {
    claims++;
    const over = end < AS_OF;
    const negated = /\b(not|no longer)\b/i.test(sentence);
    if (negated) open.push("this checker does not read sentences with not");
    else if (force === "expired") { if (!over && entry.status !== "lapsed") wrong.push(`its term runs to ${end}`); }
    else if (over) wrong.push(`its term ended ${end}`);
    else if (entry.status === "unknown") open.push(`status unknown: ${entry.why}`);
    else if (entry.status !== force) wrong.push(`the register shows it as ${entry.status}`);
  }
  const year = /\b(?:until|to|till) (20\d\d)\b/i.exec(sentence)?.[1];
  if (year) {
    claims++;
    if (year !== end.slice(0, 4)) wrong.push(`the term by date ends ${end}`);
  }
  if (wrong.length) return out("contradicted", wrong.join("; "));
  if (open.length) return out("not checked", open.join("; "));
  return claims ? out("supported", "matches the records") : out("not checked", "no status, owner or year claim to test");
}

export const checkDraft = (draft: string): Checked[] =>
  draft.split(/(?<=[.!?])\s+|\n+/).map((s) => s.trim()).filter(Boolean).slice(0, 12).map(checkSentence);
