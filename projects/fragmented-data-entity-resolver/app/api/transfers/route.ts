import { handle } from "@/lib/http";
import { read } from "@/lib/service";
import { getWorld } from "@/lib/world";

export const dynamic = "force-dynamic";

export const GET = (req: Request) => handle(req, async (c) => read.transfers(await getWorld("sports"), await c.state("sports")));
