import { NextResponse, type NextRequest } from "next/server";

export function middleware(req: NextRequest) {
  let vid = req.cookies.get("tpi_vid")?.value ?? "";
  const fresh = !/^[a-f0-9-]{36}$/.test(vid);
  if (fresh) vid = crypto.randomUUID();
  const h = new Headers(req.headers);
  h.set("x-vid", vid);
  const res = NextResponse.next({ request: { headers: h } });
  if (fresh) res.cookies.set("tpi_vid", vid, { httpOnly: true, sameSite: "lax", path: "/", maxAge: 7 * 86400 });
  return res;
}

export const config = { matcher: ["/((?!_next/static|_next/image|health|favicon.ico).*)"] };
