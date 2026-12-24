"use server";

import { sql } from "@/lib/db";
import { getSession } from "@/lib/session";

export async function renameService(formData: FormData) {
  const session = await getSession();
  if (!session) return;
  const id = String(formData.get("id"));
  const name = String(formData.get("name"));
  await sql`update services set name = ${name} where id = ${id} and salon_id = ${session.salonId}`;
}

export async function addService(formData: FormData) {
  const session = await getSession();
  if (!session) return;
  const name = String(formData.get("name"));
  const minutes = Number(formData.get("minutes"));
  await sql`insert into services (salon_id, name, minutes, price_cents) values (${session.salonId}, ${name}, ${minutes}, 0)`;
}
