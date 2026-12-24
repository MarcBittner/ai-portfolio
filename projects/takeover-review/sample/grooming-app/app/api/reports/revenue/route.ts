import { sql } from "@/lib/db";
import { signIn } from "@/lib/http";
import { getSession } from "@/lib/session";

export async function GET(request: Request) {
  const session = await getSession();
  if (!session) return signIn();
  const from = new URL(request.url).searchParams.get("from");
  const rows = await sql`
    select i.id, i.number, sum(p.amount_cents)::int as paid
    from invoices i join payments p on p.invoice_id = i.id
    where i.salon_id = ${session.salonId} and i.issued_on >= ${from}
    group by i.id order by i.number`;
  return Response.json(rows);
}
