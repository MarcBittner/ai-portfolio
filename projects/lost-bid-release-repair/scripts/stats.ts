// Run at build time by hand (npm run stats); the results are committed and a test computes some again.
import { writeFileSync } from 'node:fs';
import { cases } from '../src/core/cases.js';
import { afternoonRow, countReleases, countSales, spread, type AfternoonRow } from '../src/core/count.js';
import { releases } from '../src/core/releases.js';
import type { Split } from '../src/core/types.js';

const AFTERNOONS = 200;
const rows: AfternoonRow[] = [];
for (let seed = 1; seed <= AFTERNOONS; seed++) for (const split of ['bidders', 'houses'] as const) rows.push(afternoonRow(seed, split));

const of = (split: Split) => {
  const mine = rows.filter((r) => r.split === split);
  return {
    neverStopped: mine.filter((r) => r.stoppedAt === null).length,
    stoppedAt: spread(mine.flatMap((r) => (r.stoppedAt === null ? [] : [r.stoppedAt]))),
    houses: spread(mine.map((r) => r.houses)),
    reopen: spread(mine.map((r) => r.reopen)),
  };
};

const truth = {
  releases: releases().map((r) => ({ id: r.id, faulty: r.fault !== 'none', kind: r.kind })),
  sales: cases().truth,
};
const here = (name: string) => new URL(`../../data/${name}`, import.meta.url);
writeFileSync(here('truth.json'), `${JSON.stringify(truth)}\n`);
writeFileSync(
  here('summary.json'),
  `${JSON.stringify({
    afternoons: { total: AFTERNOONS, bidders: of('bidders'), houses: of('houses') },
    releases: countReleases(),
    sales: countSales(truth.sales),
    rows,
  })}\n`,
);
