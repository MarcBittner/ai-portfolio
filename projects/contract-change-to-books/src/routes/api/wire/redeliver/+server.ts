import { answer, books } from '$lib/server/api';

export const POST = () =>
  answer(() => {
    const { added, ref } = books.redeliverWire();
    return { added, ref, state: books.state() };
  });
