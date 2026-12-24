import { handle } from "@/lib/http";
import { currentUser } from "@/lib/identity";
import { decide, findUser } from "@/lib/requests";
import { screen } from "@/lib/screen";
import { warehouse } from "@/lib/warehouse";

export function POST(request: Request, context: { params: Promise<{ id: string }> }) {
  return handle(async () => {
    const db = await warehouse();
    const user = await findUser(db, currentUser(request.headers, process.env.WAREHOUSE));
    const body = await request.json().catch(() => ({}));
    await decide(db, String(user.username), (await context.params).id, body.decision);
    return screen(db, String(user.username));
  });
}
