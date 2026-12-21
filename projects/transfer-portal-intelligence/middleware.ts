import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

type Pending = { name: string; value: string; options?: Record<string, unknown> };

export async function middleware(req: NextRequest) {
  const url = process.env.SUPABASE_URL;
  const anon = process.env.SUPABASE_ANON_KEY;
  if (!url || !anon) return new NextResponse("Not configured", { status: 503 });
  const pending: Pending[] = [];
  const supabase = createServerClient(url, anon, {
    cookies: {
      getAll: () => req.cookies.getAll(),
      setAll: (list) => {
        for (const c of list) {
          req.cookies.set(c.name, c.value);
          pending.push(c);
        }
      },
    },
  });
  let user = (await supabase.auth.getUser()).data.user;
  if (!user) user = (await supabase.auth.signInAnonymously()).data.user;
  if (!user) return new NextResponse("Sign-in is starting up, retry in a few seconds", { status: 503, headers: { "retry-after": "3" } });
  const h = new Headers(req.headers);
  h.set("x-vid", user.id);
  const res = NextResponse.next({ request: { headers: h } });
  for (const c of pending) res.cookies.set(c.name, c.value, c.options);
  return res;
}

export const config = { matcher: ["/((?!_next/static|_next/image|health|favicon.ico).*)"] };
