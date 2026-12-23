import { json } from '@sveltejs/kit';
import { Desk, Refused } from './desk';

export const desk = new Desk();

export async function reply<T>(work: () => T | Promise<T>) {
  try {
    return json((await work()) ?? { ok: true });
  } catch (e) {
    if (e instanceof Refused) return json({ error: e.message }, { status: e.status });
    throw e;
  }
}
