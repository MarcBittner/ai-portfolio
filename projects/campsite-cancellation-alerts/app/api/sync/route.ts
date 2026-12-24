import { MAX_ALERTS, placeAlert, type AlertRequest } from '../../../shared/domain';
import { withState } from '../../../server/store';

export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  const requests: unknown = body?.requests;
  if (!Array.isArray(requests) || requests.length > MAX_ALERTS) {
    return Response.json({ error: 'requests must be a short list' }, { status: 422 });
  }
  return withState(req, (state) => {
    for (const r of requests as AlertRequest[]) {
      if (r && typeof r.id === 'string' && typeof r.slug === 'string') placeAlert(state, r);
    }
  });
}
