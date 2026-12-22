import Link from "next/link";
import GraphqlExplorer from "@/components/GraphqlExplorer";
import { EDITIONS, EDITION_KEYS } from "@/lib/editions";
import { frontPage } from "@/lib/content";

export default function Home() {
  return (
    <>
      <h1>One newsroom, three editions, many places a story ends up</h1>
      <p>
        A publisher with international editions has to keep readers&apos; trust while each story travels: to a
        regional front page, to search, to feeds and to partner APIs. This is the reader-facing front end that does
        that, built with Next.js, React and TypeScript.
      </p>
      <section className="panel" aria-labelledby="try">
        <h2 id="try">Try it in two minutes</h2>
        <ol>
          <li>
            Open the <Link href="/us">US edition</Link>, then <Link href="/asia">Asia</Link>: different lead story,
            local datelines, same source.
          </li>
          <li>
            Open{" "}
            <Link href="/emea/coastal-cities-flood-budgets">a US story syndicated to EMEA</Link> and publish a
            correction. The static page is rebuilt and its structured data changes.
          </li>
          <li>
            Read what each platform receives under that story, or the <a href="/feeds/asia">Asia RSS feed</a>, the{" "}
            <a href="/news-sitemap.xml">news sitemap</a> and the <a href="/api/articles?edition=us">REST API</a>.
          </li>
          <li>Run the GraphQL query below. The bar at the foot of each page shows this visit&apos;s Core Web Vitals.</li>
        </ol>
      </section>
      <div className="grid">
        {EDITION_KEYS.map((e) => (
          <section key={e} className="card">
            <h2>
              <Link href={`/${e}`}>{EDITIONS[e].label}</Link>
            </h2>
            <p className="meta">
              {EDITIONS[e].city} desk, {frontPage(e).length} stories
            </p>
            <p>{frontPage(e)[0]!.headline}</p>
          </section>
        ))}
      </div>
      <GraphqlExplorer />
    </>
  );
}
