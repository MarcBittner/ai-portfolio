import type { Answer, BoxState, DeviceId, Edit, Line, View } from "./types";

export const FREE_FROM = 3500, FEE = 499, MAX_QTY = 20;

export type Question = { op_id: string; sku: string; field: Edit["field"]; kind: "conflict" | "price" | "late"; mine: number | boolean; theirs: number | boolean; was: number; box: number };
/** Everything one device knows. All functions here are pure: they return the next device. */
export type Device = {
  id: DeviceId; view: View | null;
  /** Edits the server has not answered yet, oldest first. */
  queue: Edit[];
  /** The id that has been sent at least once and may already count, so it must not change. */
  sent: string | null;
  questions: Question[];
};
export const start = (id: DeviceId): Device => ({ id, view: null, queue: [], sent: null, questions: [] });

export const unitPrice = (s: BoxState, sku: string) => Math.min(s.lines[sku]?.price ?? Infinity, s.catalog[sku].price);
export function quote(s: BoxState) {
  const goods = Object.entries(s.lines).reduce((sum, [sku, l]) => sum + l.qty * unitPrice(s, sku), 0);
  const agreed = Object.values(s.lines).reduce((sum, l) => sum + l.qty * l.agreed, 0); // a price cut must not bring the fee back
  const fee = agreed === 0 || agreed >= FREE_FROM ? 0 : FEE;
  return { goods, fee, total: goods + fee, toFree: Math.max(0, FREE_FROM - agreed) };
}

const valueOf = (s: BoxState, sku: string, field: Edit["field"]): number | boolean => (field === "qty" ? s.lines[sku]?.qty ?? 0 : s.lines[sku]?.swap ?? false);

function draw(s: BoxState, op: Edit): BoxState {
  if (op.box !== s.box) return s;
  const lines = { ...s.lines }, was: Line | undefined = lines[op.sku];
  if (op.field === "swap") { if (was) lines[op.sku] = { ...was, swap: op.value as boolean }; }
  else if (op.value === 0) delete lines[op.sku];
  else if (was && (op.value as number) <= was.qty) lines[op.sku] = { ...was, qty: op.value as number };
  else lines[op.sku] = { qty: op.value as number, swap: was?.swap ?? false, price: op.price_seen, agreed: Math.max(op.price_seen, was?.agreed ?? 0) };
  return { ...s, lines };
}
/** What the screen shows: the last state from the server with the waiting edits on top. */
export const shown = (d: Device): BoxState | null => d.view && d.queue.reduce(draw, d.view.state);

export function change(d: Device, sku: string, field: Edit["field"], value: number | boolean, op_id: string, answers: string | null = null): Device {
  const now = shown(d);
  if (!now) return d;
  const questions = d.questions.filter((q) => q.sku !== sku || q.field !== field);
  const last = d.queue.findLast((o) => o.sku === sku && o.field === field && o.box === now.box);
  const price_seen = now.catalog[sku].price;
  if (last && last.op_id !== d.sent) {
    const merged = { ...last, value, price_seen, op_id };
    return { ...d, questions, queue: value === last.base ? d.queue.filter((o) => o !== last) : d.queue.map((o) => (o === last ? merged : o)) };
  }
  const base = valueOf(now, sku, field);
  if (base === value) return { ...d, questions };
  return { ...d, questions, queue: [...d.queue, { type: "edit", op_id, device: d.id, box: now.box, sku, field, base, value, price_seen, answers }] };
}

/** The edit to send now. Asked again without an answer in between, it is the same edit under the same id. */
export function next(d: Device): { device: Device; op: Edit | null } {
  const op = d.queue[0] ?? null;
  return { op, device: op ? { ...d, sent: op.op_id } : d };
}

export function adopt(d: Device, view: View): Device {
  return d.view && d.view.epoch === view.epoch && d.view.seq > view.seq ? d : { ...d, view };
}

export function answered(d: Device, op_id: string, answer: Answer, view: View): Device {
  const op = d.queue.find((o) => o.op_id === op_id);
  const next = { ...adopt(d, view), sent: null };
  if (!op) return next;
  const rest = d.queue.filter((o) => o !== op);
  if (answer.kind !== "conflict" && answer.kind !== "price" && answer.kind !== "late") return { ...next, queue: rest };
  // Later edits of the same line were made on top of a value that never came to be. The last wish is what is asked about.
  const built = rest.filter((o) => o.sku === op.sku && o.field === op.field && o.box === op.box);
  const theirs = valueOf(next.view!.state, op.sku, op.field), mine = (built.at(-1) ?? op).value;
  const question: Question = { op_id, sku: op.sku, field: op.field, kind: answer.kind, mine, theirs, was: op.price_seen, box: op.box };
  return { ...next, queue: rest.filter((o) => !built.includes(o)), questions: mine === theirs ? d.questions : [...d.questions.filter((q) => q.sku !== op.sku || q.field !== op.field), question] };
}

export function answerQuestion(d: Device, op_id: string, keepMine: boolean, id: string): Device {
  const q = d.questions.find((x) => x.op_id === op_id);
  if (!q) return d;
  return keepMine ? change(d, q.sku, q.field, q.mine, id, q.op_id) : { ...d, questions: d.questions.filter((x) => x !== q) };
}
