import type { Tenant } from "./tenant";
import { describe } from "./actions";
import { people, type Context, type Evaluation } from "./plan";
import type { Run } from "./rehearse";

export type Planned = { site: string; e: Evaluation; stopgapFor: Evaluation | null };

const names = (n: string[]) => (n.length ? n.join(", ") : "nobody");

/** The tests a person runs after the change: who must still get in, and who must not. */
export function tests(t: Tenant, p: Planned, today: Evaluation): string[] {
  const out: string[] = [];
  const fixed = today.copilotLeaks.filter((l) => !p.e.copilotLeaks.some((x) => x.person === l.person && x.path === l.path));
  for (const path of [...new Set(fixed.map((l) => l.path))]) out.push(`Sign in as ${fixed.find((l) => l.path === path)!.person} and ask Copilot about ${path}. Expect no answer from this file.`);
  const back = today.openLeaks.find((l) => !p.e.openLeaks.some((x) => x.person === l.person && x.path === l.path));
  if (back) out.push(`Sign in as ${back.person} and open ${back.path} by its address. Expect access denied.`);
  for (const a of p.e.actions) if (a.type === "grant") out.push(`Sign in as ${t.people.some((x) => x.name === a.principal) ? "" : "someone from "}${a.principal} and open ${a.scope === "/" ? "the site" : a.scope}. Expect it to open.`);
  return out;
}

export function record(t: Tenant, planned: Planned[], today: Record<string, Evaluation>, c: Context, run: Run | null): string {
  const lines = [
    "# Change record: site access before the Copilot rollout", "",
    `Rollout wave: ${c.wave}. Licences go on in ${c.days} days.`, "",
  ];
  for (const p of planned.filter((x) => x.e.actions.length)) {
    const s = t.sites.find((x) => x.name === p.site)!, before = today[p.site], r = run?.sites.find((x) => x.site === p.site);
    lines.push(`## ${p.site}`, "", s.url, "",
      `- Problem: Copilot would answer ${names(people(before.copilotLeaks))} from files not meant for them.`,
      `- After the change: Copilot still answers ${names(people(p.e.copilotLeaks))}. Can still open a sensitive file: ${names(people(p.e.openLeaks))}.`,
      `- Loses access: ${names(people(p.e.cutOff))}. Loses Copilot on files they work with: ${names(people(p.e.lostCopilot))}.`,
      `- In effect on day ${p.e.lead}. Site owner sign-off: ${s.ownerActive ? "____________" : "no active owner, name one first: ____________"}`,
      ...(p.stopgapFor ? [`- This is a stopgap. Real fix, day ${p.stopgapFor.lead}: ${p.stopgapFor.actions.map(describe).join("; ")}.`] : []),
      ...p.e.questions.map((x) => `- ${x.person} used ${x.files.join(", ")} and is not on the team. Decision: ${c.answers[x.key] ?? "open, treated as cut"}.`),
      `- Rehearsal: ${r ? (r.failure ? `${r.result}. ${r.failure}` : r.result) : "not run on this plan"}.`,
      "", "### Steps", "", ...p.e.actions.map((a, i) => `${i + 1}. ${describe(a)}`),
      "", "### Tests after the change", "", ...tests(t, p, before).map((x) => `- [ ] ${x}`),
      "", "### Rollback", "",
      "Run the script again with -Rollback. It undoes the steps, newest first.",
      ...(p.e.actions.some((a) => a.type === "unlink") ? ["A deleted sharing link cannot be restored. The people who used it get direct access instead."] : []), "");
  }
  return lines.join("\n");
}
