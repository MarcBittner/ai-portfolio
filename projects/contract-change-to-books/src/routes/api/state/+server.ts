import { answer, visitors } from '$lib/server/api';

export const GET = ({ url, locals }) =>
  answer(() => {
    const books = visitors.read(locals.visitor);
    const seats = url.searchParams.get('seats');
    const effective = url.searchParams.get('effective');
    return seats === null && effective === null ? books.state() : books.state({ seats: Number(seats), effective: effective ?? '' });
  });
