import Link from "@/components/Link";
import { SharedList } from "@/components/agency/SharedList";
import { shareData, type ShareParams } from "@/components/agency/shareData";
import { ctx } from "@/lib/ui";

export default async function Page({ searchParams }: { searchParams: Promise<ShareParams & { s?: string }> }) {
  const [u, sp] = await Promise.all([ctx(), searchParams]);
  // The link says which sport it was made for, whatever the reader was looking at before.
  const c = { ...u, sport: sp.s === "basketball" ? "basketball" as const : sp.s === "football" ? "football" as const : u.sport };
  const d = await shareData(c, sp);
  return (
    <main data-sport={c.sport} className="mx-auto flex w-full max-w-[860px] flex-col gap-4 px-4 py-6 md:py-10">
      <h1 className="sr-only">{d.title}</h1>
      <SharedList title={d.title} note={d.note} rows={d.chosen} today={c.day} />
      <p><Link href="/agency/share">Back to the agency</Link></p>
    </main>
  );
}
