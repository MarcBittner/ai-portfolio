import { json } from '@sveltejs/kit';
import { books } from '$lib/server/api';

export const GET = () => json({ status: 'ok', openMonth: books.state().openMonth });
