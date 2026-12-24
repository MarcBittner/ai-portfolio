import type { Decision, Evaluation, Item, Message, Reply, Row, Seen, Side } from "./types";

export type Work = { tab: string; items: Item[]; open: number };

/** The row to look at first: the picked one, else the first that blocks, else the first the ERP has wrong. */
export function focus(ev: Evaluation, picked: string | null): Row | undefined {
  return ev.rows.find((r) => r.field === picked) ?? ev.rows.find((r) => r.blocks)
    ?? ev.rows.find((r) => ev.changes.some((c) => c.field === r.field && c.field !== "version")) ?? ev.rows[0];
}

/** A new decision replaces the earlier one on the same subject. */
export function decide(item: Item, d: Decision): Item {
  const subject = (x: Decision) =>
    x.kind + ("field" in x ? x.field : "claim" in x ? x.claim : x.msg);
  return { ...item, decisions: [...item.decisions.filter((x) => subject(x) !== subject(d)), d] };
}

export function addMessage(item: Item, m: Omit<Message, "id">): Item {
  const n = 1 + Math.max(0, ...item.messages.map((x) => Number(x.id.slice(1)) || 0));
  return { ...item, messages: [...item.messages, { ...m, id: `m${n}` }] };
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
    return w && typeof w.tab === "string" && Array.isArray(w.items) && w.items.length && w.items[w.open]?.messages ? w : null;
  } catch {
    return null;
  }
}
