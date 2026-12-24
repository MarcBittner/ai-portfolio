import { withState } from '../../../server/store';

export const dynamic = 'force-dynamic';
export const GET = (req: Request) => withState(req, () => {});
