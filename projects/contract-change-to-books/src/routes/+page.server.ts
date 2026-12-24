import { books } from '$lib/server/api';

export const load = () => ({ state: books.state() });
