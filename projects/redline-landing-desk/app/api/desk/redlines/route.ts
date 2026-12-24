import type { NextRequest } from "next/server";
import { z } from "zod";
import { body, withDesk } from "@/lib/http";
import { requestRedline } from "@/lib/store";

const Body = z.object({ instruction: z.string().trim().min(4, "say what should change").max(1000, "use at most 1,000 characters") });
export const POST = (req: NextRequest) => withDesk(req, async (id) => requestRedline(id, (await body(req, Body)).instruction));
