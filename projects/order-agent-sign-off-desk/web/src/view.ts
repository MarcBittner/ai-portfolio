import type { Check, Checked, Items, Line, Reading, Replay, Terms } from "./types";

export type Tab = "Checks" | "Orders" | "Read an order" | "Memo" | "Your own log";
export const TABS: Tab[] = ["Checks", "Orders", "Read an order", "Memo", "Your own log"];

export const slug = (t: Tab) => t.toLowerCase().replace(/ /g, "-");
export const tabOf = (hash: string): Tab => TABS.find((t) => slug(t) === hash.slice(1)) ?? "Checks";

export type State = {
  line: Line | null; // null: the line the server starts with
  period: string | null;
  opened: Record<string, string>; // test month -> the agent as it was when the month was first opened
  money: Partial<Terms>;
  readings: Record<string, Reading>;
  log: string | null;
};
export const FRESH: State = { line: null, period: null, opened: {}, money: {}, readings: {}, log: null };

/** The agent under test: its line, and whether a model reads for it. If either changes, an opened month is no proof any more. */
export const agentKey = (line: Line, readings: State["readings"]) =>
  JSON.stringify([[...line.on].sort(), line.limit, Object.keys(readings).length > 0]);

export function request(s: State) {
  const key = s.line && agentKey(s.line, s.readings);
  return {
    line: s.line, period: s.period, money: s.money, readings: s.readings, log: s.log,
    opened: Object.keys(s.opened), proof: Object.keys(s.opened).filter((p) => s.opened[p] === key),
  };
}

/** Opens a month. The first time, it writes down which agent met it. */
export function open(s: State, period: string, first: string, line: Line): State {
  const seen = period === first || period in s.opened;
  return { ...s, line, period, opened: seen ? s.opened : { ...s.opened, [period]: agentKey(line, s.readings) } };
}

export function toggled(line: Line, id: string): Line {
  return { ...line, on: line.on.includes(id) ? line.on.filter((x) => x !== id) : [...line.on, id] };
}

const n = (v: number, digits = 0) => v.toLocaleString("en-US", { maximumFractionDigits: digits });
export const num = n;
export const usd = (v: number) => (Math.round(v) < 0 ? "-$" : "$") + n(Math.abs(Math.round(v)));
export const some = (v: number, one: string) => `${n(v)} ${one}${v === 1 ? "" : "s"}`;

export function advice(c: Check, r: Replay): { tone: "bad" | "warn" | "calm"; text: string } {
  const hours = (c.minutes / 60) * (r.terms.orders / r.counts.cases);
  const cost = `${n(hours)} h a quarter`;
  const what = r.own ? "wrong case" : "wrong booking";
  if (c.on && c.wrong) return { tone: "bad", text: `Without it: ${some(c.wrong, what)}, ${usd(c.wrong_value)}` };
  if (c.on && c.needless) return { tone: c.control ? "calm" : "warn", text: `Alone it caught nothing here. Costs ${cost}` };
  if (c.on) return { tone: "calm", text: "Here other checks stop the same ones" };
  if (c.id === "limit") return { tone: "calm", text: "No limit is set. Type one to see what it stops" };
  if (c.wrong) return { tone: "bad", text: `Would stop ${some(c.wrong, what)}, ${usd(c.wrong_value)}` };
  if (c.needless) return { tone: "calm", text: `Would stop ${c.needless} more, all right. Costs ${cost}` };
  return { tone: "calm", text: "Would stop nothing more here" };
}

/** Says what the drop button takes away, before it is pressed. */
export const idle = (dropped: string[]) =>
  `${dropped.map((d) => `"${d}"`).join(" and ")} caught no wrong one here that the other checks missed.`;

/** The buttons under the verdict, the best next step first. */
export function steps({ verdict: { kind }, repair, trimmed, next, period, periods }: Pick<Replay, "verdict" | "repair" | "trimmed" | "next" | "period" | "periods">) {
  const out: ["drop" | "add" | "next" | "memo", string][] = [];
  if (kind === "stop" && repair) out.push(["add", `Switch on: ${repair.name}`]);
  if (kind !== "stop" && trimmed && period === periods[0].id) {
    const k = trimmed.dropped.length;
    out.push(["drop", `Drop ${k === 1 ? "the check" : `the ${k} checks`} that caught nothing`]);
  }
  if ((kind === "untested" || kind === "used") && next) out.push(["next", `Try it on ${next.label}`]);
  if (kind === "confirm" || kind === "go") out.push(["memo", "Read the memo"]);
  return out;
}

export const items = (x: Items) => x.map((i) => `${n(i.qty)} x ${i.sku} at ${i.price.toFixed(2)}`).join(", ");

export type FieldRow = { field: string; order: string; record: string; desk: string; bad: boolean };
export function fields(c: Checked): FieldRow[] {
  const { values: v, quote: q, account: a, desk } = c;
  const failed = (id: string) => c.fails.some((f) => f.id === id);
  const none = "not found";
  const d = desk?.booked;
  const held = desk ? "not booked" : "";
  return [
    { field: "Buyer", order: v.buyer ?? none, record: a ? `${a.name}, account ${a.id}` : "", desk: d ? `account ${d.account}` : held, bad: failed("entity") || failed("twin") },
    { field: "Tax number", order: v.tax_id ?? none, record: a?.tax_id ?? "", desk: "", bad: failed("entity") },
    { field: "Quote", order: v.quote ? v.quote + (v.rev ? ` rev ${v.rev}` : "") : none, record: q ? `${q.id} rev ${q.rev}` : "", desk: "", bad: failed("quote") || !q },
    { field: "Items", order: v.lines.length ? items(v.lines) : none, record: q ? items(q.lines) : "", desk: d ? items(d.lines) : held, bad: failed("match") },
    { field: "Total", order: v.total === null ? none : `${n(v.total, 2)} ${v.currency ?? ""}`, bad: failed("sum"),
      record: q ? `${n(q.lines.reduce((s, x) => s + x.qty * x.price, 0), 2)} ${q.currency}` : "", desk: "" },
    { field: "Start", order: v.start ?? none, record: q?.start ?? "", desk: d ? d.start : held, bad: failed("start") },
    { field: "Payment", order: v.terms === null ? none : `${v.terms} days`, record: q ? `${q.terms} days` : "", desk: d ? `${d.terms} days` : held, bad: failed("terms") },
  ];
}

/** Every place where `raw` stands as a whole word or number: 250 is not in 10,250.00. */
function places(raw: string, text: string, from: number, to: number): number[] {
  const safe = raw.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+");
  const re = new RegExp(`(?<!\\w|\\d[.,])${safe}(?!\\w|[.,]\\d)`, "gi");
  return [...text.slice(from, to).matchAll(re)].map((m) => from + m.index);
}

/** Cuts the order into plain and marked pieces, so the reader sees where each value was taken from. */
export function marked(text: string, kept: Checked["kept"]): { text: string; field: string | null }[] {
  const found: [number, number, string][] = [];
  const free = (at: number, raw: string) => !found.some(([a, b]) => at < b && at + raw.length > a);
  const add = (raw: string | undefined, field: string, pick: (at: number[]) => number | undefined, from = 0, to = text.length) => {
    if (!raw) return;
    const at = pick(places(raw, text, from, to).filter((x) => free(x, raw)));
    if (at !== undefined) found.push([at, at + raw.length, field]);
  };
  const first = (at: number[]) => at[0];
  let from = 0;
  for (const { item, sku, qty, price } of kept.lines) {
    const at = places(item, text, from, text.length)[0];
    if (at === undefined) continue;
    const begin = text.lastIndexOf("\n", at) + 1;
    const end = (text.indexOf("\n", at) + 1 || text.length + 1) - 1;
    const before = (x: number[]) => x.filter((y) => y < at).pop();
    const after = (x: number[]) => x.find((y) => y > at);
    add(qty, "quantity", (x) => (item === sku ? after(x.filter((y) => /[|=]/.test(text.slice(at, y)))) : undefined) ?? before(x), begin, end);
    add(price, "price", after, begin, end);
    from = at + item.length;
  }
  const total = Math.max(0, text.toLowerCase().lastIndexOf("total"));
  add(kept.total, "total", first, places(kept.total ?? "-", text, total, text.length).length ? total : 0);
  for (const f of ["quote", "po_number", "tax_id", "buyer", "start", "terms"]) add(kept[f], f.replace("_", " "), first);
  found.sort((a, b) => a[0] - b[0]);
  const out: { text: string; field: string | null }[] = [];
  let at = 0;
  for (const [a, b, field] of found) {
    if (a > at) out.push({ text: text.slice(at, a), field: null });
    out.push({ text: text.slice(a, b), field });
    at = b;
  }
  if (at < text.length) out.push({ text: text.slice(at), field: null });
  return out;
}

export function longerTerms(text: string): string {
  if (/net\s*\d+/i.test(text)) return text.replace(/(net\s*)\d+/i, "$190");
  if (/\d+( days)/i.test(text)) return text.replace(/\d+( days)/i, "90$1");
  return `${text.trimEnd()}\nPayment terms: Net 90\n`;
}

const KEY = "order-agent-sign-off";
export function load(): State {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s && typeof s === "object" ? { ...FRESH, ...s, opened: s.opened ?? {}, money: s.money ?? {}, readings: s.readings ?? {} } : FRESH;
  } catch {
    return FRESH;
  }
}
export function save(s: State) {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    /* a full or blocked store only means the settings are gone after a reload */
  }
}
