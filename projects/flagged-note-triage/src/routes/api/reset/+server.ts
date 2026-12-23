import { desk, reply } from '$lib/server/instance';

export const POST = () => reply(() => desk.reset());
