import { reset, state } from "@/lib/db";

export async function POST() {
  await reset();
  return Response.json(await state());
}
