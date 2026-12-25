import { answer, body, visitors } from '$lib/server/api';
import type { Terms } from '$lib/types';

export const POST = ({ request, locals }) =>
  answer(async () => {
    const change = await body<Terms & { expectedCents: number }>(request);
    const books = visitors.write(locals.visitor);
    books.postChange(change);
    return { state: books.state() };
  });
