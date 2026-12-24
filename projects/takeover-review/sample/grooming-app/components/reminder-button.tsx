"use client";

import { supabase } from "@/lib/browser-client";

export function ReminderButton({ salonId, sendAt }: { salonId: string; sendAt: string }) {
  async function remind() {
    await supabase.from("reminders").insert({ salon_id: salonId, message: "See you soon!", send_at: sendAt });
  }

  return <button onClick={remind}>Remind</button>;
}
