import { buildContext } from "@/lib/context";
import { sharedStore } from "@/lib/db";
import { getApollo } from "@/lib/graphql";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const auth = request.headers.get("authorization") ?? "";
  const token = auth.replace(/^Bearer\s+/i, "").trim() || null;
  let body: { query?: unknown; variables?: unknown; operationName?: unknown };
  try {
    body = (await request.json()) as typeof body;
  } catch {
    return Response.json({ errors: [{ message: "Request body must be JSON." }] }, { status: 400 });
  }
  if (typeof body.query !== "string") {
    return Response.json({ errors: [{ message: "Missing GraphQL query." }] }, { status: 400 });
  }
  const store = await sharedStore();
  const context = await buildContext(store, token, new Date());
  const server = await getApollo();
  const result = await server.executeOperation(
    {
      query: body.query,
      variables:
        body.variables && typeof body.variables === "object"
          ? (body.variables as Record<string, unknown>)
          : undefined,
      operationName: typeof body.operationName === "string" ? body.operationName : undefined,
    },
    { contextValue: context },
  );
  if (result.body.kind !== "single") {
    return Response.json({ errors: [{ message: "Unexpected incremental result." }] }, { status: 500 });
  }
  return Response.json(result.body.singleResult);
}

export async function GET() {
  return Response.json({ ok: true, endpoint: "POST /api/graphql" });
}
