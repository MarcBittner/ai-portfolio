import { propose } from '$lib/server/agent';
import { answer, visitors } from '$lib/server/api';

export const POST = ({ locals }) =>
  answer(() => {
    const books = visitors.read(locals.visitor);
    return propose(books.waitingWire(), books.openInvoices().map(({ id, label, openCents }) => ({ id, label, openCents })));
  });
