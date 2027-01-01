import recordings from "../agent/recordings.json";
import { replay, type Recordings } from "../agent/recorded";
import { FABRICS, MONTHS, PRICE_STEPS, SMALLEST_ORDER, samplePlan, type Field, type Item, type Month } from "../domain/data";
import { applyChange, costOf, figures, sameValues, verdict, type Proposal } from "../domain/rules";
import { label, undoPlan, type Session, type Step } from "../domain/session";
import { dollars, PRICE, score, verdictOf } from "../evals/score";
import { SAMPLES, TASKS, type Task } from "../evals/tasks";

const recorded = recordings as Recordings;
const FIELD = { price: "Price", fabric: "Fabric", month: "Delivery" } as const;
const itemName = (id: number) => samplePlan()[id - 1].name;
export const itemList = (ids: number[]) => {
  const words = ids.map((i) => `item ${i}`);
  return words.length > 1 ? `${words.slice(0, -1).join(", ")} and ${words.at(-1)}` : words[0];
};

export const runSample = (sample: string, sentence: boolean) => {
  const task = TASKS.find((t) => t.id === sample && SAMPLES.includes(t.id));
  const run = task && replay(recorded, samplePlan(), task.text, sentence);
  return task && run ? { key: task.id, text: task.text, sentence, note: run.note, steps: run.steps, proposals: run.proposals } : null;
};

const season = (items: Item[]) => {
  const f = figures(items);
  return { markup: f.markup, underCheap: f.underCheap, groupsWithoutCheap: f.groupsWithoutCheap, short: f.short };
};

export function sayStep(s: Step): string {
  const a = (s.input ?? {}) as Record<string, string | number>;
  const refused = s.output.startsWith("Refused") ? ` ${s.output}` : "";
  switch (s.tool) {
    case "get_season": return `Read the season's figures.${refused}`;
    case "list_items": return `Listed ${a.group ? `the ${a.group}` : "all the items"}.${refused}`;
    case "get_item": return `Read item ${a.item}.${refused}`;
    case "list_fabrics": return `Read the fabric library.${refused}`;
    case "items_using_fabric": return `Looked up every item made from ${a.fabric}.${refused}`;
    case "propose_change":
      return `Proposed for item ${a.item}: ${a.field === "month" ? "delivery" : a.field} ${a.field === "price" ? "$" : ""}${a.to}.${refused}`;
    default: return "Asked for a tool that does not exist. Refused.";
  }
}

function card(s: Session, p: Proposal & { status: string }) {
  const request = s.request!;
  const others = request.proposals.filter((x) => x.status === "waiting" && x.id !== p.id);
  const waiting = p.status === "waiting";
  const v = waiting ? verdict(s.items, p, others) : null;
  const set = [p, ...others.filter((o) => v?.with.includes(o.id))];
  const after = set.reduce(applyChange, s.items);
  const item = s.items[p.itemId - 1];
  const costBefore = costOf({ ...item, [p.field]: p.from });
  const costAfter = costOf({ ...item, [p.field]: p.to });
  return {
    id: p.id, itemId: p.itemId, item: item.name, field: FIELD[p.field as Field],
    from: label(p.field, p.from), to: label(p.field, p.to), reason: p.reason, status: p.status,
    cost: p.field === "fabric" ? { from: costBefore, to: costAfter } : null,
    state: v?.state ?? null,
    why: v?.why ?? null,
    with: v?.with ?? [],
    withItems: set.slice(1).map((o) => ({ itemId: o.itemId, text: `item ${o.itemId} (${FIELD[o.field].toLowerCase()})` })),
    versions: Object.fromEntries(set.map((c) => [c.itemId, s.items[c.itemId - 1].version])),
    effect: waiting && v!.state !== "blocked" ? { before: season(s.items), after: season(after) } : null,
  };
}

export function view(s: Session) {
  const plan = undoPlan(s);
  const request = s.request;
  const back = (r: { itemId: number; field: Field; from: number | string; to: number | string }) =>
    `item ${r.itemId} ${FIELD[r.field].toLowerCase()} from ${label(r.field, r.from)} back to ${label(r.field, r.to)}`;
  return {
    season: season(s.items),
    changed: !sameValues(s.items, samplePlan()),
    items: s.items.map((i) => ({ ...i, cost: costOf(i) })),
    request: request && {
      sample: request.key, text: request.text, sentence: request.sentence, note: request.note, undone: request.undone,
      steps: request.steps.map(sayStep), cards: request.proposals.map((p) => card(s, p)),
    },
    undo: plan && {
      blocked: plan.blocked,
      warnings: plan.warnings,
      restore: plan.restore.map(back),
      kept: plan.kept.map((k) => `item ${k.itemId} ${FIELD[k.field].toLowerCase()} stays ${label(k.field, k.value)}: a person changed it since`),
    },
    record: s.record,
  };
}
export type View = ReturnType<typeof view>;

export const meta = () => ({
  samples: SAMPLES.map((id) => ({ id, text: TASKS.find((t) => t.id === id)!.text })),
  priceSteps: PRICE_STEPS,
  months: MONTHS,
  fabrics: FABRICS.map((f) => ({ name: f.name, groups: f.groups, arrives: MONTHS[f.arrives as Month], perYard: f.perYard })),
  smallestOrder: SMALLEST_ORDER,
  price: PRICE,
});
export type Meta = ReturnType<typeof meta>;

function one(task: Task, sentence: boolean) {
  const run = replay(recorded, samplePlan(), task.text, sentence);
  if (!run) throw new Error(`No recorded answer for "${task.name}".`);
  const s = score(task, run.proposals);
  return {
    right: s.right, why: s.why, toolCalls: run.toolCalls, cost: dollars(run.tokensIn, run.tokensOut), note: run.note,
    steps: run.steps.map(sayStep),
    changes: run.proposals.map((p) => `item ${p.itemId} (${itemName(p.itemId)}): ${FIELD[p.field].toLowerCase()} ${label(p.field, p.from)} to ${label(p.field, p.to)}`),
  };
}

export function evals() {
  const rows = TASKS.map((t) => ({
    name: t.name, text: t.text, set: t.set, nothing: t.rules[0].is === "unchanged",
    without: one(t, false), with: one(t, true),
  }));
  const sets = (["build", "aside"] as const).map((set) => {
    const mine = rows.filter((r) => r.set === set);
    const side = (k: "without" | "with") => ({
      right: mine.filter((r) => r[k].right).length,
      wrong: mine.filter((r) => !r[k].right).length,
      toolCalls: mine.reduce((n, r) => n + r[k].toolCalls, 0),
      cost: mine.reduce((n, r) => n + r[k].cost, 0),
    });
    const mended = mine.filter((r) => !r.without.right && r.with.right).map((r) => r.name);
    const broke = mine.filter((r) => r.without.right && !r.with.right).map((r) => r.name);
    return { set, count: mine.length, without: side("without"), with: side("with"), mended, broke, verdict: verdictOf(mended.length, broke.length) };
  });
  return { sets, rows };
}
export type Evals = ReturnType<typeof evals>;
