import { NextResponse, type NextRequest } from "next/server";
import { isWorkspaceId } from "./lib/id";

export const config = { matcher: "/" };

/** Each browser gets a desk of its own, named by a random id. */
export function proxy(req: NextRequest) {
  if (isWorkspaceId(req.cookies.get("desk")?.value)) return NextResponse.next();
  const id = crypto.randomUUID();
  req.cookies.set("desk", id);
  const res = NextResponse.next({ request: { headers: req.headers } });
  res.cookies.set("desk", id, { httpOnly: true, sameSite: "lax", path: "/", secure: req.headers.get("x-forwarded-proto") === "https" });
  return res;
}
