import { items, makeSubmissions, sections, type Submission } from "./data";
import { changes, currentRule, type Answer, type Change, type Item, type Rule } from "./rules";

export const stages = [
  { name: "Not released", sections: [] as string[] },
  { name: "Pilot: Section A", sections: sections.slice(0, 1) },
  { name: "Half: Sections A and B", sections: sections.slice(0, 2) },
  { name: "All four sections", sections: sections },
];

export class DeskError extends Error {
  constructor(message: string, readonly status = 409) {
    super(message);
  }
}

export interface Check {
  name: string;
  pass: boolean;
  detail: string;
}

const subsets = (n: number): number[][] =>
  Array.from({ length: 2 ** n }, (_, mask) => Array.from({ length: n }, (_, i) => i).filter((i) => mask & (1 << i)));

const describe = (item: Item, answer: Answer) =>
  item.kind === "multi"
    ? (answer as number[]).map((i) => item.choices[i]).join(" + ") || "nothing"
    : item.kind === "single"
      ? item.choices[answer as number]
      : `"${answer}"`;

function probes(item: Item): Answer[] {
  if (item.kind === "multi") return subsets(item.choices.length);
  if (item.kind === "single") return item.choices.map((_, i) => i);
  return [String(item.key), "1,500", "15,00", "1500abc", "", "0"];
}

export function runChecks(change: Change, subs: Submission[], rule: Rule = change.rule): Check[] {
  const check = (name: string, find: () => string | null): Check => {
    const bad = find();
    return { name, pass: bad === null, detail: bad ?? "no counterexample" };
  };
  const over = (kind: Item["kind"] | null, test: (item: Item, a: Answer) => boolean) => () => {
    for (const item of items.filter((i) => !kind || i.kind === kind))
      for (const a of probes(item))
        if (!test(item, a)) return `${item.id}: ${describe(item, a)} scores ${rule(item, a)} of ${item.points}`;
    return null;
  };
  const list = [
    check("The fully correct answer earns full points", () => {
      for (const item of items) {
        const right = item.kind === "numeric" ? String(item.key) : item.key;
        if (rule(item, right) !== item.points) return `${item.id} scores ${rule(item, right)} of ${item.points}`;
      }
      return null;
    }),
    check("Scores stay between zero and the question's points", over(null, (i, a) => rule(i, a) >= 0 && rule(i, a) <= i.points)),
    check("Question types the change does not name score as before", () => {
      return over(null, (i, a) => i.kind === change.touches || rule(i, a) === currentRule(i, a))();
    }),
    check("No submitted answer scores lower than it does today", () => {
      for (const s of subs)
        for (const item of items)
          if (rule(item, s.answers[item.id]) < currentRule(item, s.answers[item.id]))
            return `${s.student} loses points on ${item.id}`;
      return null;
    }),
  ];
  if (change.touches === "multi") {
    list.push(
      check("Ticking every box earns at most half", over("multi", (i, a) => i.kind !== "multi" || (a as number[]).length < i.choices.length || rule(i, a) <= i.points / 2)),
      check("Picking only wrong choices earns zero", over("multi", (i, a) => i.kind !== "multi" || (a as number[]).some((p) => i.key.includes(p)) || rule(i, a) === 0)),
    );
  }
  if (change.touches === "numeric") {
    list.push(
      check("Only a real number is accepted", over("numeric", (i, a) => rule(i, a) === 0 || [String(i.key), "1,500"].includes(a as string))),
      check("A correctly placed comma is accepted", over("numeric", (i, a) => a !== "1,500" || rule(i, a) === i.points)),
    );
  }
  return list;
}

interface Release {
  stage: number;
  note: string;
}

export class Desk {
  readonly subs = makeSubmissions();
  private releases = new Map<string, Release>();
  log: string[] = [];

  reset() {
    this.releases.clear();
    this.log = [];
  }

  private change(id: string): Change {
    const c = changes.find((x) => x.id === id);
    if (!c) throw new DeskError("No such change", 404);
    return c;
  }

  approve(id: string, note: unknown) {
    const change = this.change(id);
    if (this.releases.has(id)) throw new DeskError("Already approved");
    const failed = runChecks(change, this.subs).filter((c) => !c.pass);
    if (failed.length) throw new DeskError(`Blocked: ${failed.length} check(s) fail. An approval cannot override them.`);
    const other = [...this.releases.keys()].find((k) => this.change(k).touches === change.touches);
    if (other) throw new DeskError(`Roll back "${this.change(other).title}" first: it changes the same question type.`);
    const text = typeof note === "string" ? note.trim().slice(0, 500) : "";
    if (text.length < 20) throw new DeskError("Write what you checked (at least 20 characters)", 400);
    this.releases.set(id, { stage: 0, note: text });
    this.log.unshift(`Approved "${change.title}": ${text}`);
  }

  advance(id: string) {
    const release = this.releases.get(id);
    if (!release) throw new DeskError("Approve the change before releasing it");
    if (release.stage === stages.length - 1) throw new DeskError("Already released to all sections");
    release.stage += 1;
    this.log.unshift(`Released "${this.change(id).title}" to ${stages[release.stage].name}`);
  }

  rollback(id: string) {
    if (!this.releases.delete(id)) throw new DeskError("Nothing to roll back");
    this.log.unshift(`Rolled back "${this.change(id).title}". Scores are back to the old rule.`);
  }

  liveRule(item: Item, section: string): Rule {
    for (const [id, r] of this.releases) {
      const c = this.change(id);
      if (c.touches === item.kind && stages[r.stage].sections.includes(section)) return c.rule;
    }
    return currentRule;
  }

  private total(s: Submission, ruleFor: (i: Item) => Rule) {
    return Math.round(items.reduce((sum, i) => sum + ruleFor(i)(i, s.answers[i.id]), 0) * 100) / 100;
  }

  impact(change: Change) {
    return stages[stages.length - 1].sections.map((section) => {
      const rows = this.subs
        .filter((s) => s.section === section)
        .map((s) => ({
          student: s.student,
          before: this.total(s, () => currentRule),
          after: this.total(s, () => change.rule),
        }));
      const moved = rows.filter((r) => r.before !== r.after);
      const live = [...this.releases].some(([id, r]) => id === change.id && stages[r.stage].sections.includes(section));
      return { section, live, students: rows.length, changed: moved.length, examples: moved.slice(0, 4) };
    });
  }

  preview(id: string, itemId: unknown, answer: unknown) {
    const change = this.change(id);
    const item = items.find((i) => i.id === itemId);
    if (!item) throw new DeskError("No such question", 404);
    const ok =
      item.kind === "multi"
        ? Array.isArray(answer) && answer.length <= item.choices.length && answer.every((n) => Number.isInteger(n) && n >= 0 && n < item.choices.length)
        : item.kind === "single"
          ? Number.isInteger(answer)
          : typeof answer === "string" && answer.length <= 40;
    if (!ok) throw new DeskError("Answer has the wrong shape", 400);
    return { points: item.points, current: currentRule(item, answer as Answer), proposed: change.rule(item, answer as Answer) };
  }

  view() {
    return {
      items: items.map(({ key: _key, ...rest }) => rest),
      currentCode: currentRule.toString(),
      stages: stages.map((s) => s.name),
      students: this.subs.length,
      log: this.log,
      changes: changes.map((c) => ({
        id: c.id,
        title: c.title,
        request: c.request,
        agentSummary: c.agentSummary,
        touches: c.touches,
        code: c.rule.toString(),
        checks: runChecks(c, this.subs),
        impact: this.impact(c),
        approved: this.releases.has(c.id),
        stage: this.releases.get(c.id)?.stage ?? 0,
      })),
    };
  }
}

export type View = ReturnType<Desk["view"]>;
