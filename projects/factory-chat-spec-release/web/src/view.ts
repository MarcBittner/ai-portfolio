import type { Decision, Evaluation, Item, Message, Reply, Row, Seen, Side } from "./types";

export type Work = { tab: string; items: Item[]; open: number };

/** The row to look at first: the picked one, the first that blocks, the one a half-read message is about, or one the ERP has wrong. */
export function focus(ev: Evaluation, picked: string | null): Row | undefined {
  return ev.rows.find((r) => r.field === picked) ?? ev.rows.find((r) => r.blocks)
    ?? ev.rows.find((r) => r.factory && ev.to_read?.some((x) => x.msg === r.factory?.msg))
    ?? ev.rows.find((r) => ev.changes.some((c) => c.field === r.field && c.field !== "version")) ?? ev.rows[0];
}

type Next = "send" | "send_c" | "decide" | "read" | "release" | "sheet";
/** The one thing to do now, and the part of the page where it is done. */
export function nextStep(ev: Evaluation): { key: `n_${Next}`; to: "evidence" | "draft" | "release" } {
  if (ev.blockers.length === 0) return ev.state === "released" ? { key: "n_sheet", to: "release" } : { key: "n_release", to: "release" };
  const first = ev.rows.find((r) => r.blocks);
  if (!first || first.status === "check") return { key: "n_read", to: "evidence" };
  if (first.status === "over") return { key: "n_decide", to: "evidence" };
  return { key: first.ask === "client" ? "n_send_c" : "n_send", to: "draft" };
}

const KEPT = 20;
/** Keeps what the item looked like, so that a wrong reply or decision can be taken back. */
const step = (item: Item, more: Partial<Item>): Item => ({
  ...item, ...more, past: [...(item.past ?? []).slice(1 - KEPT), { messages: item.messages, decisions: item.decisions, used: item.used }],
});

export function undo(item: Item): Item {
  const last = item.past?.[item.past.length - 1];
  return last ? { ...item, ...last, used: last.used, past: item.past!.slice(0, -1) } : item;
}

/** A new decision replaces the earlier one on the same subject. */
export function decide(item: Item, d: Decision): Item {
  const subject = (x: Decision) =>
    x.kind + ("field" in x ? x.field : "claim" in x ? x.claim : x.msg);
  return step(item, { decisions: [...item.decisions.filter((x) => subject(x) !== subject(d)), d] });
}

export function addMessage(item: Item, m: Omit<Message, "id">): Item {
  const n = 1 + Math.max(0, ...item.messages.map((x) => Number(x.id.slice(1)) || 0));
  return step(item, { messages: [...item.messages, { ...m, id: `m${n}` }] });
}

export function nextReply(item: Item, side: "client" | "factory"): Reply | undefined {
  return item.replies?.[side][item.used?.[side] ?? 0];
}

export function addSample(item: Item, side: "client" | "factory"): Item {
  const r = nextReply(item, side);
  if (!r) return item;
  const used = { factory: 0, client: 0, ...item.used };
  return { ...addMessage(item, { ...r }), used: { ...used, [side]: used[side] + 1 } };
}

/** The message cut around the words a value was read from. */
export function around(text: string, seen: Pick<Seen, "start" | "end">): [string, string, string] {
  const { start, end } = seen;
  if (start === undefined || end === undefined || start < 0 || end > text.length || start >= end) return [text, "", ""];
  return [text.slice(0, start), text.slice(start, end), text.slice(end)];
}

export const isSide = (s: string): s is Side => s === "client" || s === "factory" || s === "us";

export function restore(raw: string | null): Work | null {
  try {
    const w = JSON.parse(raw ?? "null");
    if (!(w && typeof w.tab === "string" && Array.isArray(w.items) && w.items.length && w.items[w.open]?.messages)) return null;
    // A reload cuts off a model that was still reading.
    for (const i of w.items as Item[]) for (const m of i.messages) if (m.trBy === "wait") delete m.trBy;
    return w;
  } catch {
    return null;
  }
}

/** Quantity must be given; the two limits may stay empty. */
export function usable(key: "qty" | "max_price" | "max_lead", value: string): boolean {
  if (value.trim() === "") return key !== "qty";
  const n = Number(value);
  return n > 0 && n <= (key === "max_lead" ? 1000 : 1e7) && (key === "max_price" || Number.isInteger(n));
}
