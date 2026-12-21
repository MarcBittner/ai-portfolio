import { Injectable } from '@nestjs/common';
import { Lane, State, seed } from './domain';
import { fail } from './engine';

const MAX_SESSIONS = 300;

export function sidOf(req: any): string {
  const sid = String(req?.headers?.['x-session'] ?? 'shared').slice(0, 64);
  return /^[A-Za-z0-9_-]+$/.test(sid) ? sid : 'shared';
}

export function callerOf(req: any): { lane: Lane; tenant: string | null } {
  const lane = String(req?.headers?.['x-lane'] ?? 'PLATFORM').toUpperCase();
  if (lane !== 'PLATFORM' && lane !== 'TENANT') fail('BAD_LANE', 'x-lane must be PLATFORM or TENANT');
  const tenant = req?.headers?.['x-tenant'] ? String(req.headers['x-tenant']) : null;
  if (lane === 'TENANT' && !tenant) fail('TENANT_REQUIRED', 'tenant-lane callers must send x-tenant');
  return { lane, tenant };
}

@Injectable()
export class SessionStore {
  private readonly map = new Map<string, State>();

  get(req: any): State {
    const sid = sidOf(req);
    let s = this.map.get(sid);
    if (!s) {
      if (this.map.size >= MAX_SESSIONS) this.map.delete(this.map.keys().next().value as string);
      s = seed();
      this.map.set(sid, s);
    }
    return s;
  }

  reset(req: any): void {
    this.map.set(sidOf(req), seed());
  }
}
