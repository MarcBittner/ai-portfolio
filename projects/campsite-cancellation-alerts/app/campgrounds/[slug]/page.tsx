import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { CAMPGROUNDS, findCampground } from '../../../shared/catalog';
import { formatNight } from '../../../shared/domain';

export const dynamicParams = false;
export const generateStaticParams = () => CAMPGROUNDS.map(({ slug }) => ({ slug }));

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const camp = findCampground((await params).slug);
  return camp ? { title: `${camp.name} campground`, description: camp.blurb } : {};
}

export default async function CampgroundPage({ params }: Props) {
  const camp = findCampground((await params).slug);
  if (!camp) notFound();
  return (
    <>
      <p>
        <Link href="/">Back to search</Link>
      </p>
      <h1>{camp.name}</h1>
      <p>{camp.blurb}</p>
      <p>
        {camp.area} · {camp.sites.length} sites · ${camp.nightly} a night
      </p>
      <h2>Fully booked nights this July</h2>
      <ul>
        {camp.soldOut.map((d) => (
          <li key={d}>{formatNight(d)}</li>
        ))}
      </ul>
      <p className="label">This page is built as static HTML at build time.</p>
    </>
  );
}
