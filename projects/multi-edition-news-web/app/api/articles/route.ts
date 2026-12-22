import { frontPage } from "@/lib/content";
import { isEdition } from "@/lib/editions";
import { toApiArticle } from "@/lib/graphql";

export function GET(request: Request) {
  const edition = new URL(request.url).searchParams.get("edition") ?? "us";
  if (!isEdition(edition)) return Response.json({ error: "unknown edition" }, { status: 400 });
  return Response.json({ edition, articles: frontPage(edition).map(toApiArticle) });
}
