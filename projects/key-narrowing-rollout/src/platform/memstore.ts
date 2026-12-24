import { Changes, Platform, type Actor, type AuditEntry, type AuditRow, type Store } from "./store.ts";

/** The store the fast clock and the unit tests use. Same rules as the database: it only keeps the rows elsewhere. */
export class MemStore implements Store {
  orgs = new Map<string, { platform: Platform; audit: AuditRow[] }>();

  org(id: string) {
    let o = this.orgs.get(id);
    if (!o) this.orgs.set(id, (o = { platform: new Platform(), audit: [] }));
    return o;
  }
  read(org: string) { return this.org(org).platform; }
  auditLog(org: string, first: number): AuditEntry[] {
    return this.org(org).audit.slice(-first).reverse().map((a) => ({ at: new Date(a.at).toISOString(), action: a.action, resource: a.resourceId, actor: a.keyId }));
  }
  async change<T>(actor: Actor, work: (c: Changes) => Promise<{ keep: boolean; value: T }>): Promise<T> {
    const o = this.org(actor.org), c = new Changes(o.platform, actor);
    try {
      const { keep, value } = await work(c);
      if (keep) o.audit.push(...c.audit); else c.rollback();
      return value;
    } catch (e) { c.rollback(); throw e; }
  }
  dump(org: string) {
    const { platform: p, audit } = this.org(org);
    return structuredClone({ graphs: p.graphs, members: p.members, keys: p.keys, usage: p.usage, audit });
  }
}
