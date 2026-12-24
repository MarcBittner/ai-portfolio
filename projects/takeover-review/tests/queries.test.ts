import { expect, test } from "vitest";
import type { QueryResult } from "../src/core/types.ts";
import { check } from "./helpers.ts";

const schema = `create table shops (id uuid primary key);
create table staff (shop_id uuid references shops, user_id uuid references auth.users, primary key (shop_id, user_id));
create table orders (id uuid primary key, shop_id uuid not null references shops, total int not null);`;

const route = (body: string) => `import { sql, pool } from "./db";
import { getSession } from "./session";
export async function GET(req: Request, { params }: { params: { id: string } }) {
  const session = await getSession();
${body}
}`;

async function states(bodies: Record<string, string>) {
  const files = Object.fromEntries(Object.entries(bodies).map(([name, body]) => [`app/${name}/route.ts`, route(body)]));
  const result = await check({ "schema.sql": schema, ...files });
  return Object.fromEntries(result.queries.map((q) => [q.file.split("/")[1]!, q])) as Record<string, QueryResult>;
}

test("two that look alike: compared with the session later, and a renamed value that is not", async () => {
  const found = await states({
    compared: `  const wanted = params.id;
  const [order] = await sql\`select * from orders where id = \${wanted}\`;
  if (order.shop_id !== session.shopId) return new Response(null, { status: 404 });
  return Response.json(order);`,
    renamed: `  const { id } = params;
  const mine = id;
  const [order] = await sql\`select * from orders where id = \${mine}\`;
  if (!order) return new Response(null, { status: 404 });
  return Response.json(order);`,
  });
  expect(found.compared?.state).toBe("unchecked");
  expect(found.renamed?.state).toBe("reached");
  expect(found.renamed?.values[0]).toMatchObject({ expression: "mine", origin: "request", from: "params" });
  expect(found.renamed?.rows[0]?.id).toMatch(/^bbbbbbbb-/);
});

test("other ways to write the same query", async () => {
  const found = await states({
    pool: `  const { rows } = await pool.query("select total from orders where id = $1", [params.id]);
  return Response.json(rows);`,
    write: `  const body = await req.json();
  await sql\`update orders set total = \${body.total} where id = \${params.id}\`;`,
    scoped: `  await sql\`delete from orders where id = \${params.id} and shop_id = \${session.shopId}\`;`,
    guarded: `  const shopId = params.id;
  await requireMember(shopId);
  return Response.json(await sql\`select * from orders where shop_id = \${shopId}\`);`,
    joined: `  return Response.json(await pool.query("select * from orders where id = '" + params.id + "'"));`,
    earlier: `  const [mine] = await sql\`select shop_id from staff where user_id = \${session.userId}\`;
  return Response.json(await sql\`select * from orders where shop_id = \${mine.shop_id}\`);`,
    orm: `  return Response.json(await prisma.order.findMany({ where: { id: params.id } }));`,
    shared: `  return Response.json(await sql\`select count(*) from orders\`);`,
  });
  const states_ = Object.fromEntries(Object.entries(found).map(([name, q]) => [name, q.state]));
  expect(states_).toEqual({
    pool: "reached", write: "reached", scoped: "apart", guarded: "unchecked", joined: "unread",
    earlier: "apart", orm: "unread", shared: "unchecked",
  });
});
