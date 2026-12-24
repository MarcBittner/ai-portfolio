import { sql } from "@/lib/db";
import { notFound, signIn } from "@/lib/http";
import { getSession } from "@/lib/session";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const session = await getSession();
  if (!session) return signIn();
  const { id } = await params;
  const [appointment] = await sql`select * from appointments where id = ${id}`;
  if (!appointment || appointment.salon_id !== session.salonId) return notFound();
  return Response.json(appointment);
}
