import { sql } from "@/lib/db";
import { signIn } from "@/lib/http";
import { getSession } from "@/lib/session";

export async function GET() {
  const session = await getSession();
  if (!session) return signIn();
  const invoices = await sql`
    select id, number, status, issued_on from invoices where salon_id = ${session.salonId} order by issued_on desc`;
  return Response.json(invoices);
}
