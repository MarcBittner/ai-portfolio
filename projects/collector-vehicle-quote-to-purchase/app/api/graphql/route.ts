import { runGraphQL } from "@/lib/graphql";
import { NO_STORE, readBody } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await readBody(request);
  if (typeof body.query !== "string" || !body.query.trim()) {
    return Response.json({ error: "query_required" }, { status: 400, headers: NO_STORE });
  }
  const variables = body.variables && typeof body.variables === "object" ? (body.variables as Record<string, unknown>) : undefined;
  const result = await runGraphQL(body.query, variables);
  return Response.json(result, { headers: NO_STORE });
}
