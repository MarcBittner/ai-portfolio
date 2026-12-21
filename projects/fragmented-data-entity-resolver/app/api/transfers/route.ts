import { handle } from "@/lib/http";
import { getWorld } from "@/lib/world";
import { read } from "@/lib/service";
import { supabaseStore } from "@/lib/supabase-store";

export const dynamic = "force-dynamic";

export const GET = (req: Request) => handle(req, async () => read.transfers(await getWorld("sports"), await supabaseStore.load("sports")));
