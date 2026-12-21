import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

type Pending = { name: string; value: string; options?: Record<string, unknown> };

const NEW_VISITORS_PER_HOUR = 30;
const signIns = new Map<string, number[]>();

function clientIp(req: NextRequest): string {
  return req.headers.get("cf-connecting-ip") ?? req.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "";
}

function mayCreateVisitor(ip: string): boolean {
  const now = Date.now();
  const recent = (signIns.get(ip) ?? []).filter((t) => now - t < 3600000);
  if (recent.length >= NEW_VISITORS_PER_HOUR) return false;
  signIns.set(ip, [...recent, now]);
  if (signIns.size > 5000) for (const [k, v] of signIns) if (!v.some((t) => now - t < 3600000)) signIns.delete(k);
  return true;
}

const busy = () => new NextResponse("Sign-in is starting up, retry in a few seconds", { status: 503, headers: { "retry-after": "3" } });

// Only a missing or rejected session earns a new visitor; a GoTrue outage must not replace a visitor's cookie.
const noSession = (e: { name: string; status?: number }) => e.name === "AuthSessionMissingError" || (e.status !== undefined && e.status >= 400 && e.status < 500);

export async function middleware(req: NextRequest) {
  const url = process.env.SUPABASE_URL;
  const anon = process.env.SUPABASE_ANON_KEY;
  if (!url || !anon) return new NextResponse("Not configured", { status: 503 });
  const ip = clientIp(req);
  const pending: Pending[] = [];
  const supabase = createServerClient(url, anon, {
    global: { headers: ip ? { "x-forwarded-for": ip } : {} },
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
  const got = await supabase.auth.getUser();
  let user = got.data.user;
  if (!user) {
    if (got.error && !noSession(got.error)) return busy();
    if (req.method === "POST") {
      if (!mayCreateVisitor(ip)) return new NextResponse("Too many new visitors from this address, retry later", { status: 429, headers: { "retry-after": "600" } });
      user = (await supabase.auth.signInAnonymously()).data.user;
      if (!user) return busy();
    }
  }
  const h = new Headers(req.headers);
  h.delete("x-vid");
  h.set("x-client-ip", ip);
  if (user) h.set("x-vid", user.id);
  const res = NextResponse.next({ request: { headers: h } });
  for (const c of pending) res.cookies.set(c.name, c.value, c.options);
  return res;
}

export const config = { matcher: ["/api/:path*"] };
