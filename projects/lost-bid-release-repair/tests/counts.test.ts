import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import summary from '../data/summary.json' with { type: 'json' };
import truth from '../data/truth.json' with { type: 'json' };
import { afternoonRow, countReleases, countSales } from '../src/core/count.js';
import type { Split } from '../src/core/types.js';

describe('the committed numbers', () => {
  it('ten of the afternoons, computed again, are the same', () => {
    const picked = summary.rows.filter((_, i) => i % 41 === 0).slice(0, 10);
    expect(picked).toHaveLength(10);
    for (const row of picked) expect(afternoonRow(row.seed, row.split as Split)).toEqual(row);
  });

  it('the 60 releases and 120 sales give the counts shown on the page', () => {
    expect(countReleases()).toEqual(summary.releases);
    expect(countSales(truth.sales as Record<number, 'open' | 'stand'>)).toEqual(summary.sales);
    expect(truth.releases.filter((r) => r.faulty)).toHaveLength(30);
  });

  it('nothing the running system uses to judge reads the truth', () => {
    for (const file of ['watcher', 'decide', 'run', 'versions/v1', 'versions/v2', 'versions/rule']) {
      const source = readFileSync(new URL(`../src/core/${file}.ts`, import.meta.url), 'utf8');
      expect(source).not.toMatch(/truth(\.js|\.json)/);
    }
  });
});
