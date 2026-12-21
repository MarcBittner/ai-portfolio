import { resetVisitor } from "@/lib/state";
import { viewFrom } from "@/lib/view";

export async function POST(req: Request) {
  const { vid } = await viewFrom(req);
  await resetVisitor(vid);
  return Response.json({ day: 1 });
}
