import { z } from "zod";
import { sql } from "@/lib/db";
import { notFound, signIn } from "@/lib/http";
import { getSession } from "@/lib/session";

const Body = z.object({ amount_cents: z.number().int().positive() });

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const session = await getSession();
  if (!session) return signIn();
  const { id } = await params;
  const body = Body.parse(await request.json());
  const paid = await sql`
    insert into payments (invoice_id, amount_cents, method)
    select i.id, ${body.amount_cents}, 'card' from invoices i where i.id = ${id} and i.salon_id = ${session.salonId}
    returning id`;
  return paid.length ? Response.json(paid[0]) : notFound();
}
