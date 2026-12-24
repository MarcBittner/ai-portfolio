import type { NextRequest } from "next/server";
import { z } from "zod";
import { body, withDesk } from "@/lib/http";
import { editClause } from "@/lib/store";

const Body = z.object({ version: z.number().int(), text: z.string().max(20_000, "a clause can have 20,000 characters"), as: z.enum(["You", "Colleague"]).default("You") });
type Ctx = { params: Promise<{ id: string }> };
export const PUT = (req: NextRequest, ctx: Ctx) =>
  withDesk(req, async (desk) => {
    const b = await body(req, Body);
    return editClause(desk, (await ctx.params).id, b.version, b.text, b.as);
  });
