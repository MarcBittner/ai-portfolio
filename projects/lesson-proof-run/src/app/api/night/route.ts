import { db, jsonBody, route } from "@/server/http.ts";
import { nightAction } from "@/server/night-action.ts";
import { sawVisitor, visitorId } from "@/server/visitors.ts";

export const POST = route(async (req: Request) => {
  const { action, restart, visitor } = await jsonBody(req);
  const id = visitorId(visitor);
  sawVisitor(id);
  return nightAction(db(), { action, restart, visitor: id });
});
