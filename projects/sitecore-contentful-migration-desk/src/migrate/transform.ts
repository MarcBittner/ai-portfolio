import { contentfulId, fieldId } from '../shared/route.js';
import {
  DEFAULT_LOCALE,
  LOCALES,
  type Asset,
  type ContentType,
  type CtaValue,
  type Decisions,
  type Entry,
  type EntryLink,
  type FieldValue,
  type ImageValue,
  type LinkValue,
  type Locale,
  type MappingRow,
  type Problem,
  type SitecoreItem,
  type TargetValue,
} from '../shared/types.js';
import { items, templates } from '../source/export.js';
import { htmlToRichText } from './richtext.js';

export const typeId = (template: string): string => fieldId(template);

const entryLink = (id: string): EntryLink => ({ sys: { type: 'Link', linkType: 'Entry', id } });

const pageOptions = () =>
  items.filter((i) => i.template === 'Article Page').map((i) => ({ id: i.id, label: i.path.split('/').pop()! }));

export interface Transformed {
  contentTypes: ContentType[];
  entries: Entry[];
  assets: Asset[];
  links: Problem[];
  alts: Problem[];
  required: Problem[];
  locales: Problem[];
  notes: string[];
}

export function transform(rows: MappingRow[], decisions: Decisions): Transformed {
  const out: Transformed = {
    contentTypes: [],
    entries: [],
    assets: [],
    links: [],
    alts: [],
    required: [],
    locales: [],
    notes: [],
  };
  const byGuid = new Map(items.map((i) => [i.id, i]));
  const target = (template: string, field: string) => rows.find((r) => r.key === `${template}.${field}`)!.target;
  const label = (item: SitecoreItem) => item.path.replace('/sitecore/content/Site/', '');

  const resolve = (guid: string, where: string): string | undefined => {
    const key = `${where}>${guid}`;
    const chosen = byGuid.has(guid) ? guid : decisions.redirects[key];
    if (chosen && byGuid.has(chosen)) return contentfulId(chosen);
    if (!out.links.some((p) => p.fix?.key === key)) {
      out.links.push({
        message: `${where}: links to item ${guid.slice(-13, -1)}, which is not in the export (deleted in Sitecore).`,
        fix: { kind: 'redirect', key, options: pageOptions() },
      });
    }
    return undefined;
  };

  for (const t of templates) {
    const kept = t.fields.filter((f) => !['Omit', null].includes(target(t.name, f.name)));
    const fields: ContentType['fields'] = kept.map((f) => {
      const to = target(t.name, f.name)!;
      const shape =
        to === 'Asset'
          ? { type: 'Link', linkType: 'Asset' }
          : to === 'EntryLinks'
            ? { type: 'Array', linkType: 'Entry' }
            : { type: to === 'Link' ? 'Object' : to };
      return { id: fieldId(f.name), name: f.name, ...shape, required: !!f.required, localized: !f.shared };
    });
    if (t.name === 'Article Page') {
      fields.push(
        { id: 'slug', name: 'Slug', type: 'Symbol', required: true, localized: false },
        { id: 'hero', name: 'Hero', type: 'Link', linkType: 'Entry', required: false, localized: false },
        { id: 'aside', name: 'Aside', type: 'Link', linkType: 'Entry', required: false, localized: false },
      );
    }
    out.contentTypes.push({ id: typeId(t.name), name: t.name, displayField: fields[0].id, fields });
  }

  const convert = (value: FieldValue, to: string, where: string, item: SitecoreItem): TargetValue | undefined => {
    if (to === 'RichText') {
      const { document, unwrapped } = htmlToRichText(value as string, (guid) => ({ entryId: resolve(guid, where) }));
      for (const tag of unwrapped) out.notes.push(`${where}: <${tag}> has no rich text equivalent; its text was kept.`);
      return document;
    }
    if (to === 'Asset') {
      const image = value as ImageValue;
      const assetId = contentfulId(image.mediaId);
      const alt = image.alt || decisions.alt[item.id] || '';
      if (!alt) {
        out.alts.push({ message: `${label(item)}: ${image.file} has no alt text.`, fix: { kind: 'alt', key: item.id } });
      }
      if (!out.assets.some((a) => a.sys.id === assetId)) {
        out.assets.push({ sys: { id: assetId }, fields: { title: image.file, description: alt, file: image.file } });
      }
      return { sys: { type: 'Link', linkType: 'Asset', id: assetId } };
    }
    if (to === 'Link') {
      const link = value as LinkValue;
      if (link.linktype === 'external') return { text: link.text, url: link.url } satisfies CtaValue;
      const id = resolve(link.id!, where);
      return { text: link.text, entry: id ? entryLink(id) : undefined } satisfies CtaValue;
    }
    if (to === 'EntryLinks') {
      return (value as string[])
        .map((guid) => resolve(guid, where))
        .filter((x): x is string => !!x)
        .map(entryLink);
    }
    if (to === 'Date') {
      const m = /^(\d{4})(\d{2})(\d{2})T/.exec(value as string);
      return m ? `${m[1]}-${m[2]}-${m[3]}` : (value as string);
    }
    return typeof value === 'string' ? value : JSON.stringify(value);
  };

  for (const item of items) {
    const template = templates.find((t) => t.name === item.template)!;
    const entry: Entry = { sys: { id: contentfulId(item.id), contentType: typeId(item.template) }, fields: {} };
    const present = LOCALES.filter((l) => item.versions[l]);
    for (const locale of LOCALES) {
      if (present.includes(locale)) continue;
      if (!decisions.fallback[item.id]) {
        out.locales.push({
          message: `${label(item)}: no ${locale} version in Sitecore.`,
          fix: { kind: 'fallback', key: item.id },
        });
      }
    }
    for (const field of template.fields) {
      const to = target(template.name, field.name);
      if (to === 'Omit' || to === null) continue;
      const values: Partial<Record<Locale, TargetValue>> = {};
      for (const locale of field.shared ? [DEFAULT_LOCALE] : LOCALES) {
        const raw = item.versions[locale]?.[field.name];
        if (raw === undefined || raw === '') continue;
        const converted = convert(raw, to, `${label(item)} (${locale}) ${field.name}`, item);
        if (converted !== undefined) values[locale] = converted;
      }
      if (field.required && !values[DEFAULT_LOCALE]) {
        out.required.push({ message: `${label(item)}: required field ${field.name} is empty.` });
      }
      if (Object.keys(values).length) entry.fields[fieldId(field.name)] = values;
    }
    if (item.template === 'Article Page') {
      entry.fields.slug = { [DEFAULT_LOCALE]: item.path.split('/').pop()!.toLowerCase().replace(/[^a-z0-9]+/g, '-') };
      for (const r of item.renderings ?? []) {
        const slot = r.placeholder === 'main-hero' ? 'hero' : 'aside';
        entry.fields[slot] = { [DEFAULT_LOCALE]: entryLink(contentfulId(r.datasource)) };
      }
    }
    out.entries.push(entry);
  }
  out.notes = [...new Set(out.notes)];
  return out;
}
