import { handle } from "@/lib/http";
import { Refused } from "@/lib/requests";
import { reset, warehouse } from "@/lib/warehouse";

export function POST() {
  return handle(async () => {
    if ((await warehouse()).kind !== "duckdb") throw new Refused("Reset is for the sample data only.", 403);
    await reset();
    return { ok: true };
  });
}
