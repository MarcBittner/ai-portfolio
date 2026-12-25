import { answer, body, visitors } from '$lib/server/api';

export const POST = ({ request, locals }) =>
  answer(async () => {
    const { month } = await body<{ month: string }>(request);
    const books = visitors.write(locals.visitor);
    books.closeMonth(month);
    return { state: books.state() };
  });
