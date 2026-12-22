import { frontPage, type Article } from "./content";
import { correctionsFor } from "./corrections";
import { EDITIONS, EDITION_KEYS, type Edition } from "./editions";

export const SITE_NAME = "The Meridian Ledger";

export function siteUrl(): string {
  return (process.env.SITE_URL ?? "https://multi-edition-news-demo.tanglement.dev").replace(/\/$/, "");
}

export function articleUrl(edition: Edition, slug: string): string {
  return `${siteUrl()}/${edition}/${slug}`;
}

/** A syndicated story points at its home edition so search engines index one copy. */
export function canonicalUrl(article: Article): string {
  return articleUrl(article.home, article.slug);
}

export function hreflang(article: Article): Record<string, string> {
  return Object.fromEntries(
    EDITION_KEYS.filter((e) => article.rank[e] !== undefined).map((e) => [
      EDITIONS[e].lang,
      articleUrl(e, article.slug),
    ]),
  );
}

export function newsArticleLd(article: Article, edition: Edition) {
  const corrections = correctionsFor(article.slug);
  return {
    "@context": "https://schema.org",
    "@type": article.kind === "opinion" ? "OpinionNewsArticle" : "NewsArticle",
    headline: article.headline,
    description: article.dek,
    author: { "@type": "Person", name: article.author },
    publisher: { "@type": "NewsMediaOrganization", name: SITE_NAME },
    datePublished: article.published,
    dateModified: corrections.at(-1)?.at ?? article.published,
    inLanguage: EDITIONS[edition].lang,
    articleSection: article.section,
    mainEntityOfPage: canonicalUrl(article),
    image: `${siteUrl()}/media/${article.slug}`,
    ...(corrections.length
      ? { correction: corrections.map((c) => ({ "@type": "CorrectionComment", datePublished: c.at, text: c.note })) }
      : {}),
  };
}

/** Escaping "<" keeps content from closing the surrounding script element. */
export function ldScript(data: unknown): string {
  return JSON.stringify(data).replace(/</g, "\\u003c");
}

export function escapeXml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function rssFeed(edition: Edition): string {
  const items = frontPage(edition)
    .map(
      (a) =>
        `<item><title>${escapeXml(a.headline)}</title><link>${articleUrl(edition, a.slug)}</link><guid isPermaLink="false">${a.slug}</guid><pubDate>${new Date(a.published).toUTCString()}</pubDate><description>${escapeXml(a.dek)}</description></item>`,
    )
    .join("");
  return `<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>${SITE_NAME} ${EDITIONS[edition].label}</title><link>${siteUrl()}/${edition}</link><description>${EDITIONS[edition].label} edition</description><language>${EDITIONS[edition].lang}</language>${items}</channel></rss>`;
}

export function newsSitemap(): string {
  const urls = EDITION_KEYS.flatMap((edition) =>
    frontPage(edition)
      .filter((a) => a.home === edition)
      .map(
        (a) =>
          `<url><loc>${articleUrl(edition, a.slug)}</loc><news:news><news:publication><news:name>${SITE_NAME}</news:name><news:language>en</news:language></news:publication><news:publication_date>${a.published}</news:publication_date><news:title>${escapeXml(a.headline)}</news:title></news:news></url>`,
      ),
  ).join("");
  return `<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">${urls}</urlset>`;
}

export function socialCard(article: Article) {
  return {
    "og:title": article.headline,
    "og:description": article.dek,
    "og:url": canonicalUrl(article),
    "og:image": `${siteUrl()}/media/${article.slug}`,
  };
}
