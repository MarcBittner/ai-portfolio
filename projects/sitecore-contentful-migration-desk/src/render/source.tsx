import type { ReactNode } from 'react';
import { routeFor } from '../shared/route.js';
import { DEFAULT_LOCALE, type FieldValue, type ImageValue, type LinkValue, type Locale } from '../shared/types.js';
import { items } from '../source/export.js';

// Stands in for the Sitecore JSS components: fields read by name, renderings placed by placeholder.

const field = (guid: string, name: string, locale: Locale): FieldValue | undefined => {
  const item = items.find((i) => i.id === guid)!;
  return item.versions[locale]?.[name] ?? item.versions[DEFAULT_LOCALE]?.[name];
};

export type Redirects = Record<string, string>;

const hrefFor = (guid: string | undefined, redirects: Redirects) => {
  const item = items.find((i) => i.id === guid) ?? items.find((i) => i.id === redirects[guid ?? '']);
  return item ? routeFor(item.path) : undefined;
};

const RichText = ({ html, redirects }: { html: string; redirects: Redirects }) => (
  <div
    dangerouslySetInnerHTML={{
      __html: html.replace(/href="~\/link\.aspx\?_id=(\{[^}]+\})"/g, (_, guid) => `href="${hrefFor(guid, redirects) ?? '#broken'}"`),
    }}
  />
);

const Link = ({ value, redirects }: { value?: LinkValue; redirects: Redirects }) =>
  value ? <a href={value.linktype === 'external' ? value.url : (hrefFor(value.id, redirects) ?? '#broken')}>{value.text}</a> : null;

type Props = { guid: string; locale: Locale; redirects: Redirects };

const Components: Record<string, (p: Props) => ReactNode> = {
  HeroBanner: ({ guid, locale, redirects }) => {
    const image = field(guid, 'Picture', locale) as ImageValue;
    return (
      <header className="hero">
        <span role="img" aria-label={image.alt} className="pic">
          {image.file}
        </span>
        <h1>{field(guid, 'Heading', locale) as string}</h1>
        <Link value={field(guid, 'Call To Action', locale) as LinkValue} redirects={redirects} />
      </header>
    );
  },
  PromoCard: ({ guid, locale, redirects }) => (
    <aside className={`promo ${(field(guid, 'Theme', locale) as string) ?? ''}`}>
      <h2>{field(guid, 'Title', locale) as string}</h2>
      <RichText html={field(guid, 'Text', locale) as string} redirects={redirects} />
      <Link value={field(guid, 'Link', locale) as LinkValue} redirects={redirects} />
    </aside>
  ),
};

export function SitecorePage({ id, locale, redirects = {} }: { id: string; locale: Locale; redirects?: Redirects }) {
  const page = items.find((i) => i.id === id)!;
  const placeholder = (name: string) =>
    (page.renderings ?? [])
      .filter((r) => r.placeholder === name)
      .map((r) => {
        const C = Components[r.component];
        return <C key={r.datasource} guid={r.datasource} locale={locale} redirects={redirects} />;
      });
  const related = (field(id, 'Related Pages', locale) as string[] | undefined) ?? [];
  return (
    <article>
      {placeholder('main-hero')}
      <h1>{field(id, 'Page Title', locale) as string}</h1>
      <p className="summary">{field(id, 'Summary', locale) as string}</p>
      <RichText html={field(id, 'Body', locale) as string} redirects={redirects} />
      {placeholder('main-aside')}
      <nav>
        {related.map((guid) => (
          <a key={guid} href={hrefFor(guid, redirects)}>
            {field(guid, 'Page Title', locale) as string}
          </a>
        ))}
      </nav>
    </article>
  );
}
