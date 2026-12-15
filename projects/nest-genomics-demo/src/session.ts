import { Request } from 'express';

const VALID = /^[A-Za-z0-9_-]{8,64}$/;

export function sidFrom(req: Request): string {
  const h = req.headers['x-demo-session'];
  const v = Array.isArray(h) ? h[0] : h;
  return v && VALID.test(v) ? v : 'shared-session';
}
