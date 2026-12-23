import { desk, reply } from '$lib/server/instance';

export const POST = ({ params }) => reply(() => desk.send(params.id));
