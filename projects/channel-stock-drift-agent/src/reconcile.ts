import { CHANNELS, ChannelId, LABEL, World, masterQty, truthQty } from "./sim";

export type Kind = "missed_order" | "double_applied" | "oversold" | "stale_push" | "manual_edit" | "pack_size_mapping" | "unexplained";
export type NoteCause = "manual_edit" | "pack_size_mapping" | "unknown";
export interface NoteVerdict { cause: NoteCause; by: "rule" | "model" | "none"; tier?: string; label?: string; error?: string }

export type Repair =
  | { op: "ingest_order"; orderId: string }
  | { op: "reverse_event"; eventId: string }
  | { op: "repush"; channel: ChannelId; sku: string };

export interface Finding {
  id: string; kind: Kind; sku: string; channel?: ChannelId;
  title: string; facts: Record<string, number | string>; evidence: string[]; repairs: Repair[];
  escalate: boolean;
}

export const ESCALATE: Kind[] = ["oversold", "pack_size_mapping", "unexplained"];
export const noteKey = (ch: ChannelId, sku: string) => `${ch}:${sku}`;

const RULES: [RegExp, NoteCause][] = [
  [/\b(bundle|pack of|case of|multipack|x ?\d+ pack)\b/i, "pack_size_mapping"],
  [/\b(manually|manual|edited|override|overrode|adjusted by)\b/i, "manual_edit"],
];

export function classifyNote(text: string): NoteVerdict {
  for (const [re, cause] of RULES) if (re.test(text)) return { cause, by: "rule" };
  return { cause: "unknown", by: "none" };
}

export function describeRepair(r: Repair): string {
  if (r.op === "ingest_order") return `record order ${r.orderId} in the master ledger`;
  if (r.op === "reverse_event") return `reverse duplicate event ${r.eventId}`;
  return `set ${LABEL[r.channel]} to the true count for ${r.sku}`;
}

export function reconcile(w: World, verdicts: Map<string, NoteVerdict>): Finding[] {
  const sc = w.scenario;
  const out: Finding[] = [];
  for (const sku of Object.keys(sc.initial)) {
    const truth = truthQty(sc, sku);
    const master = masterQty(w, sku);
    const target = Math.max(0, truth);
    const folded = new Set<ChannelId>();
    const repushes = (): Repair[] => CHANNELS.filter((c) => w.channelQty[c][sku] === Math.max(0, master) && w.channelQty[c][sku] !== target).map((channel) => {
      folded.add(channel);
      return { op: "repush" as const, channel, sku };
    });

    if (master > truth) {
      const ledgerIds = new Set(w.ledger.map((e) => e.orderId));
      const missing = sc.orders.filter((o) => o.sku === sku && !ledgerIds.has(o.id));
      const short = missing.reduce((a, o) => a + o.qty, 0);
      const explained = short === master - truth;
      out.push({
        id: `missed_order:${sku}`, kind: explained ? "missed_order" : "unexplained", sku,
        title: explained ? "Order never reached the master ledger" : "Master ledger is too high and no missing order explains it",
        facts: { sku, master, true_count: truth, difference: master - truth },
        evidence: missing.map((o) => `${LABEL[o.channel]} order ${o.id} (${o.qty} x ${sku}) is on the channel but has no ledger entry`),
        repairs: explained ? [...missing.map((o) => ({ op: "ingest_order" as const, orderId: o.id })), ...repushes()] : [],
        escalate: !explained,
      });
    } else if (master < truth) {
      const byOrder = new Map<string, typeof w.ledger>();
      for (const e of w.ledger.filter((x) => x.sku === sku)) byOrder.set(e.orderId, [...(byOrder.get(e.orderId) ?? []), e]);
      const dups = [...byOrder.values()].filter((l) => l.length > 1).flatMap((l) => l.slice(1));
      const extra = dups.reduce((a, e) => a + e.qty, 0);
      const explained = extra === truth - master;
      out.push({
        id: `double_applied:${sku}`, kind: explained ? "double_applied" : "unexplained", sku,
        title: explained ? "One order was counted twice" : "Master ledger is too low and no duplicate explains it",
        facts: { sku, master, true_count: truth, difference: truth - master },
        evidence: dups.map((e) => `order ${e.orderId} is in the ledger twice (event ${e.eventId} repeats it)`),
        repairs: explained ? [...dups.map((e) => ({ op: "reverse_event" as const, eventId: e.eventId })), ...repushes()] : [],
        escalate: !explained,
      });
    } else if (truth < 0) {
      const sold = sc.orders.filter((o) => o.sku === sku);
      out.push({
        id: `oversold:${sku}`, kind: "oversold", sku, title: "More units sold than were in stock",
        facts: { sku, in_stock: sc.initial[sku], sold: sold.reduce((a, o) => a + o.qty, 0), short_by: -truth },
        evidence: sold.map((o) => `${LABEL[o.channel]} order ${o.id}: ${o.qty} x ${sku} at t=${o.t}s`),
        repairs: [], escalate: true,
      });
    }

    for (const ch of CHANNELS) {
      if (folded.has(ch) || w.channelQty[ch][sku] === target) continue;
      const shown = w.channelQty[ch][sku];
      const base = { sku, channel: ch, facts: { sku, channel: LABEL[ch], shown, true_count: target } as Finding["facts"] };
      const note = w.notes.find((n) => n.channel === ch && n.sku === sku);
      const failed = w.attempts.filter((a) => a.channel === ch && a.sku === sku && a.status === "429");
      const lastPushOk = [...w.attempts].reverse().find((a) => a.channel === ch && a.sku === sku)?.status === "ok";
      const repush: Repair = { op: "repush", channel: ch, sku };
      if (note) {
        const v = verdicts.get(noteKey(ch, sku)) ?? { cause: "unknown" as const, by: "none" as const };
        const ev = [`${LABEL[ch]} activity log: "${note.text}"`];
        if (v.cause === "manual_edit") out.push({ ...base, id: `manual_edit:${sku}:${ch}`, kind: "manual_edit", title: "Count was edited by hand on the channel", evidence: ev, repairs: [repush], escalate: false });
        else if (v.cause === "pack_size_mapping") out.push({ ...base, id: `pack_size_mapping:${sku}:${ch}`, kind: "pack_size_mapping", title: "Channel counts packs, the ledger counts units", evidence: ev, repairs: [], escalate: true });
        else out.push({ ...base, id: `unexplained:${sku}:${ch}`, kind: "unexplained", title: "Channel count differs and the note does not say why", evidence: ev, repairs: [], escalate: true });
      } else if (failed.length && !lastPushOk) {
        out.push({ ...base, id: `stale_push:${sku}:${ch}`, kind: "stale_push", title: "Update never landed: the channel kept rejecting it",
          facts: { ...base.facts, rejected_attempts: failed.length },
          evidence: [`${failed.length} calls to ${LABEL[ch]} for ${sku} were refused (HTTP 429) and the retry budget ran out; the channel still shows the older count`],
          repairs: [repush], escalate: false });
      } else {
        out.push({ ...base, id: `unexplained:${sku}:${ch}`, kind: "unexplained", title: "Channel count differs with no failed call and no note",
          evidence: [`every update to ${LABEL[ch]} for ${sku} succeeded and nothing in its activity log explains the difference`], repairs: [], escalate: true });
      }
    }
  }
  return out;
}
