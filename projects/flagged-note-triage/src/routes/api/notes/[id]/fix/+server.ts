import { desk, reply } from '$lib/server/instance';

export const POST = ({ params, request }) => reply(() => desk.fix(params.id, request.headers.get('x-forwarded-for') ?? ''));
