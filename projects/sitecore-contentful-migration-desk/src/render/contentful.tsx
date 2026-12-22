import { documentToReactComponents } from '@contentful/rich-text-react-renderer';
import { INLINES, type Document } from '@contentful/rich-text-types';
import {
  DEFAULT_LOCALE,
  type Asset,
  type CtaValue,
  type Entry,
  type EntryLink,
  type Locale,
  type TargetValue,
} from '../shared/types.js';

export interface Space {
  entries: Entry[];
  assets: Asset[];
}

const get = <T extends TargetValue>(entry: Entry, name: string, locale: Locale): T | undefined =>
  (entry.fields[name]?.[locale] ?? entry.fields[name]?.[DEFAULT_LOCALE]) as T | undefined;

const entryOf = (space: Space, link?: EntryLink) => space.entries.find((e) => e.sys.id === link?.sys.id);

const hrefFor = (space: Space, link?: EntryLink) => {
  const slug = entryOf(space, link)?.fields.slug?.[DEFAULT_LOCALE] as string | undefined;
  return slug ? `/${slug}` : undefined;
};

const body = (space: Space, value: TargetValue | undefined) => {
  if (!value) return null;
  if (typeof value === 'string') return <div dangerouslySetInnerHTML={{ __html: value }} />;
  return (
    <div>
      {documentToReactComponents(value as Document, {
        renderNode: {
          [INLINES.ENTRY_HYPERLINK]: (node, children) => (
            <a href={hrefFor(space, node.data.target as EntryLink)}>{children}</a>
          ),
        },
      })}
    </div>
  );
};

const Cta = ({ space, value }: { space: Space; value?: CtaValue | string }) =>
  value && typeof value !== 'string' ? (
    <a href={value.url ?? hrefFor(space, value.entry) ?? '#broken'}>{value.text}</a>
  ) : null;

const HeroBanner = ({ space, entry, locale }: { space: Space; entry: Entry; locale: Locale }) => {
  const picture = get<EntryLink | string>(entry, 'picture', locale);
  const asset = space.assets.find((a) => typeof picture === 'object' && a.sys.id === picture.sys.id);
  return (
    <header className="hero">
      <span role="img" aria-label={asset?.fields.description ?? ''} className="pic">
        {asset?.fields.file}
      </span>
      <h1>{get<string>(entry, 'heading', locale)}</h1>
      <Cta space={space} value={get<CtaValue>(entry, 'callToAction', locale)} />
    </header>
  );
};

const PromoCard = ({ space, entry, locale }: { space: Space; entry: Entry; locale: Locale }) => (
  <aside className={`promo ${get<string>(entry, 'theme', locale) ?? ''}`}>
    <h2>{get<string>(entry, 'title', locale)}</h2>
    {body(space, get(entry, 'text', locale))}
    <Cta space={space} value={get<CtaValue>(entry, 'link', locale)} />
  </aside>
);

export function ContentfulPage({ space, id, locale }: { space: Space; id: string; locale: Locale }) {
  const page = space.entries.find((e) => e.sys.id === id)!;
  const hero = entryOf(space, get<EntryLink>(page, 'hero', locale));
  const aside = entryOf(space, get<EntryLink>(page, 'aside', locale));
  const related = get<EntryLink[] | string>(page, 'relatedPages', locale);
  return (
    <article>
      {hero && <HeroBanner space={space} entry={hero} locale={locale} />}
      <h1>{get<string>(page, 'pageTitle', locale)}</h1>
      <p className="summary">{get<string>(page, 'summary', locale)}</p>
      {body(space, get(page, 'body', locale))}
      {aside && <PromoCard space={space} entry={aside} locale={locale} />}
      <nav>
        {Array.isArray(related) &&
          related.map((link) => (
            <a key={link.sys.id} href={hrefFor(space, link)}>
              {get<string>(entryOf(space, link)!, 'pageTitle', locale)}
            </a>
          ))}
      </nav>
    </article>
  );
}
