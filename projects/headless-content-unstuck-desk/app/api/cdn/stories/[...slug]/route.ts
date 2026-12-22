import { deliver } from "@/lib/content";
import { query } from "@/lib/query";

export async function GET(req: Request, ctx: { params: Promise<{ slug: string[] }> }) {
  const { slug } = await ctx.params;
  const reply = deliver(slug.join("/"), query(req.url));
  return Response.json(reply.body, { status: reply.status });
}
