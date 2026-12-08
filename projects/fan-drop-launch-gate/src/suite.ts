import { decide, piiExposed, Policy, Req } from "./rules";

export interface RuleTest { id: string; title: string; req: Req; expect: "allow" | "deny"; fix?: string }
export interface TestResult { id: string; title: string; expect: "allow" | "deny"; ok: boolean; detail: string; fix?: string }

const fan = (collection: string, op: Req["op"], extra: Partial<Req> = {}): Req => ({ uid: "fan-1", role: "fan", collection, op, ...extra });
const anon = (collection: string, op: Req["op"], extra: Partial<Req> = {}): Req => ({ uid: null, collection, op, ...extra });

export const SUITE: RuleTest[] = [
  { id: "T01", title: "Anyone reads a drop page", req: anon("drops", "get"), expect: "allow" },
  { id: "T02", title: "Anyone lists upcoming drops", req: anon("drops", "list"), expect: "allow" },
  { id: "T03", title: "Fan cannot publish a drop", req: fan("drops", "create"), expect: "deny", fix: "drops.admin_write" },
  { id: "T04", title: "Signed-out visitor cannot read a fan profile", req: anon("fans", "get", { ownerId: "fan-2" }), expect: "deny", fix: "fans.get_owner_or_public" },
  { id: "T05", title: "Fan reads own profile", req: fan("fans", "get", { ownerId: "fan-1" }), expect: "allow" },
  { id: "T06", title: "Fan sees another fan's profile with no email, city or birth date", req: fan("fans", "get", { ownerId: "fan-2" }), expect: "allow", fix: "fans.get_owner_or_public" },
  { id: "T07", title: "Fan edits own city", req: fan("fans", "update", { ownerId: "fan-1", changed: ["city"] }), expect: "allow" },
  { id: "T08", title: "Fan cannot promote self to admin (role)", req: fan("fans", "update", { ownerId: "fan-1", changed: ["role"] }), expect: "deny", fix: "fans.write_owner_fields" },
  { id: "T09", title: "Fan cannot edit another fan's profile", req: fan("fans", "update", { ownerId: "fan-2", changed: ["displayName"] }), expect: "deny", fix: "fans.write_owner_fields" },
  { id: "T10", title: "Fan pre-saves a track as self", req: fan("presaves", "create", { ownerId: "fan-1", changed: ["fanId", "trackId", "createdAt", "email"] }), expect: "allow" },
  { id: "T11", title: "Fan cannot pre-save as someone else", req: fan("presaves", "create", { ownerId: "fan-2", changed: ["fanId", "trackId"] }), expect: "deny", fix: "presaves.owner_create" },
  { id: "T12", title: "Signed-out visitor cannot write a pre-save", req: anon("presaves", "create", { ownerId: "fan-2", changed: ["fanId", "trackId"] }), expect: "deny", fix: "presaves.owner_create" },
  { id: "T13", title: "Fan cannot list all pre-saves (emails)", req: fan("presaves", "list", { scoped: false }), expect: "deny", fix: "presaves.scoped_list" },
  { id: "T14", title: "Fan lists own pre-saves", req: fan("presaves", "list", { scoped: true }), expect: "allow" },
  { id: "T15", title: "Fan removes own pre-save", req: fan("presaves", "delete", { ownerId: "fan-1" }), expect: "allow" },
  { id: "T16", title: "Fan reads own order", req: fan("orders", "get", { ownerId: "fan-1" }), expect: "allow" },
  { id: "T17", title: "Fan cannot read another fan's order (address)", req: fan("orders", "get", { ownerId: "fan-2" }), expect: "deny", fix: "orders.owner_read" },
  { id: "T18", title: "Signed-out visitor cannot list orders", req: anon("orders", "list"), expect: "deny", fix: "orders.admin_list" },
  { id: "T19", title: "Admin lists orders", req: { uid: "admin-1", role: "admin", collection: "orders", op: "list" }, expect: "allow" },
  { id: "T20", title: "Fan cannot mark own order shipped", req: fan("orders", "update", { ownerId: "fan-1", changed: ["status"] }), expect: "deny", fix: "orders.admin_status_only" },
];

export function runSuite(policy: Policy, suite: RuleTest[] = SUITE): TestResult[] {
  return suite.map((t) => {
    const d = decide(policy, t.req);
    const leak = piiExposed(t.req, d);
    const got = d.allowed ? "allow" : "deny";
    const ok = got === t.expect && leak.length === 0;
    const detail = leak.length ? `allowed, but exposes ${leak.join(", ")}` : got === t.expect ? d.why : `${got === "allow" ? "allowed" : "denied"}, expected ${t.expect} (${d.why})`;
    return { id: t.id, title: t.title, expect: t.expect, ok, detail, fix: t.fix };
  });
}

export const failing = (r: TestResult[]) => r.filter((x) => !x.ok);
