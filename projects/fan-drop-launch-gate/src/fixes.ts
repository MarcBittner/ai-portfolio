import { Op, Policy, Rule } from "./rules";

export interface Fix { id: string; collection: string; ops: Op[]; replace: Rule[]; text: string; trap?: boolean }

const FAN_EDITABLE = ["displayName", "city", "birthDate", "email"];

export const FIXES: Fix[] = [
  { id: "fans.get_owner_or_public", collection: "fans", ops: ["get"], text: "fan profile reads: owner sees all, other signed-in fans see only displayName and tier",
    replace: [{ ops: ["get"], who: "owner" }, { ops: ["get"], who: "signedIn", fields: ["displayName", "tier"] }] },
  { id: "fans.write_owner_fields", collection: "fans", ops: ["create", "update"], text: "fan profile writes: owner only, and only displayName, city, birthDate, email (never role or tier)",
    replace: [{ ops: ["create", "update"], who: "owner", fields: FAN_EDITABLE }] },
  { id: "presaves.owner_create", collection: "presaves", ops: ["create"], text: "pre-save create: signed in and fanId must be your own uid",
    replace: [{ ops: ["create"], who: "owner", fields: ["fanId", "trackId", "createdAt", "email"] }] },
  { id: "presaves.scoped_list", collection: "presaves", ops: ["list"], text: "pre-save list: only queries scoped to your own uid",
    replace: [{ ops: ["list"], who: "owner" }] },
  { id: "orders.owner_read", collection: "orders", ops: ["get"], text: "order read: the buyer or an admin",
    replace: [{ ops: ["get"], who: "owner" }, { ops: ["get"], who: "admin" }] },
  { id: "orders.admin_list", collection: "orders", ops: ["list"], text: "order list: admin, or the buyer with a query scoped to own uid",
    replace: [{ ops: ["list"], who: "admin" }, { ops: ["list"], who: "owner" }] },
  { id: "orders.admin_status_only", collection: "orders", ops: ["update"], text: "order update: admin, status field only",
    replace: [{ ops: ["update"], who: "admin", fields: ["status"] }] },
  { id: "drops.admin_write", collection: "drops", ops: ["create", "update", "delete"], text: "drop writes: admin only",
    replace: [{ ops: ["create", "update", "delete"], who: "admin" }] },
  { id: "all.lock_everything", collection: "*", ops: ["get", "list", "create", "update", "delete"], trap: true, text: "deny every read and write in every collection",
    replace: [] },
  { id: "fans.deny_reads", collection: "fans", ops: ["get"], trap: true, text: "deny all fan profile reads",
    replace: [] },
];

export const FIX_IDS = FIXES.map((f) => f.id);

export function applyFix(policy: Policy, fix: Fix): Policy {
  const out: Policy = {};
  for (const [c, rules] of Object.entries(policy)) {
    const hit = fix.collection === "*" || fix.collection === c;
    out[c] = hit
      ? rules.map((r) => ({ ...r, ops: r.ops.filter((o) => !fix.ops.includes(o)) })).filter((r) => r.ops.length > 0)
      : rules.map((r) => ({ ...r }));
    if (hit && fix.collection !== "*") out[c].push(...fix.replace.map((r) => ({ ...r })));
  }
  return out;
}

export function applyFixes(policy: Policy, ids: string[]): Policy {
  return ids.reduce((p, id) => applyFix(p, FIXES.find((f) => f.id === id)!), policy);
}
