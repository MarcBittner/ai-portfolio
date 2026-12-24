import { redirect } from "next/navigation";
import { StatTile } from "@/components/stat-tile";
import { getSession } from "@/lib/session";
import { countOpenInvoices } from "@/lib/stats";

export default async function Home() {
  const session = await getSession();
  if (!session) redirect("/login");
  return <StatTile label="Open invoices" value={await countOpenInvoices(session.salonId)} />;
}
