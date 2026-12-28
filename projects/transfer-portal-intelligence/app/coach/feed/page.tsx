import { RealFeed } from "@/components/find/RealFeed";
import { SampleFeed } from "@/components/find/SampleFeed";
import { Badge, Head } from "@/components/kit/ui";
import type { SP } from "@/lib/askreal";
import { ctx } from "@/lib/ui";

export default async function Page({ searchParams }: { searchParams: Promise<SP> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  return (
    <div className="stack">
      <Head title="Activity" lead="Who moved, and when?">{c.world === "sample" ? <Badge kind="sample">Invented players</Badge> : null}</Head>
      {c.world === "real" ? <RealFeed c={c} sp={sp} /> : <SampleFeed c={c} sp={sp} />}
    </div>
  );
}
