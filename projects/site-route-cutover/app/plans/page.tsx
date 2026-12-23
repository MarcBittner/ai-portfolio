import { PLANS, dollars } from '@/lib/members';
import { Frame, Search, metadataFor, visit } from '../pages';

export const generateMetadata = ({ searchParams }: { searchParams: Search }) => metadataFor('plans', searchParams);

export default async function Plans({ searchParams }: { searchParams: Search }) {
  const v = await visit('plans', searchParams);
  return (
    <Frame {...v}>
      <h1>Membership plans</h1>
      <ul className="plans">
        {Object.entries(PLANS).map(([id, p]) => (
          <li key={id}>
            <h2>{p.name}</h2>
            <p>{dollars(p.cents)} per {p.months === 1 ? 'month' : 'year'}</p>
          </li>
        ))}
      </ul>
    </Frame>
  );
}
