import { newsSitemap } from "@/lib/seo";

export function GET() {
  return new Response(newsSitemap(), { headers: { "content-type": "application/xml; charset=utf-8" } });
}
