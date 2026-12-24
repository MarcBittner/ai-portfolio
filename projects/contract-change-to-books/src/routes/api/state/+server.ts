import { answer, books } from '$lib/server/api';

export const GET = ({ url }) =>
  answer(() => {
    const seats = url.searchParams.get('seats');
    const effective = url.searchParams.get('effective');
    return seats === null && effective === null ? books.state() : books.state({ seats: Number(seats), effective: effective ?? '' });
  });
