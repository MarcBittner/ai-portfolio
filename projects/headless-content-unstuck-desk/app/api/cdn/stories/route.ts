import { deliver } from "@/lib/content";
import { query } from "@/lib/query";

export function GET(req: Request) {
  const reply = deliver(null, query(req.url));
  return Response.json(reply.body, { status: reply.status });
}
