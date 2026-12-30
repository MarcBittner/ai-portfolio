import { describe, expect, it } from "vitest";
import { checkEnv, DUTIES, InputError, review, statements, teamNote, verdict } from "../src/review";
import { REPAIRED, SAMPLE } from "../src/sample";

const all = new Set<string>(DUTIES.map(([id]) => id));
const ids = (sql: string) => review({ sql, env: "", vercel: "" }).filter((f) => f.severity !== "note").map((f) => f.id);
const table = "create table t (id int, email text); create table audit_log (id int); alter table audit_log enable row level security;";

describe("the sample product", () => {
  it("is refused, naming the exposed table and key", () => {
    const found = review(SAMPLE);
    expect(verdict(found, all)).toBe("Do not ship");
    expect(found.filter((f) => f.severity === "blocker").map((f) => f.id)).toEqual([
      "open:teacher_profiles:read_profiles",
      "rls:workshop_signups",
      "browser:NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY",
    ]);
  });
  it("passes once repaired, but only with every duty confirmed", () => {
    const found = review(REPAIRED);
    expect(found.filter((f) => f.severity !== "note")).toEqual([]);
    expect(verdict(found, all)).toBe("Ready to ship");
    expect(verdict(found, new Set())).toBe("Not ready");
    expect(teamNote(found, all)).toContain("Release decision: Ready to ship");
  });
});

describe("SQL reading", () => {
  it("is not fooled by a commented-out or quoted repair", () => {
    expect(ids(`${table} -- alter table t enable row level security;`)).toContain("rls:t");
    expect(ids(`${table} /* alter table t enable row level security; */ select 'x; alter table t enable row level security';`)).toContain("rls:t");
  });
  it("keeps a function body in one statement and asks for a search path", () => {
    const fn = "create function f() returns int language sql security definer as $$ select 1; $$;";
    expect(statements(fn)).toHaveLength(1);
    expect(ids(fn)).toEqual(["definer:f"]);
    expect(ids(fn.replace("definer", "definer set search_path = ''"))).toEqual([]);
  });
  it("flags a public write rule and a rule that trusts user_metadata", () => {
    const on = `${table} alter table public.t enable row level security;`;
    expect(ids(`${on} create policy w on public.t for insert with check (true);`)).toEqual(["open:t:w"]);
    expect(ids(`${on} create policy r on t for select using ((auth.jwt() -> 'user_metadata' ->> 'role') = 'admin');`)).toEqual(["metadata:t:r"]);
  });
});

describe("secrets and wrong input", () => {
  it("never repeats a pasted value", () => {
    const value = ["sk", "live", "abc123def456"].join("_");
    const found = checkEnv(`VITE_STRIPE=${value}\nOTHER_KEY=${value}`);
    expect(found.map((f) => f.severity)).toEqual(["blocker", "medium"]);
    expect(JSON.stringify(found)).not.toContain(value);
  });
  it("names the field that is wrong", () => {
    const field = (inputs: Parameters<typeof review>[0]) => {
      try {
        review(inputs);
      } catch (e) {
        return (e as InputError).field;
      }
    };
    expect(field({ sql: "", env: "", vercel: "" })).toBe("sql");
    expect(field({ sql: "hello", env: "", vercel: "" })).toBe("sql");
    expect(field({ sql: "", env: "", vercel: "{nope" })).toBe("vercel");
    expect(field({ sql: "", env: "", vercel: '{"headers": 3}' })).toBe("vercel");
  });
});
