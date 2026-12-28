import { RealTrends } from "@/components/find/RealTrends";
import { SampleTrends } from "@/components/find/SampleTrends";
import { Badge, Head } from "@/components/kit/ui";
import { ctx } from "@/lib/ui";

export default async function Page() {
  const c = await ctx();
  return (
    <div className="stack">
      <Head title="Trends" lead="Where is the portal busy, and which way are players moving?">{c.world === "sample" ? <Badge kind="sample">Invented players</Badge> : null}</Head>
      {c.world === "real" ? <RealTrends c={c} /> : <SampleTrends c={c} />}
    </div>
  );
}
