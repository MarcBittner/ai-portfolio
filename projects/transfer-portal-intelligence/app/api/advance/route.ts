import { advanceDay } from "@/lib/state";
import { viewFrom } from "@/lib/view";

export async function POST(req: Request) {
  const { vid } = await viewFrom(req);
  return Response.json({ day: await advanceDay(vid) });
}
