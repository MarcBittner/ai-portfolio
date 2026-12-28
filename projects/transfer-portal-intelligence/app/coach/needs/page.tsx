import { Needs } from "@/components/study/Needs";
import { Head } from "@/components/kit/ui";
import { ctx } from "@/lib/ui";

export const metadata = { title: "Who will be short" };

export default async function Page({ searchParams }: { searchParams: Promise<{ pos?: string }> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  return (
    <div className="stack">
      <Head title="Who will be short" lead="Which teams are likely to look for your position in the next window, and why?" />
      {c.world === "sample" ? <p className="muted">These are real teams and public facts. Invented players are not part of this list.</p> : null}
      <Needs sport={c.sport} pos={sp.pos} base="/coach/needs" />
    </div>
  );
}
