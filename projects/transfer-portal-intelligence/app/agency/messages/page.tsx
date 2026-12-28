import { Messages } from "@/components/agency/Messages";

export default async function Page({ searchParams }: { searchParams: Promise<{ t?: string }> }) {
  return <Messages side="agency" open={(await searchParams).t} />;
}
