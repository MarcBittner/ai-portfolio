import Link from "@/components/Link";
import { RealToday, SampleToday } from "@/components/find/Today";
import { Badge, Head } from "@/components/kit/ui";
import { ctx } from "@/lib/ui";

export default async function Page() {
  const c = await ctx();
  return (
    <div className="stack">
      <Head title="Today" lead="What changed since yesterday?">
        {c.world === "sample" ? <Badge kind="sample">Invented players</Badge> : null}
        <Link href="/coach/search" className="btn2">Search players</Link>
      </Head>
      {c.world === "real" ? <RealToday c={c} /> : <SampleToday c={c} />}
    </div>
  );
}
