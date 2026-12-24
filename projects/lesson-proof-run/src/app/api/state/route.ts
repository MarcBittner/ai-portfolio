import { nightState } from "@/pipeline/night.ts";
import { db, route } from "@/server/http.ts";
import { sawVisitor, visitorId } from "@/server/visitors.ts";

export const dynamic = "force-dynamic";
export const GET = route(async (req: Request) => {
  const id = visitorId(new URL(req.url).searchParams.get("visitor"));
  sawVisitor(id);
  return nightState(db(), id);
});
