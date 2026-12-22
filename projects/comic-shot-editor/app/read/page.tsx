import Link from "next/link";
import { renderPanel } from "@/lib/render";
import { store } from "@/lib/store";

export const dynamic = "force-dynamic";

export default async function Reader({ searchParams }: { searchParams: Promise<{ episode?: string }> }) {
  const all = store().episodes();
  const wanted = Number((await searchParams).episode);
  const episode = all.find((e) => e.number === wanted) ?? all.at(-1);
  return (
    <main className="reader">
      <p><Link href="/">Back to the editor</Link></p>
      {!episode ? (
        <p>Nothing is published yet. Press Publish episode in the editor.</p>
      ) : (
        <>
          <h1>{episode.comic.title}</h1>
          <p className="muted">Episode {episode.number}, published from revision {episode.sourceRevision}. Later edits to the draft do not change it.</p>
          <nav className="bar">
            {all.map((e) => <Link key={e.number} href={`/read?episode=${e.number}`}>Episode {e.number}</Link>)}
          </nav>
          {episode.comic.panels.map((p, i) => (
            <div className="art" key={p.id} dangerouslySetInnerHTML={{ __html: renderPanel(p, `Panel ${i + 1}`) }} />
          ))}
        </>
      )}
    </main>
  );
}
