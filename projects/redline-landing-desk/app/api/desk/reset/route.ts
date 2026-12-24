import type { NextRequest } from "next/server";
import { withDesk } from "@/lib/http";
import { reset } from "@/lib/store";

export const POST = (req: NextRequest) => withDesk(req, (id) => reset(id));
