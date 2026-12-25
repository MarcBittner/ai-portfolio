import type { Handle } from '@sveltejs/kit';

const COOKIE = 'visitor';

export const handle: Handle = async ({ event, resolve }) => {
  let id = event.cookies.get(COOKIE);
  if (!id || !/^[0-9a-f-]{36}$/.test(id)) {
    id = undefined;
    if (event.route.id === '/') {
      id = crypto.randomUUID();
      // Names a set of sample data, not a person. Without `secure` it also works on plain http in a local run.
      event.cookies.set(COOKIE, id, { path: '/', httpOnly: true, sameSite: 'lax', secure: false });
    }
  }
  // Callers that send no cookie share one set of books, so the steps also work with curl.
  event.locals.visitor = id ?? 'no-cookie';
  const response = await resolve(event);
  response.headers.set('cache-control', 'private, no-store');
  return response;
};
