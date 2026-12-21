import { emptyState, type Kind, type State, type World } from "./engine/types";
import { HttpError, Unavailable } from "./errors";
import { parseKind } from "./service";
import { ensureVisitor, touchVisitor } from "./state";
import { supabaseStore } from "./supabase-store";
import { getWorld } from "./world";

interface Ctx { kind: Kind; world: World; vid: string; ip: string; state: (kind?: Kind) => Promise<State>; body: unknown }

export async function handle(req: Request, fn: (c: Ctx) => unknown | Promise<unknown>): Promise<Response> {
  try {
    const kind = parseKind(new URL(req.url).searchParams.get("d"));
    const vid = req.headers.get("x-vid") ?? "";
    const ip = req.headers.get("x-client-ip") ?? "";
    const write = req.method === "POST";
    if (write) {
      if (!vid) throw new HttpError(401, "No visitor session. Reload the page.");
      await ensureVisitor(vid);
    } else if (vid) {
      void touchVisitor(vid).catch(() => {});
    }
    const world = await getWorld(kind);
    const body = write ? await req.json().catch(() => null) : null;
    const state = (k: Kind = kind) => (vid ? supabaseStore.load(k) : Promise.resolve(emptyState()));
    return Response.json(await fn({ kind, world, vid, ip, body, state }));
  } catch (e) {
    if (e instanceof HttpError) return Response.json({ detail: e.message }, { status: e.status });
    console.error("api", e instanceof Error ? e.message : e);
    if (e instanceof Unavailable) return Response.json({ detail: "The service is starting or the database is unavailable. Retry in a few seconds." }, { status: 503, headers: { "retry-after": "3" } });
    return Response.json({ detail: "Something went wrong on the server." }, { status: 500 });
  }
}
