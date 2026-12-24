import { sql } from "@/lib/db";
import { notFound, signIn } from "@/lib/http";
import { getSession } from "@/lib/session";

type Context = { params: Promise<{ id: string }> };

export async function GET(_request: Request, { params }: Context) {
  const session = await getSession();
  if (!session) return signIn();
  const { id } = await params;
  const [invoice] = await sql`select * from invoices where id = ${id} and salon_id = ${session.salonId}`;
  return invoice ? Response.json(invoice) : notFound();
}
