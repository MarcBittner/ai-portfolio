import { expand, type Grant, type Tenant } from "./tenant";
import { reach } from "./reach";
import { answerKey, apply, buildActions, inOrder, rules, type Action } from "./actions";

export type Control = "grant" | "root" | "folders" | "restrict" | "hide" | "label";
export const CONTROLS: Control[] = ["grant", "root", "folders", "restrict", "hide", "label"];

export type Assumptions = { signoff: number; signoffNoOwner: number; hide: number; hideLarge: number; label: number };
export const ASSUME: Assumptions = { signoff: 5, signoffNoOwner: 10, hide: 1, hideLarge: 8, label: 2 };
export const LARGE_SITE = 500_000;

export type Context = {
  wave: string; days: number; lookback: number; assume: Assumptions; answers: Record<string, "keep" | "cut">;
};
export type Finding = { person: string; path: string; how: string };
export type Question = { key: string; person: string; scope: string; files: string[] };
export type Evaluation = {
  controls: Control[]; actions: Action[]; lead: number;
  /** Copilot would answer this rollout person from a file that is not meant for them. */
  copilotLeaks: Finding[];
  /** The same for a sensitive file saved in the same place after the change. */
  tomorrow: Finding[];
  openLeaks: Finding[]; liveLinks: Grant[];
  /** Lost access although they are on the team, or work with an open file. */
  cutOff: Finding[];
  lostCopilot: Finding[];
  questions: Question[];
};

export const people = (f: Finding[]) => [...new Set(f.map((x) => x.person))].sort();
/** The file that most people reach, with those people, so that a sentence never pairs a count with the wrong file. */
export function widest(f: Finding[]) {
  const paths = [...new Set(f.map((x) => x.path))];
  return paths.map((path) => { const on = f.filter((x) => x.path === path); return { path, people: people(on), how: on[0].how }; })
    .reduce((m, x) => (x.people.length > m.people.length ? x : m));
}
export const closed = (e: Evaluation) => !e.copilotLeaks.length && !e.tomorrow.length;

export function leadDays(t: Tenant, site: string, controls: Control[], a: Assumptions): number {
  const s = t.sites.find((x) => x.name === site)!;
  const of: Record<Control, number> = {
    grant: 1, hide: s.items > LARGE_SITE ? a.hideLarge : a.hide, label: a.label,
    root: s.ownerActive ? a.signoff : a.signoffNoOwner, folders: s.ownerActive ? a.signoff : a.signoffNoOwner,
    restrict: s.ownerActive ? a.signoff : a.signoffNoOwner,
  };
  return Math.max(0, ...controls.map((c) => of[c]));
}

function baseline(before: Tenant, site: string, c: Context) {
  const b = reach(before, site), q = rules(before, b, c);
  const wave = expand(before, c.wave), team = expand(before, b.site.team);
  const kind = new Map(before.people.map((p) => [p.name, p.kind]));
  const licensed = (p: string) => wave.has(p) && kind.get(p) === "member";
  const users = new Map<string, Set<string>>();
  for (const u of before.activity) if (u.site === site && u.daysAgo <= c.lookback) users.set(u.path, (users.get(u.path) ?? new Set()).add(u.person));
  return { b, q, team, licensed, users };
}

/** Compares a site before and after. Used for a plan and for every step of a rehearsal. */
export function measure(before: Tenant, after: Tenant, site: string, c: Context, base = baseline(before, site, c)) {
  const { b, q, team, licensed, users } = base, a = reach(after, site);
  const copilotLeaks: Finding[] = [], openLeaks: Finding[] = [], cutOff: Finding[] = [], lostCopilot: Finding[] = [], tomorrow: Finding[] = [];
  const questions = new Map<string, Question>();
  const labelAfter = new Map(a.files.map((f) => [f.path, f]));

  for (const f of b.files) {
    const then = b.opens(f.path), now = a.opens(f.path), g = labelAfter.get(f.path) ?? f;
    const scope = b.scopeOf(f.path), audience = expand(before, q.audience(f));
    const used = users.get(f.path) ?? new Set<string>();
    const belongs = (p: string) => (f.sensitive ? audience.has(p) || q.isOwner(p) || q.isKept(scope, p) : true);
    if (f.sensitive) for (const [person, how] of now) if (!belongs(person)) {
      openLeaks.push({ person, path: f.path, how });
      if (licensed(person) && a.copilotReads(g)) copilotLeaks.push({ person, path: f.path, how });
    }
    const needs = (p: string) => used.has(p) || q.ownsScope(scope, p) || (f.sensitive ? audience.has(p) || q.isKept(scope, p) : team.has(p));
    for (const [person, how] of then) {
      if (belongs(person) && needs(person)) {
        if (!now.has(person)) cutOff.push({ person, path: f.path, how });
        else if (licensed(person) && b.copilotReads(f) && !a.copilotReads(g)) lostCopilot.push({ person, path: f.path, how });
      }
      if (f.sensitive && used.has(person) && !(audience.has(person) || q.isOwner(person))) {
        const key = answerKey(site, scope, person);
        const x = questions.get(key) ?? { key, person, scope, files: [] };
        x.files.push(f.path);
        questions.set(key, x);
      }
    }
  }
  if (b.site.holdsSensitive) for (const scope of q.sensitiveScopes) if (!labelAfter.has(scope)) {
    const path = `${scope === "/" ? "" : scope}/(next file saved here)`;
    if (a.copilotReads({ label: "" })) for (const [person, how] of a.opens(path))
      if (licensed(person) && !q.meant(scope).has(person)) tomorrow.push({ person, path, how });
  }
  const sensitive = a.files.filter((f) => f.sensitive);
  const liveLinks = a.links.filter((l) => sensitive.some((f) => l.scope === "/" || f.path === l.scope || f.path.startsWith(l.scope + "/")));
  return { copilotLeaks, tomorrow, openLeaks, liveLinks, cutOff, lostCopilot, questions: [...questions.values()] };
}

export function evaluate(t: Tenant, site: string, controls: Control[], c: Context, actions = buildActions(t, site, controls, c), base = baseline(t, site, c)): Evaluation {
  const after = actions.reduce((s, a) => apply(s, a).tenant, t);
  return { controls, actions, lead: leadDays(t, site, controls, c.assume), ...measure(t, after, site, c, base) };
}

/** Lower is better, first difference decides. The page prints this order for the reader. */
export const score = (e: Evaluation) => [
  e.copilotLeaks.length + e.tomorrow.length, e.cutOff.length, e.openLeaks.length + e.liveLinks.length,
  e.lostCopilot.length, e.controls.length, e.actions.length,
];
const better = (a: Evaluation, b: Evaluation) => {
  const x = score(a), y = score(b), i = x.findIndex((v, k) => v !== y[k]);
  return i >= 0 && x[i] < y[i];
};

export type Advice = {
  today: Evaluation; final: Evaluation; stopgap: Evaluation | null;
  /** First day on which some set of controls stops the wrong answers; null when none does. */
  earliest: number | null;
};

export function advise(t: Tenant, site: string, c: Context): Advice {
  const seen = new Set<string>(), all: Evaluation[] = [], base = baseline(t, site, c);
  // What a control does never depends on the others, so its steps are worked out once.
  const steps = CONTROLS.map((x) => buildActions(t, site, [x], c));
  for (let mask = 0; mask < 1 << CONTROLS.length; mask++) {
    const controls = CONTROLS.filter((_, i) => mask & (1 << i)), actions = inOrder(steps.filter((_, i) => mask & (1 << i)).flat());
    const key = JSON.stringify(actions);
    if (seen.has(key)) continue; // a control that changes nothing here; the smaller set came first
    seen.add(key);
    all.push(evaluate(t, site, controls, c, actions, base));
  }
  const best = (list: Evaluation[]) => list.reduce<Evaluation | null>((m, e) => (!m || better(e, m) ? e : m), null);
  const today = all[0], final = best(all)!, closing = all.filter(closed);
  const late = final.lead > c.days && !closed(today);
  return {
    today, final, stopgap: late ? best(closing.filter((e) => e.lead <= c.days)) : null,
    earliest: closing.length ? Math.min(...closing.map((e) => e.lead)) : null,
  };
}
