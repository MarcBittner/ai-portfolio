import { attempt, errorText, loadSchema, lostData, quote, runFiles, runStatement, scratch, send, shape, tryAll, type Column, type Shape, type Sql } from "./database.ts";
import { codeOf, LONG_LIVED, parseManifests } from "./manifests.ts";
import { parseMigrations, parseQueries, splitSql, type MigrationFile, type Statement } from "./sql.ts";
import type { Bundle, Failure, Query } from "./types.ts";

/** expand ships with the release. contract is the clean-up, for when the old release is no longer a way back. */
export interface Proposal {
  expand: string;
  contract: string;
}

export interface Check {
  id: "kind" | "runs" | "old" | "new" | "kept" | "agree" | "later" | "same";
  label: string;
  /** null: not reached, because an earlier check failed */
  ok: boolean | null;
  detail: string;
}

const key = (t: string, c: string) => `${t}.${c}`;
const literal = (s: string) => `'${s.replaceAll("'", "''")}'`;
const identifier = (s: string) => s.replace(/\W+/g, "_").slice(0, 55);

interface Swap {
  expand: string[];
  contract: string[];
}

/** What to run in place of one statement that cuts the old release off. */
async function swap(pg: Sql, before: Shape, after: Shape): Promise<Swap | { refused: string }> {
  const expand: string[] = [];
  const contract: string[] = [];

  for (const t of before.tables) {
    const now = after.tables.find((x) => x.oid === t.oid);
    if (!now) contract.push(`DROP TABLE ${t.name};`);
    else if (now.name !== t.name) {
      const columns = before.columns.filter((c) => c.oid === t.oid).map((c) => quote(c.name));
      // A view of this simple form can be written to as well, so the old release keeps working on it.
      expand.push(`ALTER TABLE ${t.name} RENAME TO ${now.name};`, `CREATE VIEW ${t.name} AS SELECT ${columns.join(", ")} FROM ${now.name};`);
      contract.push(`DROP VIEW ${t.name};`);
    }
  }

  for (const c of before.columns) {
    const now = after.columns.find((x) => x.oid === c.oid && x.att === c.att);
    if (!after.tables.some((t) => t.oid === c.oid)) continue;
    const t = c.table;
    const a = quote(c.name);
    if (!now) {
      if (c.notnull && !c.dflt) expand.push(`ALTER TABLE ${t} ALTER COLUMN ${a} DROP NOT NULL;`);
      contract.push(`ALTER TABLE ${t} DROP COLUMN ${a};`);
      continue;
    }
    if (now.type !== c.type)
      return { refused: `${key(t, c.name)} changes its type from ${c.type} to ${now.type}. Both releases use the same name for it, so the new release needs a column of its own. That is a change in the code.` };
    if (now.name !== c.name) {
      const renamed = renameColumn(before, c, now);
      if ("refused" in renamed) return renamed;
      expand.push(...renamed.expand);
      contract.push(...renamed.contract);
    } else if (now.notnull && !c.notnull) {
      const given = await onlyValue(pg, t, a);
      if (given === null)
        return { refused: `${key(t, c.name)} must be filled from now on, and the old release leaves it empty. The rows hold more than one value, so a person has to say which value rows of the old release get.` };
      expand.push(`ALTER TABLE ${t} ALTER COLUMN ${a} SET DEFAULT ${given}, ALTER COLUMN ${a} SET NOT NULL;`);
      contract.push(`ALTER TABLE ${t} ALTER COLUMN ${a} ${c.dflt ? `SET DEFAULT ${c.dflt}` : "DROP DEFAULT"};`);
    }
  }

  for (const k of after.constraints) {
    if (before.constraints.some((x) => x.table === k.table && x.name === k.name) || !before.tables.some((t) => t.name === k.table)) continue;
    contract.push(`ALTER TABLE ${k.table} ADD CONSTRAINT ${quote(k.name)} ${k.def};`);
  }
  if (!contract.length) return { refused: "PostgreSQL refuses SQL of the old release after this statement, and the rules know no safer form of it." };
  return { expand, contract };
}

/** The one value all rows hold, as SQL, or null when there is none or more than one. */
async function onlyValue(pg: Sql, table: string, column: string): Promise<string | null> {
  const { rows } = await pg.query<{ v: string | null; t: string }>(`SELECT DISTINCT ${column}::text AS v, pg_typeof(${column})::text AS t FROM ${table} LIMIT 2`);
  return rows.length === 1 && rows[0].v !== null ? `${literal(rows[0].v)}${rows[0].t === "text" ? "" : `::${rows[0].t}`}` : null;
}

function renameColumn(before: Shape, old: Column, now: Column): Swap | { refused: string } {
  const t = old.table;
  const [a, b] = [quote(old.name), quote(now.name)];
  const word = new RegExp(`(?<![\\w"])${a.replace(/[$"]/g, "\\$&")}(?![\\w"])`, "g");
  const bound = before.constraints.find((k) => k.table === t && word.test(k.def));
  if (bound) return { refused: `${key(t, old.name)} is part of the constraint ${bound.name}. Renaming it in two steps needs a person to decide on that constraint.` };
  if (old.dflt?.startsWith("identity")) return { refused: `${key(t, old.name)} is an identity column. It cannot exist under two names.` };
  const fn = identifier(`keep_${t}_${old.name}_${now.name}`);
  const expand = [
    `ALTER TABLE ${t} ADD COLUMN ${b} ${old.type};`,
    `UPDATE ${t} SET ${b} = ${a};`,
    `CREATE FUNCTION ${fn}() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'INSERT' THEN
    IF NEW.${b} IS NULL THEN NEW.${b} := NEW.${a}; ELSE NEW.${a} := NEW.${b}; END IF;
  ELSIF NEW.${b} IS DISTINCT FROM OLD.${b} THEN NEW.${a} := NEW.${b};
  ELSE NEW.${b} := NEW.${a};
  END IF;
  RETURN NEW;
END $$;`,
    `CREATE TRIGGER ${fn} BEFORE INSERT OR UPDATE ON ${t} FOR EACH ROW EXECUTE FUNCTION ${fn}();`,
  ];
  if (old.notnull) expand.push(`ALTER TABLE ${t} ALTER COLUMN ${b} SET NOT NULL;`);
  const contract = [`DROP TRIGGER ${fn} ON ${t};`, `DROP FUNCTION ${fn}();`];
  const after: string[] = [];
  for (const i of before.indexes.filter((x) => x.table === t)) {
    const at = i.def.indexOf("(");
    const tail = i.def.slice(at);
    if (!tail.match(word)) continue;
    const temporary = identifier(`${i.name}_new`);
    const unique = i.def.startsWith("CREATE UNIQUE") ? "UNIQUE " : "";
    const method = / USING (\w+) /.exec(i.def)?.[1] ?? "btree";
    expand.push(`CREATE ${unique}INDEX ${temporary} ON ${t} USING ${method} ${tail.replace(word, () => b)};`);
    after.push(`ALTER INDEX ${temporary} RENAME TO ${i.name};`);
  }
  contract.push(`ALTER TABLE ${t} DROP COLUMN ${a};`, ...after);
  // The default waits for the clean-up: until then it would hide the value an old pod writes.
  if (old.dflt) contract.push(`ALTER TABLE ${t} ALTER COLUMN ${b} SET DEFAULT ${old.dflt};`);
  return { expand, contract };
}

export const cleanUpName = (files: MigrationFile[]): string => {
  const version = files.map((f) => /^V([\d._]+?)__/.exec(f.name)?.[1]).filter(Boolean).at(-1);
  return version ? `V${version}.1__clean_up.sql` : "clean_up.sql";
};

const textOf = (s: Statement) => [...s.lead.filter((l) => !/^--\s*file:/.test(l)), `${s.sql};`].join("\n");

/** Applies the migration statement by statement and swaps each one after which the old release would fail. */
export async function proposeByRules(pg: Sql, b: Bundle): Promise<Proposal | { refused: string }> {
  const files = parseMigrations(b.migrations);
  if (!files.length) return { refused: "There is no migration to rewrite." };
  const old = parseQueries("runningQueries", b.runningQueries);
  return scratch(pg, async () => {
    await loadSchema(pg, b.schema);
    const working = (await tryAll(pg, old)).map((e) => e === null);
    const check = old.filter((_q, i) => working[i]);
    const expand: string[] = [];
    const contract: string[] = [];
    for (const f of files) {
      const parts: string[] = [];
      for (const s of f.statements) {
        const before = await shape(pg);
        await pg.exec("SAVEPOINT statement");
        try {
          await runStatement(pg, s);
        } catch (e) {
          return { refused: `${f.name}, line ${s.line} fails as it is: ${errorText(e)}. Correct that first.` };
        }
        const after = await shape(pg);
        const broken = (await tryAll(pg, check)).findIndex((e) => e !== null);
        if (broken < 0 && !lostData(before, after).length) {
          parts.push(textOf(s));
          continue;
        }
        const other = await swap(pg, before, after);
        if ("refused" in other) return { refused: `${f.name}, line ${s.line}: ${other.refused}` };
        await pg.exec("ROLLBACK TO SAVEPOINT statement");
        for (const sql of other.expand) {
          const error = await attempt(pg, true, () => pg.exec(sql));
          if (error) return { refused: `${f.name}, line ${s.line}: the rules' own version fails: ${error}` };
        }
        const still = (await tryAll(pg, check)).findIndex((e) => e !== null);
        if (still >= 0) return { refused: `${f.name}, line ${s.line}: "${check[still].workload}: ${check[still].name}" would still fail, so this statement needs a person.` };
        if (other.expand.length) parts.push(other.expand.join("\n"));
        contract.push(...other.contract);
      }
      if (parts.length) expand.push((f.name.endsWith(".sql") ? `-- file: ${f.name}\n` : "") + parts.join("\n\n"));
    }
    return { expand: `${expand.join("\n\n")}\n`, contract: contract.length ? `${contract.join("\n")}\n` : "" };
  });
}

const ALLOWED = /^(alter\s+table|alter\s+index|create\s+(unique\s+)?index|drop\s+index|create\s+(or\s+replace\s+)?(function|view|trigger)|drop\s+(trigger|function|view|table)|create\s+table|update)\b/i;
const FORBIDDEN = /\b(security\s+definer|owner\s+to|disable\s+(trigger|rule|row)|no\s+force\s+row|set\s+\(|set\s+role|session_replication_role|grant|dblink|pg_read|pg_ls|copy)\b/i;

const LABELS: Record<Check["id"], (old: string, fresh: string) => string> = {
  kind: () => "Only table changes and backfills, nothing else",
  runs: () => "PostgreSQL runs it on the destination's tables",
  old: (o) => `SQL of ${o} that works now still works`,
  new: (_o, n) => `All listed SQL of ${n} works`,
  kept: () => "No filled column or table is deleted with the release",
  agree: () => "Old and new column hold the same values after both releases have written",
  later: () => "The clean-up runs afterwards",
  same: () => "After the clean-up, tables and sample rows match the original migration",
};

/** Two databases are the same when their objects and rows are, whatever the order of the columns. */
async function fingerprint(pg: Sql): Promise<Map<string, string>> {
  const s = await shape(pg);
  const out = new Map<string, string>();
  for (const c of s.columns) out.set(`column ${key(c.table, c.name)}`, `${c.type} ${c.notnull ? "NOT NULL" : ""} ${c.dflt ?? ""}`);
  for (const k of s.constraints) out.set(`constraint ${k.name} on ${k.table}`, k.def);
  for (const i of s.indexes) out.set(`index ${i.name}`, i.def);
  for (const o of s.others) out.set(o, "");
  for (const t of s.tables) {
    const names = s.columns.filter((c) => c.oid === t.oid).map((c) => quote(c.name)).sort();
    const { rows } = await pg.query<{ r: string }>(`SELECT ROW(${names.join(", ")})::text AS r FROM ${t.name}`);
    out.set(`rows of ${t.name}`, rows.map((r) => r.r).sort().join("\n"));
  }
  return out;
}

const differences = (a: Map<string, string>, b: Map<string, string>) => [...new Set([...a.keys(), ...b.keys()])].filter((k) => a.get(k) !== b.get(k));

/** The gate for a rewrite, whoever wrote it. Each answer comes from running the SQL. */
export async function checkProposal(pg: Sql, b: Bundle, p: Proposal, names: [string, string] = ["the running release", "the new release"]): Promise<{ checks: Check[]; blockers: Failure[] }> {
  const original = parseMigrations(b.migrations);
  const verbatim = new Set(original.flatMap((f) => f.statements.map((s) => s.sql)));
  const old = parseQueries("runningQueries", b.runningQueries);
  const fresh = parseQueries("candidateQueries", b.candidateQueries);
  const checks: Check[] = (Object.keys(LABELS) as Check["id"][]).map((id) => ({ id, label: LABELS[id](...names), ok: null, detail: "" }));
  const set = (id: Check["id"], ok: boolean, detail = "") => Object.assign(checks.find((c) => c.id === id)!, { ok, detail });
  const done = (blockers: Failure[] = []) => ({ checks, blockers });

  const odd = [...splitSql(p.expand), ...splitSql(p.contract)].find((s) => !verbatim.has(s.sql) && (!ALLOWED.test(s.sql) || FORBIDDEN.test(s.sql)));
  set("kind", !odd, odd ? odd.sql.slice(0, 120) : "");
  if (odd) return done();
  const files = parseMigrations(p.expand);

  const pairs: { table: string; a: string; b: string }[] = [];
  const name = (q: Query, e: string) => `${q.workload}: ${q.name}: ${e}`;
  const go = await scratch(pg, async () => {
    await loadSchema(pg, b.schema);
    const before = await shape(pg);
    await attempt(pg, false, async () => {
      if (await runFiles(pg, original)) return;
      const after = await shape(pg);
      for (const c of before.columns) {
        const now = after.columns.find((x) => x.oid === c.oid && x.att === c.att);
        if (now && now.name !== c.name) pairs.push({ table: now.table, a: quote(c.name), b: quote(now.name) });
      }
    });
    const worked = await tryAll(pg, old);
    const error = await runFiles(pg, files);
    set("runs", !error, error ? `${error.file}, line ${error.line}: ${error.error}` : "");
    if (error) return false;
    const first = (qs: Query[], rs: (string | null)[], skip: (i: number) => boolean) => {
      const i = rs.findIndex((e, n) => e !== null && !skip(n));
      return i < 0 ? null : name(qs[i], rs[i]!);
    };
    const oldFails = first(old, await tryAll(pg, old), (i) => worked[i] !== null);
    set("old", !oldFails, oldFails ?? "");
    const newFails = first(fresh, await tryAll(pg, fresh), () => false);
    set("new", !newFails, newFails ?? "");
    const lost = lostData(before, await shape(pg));
    set("kept", !lost.length, lost.map((l) => l.what).join(", "));

    // Now both releases really write, as they do side by side during the roll-out and after going back.
    for (const q of [...old, ...fresh, ...old]) await attempt(pg, true, () => send(pg, q.sql));
    let apart = "";
    for (const x of pairs) {
      const e = await attempt(pg, false, async () => {
        const { rows } = await pg.query<{ n: number }>(`SELECT count(*)::int AS n FROM ${x.table} WHERE ${x.a} IS DISTINCT FROM ${x.b}`);
        if (rows[0].n) apart = `${x.table}: ${x.a} and ${x.b} differ in ${rows[0].n} row${rows[0].n === 1 ? "" : "s"}`;
      });
      if (e) apart = `${x.table}: ${e}`;
    }
    set("agree", !apart, apart || (pairs.length ? "" : "no column is renamed"));

    let detail = "";
    for (const s of splitSql(p.contract)) detail ||= (await attempt(pg, true, () => runStatement(pg, s))) ?? "";
    set("later", !detail, detail);
    return !detail;
  });
  if (!go) return done();

  return scratch(pg, async () => {
    await loadSchema(pg, b.schema);
    const worked = await tryAll(pg, old);
    // One transaction for both, because now() stands still inside it and sample rows often use now().
    let target: Map<string, string> | null = null;
    await attempt(pg, false, async () => {
      if (!(await runFiles(pg, original))) target = await fingerprint(pg);
    });
    await runFiles(pg, files);
    for (const s of splitSql(p.contract)) await attempt(pg, true, () => runStatement(pg, s));
    const mine = await fingerprint(pg);
    const differ = target ? differences(target, mine) : ["the original migration does not run"];
    set("same", !differ.length, differ.slice(0, 3).join("; ").slice(0, 200));
    const untouched = untouchedWorkloads(b);
    const late = await tryAll(pg, old);
    return done(
      old.flatMap((q, i) => (late[i] !== null && worked[i] === null && untouched.has(q.workload) ? [{ workload: q.workload, query: q.name, sql: q.sql, release: "running" as const, error: late[i]! }] : [])),
    );
  });
}

/** Workloads that run the same image in both releases: nothing in this release moves them to the new columns. */
function untouchedWorkloads(b: Bundle): Set<string> {
  if (!b.running.trim() || !b.candidate.trim()) return new Set();
  const after = parseManifests("candidate", b.candidate);
  return new Set(
    parseManifests("running", b.running)
      .filter((o) => LONG_LIVED.has(o.kind) && after.some((x) => x.kind === o.kind && x.name === o.name && codeOf(x) === codeOf(o)))
      .map((o) => o.name),
  );
}
