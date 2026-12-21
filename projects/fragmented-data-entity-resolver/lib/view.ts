import { ensureVisitor } from "./state";

export async function visitorFrom(req: Request): Promise<string> {
  const vid = req.headers.get("x-vid") ?? "";
  await ensureVisitor(vid);
  return vid;
}
