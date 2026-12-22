import { MAX_QUERY_LENGTH, runQuery } from "@/lib/graphql";

export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as { query?: unknown } | null;
  if (typeof body?.query !== "string" || body.query.length > MAX_QUERY_LENGTH) {
    return Response.json({ errors: [{ message: "send a query string under 2000 characters" }] }, { status: 400 });
  }
  return Response.json(await runQuery(body.query));
}
