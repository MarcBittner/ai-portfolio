import { cancelOneNight } from '../../../shared/domain';
import { withState } from '../../../server/store';

export const POST = (req: Request) =>
  withState(req, (state) => {
    if (!cancelOneNight(state)) return Response.json({ error: 'no alert is waiting' }, { status: 409 });
  });
