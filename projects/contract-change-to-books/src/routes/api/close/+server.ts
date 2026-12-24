import { answer, body, books } from '$lib/server/api';

export const POST = ({ request }) =>
  answer(async () => {
    const { month } = await body<{ month: string }>(request);
    books.closeMonth(month);
    return { state: books.state() };
  });
