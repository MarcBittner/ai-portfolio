import { createHash } from 'node:crypto';
import { compare } from '../render/parity.js';
import { contentfulId, routeFor } from '../shared/route.js';
import { LOCALES, type Check, type Decisions, type PageResult, type Problem, type RunResult } from '../shared/types.js';
import { items } from '../source/export.js';
import { fits, mappingRows } from './mapping.js';
import { transform } from './transform.js';

export function dryRun(decisions: Decisions): RunResult {
  const mapping = mappingRows(decisions);
  const t = transform(mapping, decisions);
  const space = { entries: t.entries, assets: t.assets };

  const redirects = Object.fromEntries(Object.entries(decisions.redirects).map(([k, v]) => [k.split('>')[1], v]));
  const pages: PageResult[] = items
    .filter((i) => i.template === 'Article Page')
    .flatMap((page) =>
      LOCALES.map((locale) => {
        const hero = page.renderings?.find((r) => r.component === 'HeroBanner')?.datasource;
        return {
          id: page.id,
          path: page.path,
          locale,
          route: routeFor(page.path),
          differences: compare(space, page.id, contentfulId(page.id), locale, { alt: hero && decisions.alt[hero], redirects }),
        };
      }),
    );

  const types: Problem[] = mapping
    .filter((r) => !fits(r))
    .map((r) => ({
      message: r.target
        ? `${r.key}: a ${r.sitecoreType} field would lose its structure as ${r.target}.`
        : `${r.key}: no Contentful type chosen for this ${r.sitecoreType} field.`,
      fix: { kind: 'type', key: r.key },
    }));

  const check = (id: string, title: string, given: string, problems: Problem[]): Check => ({
    id,
    title,
    given,
    problems,
    passed: problems.length === 0,
  });

  const checks = [
    check('mapping', 'Every field has a fitting Contentful type', 'Given the source templates, each field maps to a type that keeps its structure.', types),
    check('links', 'Every internal link resolves', 'Given rich text, link fields and multilists, each target exists as an entry.', t.links),
    check('required', 'Required fields are filled', 'Given a required field, the default locale has a value.', t.required),
    check('alt', 'Every image has alt text', 'Given an image field, the asset carries a description.', t.alts),
    check('locales', 'Each item is complete in every locale', 'Given en-US and fr-FR, each item has both or an approved fallback.', t.locales),
    check(
      'parity',
      'Pages render the same after migration',
      'Given a page, the Contentful components show the same text, headings, links, alt text and classes as the Sitecore ones.',
      pages
        .filter((p) => p.differences.length)
        .map((p) => ({ message: `${p.route} (${p.locale}): ${p.differences.join(' · ')}` })),
    ),
  ];

  return { contentTypes: t.contentTypes, entries: t.entries, assets: t.assets, mapping, checks, pages, notes: t.notes };
}

export type Environment = Record<string, string>;

export interface ImportReport {
  created: number;
  updated: number;
  unchanged: number;
  environment: Environment;
}

export function importRun(result: RunResult, previous: Environment): ImportReport {
  const report: ImportReport = { created: 0, updated: 0, unchanged: 0, environment: {} };
  for (const record of [...result.contentTypes, ...result.assets, ...result.entries]) {
    const id = 'sys' in record ? record.sys.id : record.id;
    const hash = createHash('sha256').update(JSON.stringify(record)).digest('hex').slice(0, 16);
    if (!Object.hasOwn(previous, id)) report.created++;
    else if (previous[id] !== hash) report.updated++;
    else report.unchanged++;
    report.environment[id] = hash;
  }
  return report;
}

export function importFile(result: RunResult) {
  return {
    locales: LOCALES.map((code, i) => ({ code, name: code, default: i === 0 })),
    contentTypes: result.contentTypes.map(({ id, fields, ...c }) => ({
      sys: { id },
      ...c,
      fields: fields.map(({ linkType, type, ...f }) =>
        type === 'Array' ? { ...f, type, items: { type: 'Link', linkType } } : { ...f, type, ...(linkType && { linkType }) },
      ),
    })),
    entries: result.entries.map((e) => ({
      sys: { id: e.sys.id, contentType: { sys: { type: 'Link', linkType: 'ContentType', id: e.sys.contentType } } },
      fields: e.fields,
    })),
    assets: result.assets.map((a) => ({
      sys: a.sys,
      fields: {
        title: { 'en-US': a.fields.title },
        description: { 'en-US': a.fields.description },
        file: { 'en-US': { fileName: a.fields.file, contentType: 'image/svg+xml', upload: `https://media.example.com/${a.fields.file}` } },
      },
    })),
  };
}
