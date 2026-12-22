import pg from "pg";
import { gates, replay, runExamples, type Example, type Gate, type ExampleResult, type Replay } from "./gates.js";
import { aiReview, type Review } from "./review.js";
import { applyPatch, BASE_RULES, MARKER_NAMES, processBatch, report, type Patch, type Reading, type Report, type Result, type Rules } from "./rules.js";
import { CHANGES, ENGINEERS, seedReadings } from "./seed.js";

const SCHEMA = `
create table if not exists readings (id serial primary key, kit text, member text, marker text, value double precision, unit text);
create table if not exists queue (reading_id int primary key references readings(id) on delete cascade);
create table if not exists results (reading_id int primary key references readings(id) on delete cascade, body jsonb not null);
create table if not exists changes (id int primary key, title text, spec text, author text, agent text, examples jsonb, patch jsonb,
  draft int not null default 1, review jsonb, approved_by text, clinical_by text, release_no int, first_try boolean);
create table if not exists notes (engineer text primary key, note text not null default '');
create table if not exists events (id serial primary key, at timestamptz not null default now(), text text not null);
`;

export class Refused extends Error {}

type Row = {
  id: number;
  title: string;
  spec: string;
  author: string;
  agent: string;
  examples: Example[];
  patch: Patch;
  draft: number;
  review: Review | null;
  approved_by: string | null;
  clinical_by: string | null;
  release_no: number | null;
  first_try: boolean | null;
};

export type Change = Omit<Row, "approved_by" | "clinical_by" | "release_no" | "first_try"> & {
  approvedBy: string | null;
  clinicalBy: string | null;
  release: number | null;
  stage: "Fix needed" | "In review" | "Ready to deploy" | "Live";
  gates: Gate[];
  tests: ExampleResult[];
  replay: Replay | null;
};

export type State = {
  changes: Change[];
  production: Report;
  rejectedBy: { marker: string; reason: string; count: number }[];
  team: { name: string; open: number; reviewsWaiting: number; firstTry: string; note: string }[];
  events: { at: string; text: string }[];
};

export class Store {
  private pool: pg.Pool;
  private chain: Promise<unknown> = Promise.resolve();

  constructor(url: string) {
    this.pool = new pg.Pool({ connectionString: url, max: 5 });
  }

  async init(): Promise<void> {
    await this.pool.query(SCHEMA);
    const { rows } = await this.pool.query("select count(*)::int as n from changes");
    if (!rows[0].n) await this.reset();
  }

  async close(): Promise<void> {
    await this.pool.end();
  }

  /** Visitors share one database, so writes run one at a time. */
  private serial<T>(work: () => Promise<T>): Promise<T> {
    const next = this.chain.then(work, work);
    this.chain = next.catch(() => undefined);
    return next;
  }

  reset(): Promise<void> {
    return this.serial(async () => {
      await this.pool.query("truncate readings, queue, results, changes, notes, events restart identity cascade");
      for (const r of seedReadings()) {
        await this.pool.query("insert into readings (kit, member, marker, value, unit) values ($1,$2,$3,$4,$5)", [r.kit, r.member, r.marker, r.value, r.unit]);
      }
      let release = 0;
      for (const c of CHANGES) {
        await this.pool.query(
          `insert into changes (id, title, spec, author, agent, examples, patch, approved_by, release_no, first_try, review)
           values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)`,
          [c.id, c.title, c.spec, c.author, c.agent, JSON.stringify(c.examples), JSON.stringify(c.patch),
            c.deployed ? "Marcus" : null, c.deployed ? ++release : null, c.deployed ? true : null,
            c.deployed ? JSON.stringify({ by: "built-in checks", findings: ["No problems found in the examples or the replay."] }) : null],
        );
      }
      for (const name of ENGINEERS) await this.pool.query("insert into notes (engineer) values ($1)", [name]);
      await this.event("Release 1 live: Accept ApoB in g/L");
      await this.reprocess();
    });
  }

  /** Takes a reading, queues it and runs the worker. */
  ingest(r: Omit<Reading, "id">): Promise<Result> {
    return this.serial(async () => {
      const { rows } = await this.pool.query(
        "insert into readings (kit, member, marker, value, unit) values ($1,$2,$3,$4,$5) returning id",
        [r.kit, r.member, r.marker, r.value, r.unit],
      );
      await this.pool.query("insert into queue values ($1)", [rows[0].id]);
      await this.drain();
      const out = await this.pool.query("select body from results where reading_id = $1", [rows[0].id]);
      return out.rows[0].body as Result;
    });
  }

  private async reprocess(): Promise<void> {
    await this.pool.query("insert into queue select id from readings on conflict do nothing");
    await this.drain();
  }

  /** Worker: claims queued readings with SKIP LOCKED so more than one worker can run. */
  async drain(): Promise<number> {
    const client = await this.pool.connect();
    try {
      await client.query("begin");
      const claimed = await client.query("select reading_id from queue for update skip locked");
      const ids = new Set<number>(claimed.rows.map((r) => r.reading_id));
      if (ids.size) {
        // Deduplication needs the earlier readings of a kit, so the batch is computed over all of them.
        const all = await client.query("select id, kit, member, marker, value, unit from readings order by id");
        for (const result of processBatch(all.rows, await this.liveRules(client))) {
          if (!ids.has(result.readingId)) continue;
          await client.query(
            "insert into results values ($1,$2) on conflict (reading_id) do update set body = excluded.body",
            [result.readingId, JSON.stringify(result)],
          );
        }
        await client.query("delete from queue where reading_id = any($1)", [[...ids]]);
      }
      await client.query("commit");
      return ids.size;
    } catch (error) {
      await client.query("rollback");
      throw error;
    } finally {
      client.release();
    }
  }

  private async liveRules(db: pg.Pool | pg.PoolClient = this.pool): Promise<Rules> {
    const { rows } = await db.query("select patch from changes where release_no is not null order by release_no");
    return rows.reduce((rules: Rules, r) => applyPatch(rules, r.patch), BASE_RULES);
  }

  private async event(text: string): Promise<void> {
    await this.pool.query("insert into events (text) values ($1)", [text]);
  }

  private async readings(): Promise<Reading[]> {
    return (await this.pool.query("select id, kit, member, marker, value, unit from readings order by id")).rows;
  }

  private view(row: Row, live: Rules, readings: Reading[]): Change {
    const deployed = row.release_no !== null;
    const tests = runExamples(row.examples, deployed ? live : applyPatch(live, row.patch));
    const diff = deployed ? null : replay(readings, live, row.patch);
    const list = gates({
      examples: row.examples,
      tests,
      flagChanges: diff?.flagChanges.length ?? 0,
      aiReviewed: !!row.review,
      approvedBy: row.approved_by,
      clinicalBy: row.clinical_by,
    });
    const testsPass = list.find((g) => g.id === "tests")!.passed;
    const { approved_by, clinical_by, release_no, first_try: _, ...rest } = row;
    return {
      ...rest,
      approvedBy: approved_by,
      clinicalBy: clinical_by,
      release: release_no,
      stage: deployed ? "Live" : !testsPass ? "Fix needed" : list.every((g) => g.passed) ? "Ready to deploy" : "In review",
      gates: list,
      tests,
      replay: diff,
    };
  }

  private async rows(): Promise<Row[]> {
    return (await this.pool.query("select * from changes order by id")).rows;
  }

  private async change(id: number): Promise<{ row: Row; view: Change }> {
    const row = (await this.rows()).find((r) => r.id === id);
    if (!row) throw new Refused("No such change.");
    return { row, view: this.view(row, await this.liveRules(), await this.readings()) };
  }

  private async open(id: number) {
    const found = await this.change(id);
    if (found.row.release_no !== null) throw new Refused("This change is already live.");
    return found;
  }

  /** A new draft voids the review and both approvals. */
  revise(id: number, edit: { factor?: number; offset?: number; high?: number }): Promise<void> {
    return this.serial(async () => {
      const { row } = await this.open(id);
      const patch = structuredClone(row.patch);
      if (patch.addUnit) {
        patch.addUnit.factor = edit.factor ?? patch.addUnit.factor;
        patch.addUnit.offset = edit.offset ?? patch.addUnit.offset;
      } else if (patch.high !== undefined) {
        patch.high = edit.high ?? patch.high;
      } else {
        throw new Refused("This change has no numbers to edit.");
      }
      await this.pool.query(
        "update changes set patch = $2, draft = draft + 1, review = null, approved_by = null, clinical_by = null where id = $1",
        [id, JSON.stringify(patch)],
      );
      await this.event(`Draft ${row.draft + 1} saved: ${row.title}`);
    });
  }

  review(id: number): Promise<void> {
    return this.serial(async () => {
      const { row, view } = await this.open(id);
      const review = await aiReview(row.spec, row.patch, view.tests, view.replay!);
      const passed = view.tests.every((t) => t.passed);
      await this.pool.query("update changes set review = $2, first_try = coalesce(first_try, $3) where id = $1", [id, JSON.stringify(review), passed]);
      await this.event(`Automated review of draft ${row.draft}: ${row.title}`);
    });
  }

  approve(id: number, reviewer: string): Promise<void> {
    return this.serial(async () => {
      const { row, view } = await this.open(id);
      if (!(ENGINEERS as readonly string[]).includes(reviewer)) throw new Refused("Pick an engineer on the team.");
      if (reviewer === row.author) throw new Refused(`${reviewer} wrote this change. Someone else has to review it.`);
      if (!view.gates.find((g) => g.id === "tests")!.passed) throw new Refused("Tests are failing. Fix the draft before approving.");
      if (!row.review) throw new Refused("Run the automated review first.");
      await this.pool.query("update changes set approved_by = $2 where id = $1", [id, reviewer]);
      await this.event(`${reviewer} approved: ${row.title}`);
    });
  }

  signOff(id: number): Promise<void> {
    return this.serial(async () => {
      const { row, view } = await this.open(id);
      if (!view.replay!.flagChanges.length) throw new Refused("No flags change, so no sign-off is needed.");
      await this.pool.query("update changes set clinical_by = 'Clinical lead' where id = $1", [id]);
      await this.event(`Clinical sign-off: ${row.title}`);
    });
  }

  deploy(id: number): Promise<void> {
    return this.serial(async () => {
      const { row, view } = await this.open(id);
      const blocked = view.gates.filter((g) => !g.passed).map((g) => g.label);
      if (blocked.length) throw new Refused(`Blocked by: ${blocked.join(", ")}.`);
      const { rows } = await this.pool.query("select coalesce(max(release_no), 0) + 1 as n from changes");
      await this.pool.query("update changes set release_no = $2 where id = $1", [id, rows[0].n]);
      await this.reprocess();
      const { before, after } = view.replay!;
      await this.event(`Release ${rows[0].n} live: ${row.title} (rejected ${before.rejected} to ${after.rejected}, out of range ${before.outOfRange} to ${after.outOfRange})`);
    });
  }

  rollback(): Promise<void> {
    return this.serial(async () => {
      const { rows } = await this.pool.query("select id, title, release_no from changes where release_no > 1 order by release_no desc limit 1");
      if (!rows[0]) throw new Refused("There is no release to roll back.");
      await this.pool.query("update changes set release_no = null, approved_by = null, clinical_by = null where id = $1", [rows[0].id]);
      await this.reprocess();
      await this.event(`Release ${rows[0].release_no} rolled back: ${rows[0].title}`);
    });
  }

  note(engineer: string, note: string): Promise<void> {
    return this.serial(async () => {
      const done = await this.pool.query("update notes set note = $2 where engineer = $1", [engineer, note.slice(0, 280)]);
      if (!done.rowCount) throw new Refused("No such engineer.");
    });
  }

  async state(): Promise<State> {
    const live = await this.liveRules();
    const readings = await this.readings();
    const rows = await this.rows();
    const changes = rows.map((r) => this.view(r, live, readings));
    const results: Result[] = (await this.pool.query("select body from results order by reading_id")).rows.map((r) => r.body);
    const rejected = new Map<string, { marker: string; reason: string; count: number }>();
    for (const r of results.filter((r) => r.status === "rejected")) {
      const key = `${r.marker}|${r.reason}`;
      const entry = rejected.get(key) ?? { marker: MARKER_NAMES[r.marker], reason: r.reason!, count: 0 };
      entry.count++;
      rejected.set(key, entry);
    }
    const notes = (await this.pool.query("select engineer, note from notes")).rows;
    const team = ENGINEERS.map((name) => {
      const mine = rows.filter((r) => r.author === name);
      const reviewed = mine.filter((r) => r.first_try !== null);
      return {
        name,
        open: mine.filter((r) => r.release_no === null).length,
        reviewsWaiting: changes.filter((c) => c.stage === "In review" && !c.approvedBy && c.author !== name).length,
        firstTry: reviewed.length ? `${reviewed.filter((r) => r.first_try).length} of ${reviewed.length}` : "none yet",
        note: notes.find((n) => n.engineer === name)?.note ?? "",
      };
    });
    const events = (await this.pool.query("select at, text from events order by id desc limit 8")).rows;
    return { changes, production: report(results), rejectedBy: [...rejected.values()], team, events };
  }
}
