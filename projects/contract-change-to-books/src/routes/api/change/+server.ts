import { answer, body, books } from '$lib/server/api';
import type { Terms } from '$lib/types';

export const POST = ({ request }) =>
  answer(async () => {
    books.postChange(await body<Terms & { expectedCents: number }>(request));
    return { state: books.state() };
  });
