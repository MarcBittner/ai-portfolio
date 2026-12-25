import { answer, body, visitors } from '$lib/server/api';
import type { Match } from '$lib/types';

export const POST = ({ request, locals }) =>
  answer(async () => {
    const match = await body<Match>(request);
    const books = visitors.write(locals.visitor);
    const { alreadyPosted } = books.postWire(match);
    return { alreadyPosted, state: books.state() };
  });
