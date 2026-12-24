import { Workbench } from '../components/Workbench';
import { DEFAULT_STAY } from '../shared/catalog';
import { nights } from '../shared/domain';

export default async function Home({ searchParams }: { searchParams: Promise<{ checkIn?: string; checkOut?: string }> }) {
  const q = await searchParams;
  const asked = { checkIn: q.checkIn ?? DEFAULT_STAY.checkIn, checkOut: q.checkOut ?? DEFAULT_STAY.checkOut };
  const valid = nights(asked.checkIn, asked.checkOut).length > 0;
  return (
    <>
      <h1>Sold out this weekend? Get told when a site opens.</h1>
      <p>
        One feature, built for both places campers use it: a React / Next.js website and a React Native app. Set an alert on
        either, and the same rules decide who gets the message.
      </p>
      <Workbench key={`${asked.checkIn}${asked.checkOut}`} stay={valid ? asked : DEFAULT_STAY} rejected={!valid} />
    </>
  );
}
