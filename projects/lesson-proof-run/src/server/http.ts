import { type Db, connect } from "../pipeline/db.ts";

const g = globalThis as { lessonDb?: Db };
export const db = () => (g.lessonDb ??= connect(process.env.DATABASE_URL, 8));

/** An error the visitor may read. Never 502 or 504: those belong to the servers in front of the app. */
export class Problem extends Error {
  constructor(readonly status: 409 | 422 | 424, message: string) { super(message); }
}

export function route<A extends unknown[]>(f: (...a: A) => Promise<unknown>) {
  return async (...a: A): Promise<Response> => {
    try {
      return Response.json(await f(...a), { headers: { "cache-control": "no-store" } });
    } catch (e) {
      if (e instanceof Problem) return Response.json({ error: e.message }, { status: e.status });
      console.error(e);
      return Response.json({ error: "Something went wrong here. Try again." }, { status: 500 });
    }
  };
}

const MAX_BODY = 800_000;

/** Reads a JSON body, and stops reading when it is too large. */
export async function jsonBody(req: Request): Promise<Record<string, unknown>> {
  const tooLarge = () => new Problem(422, "The text is too large. Paste one lesson, up to 200 KB.");
  if (Number(req.headers.get("content-length") ?? 0) > MAX_BODY) throw tooLarge();
  const chunks: Uint8Array[] = [];
  let size = 0;
  if (req.body) for await (const c of req.body as unknown as AsyncIterable<Uint8Array>) {
    size += c.length;
    if (size > MAX_BODY) throw tooLarge();
    chunks.push(c);
  }
  try {
    const v: unknown = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    if (typeof v === "object" && v !== null && !Array.isArray(v)) return v as Record<string, unknown>;
  } catch { /* answered below */ }
  throw new Problem(422, "The request is not a JSON object.");
}

export function childNumber(x: string): number {
  const n = Number(x);
  if (!Number.isInteger(n) || n < 1 || n > 40) throw new Problem(422, "Children are numbered 1 to 40.");
  return n;
}
