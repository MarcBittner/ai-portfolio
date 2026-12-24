export interface Campground {
  slug: string;
  name: string;
  area: string;
  blurb: string;
  nightly: number;
  sites: string[];
  soldOut: string[];
}

const july = (...days: number[]) => days.map((d) => `2027-07-${String(d).padStart(2, '0')}`);

export const CAMPGROUNDS: Campground[] = [
  { slug: 'cedar-hollow', name: 'Cedar Hollow', area: 'River canyon', nightly: 32, sites: ['A1', 'A2', 'A3', 'A4'], soldOut: july(9, 10, 16, 17), blurb: 'Shaded tent sites a short walk from the water. Weekends fill months ahead.' },
  { slug: 'granite-bench', name: 'Granite Bench', area: 'High country', nightly: 28, sites: ['1', '2', '3'], soldOut: july(9, 10), blurb: 'Open granite pads with dark skies. No hookups.' },
  { slug: 'fern-landing', name: 'Fern Landing', area: 'Coast range', nightly: 41, sites: ['F1', 'F2', 'F3'], soldOut: july(3, 4, 9, 10), blurb: 'Walk-in sites under old firs, with showers and a camp store.' },
  { slug: 'sage-flat', name: 'Sage Flat', area: 'High desert', nightly: 18, sites: ['D1', 'D2', 'D3', 'D4', 'D5'], soldOut: july(3, 4), blurb: 'Wide sites for vans and trailers. Water at the entrance.' },
  { slug: 'kettle-lake', name: 'Kettle Lake', area: 'Glacial lakes', nightly: 36, sites: ['L1', 'L2', 'L3'], soldOut: july(16, 17), blurb: 'Lake loop with a boat ramp and fire rings.' },
];

export const DEFAULT_STAY = { checkIn: '2027-07-09', checkOut: '2027-07-11' };

export const findCampground = (slug: string) => CAMPGROUNDS.find((c) => c.slug === slug);
