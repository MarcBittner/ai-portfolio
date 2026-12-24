import type { NextRequest } from "next/server";
import { z } from "zod";
import { body, withDesk } from "@/lib/http";
import { land } from "@/lib/store";

const Body = z.object({ version: z.number().int(), confirmed: z.array(z.string().max(80)).max(50).default([]) });
type Ctx = { params: Promise<{ id: string }> };
export const POST = (req: NextRequest, ctx: Ctx) =>
  withDesk(req, async (desk) => {
    const b = await body(req, Body);
    return land(desk, (await ctx.params).id, b.version, b.confirmed);
  });
