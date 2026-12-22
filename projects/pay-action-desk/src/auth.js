import { createHmac, randomBytes, timingSafeEqual } from 'node:crypto';

export const USERS = {
  clerk: { name: 'R. Okafor', role: 'clerk' },
  approver: { name: 'D. Whitfield', role: 'approver' },
  payroll: { name: 'M. Serrano', role: 'payroll' },
};

const secret = process.env.TOKEN_SECRET || randomBytes(32).toString('hex');
const sign = (body) => createHmac('sha256', secret).update(body).digest('base64url');

export function issueToken(user, now = Date.now()) {
  const body = Buffer.from(JSON.stringify({ sub: user.name, role: user.role, exp: Math.floor(now / 1000) + 3600 })).toString('base64url');
  return `${body}.${sign(body)}`;
}

export function readToken(header, now = Date.now()) {
  const [body, mac] = String(header || '').replace(/^Bearer /, '').split('.');
  if (!body || !mac) return null;
  const expected = Buffer.from(sign(body));
  const given = Buffer.from(mac);
  if (expected.length !== given.length || !timingSafeEqual(expected, given)) return null;
  const claims = JSON.parse(Buffer.from(body, 'base64url').toString());
  return claims.exp * 1000 > now ? claims : null;
}
