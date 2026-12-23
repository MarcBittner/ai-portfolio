import pg from "pg";
import { audit, FIX_DAYS, secretsUsed, type Advisory, type Finding } from "./audit.js";
import { NEW_ADVISORY, SEED_ADVISORIES, seedApps } from "./seed.js";
import { deploy, hashFiles, Refused, signOff, stage, type App } from "./workflow.js";

const SCHEMA = `
create table if not exists apps (id text primary key, position int not null, doc jsonb not null);
create table if not exists advisories (pkg text primary key, doc jsonb not null);
create table if not exists finding_dates (app_id text, key text, found_at timestamptz not null, primary key (app_id, key));
create table if not exists audit_log (id serial primary key, at timestamptz not null default now(), actor text not null, app text not null, action text not null);
create or replace function audit_log_is_append_only() returns trigger language plpgsql as $$ begin raise exception 'audit_log is append-only'; end $$;
drop trigger if exists audit_log_no_change on audit_log;
create trigger audit_log_no_change before update or delete on audit_log for each row execute function audit_log_is_append_only();
`;

export class Store {
  constructor(public pool: pg.Pool) {}

  async init(): Promise<void> {
    await this.pool.query(SCHEMA);
    const { rows } = await this.pool.query("select count(*)::int as n from apps");
    if (!rows[0].n) await this.reset();
  }

  async reset(): Promise<void> {
    const now = new Date();
    const apps = seedApps(now);
    await this.tx(async (c) => {
      await c.query("truncate apps, advisories, finding_dates, audit_log restart identity");
      for (const [i, app] of apps.entries()) await c.query("insert into apps values ($1, $2, $3)", [app.id, i, app]);
      for (const a of SEED_ADVISORIES) await c.query("insert into advisories values ($1, $2)", [a.pkg, a]);
      // One finding on a live app is already past its deadline.
      for (const app of apps) {
        for (const f of app.live ? audit(app.live.files, SEED_ADVISORIES) : []) {
          await c.query("insert into finding_dates values ($1, $2, $3)", [app.id, f.key, new Date(now.getTime() - 41 * 86_400_000)]);
        }
      }
    });
  }

  private async tx<T>(work: (c: pg.PoolClient) => Promise<T>): Promise<T> {
    const c = await this.pool.connect();
    try {
      await c.query("begin");
      const out = await work(c);
      await c.query("commit");
      return out;
    } catch (e) {
      await c.query("rollback");
      throw e;
    } finally {
      c.release();
    }
  }

  private async advisories(c: pg.Pool | pg.PoolClient = this.pool): Promise<Advisory[]> {
    return (await c.query("select doc from advisories")).rows.map((r) => r.doc);
  }

  private async change(id: string, work: (app: App, adv: Advisory[]) => { app: App; actor: string; action: string }): Promise<void> {
    await this.tx(async (c) => {
      const { rows } = await c.query("select doc from apps where id = $1 for update", [id]);
      if (!rows[0]) throw new Refused("No such app.");
      const out = work(rows[0].doc, await this.advisories(c));
      await c.query("update apps set doc = $2 where id = $1", [id, out.app]);
      await c.query("insert into audit_log (actor, app, action) values ($1, $2, $3)", [out.actor, out.app.name, out.action]);
    });
  }

  edit(id: string, path: string, content: string, actor: string, action: string) {
    return this.change(id, (app) => {
      if (!Object.hasOwn(app.files, path)) throw new Refused("No such file.");
      return { app: { ...app, files: { ...app.files, [path]: content } }, actor, action };
    });
  }

  applyFix(id: string, path: string) {
    return this.change(id, (app) => {
      if (!Object.hasOwn(app.fixes, path)) throw new Refused("No prepared fix for this file. Edit the code instead.");
      return { app: { ...app, files: { ...app.files, [path]: app.fixes[path]! } }, actor: "Information Systems", action: `Applied the fix to ${path}` };
    });
  }

  signOff(id: string, reviewer: string) {
    return this.change(id, (app, adv) => {
      const next = signOff(app, reviewer, adv, new Date());
      return { app: next, actor: reviewer, action: `Signed off version ${next.signoff!.hash}` };
    });
  }

  deploy(id: string) {
    return this.change(id, (app, adv) => {
      const out = deploy(app, adv, new Date());
      const removed = out.removed.length ? `; removed unused secrets: ${out.removed.join(", ")}` : "";
      return { app: out.app, actor: "Release pipeline", action: `Deployed version ${out.app.live!.hash}${removed}` };
    });
  }

  async scan(): Promise<void> {
    await this.tx(async (c) => {
      await c.query("insert into advisories values ($1, $2) on conflict (pkg) do nothing", [NEW_ADVISORY.pkg, NEW_ADVISORY]);
      await c.query("insert into audit_log (actor, app, action) values ('Scheduled scan', 'All live apps', $1)", [`Scanned with a new advisory for ${NEW_ADVISORY.pkg}`]);
    });
  }

  async state() {
    const adv = await this.advisories();
    const docs: App[] = (await this.pool.query("select doc from apps order by position")).rows.map((r) => r.doc);
    const apps = [];
    const today = new Date();
    for (const app of docs) {
      const findings = audit(app.files, adv);
      const liveFindings: (Finding & { due: string; overdue: boolean })[] = [];
      for (const f of app.live ? audit(app.live.files, adv) : []) {
        const { rows } = await this.pool.query(
          "insert into finding_dates values ($1, $2, now()) on conflict (app_id, key) do update set found_at = finding_dates.found_at returning found_at",
          [app.id, f.key]);
        const due = new Date(rows[0].found_at.getTime() + FIX_DAYS[f.severity] * 86_400_000);
        liveFindings.push({ ...f, due: due.toISOString().slice(0, 10), overdue: due < today });
      }
      apps.push({
        id: app.id, name: app.name, builder: app.builder, team: app.team, purpose: app.purpose, files: app.files,
        fixable: Object.keys(app.fixes).filter((p) => app.fixes[p] !== app.files[p]),
        stage: stage(app, adv), hash: hashFiles(app.files), findings, blocking: findings.filter((f) => f.blocking).length,
        signoff: app.signoff, stale: !!app.signoff && app.signoff.hash !== hashFiles(app.files),
        secretsGranted: app.secretsGranted, secretsUsed: secretsUsed(app.files),
        live: app.live && { hash: app.live.hash, at: app.live.at, secrets: app.live.secrets }, liveFindings,
      });
    }
    const log = (await this.pool.query("select id, at, actor, app, action from audit_log order by id desc limit 30")).rows;
    return { apps, log, advisories: adv };
  }
}
