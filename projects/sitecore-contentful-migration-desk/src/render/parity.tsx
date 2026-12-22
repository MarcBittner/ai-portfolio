import { HTMLElement, parse } from 'node-html-parser';
import { renderToStaticMarkup } from 'react-dom/server';
import type { Locale } from '../shared/types.js';
import { ContentfulPage, type Space } from './contentful.js';
import { SitecorePage } from './source.js';

export interface Facts {
  Headings: string[];
  Links: string[];
  'Alt text': string[];
  'Styling classes': string[];
  Text: string[];
}

export function facts(html: string): Facts {
  const root = parse(html);
  const all = (selector: string) => root.querySelectorAll(selector) as HTMLElement[];
  const clean = (s: string) => s.replace(/\s+/g, ' ').trim();
  return {
    Headings: all('h1,h2,h3,h4').map((h) => `${h.rawTagName} ${clean(h.text)}`),
    Links: all('a').map((a) => `${clean(a.text)} -> ${a.getAttribute('href') ?? 'nowhere'}`),
    'Alt text': all('[role=img]').map((i) => i.getAttribute('aria-label') ?? ''),
    'Styling classes': all('[class]').map((e) => e.getAttribute('class')!.trim()),
    Text: clean(all('article')[0].structuredText).split(' '),
  };
}

export interface Approved {
  alt?: string;
  redirects?: Record<string, string>;
}

export function compare(space: Space, sitecoreId: string, entryId: string, locale: Locale, approved: Approved = {}): string[] {
  const { alt, redirects } = approved;
  const before = facts(renderToStaticMarkup(<SitecorePage id={sitecoreId} locale={locale} redirects={redirects} />));
  const after = facts(renderToStaticMarkup(<ContentfulPage space={space} id={entryId} locale={locale} />));
  // Alt text and redirects a person approved have no source value to match.
  if (alt) before['Alt text'] = before['Alt text'].map((a) => a || alt);
  return (Object.keys(before) as (keyof Facts)[])
    .filter((k) => before[k].join('|') !== after[k].join('|'))
    .map((k) => {
      const lost = before[k].filter((x) => !after[k].includes(x));
      const added = after[k].filter((x) => !before[k].includes(x));
      return `${k} differ: ${lost.length ? `missing "${lost.slice(0, 3).join('", "')}"` : ''}${lost.length && added.length ? '; ' : ''}${added.length ? `new "${added.slice(0, 3).join('", "')}"` : ''}`;
    });
}
