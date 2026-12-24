import { cookies } from "next/headers";
import { createServerClient } from "@supabase/ssr";
import { sql } from "./db";

export interface Session {
  userId: string;
  salonId: string;
  role: string;
}

export async function getSession(): Promise<Session | null> {
  const store = await cookies();
  const auth = createServerClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!, {
    cookies: { getAll: () => store.getAll(), setAll: () => undefined },
  });
  const { data } = await auth.auth.getUser();
  if (!data.user) return null;
  const [member] = await sql`select salon_id, role from members where user_id = ${data.user.id} limit 1`;
  return member ? { userId: data.user.id, salonId: member.salon_id, role: member.role } : null;
}
