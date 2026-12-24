import { answer, body, books } from '$lib/server/api';
import type { Match } from '$lib/types';

export const POST = ({ request }) =>
  answer(async () => {
    const { alreadyPosted } = books.postWire(await body<Match>(request));
    return { alreadyPosted, state: books.state() };
  });
