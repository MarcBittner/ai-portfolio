import { PGlite } from "@electric-sql/pglite";
import * as fc from "fast-check";
import { afterAll, beforeAll, expect, test } from "vitest";
import { defaults } from "../src/core/job.ts";
import { review } from "../src/core/review.ts";
import { extensions } from "../src/extensions.ts";

/** A random app: every table hangs on the customer table or on a table before it, and has a correct policy. */
interface Spec { parent: number; key: "uuid" | "integer" | "text"; style: "all" | "each"; extra: boolean }
const spec = fc.record<Spec>({ parent: fc.nat(), key: fc.constantFrom("uuid", "integer", "text"), style: fc.constantFrom("all", "each"), extra: fc.boolean() });

function schema(specs: Spec[], open: number | null, how: "off" | "true"): string {
  const parents = specs.map((s, i) => (i === 0 ? 0 : s.parent % (i + 1))); // 0 is the customer table
  const type = (n: number): string => (n === 0 ? "uuid" : specs[n - 1]!.key);
  const rule = (n: number): string => { // for table n, in terms of its own row
    const parent = parents[n - 1]!;
    return parent === 0 ? `t${n}.up in (select mine())` : `exists (select 1 from t${parent} where t${parent}.id = t${n}.up and ${rule(parent)})`;
  };
  return `create table firms (id uuid primary key, name text not null);
create table members (firm_id uuid references firms, user_id uuid references auth.users, primary key (firm_id, user_id));
create function mine() returns setof uuid language sql stable security definer as 'select firm_id from members where user_id = auth.uid()';
alter table firms enable row level security;
alter table members enable row level security;
create policy p on firms to authenticated using (id in (select mine()));
create policy p on members to authenticated using (firm_id in (select mine()));
${specs.map((s, i) => {
    const n = i + 1;
    const parent = parents[i]!;
    const own = open === i ? "true" : rule(n);
    const policies = s.style === "all" ? [`create policy p on t${n} to authenticated using (${own}) with check (${own});`]
      : ["select", "insert", "update", "delete"].map((c) => `create policy p_${c} on t${n} for ${c} to authenticated ${c === "insert" ? "with check" : "using"} (${own});`);
    const guarded = open === i && how === "off" ? [] : [`alter table t${n} enable row level security;`, ...policies];
    return `create table t${n} (id ${s.key} primary key, up ${type(parent)} not null references ${parent === 0 ? "firms" : `t${parent}`}, ${s.extra ? "score numeric(4,1) not null check (score between 1 and 5), " : ""}label text);\n${guarded.join("\n")}`;
  }).join("\n")}`;
}

let db: PGlite;
beforeAll(async () => { db = await PGlite.create({ extensions }); });
afterAll(() => db.close());

async function reached(sql: string): Promise<string[]> {
  const result = await review({ app: "random", files: { "schema.sql": sql }, options: defaults() }, db);
  // One Postgres serves all runs, so everything a run made is taken away again.
  await db.exec(`reset all; drop owned by anon, authenticated, service_role cascade; drop role anon, authenticated, service_role;
    drop schema public, auth, extensions cascade; create schema public;`);
  if (result.failures.length || result.stopped || result.objects.some((o) => o.unfilled)) {
    throw new Error(JSON.stringify([result.failures, result.stopped, result.objects.map((o) => o.unfilled)]));
  }
  return result.findings.map((f) => f.object);
}

test("correct policies are never reached, and the same schema with one policy taken away always is", async () => {
  await fc.assert(fc.asyncProperty(fc.array(spec, { minLength: 1, maxLength: 5 }), fc.nat(), fc.constantFrom("off" as const, "true" as const), async (specs, pick, how) => {
    const open = pick % specs.length;
    expect(await reached(schema(specs, null, how))).toEqual([]);
    // Policies of tables below ask the open table, but they still compare the customer themselves.
    expect(await reached(schema(specs, open, how))).toEqual([`t${open + 1}`]);
  }), { numRuns: 30, endOnFailure: true });
});
