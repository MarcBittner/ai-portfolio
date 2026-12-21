import { handle } from "@/lib/http";
import { decide, parsePair } from "@/lib/service";
import { supabaseStore } from "@/lib/supabase-store";

export const dynamic = "force-dynamic";

export const POST = (req: Request) =>
  handle(req, (c) => {
    const { a, b } = parsePair(c.body);
    return decide(c.world, supabaseStore, c.kind, a, b, String((c.body as { verdict?: unknown }).verdict ?? ""));
  });
