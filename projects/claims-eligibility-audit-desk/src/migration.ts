import { DatabaseSync } from "node:sqlite";
import { createViews } from "./db";

export type Phase = "start" | "expanded" | "backfilled" | "cutover" | "contracted";
export type Action = "expand" | "backfill" | "resolve" | "cutover" | "rollback" | "contract";

const BATCH = 40;
const ALIASES: Record<string, string> = { "hmo gld": "hmo gold" };
export const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export class Migration {
  phase: Phase = "start";
  log: string[] = [];
  private cursor = 0;
  constructor(private db: DatabaseSync) {}

  private count(sql: string): number {
    return (this.db.prepare(sql).get() as { n: number }).n;
  }

  status() {
    const expanded = this.phase !== "start";
    return {
      phase: this.phase,
      members: this.count("SELECT COUNT(*) AS n FROM members"),
      backfilled: expanded ? this.count("SELECT COUNT(*) AS n FROM members WHERE plan_id IS NOT NULL") : 0,
      unmatched: this.unmatched().length,
      readsFrom: this.phase === "cutover" || this.phase === "contracted" ? "plans (new)" : "members.plan_text (old)",
      canDo: this.allowed(),
      log: this.log.slice(-12),
    };
  }

  unmatched(): { plan_text: string; members: number }[] {
    if (this.phase === "start" || this.phase === "contracted") return [];
    return this.db
      .prepare("SELECT plan_text, COUNT(*) AS members FROM members WHERE plan_id IS NULL GROUP BY plan_text")
      .all() as unknown as { plan_text: string; members: number }[];
  }

  allowed(): Action[] {
    switch (this.phase) {
      case "start": return ["expand"];
      case "expanded": return ["backfill", "rollback"];
      case "backfilled": return ["backfill", "resolve", "cutover", "rollback"];
      case "cutover": return ["rollback", "contract"];
      default: return [];
    }
  }

  step(action: Action): string {
    if (!this.allowed().includes(action)) throw new Error(`cannot ${action} from phase ${this.phase}`);
    let msg: string;
    if (action === "expand") {
      this.db.exec("CREATE TABLE plans (id INTEGER PRIMARY KEY, name TEXT NOT NULL, key TEXT NOT NULL UNIQUE)");
      this.db.exec("ALTER TABLE members ADD COLUMN plan_id INTEGER REFERENCES plans(id)");
      const seen = new Map<string, string>();
      for (const r of this.db.prepare("SELECT plan_text FROM members").all() as { plan_text: string }[]) {
        const k = norm(r.plan_text);
        if (!ALIASES[k] && !seen.has(k)) seen.set(k, r.plan_text.trim().replace(/\s+/g, " "));
      }
      const ins = this.db.prepare("INSERT INTO plans (name,key) VALUES (?,?)");
      for (const [k, n] of seen) ins.run(n, k);
      this.phase = "expanded";
      msg = `expand: added plans (${seen.size} rows) and a nullable members.plan_id; old column still authoritative, readers unchanged`;
    } else if (action === "backfill") {
      const plans = new Map((this.db.prepare("SELECT id, key FROM plans").all() as { id: number; key: string }[]).map((p) => [p.key, p.id]));
      const batch = this.db.prepare(`SELECT id, plan_text FROM members WHERE plan_id IS NULL AND id > ${this.cursor} ORDER BY id LIMIT ${BATCH}`).all() as { id: number; plan_text: string }[];
      const upd = this.db.prepare("UPDATE members SET plan_id = ? WHERE id = ? AND plan_id IS NULL");
      let touched = 0;
      if (batch.length) this.cursor = batch[batch.length - 1].id;
      for (const m of batch) {
        const pid = plans.get(norm(m.plan_text));
        if (pid !== undefined) touched += Number(upd.run(pid, m.id).changes);
      }
      this.phase = "backfilled";
      msg = `backfill: batch of up to ${BATCH}, ${touched} rows set, ${this.count("SELECT COUNT(*) AS n FROM members WHERE plan_id IS NULL")} still without plan_id`;
    } else if (action === "resolve") {
      const ins = this.db.prepare("UPDATE members SET plan_id = (SELECT id FROM plans WHERE key = ?) WHERE plan_id IS NULL AND plan_text = ?");
      let fixed = 0;
      for (const u of this.unmatched()) {
        const target = ALIASES[norm(u.plan_text)];
        if (target) fixed += Number(ins.run(target, u.plan_text).changes);
      }
      msg = `resolve: mapped ${fixed} members through the reviewed alias list ("HMO Gld" -> HMO Gold); anything not on the list stays unmatched`;
    } else if (action === "cutover") {
      const left = this.unmatched().reduce((a, u) => a + u.members, 0);
      if (left > 0) throw new Error(`cutover refused: ${left} members have no plan_id; run backfill until none are left, then resolve the rest`);
      const before = this.parity();
      createViews(this.db, true);
      const after = this.parity();
      if (before.split(",").slice(0, 2).join() !== after.split(",").slice(0, 2).join()) {
        createViews(this.db, false);
        throw new Error("cutover refused: row count or paid total differs between old and new read path");
      }
      if (after.endsWith(",0") === false) {
        createViews(this.db, false);
        throw new Error("cutover refused: some claims lose their plan on the new read path");
      }
      this.phase = "cutover";
      msg = "cutover: reports now read plan names from plans; row count and paid total identical before and after, no claim lost its plan";
    } else if (action === "rollback") {
      createViews(this.db, false);
      if (this.phase !== "expanded") this.db.exec("UPDATE members SET plan_id = NULL");
      this.cursor = 0;
      this.phase = "expanded";
      msg = "rollback: readers back on members.plan_text, plan_id cleared; expanded schema kept so the next attempt is a backfill";
    } else {
      this.db.exec("ALTER TABLE members DROP COLUMN plan_text");
      this.phase = "contracted";
      msg = "contract: dropped members.plan_text. Not reversible from here";
    }
    this.log.push(msg);
    return msg;
  }

  parity(): string {
    const r = this.db.prepare("SELECT COUNT(*) AS n, COALESCE(SUM(paid_cents),0) AS paid, COALESCE(SUM(plan IS NULL),0) AS nulls FROM v_claims").get() as { n: number; paid: number; nulls: number };
    return `${r.n},${r.paid},${r.nulls}`;
  }
}
