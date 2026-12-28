import { ctx } from "@/lib/ui";
import { RealSearch } from "@/components/find/RealSearch";
import { SampleSearch } from "@/components/find/SampleSearch";
import { Head } from "@/components/kit/ui";
import type { SP } from "@/lib/askreal";

export default async function Page({ searchParams }: { searchParams: Promise<SP> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  return (
    <div className="stack">
      <Head title="Search" lead="Who fits what you need? Ask in a sentence, then narrow it." />
      {c.world === "real" ? <RealSearch c={c} sp={sp} /> : <SampleSearch c={c} sp={sp} />}
    </div>
  );
}
