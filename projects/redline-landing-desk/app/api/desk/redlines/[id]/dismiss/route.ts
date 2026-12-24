import type { NextRequest } from "next/server";
import { z } from "zod";
import { body, withDesk } from "@/lib/http";
import { setAside } from "@/lib/store";

const Body = z.object({ dismissed: z.boolean() });
type Ctx = { params: Promise<{ id: string }> };
export const POST = (req: NextRequest, ctx: Ctx) =>
  withDesk(req, async (desk) => setAside(desk, (await ctx.params).id, (await body(req, Body)).dismissed));
