import { seedState, type VisitorState } from '../shared/domain';

const MAX_VISITORS = 500;
const IDLE_MS = 6 * 3_600_000;

const visitors: Map<string, { state: VisitorState; seen: number }> = ((globalThis as any).__visitors ??= new Map());

export function visitorId(req: Request): string | null {
  const id = req.headers.get('x-visitor') ?? req.headers.get('cookie')?.match(/(?:^|; )v=([\w-]+)/)?.[1];
  return id && /^[\w-]{6,64}$/.test(id) ? id : null;
}

export function stateFor(id: string, now = Date.now()): VisitorState {
  let entry = visitors.get(id);
  if (!entry || now - entry.seen > IDLE_MS) entry = { state: seedState(), seen: now };
  entry.seen = now;
  visitors.delete(id);
  visitors.set(id, entry);
  while (visitors.size > MAX_VISITORS) visitors.delete(visitors.keys().next().value!);
  return entry.state;
}

export const forget = (id: string) => visitors.delete(id);

export function withState(req: Request, act: (state: VisitorState, id: string) => Response | void): Response {
  const id = visitorId(req);
  if (!id) return Response.json({ error: 'missing visitor id' }, { status: 400 });
  const state = stateFor(id);
  return act(state, id) ?? Response.json(state);
}
