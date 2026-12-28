import { Needs } from "@/components/study/Needs";
import { Badge, Head, Pos } from "@/components/kit/ui";
import { PROGRAM } from "@/lib/agency";
import { needPositions, POS_WORD } from "@/lib/gm";
import { read } from "@/lib/store";
import { ctx } from "@/lib/ui";

export default async function Page({ searchParams }: { searchParams: Promise<{ pos?: string }> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  // The one thing a program can choose to tell agencies. What it searches for never gets here.
  const shared = (await read("program")).shareNeeds ? await needPositions(c) : null;
  return (
    <div className="stack">
      <Head title="Teams that will be short" lead="Whom do I call first for my client? Real teams and public facts, never what a program searched for." />
      {shared ? (
        <section className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg bg-accentsoft px-4 py-3">
          <b className="font-display text-[17px]">{PROGRAM} is looking for</b>
          {shared.length ? <span className="flex flex-wrap gap-x-4 gap-y-2">{shared.map((p) => <span key={p} className="inline-flex items-center gap-2"><Pos p={p} />{POS_WORD[p]}</span>)}</span> : <span>nobody right now</span>}
          <span className="text-[13.5px] text-muted lg:ml-auto">The program chose to share this. <Badge kind="sample">Invented</Badge></span>
        </section>
      ) : null}
      <Needs sport={c.sport} pos={sp.pos} base="/agency/needs" />
    </div>
  );
}
