import { state } from "@/lib/db";

export const dynamic = "force-dynamic";
export const GET = async () => Response.json(await state());
