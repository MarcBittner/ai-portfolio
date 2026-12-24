import { handle } from "@/lib/http";
import { currentUser } from "@/lib/identity";
import { findUser, raise } from "@/lib/requests";
import { screen } from "@/lib/screen";
import { warehouse } from "@/lib/warehouse";

export const dynamic = "force-dynamic";

export function GET(request: Request) {
  return handle(async () => screen(await warehouse(), currentUser(request.headers, process.env.WAREHOUSE)));
}

export function POST(request: Request) {
  return handle(async () => {
    const db = await warehouse();
    const user = await findUser(db, currentUser(request.headers, process.env.WAREHOUSE));
    await raise(db, String(user.username), await request.json().catch(() => ({})));
    return screen(db, String(user.username));
  });
}
