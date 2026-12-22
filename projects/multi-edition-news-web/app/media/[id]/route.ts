import { artSvg } from "@/lib/art";
import { ARTICLES } from "@/lib/content";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!ARTICLES.some((a) => a.slug === id)) return new Response("not found", { status: 404 });
  return new Response(artSvg(id), {
    headers: { "content-type": "image/svg+xml", "cache-control": "public, max-age=31536000, immutable" },
  });
}
