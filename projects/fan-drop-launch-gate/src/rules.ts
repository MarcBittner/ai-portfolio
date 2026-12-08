export type Op = "get" | "list" | "create" | "update" | "delete";
export type Who = "anyone" | "signedIn" | "owner" | "admin";
export interface Rule { ops: Op[]; who: Who; fields?: string[] }
export type Policy = Record<string, Rule[]>;

export const SCHEMA: Record<string, Record<string, { pii: boolean }>> = {
  fans: { displayName: { pii: false }, tier: { pii: false }, role: { pii: false }, email: { pii: true }, city: { pii: true }, birthDate: { pii: true } },
  presaves: { fanId: { pii: false }, trackId: { pii: false }, createdAt: { pii: false }, email: { pii: true } },
  orders: { fanId: { pii: false }, items: { pii: false }, total: { pii: false }, status: { pii: false }, shippingAddress: { pii: true } },
  drops: { title: { pii: false }, artist: { pii: false }, startsAt: { pii: false } },
};

export interface Req {
  uid: string | null;
  role?: "fan" | "admin";
  collection: string;
  op: Op;
  ownerId?: string;
  changed?: string[];
  scoped?: boolean;
}
export interface Decision { allowed: boolean; why: string; exposed: string[] }

const isRead = (op: Op) => op === "get" || op === "list";

function whoPasses(r: Rule, q: Req): boolean {
  if (r.who === "anyone") return true;
  if (q.uid === null) return false;
  if (r.who === "signedIn") return true;
  if (r.who === "admin") return q.role === "admin";
  if (q.op === "list") return q.scoped === true;
  return q.uid === q.ownerId;
}

export function decide(policy: Policy, q: Req): Decision {
  const fields = Object.keys(SCHEMA[q.collection] ?? {});
  const exposed = new Set<string>();
  let allowed = false;
  let why = "no rule allows this";
  for (const r of policy[q.collection] ?? []) {
    if (!r.ops.includes(q.op) || !whoPasses(r, q)) continue;
    if (!isRead(q.op) && r.fields && !(q.changed ?? []).every((f) => r.fields!.includes(f))) {
      why = `rule only allows writing ${r.fields.join(", ")}`;
      continue;
    }
    allowed = true;
    why = `allowed for ${r.who}`;
    for (const f of isRead(q.op) ? r.fields ?? fields : []) exposed.add(f);
  }
  return { allowed, why, exposed: [...exposed] };
}

export function piiExposed(q: Req, d: Decision): string[] {
  if (!d.allowed || !isRead(q.op) || q.role === "admin") return [];
  if (q.uid !== null && (q.uid === q.ownerId || (q.op === "list" && q.scoped))) return [];
  return d.exposed.filter((f) => SCHEMA[q.collection]?.[f]?.pii);
}
