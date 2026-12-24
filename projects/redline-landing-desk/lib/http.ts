import { type NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { createWorkspace, DraftError, FixError, Refused, view, workspaceExists } from "./store";

const COOKIE = "desk";
const MAX_BODY = 60_000;
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

/** Runs a handler for the visitor's own matter; a visitor without one, or whose matter was cleared, gets a new one. */
export async function withDesk(req: NextRequest, fn: (id: string) => Promise<unknown>): Promise<Response> {
  let id = req.cookies.get(COOKIE)?.value ?? "";
  let fresh = false;
  try {
    if (!UUID.test(id) || !(await workspaceExists(id))) {
      id = await createWorkspace();
      fresh = true;
    }
    let res: Response;
    try {
      const out = await fn(id);
      res = out instanceof Response ? out : NextResponse.json(out);
    } catch (e) {
      const known = explain(e);
      if (!known) throw e;
      // The latest state travels with a refusal, so the page can show what changed without a second request.
      res = NextResponse.json({ error: known.message, view: await view(id) }, { status: known.status });
    }
    if (fresh) res.headers.append("set-cookie", `${COOKIE}=${id}; Path=/; HttpOnly; SameSite=Lax; Max-Age=21600`);
    res.headers.set("cache-control", "no-store");
    return res;
  } catch (e) {
    console.error(JSON.stringify({ level: "error", path: req.nextUrl.pathname, message: e instanceof Error ? e.message.slice(0, 300) : "unknown" }));
    return NextResponse.json({ error: "The desk could not finish this. Nothing was changed. Try again." }, { status: 503 });
  }
}

function explain(e: unknown): { status: number; message: string } | null {
  if (e instanceof Refused) return { status: e.status, message: e.message };
  if (e instanceof DraftError || e instanceof FixError) return { status: 422, message: e.message };
  if (e instanceof BadRequest) return { status: 400, message: e.message };
  return null;
}
class BadRequest extends Error {}

export async function body<T extends z.ZodType>(req: NextRequest, schema: T): Promise<z.infer<T>> {
  const text = await req.text();
  if (text.length > MAX_BODY) throw new BadRequest("That is too long for one clause.");
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch {
    throw new BadRequest("The request was not JSON.");
  }
  const got = schema.safeParse(raw);
  if (!got.success) throw new BadRequest(`Check ${got.error.issues[0].path.join(".") || "the request"}: ${got.error.issues[0].message}`);
  return got.data;
}
