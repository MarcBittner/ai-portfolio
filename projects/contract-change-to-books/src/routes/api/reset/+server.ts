import { answer, books } from '$lib/server/api';

export const POST = () =>
  answer(() => {
    books.reset();
    return { state: books.state() };
  });
