import { forget, stateFor, visitorId } from '../../../server/store';

export function POST(req: Request) {
  const id = visitorId(req);
  if (!id) return Response.json({ error: 'missing visitor id' }, { status: 400 });
  forget(id);
  return Response.json(stateFor(id));
}
