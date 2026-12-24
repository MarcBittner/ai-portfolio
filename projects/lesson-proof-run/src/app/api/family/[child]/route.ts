import { familyOf } from "@/pipeline/night.ts";
import { readAsFamily } from "@/pipeline/refusals.ts";
import { childNumber, db, route } from "@/server/http.ts";

export const GET = route(async (_: Request, { params }: { params: Promise<{ child: string }> }) => {
  const child = childNumber((await params).child);
  const seen = await readAsFamily(db(), familyOf(child));
  const { rows } = await db().query("select count(*) as all, count(*) filter (where status = 'published') as published from lesson");
  return { child, seen: seen.map((l) => ({ id: l.id, child: l.child_id })), all: rows[0].all, published: rows[0].published };
});
