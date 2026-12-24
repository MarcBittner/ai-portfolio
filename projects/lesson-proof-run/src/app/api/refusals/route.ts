import { tryToPublish } from "@/pipeline/refusals.ts";
import { db, route } from "@/server/http.ts";

export const POST = route(async () => tryToPublish(db()));
