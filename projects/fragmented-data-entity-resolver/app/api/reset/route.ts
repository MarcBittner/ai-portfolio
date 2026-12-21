import { handle } from "@/lib/http";
import { supabaseStore } from "@/lib/supabase-store";

export const dynamic = "force-dynamic";

export const POST = (req: Request) =>
  handle(req, async (c) => {
    await supabaseStore.reset(c.kind);
    return { ok: true };
  });
