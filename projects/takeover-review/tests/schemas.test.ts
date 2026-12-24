import { expect, test } from "vitest";
import { splitSql } from "../src/core/load.ts";
import { cell, check, state } from "./helpers.ts";

const wanted = (result: Awaited<ReturnType<typeof check>>) => result.findings.map((f) => f.object).sort();

test("a pg_dump style file", async () => {
  const result = await check({ "schema.sql": `
--
-- PostgreSQL database dump
--
\\restrict abc
SET statement_timeout = 0;
SET check_function_bodies = false;
SELECT pg_catalog.set_config('search_path', '', false);
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA extensions;
CREATE FUNCTION public.current_org() RETURNS bigint LANGUAGE sql STABLE SECURITY DEFINER
    AS $$ SELECT organization_id FROM public.profiles WHERE id = auth.uid() $$;
ALTER FUNCTION public.current_org() OWNER TO app_owner;
CREATE TABLE public.organizations (id bigint NOT NULL, name character varying(40) NOT NULL);
CREATE SEQUENCE public.organizations_id_seq START WITH 1;
ALTER SEQUENCE public.organizations_id_seq OWNED BY public.organizations.id;
ALTER TABLE ONLY public.organizations ALTER COLUMN id SET DEFAULT nextval('public.organizations_id_seq'::regclass);
CREATE TABLE public.profiles (id uuid NOT NULL, organization_id bigint NOT NULL, email text);
CREATE TABLE public.projects (id integer NOT NULL, organization_id bigint NOT NULL, title text NOT NULL, slug text NOT NULL,
    CONSTRAINT projects_slug_check CHECK (slug ~ '^[a-z]+-[0-9]{2,4}$'::text));
CREATE TABLE public.licences (id integer NOT NULL, organization_id bigint NOT NULL, code text NOT NULL,
    CONSTRAINT licence_code CHECK (md5(code) = 'x'));
ALTER TABLE public.projects OWNER TO app_owner;
ALTER TABLE ONLY public.organizations ADD CONSTRAINT organizations_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.profiles ADD CONSTRAINT profiles_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.projects ADD CONSTRAINT projects_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.projects ADD CONSTRAINT projects_slug_key UNIQUE (slug);
ALTER TABLE ONLY public.licences ADD CONSTRAINT licences_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.profiles ADD CONSTRAINT profiles_org FOREIGN KEY (organization_id) REFERENCES public.organizations(id);
ALTER TABLE ONLY public.profiles ADD CONSTRAINT profiles_user FOREIGN KEY (id) REFERENCES auth.users(id);
ALTER TABLE ONLY public.projects ADD CONSTRAINT projects_org FOREIGN KEY (organization_id) REFERENCES public.organizations(id);
ALTER TABLE ONLY public.licences ADD CONSTRAINT licences_org FOREIGN KEY (organization_id) REFERENCES public.organizations(id);
ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.licences ENABLE ROW LEVEL SECURITY;
CREATE POLICY own ON public.organizations TO authenticated USING ((id = public.current_org()));
CREATE POLICY own ON public.profiles FOR SELECT TO authenticated USING ((organization_id = public.current_org()));
` });
  expect(result.failures).toEqual([]);
  expect(result.owner).toMatchObject({ table: "organizations", membership: "profiles" });
  expect(wanted(result)).toEqual(["projects"]);
  expect(state(result, "organizations", "member.read")).toBe("apart");
  expect(state(result, "licences", "member.read")).toBe("unchecked");
  expect(result.objects.find((o) => o.name === "licences")?.unfilled?.reason).toContain("licence_code");
});

test("composite keys, enums and a foreign key cycle", async () => {
  const result = await check({ "migrations/001_init.sql": `
create type plan as enum ('free', 'team');
create table workspaces (id serial primary key, plan plan not null, main_board integer);
create table workspace_members (workspace_id int references workspaces, user_id uuid references auth.users,
  role text not null check (role in ('viewer', 'admin')), primary key (workspace_id, user_id));
create table boards (workspace_id int not null references workspaces, number int not null, name varchar(12) not null,
  primary key (workspace_id, number));
alter table workspaces add foreign key (id, main_board) references boards (workspace_id, number);
create table cards (workspace_id int not null, board int not null, position int not null, due daterange,
  weight numeric(3,2) not null check (weight between 0.5 and 2), low int, high int, check (high > low),
  primary key (workspace_id, board, position), foreign key (workspace_id, board) references boards);
create table chickens (id int primary key, workspace_id int not null references workspaces, egg_id int not null);
create table eggs (id int primary key, chicken_id int not null references chickens deferrable initially deferred);
alter table chickens add foreign key (egg_id) references eggs deferrable;
create table sealed (id int primary key, workspace_id int not null references workspaces,
  state text not null constraint never_true check (length(state) > 5 and length(state) < 3));
`, "migrations/002_policies.sql": ["workspaces", "workspace_members", "boards", "cards", "chickens", "eggs", "sealed"]
      .map((t) => `alter table ${t} enable row level security;`).join("\n") + `
create function my_workspaces() returns setof int language sql stable security definer
  as 'select workspace_id from workspace_members where user_id = auth.uid()';
create policy p on workspaces using (id in (select my_workspaces()));
create policy p on workspace_members using (workspace_id in (select my_workspaces()));
create policy p on boards using (workspace_id in (select my_workspaces()));
create policy p on cards using (true) with check (workspace_id in (select my_workspaces()));
create policy p on chickens using (workspace_id in (select my_workspaces()));
create policy p on eggs using (exists (select from chickens c where c.id = chicken_id));
` });
  expect(result.failures).toEqual([]);
  expect(result.owner?.table).toBe("workspaces");
  expect(wanted(result)).toEqual(["cards"]);
  for (const name of ["boards", "chickens", "eggs"]) expect([name, state(result, name, "member.read")]).toEqual([name, "apart"]);
  expect(state(result, "sealed", "member.read")).toBe("unchecked");
  expect(result.objects.find((o) => o.name === "sealed")?.unfilled?.reason).toContain("never_true");
});

test("an app where the owner is the user and there is no customer table", async () => {
  const result = await check({ "supabase/migrations/1.sql": `
create table lists (id bigint generated by default as identity primary key,
  user_id uuid not null default auth.uid() references auth.users, title text not null);
create table todos (id bigint generated always as identity primary key, list_id bigint not null references lists on delete cascade,
  body text not null, done boolean not null default false);
create table shares (id uuid primary key default gen_random_uuid(), list_id bigint not null references lists, token bytea not null
  constraint token_size check (octet_length(token) = 9999));
alter table lists enable row level security;
alter table todos enable row level security;
alter table shares enable row level security;
create policy "own lists" on lists for all using (auth.uid() = user_id);
create policy "read todos" on todos for select using (exists (select 1 from lists l where l.id = list_id and l.user_id = auth.uid()));
create policy "write todos" on todos for update using (auth.role() = 'authenticated');
create policy "find todos" on todos for select to authenticated using (done = false);
` });
  expect(result.owner).toMatchObject({ table: "auth.users", label: "User", membership: null });
  expect(wanted(result)).toEqual(["todos"]);
  expect(state(result, "lists", "member.read")).toBe("apart");
  expect(state(result, "lists", "member.add")).toBe("apart");
  expect(state(result, "todos", "member.change")).toBe("reached");
  expect(state(result, "todos", "member.delete")).toBe("nobody");
  expect(state(result, "shares", "member.read")).toBe("unchecked");
  expect(result.objects.find((o) => o.name === "shares")?.unfilled?.reason).toContain("token_size");
});

test("a failed statement is listed with its line, and what depends on it is not checked", async () => {
  const result = await check({ "schema.sql": `create table shops (id int primary key);
create table staff (shop_id int references shops, user_id uuid references auth.users, primary key (shop_id, user_id));
create table orders (id int primary key, shop_id int references shops, place geography);
create table bills (id int primary key, shop_id int references shops);
alter table bills enable row level security;
create policy p on bills using (missing_function(shop_id));` });
  expect(result.failures.map((f) => [f.file, f.line, f.affects])).toEqual([["schema.sql", 3, "orders"], ["schema.sql", 6, "bills"]]);
  expect(result.failures[0]?.message).toContain("geography");
  expect(state(result, "orders", "member.read")).toBe("unchecked");
  expect(state(result, "bills", "member.read")).toBe("unchecked");
});

test("the reader's answers and own INSERT are used", async () => {
  const files = { "schema.sql": `create table shops (id int primary key);
create table staff (shop_id int references shops, user_id uuid references auth.users, primary key (shop_id, user_id));
create table codes (id int primary key, shop_id int references shops, code text not null constraint odd check (reverse(code) = 'zyx' || id));
create table memos (id int primary key, body text);` };
  const first = await check(files);
  expect(state(first, "codes", "member.read")).toBe("unchecked");
  expect(state(first, "memos", "member.read")).toBe("unchecked");
  const second = await check(files, {
    answers: { memos: "private" },
    inserts: { codes: "insert into codes (id, shop_id, code) values ({id}, {shop_id}, reverse('zyx' || {id}))" },
  });
  expect(wanted(second)).toEqual(["codes", "memos", "shops", "staff"]);
  expect(state(await check(files, { answers: { memos: "shared" } }), "memos", "member.read")).toBe("shared");
});

test("joining another customer counts, by adding a membership or by moving the own one", async () => {
  const join = await check({ "schema.sql": `create table clubs (id uuid primary key);
create table members (club_id uuid references clubs, user_id uuid references auth.users, primary key (club_id, user_id));
create table games (id uuid primary key, club_id uuid not null references clubs);
alter table clubs enable row level security;
alter table members enable row level security;
alter table games enable row level security;
create policy own on members for select using (user_id = auth.uid());
create policy sign_up on members for insert to authenticated with check (user_id = auth.uid());
create policy own on games using (club_id in (select club_id from members));` });
  expect(join.findings.map((f) => [f.object, f.ways])).toEqual([["members", ["member.add"]]]);
  const move = await check({ "schema.sql": `create table clubs (id uuid primary key);
create table profiles (id uuid primary key references auth.users, club_id uuid not null references clubs, name text);
alter table clubs enable row level security;
alter table profiles enable row level security;
create policy own on profiles using (id = auth.uid());` });
  expect(move.findings.map((f) => [f.object, f.ways])).toEqual([["profiles", ["member.add"]]]);
  expect(cell(move, "profiles", "member.add").sql).toMatch(/^update profiles set club_id = 'bbbbbbbb-/);
});

test("statements are split where Postgres would split them", () => {
  const parts = splitSql("a.sql", `-- a ; in a comment
create table a (b text default 'x;y');
create function f() returns text language sql as $body$ select ';' $body$; /* ; */
copy a (b) from stdin;
one;two
\\.
select E'it\\'s;', ";" from a`);
  expect(parts.map((p) => [p.line, p.sql.slice(0, 15)])).toEqual([[2, "create table a ("], [3, "create function"], [7, "select E'it\\'s;"]].map(([l, t]) => [l, String(t).slice(0, 15)]));
});
