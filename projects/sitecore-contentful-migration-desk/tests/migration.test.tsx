import type { AddressInfo } from 'node:net';
import { describe, expect, it } from 'vitest';
import { app } from '../src/app.js';
import { htmlToRichText } from '../src/migrate/richtext.js';
import { dryRun, importFile, importRun } from '../src/migrate/run.js';
import { emptyDecisions, type Decisions } from '../src/shared/types.js';
import { ids } from '../src/source/export.js';

const failing = (d: Decisions) => dryRun(d).checks.filter((c) => !c.passed).map((c) => c.id);

function resolved(): Decisions {
  const d = emptyDecisions();
  d.types['Promo Card.Theme'] = 'Symbol';
  for (let pass = 0; pass < 3; pass++) {
    for (const p of dryRun(d).checks.flatMap((c) => c.problems)) {
      if (p.fix?.kind === 'redirect') d.redirects[p.fix.key] = ids.claims;
      if (p.fix?.kind === 'alt') d.alt[p.fix.key] = 'Skiers on a marked run';
      if (p.fix?.kind === 'fallback') d.fallback[p.fix.key] = true;
    }
  }
  return d;
}

describe('rich text conversion', () => {
  it('keeps marks and lists, turns Sitecore links into entry links and unwraps unsupported tags', () => {
    const { document, unwrapped } = htmlToRichText(
      '<ul><li><strong>a</strong></li></ul><p><font><a href="~/link.aspx?_id={AB}">x</a></font></p>',
      () => ({ entryId: 'e1' }),
    );
    const json = JSON.stringify(document);
    expect(json).toContain('"unordered-list"');
    expect(json).toContain('"bold"');
    expect(json).toContain('"entry-hyperlink"');
    expect(unwrapped).toEqual(['font']);
  });
});

describe('dry run', () => {
  it('blocks the untouched export on the planted faults', () => {
    expect(failing(emptyDecisions())).toEqual(['mapping', 'links', 'alt', 'locales', 'parity']);
  });

  it('passes every check once a person has decided', () => {
    expect(failing(resolved())).toEqual([]);
  });

  it('fails parity when a field is left out that the page depends on', () => {
    const d = resolved();
    d.types['Promo Card.Theme'] = 'Omit';
    const parity = dryRun(d).checks.find((c) => c.id === 'parity')!;
    expect(parity.passed).toBe(false);
    expect(parity.problems[0].message).toContain('Styling classes differ');
  });

  it('rejects a type that would flatten rich text', () => {
    const d = resolved();
    d.types['Article Page.Body'] = 'Symbol';
    expect(failing(d)).toContain('mapping');
  });
});

describe('import', () => {
  it('creates once, changes nothing on a rerun and updates only what moved', () => {
    const d = resolved();
    const first = importRun(dryRun(d), {});
    expect(first.created).toBeGreaterThan(10);
    const second = importRun(dryRun(d), first.environment);
    expect(second).toMatchObject({ created: 0, updated: 0, unchanged: first.created });
    d.alt[ids.winterHero] = 'Another description';
    expect(importRun(dryRun(d), first.environment).updated).toBe(1);
  });

  it('writes links between entries in the import file', () => {
    const file = importFile(dryRun(resolved()));
    const page = file.contentTypes.find((c) => c.sys.id === 'articlePage')!;
    expect(page.fields.find((f) => f.id === 'relatedPages')).toMatchObject({ items: { linkType: 'Entry' } });
  });
});

describe('api', () => {
  it('refuses to import while checks fail', async () => {
    const server = app().listen(0);
    const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    const post = (path: string, body: unknown) => fetch(base + path, { method: 'POST', body: JSON.stringify(body) });
    expect((await fetch(`${base}/health`)).status).toBe(200);
    expect((await post('/api/import', {})).status).toBe(409);
    expect((await post('/api/import', { decisions: resolved() })).status).toBe(200);
    expect((await post('/api/dry-run', 5)).status).toBe(400);
    server.close();
  });
});
