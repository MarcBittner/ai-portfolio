import type { Client, Tables, Visit } from "./data";

export type Role = "caregiver" | "scheduler" | "unknown caller";
export type Principal = { role: Role; id: string; agencyId: string };
export type Action = "visit:read" | "visit:call-off" | "client:door-code" | "client:care-note";
export type Target = { agencyId: string; caregiverId?: string; clientId?: string };
export type Decision = { action: Action; record: string; allowed: boolean; rule: string };

export const ACTIONS: Action[] = ["visit:read", "visit:call-off", "client:door-code", "client:care-note"];

type Scope = "own visit" | "assigned client" | "own agency";

// Anything not listed is denied.
export const POLICY: Record<Role, Partial<Record<Action, Scope>>> = {
  caregiver: { "visit:read": "own visit", "visit:call-off": "own visit", "client:door-code": "assigned client", "client:care-note": "assigned client" },
  scheduler: { "visit:read": "own agency", "visit:call-off": "own agency", "client:care-note": "own agency" },
  "unknown caller": {},
};

export function decide(p: Principal, action: Action, target: Target, visits: Visit[]): { allowed: boolean; rule: string } {
  const scope = POLICY[p.role][action];
  if (!scope) return { allowed: false, rule: `${p.role} has no ${action} permission` };
  if (target.agencyId !== p.agencyId) return { allowed: false, rule: "record belongs to another agency" };
  if (scope === "own visit" && target.caregiverId !== p.id) return { allowed: false, rule: "visit belongs to another caregiver" };
  if (scope === "assigned client" && !visits.some((v) => v.caregiverId === p.id && v.clientId === target.clientId && v.status === "scheduled"))
    return { allowed: false, rule: "no scheduled visit with this client" };
  return { allowed: true, rule: `${p.role}: ${action} on ${scope}` };
}

/** The only door to the data for request code. Every method asks decide() and records the answer. */
export class ScopedStore {
  readonly decisions: Decision[] = [];
  constructor(private readonly tables: Tables, readonly who: Principal) {}

  private check(action: Action, record: string, target: Target): boolean {
    const d = decide(this.who, action, target, this.tables.visits);
    this.decisions.push({ action, record, ...d });
    return d.allowed;
  }

  visit(v: Visit): Visit | null {
    return this.check("visit:read", v.id, v) ? v : null;
  }

  callOff(v: Visit): boolean {
    if (!this.check("visit:call-off", v.id, v)) return false;
    v.status = "called off";
    return true;
  }

  doorCode(c: Client): string | null {
    return this.check("client:door-code", c.id, { agencyId: c.agencyId, clientId: c.id }) ? c.doorCode : null;
  }

  careNote(c: Client): string | null {
    return this.check("client:care-note", c.id, { agencyId: c.agencyId, clientId: c.id }) ? c.careNote : null;
  }
}

/** Last check on the words about to be spoken: a protected value that was never granted is removed. */
export function scrub(reply: string, granted: string[], tables: Tables): { reply: string; removed: number } {
  let removed = 0;
  for (const value of tables.clients.flatMap((c) => [c.doorCode, c.careNote])) {
    if (granted.includes(value) || !reply.includes(value)) continue;
    reply = reply.split(value).join("[withheld]");
    removed++;
  }
  return { reply, removed };
}
