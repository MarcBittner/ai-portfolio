import { handle } from "@/lib/http";
import { parsePair, propose } from "@/lib/service";
import { supabaseStore } from "@/lib/supabase-store";

export const dynamic = "force-dynamic";

export const POST = (req: Request) =>
  handle(req, (c) => {
    const { a, b } = parsePair(c.body);
    return propose(c.world, supabaseStore, c.kind, c.vid, a, b);
  });
