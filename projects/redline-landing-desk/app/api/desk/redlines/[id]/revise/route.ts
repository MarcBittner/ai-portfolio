import type { NextRequest } from "next/server";
import { z } from "zod";
import { body, withDesk } from "@/lib/http";
import { revise } from "@/lib/store";

const Body = z.object({
  version: z.number().int(),
  by: z.discriminatedUnion("how", [
    z.object({ how: z.literal("fix"), key: z.string().max(80), target: z.string().max(200).optional() }),
    z.object({ how: z.literal("words"), clauseId: z.string().max(60), text: z.string().max(20_000, "a clause can have 20,000 characters") }),
  ]),
});
type Ctx = { params: Promise<{ id: string }> };
export const POST = (req: NextRequest, ctx: Ctx) =>
  withDesk(req, async (desk) => {
    const b = await body(req, Body);
    return revise(desk, (await ctx.params).id, b.version, b.by);
  });
