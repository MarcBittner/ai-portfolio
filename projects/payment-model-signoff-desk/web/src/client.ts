import { ApolloClient, HttpLink, InMemoryCache } from '@apollo/client';
import contract from './generated';

const shape = /^[a-z0-9]{8,32}$/;

/** A room is one visitor's own copy of the data. The address can carry it to a colleague. */
export function roomFrom(search: string, stored: string | null): string {
  const asked = new URLSearchParams(search).get('room') ?? '';
  if (shape.test(asked)) return asked;
  if (stored && shape.test(stored)) return stored;
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => (b % 36).toString(36)).join('');
}

function remembered(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}

export function remember(key: string, value: string) {
  try { localStorage.setItem(key, value); } catch { /* private window: the room lasts as long as the page */ }
}

export const room = roomFrom(location.search, remembered('signoff-room'));
remember('signoff-room', room);

export const makeClient = (fetcher?: typeof fetch) =>
  new ApolloClient({
    link: new HttpLink({ uri: '/graphql', headers: { 'X-Room': room }, fetch: fetcher }),
    cache: new InMemoryCache({ possibleTypes: contract.possibleTypes }),
  });

/** One sentence for a call that did not come back with an answer. */
export function saidWrong(e: unknown): string {
  const errors = (e as { errors?: { message: string }[] })?.errors;
  return errors?.[0]?.message ?? 'The server did not answer. Check what the plan says before you try again.';
}
