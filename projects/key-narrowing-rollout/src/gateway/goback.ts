import type pg from "pg";
import { inTransaction } from "../db.ts";
import { writeAudit } from "../platform/pgstore.ts";
import { allowed, type Pair } from "../grants.ts";
import type { CallRecord, Credential } from "./handle.ts";

/** A key that never did one of these does not get everything back because somebody tries it once: that is how a thief would open it. */
export const NEVER_REOPENS = ["environment.delete", "routing.write", "member.invite", "key.create", "key.revoke", "audit.export"];

export interface Refusal { pair: Pair; path?: readonly (string | number)[]; line?: number }
export type Outcome = "went back" | "kept narrow" | "nothing to do";

/** Called by the gateway that refused, in the same moment, without control. Two at once: the second finds the state already changed. */
export async function goBack(pool: pg.Pool, who: Credential, gateway: string, record: CallRecord, refusals: Refusal[], refusedAt: number): Promise<Outcome> {
  if (who.state !== "narrowed") return "nothing to do";
  // A token that was asked for with less than the key holds is refused by its own choice, not by the narrowing.
  refusals = refusals.filter((r) => !allowed(who.held ?? [], ...r.pair));
  if (!refusals.length) return "nothing to do";
  return inTransaction(pool, async (c) => {
    const could: Refusal[] = [], blocked: Refusal[] = [];
    for (const r of refusals) {
      const [action, resource] = r.pair, [graph, environment, part] = resource.split("/");
      const there = resource === "org" || action === "environment.create"
        || (await c.query("select 1 from environment e where org = $1 and graph = $2 and name = $3 and ($4::text is null or exists (select 1 from part p where p.org = e.org and p.graph = e.graph and p.environment = e.name and p.name = $4))",
          [who.org, graph, environment, part ?? null])).rowCount! > 0;
      // The old key could not do it either: nothing broke because of the narrowing.
      if (!there) continue;
      const did = !NEVER_REOPENS.includes(action) || (await c.query(
        "select 1 from usage_hourly u join call_shape s on s.org = u.org and s.id = u.shape where u.org = $1 and u.key = $2 and s.pairs @> jsonb_build_array(jsonb_build_array($3::text)) limit 1",
        [who.org, who.keyName, action])).rowCount! > 0;
      (did ? could : blocked).push(r);
    }
    const detail = { gateway, operation: record.shape.operation, document: record.shape.document, refusals, refusedAt };
    if (!could.length || blocked.length) {
      if (blocked.length) await c.query("insert into event (org, key, kind, detail) values ($1,$2,'suspicious',$3)", [who.org, who.keyName, detail]);
      return blocked.length ? "kept narrow" : "nothing to do";
    }
    const { rows: [k] } = await c.query(`update api_key set state = 'went back', epoch = epoch + 1, changed_at = now()
      where id = $1 and state = 'narrowed' and epoch = $2 and revoked_at is null returning epoch`, [who.keyId, who.epoch]);
    if (!k) return "nothing to do";
    const touched = record.shape.pairs.filter(([, r]) => r.split("/").length === 3).map(([, r]) => r);
    const { rows: parts } = await c.query(`select graph || '/' || environment || '/' || name as resource, version, extract(epoch from changed_at) * 1000 as changed_at
      from part where org = $1 and graph || '/' || environment || '/' || name = any($2)`, [who.org, touched]);
    await c.query("update rollout set watch_from = now(), watched_ms = 0 where org = $1 and key = $2", [who.org, who.keyName]);
    await writeAudit(c, who.org, { at: refusedAt, action: "key.went_back", resourceType: "key", resourceId: who.keyId, actorType: "system", keyId: who.keyId, graphId: "" });
    await c.query("insert into event (org, key, kind, detail) values ($1,$2,'went back',$3)",
      [who.org, who.keyName, { ...detail, epoch: k.epoch, backAt: Date.now(), parts: parts.map((p) => ({ resource: p.resource, version: p.version, changedAt: Number(p.changed_at) })) }]);
    await c.query("select pg_notify('key_changed', $1)", [who.keyId]);
    return "went back";
  });
}
