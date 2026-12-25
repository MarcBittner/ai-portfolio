import { visitors } from '$lib/server/api';

export const load = ({ locals }) => ({ state: visitors.read(locals.visitor).state() });
