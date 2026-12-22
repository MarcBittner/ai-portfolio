import { isEdition } from "@/lib/editions";
import { rssFeed } from "@/lib/seo";

export async function GET(_request: Request, { params }: { params: Promise<{ edition: string }> }) {
  const { edition } = await params;
  if (!isEdition(edition)) return new Response("not found", { status: 404 });
  return new Response(rssFeed(edition), { headers: { "content-type": "application/rss+xml; charset=utf-8" } });
}
