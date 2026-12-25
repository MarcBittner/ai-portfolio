import { answer, visitors } from '$lib/server/api';

export const POST = ({ locals }) =>
  answer(() => {
    const books = visitors.write(locals.visitor);
    const { added, ref } = books.redeliverWire();
    return { added, ref, state: books.state() };
  });
