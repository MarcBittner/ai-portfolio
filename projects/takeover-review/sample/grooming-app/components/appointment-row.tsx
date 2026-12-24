"use client";

import { useState } from "react";
import { supabase } from "@/lib/browser-client";
import { shortTime } from "@/lib/dates";
import type { Appointment } from "@/lib/types";
import { ReminderButton } from "./reminder-button";

export function AppointmentRow({ appointment }: { appointment: Appointment }) {
  const [body, setBody] = useState("");

  async function addNote() {
    await supabase.from("notes").insert({ appointment_id: appointment.id, body });
    setBody("");
  }

  return (
    <article>
      <time>{shortTime(appointment.starts_at)}</time> {appointment.status}
      <input value={body} onChange={(event) => setBody(event.target.value)} />
      <button onClick={addNote}>Add note</button>
      <ReminderButton salonId={appointment.salon_id} sendAt={appointment.starts_at} />
    </article>
  );
}
