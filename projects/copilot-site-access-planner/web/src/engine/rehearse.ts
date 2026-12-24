import type { Tenant } from "./tenant";
import { apply, buildActions, describe, type Action } from "./actions";
import { evaluate, measure, people, widest, type Context, type Control, type Evaluation, type Finding } from "./plan";

export type Step = { action: Action; text: string; done: boolean; note: string; lockedOut: string[] };
export type SiteRun = { site: string; result: "passed" | "rolled back" | "not in the plan"; failure: string; steps: Step[] };
export type Run = { sites: SiteRun[]; end: Tenant };

const id = (f: Finding) => `${f.person}\n${f.path}`;
const beyond = (now: Finding[], planned: Finding[]) => {
  const ok = new Set(planned.map(id));
  return now.filter((f) => !ok.has(id(f)));
};
const list = (names: string[]) => (names.length > 3 ? `${names.slice(0, 3).join(", ")} and ${names.length - 3} more` : names.join(", "));

/** Empty when the site holds what the plan promised, otherwise the first broken promise. */
function compare(m: ReturnType<typeof measure>, promise: Pick<Evaluation, "copilotLeaks" | "tomorrow" | "openLeaks" | "liveLinks"> | null): string {
  const none = { copilotLeaks: [], tomorrow: [], openLeaks: [], liveLinks: [] }, p = promise ?? none;
  const copilot = beyond([...m.copilotLeaks, ...m.tomorrow], [...p.copilotLeaks, ...p.tomorrow]);
  if (copilot.length) { const w = widest(copilot); return `Copilot would still answer ${list(w.people)} from ${w.path}. Way in: ${w.how}.`; }
  const open = beyond(m.openLeaks, p.openLeaks);
  if (open.length) { const w = widest(open); return `${list(w.people)} can still open ${w.path}. Way in: ${w.how}.`; }
  const known = new Set(p.liveLinks.map((l) => l.linkId)), link = m.liveLinks.find((l) => !known.has(l.linkId));
  return link ? `A sharing link on ${link.scope} is still live.` : "";
}

/** Runs steps written for `planned` against `fresh`, one site at a time. A site that fails goes back to how it was. */
export function rehearse(
  planned: Tenant, fresh: Tenant, plan: Record<string, Control[]>, c: Context, override: Record<string, Action[]> = {},
): Run {
  let state = fresh;
  const sites: SiteRun[] = [];
  for (const site of Object.keys(plan)) {
    const actions = override[site] ?? buildActions(planned, site, plan[site], c);
    if (!actions.length) continue;
    const steps: Step[] = actions.map((action) => ({ action, text: describe(action), done: false, note: "not run", lockedOut: [] }));
    if (!fresh.sites.some((s) => s.name === site)) {
      sites.push({ site, result: "rolled back", failure: "The site is not in the newer export.", steps });
      continue;
    }
    if (!fresh.groups.some((g) => g.name === c.wave)) {
      sites.push({ site, result: "rolled back", failure: `The rollout group ${c.wave} is not in the newer export, so nothing can be checked.`, steps });
      continue;
    }
    const snapshot = state, promise = evaluate(planned, site, plan[site], c);
    const finalCheck = (t: Tenant) => compare(measure(snapshot, t, site, c), promise);

    let failure = "";
    for (const [i, step] of steps.entries()) {
      if (step.action.type === "unlink" && steps[i - 1]?.action.type !== "unlink") {
        failure = finalCheck(actions.slice(i).reduce((s, a) => apply(s, a).tenant, state));
        if (failure) { step.note = "held back: a deleted link cannot be restored"; break; }
      }
      const r = apply(state, step.action);
      state = r.tenant;
      step.done = true;
      step.note = r.changed ? "done" : "nothing to change, already so";
      step.lockedOut = people(beyond(measure(snapshot, state, site, c).cutOff, promise.cutOff));
      if (step.lockedOut.length) { failure = `This step locks out ${list(step.lockedOut)}.`; step.note = "failed"; break; }
    }
    failure ||= finalCheck(state);
    if (failure) state = snapshot;
    sites.push({ site, result: failure ? "rolled back" : "passed", failure, steps });
  }
  const run = new Set(sites.map((s) => s.site));
  for (const { name: site } of fresh.sites) if (!run.has(site)) {
    const known = planned.sites.some((s) => s.name === site) && planned.groups.some((g) => g.name === c.wave);
    const failure = compare(measure(fresh, fresh, site, c), known ? evaluate(planned, site, [], c) : null);
    if (failure) sites.push({ site, result: "not in the plan", failure, steps: [] });
  }
  return { sites, end: state };
}

/** What changed between two exports, leaving out activity. */
export function drift(old: Tenant, fresh: Tenant): string[] {
  const rows = (t: Tenant) => new Set([
    ...t.access.map((g) => `${g.site}: ${g.principal} (${g.role})${g.via ? ` in ${g.via}` : ""} on ${g.scope}${g.redeemed.length ? `, used by ${g.redeemed.join(", ")}` : ""}`),
    ...t.files.map((f) => `${f.site}: file ${f.path}${f.sensitive ? ` (${f.sensitive})` : ""}${f.label ? `, label ${f.label}` : ""}`),
    ...t.groups.flatMap((g) => g.members.map((m) => `${m} in group ${g.name}`)),
    ...t.sites.map((s) => `site ${s.name}, team ${s.team}`),
    ...t.people.map((p) => `person ${p.name} (${p.kind})`),
  ]);
  const a = rows(old), b = rows(fresh);
  return [...[...b].filter((x) => !a.has(x)).map((x) => `New: ${x}`), ...[...a].filter((x) => !b.has(x)).map((x) => `Gone: ${x}`)];
}
