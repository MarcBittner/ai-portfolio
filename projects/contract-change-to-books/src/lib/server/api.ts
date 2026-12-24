import { json } from '@sveltejs/kit';
import { Books, BooksError } from './books';

/** One set of books for all visitors, in memory. A restart brings the sample back. */
export const books = new Books();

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
