import { NotPublishable, StaleRevision } from "./store";
import { InvalidComic } from "./validate";

export async function body(req: Request): Promise<Record<string, unknown>> {
  const raw = await req.text();
  if (raw.length > 64_000) throw new InvalidComic("Request is too large");
  try {
    return (JSON.parse(raw) ?? {}) as Record<string, unknown>;
  } catch {
    throw new InvalidComic("Body must be JSON");
  }
}

export function failure(err: unknown): Response {
  if (err instanceof StaleRevision) return Response.json({ error: err.message, current: err.current }, { status: 409 });
  if (err instanceof NotPublishable) return Response.json({ error: err.message, issues: err.issues }, { status: 422 });
  if (err instanceof InvalidComic) return Response.json({ error: err.message }, { status: 400 });
  throw err;
}
