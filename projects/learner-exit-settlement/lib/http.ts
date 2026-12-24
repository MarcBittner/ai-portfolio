/** What every route shares: who is asking, how much they may send, and which status a refusal gets. */
import { Refusal } from "./engine";
import { createWorkspace, touch } from "./workspace";

const COOKIE = "settle_ws";
const MAX_BODY = 20_000;
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

const cookieOf = (req: Request): string | null => {
  const v = req.headers.get("cookie")?.split(/;\s*/).find((c) => c.startsWith(`${COOKIE}=`))?.slice(COOKIE.length + 1);
  return v && UUID.test(v) ? v : null;
};
export function cookieFor(req: Request, ws: string): string {
  const secure = (req.headers.get("x-forwarded-proto") ?? new URL(req.url).protocol).startsWith("https");
  return `${COOKIE}=${ws}; Path=/; HttpOnly; SameSite=Lax; Max-Age=21600${secure ? "; Secure" : ""}`;
}

/** The workspace of this visitor, or a new one with the sample when the server does not know them. */
export async function visitor(req: Request): Promise<{ ws: string; fresh: boolean }> {
  const ws = cookieOf(req);
  if (ws && (await touch(ws))) return { ws, fresh: false };
  return { ws: await createWorkspace(), fresh: true };
}
/** For a change to one case: a new workspace would not hold the numbers the reader is looking at. */
export async function known(req: Request): Promise<string> {
  const ws = cookieOf(req);
  if (ws && (await touch(ws))) return ws;
  throw new Refusal("The server restarted or this visit is over six hours old. Nothing was changed. The sample data is loaded again.", 404);
}

export async function body(req: Request): Promise<Record<string, unknown>> {
  if (Number(req.headers.get("content-length") ?? 0) > MAX_BODY) throw new Refusal("That is more than 20 kB of text.", 422);
  const text = await req.text();
  if (text.length > MAX_BODY) throw new Refusal("That is more than 20 kB of text.", 422);
  let v: unknown;
  try { v = JSON.parse(text); } catch { throw new Refusal("The request is not JSON.", 422); }
  if (!v || typeof v !== "object" || Array.isArray(v)) throw new Refusal("The request is not a JSON object.", 422);
  if (/\\u0000/.test(text)) throw new Refusal("The text contains a character that cannot be stored.", 422);
  return v as Record<string, unknown>;
}

export const caseId = (id: string): string => {
  if (!/^L-\d{4}$/.test(id)) throw new Refusal("There is no such case here.", 404);
  return id;
};

export async function answer(fn: () => Promise<Response>): Promise<Response> {
  try {
    const r = await fn();
    r.headers.set("Cache-Control", "private, no-store");
    return r;
  } catch (e) {
    if (!(e instanceof Refusal)) console.error(e);
    const [status, message] = e instanceof Refusal ? [e.status, e.message] : [500, "The desk could not do that. Nothing half-done is kept. Please try again."];
    return Response.json({ error: message }, { status, headers: { "Cache-Control": "private, no-store" } });
  }
}
