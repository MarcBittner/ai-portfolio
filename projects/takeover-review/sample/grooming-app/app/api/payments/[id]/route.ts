import { sql } from "@/lib/db";
import { notFound, signIn } from "@/lib/http";
import { getSession } from "@/lib/session";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const session = await getSession();
  if (!session) return signIn();
  const { id } = await params;
  const [payment] = await sql`
    select p.id, p.amount_cents, p.method, p.paid_at
    from payments p join invoices i on i.id = p.invoice_id
    where p.id = ${id} and i.salon_id = ${session.salonId}`;
  return payment ? Response.json(payment) : notFound();
}
