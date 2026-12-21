import type { Kind, State, World } from "./engine/types";
import { HttpError, parseKind } from "./service";
import { supabaseStore } from "./supabase-store";
import { visitorFrom } from "./view";
import { getWorld } from "./world";

interface Ctx { kind: Kind; world: World; vid: string; state: () => Promise<State>; body: unknown }

export async function handle(req: Request, fn: (c: Ctx) => unknown | Promise<unknown>): Promise<Response> {
  try {
    const kind = parseKind(new URL(req.url).searchParams.get("d"));
    const vid = await visitorFrom(req);
    const world = await getWorld(kind);
    const body = req.method === "POST" ? await req.json().catch(() => null) : null;
    return Response.json(await fn({ kind, world, vid, body, state: () => supabaseStore.load(kind) }));
  } catch (e) {
    if (e instanceof HttpError) return Response.json({ detail: e.message }, { status: e.status });
    console.error("api", e instanceof Error ? e.message : e);
    return Response.json({ detail: "The service is starting or the database is unavailable. Retry in a few seconds." }, { status: 503, headers: { "retry-after": "3" } });
  }
}
