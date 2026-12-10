import { apply, type Chat, propose, type Proposal } from "./agent.ts";
import { type Alert, detect } from "./detect.ts";
import { type Charger, END_MIN, seedChargers, SITES, siteDrawKw, step, STEP_MIN } from "./fleet.ts";

export interface AuditEntry {
  atMin: number;
  alertId: string;
  decision: "approved" | "rejected";
  action: string;
  source: string;
  ocpp: string[];
}

export class Depot {
  clock = -STEP_MIN;
  chargers: Charger[] = seedChargers();
  proposals = new Map<string, Proposal>();
  audit: AuditEntry[] = [];

  constructor() {
    this.clock = step(this.chargers, this.clock);
  }

  tick(minutes: number): number {
    const n = Math.max(1, Math.min(24, Math.round(minutes / STEP_MIN)));
    for (let i = 0; i < n && this.clock < END_MIN; i++) this.clock = step(this.chargers, this.clock);
    return this.clock;
  }

  alerts(): Alert[] {
    return detect(this.chargers, this.clock);
  }

  sites() {
    return SITES.map((s) => {
      const cs = this.chargers.filter((c) => c.site === s.id);
      return { ...s, drawKw: siteDrawKw(s, this.chargers), chargers: cs };
    });
  }

  async propose(alertId: string, chat: Chat, visitor: string): Promise<Proposal> {
    const a = this.alerts().find((x) => x.id === alertId);
    if (!a) throw new Error("that alert is no longer open");
    const p = await propose(a, this.chargers, this.clock, chat, visitor);
    this.proposals.set(alertId, p);
    return p;
  }

  decide(alertId: string, approve: boolean): AuditEntry {
    const p = this.proposals.get(alertId);
    if (!p) throw new Error("ask the agent for a proposal first");
    const a = this.alerts().find((x) => x.id === alertId);
    if (!a) throw new Error("that alert is no longer open");
    if (approve) apply(p, a, this.chargers, this.clock);
    this.proposals.delete(alertId);
    const e: AuditEntry = { atMin: this.clock, alertId, decision: approve ? "approved" : "rejected", action: p.action + (p.target ? ` -> ${p.target}` : ""), source: p.source, ocpp: approve ? p.ocpp : [] };
    this.audit.unshift(e);
    this.audit.length = Math.min(this.audit.length, 50);
    return e;
  }
}

const depots = new Map<string, Depot>();

export function depotFor(visitor: string): Depot {
  let d = depots.get(visitor);
  if (!d) {
    if (depots.size >= 300) depots.delete(depots.keys().next().value!);
    d = new Depot();
    depots.set(visitor, d);
  }
  return d;
}

export function resetDepot(visitor: string): Depot {
  depots.delete(visitor);
  return depotFor(visitor);
}
