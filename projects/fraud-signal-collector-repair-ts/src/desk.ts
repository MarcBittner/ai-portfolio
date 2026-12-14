import { createHash } from "node:crypto";
import { check } from "./contract.ts";
import type { Verdict } from "./contract.ts";
import type { Db } from "./db.ts";
import { run } from "./extract.ts";
import type { Row } from "./extract.ts";
import { propose } from "./repair.ts";
import type { Proposal } from "./repair.ts";
import { SOURCES, sourceById } from "./sources.ts";
import type { Spec, Version } from "./sources.ts";

export class Refused extends Error {}

interface StateRow {
  source: string;
  ver: Version;
  spec: Spec;
  spec_n: number;
  status: "healthy" | "held" | "proposed";
  last_good: Row[];
  held: { ver: Version; page: string; failures: string[] }[];
  proposal: Proposal | null;
  failures: string[];
}

export class Desk {
  ready: Promise<void> | null = null;
  private db: Db;
  readonly sid: string;
  constructor(db: Db, sid: string) {
    this.db = db;
    this.sid = sid;
  }

  private init(): Promise<void> {
    this.ready ??= (async () => {
      for (const s of SOURCES) {
        const rows = run(s.page(1), s.v1);
        await this.db.query(
          "insert into source_state values ($1,$2,1,$3,1,'healthy',$4,'[]','null','[]')",
          [this.sid, s.id, JSON.stringify(s.v1), JSON.stringify(rows)],
        );
        await this.store(s.id, 1, 1, rows);
      }
      await this.log("collector", "baseline", `${SOURCES.length} sources collected on the original page layouts`);
    })();
    return this.ready;
  }

  private async store(source: string, batch: number, specN: number, rows: Row[]) {
    for (const r of rows) await this.db.query("insert into signals values ($1,$2,$3,$4,$5)", [this.sid, source, batch, specN, JSON.stringify(r)]);
  }

  private async log(who: string, action: string, detail: string) {
    const last = await this.db.query<{ n: number; hash: string }>("select n, hash from audit_log where sid=$1 order by n desc limit 1", [this.sid]);
    const n = (last.rows[0]?.n ?? 0) + 1;
    const prev = last.rows[0]?.hash ?? "genesis";
    const hash = createHash("sha256").update(`${prev}|${n}|${who}|${action}|${detail}`).digest("hex").slice(0, 16);
    await this.db.query("insert into audit_log values ($1,$2,$3,$4,$5,$6,$7)", [this.sid, n, who, action, detail, prev, hash]);
  }

  private async row(source: string): Promise<StateRow> {
    await this.init();
    if (!sourceById(source)) throw new Refused("unknown source");
    const r = await this.db.query<StateRow>("select * from source_state where sid=$1 and source=$2", [this.sid, source]);
    return r.rows[0];
  }

  private async save(s: StateRow) {
    await this.db.query(
      "update source_state set ver=$3, spec=$4, spec_n=$5, status=$6, last_good=$7, held=$8, proposal=$9, failures=$10 where sid=$1 and source=$2",
      [this.sid, s.source, s.ver, JSON.stringify(s.spec), s.spec_n, s.status, JSON.stringify(s.last_good), JSON.stringify(s.held), JSON.stringify(s.proposal), JSON.stringify(s.failures)],
    );
  }

  private async batchNo(source: string): Promise<number> {
    const r = await this.db.query<{ b: number | null }>("select max(batch) b from signals where sid=$1 and source=$2", [this.sid, source]);
    return (r.rows[0].b ?? 0) + 1;
  }

  async state() {
    await this.init();
    const out = [];
    for (const def of SOURCES) {
      const s = await this.row(def.id);
      const c = await this.db.query<{ n: number; b: number }>("select count(*)::int n, coalesce(max(batch),0)::int b from signals where sid=$1 and source=$2", [this.sid, def.id]);
      const sample = await this.db.query<{ row: Row }>("select row from signals where sid=$1 and source=$2 order by batch desc limit 3", [this.sid, def.id]);
      out.push({
        id: def.id,
        name: def.name,
        what: def.what,
        format: def.format,
        pageVersion: s.ver,
        extractor: s.spec_n,
        status: s.status,
        signals: c.rows[0].n,
        batches: c.rows[0].b,
        sample: sample.rows.map((r) => r.row),
        failures: s.failures,
        heldPages: s.held.length,
        proposal: s.proposal,
        spec: s.spec,
        change: def.change,
      });
    }
    const audit = await this.db.query("select n, who, action, detail, hash from audit_log where sid=$1 order by n", [this.sid]);
    return { sources: out, audit: audit.rows };
  }

  async change(source: string) {
    const s = await this.row(source);
    if (s.ver === 2) throw new Refused("this source has already changed");
    s.ver = 2;
    await this.save(s);
    await this.log("source", "changed", `${sourceById(source)!.name}: page layout changed overnight`);
  }

  async collect(source: string) {
    const s = await this.row(source);
    const def = sourceById(source)!;
    const page = def.page(s.ver);
    const rows = run(page, s.spec);
    const verdict: Verdict = check(rows, def.fieldKinds, s.last_good);
    if (verdict.ok) {
      await this.store(source, await this.batchNo(source), s.spec_n, rows);
      s.last_good = rows;
      s.status = "healthy";
      s.failures = [];
      await this.save(s);
      await this.log("collector", "batch accepted", `${def.name}: ${rows.length} rows passed the contract`);
      return { accepted: true, rows: rows.length };
    }
    if (!s.held.some((h) => h.ver === s.ver)) s.held.push({ ver: s.ver, page, failures: verdict.failures });
    s.status = "held";
    s.failures = verdict.failures;
    await this.save(s);
    await this.log("collector", "batch held", `${def.name}: ${verdict.failures.join("; ")}. Raw page saved, nothing written to signals.`);
    return { accepted: false, rows: rows.length };
  }

  async investigate(source: string, visitor: string) {
    const s = await this.row(source);
    const def = sourceById(source)!;
    if (!s.held.length) throw new Refused("nothing is held for this source");
    const p = await propose(s.held[s.held.length - 1].page, def, s.spec, s.last_good, visitor);
    s.proposal = p;
    s.status = p.verdict.ok ? "proposed" : "held";
    await this.save(s);
    await this.log("agent", "repair proposed", `${def.name}: ${p.by} (${p.tier}); contract ${p.verdict.ok ? "passed" : "failed: " + p.verdict.failures.join("; ")}`);
    return p;
  }

  async approve(source: string, who = "reviewer") {
    const s = await this.row(source);
    const def = sourceById(source)!;
    if (!s.proposal || !s.proposal.verdict.ok) throw new Refused("no passing proposal to approve");
    s.spec = s.proposal.spec;
    s.spec_n += 1;
    let replayed = 0;
    for (const h of s.held) {
      const rows = run(h.page, s.spec);
      if (!check(rows, def.fieldKinds, s.last_good).ok) continue;
      await this.store(source, await this.batchNo(source), s.spec_n, rows);
      s.last_good = rows;
      replayed += rows.length;
    }
    s.held = [];
    s.proposal = null;
    s.failures = [];
    s.status = "healthy";
    await this.save(s);
    await this.log(who, "repair approved", `${def.name}: extractor v${s.spec_n} active, ${replayed} rows replayed from held pages`);
    return { replayed };
  }

  async reject(source: string) {
    const s = await this.row(source);
    if (!s.proposal) throw new Refused("no proposal to reject");
    s.proposal = null;
    s.status = "held";
    await this.save(s);
    await this.log("reviewer", "repair rejected", `${sourceById(source)!.name}: proposal discarded, batch stays held`);
  }
}
