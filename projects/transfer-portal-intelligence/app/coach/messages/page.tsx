import { Messages } from "@/components/agency/Messages";

export default async function Page({ searchParams }: { searchParams: Promise<{ t?: string; player?: string }> }) {
  const sp = await searchParams;
  return <Messages side="coach" open={sp.t} player={sp.t ? undefined : sp.player} />;
}
