import type { NextRequest } from "next/server";
import { withDesk } from "@/lib/http";
import { view } from "@/lib/store";

export const GET = (req: NextRequest) => withDesk(req, (id) => view(id));
