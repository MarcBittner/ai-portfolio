// The brand's limits and the season's figures. No model takes part in anything here.
import { FABRICS, MILL_MINIMUM, MONTHS, PRICE_STEPS } from './data';
import type { Change, Field, Figures, FabricUse, Item, Plan } from './types';

export const fabricByName = (name: string) => FABRICS.find((f) => f.name === name);

export const unitCost = (i: Item) => i.yards * fabricByName(i.fabric)!.perYard + i.make;

export const yardsByFabric = (plan: Plan): Map<string, number> => {
  const total = new Map<string, number>();
  for (const i of plan) total.set(i.fabric, (total.get(i.fabric) ?? 0) + i.yards * i.pieces);
  for (const [k, v] of total) total.set(k, Math.round(v));
  return total;
};

export const shortFabrics = (plan: Plan): FabricUse[] =>
  [...yardsByFabric(plan)]
    .filter(([, yards]) => yards > 0 && yards < MILL_MINIMUM)
    .map(([fabric, yards]) => ({ fabric, yards }));

export function figures(plan: Plan): Figures {
  let sales = 0;
  let cost = 0;
  for (const i of plan) {
    sales += i.price * i.pieces;
    cost += unitCost(i) * i.pieces;
  }
  const groups = [...new Set(plan.map((i) => i.group))];
  return {
    markup: sales ? (sales - cost) / sales : 0,
    under50: plan.filter((i) => i.price < 50).length,
    groupsWithoutUnder50: groups.filter((g) => !plan.some((i) => i.group === g && i.price < 50)),
    short: shortFabrics(plan),
  };
}

export const show = (field: Field, value: number | string) =>
  field === 'price' ? `$${value}` : field === 'month' ? MONTHS[value as number]! : String(value);

export const yd = (n: number) => `${n.toLocaleString('en-US')} yards`;

/** Limits that no companion change can repair. */
function basicLimit(item: Item, field: Field, to: number | string): string | null {
  if (item.ordered) return `Item ${item.n} is already ordered from the factory, so it is locked.`;
  if (field === 'price' && !PRICE_STEPS.includes(to as number)) return `$${to} is not one of the brand's price steps.`;
  if (field === 'fabric' && !fabricByName(to as string)) return `${to} is not in the fabric library.`;
  if (field === 'fabric' && !fabricByName(to as string)!.groups.includes(item.group))
    return `${to} is not a cloth the library allows for ${item.group.toLowerCase()}.`;
  if (field === 'month' && !(typeof to === 'number' && MONTHS[to])) return 'The delivery month must be January to April.';
  return null;
}

const late = (i: Item) => {
  const f = fabricByName(i.fabric)!;
  return f.arrives > i.month
    ? `${f.name} arrives in ${MONTHS[f.arrives]}, too late for item ${i.n} in ${MONTHS[i.month]}.`
    : null;
};

export function limitError(plan: Plan, item: number, field: Field, to: number | string): string | null {
  const it = plan.find((i) => i.n === item);
  if (!it) return `There is no item ${item}.`;
  return basicLimit(it, field, to) ?? late({ ...it, [field]: to });
}

export function applyChanges(plan: Plan, changes: Pick<Change, 'item' | 'field' | 'to'>[]): Plan {
  const next = plan.map((i) => ({ ...i }));
  for (const c of changes) {
    const target = next.find((i) => i.n === c.item);
    if (target) (target as unknown as Record<string, unknown>)[c.field] = c.to;
  }
  return next;
}

/** What going from one plan to another would break that was not broken already. */
export function harm(before: Plan, after: Plan): string | null {
  const was = new Map(shortFabrics(before).map((s) => [s.fabric, s.yards]));
  for (const s of shortFabrics(after)) {
    const old = was.get(s.fabric);
    if (old === undefined || s.yards < old)
      return `${s.fabric} would fall to ${yd(s.yards)}, under the mill's smallest order of ${yd(MILL_MINIMUM)}.`;
  }
  for (const i of after) {
    const problem = late(i);
    const earlier = before.find((b) => b.n === i.n);
    if (problem && earlier && !late(earlier)) return problem;
  }
  return null;
}

function stale(plan: Plan, c: Change): string | null {
  const it = plan.find((i) => i.n === c.item);
  if (!it) return `There is no item ${c.item}.`;
  if (it[c.field] !== c.from)
    return `No longer holds: item ${c.item} was ${show(c.field, c.from)} when this was proposed and is now ${show(c.field, it[c.field])}.`;
  return basicLimit(it, c.field, c.to);
}

/** Why these changes cannot be made together on this plan, or null when they can. */
export function setProblem(plan: Plan, changes: Change[]): string | null {
  const seen = new Set<string>();
  for (const c of changes) {
    const key = `${c.item}.${c.field}`;
    if (seen.has(key)) return `Two changes set the ${c.field} of item ${c.item}.`;
    seen.add(key);
    const problem = stale(plan, c);
    if (problem) return problem;
  }
  return harm(plan, applyChanges(plan, changes));
}

export type Review = { state: 'ok' } | { state: 'needs'; with: number[] } | { state: 'blocked'; why: string };

function* subsets<T>(list: T[], size: number, start = 0): Generator<T[]> {
  if (size === 0) {
    yield [];
    return;
  }
  for (let i = start; i <= list.length - size; i++)
    for (const rest of subsets(list, size - 1, i + 1)) yield [list[i]!, ...rest];
}

const companions = (plan: Plan, c: Change, others: Change[]): Change[] | null => {
  for (let size = 1; size <= others.length; size++)
    for (const set of subsets(others, size)) if (!setProblem(plan, [c, ...set])) return set;
  return null;
};

/** Works out every waiting change again on the plan as it stands. Nothing here is stored. */
export function review(plan: Plan, changes: Change[], answers: Record<number, 'yes' | 'no'>): Map<number, Review> {
  const waiting = changes.filter((c) => !answers[c.id]);
  const out = new Map<number, Review>();
  for (const c of waiting) {
    const alone = setProblem(plan, [c]);
    if (!alone) {
      out.set(c.id, { state: 'ok' });
      continue;
    }
    if (stale(plan, c)) {
      out.set(c.id, { state: 'blocked', why: alone });
      continue;
    }
    const others = waiting.filter((o) => o.id !== c.id);
    const set = companions(plan, c, others);
    if (set) {
      out.set(c.id, { state: 'needs', with: set.map((o) => o.id) });
      continue;
    }
    const refused = changes.filter((o) => answers[o.id] === 'no');
    const lost = companions(plan, c, [...others, ...refused])?.filter((o) => answers[o.id] === 'no');
    out.set(c.id, {
      state: 'blocked',
      why: lost?.length
        ? `${alone} It would need the change to item ${lost.map((o) => o.item).join(' and item ')}, which you said no to.`
        : alone,
    });
  }
  return out;
}
