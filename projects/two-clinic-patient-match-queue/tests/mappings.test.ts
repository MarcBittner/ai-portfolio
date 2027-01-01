import { describe, expect, it } from 'vitest';
import { loadMappings } from '../src/mappings/index.js';
import northside from '../data/northside.json' with { type: 'json' };
import riverbend from '../data/riverbend.json' with { type: 'json' };

describe('clinic mappings', () => {
  it('finds every clinic file by itself', async () => {
    expect([...(await loadMappings()).keys()]).toEqual(expect.arrayContaining(['northside', 'riverbend']));
  });
  it('turns both shapes into the same patient', async () => {
    const m = await loadMappings();
    const one = m.get('northside')!.read(northside.find((x: any) => x.entry[0].resource.id === 'ns-p2'));
    const two = m.get('riverbend')!.read(riverbend.find((x: any) => x.chart_no === 'R-202' && x.type === 'patient'));
    const shared = { given: 'Joy', family: 'Bennett', born: '1988-03-22', phone: '555-0112', street: '31 Quarry Road', member: 'MB-50177' };
    expect(one).toMatchObject({ kind: 'patient', patient: shared });
    expect(two).toMatchObject({ kind: 'patient', patient: shared });
  });
  it('says why a message cannot be read', async () => {
    const m = await loadMappings();
    const noBirthDate = northside.find((x: any) => x.entry[0].resource.id === 'ns-p11');
    const noSuchDay = riverbend.find((x: any) => x.seen_on === '02/30/2026');
    expect(() => m.get('northside')!.read(noBirthDate)).toThrow('Birth date is missing');
    expect(() => m.get('riverbend')!.read(noSuchDay)).toThrow('is not a real date');
  });
});
