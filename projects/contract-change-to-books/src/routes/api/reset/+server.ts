import { answer, visitors } from '$lib/server/api';

export const POST = ({ locals }) =>
  answer(() => {
    visitors.forget(locals.visitor);
    return { state: visitors.read(locals.visitor).state() };
  });
