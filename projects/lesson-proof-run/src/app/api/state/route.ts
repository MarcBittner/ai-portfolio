import { nightState } from "@/pipeline/night.ts";
import { db, route } from "@/server/http.ts";

export const dynamic = "force-dynamic";
export const GET = route(async () => nightState(db()));
