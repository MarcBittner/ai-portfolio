import { createHmac, randomBytes, timingSafeEqual } from 'node:crypto';

export const OLD_COOKIE = 'legacy_sess';
export const NEW_COOKIE = 'session';
export type Side = 'old' | 'new';
export type Jar = Partial<Record<typeof OLD_COOKIE | typeof NEW_COOKIE, string>>;

const SECRET = process.env.SESSION_SECRET ?? randomBytes(32).toString('hex');
const sign = (v: string) => createHmac('sha256', SECRET).update(v).digest('base64url');

function verify(token: string | undefined, sep: string): string | null {
  if (!token) return null;
  const at = token.lastIndexOf(sep);
  if (at < 0) return null;
  const value = token.slice(0, at);
  const given = Buffer.from(token.slice(at + 1));
  const want = Buffer.from(sign(value));
  return given.length === want.length && timingSafeEqual(given, want) ? value : null;
}

const oldToken = (email: string) => `${email}|${sign(email)}`;

function newToken(email: string, now: number) {
  const body = Buffer.from(JSON.stringify({ sub: email, exp: now + 3600_000 })).toString('base64url');
  return `${body}.${sign(body)}`;
}

export function issue(side: Side, email: string, alsoWriteOld: boolean, now = Date.now()): Jar {
  if (side === 'old') return { [OLD_COOKIE]: oldToken(email) };
  const jar: Jar = { [NEW_COOKIE]: newToken(email, now) };
  if (alsoWriteOld) jar[OLD_COOKIE] = oldToken(email);
  return jar;
}

// The old pages only know the old cookie. The new pages accept both, so nobody is signed out by the move.
export function read(side: Side, jar: Jar, now = Date.now()): string | null {
  if (side === 'new') {
    const body = verify(jar[NEW_COOKIE], '.');
    if (body) {
      const claims = JSON.parse(Buffer.from(body, 'base64url').toString()) as { sub: string; exp: number };
      if (claims.exp > now) return claims.sub;
    }
  }
  return verify(jar[OLD_COOKIE], '|');
}
