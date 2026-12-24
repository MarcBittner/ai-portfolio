import { sql } from "@/lib/db";
import { signIn } from "@/lib/http";
import { getSession } from "@/lib/session";

export async function GET() {
  const session = await getSession();
  if (!session) return signIn();
  const rows = await sql`
    select full_name, email, phone from customers where salon_id = ${session.salonId} order by full_name`;
  const csv = rows.map((row) => [row.full_name, row.email, row.phone].join(",")).join("\n");
  return new Response(csv, { headers: { "content-type": "text/csv" } });
}
