import { sayChange } from "./counter";
import { sayDate } from "./dates";
import { evaluate, usd } from "./evaluate";
import type { Out } from "./search";
import type { Project } from "./types";

export interface Issued { project: Project; text: string; revision: number }

const list = (xs: string[]) => (xs.length ? xs.map((x) => `- ${x}`).join("\n") : "- None");

/** Turns a passing package into the next revision of the plan, and writes the record that goes to every department. */
export function issue(p: Project, ids: string[], out: Record<string, Out> = {}): Issued {
  const r = evaluate(p, ids);
  if (!r.ok) throw new Error("This package still fails a check, so it cannot be issued.");
  const taken = p.requests.filter((q) => ids.includes(q.id));
  const left = p.requests.filter((q) => !ids.includes(q.id));
  const revision = p.revision + 1;
  const altered = (q: Project["requests"][0]) => (q.asked ? sayChange(p.plan, q.asked, q.ops) : "");
  const why = (id: string) => {
    const w = out[id]?.fails.map((f) => {
      const label = r.checks.find((c) => c.id === f.check)!.label;
      return f.withIds.length ? `${label} (with ${f.withIds.join(", ")})` : label;
    });
    if (w?.length) return `It would break: ${w.join("; ")}.`;
    const broken = evaluate(p, [...ids, id]).checks.filter((c) => !c.ok).map((c) => c.label);
    return broken.length ? `It would break: ${broken.join("; ")}.` : "It passes with this package. Left out by choice.";
  };
  const text = [
    `${p.venue}`, `Change decision, revision ${revision}, ${sayDate(p.brief.statusDate)}. Design freeze ${sayDate(p.brief.freezeDate)}.`, "",
    "ACCEPTED", list(taken.map((q) => `${q.id} ${q.title} (${q.from}).${altered(q) ? ` Counter-offer: ${altered(q)}` : ""}`)), "",
    "SENT BACK", list(left.map((q) => `${q.id} ${q.title} (${q.from}). ${why(q.id)}`)), "",
    "MUST SIGN AGAIN", list(r.reviews.map((v) => `${v.name}, by ${sayDate(v.done)}: ${v.changes.map((c) => `${c.label} (${c.before} -> ${c.after})`).join("; ")}`)), "",
    "SIGNATURE STANDS", list(p.reviewers.filter((v) => !r.reviews.some((x) => x.id === v.id)).map((v) => v.name)), "",
    "CHECKS", list(r.checks.map((c) => `${c.label}: ${c.value} (${c.limit})`)), "",
    `Cost ${usd(r.cost)}. Contingency left ${usd(p.brief.contingency - r.cost)}.`, "",
  ].join("\n");
  return { revision, text, project: { ...p, revision, plan: r.plan, requests: left, brief: { ...p.brief, contingency: p.brief.contingency - r.cost } } };
}
