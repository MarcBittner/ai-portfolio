import { handle } from "@/lib/http";
import { read } from "@/lib/service";

export const dynamic = "force-dynamic";

export const GET = (req: Request) => handle(req, async (c) => read.entities(c.world, await c.state()));
