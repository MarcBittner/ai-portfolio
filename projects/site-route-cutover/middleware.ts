import { NextRequest, NextResponse } from 'next/server';

export function middleware(req: NextRequest) {
  if (req.cookies.get('vid')) return NextResponse.next();
  const vid = crypto.randomUUID();
  req.cookies.set('vid', vid);
  const res = NextResponse.next({ request: { headers: req.headers } });
  res.cookies.set('vid', vid, { httpOnly: true, sameSite: 'lax', path: '/' });
  return res;
}

export const config = { matcher: ['/plans', '/signin', '/account'] };
