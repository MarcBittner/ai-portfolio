import { expect, test } from "vitest";
import { cell, check, state } from "./helpers.ts";

const schema = (policies: string, more = "") => `create table users (id uuid primary key, email text not null unique, password_hash text);
create table shops (id uuid primary key);
create table staff (shop_id uuid references shops, user_id uuid references users, primary key (shop_id, user_id));
create table orders (id uuid primary key, shop_id uuid not null references shops, title text not null);
create table invites (id uuid primary key, shop_id uuid not null references shops, token text not null);
create function my_shops() returns setof uuid language sql stable security definer as $$ select shop_id from staff where user_id = auth.uid() $$;
alter table users enable row level security;
alter table shops enable row level security;
alter table staff enable row level security;
alter table orders enable row level security;
alter table invites enable row level security;
create policy own on staff for select using (user_id = auth.uid());
create policy sees on orders for select using (shop_id in (select my_shops()));
create policy adds on orders for insert with check (shop_id in (select my_shops()));
${policies}
${more}`;
const good = "create policy changes on orders for update using (shop_id in (select my_shops()));";

test("a row pushed over to the other customer counts, and the fix for it holds", async () => {
  const files = { "schema.sql": schema("create policy changes on orders for update using (shop_id in (select my_shops())) with check (true);") };
  const result = await check(files);
  expect(result.findings.map((f) => [f.object, f.ways])).toEqual([["orders", ["member.add"]]]);
  expect(cell(result, "orders", "member.add").sql).toMatch(/^update orders set shop_id = 'bbbbbbbb-/);
  expect(result.findings[0]?.cause).toContain('"changes"');
  expect((await check(files, { fix: result.findings[0]!.fix!.text })).findings).toEqual([]);
  expect((await check({ "schema.sql": schema(good) })).findings).toEqual([]);
});

test("a table that nobody may read can still be emptied", async () => {
  const result = await check({ "schema.sql": schema(good, `create table codes (id uuid primary key, shop_id uuid references shops, code text);
revoke select on codes from anon, authenticated;`) });
  expect(state(result, "codes", "member.read")).toBe("nobody");
  expect(state(result, "codes", "member.delete")).toBe("reached");
  expect(cell(result, "codes", "member.delete").sql).toBe("delete from codes");
});

test("a suggested fix that does not stop the attempt is not suggested", async () => {
  const result = await check({ "schema.sql": schema(good, "create policy joins on staff for insert to authenticated with check (user_id = auth.uid());") });
  expect(result.findings.map((f) => [f.object, f.ways, f.fix])).toEqual([["staff", ["member.add"], null]]);
});

const route = (body: string) => `import { sql } from "./db";
import { getSession } from "./session";
export async function POST(request: Request, { params }: { params: { id: string } }) {
${body}
}`;

test("server queries: what looks like a hole and is not, and what is one", async () => {
  const result = await check({
    "schema.sql": schema(good),
    "app/login/route.ts": route("const { email, password } = await request.json();\n  const [user] = await sql`select id, password_hash from users where email = ${email}`;\n  return Response.json(await verify(password, user));"),
    "app/join/route.ts": route("const { token } = await request.json();\n  return Response.json(await sql`select * from invites where token = ${token}`);"),
    "app/later/route.ts": route("const session = await getSession();\n  const [order] = await sql`select * from orders where id = ${params.id}`;\n  const [mine] = await sql`select 1 from staff where shop_id = ${order.shop_id} and user_id = ${session.userId}`;\n  return mine ? Response.json(order) : new Response(null, { status: 404 });"),
    "app/logged/route.ts": route("const session = await getSession();\n  const [order] = await sql`select * from orders where id = ${params.id}`;\n  await sql`insert into orders (id, shop_id, title) values (${crypto.randomUUID()}, ${session.shopId}, ${order.title})`;\n  return Response.json(order);"),
    "app/open/route.ts": route("return Response.json(await sql`select * from orders where id = ${params.id}`);"),
    "app/either/route.ts": route("const session = await getSession();\n  const { q } = await request.json();\n  return Response.json(await sql`select * from orders where title = ${q} or shop_id = ${session.shopId}`);"),
  });
  const first = (name: string) => result.queries.find((q) => q.file === `app/${name}/route.ts`)!;
  expect(first("login")).toMatchObject({ state: "unchecked", reason: expect.stringContaining("email") });
  expect(first("join")).toMatchObject({ state: "unchecked", reason: expect.stringContaining("token") });
  expect(first("later")).toMatchObject({ state: "unchecked", reason: expect.stringContaining("line 6") });
  expect(first("logged").state).toBe("reached");
  const finding = (name: string) => result.findings.find((f) => f.object === `app/${name}/route.ts`)!;
  expect(finding("open").sees).toBe("Anyone who can call /open can see orders of another shop by sending its id.");
  expect(finding("logged").sees).toMatch(/^Any signed-in member of one shop can see orders/);
  expect(finding("either").sees).toContain("by sending its value");

  const fixed = await check({ "schema.sql": schema(good), "app/either/route.ts": finding("either").fix!.text });
  expect(fixed.queries.map((q) => q.state)).toEqual(["apart"]);
});
