import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { frontPage } from "@/lib/content";
import { EDITIONS, EDITION_KEYS, formatDateline, isEdition } from "@/lib/editions";
import { siteUrl } from "@/lib/seo";

export const revalidate = 300;
export const dynamicParams = false;

export function generateStaticParams() {
  return EDITION_KEYS.map((edition) => ({ edition }));
}

type Props = { params: Promise<{ edition: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { edition } = await params;
  if (!isEdition(edition)) return {};
  return {
    title: `${EDITIONS[edition].label} edition`,
    alternates: {
      canonical: `${siteUrl()}/${edition}`,
      languages: Object.fromEntries(EDITION_KEYS.map((e) => [EDITIONS[e].lang, `${siteUrl()}/${e}`])),
      types: { "application/rss+xml": `${siteUrl()}/feeds/${edition}` },
    },
  };
}

export default async function EditionPage({ params }: Props) {
  const { edition } = await params;
  if (!isEdition(edition)) notFound();
  return (
    <>
      <h1>{EDITIONS[edition].label} edition</h1>
      <div className="grid" lang={EDITIONS[edition].lang}>
        {frontPage(edition).map((a, i) => (
          <article key={a.slug} className={i === 0 ? "card lead" : "card"}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={`/media/${a.slug}`}
              alt=""
              width={1200}
              height={600}
              loading={i === 0 ? "eager" : "lazy"}
              fetchPriority={i === 0 ? "high" : "auto"}
            />
            <p className="kicker">
              {a.kind === "news" ? a.section : a.kind}
            </p>
            <h2>
              <Link href={`/${edition}/${a.slug}`}>{a.headline}</Link>
            </h2>
            <p>{a.dek}</p>
            <p className="meta">
              {a.author} · <time dateTime={a.published}>{formatDateline(a.published, edition)}</time>
            </p>
          </article>
        ))}
      </div>
    </>
  );
}
