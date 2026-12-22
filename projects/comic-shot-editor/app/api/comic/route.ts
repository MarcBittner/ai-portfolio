import { body, failure } from "@/lib/http";
import { store } from "@/lib/store";

export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({ ...store().draft(), episodes: store().episodes().length });
}

export async function PUT(req: Request) {
  try {
    const { baseRevision, comic } = await body(req);
    return Response.json(store().save(baseRevision, comic));
  } catch (err) {
    return failure(err);
  }
}
