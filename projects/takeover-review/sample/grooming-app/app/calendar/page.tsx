import { redirect } from "next/navigation";
import { AppointmentRow } from "@/components/appointment-row";
import { sql } from "@/lib/db";
import { getSession } from "@/lib/session";
import type { Appointment } from "@/lib/types";

export default async function CalendarPage() {
  const session = await getSession();
  if (!session) redirect("/login");
  const rows = await sql<Appointment[]>`
    select * from appointments where salon_id = ${session.salonId} order by starts_at`;
  return (
    <>
      <h1>Calendar</h1>
      {rows.map((row) => (
        <AppointmentRow key={row.id} appointment={row} />
      ))}
    </>
  );
}
