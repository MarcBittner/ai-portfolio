import { revalidatePath } from "next/cache";
import { addCorrection } from "@/lib/corrections";
import { EDITION_KEYS } from "@/lib/editions";

export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as { slug?: unknown; note?: unknown } | null;
  if (typeof body?.slug !== "string" || typeof body.note !== "number") {
    return Response.json({ error: "slug and note are required" }, { status: 400 });
  }
  try {
    const corrections = addCorrection(body.slug, body.note);
    for (const edition of EDITION_KEYS) revalidatePath(`/${edition}/${body.slug}`);
    return Response.json({ corrections });
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 400 });
  }
}
