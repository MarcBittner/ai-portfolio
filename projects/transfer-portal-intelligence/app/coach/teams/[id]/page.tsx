import { TeamReal } from "@/components/study/TeamReal";
import { TeamSample } from "@/components/study/TeamSample";
import { ctx, idFromSlug, isReal } from "@/lib/ui";

export const metadata = { title: "Team" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const [c, p] = await Promise.all([ctx(), params]);
  const id = idFromSlug(p.id);
  return isReal(id) ? <TeamReal id={id} c={c} /> : <TeamSample id={id} c={c} />;
}
