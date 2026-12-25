import { json } from '@sveltejs/kit';
import { BooksError } from './books';
import { Visitors } from './visitors';

export const visitors = new Visitors();

export async function answer(work: () => unknown): Promise<Response> {
  try {
    return json(await work());
  } catch (e) {
    if (e instanceof BooksError) return json({ error: e.message }, { status: e.status });
    throw e;
  }
}

export async function body<T>(request: Request): Promise<T> {
  const data = await request.json().catch(() => null);
  if (!data || typeof data !== 'object') throw new BooksError(422, 'Send a JSON object.');
  return data as T;
}
