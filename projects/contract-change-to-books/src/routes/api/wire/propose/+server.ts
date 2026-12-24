import { propose } from '$lib/server/agent';
import { answer, books } from '$lib/server/api';

export const POST = () =>
  answer(() => propose(books.waitingWire(), books.openInvoices().map(({ id, label, openCents }) => ({ id, label, openCents }))));
