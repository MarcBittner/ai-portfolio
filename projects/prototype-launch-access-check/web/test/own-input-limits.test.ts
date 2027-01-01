import { describe, expect, it } from "vitest";
import { runCheck, SqlError } from "../src/engine/run";
import { writeRepair } from "../src/engine/repair";
import type { Agreement } from "../src/engine/types";
import { row } from "./read";

const check = (sql: string, agreement: Agreement | null = null, repair?: string) => runCheck({ sql, agreement, autoGrant: true, repair });
const repaired = async (sql: string, agreement: Agreement | null = null) => {
  const base = await check(sql, agreement);
  const repair = writeRepair(base.schema, base.agreement, base.report).sql;
  return { base, repair, after: await check(sql, base.agreement, repair) };
};
const clean = (r: Awaited<ReturnType<typeof check>>) =>
  [...r.report.cells, ...r.report.extras].filter((c) => c.status !== "kept").map((c) => `${c.table} ${c.role} ${"action" in c ? c.action : c.label} ${c.status} ${c.reason}`);

const NOTES = `create table notes (id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users, body text not null);
alter table notes enable row level security;`;

describe("SQL at the edge of what can be tried", () => {
  it("leaves what it cannot know open instead of passing it", async () => {
    const r = await check(`${NOTES} create policy own on notes for all using (auth.uid() = user_id);
      create function all_notes() returns setof notes language sql security definer as 'select * from notes';
      insert into storage.buckets (id, name, public) values ('slips', 'slips', true);
      create policy files on storage.objects for select using (true);`);
    expect(r.report.questions.map((q) => q.id)).toEqual(["function all_notes()", "bucket slips", "file rules"]);
  });

  it("does not call a promise kept when no row could be made to try it", async () => {
    const r = await check(`create table odd (id int primary key, code text not null check (length(code) = 31 and code ~ '^Z+$'), user_id uuid references auth.users);
      alter table odd enable row level security;`);
    const cell = r.report.cells.find((c) => c.role === "educator" && c.action === "read")!;
    expect(cell.status).toBe("unproven");
    expect(cell.reason).toMatch(/Add an insert for this table/);
  });

  it("reads what pg_dump writes", async () => {
    const r = await check(`\\restrict x
SET statement_timeout = 0;
SELECT pg_catalog.set_config('search_path', '', false);
CREATE EXTENSION IF NOT EXISTS "pg_graphql" WITH SCHEMA "graphql";
CREATE TABLE IF NOT EXISTS "public"."Notes" ("id" "uuid" DEFAULT "extensions"."uuid_generate_v4"() NOT NULL, "user_id" "uuid" NOT NULL, "Body" "text");
ALTER TABLE "public"."Notes" OWNER TO "postgres";
ALTER TABLE ONLY "public"."Notes" ADD CONSTRAINT "Notes_pkey" PRIMARY KEY ("id");
ALTER TABLE ONLY "public"."Notes" ADD CONSTRAINT "n_fk" FOREIGN KEY ("user_id") REFERENCES "auth"."users"("id");
ALTER TABLE "public"."Notes" ENABLE ROW LEVEL SECURITY;
CREATE POLICY "own" ON "public"."Notes" USING (("auth"."uid"() = "user_id"));
GRANT ALL ON TABLE "public"."Notes" TO "anon";
ALTER DEFAULT PRIVILEGES FOR ROLE "postgres" IN SCHEMA "public" GRANT ALL ON TABLES TO "service_role";`);
    expect(r.report.skipped).toHaveLength(1);
    expect(row(r.report, "Notes", "educator")).toBe("kkkk");
    expect(row(r.report, "Notes", "staff")).toBe("Xkkk");
  });

  it("keeps an on-signup trigger working after the repair", async () => {
    const { after } = await repaired(`create table profiles (id uuid primary key references auth.users, role text not null default 'member');
      create function public.handle_new_user() returns trigger language plpgsql security definer set search_path = '' as $$
        begin insert into public.profiles (id) values (new.id); return new; end $$;
      create trigger on_signup after insert on auth.users for each row execute function public.handle_new_user();`);
    expect(clean(after)).toEqual([]);
    expect(after.report.questions).toEqual([]);
  });

  it("has the crypto functions a migration may ask for", async () => {
    const r = await check("create table codes (id uuid primary key default gen_random_uuid(), code text default encode(extensions.gen_random_bytes(4), 'hex'));");
    expect(r.report.cells).toHaveLength(12);
  });

  it("names the line that Postgres refuses, in the SQL or in the repair", async () => {
    await expect(check("create table a (id int);\n\ncreate tabel b (id int);")).rejects.toMatchObject({ where: "prototype", line: 3 });
    await expect(check("create table a (id int);", null, "\nalter table nope enable row level security;")).rejects.toMatchObject({ where: "repair", line: 2 });
    await expect(check("   -- nothing")).rejects.toBeInstanceOf(SqlError);
    await expect(check("select 1")).rejects.toThrow(/nothing to try/);
    await expect(check("x".repeat(400_001))).rejects.toThrow(/limit/);
    await expect(check("create table a (id int);\nCOPY a (id) FROM stdin;\n1\n\\.\n")).rejects.toThrow(/INSERT/);
  });
});
