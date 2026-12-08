import { Ask, Explanation, classifyWithModel, explain } from "./explain";
import { Finding, NoteVerdict, classifyNote, describeRepair, noteKey, reconcile, Repair } from "./reconcile";
import { CHANNELS, LABEL, LedgerEntry, World, masterQty, push, run, truthQty } from "./sim";
import { scenarios } from "./scenarios";

export interface Row { sku: string; true_count: number; master: number; channels: Record<string, { qty: number; ok: boolean }> }
export interface FindingView extends Omit<Finding, "repairs"> {
  repairs: string[]; status: "open" | "approved" | "rejected" | "resolved";
  explanation?: Explanation; noteVerdict?: NoteVerdict;
}

export class Pipeline {
  touched = Date.now();
  world?: World;
  verdicts = new Map<string, NoteVerdict>();
  decided = new Map<string, "approved" | "rejected">();
  closed: Finding[] = [];
  explanations = new Map<string, Explanation>();
  audit: { at: string; action: string; detail: string }[] = [];

  private log(action: string, detail: string) {
    this.audit.unshift({ at: new Date().toISOString().slice(11, 19), action, detail });
    this.audit = this.audit.slice(0, 40);
  }

  async load(id: string, ask?: Ask) {
    const sc = scenarios().find((s) => s.id === id);
    if (!sc) throw new Error("unknown scenario");
    this.world = run(sc);
    this.decided.clear(); this.closed = []; this.explanations.clear(); this.verdicts.clear();
    for (const n of this.world.notes) {
      let v = classifyNote(n.text);
      if (v.cause === "unknown" && ask) v = await classifyWithModel(n.text, ask);
      this.verdicts.set(noteKey(n.channel, n.sku), v);
    }
    this.log("scenario", `${sc.title}: ${sc.orders.length} orders, ${this.world.attempts.filter((a) => a.status === "429").length} refused calls`);
    this.log("reconcile", `${reconcile(this.world, this.verdicts).length} findings`);
  }

  findings(): Finding[] { return this.world ? reconcile(this.world, this.verdicts) : []; }

  async explainFinding(id: string, ask?: Ask): Promise<Explanation> {
    const f = this.findings().find((x) => x.id === id) ?? this.closed.find((x) => x.id === id);
    if (!f) throw new Error("unknown finding");
    const e = await explain(f, ask);
    this.explanations.set(id, e);
    return e;
  }

  private apply(w: World, r: Repair) {
    if (r.op === "ingest_order") {
      const ord = w.scenario.orders.find((x) => x.id === r.orderId)!;
      const e: LedgerEntry = { eventId: `repair-${ord.id}`, orderId: ord.id, sku: ord.sku, qty: ord.qty, t: w.clock, source: "repair" };
      w.ledger.push(e);
    } else if (r.op === "reverse_event") {
      w.ledger = w.ledger.filter((e) => e.eventId !== r.eventId);
    } else {
      const target = Math.max(0, truthQty(w.scenario, r.sku));
      const rest = w.scenario.outages.filter((o) => o.channel === r.channel);
      w.clock = Math.max(w.clock, ...rest.map((o) => o.to)) + 1;
      push(w, r.channel, r.sku, target, w.clock);
    }
  }

  decide(id: string, approve: boolean) {
    const w = this.world;
    const f = this.findings().find((x) => x.id === id);
    if (!w || !f) throw new Error("finding is not open");
    if (!approve) { this.decided.set(id, "rejected"); this.log("rejected", f.title + " " + f.sku); return this.snapshot(); }
    if (f.escalate) throw new Error("this finding needs a person; there is nothing to apply");
    for (const r of f.repairs) { this.apply(w, r); this.log("applied", describeRepair(r)); }
    const left = this.findings().find((x) => x.id === id);
    if (left) throw new Error("repair did not clear the drift");
    this.decided.set(id, "approved");
    this.closed.push(f);
    return this.snapshot();
  }

  grid(): Row[] {
    const w = this.world;
    if (!w) return [];
    return Object.keys(w.scenario.initial).map((sku) => {
      const t = Math.max(0, truthQty(w.scenario, sku));
      return {
        sku, true_count: truthQty(w.scenario, sku), master: masterQty(w, sku),
        channels: Object.fromEntries(CHANNELS.map((c) => [c, { qty: w.channelQty[c][sku], ok: w.channelQty[c][sku] === t }])),
      };
    });
  }

  snapshot() {
    const w = this.world;
    const view = (f: Finding, status: FindingView["status"]): FindingView => ({
      ...f, repairs: f.repairs.map(describeRepair), status,
      explanation: this.explanations.get(f.id),
      noteVerdict: f.channel ? this.verdicts.get(noteKey(f.channel, f.sku)) : undefined,
    });
    const open = this.findings().map((f) => view(f, this.decided.get(f.id) === "rejected" ? "rejected" : "open"));
    return {
      scenario: w ? { id: w.scenario.id, title: w.scenario.title, story: w.scenario.story } : null,
      channels: CHANNELS.map((c) => ({ id: c, label: LABEL[c] })),
      grid: this.grid(),
      findings: [...open, ...this.closed.map((f) => view(f, "resolved"))],
      refused: w ? w.attempts.filter((a) => a.status === "429").slice(0, 12) : [],
      audit: this.audit,
      drift: this.grid().reduce((a, r) => a + Object.values(r.channels).filter((c) => !c.ok).length + (r.master !== r.true_count ? 1 : 0), 0),
    };
  }
}
