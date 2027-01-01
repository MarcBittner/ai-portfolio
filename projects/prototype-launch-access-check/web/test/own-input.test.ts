import { describe, expect, it } from "vitest";
import { runCheck } from "../src/engine/run";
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

describe("SQL somebody pastes", () => {
  it("fills empty tables itself, guesses strictly and asks for a confirmation", async () => {
    const { base, after } = await repaired(`create type mood as enum ('good','bad');
      create table teams (id serial primary key, owner_id uuid references auth.users, name text not null unique, mood mood not null, size int check (size between 2 and 9));
      create table team_notes (id bigserial primary key, team_id int not null references teams, body text not null, kind text not null check (kind in ('memo','plan')));`);
    expect(base.agreement.confirmed).toBe(false);
    expect(base.agreement.rules.team_notes.link).toEqual({ steps: [{ column: "team_id", table: "teams", key: "id" }], owner: "owner_id" });
    expect(row(base.report, "team_notes", "visitor")).toBe("LLLL");
    expect(clean(after)).toEqual([]);
  });

  it("does not trust what people write into their own account", async () => {
    const sql = `${NOTES}
      create policy own on notes for all using (auth.uid() = user_id);
      create policy admins on notes for select using ((auth.jwt() -> 'user_metadata' ->> 'role') = 'admin');`;
    const base = await check(sql);
    const forged = base.report.findings.find((f) => f.kind === "leak")!;
    expect(row(base.report, "notes", "educator")).toBe("kkkk");
    expect(forged.title).toContain("role = admin");
    expect(forged.title).toContain("can read other rows in notes");
    const { after } = await repaired(sql);
    expect(clean(after)).toEqual([]);
  });

  it("finds a row that can be changed without being seen", async () => {
    const r = await check(`${NOTES}
      create policy r on notes for select using (auth.uid() = user_id);
      create policy i on notes for insert with check (auth.uid() = user_id);
      create policy u on notes for update using (true) with check (true);
      create policy d on notes for delete to authenticated using (true);`);
    expect(row(r.report, "notes", "visitor")).toBe("kkLk");
    expect(row(r.report, "notes", "educator")).toBe("kkLL");
    expect(r.report.findings[0].evidence.said).toMatch(/without a filter/);
  });

  it("sees through a simple view that can be written to", async () => {
    const { base, after } = await repaired(`${NOTES}
      create policy own on notes for all using (auth.uid() = user_id);
      create view note_list as select id, user_id, body from notes;`);
    expect(row(base.report, "note_list", "visitor")).toBe("LLLL");
    expect(after.report.findings.map((f) => f.title)).toEqual(["Staff cannot read rows in notes that the agreement gives them"].slice(1));
  });

  it("blames the table behind a view before it blames the agreement", async () => {
    const sql = (using: string) => `${NOTES} create policy r on notes for select using (${using});
      create view note_list with (security_invoker = true) as select id, user_id, body from notes;`;
    const view = async (s: string, a: Agreement | null = null) => (await check(s, a)).report.findings.find((f) => f.table === "note_list")!;
    const open = await view(sql("true"));
    expect(open.clash).toBeUndefined();
    expect(open.why).toMatch(/Repair notes first/);
    // Everybody may read the table, nobody may read the view over it: only the agreement can settle that.
    const { agreement } = await check(sql("true"));
    agreement.rules.notes.scopes.visitor.read = "all";
    const clash = await view(sql("true"), agreement);
    expect(clash.clash).toBe(true);
    expect(clash.why).toMatch(/contradicts itself/);
  });

  it("shows that a same-school rule opens one educator's row to another", async () => {
    const r = await check(`create table members (id uuid primary key references auth.users, school text not null, full_name text);
      alter table members enable row level security;
      create function my_school() returns text language sql stable security definer as 'select school from public.members where id = auth.uid()';
      create policy colleagues on members for select to authenticated using (school = my_school());`);
    expect(r.report.cells.find((c) => c.role === "educator" && c.action === "read")!.status).toBe("leak");
  });

  it("says when rules run in a circle", async () => {
    const r = await check(`create table members (user_id uuid references auth.users, club int, primary key (user_id, club));
      alter table members enable row level security;
      create policy m on members using (club in (select club from members where user_id = auth.uid()));`);
    const f = r.report.findings.find((x) => x.role === "educator")!;
    expect(f.kind).toBe("lockout");
    expect(f.why).toMatch(/infinite recursion/);
  });

  it("follows membership tables", async () => {
    const { base, after } = await repaired(`create table schools (id uuid primary key default gen_random_uuid(), name text not null);
      create table school_members (school_id uuid references schools, user_id uuid references auth.users, primary key (school_id, user_id));
      create table rosters (id uuid primary key default gen_random_uuid(), school_id uuid not null references schools, student_name text not null);
      insert into auth.users (id) values ('00000000-0000-4000-8000-000000000001'), ('00000000-0000-4000-8000-000000000002');
      insert into schools (id, name) values ('10000000-0000-4000-8000-000000000001', 'A'), ('10000000-0000-4000-8000-000000000002', 'B');
      insert into school_members values ('10000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001'), ('10000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002');`);
    expect(base.agreement.rules.rosters.link).toEqual({ steps: [{ column: "school_id", table: "school_members", key: "school_id" }], owner: "user_id" });
    expect(clean(after)).toEqual([]);
  });
});
