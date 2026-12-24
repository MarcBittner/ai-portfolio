import { Problem, childNumber, db, route } from "@/server/http.ts";
import { lessonDetail } from "@/server/lesson.ts";

export const GET = route(async (_: Request, { params }: { params: Promise<{ child: string }> }) => {
  const d = await lessonDetail(db(), childNumber((await params).child));
  if (!d) throw new Problem(409, "The sample data is being put back. Try again.");
  return d;
});
