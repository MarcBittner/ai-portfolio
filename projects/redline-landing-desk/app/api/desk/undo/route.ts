import type { NextRequest } from "next/server";
import { z } from "zod";
import { body, withDesk } from "@/lib/http";
import { undo } from "@/lib/store";

const Body = z.object({ version: z.number().int() });
export const POST = (req: NextRequest) => withDesk(req, async (id) => undo(id, (await body(req, Body)).version));
