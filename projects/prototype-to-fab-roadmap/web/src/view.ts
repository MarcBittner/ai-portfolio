import type { Bar, Change, Item, Look, Move, Plan } from './api';

export const money = (k: number) => `$${Math.round(k).toLocaleString('en-US')}k`;
export const percent = (share: number) => `${Math.round(share * 100)}%`;
export const days = (n: number) => {
  const shown = Math.round(n * 10) / 10;
  return `${shown} ${shown === 1 ? 'day' : 'days'}`;
};
export const weekOf = (day: number) => Math.ceil(day / 5);
export const min = Math.min;

export function signed(k: number): string {
  const whole = Math.round(k);
  return whole === 0 ? 'no change' : `${money(Math.abs(whole))} ${whole > 0 ? 'less' : 'more'} at risk`;
}

export function headline(look: Look): string {
  const live = look.items.filter((i) => !i.paused);
  const good = live.filter((i) => i.status === 'on track').length;
  const stopped = look.items.length - live.length;
  return `${good} of ${look.items.length} items are on track for their release. ${stopped ? `${stopped} stopped. ` : ''}${money(look.loss)} is at risk.`;
}

export const missing = (look: Look) => look.items.filter((i) => i.status === 'likely to miss' || i.status === 'at risk')
  .sort((a, b) => a.chance - b.chance);

export function reason(look: Look): string {
  const b = look.busiest;
  if (!b) return 'Nobody waits for anybody at the usual pace of this team.';
  const over = b.asked > b.has ? ` They are asked for ${Math.round(b.asked)} days of work and have ${Math.round(b.has)}.` : '';
  return `Longest queue: ${b.name}. ${b.items.length} ${b.items.length === 1 ? 'item waits' : 'items wait'} ${days(b.waiting)} in total.${over}`;
}

export const moves = (list: Move[]) => list.map((m) => `${m.item} ${percent(m.from)} to ${percent(m.to)}`).join(', ');

const CRAFTS = ['Data scientist', 'Engineer', 'QA'];
export const craftClass = (craft: string) => {
  const at = CRAFTS.findIndex((c) => c.toLowerCase() === craft.toLowerCase());
  return at < 0 ? 'craft-other' : `craft-${at}`;
};

export function place(bar: Bar, total: number): { left: string; width: string } {
  return { left: `${((bar.from - 1) / total) * 100}%`, width: `${((bar.to - bar.from + 1) / total) * 100}%` };
}

export function barText(bar: Bar): string {
  const when = `days ${bar.from} to ${bar.to}, week ${weekOf(bar.from)}${weekOf(bar.to) > weekOf(bar.from) ? ` to ${weekOf(bar.to)}` : ''}`;
  return bar.works ? `${bar.step}: ${bar.person}, ${when}` : `${bar.step} waits for ${bar.person}, ${when}`;
}

export function endText(item: Item): string {
  if (item.paused) return 'Stopped for this quarter';
  return item.end === null ? 'Not done in the weeks shown' : item.end === 0 ? 'Done' : `Done in week ${weekOf(item.end)} at the usual pace`;
}

/** Typing three costs for one item is one change, not three. */
export function add(changes: Change[], next: Change): Change[] {
  const last = changes.at(-1);
  const same = last && last.type === next.type && ['cost', 'keep', 'ai'].includes(next.type) && last['item'] === next['item'];
  return [...(same ? changes.slice(0, -1) : changes), next];
}

export interface Kept { plan: Plan | null; changes: Change[]; most: number }

/** What an earlier visit in this tab left behind, or a fresh start when it cannot be used. */
export function restore(text: string | null): Kept {
  const fresh: Kept = { plan: null, changes: [], most: 3 };
  try {
    const got = JSON.parse(text ?? '') as Kept;
    const whole = typeof got.plan === 'object' && Array.isArray(got.changes) && got.most >= 1 && got.most <= 5;
    return whole ? got : fresh;
  } catch {
    return fresh;
  }
}
