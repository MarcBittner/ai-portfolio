import { desk, reply } from '$lib/server/instance';

export const GET = () => reply(() => desk.replay());
