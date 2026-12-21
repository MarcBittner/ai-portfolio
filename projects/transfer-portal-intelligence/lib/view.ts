import { headers } from "next/headers";
import { ensureVisitor } from "./state";

export async function view(): Promise<{ vid: string; day: number }> {
  const vid = (await headers()).get("x-vid") ?? "";
  const { day } = await ensureVisitor(vid);
  return { vid, day };
}

export async function viewFrom(req: Request): Promise<{ vid: string; day: number }> {
  const vid = req.headers.get("x-vid") ?? "";
  const { day } = await ensureVisitor(vid);
  return { vid, day };
}
