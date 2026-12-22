import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import CorrectionDesk from "@/components/CorrectionDesk";
import LazyExplainer from "@/components/LazyExplainer";
import { findArticle, frontPage } from "@/lib/content";
import { CORRECTION_NOTES, correctionsFor } from "@/lib/corrections";
import { EDITIONS, EDITION_KEYS, formatDateline, isEdition } from "@/lib/editions";
import { canonicalUrl, hreflang, ldScript, newsArticleLd, socialCard } from "@/lib/seo";

export const revalidate = 300;

export function generateStaticParams() {
  return EDITION_KEYS.flatMap((edition) => frontPage(edition).map((a) => ({ edition, slug: a.slug })));
}

type Props = { params: Promise<{ edition: string; slug: string }> };

async function load(params: Props["params"]) {
  const { edition, slug } = await params;
  if (!isEdition(edition)) return null;
  const article = findArticle(edition, slug);
  return article ? { edition, article } : null;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const found = await load(params);
  if (!found) return {};
  const { article } = found;
  return {
    title: article.headline,
    description: article.dek,
    alternates: { canonical: canonicalUrl(article), languages: hreflang(article) },
    openGraph: {
      type: "article",
      title: article.headline,
      description: article.dek,
      url: canonicalUrl(article),
      images: [`/media/${article.slug}`],
    },
  };
}

export default async function ArticlePage({ params }: Props) {
  const found = await load(params);
  if (!found) notFound();
  const { edition, article } = found;
  const corrections = correctionsFor(article.slug);
  const ld = newsArticleLd(article, edition);
  return (
    <article className="story" lang={EDITIONS[edition].lang}>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: ldScript(ld) }} />
      <p className="kicker">{article.kind === "news" ? article.section : article.kind}</p>
      <h1>{article.headline}</h1>
      <p>{article.dek}</p>
      <p className="meta">
        By {article.author} · <time dateTime={article.published}>{formatDateline(article.published, edition)}</time>
      </p>
      {article.kind !== "news" && (
        <p className="notice">
          {article.kind === "opinion" ? "Opinion: the author's own view, not reporting." : "Analysis: reporting with the author's assessment."}
        </p>
      )}
      {article.home !== edition && (
        <p className="meta">
          First published in the <Link href={`/${article.home}/${article.slug}`}>{EDITIONS[article.home].label} edition</Link>.
        </p>
      )}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`/media/${article.slug}`} alt="Bar graphic accompanying the story" width={1200} height={600} fetchPriority="high" />
      {article.body.map((p) => (
        <p key={p}>{p}</p>
      ))}
      {article.video && <LazyExplainer />}
      {corrections.length > 0 && (
        <section className="notice" aria-labelledby="corrections">
          <h2 id="corrections">Corrections</h2>
          <ul>
            {corrections.map((c) => (
              <li key={c.at}>
                <time dateTime={c.at}>{formatDateline(c.at, edition)}</time>: {c.note}
              </li>
            ))}
          </ul>
        </section>
      )}
      <CorrectionDesk slug={article.slug} notes={[...CORRECTION_NOTES]} />
      <section className="panel" aria-labelledby="platforms">
        <h2 id="platforms">What each platform receives</h2>
        <h3>Search: structured data</h3>
        <pre tabIndex={0} data-testid="ld">{JSON.stringify(ld, null, 2)}</pre>
        <h3>Social: share card</h3>
        <pre tabIndex={0}>{JSON.stringify(socialCard(article), null, 2)}</pre>
        <h3>International: language alternates</h3>
        <pre tabIndex={0}>{JSON.stringify(hreflang(article), null, 2)}</pre>
      </section>
    </article>
  );
}
